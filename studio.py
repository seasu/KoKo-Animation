"""KoKo Studio Pipeline v5 — Unified Modal Orchestrator.

Single command for both Live-Action S2V and 2D Anime (Zero-GPU Kuchipaku v4) pipelines:
    modal run studio.py --episode episodes/ep07_template --stage keyframes --download
    modal run studio.py --episode episodes/ep07_template --stage audio --download
    modal run studio.py --episode episodes/ep07_template --stage render
    modal run studio.py --episode episodes/ep07_template --reassemble-only --download
"""

from __future__ import annotations

import json
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any

import modal

from koko_studio.audio_utils import (
    apply_warm_voice_eq,
    build_sidechain_mix_filter,
    probe_duration_sec,
)
from koko_studio.config import (
    APP_NAME,
    CHAR_REF_PATH,
    COVER_DURATION_SEC,
    COVER_TRANSITION_SEC,
    EPISODES_DIR,
    MASTER_FPS,
    MASTER_H_16X9,
    MASTER_W_16X9,
    MODEL_ACE_STEP_TURBO,
    MODEL_QWEN3_TTS_BASE,
    MODEL_QWEN_IMAGE_EDIT,
    MODEL_WAN_S2V_14B,
    MODEL_WAN_TI2V_5B,
    MODEL_Z_IMAGE_TURBO,
    MOUTH_SPRITES_PATH,
    NEGATIVE_PROMPT_ANIME,
    NEGATIVE_PROMPT_LIVEACTION,
    SHOT_XFADE_SEC,
    VOICE_REFS,
    VOL_MOUNT,
    VOLUME_NAME,
    WAN_S2V_LOCAL_DIR,
    resolve_voice_ref,
)
from koko_studio.modal_images import (
    assemble_image,
    keyframe_image,
    s2v_image,
    tts_image,
    video_bgm_image,
)
from koko_studio.s2v_patch import patch_wan22_attention
from koko_studio.schema import EpisodeScript
from koko_studio.text_utils import SubtitleEvent, build_ass_subtitles, prepare_tts_text
from koko_studio.video_utils import (
    build_16x9_normalize_vf,
    build_9x16_crop_vf,
    compute_s2v_num_clip,
    vo_delay_for_shot,
)

app = modal.App(APP_NAME)
vol = modal.Volume.from_name(VOLUME_NAME, create_if_missing=True)


# ---------------------------------------------------------------------------
# Stage 2: Keyframes (Z-Image-Turbo on L40S + Qwen-Image-Edit Face-Lock on A100)
# ---------------------------------------------------------------------------
@app.function(
    image=keyframe_image,
    gpu="L40S",
    volumes={str(VOL_MOUNT): vol},
    timeout=900,
)
def generate_base_keyframe(
    episode_id: str,
    shot_id: int,
    prompt: str,
    seed: int,
) -> str:
    """Generate a 1248x704 keyframe with Tongyi-MAI/Z-Image-Turbo on L40S."""
    import torch
    from diffusers import ZImagePipeline  # type: ignore

    vol.reload()
    out_dir = EPISODES_DIR / episode_id / "keyframes"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"shot{shot_id}.jpg"

    pipe = ZImagePipeline.from_pretrained(MODEL_Z_IMAGE_TURBO, torch_dtype=torch.bfloat16)
    pipe.to("cuda")

    gen = torch.Generator(device="cuda").manual_seed(seed)
    image = pipe(
        prompt=prompt,
        width=MASTER_W_16X9,
        height=MASTER_H_16X9,
        num_inference_steps=9,
        guidance_scale=0.0,
        generator=gen,
    ).images[0]
    image.save(out_path, quality=95)
    vol.commit()
    return str(out_path)


