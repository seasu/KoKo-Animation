"""KoKo MV Studio — Modal Cloud MeiGen-AI/InfiniteTalk (Chinese-Wav2Vec2 Singing Lip-Sync & I2V/V2V).

100% Cloud GPU (L40S / A100-80GB) on Modal.com — ZERO local model execution!
Step 1 (Cheap CPU): Download weights once to persistent Modal Volume:
    modal run mv_infinitetalk.py --mode download

Step 2 (Cloud GPU): Generate true singing lip-sync from image OR video + clean vocals WAV:
    modal run mv_infinitetalk.py --mode run \
        --cond episodes/mv02_im_a_calico/review/stage1_clips/match_orange.mp4 \
        --audio episodes/mv02_im_a_calico/review/stage1_lipsync/seg10_orange_pc_vocal.wav \
        --prompt "A fierce young Taiwanese female pop singer in a caramel-orange leather jacket and slim gold cat-ear headband singing passionately with expressive eyes and rhythmic head movement in a moody warm-lit studio." \
        --out episodes/mv02_im_a_calico/review/infinitetalk_test.mp4
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import modal

APP_NAME = "koko-mv-infinitetalk"
VOLUME_NAME = "anime-studio-cache"
VOL_MOUNT = "/vol"

app = modal.App(APP_NAME)
vol = modal.Volume.from_name(VOLUME_NAME, create_if_missing=True)

cpu_dl_image = (
    modal.Image.debian_slim(python_version="3.11")
    .pip_install("huggingface-hub>=0.27.0", "hf-transfer")
)

infinitetalk_image = (
    modal.Image.from_registry("nvidia/cuda:12.4.1-devel-ubuntu22.04", add_python="3.11")
    .apt_install("git", "ffmpeg", "libgl1", "libglib2.0-0", "libsm6", "libxext6", "espeak-ng")
    .run_commands("git clone --depth 1 https://github.com/MeiGen-AI/InfiniteTalk.git /opt/InfiniteTalk")
    .pip_install(
        "torch==2.5.1",
        "torchvision==0.20.1",
        "torchaudio==2.5.1",
        "xformers==0.0.28.post3",
        "numpy>=1.23.5,<2",
        "diffusers>=0.31.0",
        "transformers==4.49.0",
        "tokenizers>=0.20.3",
        "accelerate>=1.1.1",
        "huggingface-hub>=0.27.0",
        "einops",
        "easydict",
        "ftfy",
        "dashscope",
        "imageio",
        "imageio-ffmpeg",
        "moviepy==1.0.3",
        "opencv-python-headless",
        "librosa",
        "soundfile",
        "scipy",
        "scikit-image",
        "loguru",
        "misaki[en]",
        "kokoro",
        "scenedetect",
        "decord",
        "ninja",
        "psutil",
        "packaging",
        "tqdm",
        "xfuser==0.4.1",
        "pyloudnorm",
        "optimum-quanto==0.2.6",
        "https://github.com/Dao-AILab/flash-attention/releases/download/v2.7.4.post1/flash_attn-2.7.4.post1+cu12torch2.5cxx11abiFALSE-cp311-cp311-linux_x86_64.whl",
        extra_index_url="https://download.pytorch.org/whl/cu124",
    )
)


@app.function(
    image=cpu_dl_image,
    cpu=4,
    memory=8192,
    timeout=1800,
    volumes={VOL_MOUNT: vol},
)
def download_weights_cpu() -> str:
    """Download Wan2.1-I2V-14B-480P, Chinese-Wav2Vec2, and InfiniteTalk weights on cheap CPU."""
    from huggingface_hub import hf_hub_download, snapshot_download

    os.environ["HF_HUB_ENABLE_HF_TRANSFER"] = "1"
    root = Path(VOL_MOUNT) / "cache" / "InfiniteTalk_weights"
    root.mkdir(parents=True, exist_ok=True)

    wan_dir = root / "Wan2.1-I2V-14B-480P"
    w2v_dir = root / "chinese-wav2vec2-base"
    it_dir = root / "InfiniteTalk"

    print("[1/3] Downloading Wan-AI/Wan2.1-I2V-14B-480P...")
    snapshot_download(repo_id="Wan-AI/Wan2.1-I2V-14B-480P", local_dir=str(wan_dir))

    print("[2/3] Downloading TencentGameMate/chinese-wav2vec2-base (+ safetensors PR)...")
    snapshot_download(repo_id="TencentGameMate/chinese-wav2vec2-base", local_dir=str(w2v_dir))
    try:
        hf_hub_download(
            repo_id="TencentGameMate/chinese-wav2vec2-base",
            filename="model.safetensors",
            revision="refs/pr/1",
            local_dir=str(w2v_dir),
        )
    except Exception as e:
        print(f"[INFO] safetensors PR fallback (pytorch_model.bin already present): {e}")

    print("[3/3] Downloading MeiGen-AI/InfiniteTalk...")
    snapshot_download(
        repo_id="MeiGen-AI/InfiniteTalk",
        local_dir=str(it_dir),
        allow_patterns=["single/*"],
    )

    print("[4/4] Downloading LightX2V 4-8 step distill LoRA (Kijai/WanVideo_comfy)...")
    lora_dir = root / "lightx2v"
    lora_dir.mkdir(parents=True, exist_ok=True)
    hf_hub_download(
        repo_id="Kijai/WanVideo_comfy",
        filename="Wan21_T2V_14B_lightx2v_cfg_step_distill_lora_rank32.safetensors",
        local_dir=str(lora_dir),
    )

    vol.commit()
    return f"All InfiniteTalk weights + LightX2V LoRA cached in {root}"


@app.function(
    image=cpu_dl_image,
    cpu=2,
    memory=4096,
    timeout=600,
    volumes={VOL_MOUNT: vol},
)
def download_lora_only_cpu() -> str:
    """Download only the 300MB LightX2V 4-8 step LoRA on cheap CPU (~10 seconds)."""
    from huggingface_hub import hf_hub_download

    os.environ["HF_HUB_ENABLE_HF_TRANSFER"] = "1"
    lora_dir = Path(VOL_MOUNT) / "cache" / "InfiniteTalk_weights" / "lightx2v"
    lora_dir.mkdir(parents=True, exist_ok=True)
    p = hf_hub_download(
        repo_id="Kijai/WanVideo_comfy",
        filename="Wan21_T2V_14B_lightx2v_cfg_step_distill_lora_rank32.safetensors",
        local_dir=str(lora_dir),
    )
    vol.commit()
    return f"Cached LightX2V LoRA -> {p}"


@app.function(
    image=infinitetalk_image,
    gpu="A100-80GB",
    timeout=900,
    volumes={VOL_MOUNT: vol},
)
def run_infinitetalk_remote(
    cond_bytes: bytes,
    cond_ext: str,
    audio_bytes: bytes,
    prompt: str,
    size: str = "infinitetalk-480",
    sample_steps: int = 6,
    text_cfg: float = 1.0,
    audio_cfg: float = 2.0,
    use_lora: bool = True,
    mode: str = "clip",
) -> bytes:
    """Run MeiGen-AI/InfiniteTalk (Chinese-Wav2Vec2 audio-driven singing) on Modal A100-80GB."""
    import tempfile

    root = Path(VOL_MOUNT) / "cache" / "InfiniteTalk_weights"
    wan_dir = root / "Wan2.1-I2V-14B-480P"
    w2v_dir = root / "chinese-wav2vec2-base"
    it_ckpt = root / "InfiniteTalk" / "single" / "infinitetalk.safetensors"
    lora_ckpt = root / "lightx2v" / "Wan21_T2V_14B_lightx2v_cfg_step_distill_lora_rank32.safetensors"
    repo = Path("/opt/InfiniteTalk")

    # Python 3.11 compat: remove unused `from inspect import ArgSpec`
    mt_py = repo / "wan" / "multitalk.py"
    mt_txt = mt_py.read_text(encoding="utf-8")
    if "from inspect import ArgSpec" in mt_txt:
        mt_py.write_text(mt_txt.replace("from inspect import ArgSpec\n", ""), encoding="utf-8")

    with tempfile.TemporaryDirectory() as tmp:
        tmp_p = Path(tmp)
        cond_path = tmp_p / f"cond{cond_ext}"
        aud_path = tmp_p / "vocal.wav"
        cond_path.write_bytes(cond_bytes)
        aud_path.write_bytes(audio_bytes)

        # If input is video, ensure clean 25fps H264 mp4
        if cond_ext.lower() in {".mp4", ".mov", ".mkv"}:
            cond_25 = tmp_p / "cond_25fps.mp4"
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-i", str(cond_path), "-r", "25", "-c:v", "libx264", "-crf", "16", "-an", str(cond_25)],
                check=True,
            )
            cond_path = cond_25

        cfg = {
            "prompt": prompt,
            "cond_video": str(cond_path),
            "cond_audio": {"person1": str(aud_path)},
        }
        cfg_path = tmp_p / "input.json"
        cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")

        out_prefix = tmp_p / "result"
        audio_dir = tmp_p / "save_audio"
        audio_dir.mkdir(exist_ok=True)
        cmd = [
            "python3", "generate_infinitetalk.py",
            "--ckpt_dir", str(wan_dir),
            "--wav2vec_dir", str(w2v_dir),
            "--infinitetalk_dir", str(it_ckpt),
            "--input_json", str(cfg_path),
            "--audio_save_dir", str(audio_dir),
            "--size", size,
            "--offload_model", "False",
            "--sample_steps", str(sample_steps),
            "--sample_text_guide_scale", str(text_cfg),
            "--sample_audio_guide_scale", str(audio_cfg),
            "--mode", mode,
            "--motion_frame", "9",
            "--save_file", str(out_prefix),
        ]
        if use_lora and lora_ckpt.exists():
            cmd.extend(["--lora_dir", str(lora_ckpt), "--lora_scale", "1.0", "--sample_shift", "2"])
        print("[InfiniteTalk] Running:", " ".join(cmd))
        subprocess.run(cmd, cwd=str(repo), check=True)

        # Find output mp4
        out_mp4 = tmp_p / "result.mp4"
        if not out_mp4.exists():
            cands = list(tmp_p.glob("result*.mp4"))
            if not cands:
                raise FileNotFoundError(f"No output mp4 found in {list(tmp_p.iterdir())}")
            out_mp4 = cands[0]
        return out_mp4.read_bytes()


@app.function(
    image=infinitetalk_image,
    gpu="H100",
    timeout=1800,
    volumes={VOL_MOUNT: vol},
)
def run_infinitetalk_batch_remote(
    jobs: list[dict],
    size: str = "infinitetalk-480",
    sample_steps: int = 4,
    text_cfg: float = 1.0,
    audio_cfg: float = 2.0,
    use_lora: bool = True,
) -> dict[str, bytes]:
    """Load InfiniteTalk 14B + LightX2V LoRA ONCE in VRAM and render all singing clips in one batch!"""
    import gc
    import sys
    import tempfile
    from types import SimpleNamespace

    repo = Path("/opt/InfiniteTalk")
    mt_py = repo / "wan" / "multitalk.py"
    mt_txt = mt_py.read_text(encoding="utf-8")
    if "from inspect import ArgSpec" in mt_txt:
        mt_py.write_text(mt_txt.replace("from inspect import ArgSpec\n", ""), encoding="utf-8")

    os.chdir(str(repo))
    if str(repo) not in sys.path:
        sys.path.insert(0, str(repo))

    import soundfile as sf
    import torch
    import wan
    from wan.configs import WAN_CONFIGS
    from wan.utils.multitalk_utils import save_video_ffmpeg
    from generate_infinitetalk import audio_prepare_single, custom_init, get_embedding

    root = Path(VOL_MOUNT) / "cache" / "InfiniteTalk_weights"
    wan_dir = str(root / "Wan2.1-I2V-14B-480P")
    w2v_dir = str(root / "chinese-wav2vec2-base")
    it_ckpt = str(root / "InfiniteTalk" / "single" / "infinitetalk.safetensors")
    lora_ckpt = root / "lightx2v" / "Wan21_T2V_14B_lightx2v_cfg_step_distill_lora_rank32.safetensors"

    cfg = WAN_CONFIGS["infinitetalk-14B"]
    lora_list = [str(lora_ckpt)] if (use_lora and lora_ckpt.exists()) else None
    lora_scales = [1.0] if lora_list else None
    shift = 2.0 if lora_list else 7.0

    print(f"[Batch InfiniteTalk] Loading 14B pipeline ONCE for {len(jobs)} clips (steps={sample_steps}, lora={bool(lora_list)})...")
    wan_i2v = wan.InfiniteTalkPipeline(
        config=cfg,
        checkpoint_dir=wan_dir,
        quant_dir=None,
        device_id=0,
        rank=0,
        t5_fsdp=False,
        dit_fsdp=False,
        use_usp=False,
        t5_cpu=False,
        lora_dir=lora_list,
        lora_scales=lora_scales,
        quant=None,
        dit_path=None,
        infinitetalk_dir=it_ckpt,
    )
    wav2vec_feature_extractor, audio_encoder = custom_init("cpu", w2v_dir)

    extra_args = SimpleNamespace(
        use_teacache=False,
        teacache_thresh=0.2,
        use_apg=False,
        apg_momentum=-0.75,
        apg_norm_threshold=55,
    )

    results: dict[str, bytes] = {}
    with tempfile.TemporaryDirectory() as tmp:
        tmp_p = Path(tmp)
        for idx, job in enumerate(jobs):
            name = job["name"]
            print(f"\n[Batch InfiniteTalk] ({idx + 1}/{len(jobs)}) Rendering {name}...")
            job_dir = tmp_p / name
            job_dir.mkdir(parents=True, exist_ok=True)
            cond_path = job_dir / f"cond{job['cond_ext']}"
            aud_path = job_dir / "vocal.wav"
            cond_path.write_bytes(job["cond_bytes"])
            aud_path.write_bytes(job["audio_bytes"])

            human_speech = audio_prepare_single(str(aud_path))
            # multitalk.py requires full_audio_emb.shape[0] > frame_num (81) strictly!
            min_samples = int(3.52 * 16000)
            if len(human_speech) < min_samples:
                import numpy as np
                human_speech = np.pad(human_speech, (0, min_samples - len(human_speech)))
            audio_emb = get_embedding(human_speech, wav2vec_feature_extractor, audio_encoder)
            print(f"[Batch InfiniteTalk] {name} audio_emb shape={tuple(audio_emb.shape)}")
            emb_path = str(job_dir / "1.pt")
            sum_audio = str(job_dir / "sum.wav")
            sf.write(sum_audio, human_speech, 16000)
            torch.save(audio_emb, emb_path)

            input_clip = {
                "prompt": job["prompt"],
                "cond_video": str(cond_path),
                "cond_audio": {"person1": emb_path},
                "video_audio": sum_audio,
            }
            video = wan_i2v.generate_infinitetalk(
                input_clip,
                size_buckget=size,
                motion_frame=9,
                frame_num=81,
                shift=shift,
                sampling_steps=sample_steps,
                text_guide_scale=text_cfg,
                audio_guide_scale=audio_cfg,
                seed=42 + idx,
                offload_model=False,
                max_frames_num=81,
                color_correction_strength=1.0,
                extra_args=extra_args,
            )
            out_prefix = str(job_dir / "out")
            save_video_ffmpeg(video, out_prefix, [sum_audio], high_quality_save=True)
            out_mp4 = Path(f"{out_prefix}.mp4")
            raw_bytes = out_mp4.read_bytes()
            results[name] = raw_bytes
            # Checkpoint immediately to Modal Volume so zero GPU work is ever lost
            vol_out = Path(VOL_MOUNT) / "cache" / "it_batch_out"
            vol_out.mkdir(parents=True, exist_ok=True)
            (vol_out / f"{name}.mp4").write_bytes(raw_bytes)
            vol.commit()
            print(f"[Batch InfiniteTalk] DONE & CHECKPOINTED {name} -> {len(raw_bytes)/1e6:.2f} MB")
            del video
            gc.collect()
            torch.cuda.empty_cache()

    return results


@app.local_entrypoint()
def main(
    mode: str = "download",
    cond: str = "",
    audio: str = "",
    prompt: str = "A confident young Taiwanese female pop singer singing expressively straight into the camera under glamorous cinematic lighting.",
    out: str = "",
    manifest: str = "",
    size: str = "infinitetalk-480",
    steps: int = 6,
    text_cfg: float = 1.0,
    audio_cfg: float = 2.0,
    use_lora: bool = True,
    gen_mode: str = "clip",
):
    if mode == "download":
        print("[InfiniteTalk] Caching weights on cheap CPU container (zero GPU cost)...")
        msg = download_weights_cpu.remote()
        print("[DONE]", msg)
    elif mode == "download_lora":
        print("[InfiniteTalk] Caching LightX2V 4-8 step LoRA on cheap CPU (~10s)...")
        msg = download_lora_only_cpu.remote()
        print("[DONE]", msg)
    elif mode == "batch":
        items = json.loads(Path(manifest).read_text(encoding="utf-8"))
        jobs = []
        for it in items:
            c_p = Path(it["cond"])
            a_p = Path(it["audio"])
            jobs.append({
                "name": it["name"],
                "cond_ext": c_p.suffix,
                "cond_bytes": c_p.read_bytes(),
                "audio_bytes": a_p.read_bytes(),
                "prompt": it["prompt"],
            })
        print(f"[InfiniteTalk] Single-Load Batch on Modal A100-80GB: {len(jobs)} clips (steps={steps}, lora={use_lora})...")
        out_map = run_infinitetalk_batch_remote.remote(
            jobs,
            size=size,
            sample_steps=steps,
            text_cfg=text_cfg,
            audio_cfg=audio_cfg,
            use_lora=use_lora,
        )
        for it in items:
            o_p = Path(it["out"])
            o_p.parent.mkdir(parents=True, exist_ok=True)
            data = out_map[it["name"]]
            o_p.write_bytes(data)
            print(f"[SAVED] {o_p} ({len(data)/1e6:.2f} MB)")
    elif mode == "run":
        c_path = Path(cond)
        a_path = Path(audio)
        o_path = Path(out)
        o_path.parent.mkdir(parents=True, exist_ok=True)
        print(f"[InfiniteTalk] Fast Singing Lip-Sync on Modal A100-80GB: {c_path.name} + {a_path.name} (steps={steps}, lora={use_lora}, mode={gen_mode})...")
        mp4_bytes = run_infinitetalk_remote.remote(
            c_path.read_bytes(),
            c_path.suffix,
            a_path.read_bytes(),
            prompt,
            size=size,
            sample_steps=steps,
            text_cfg=text_cfg,
            audio_cfg=audio_cfg,
            use_lora=use_lora,
            mode=gen_mode,
        )
        o_path.write_bytes(mp4_bytes)
        print(f"[DONE] Saved InfiniteTalk singing clip -> {o_path} ({len(mp4_bytes)/1e6:.2f} MB)")
    else:
        raise ValueError("Use --mode download, --mode download_lora, or --mode run")
