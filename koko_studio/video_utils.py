"""Video geometry, S2V num_clip calculation, Frame-0 cover, and 9:16 smart framing."""

from __future__ import annotations

import math

from koko_studio.config import (
    CROP_W_9X16,
    MASTER_FPS,
    MASTER_H_16X9,
    MASTER_W_16X9,
    NON_S2V_VO_DELAY_SEC,
    OUT_H_9X16,
    OUT_W_9X16,
    S2V_VO_DELAY_SEC,
)
from koko_studio.schema import PanType


def compute_s2v_num_clip(vo_dur_sec: float, end_card: bool = False) -> int:
    """Compute Wan2.2-S2V-14B --num_clip to prevent >5s audio truncation (Spec Pitfall #3).

    Exact formula from v5 spec Section 3.4:
        num_clip = max(min_clips, min(2, math.ceil((vo_dur + 0.45) / 5.0)))
    """
    min_clips = 2 if (end_card or vo_dur_sec > 4.6) else 1
    return max(min_clips, min(2, math.ceil((vo_dur_sec + 0.45) / 5.0)))


def vo_delay_for_shot(native_s2v: bool) -> float:
    """Return exact VO delay: 0.00s for native S2V (1.0x sync), 0.22s for non-S2V."""
    return S2V_VO_DELAY_SEC if native_s2v else NON_S2V_VO_DELAY_SEC


def build_16x9_normalize_vf(
    target_duration_sec: float,
    native_s2v: bool,
    source_duration_sec: float,
) -> str:
    """Build 16:9 normalization video filter preserving 1.0x speed for S2V shots.

    Spec Section 3.5.1:
    - Scale 832x448 -> 1248x704 using force_original_aspect_ratio=increase + crop
      (prevents 4% vertical facial stretch).
    - NEVER apply setpts slowdown to native_s2v shots; pad tail with tpad=stop_mode=clone.
    """
    scale_crop = (
        f"scale={MASTER_W_16X9}:{MASTER_H_16X9}:"
        f"force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop={MASTER_W_16X9}:{MASTER_H_16X9},fps={MASTER_FPS},setsar=1"
    )
    if native_s2v:
        pad_sec = max(0.0, target_duration_sec - source_duration_sec)
        if pad_sec > 0.01:
            return f"{scale_crop},tpad=stop_mode=clone:stop_duration={pad_sec:.3f},trim=0:{target_duration_sec:.3f},setpts=PTS-STARTPTS"
        return f"{scale_crop},trim=0:{target_duration_sec:.3f},setpts=PTS-STARTPTS"

    # Non-S2V (b-roll / food / anime): gentle speed-fit allowed up to 1.25x slow, else tpad
    if source_duration_sec > 0 and target_duration_sec > source_duration_sec:
        ratio = min(1.25, target_duration_sec / source_duration_sec)
        stretched = source_duration_sec * ratio
        pad_sec = max(0.0, target_duration_sec - stretched) + 0.5
        parts = [scale_crop, f"setpts={ratio:.4f}*PTS", f"fps={MASTER_FPS}"]
        parts.append(f"tpad=stop_mode=clone:stop_duration={pad_sec:.3f}")
        parts.append(f"trim=0:{target_duration_sec:.3f},setpts=PTS-STARTPTS,fps={MASTER_FPS}")
        return ",".join(parts)

    return f"{scale_crop},trim=0:{target_duration_sec:.3f},setpts=PTS-STARTPTS,fps={MASTER_FPS}"


def build_9x16_crop_vf(pan_mode: PanType, shot_duration_sec: float) -> str:
    """Build 9:16 smart crop/pan filter from 1248x704 source (Spec Section 3.5.3).

    Crop width = 396 (396x704 = exact 9:16), then Lanczos upscale to 720x1280.
    """
    dur = max(0.5, float(shot_duration_sec))
    cw = CROP_W_9X16
    ch = MASTER_H_16X9

    if pan_mode == "center":
        x_expr = f"(iw-{cw})/2"
    elif pan_mode == "left_focus":
        x_expr = f"(iw-{cw})*0.20"
    elif pan_mode == "right_focus":
        x_expr = f"(iw-{cw})*0.80"
    elif pan_mode == "pan_left_to_right":
        x_expr = f"(iw-{cw})*min(1,t/{dur:.3f})"
    elif pan_mode == "pan_right_to_left":
        x_expr = f"(iw-{cw})*(1-min(1,t/{dur:.3f}))"
    else:
        raise ValueError(f"Unsupported pan_9x16 mode: {pan_mode}")

    return f"crop={cw}:{ch}:'{x_expr}':0,scale={OUT_W_9X16}:{OUT_H_9X16}:flags=lanczos,setsar=1"