@app.function(
    image=keyframe_image,
    gpu="A100-80GB",
    volumes={str(VOL_MOUNT): vol},
    timeout=900,
)
def generate_facelock_keyframe(
    episode_id: str,
    shot_id: int,
    hero_ref_shot: int,
    edit_prompt: str,
    seed: int,
    use_char_ref: bool = False,
) -> str:
    """Lock hero face & cat ears across shots using Qwen/Qwen-Image-Edit.

    When `use_char_ref=True`, anchors directly to `/vol/voices/koko_char_ref.jpg`
    (canonical 2D anime KoKo reference) instead of the episode's own hero_ref_shot.
    """
    import torch
    from diffusers import QwenImageEditPipeline  # type: ignore
    from PIL import Image

    vol.reload()
    kf_dir = EPISODES_DIR / episode_id / "keyframes"
    kf_dir.mkdir(parents=True, exist_ok=True)
    ref_path = CHAR_REF_PATH if use_char_ref else (kf_dir / f"shot{hero_ref_shot}.jpg")
    if not ref_path.exists():
        raise FileNotFoundError(f"Reference keyframe missing: {ref_path}")

    ref_img = Image.open(ref_path).convert("RGB")
    pipe = QwenImageEditPipeline.from_pretrained(MODEL_QWEN_IMAGE_EDIT, torch_dtype=torch.bfloat16)
    pipe.to("cuda")

    gen = torch.Generator(device="cuda").manual_seed(seed)
    edited = pipe(
        image=ref_img,
        prompt=edit_prompt,
        width=MASTER_W_16X9,
        height=MASTER_H_16X9,
        num_inference_steps=28,
        true_cfg_scale=4.0,
        generator=gen,
    ).images[0]
    # Aspect-preserving cover-crop to 1248x704 (NEVER stretch faces!)
    ew, eh = edited.size
    target_ar = MASTER_W_16X9 / MASTER_H_16X9
    cur_ar = ew / eh
    if abs(cur_ar - target_ar) > 0.02:
        if cur_ar < target_ar:
            new_h = int(round(ew / target_ar))
            top = max(0, (eh - new_h) // 3)  # preserve upper face/ears
            edited = edited.crop((0, top, ew, top + new_h))
        else:
            new_w = int(round(eh * target_ar))
            left = (ew - new_w) // 2
            edited = edited.crop((left, 0, left + new_w, eh))
    if edited.size != (MASTER_W_16X9, MASTER_H_16X9):
        edited = edited.resize((MASTER_W_16X9, MASTER_H_16X9), Image.Resampling.LANCZOS)

    out_path = kf_dir / f"shot{shot_id}.jpg"
    edited.save(out_path, quality=95)
    vol.commit()
    return str(out_path)


# ---------------------------------------------------------------------------
# Stage 3: Audio (Qwen3-TTS-12Hz-1.7B-Base TW/JP Voice Clone + ACE-Step BGM)
# ---------------------------------------------------------------------------
@app.function(
    image=tts_image,
    gpu="L40S",
    volumes={str(VOL_MOUNT): vol},
    timeout=900,
)
def generate_voiceovers(
    episode_id: str,
    lang: str,
    shot_items: list[dict[str, Any]],
) -> list[str]:
    """Generate zero-pitch-shift voice-cloned WAVs + v5 warm-voice EQ chain."""
    import soundfile as sf
    import torch
    from qwen_tts import Qwen3TTSModel  # type: ignore

    vol.reload()
    voice_cfg = VOICE_REFS[lang]
    ref_wav = voice_cfg["wav"]
    ref_txt_path = voice_cfg["txt"]
    if not ref_wav.exists():
        raise FileNotFoundError(f"Voice reference WAV not found: {ref_wav}")

    ref_text = ref_txt_path.read_text(encoding="utf-8").strip() if ref_txt_path.exists() else ""

    out_dir = EPISODES_DIR / episode_id / voice_cfg["vo_subdir"]
    out_dir.mkdir(parents=True, exist_ok=True)

    model = Qwen3TTSModel.from_pretrained(
        MODEL_QWEN3_TTS_BASE,
        device_map="cuda:0",
        dtype=torch.bfloat16,
    )

    saved_paths: list[str] = []
    for item in shot_items:
        shot_id = int(item["shot_id"])
        emotion = item.get("emotion", "default")
        shot_ref_wav, shot_ref_txt_path = resolve_voice_ref(lang, emotion)
        shot_ref_text = (
            shot_ref_txt_path.read_text(encoding="utf-8").strip()
            if shot_ref_txt_path.exists()
            else ref_text
        )
        tts_text = prepare_tts_text(
            subtitle_tc=item["subtitle_tc"],
            explicit_tts_text=item.get("tts_text", ""),
            lang=lang,
        )
        print(f"[TTS] Shot {shot_id} ({lang}, emotion={emotion}, ref={shot_ref_wav.name}): {tts_text}")

        clone_kwargs: dict[str, Any] = {
            "text": tts_text,
            "language": voice_cfg["language"],
            "ref_audio": str(shot_ref_wav),
        }
        if shot_ref_text:
            clone_kwargs["ref_text"] = shot_ref_text
        else:
            clone_kwargs["x_vector_only_mode"] = True

        wavs, sr = model.generate_voice_clone(**clone_kwargs)
        raw_path = out_dir / f"shot{shot_id}_raw.wav"
        final_path = out_dir / f"shot{shot_id}{voice_cfg['vo_suffix']}"
        sf.write(str(raw_path), wavs[0], sr)

        # Spec Section 3.2: Warm-voice EQ chain (zero pitch shift!)
        apply_warm_voice_eq(raw_path, final_path, sample_rate=24000)
        raw_path.unlink(missing_ok=True)
        saved_paths.append(str(final_path))

    vol.commit()
    return saved_paths


@app.function(
    image=video_bgm_image,
    gpu="L40S",
    volumes={str(VOL_MOUNT): vol},
    timeout=900,
)
def generate_bgm(
    episode_id: str,
    bgm_filename: str,
    bgm_prompt: str,
    duration_sec: float,
    seed: int,
    steps: int = 16,
) -> str:
    """Generate strictly single-instrument BGM with ACE-Step 1.5 XL Turbo."""
    import soundfile as sf
    import torch
    from diffusers import DiffusionPipeline  # type: ignore

    vol.reload()
    ep_dir = EPISODES_DIR / episode_id
    ep_dir.mkdir(parents=True, exist_ok=True)
    out_path = ep_dir / bgm_filename

    pipe = DiffusionPipeline.from_pretrained(
        MODEL_ACE_STEP_TURBO,
        torch_dtype=torch.bfloat16,
        trust_remote_code=True,
    )
    pipe.to("cuda")

    gen = torch.Generator(device="cuda").manual_seed(seed)
    result = pipe(
        prompt=bgm_prompt,
        audio_duration=duration_sec,
        num_inference_steps=steps,
        generator=gen,
    )
    audio = result.audios[0]
    if hasattr(audio, "detach"):
        audio = audio.detach().cpu().float().numpy()
    if getattr(audio, "ndim", 1) == 2 and audio.shape[0] <= 2 and audio.shape[1] > 2:
        audio = audio.T
    sr = getattr(result, "sampling_rate", 48000)
    sf.write(str(out_path), audio, sr)
    vol.commit()
    return str(out_path)


# ---------------------------------------------------------------------------
# Stage 4A: Talking Shots — Wan2.2-S2V-14B (H100 / A100-80GB, parallel fan-out)
# ---------------------------------------------------------------------------
@app.function(
    image=s2v_image,
    gpu="H100",
    volumes={str(VOL_MOUNT): vol},
    timeout=1800,
)
def render_s2v_shot(
    episode_id: str,
    shot_id: int,
    lang: str,
    prompt: str,
    end_card: bool,
    seed: int,
) -> str:
    """Render native live-action lip-sync shot with Wan2.2-S2V-14B + 4D SDPA patch."""
    from huggingface_hub import snapshot_download

    vol.reload()
    patch_wan22_attention("/opt/Wan2.2/wan/modules/attention.py")

    if not WAN_S2V_LOCAL_DIR.exists() or not any(WAN_S2V_LOCAL_DIR.iterdir()):
        snapshot_download(repo_id=MODEL_WAN_S2V_14B, local_dir=str(WAN_S2V_LOCAL_DIR))
        vol.commit()

    voice_cfg = VOICE_REFS[lang]
    ep_dir = EPISODES_DIR / episode_id
    kf_path = ep_dir / "keyframes" / f"shot{shot_id}.jpg"
    vo_path = ep_dir / voice_cfg["vo_subdir"] / f"shot{shot_id}{voice_cfg['vo_suffix']}"
    clips_dir = ep_dir / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)
    out_path = clips_dir / f"shot{shot_id}_silent.mp4"

    vo_dur = probe_duration_sec(vo_path)
    num_clip = compute_s2v_num_clip(vo_dur, end_card=end_card)
    print(f"[S2V] Shot {shot_id}: vo_dur={vo_dur:.2f}s, end_card={end_card} -> num_clip={num_clip}")

    cmd = [
        "python3",
        "/opt/Wan2.2/generate.py",
        "--task",
        "s2v-14B",
        "--size",
        "832*448",
        "--ckpt_dir",
        str(WAN_S2V_LOCAL_DIR),
        "--prompt",
        prompt,
        "--image",
        str(kf_path),
        "--audio",
        str(vo_path),
        "--num_clip",
        str(num_clip),
        "--sample_steps",
        "24",
        "--base_seed",
        str(seed),
        "--save_file",
        str(out_path),
    ]
    subprocess.run(cmd, check=True, cwd="/opt/Wan2.2")
    vol.commit()
    return str(out_path)


