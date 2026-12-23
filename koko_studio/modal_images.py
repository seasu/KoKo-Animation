"""Zero-Rebuild Cache Discipline Modal Image definitions (Spec Section 1).

Keep each stage's pip_install list stable and separate so Modal caches each layer
independently and never triggers unnecessary container rebuilds.
"""

from __future__ import annotations

import modal

from koko_studio.config import HF_CACHE_DIR

COMMON_ENV = {
    "HF_HOME": str(HF_CACHE_DIR),
    "HF_HUB_ENABLE_HF_TRANSFER": "1",
    "TOKENIZERS_PARALLELISM": "false",
}

# 1. Keyframes & Face-Locking (Z-Image-Turbo + Qwen-Image-Edit)
keyframe_image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("git", "libgl1", "libglib2.0-0")
    .pip_install(
        "torch==2.6.0",
        "torchvision==0.21.0",
        "diffusers>=0.33.0",
        "transformers>=4.49.0",
        "accelerate>=1.3.0",
        "safetensors>=0.5.0",
        "sentencepiece",
        "protobuf",
        "pillow>=11.0.0",
        "huggingface_hub>=0.28.0",
        "hf_transfer",
    )
    .env(COMMON_ENV)
    .add_local_python_source("koko_studio")
)

# 2. Voice Cloning (Qwen3-TTS-12Hz-1.7B-Base + Warm-Voice EQ)
tts_image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("ffmpeg", "sox", "libsndfile1", "git")
    .pip_install(
        "torch==2.6.0",
        "torchaudio==2.6.0",
        "qwen-tts",
        "soundfile",
        "scipy",
        "numpy",
        "opencc-python-reimplemented",
        "huggingface_hub>=0.28.0",
        "hf_transfer",
    )
    .env(COMMON_ENV)
    .add_local_python_source("koko_studio")
)

# 3. B-Roll / Anime Video (Wan2.2-TI2V-5B) + Solo-Instrument BGM (ACE-Step 1.5 XL Turbo)
video_bgm_image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("ffmpeg", "git", "libsndfile1")
    .pip_install(
        "torch==2.6.0",
        "torchvision==0.21.0",
        "torchaudio==2.6.0",
        "diffusers>=0.33.0",
        "transformers>=4.49.0",
        "accelerate>=1.3.0",
        "safetensors>=0.5.0",
        "ftfy",
        "sentencepiece",
        "protobuf",
        "imageio>=2.36.0",
        "imageio-ffmpeg>=0.5.1",
        "soundfile",
        "huggingface_hub>=0.28.0",
        "hf_transfer",
    )
    .env(COMMON_ENV)
    .add_local_python_source("koko_studio")
)

# 4. Live-Action S2V Lip-Sync (Wan2.2-S2V-14B with 4D PyTorch SDPA patch, NO flash-attn compile)
s2v_image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("ffmpeg", "git", "libsndfile1", "libgl1", "libglib2.0-0")
    .pip_install(
        "torch==2.6.0",
        "torchvision==0.21.0",
        "torchaudio==2.6.0",
        "diffusers>=0.33.0",
        "transformers>=4.49.0",
        "accelerate>=1.3.0",
        "easydict",
        "ftfy",
        "dashscope",
        "imageio>=2.36.0",
        "imageio-ffmpeg>=0.5.1",
        "opencv-python-headless",
        "librosa",
        "soundfile",
        "decord",
        "einops",
        "tqdm",
        "huggingface_hub>=0.28.0",
        "hf_transfer",
    )
    .run_commands(
        "git clone --depth 1 https://github.com/Wan-Video/Wan2.2.git /opt/Wan2.2",
    )
    .env({**COMMON_ENV, "PYTHONPATH": "/opt/Wan2.2"})
    .add_local_python_source("koko_studio")
)

# 5. 4-Core CPU Master Assembly + Zero-GPU Kuchipaku v4 (~$0.01 / run)
assemble_image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install(
        "ffmpeg",
        "fonts-noto-cjk",
        "fontconfig",
        "libass9",
        "libsndfile1",
        "libgl1",
        "libglib2.0-0",
    )
    .pip_install(
        "opencv-python-headless",
        "scipy",
        "numpy",
        "soundfile",
    )
    .run_commands("fc-cache -fv")
    .env(COMMON_ENV)
    .add_local_python_source("koko_studio")
)
