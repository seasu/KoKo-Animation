"""Automated QA Gates (Gate 1 Keyframes, Gate 2 Audio + Whisper, Gate 3 Master MP4)."""

from __future__ import annotations

import json
import subprocess
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

from koko_studio.config import (
    MASTER_H_16X9,
    MASTER_W_16X9,
    OUT_H_9X16,
    OUT_W_9X16,
)
from koko_studio.text_utils import prepare_tts_text


def text_similarity(expected: str, actual: str) -> float:
    """Compute normalized character similarity [0, 1] ignoring punctuation/spaces."""
    strip_chars = " ，。！？、：；「」『』（）()!?.,\n\t"
    a = "".join(ch for ch in expected if ch not in strip_chars)
    b = "".join(ch for ch in actual if ch not in strip_chars)
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a, b).ratio()


def check_keyframe_image(path: str | Path) -> dict[str, Any]:
    """Gate 1 check: verify file exists, 1248x704 dimensions, and non-black brightness."""
    p = Path(path)
    if not p.exists():
        return {"ok": False, "file": str(p), "error": "missing"}
    if p.stat().st_size < 10_000:
        return {"ok": False, "file": str(p), "error": f"too_small ({p.stat().st_size} bytes)"}

    try:
        from PIL import Image, ImageStat  # type: ignore

        with Image.open(p) as img:
            w, h = img.size
            mean_luma = float(ImageStat.Stat(img.convert("L")).mean[0])
    except Exception as exc:
        return {"ok": False, "file": str(p), "error": f"unreadable: {exc}"}

    issues: list[str] = []
    if (w, h) != (MASTER_W_16X9, MASTER_H_16X9):
        issues.append(f"unexpected_size={w}x{h} (expected {MASTER_W_16X9}x{MASTER_H_16X9})")
    if mean_luma < 12.0:
        issues.append(f"too_dark_luma={mean_luma:.1f}")

    return {
        "ok": len(issues) == 0,
        "file": str(p),
        "size": f"{w}x{h}",
        "mean_luma": round(mean_luma, 1),
        "issues": issues,
    }


def check_audio_wav(
    wav_path: str | Path,
    expected_text: str = "",
    lang: str = "zh-TW",
    whisper_model: Any | None = None,
) -> dict[str, Any]:
    """Gate 2 check: verify duration, peak clipping, silence, and optional Whisper back-transcription."""
    import numpy as np
    import soundfile as sf  # type: ignore

    p = Path(wav_path)
    if not p.exists():
        return {"ok": False, "file": str(p), "error": "missing"}

    audio, sr = sf.read(str(p), dtype="float32")
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    dur = len(audio) / float(sr) if sr > 0 else 0.0
    peak = float(np.max(np.abs(audio))) if len(audio) else 0.0
    rms = float(np.sqrt(np.mean(audio * audio))) if len(audio) else 0.0

    issues: list[str] = []
    if dur < 0.8:
        issues.append(f"too_short={dur:.2f}s")
    if dur > 9.5:
        issues.append(f"too_long_for_2clips={dur:.2f}s")
    if rms < 0.005:
        issues.append(f"near_silent_rms={rms:.4f}")
    if peak >= 0.995:
        issues.append(f"clipping_peak={peak:.3f}")

    transcript = ""
    similarity: float | None = None
    if whisper_model is not None and expected_text:
        lang_code = "zh" if lang == "zh-TW" else "ja"
        segments, _ = whisper_model.transcribe(str(p), language=lang_code, beam_size=3)
        transcript = "".join(seg.text for seg in segments).strip()
        norm_expected = prepare_tts_text(expected_text, lang=lang)
        norm_actual = prepare_tts_text(transcript, lang=lang)
        similarity = round(text_similarity(norm_expected, norm_actual), 3)
        if similarity < 0.65:
            issues.append(f"low_whisper_similarity={similarity:.2f} (heard='{transcript}')")

    return {
        "ok": len(issues) == 0,
        "file": str(p),
        "duration_sec": round(dur, 2),
        "rms": round(rms, 4),
        "peak": round(peak, 3),
        "transcript": transcript,
        "similarity": similarity,
        "issues": issues,
    }


def check_master_mp4(mp4_path: str | Path, aspect: str = "16x9") -> dict[str, Any]:
    """Gate 3 check: verify broadcast MP4 compliance via ffprobe (codec, pix_fmt, size, audio)."""
    p = Path(mp4_path)
    if not p.exists():
        return {"ok": False, "file": str(p), "error": "missing"}

    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(p),
    ]
    data = json.loads(subprocess.check_output(cmd, text=True))
    streams = data.get("streams", [])
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    issues: list[str] = []
    if v_stream is None:
        issues.append("missing_video_stream")
    else:
        exp_w, exp_h = (MASTER_W_16X9, MASTER_H_16X9) if aspect == "16x9" else (OUT_W_9X16, OUT_H_9X16)
        if (v_stream.get("width"), v_stream.get("height")) != (exp_w, exp_h):
            issues.append(f"size={v_stream.get('width')}x{v_stream.get('height')} expected={exp_w}x{exp_h}")
        if v_stream.get("codec_name") != "h264":
            issues.append(f"vcodec={v_stream.get('codec_name')}")
        if v_stream.get("pix_fmt") != "yuv420p":
            issues.append(f"pix_fmt={v_stream.get('pix_fmt')}")

    if a_stream is None:
        issues.append("missing_audio_stream")
    elif a_stream.get("codec_name") != "aac":
        issues.append(f"acodec={a_stream.get('codec_name')}")

    dur = float(data.get("format", {}).get("duration", 0.0))
    if dur < 3.0:
        issues.append(f"short_duration={dur:.2f}s")

    return {
        "ok": len(issues) == 0,
        "file": str(p),
        "aspect": aspect,
        "duration_sec": round(dur, 2),
        "issues": issues,
    }