# ---------------------------------------------------------------------------
# Stage 4B: B-Roll / Food / Anime Shots — Wan2.2-TI2V-5B (L40S, parallel fan-out)
# ---------------------------------------------------------------------------
@app.function(
    image=video_bgm_image,
    gpu="L40S",
    volumes={str(VOL_MOUNT): vol},
    timeout=1200,
)
def render_ti2v_shot(
    episode_id: str,
    shot_id: int,
    mode: str,
    prompt: str,
    duration_sec: float,
    seed: int,
) -> str:
    """Render 24fps cinematic b-roll/food/anime shot with Wan2.2-TI2V-5B-Diffusers."""
    import torch
    from diffusers import WanImageToVideoPipeline  # type: ignore
    from diffusers.utils import export_to_video  # type: ignore
    from PIL import Image

    vol.reload()
    ep_dir = EPISODES_DIR / episode_id
    kf_path = ep_dir / "keyframes" / f"shot{shot_id}.jpg"
    clips_dir = ep_dir / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)
    out_path = clips_dir / f"shot{shot_id}_silent.mp4"

    # Pitfall #4: Never leave "photorealistic" in negative_prompt for liveaction mode
    neg_prompt = NEGATIVE_PROMPT_LIVEACTION if mode == "liveaction" else NEGATIVE_PROMPT_ANIME
    image = Image.open(kf_path).convert("RGB").resize((MASTER_W_16X9, MASTER_H_16X9))

    pipe = WanImageToVideoPipeline.from_pretrained(MODEL_WAN_TI2V_5B, torch_dtype=torch.bfloat16)
    pipe.to("cuda")

    # Wan2.2 requires num_frames = 4k + 1
    raw_frames = int(round(duration_sec * MASTER_FPS))
    num_frames = max(49, ((raw_frames - 1) // 4) * 4 + 1)

    gen = torch.Generator(device="cuda").manual_seed(seed)
    frames = pipe(
        image=image,
        prompt=prompt,
        negative_prompt=neg_prompt,
        height=MASTER_H_16X9,
        width=MASTER_W_16X9,
        num_frames=num_frames,
        num_inference_steps=30,
        guidance_scale=5.0,
        generator=gen,
    ).frames[0]

    export_to_video(frames, str(out_path), fps=MASTER_FPS)
    vol.commit()
    return str(out_path)


# ---------------------------------------------------------------------------
# Stage 5: 4-Core CPU Master Assembly (~$0.01, ~1 min, 16:9 + 9:16 dual output)
# ---------------------------------------------------------------------------
@app.function(
    image=assemble_image,
    cpu=4.0,
    memory=8192,
    volumes={str(VOL_MOUNT): vol},
    timeout=900,
)
def assemble_episode(script_dict: dict[str, Any]) -> dict[str, str]:
    """Assemble dual 16:9 + 9:16 broadcast MP4 masters on 4-Core CPU ($0.01)."""
    vol.reload()
    script = EpisodeScript.from_dict(script_dict)
    voice_cfg = VOICE_REFS[script.lang]
    ep_dir = EPISODES_DIR / script.episode_id
    clips_dir = ep_dir / "clips"
    vo_dir = ep_dir / voice_cfg["vo_subdir"]
    final_dir = ep_dir / "final"
    final_dir.mkdir(parents=True, exist_ok=True)

    work_dir = Path("/tmp") / f"assemble_{script.episode_id}"
    work_dir.mkdir(parents=True, exist_ok=True)

    date_tag = script.publish_date or datetime.now().strftime("%Y%m%d")
    out_16x9 = final_dir / f"{script.episode_id}_16x9_{date_tag}.mp4"
    out_9x16 = final_dir / f"{script.episode_id}_9x16_{date_tag}.mp4"

    # 1. Normalize each shot to 1248x704@24fps (and optional Kuchipaku v4 in anime mode)
    norm_16x9_clips: list[Path] = []
    norm_9x16_clips: list[Path] = []
    shot_vo_paths: list[Path] = []
    shot_durations: list[float] = []
    shot_vo_delays: list[float] = []

    for shot in script.shots:
        raw_clip = clips_dir / shot.clip_name
        vo_path = vo_dir / f"shot{shot.shot_id}{voice_cfg['vo_suffix']}"
        if not raw_clip.exists():
            raise FileNotFoundError(f"Missing rendered clip: {raw_clip}")
        if not vo_path.exists():
            raise FileNotFoundError(f"Missing voiceover WAV: {vo_path}")

        src_dur = probe_duration_sec(raw_clip)
        vo_dur = probe_duration_sec(vo_path)
        delay = vo_delay_for_shot(shot.native_s2v)
        if shot.shot_id == script.shots[0].shot_id and not shot.native_s2v:
            delay = max(delay, COVER_TRANSITION_SEC + 0.10)
        tail_pad = 0.65 if shot.end_card else 0.45
        target_dur = max(vo_dur + delay + tail_pad, src_dur if shot.native_s2v else shot.duration_sec)

        vf_16x9 = build_16x9_normalize_vf(
            target_duration_sec=target_dur,
            native_s2v=shot.native_s2v,
            source_duration_sec=src_dur,
        )
        c16_pre = work_dir / f"shot{shot.shot_id}_pre24.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(raw_clip),
                "-vf",
                vf_16x9,
                "-an",
                "-c:v",
                "libx264",
                "-crf",
                "16",
                "-preset",
                "fast",
                "-pix_fmt",
                "yuv420p",
                str(c16_pre),
            ],
            check=True,
        )

        # Apply Zero-GPU Kuchipaku v4 AFTER 24fps CFR normalization so lip-sync matches full VO timeline!
        c16 = work_dir / f"shot{shot.shot_id}_base24.mp4"
        if script.mode == "anime" and not shot.native_s2v and shot.kuchipaku_mouth_box is not None:
            from koko_studio.kuchipaku import apply_kuchipaku_v4

            kuchi_raw = work_dir / f"shot{shot.shot_id}_kuchipaku.mp4"
            apply_kuchipaku_v4(
                in_video=c16_pre,
                vo_wav=vo_path,
                sprites_npz=MOUTH_SPRITES_PATH if MOUTH_SPRITES_PATH.exists() else None,
                out_video=kuchi_raw,
                mouth_box=shot.kuchipaku_mouth_box,
                base_tilt_deg=shot.kuchipaku_base_tilt_deg,
                vo_delay_sec=delay,
                use_watercolor_style=True,
            )
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-i",
                    str(kuchi_raw),
                    "-an",
                    "-c:v",
                    "libx264",
                    "-crf",
                    "16",
                    "-preset",
                    "fast",
                    "-pix_fmt",
                    "yuv420p",
                    str(c16),
                ],
                check=True,
            )
        else:
            c16 = c16_pre

        vf_9x16 = build_9x16_crop_vf(shot.pan_9x16, target_dur)
        c9 = work_dir / f"shot{shot.shot_id}_9x16.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(c16),
                "-vf",
                vf_9x16,
                "-an",
                "-c:v",
                "libx264",
                "-crf",
                "16",
                "-preset",
                "fast",
                "-pix_fmt",
                "yuv420p",
                str(c9),
            ],
            check=True,
        )

        norm_16x9_clips.append(c16)
        norm_9x16_clips.append(c9)
        shot_vo_paths.append(vo_path)
        shot_durations.append(target_dur)
        shot_vo_delays.append(delay)

    # 2. Bright Frame-0 Cover from shot1_base24.mp4 Frame 0 (zero double-eye ghosting!)
    cover_16_img = work_dir / "cover_16x9.png"
    cover_9_img = work_dir / "cover_9x16.png"
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(norm_16x9_clips[0]), "-vframes", "1", str(cover_16_img)],
        check=True,
    )
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(norm_9x16_clips[0]), "-vframes", "1", str(cover_9_img)],
        check=True,
    )

    cover_16_mp4 = work_dir / "cover_16x9.mp4"
    cover_9_mp4 = work_dir / "cover_9x16.mp4"
    for img_p, vid_p in [(cover_16_img, cover_16_mp4), (cover_9_img, cover_9_mp4)]:
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-loop",
                "1",
                "-i",
                str(img_p),
                "-t",
                f"{COVER_DURATION_SEC:.3f}",
                "-r",
                str(MASTER_FPS),
                "-c:v",
                "libx264",
                "-crf",
                "16",
                "-preset",
                "fast",
                "-pix_fmt",
                "yuv420p",
                str(vid_p),
            ],
            check=True,
        )

    # 3. Compute exact timeline offsets (Cover -> xfade 1.20s -> Shot 1 -> xfade 0.35s -> ...)
    shot_starts: list[float] = []
    cur_t = COVER_DURATION_SEC - COVER_TRANSITION_SEC
    for idx, dur in enumerate(shot_durations):
        shot_starts.append(cur_t)
        if idx < len(shot_durations) - 1:
            cur_t += dur - SHOT_XFADE_SEC
        else:
            cur_t += dur
    total_dur = cur_t

    # 4. Build composite voiceover track aligned to exact shot_starts + vo_delay
    vo_mix_wav = work_dir / "vo_timeline.wav"
    vo_cmd = ["ffmpeg", "-y"]
    for vp in shot_vo_paths:
        vo_cmd += ["-i", str(vp)]
    vo_filters: list[str] = []
    vo_labels: list[str] = []
    for i, (st, dly) in enumerate(zip(shot_starts, shot_vo_delays)):
        ms = int(round((st + dly) * 1000))
        vo_filters.append(f"[{i}:a]adelay={ms}|{ms},apad=whole_dur={total_dur:.3f}[v{i}]")
        vo_labels.append(f"[v{i}]")
    vo_filters.append(
        f"{''.join(vo_labels)}amix=inputs={len(vo_labels)}:duration=longest:normalize=0,"
        f"atrim=0:{total_dur:.3f}[vo_all]"
    )
    subprocess.run(
        vo_cmd
        + [
            "-filter_complex",
            ";".join(vo_filters),
            "-map",
            "[vo_all]",
            "-ar",
            "48000",
            "-ac",
            "2",
            str(vo_mix_wav),
        ],
        check=True,
    )

    # 5. Sidechain-ducked BGM + -14 LUFS broadcast master audio
    bgm_path = ep_dir / script.bgm.filename
    master_audio = work_dir / "master_audio.wav"
    if bgm_path.exists():
        mix_fc = build_sidechain_mix_filter(
            vo_input_idx=0,
            bgm_input_idx=1,
            total_duration_sec=total_dur,
            bgm_volume=script.bgm.volume,
        )
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(vo_mix_wav),
                "-i",
                str(bgm_path),
                "-filter_complex",
                mix_fc,
                "-map",
                "[aout]",
                "-ar",
                "48000",
                "-ac",
                "2",
                str(master_audio),
            ],
            check=True,
        )
    else:
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(vo_mix_wav), "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", str(master_audio)],
            check=True,
        )

    # 6. Build ASS subtitles (16:9 & 9:16) with high-impact Frame-0 thumbnail cover
    cover_raw = (script.subtitle_cover_tc or script.title_tc).strip()
    cover_lines = [ln.strip() for ln in cover_raw.replace("\\N", "\n").splitlines() if ln.strip()]
    sub_events: list[SubtitleEvent] = []
    if len(cover_lines) >= 2:
        sub_events.append(SubtitleEvent(0.0, COVER_DURATION_SEC, cover_lines[0], style="CoverTop"))
        sub_events.append(SubtitleEvent(0.0, COVER_DURATION_SEC, cover_lines[1], style="CoverBottom"))
    elif cover_lines:
        sub_events.append(SubtitleEvent(0.0, COVER_DURATION_SEC, cover_lines[0], style="CoverTop"))
    if script.end_card_title_tc:
        credit = (
            f"{script.end_card_title_tc} · {script.end_card_cta_tc}"
            if script.end_card_cta_tc
            else script.end_card_title_tc
        )
        sub_events.append(SubtitleEvent(0.0, COVER_DURATION_SEC, credit, style="CoverSub"))
    for shot, st, dly, vp in zip(script.shots, shot_starts, shot_vo_delays, shot_vo_paths):
        vdur = probe_duration_sec(vp)
        sub_events.append(
            SubtitleEvent(
                start_sec=st + dly,
                end_sec=st + dly + vdur + 0.15,
                text_tc=shot.subtitle_tc,
                style="Default",
            )
        )

    ass_16 = work_dir / "subs_16x9.ass"
    ass_9 = work_dir / "subs_9x16.ass"
    ass_16.write_text(build_ass_subtitles(sub_events, aspect="16x9"), encoding="utf-8")
    ass_9.write_text(build_ass_subtitles(sub_events, aspect="9x16"), encoding="utf-8")

    # 7. Xfade video chains + burn ASS + mux audio + faststart
    for aspect_name, cover_vid, shot_vids, ass_path, out_mp4 in [
        ("16x9", cover_16_mp4, norm_16x9_clips, ass_16, out_16x9),
        ("9x16", cover_9_mp4, norm_9x16_clips, ass_9, out_9x16),
    ]:
        all_vids = [cover_vid] + shot_vids
        cmd = ["ffmpeg", "-y"]
        for v in all_vids:
            cmd += ["-i", str(v)]
        audio_idx = len(all_vids)
        cmd += ["-i", str(master_audio)]

        xf_filters: list[str] = []
        for idx in range(len(all_vids)):
            xf_filters.append(f"[{idx}:v]setpts=PTS-STARTPTS,fps={MASTER_FPS},format=yuv420p[vin{idx}]")

        prev_label = "[vin0]"
        offset = COVER_DURATION_SEC - COVER_TRANSITION_SEC
        for idx in range(1, len(all_vids)):
            dur_xf = COVER_TRANSITION_SEC if idx == 1 else SHOT_XFADE_SEC
            out_label = f"[vx{idx}]"
            xf_filters.append(
                f"{prev_label}[vin{idx}]xfade=transition=fade:duration={dur_xf:.3f}:offset={offset:.3f}{out_label}"
            )
            prev_label = out_label
            if idx < len(all_vids) - 1:
                offset += shot_durations[idx - 1] - SHOT_XFADE_SEC

        xf_filters.append(f"{prev_label}ass='{ass_path}'[vfinal]")
        subprocess.run(
            cmd
            + [
                "-filter_complex",
                ";".join(xf_filters),
                "-map",
                "[vfinal]",
                "-map",
                f"{audio_idx}:a",
                "-c:v",
                "libx264",
                "-profile:v",
                "main",
                "-level",
                "4.0",
                "-pix_fmt",
                "yuv420p",
                "-crf",
                "18",
                "-preset",
                "medium",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-movflags",
                "+faststart",
                str(out_mp4),
            ],
            check=True,
        )
        print(f"[ASSEMBLE] Exported {aspect_name}: {out_mp4}")

    vol.commit()
    return {"16x9": str(out_16x9), "9x16": str(out_9x16)}


