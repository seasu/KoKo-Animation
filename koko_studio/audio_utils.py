"""Audio post-processing, warm-voice EQ, and sidechain BGM ducking utilities."""

from __future__ import annotations

import subprocess
from pathlib import Path

from koko_studio.config import (
    BGM_PRE_FILTER,
    BGM_SIDECHAIN_FILTER,
    LOUDNORM_FILTER,
    WARM_VOICE_EQ_FILTER,
)


def probe_duration_sec(media_path: str | Path) -> float:
    """Return exact duration in seconds using ffprobe."""
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(media_path),
    ]
    out = subprocess.check_output(cmd, text=True).strip()
    return float(out)


def apply_warm_voice_eq(in_wav: str | Path, out_wav: str | Path, sample_rate: int = 24000) -> None:
    """Apply the v5 warm-voice EQ chain (Spec Section 3.2) with zero pitch shift."""
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(in_wav),
        "-af",
        WARM_VOICE_EQ_FILTER,
        "-ar",
        str(sample_rate),
        "-ac",
        "1",
        str(out_wav),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def build_sidechain_mix_filter(
    vo_input_idx: int,
    bgm_input_idx: int,
    total_duration_sec: float,
    bgm_volume: float = 0.22,
    fade_out_sec: float = 1.4,
) -> str:
    """Build FFmpeg filter_complex string for VO + sidechain-ducked BGM + -14 LUFS loudnorm."""
    fade_start = max(0.0, total_duration_sec - fade_out_sec)
    bgm_pre = BGM_PRE_FILTER.replace("volume=0.22", f"volume={bgm_volume:.3f}")
    return (
        f"[{vo_input_idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,"
        f"asplit=2[vo_main][vo_sc];"
        f"[{bgm_input_idx}:a]aloop=loop=-1:size=2e+09,"
        f"atrim=0:{total_duration_sec:.3f},"
        f"aformat=sample_rates=48000:channel_layouts=stereo,"
        f"{bgm_pre},"
        f"afade=t=out:st={fade_start:.3f}:d={fade_out_sec:.3f}[bgm_pre];"
        f"[bgm_pre][vo_sc]{BGM_SIDECHAIN_FILTER}[bgm_ducked];"
        f"[vo_main][bgm_ducked]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,"
        f"{LOUDNORM_FILTER}[aout]"
    )
