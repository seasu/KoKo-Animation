"""Centralized configuration for KoKo Studio Pipeline v5."""

from pathlib import Path

APP_NAME = "koko-studio-v5"
VOLUME_NAME = "anime-studio-cache"
VOL_MOUNT = Path("/vol")
HF_CACHE_DIR = VOL_MOUNT / "hf_cache"
VOICES_DIR = VOL_MOUNT / "voices"
EPISODES_DIR = VOL_MOUNT / "episodes"

# Model IDs matching existing /vol/hf_cache/hub entries
MODEL_Z_IMAGE_TURBO = "Tongyi-MAI/Z-Image-Turbo"
MODEL_QWEN_IMAGE_EDIT = "Qwen/Qwen-Image-Edit"
MODEL_QWEN3_TTS_BASE = "Qwen/Qwen3-TTS-12Hz-1.7B-Base"
MODEL_ACE_STEP_TURBO = "ACE-Step/acestep-v15-xl-turbo-diffusers"
MODEL_WAN_TI2V_5B = "Wan-AI/Wan2.2-TI2V-5B-Diffusers"
MODEL_WAN_S2V_14B = "Wan-AI/Wan2.2-S2V-14B"
WAN_S2V_LOCAL_DIR = HF_CACHE_DIR / "Wan2.2-S2V-14B"

# Voice reference defaults on /vol/voices/
VOICE_REFS = {
    "zh-TW": {
        "wav": VOICES_DIR / "koko_tw_v1_ref.wav",
        "txt": VOICES_DIR / "koko_tw_v1_ref.txt",
        "language": "Chinese",
        "vo_subdir": "vo_tw",
        "vo_suffix": "_tw.wav",
    },
    "ja-JP": {
        "wav": VOICES_DIR / "koko_jp_v1_ref.wav",
        "txt": VOICES_DIR / "koko_jp_v1_ref.txt",
        "language": "Japanese",
        "vo_subdir": "vo_jp",
        "vo_suffix": "_jp.wav",
    },
}

MOUTH_SPRITES_PATH = VOICES_DIR / "koko_mouth_sprites.npz"
CHAR_REF_PATH = VOICES_DIR / "koko_char_ref.jpg"

# Canonical KoKo visual prompts derived from assets/koko_char_ref.jpg
KOKO_VISUAL_PROMPT_ANIME = (
    "warm golden-hour Japanese 2D anime illustration, soft delicate hand-drawn ink outlines, "
    "gentle cel shading, cute 17yo calico cat-ear girl KoKo, fluffy tricolor bob hair "
    "(warm orange-ginger on left side, creamy white center bangs with small ahoge, "
    "dark chocolate brown on right side), matching calico cat ears (orange left ear, "
    "dark brown right ear, soft pink inner ears), warm golden-amber eyes, soft rosy blush, "
    "calico cat tail with dark brown tip, wearing oversized cream cable-knit sweater, "
    "terracotta red knit scarf with fringe, brown pleated skirt"
)
KOKO_VISUAL_PROMPT_LIVEACTION = (
    "Japanese live-action cinema, 50mm f/1.2, soft luminous skin, baby-face 17yo East Asian girl "
    "with rounded fluffy calico cat ears (orange-ginger left ear, dark brown right ear) and "
    "subtle calico-highlighted warm chestnut bob hair, warm amber eyes, wearing oversized cream "
    "cable-knit sweater and terracotta red knit scarf, warm golden-hour bokeh, 35mm film grain"
)


def resolve_voice_ref(lang: str, emotion: str = "default") -> tuple[Path, Path]:
    """Resolve Emotion-Indexed Reference Bank WAV/TXT with fallback to default ref."""
    cfg = VOICE_REFS[lang]
    base_wav: Path = cfg["wav"]
    base_txt: Path = cfg["txt"]
    emo = (emotion or "default").strip().lower()
    if emo and emo != "default":
        emo_wav = base_wav.with_name(f"{base_wav.stem}_{emo}{base_wav.suffix}")
        emo_txt = base_txt.with_name(f"{base_txt.stem}_{emo}{base_txt.suffix}")
        if emo_wav.exists():
            return emo_wav, emo_txt
    return base_wav, base_txt

# Video & Audio Master Specs
MASTER_W_16X9 = 1248
MASTER_H_16X9 = 704
MASTER_FPS = 24
CROP_W_9X16 = 396  # 396 / 704 = 9 / 16 exact
OUT_W_9X16 = 720
OUT_H_9X16 = 1280

COVER_DURATION_SEC = 1.65
COVER_TRANSITION_SEC = 1.20
SHOT_XFADE_SEC = 0.35
NON_S2V_VO_DELAY_SEC = 0.22
S2V_VO_DELAY_SEC = 0.00

# Pitfall #4: Mode-specific TI2V negative prompts
NEGATIVE_PROMPT_LIVEACTION = (
    "anime, cartoon, 3D CGI, illustration, people, hands, fingers, "
    "chopsticks, camera, tripod, blurry, low quality, watermark, text"
)
NEGATIVE_PROMPT_ANIME = (
    "photorealistic, 3D CGI, live action, blurry, bad anatomy, "
    "extra fingers, watermark, text, distorted face"
)

# Pitfall #1: Forbidden camera model keywords in food/b-roll keyframe prompts
FORBIDDEN_CAMERA_KEYWORDS = (
    "arri",
    "alexa",
    "red raptor",
    "red komodo",
    "sony fx",
    "sony a7",
    "canon eos",
    "nikon z",
    "blackmagic",
    "tripod",
    "dslr",
)

# Exact Warm-Voice EQ chain from v5 spec (Section 3.2)
WARM_VOICE_EQ_FILTER = (
    "highpass=f=85,"
    "equalizer=f=240:t=q:w=1.1:g=2.0,"
    "equalizer=f=3400:t=q:w=1.4:g=-2.8,"
    "equalizer=f=5200:t=q:w=1.6:g=-1.8,"
    "treble=g=1.2:f=10500,"
    "lowpass=f=11500"
)

# BGM mix & sidechain ducking specs (Section 3.3)
BGM_PRE_FILTER = "lowpass=f=6800,equalizer=f=2400:t=q:w=1.2:g=-3.5,volume=0.22"
BGM_SIDECHAIN_FILTER = "sidechaincompress=threshold=0.015:ratio=5.0:attack=20:release=450"
LOUDNORM_FILTER = "loudnorm=I=-14:TP=-1.5:LRA=11"