# ---------------------------------------------------------------------------
# Unified CLI Entrypoint
# ---------------------------------------------------------------------------
def _parse_shot_filter(shots_arg: str, all_ids: list[int]) -> set[int]:
    if not shots_arg.strip():
        return set(all_ids)
    return {int(x.strip()) for x in shots_arg.split(",") if x.strip()}


def _download_vol_path(remote_rel: str, local_dest: Path) -> None:
    if "." not in local_dest.name:
        # Directory download: modal volume get places folder inside local_dest.parent
        local_dest.parent.mkdir(parents=True, exist_ok=True)
        dest_arg = str(local_dest.parent)
    else:
        local_dest.parent.mkdir(parents=True, exist_ok=True)
        dest_arg = str(local_dest)
    subprocess.run(
        ["modal", "volume", "get", VOLUME_NAME, remote_rel, dest_arg, "--force"],
        check=False,
    )


@app.local_entrypoint()
def main(
    episode: str,
    stage: str = "all",
    shots: str = "",
    seed_offset: int = 0,
    reassemble_only: bool = False,
    download: bool = False,
) -> None:
    """Unified KoKo Studio v5 entrypoint.

    Examples:
        modal run studio.py --episode episodes/ep07_template --stage keyframes --download
        modal run studio.py --episode episodes/ep07_template --stage audio --download
        modal run studio.py --episode episodes/ep07_template --stage render
        modal run studio.py --episode episodes/ep07_template --reassemble-only --download
    """
    ep_path = Path(episode)
    script = EpisodeScript.load(ep_path)
    warnings = script.validate()
    for w in warnings:
        print(f"[QA WARNING] {w}")

    if reassemble_only:
        stage = "assemble"

    selected_ids = _parse_shot_filter(shots, [s.shot_id for s in script.shots])
    selected_shots = [s for s in script.shots if s.shot_id in selected_ids]
    print(
        f"=== KoKo Studio v5 | episode={script.episode_id} | mode={script.mode} | "
        f"lang={script.lang} | stage={stage} | shots={sorted(selected_ids)} ==="
    )

    ep_dir = ep_path if ep_path.is_dir() else ep_path.parent
    review_dir = ep_dir / "review"

    # --- Stage 2: Keyframes (Gate 1) ---
    if stage in ("all", "keyframes"):
        base_shots = [
            s for s in selected_shots
            if not s.use_char_ref and (not s.use_face_lock or s.shot_id == script.hero_ref_shot)
        ]
        edit_shots = [
            s for s in selected_shots
            if s.use_char_ref or (s.use_face_lock and s.shot_id != script.hero_ref_shot)
        ]

        if base_shots:
            handles = [
                generate_base_keyframe.spawn(
                    script.episode_id, s.shot_id, s.keyframe_prompt, s.seed + seed_offset
                )
                for s in base_shots
            ]
            for h in handles:
                print(f"[KEYFRAME BASE] {h.get()}")

        if edit_shots:
            handles = [
                generate_facelock_keyframe.spawn(
                    script.episode_id,
                    s.shot_id,
                    script.hero_ref_shot,
                    s.face_edit_prompt or s.keyframe_prompt,
                    s.seed + seed_offset,
                    s.use_char_ref,
                )
                for s in edit_shots
            ]
            for h in handles:
                print(f"[KEYFRAME FACE-LOCK] {h.get()}")

        if download:
            _download_vol_path(f"episodes/{script.episode_id}/keyframes", review_dir / "keyframes")

    # --- Stage 3: Audio (Gate 2) ---
    if stage in ("all", "audio"):
        tts_items = [
            {
                "shot_id": s.shot_id,
                "subtitle_tc": s.subtitle_tc,
                "tts_text": s.tts_text,
                "emotion": s.emotion,
            }
            for s in selected_shots
        ]
        tts_handle = generate_voiceovers.spawn(script.episode_id, script.lang, tts_items)
        bgm_handle = None
        if not shots.strip():
            bgm_handle = generate_bgm.spawn(
                script.episode_id,
                script.bgm.filename,
                script.bgm.build_prompt(),
                script.bgm.duration_sec,
                script.bgm.seed + seed_offset,
                script.bgm.steps,
            )
        print(f"[TTS DONE] {tts_handle.get()}")
        if bgm_handle is not None:
            print(f"[BGM DONE] {bgm_handle.get()}")

        if download:
            vo_sub = VOICE_REFS[script.lang]["vo_subdir"]
            _download_vol_path(f"episodes/{script.episode_id}/{vo_sub}", review_dir / vo_sub)
            _download_vol_path(
                f"episodes/{script.episode_id}/{script.bgm.filename}",
                review_dir / script.bgm.filename,
            )

    # --- Stage 4: Parallel Video Rendering (S2V 14B + TI2V 5B) ---
    if stage in ("all", "render"):
        handles = []
        for s in selected_shots:
            if s.native_s2v and script.mode == "liveaction":
                handles.append(
                    (
                        f"S2V shot{s.shot_id}",
                        render_s2v_shot.spawn(
                            script.episode_id,
                            s.shot_id,
                            script.lang,
                            s.video_prompt,
                            s.end_card,
                            s.seed + seed_offset,
                        ),
                    )
                )
            else:
                handles.append(
                    (
                        f"TI2V shot{s.shot_id}",
                        render_ti2v_shot.spawn(
                            script.episode_id,
                            s.shot_id,
                            script.mode,
                            s.video_prompt,
                            s.duration_sec,
                            s.seed + seed_offset,
                        ),
                    )
                )
        for label, h in handles:
            print(f"[RENDER DONE] {label} -> {h.get()}")

    # --- Stage 5: CPU Master Assembly (Gate 3) ---
    if stage in ("all", "assemble"):
        with (ep_path / "script.json" if ep_path.is_dir() else ep_path).open("r", encoding="utf-8") as f:
            raw_script = json.load(f)
        result = assemble_episode.remote(raw_script)
        print(f"[MASTER 16:9] {result['16x9']}")
        print(f"[MASTER 9:16] {result['9x16']}")

        if download:
            _download_vol_path(f"episodes/{script.episode_id}/final", review_dir / "final")

    # --- Stage 6: Automated QA Gate (CPU) ---
    if stage == "qa":
        with (ep_path / "script.json" if ep_path.is_dir() else ep_path).open("r", encoding="utf-8") as f:
            raw_script = json.load(f)
        report = run_qa_gate.remote(raw_script)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        if not report["all_passed"]:
            raise SystemExit(1)


@app.function(
    image=assemble_image,
    cpu=2.0,
    memory=4096,
    volumes={str(VOL_MOUNT): vol},
    timeout=600,
)
def run_qa_gate(script_dict: dict[str, Any]) -> dict[str, Any]:
    """Run Automated QA checks across Gate 1 (Keyframes), Gate 2 (Audio), and Gate 3 (Finals)."""
    from koko_studio.qa_gate import check_audio_wav, check_keyframe_image, check_master_mp4

    vol.reload()
    script = EpisodeScript.from_dict(script_dict)
    voice_cfg = VOICE_REFS[script.lang]
    ep_dir = EPISODES_DIR / script.episode_id
    date_tag = script.publish_date or datetime.now().strftime("%Y%m%d")

    kf_results = [
        check_keyframe_image(ep_dir / "keyframes" / s.keyframe_name) for s in script.shots
    ]
    audio_results = [
        check_audio_wav(
            ep_dir / voice_cfg["vo_subdir"] / f"shot{s.shot_id}{voice_cfg['vo_suffix']}",
            expected_text=s.tts_text or s.subtitle_tc,
            lang=script.lang,
        )
        for s in script.shots
    ]
    final_results = [
        check_master_mp4(ep_dir / "final" / f"{script.episode_id}_16x9_{date_tag}.mp4", "16x9"),
        check_master_mp4(ep_dir / "final" / f"{script.episode_id}_9x16_{date_tag}.mp4", "9x16"),
    ]
    all_passed = all(r["ok"] for r in kf_results + audio_results + final_results)
    return {
        "episode_id": script.episode_id,
        "all_passed": all_passed,
        "gate1_keyframes": kf_results,
        "gate2_audio": audio_results,
        "gate3_finals": final_results,
    }
