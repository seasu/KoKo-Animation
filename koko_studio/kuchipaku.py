"""Zero-GPU Real-Art Kuchipaku v4 — CPU OpenCV Anime Lip-Sync Engine (Spec Section 4).

Pipeline:
1. Load pre-extracted real-art 3-state mouth sprites (`/vol/voices/koko_mouth_sprites.npz`:
   closed, half_open, wide_open RGBA crops).
2. Skin-Plane Erase: fit a 2D linear RGB gradient plane to clean skin pixels around the
   mouth (excluding dark ink hair/chin shadows) to erase the static original mouth cleanly.
3. Dark-Ink Upper-Face PyrLK Optical Flow + `cv2.estimateAffinePartial2D` to track
   translation, scale, and head tilt (`base_tilt_deg + track_tilt`), smoothed with
   Savitzky-Golay filter to eliminate steam/blush drift.
4. Drive 3-state mouth sprites at classic 12fps anime cadence from audio RMS energy.
"""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

import numpy as np


def compute_rms_envelope(
    wav_path: str | Path,
    num_frames: int,
    video_fps: float = 24.0,
    vo_delay_sec: float = 0.0,
) -> np.ndarray:
    """Compute per-frame normalized RMS energy [0, 1] aligned with vo_delay_sec."""
    import soundfile as sf  # type: ignore

    audio, sr = sf.read(str(wav_path), dtype="float32")
    if audio.ndim > 1:
        audio = audio.mean(axis=1)

    delay_samples = max(0, int(round(vo_delay_sec * sr)))
    if delay_samples > 0:
        audio = np.concatenate([np.zeros(delay_samples, dtype=np.float32), audio])

    samples_per_frame = max(1, int(round(sr / video_fps)))
    rms = np.zeros(num_frames, dtype=np.float32)
    for i in range(num_frames):
        s0 = i * samples_per_frame
        s1 = min(len(audio), s0 + samples_per_frame)
        if s0 < len(audio):
            seg = audio[s0:s1]
            rms[i] = float(np.sqrt(np.mean(seg * seg)))

    nonzero = rms[rms > 1e-4]
    peak = float(np.percentile(nonzero, 95)) if len(nonzero) > 0 else 0.0
    if peak > 1e-6:
        rms = np.clip(rms / peak, 0.0, 1.0)
    return rms


def erase_mouth_skin_plane(frame_bgr: np.ndarray, mouth_box: Sequence[int]) -> np.ndarray:
    """Erase original static mouth using least-squares 2D linear RGB skin plane fitting."""
    x, y, w, h = [int(v) for v in mouth_box]
    H, W = frame_bgr.shape[:2]
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(W, x + w), min(H, y + h)
    if x1 <= x0 + 2 or y1 <= y0 + 2:
        return frame_bgr

    pad = max(4, min(w, h) // 3)
    rx0, ry0 = max(0, x0 - pad), max(0, y0 - pad)
    rx1, ry1 = min(W, x1 + pad), min(H, y1 + pad)
    ring = frame_bgr[ry0:ry1, rx0:rx1]
    rh, rw = ring.shape[:2]

    yy, xx = np.mgrid[0:rh, 0:rw]
    in_mouth = (
        (xx >= (x0 - rx0))
        & (xx < (x1 - rx0))
        & (yy >= (y0 - ry0))
        & (yy < (y1 - ry0))
    )
    # Exclude dark ink hair/chin shadows (luma < 95) from skin sample ring
    luma = 0.114 * ring[:, :, 0] + 0.587 * ring[:, :, 1] + 0.299 * ring[:, :, 2]
    skin_mask = (~in_mouth) & (luma > 95)
    if int(skin_mask.sum()) < 16:
        skin_mask = ~in_mouth

    xs = xx[skin_mask].astype(np.float32)
    ys = yy[skin_mask].astype(np.float32)
    A = np.stack([xs, ys, np.ones_like(xs)], axis=1)

    my, mx = np.mgrid[y0 - ry0 : y1 - ry0, x0 - rx0 : x1 - rx0]
    M = np.stack([mx.ravel(), my.ravel(), np.ones(mx.size, dtype=np.float32)], axis=1)

    patch = np.empty((y1 - y0, x1 - x0, 3), dtype=np.float32)
    for c in range(3):
        vals = ring[:, :, c][skin_mask].astype(np.float32)
        coef, *_ = np.linalg.lstsq(A, vals, rcond=None)
        patch[:, :, c] = np.clip((M @ coef).reshape(y1 - y0, x1 - x0), 0, 255)

    # Soft elliptical alpha feather so erased region blends seamlessly
    ey, ex = np.ogrid[0 : (y1 - y0), 0 : (x1 - x0)]
    cy, cx = (y1 - y0) / 2.0, (x1 - x0) / 2.0
    dist = np.sqrt(((ex - cx) / max(1.0, cx)) ** 2 + ((ey - cy) / max(1.0, cy)) ** 2)
    alpha = np.clip((1.0 - dist) * 2.5, 0.0, 1.0)[:, :, None].astype(np.float32)

    out = frame_bgr.copy()
    orig = out[y0:y1, x0:x1].astype(np.float32)
    out[y0:y1, x0:x1] = np.clip(orig * (1.0 - alpha) + patch * alpha, 0, 255).astype(np.uint8)
    return out


def composite_sprite(
    frame_bgr: np.ndarray,
    sprite_rgba: np.ndarray,
    center_xy: tuple[float, float],
    target_w: float,
    angle_deg: float,
) -> np.ndarray:
    """Rotate, scale, and alpha-blend an RGBA mouth sprite onto frame_bgr."""
    import cv2  # type: ignore

    sh, sw = sprite_rgba.shape[:2]
    scale = max(0.1, target_w / max(1.0, float(sw)))
    new_w = max(2, int(round(sw * scale)))
    new_h = max(2, int(round(sh * scale)))
    resized = cv2.resize(sprite_rgba, (new_w, new_h), interpolation=cv2.INTER_AREA)

    if abs(angle_deg) > 0.2:
        M = cv2.getRotationMatrix2D((new_w / 2.0, new_h / 2.0), angle_deg, 1.0)
        resized = cv2.warpAffine(
            resized,
            M,
            (new_w, new_h),
            flags=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=(0, 0, 0, 0),
        )

    H, W = frame_bgr.shape[:2]
    cx, cy = center_xy
    x0 = int(round(cx - new_w / 2.0))
    y0 = int(round(cy - new_h / 2.0))
    x1, y1 = x0 + new_w, y0 + new_h

    sx0, sy0 = max(0, -x0), max(0, -y0)
    dx0, dy0 = max(0, x0), max(0, y0)
    dx1, dy1 = min(W, x1), min(H, y1)
    if dx1 <= dx0 or dy1 <= dy0:
        return frame_bgr

    crop = resized[sy0 : sy0 + (dy1 - dy0), sx0 : sx0 + (dx1 - dx0)]
    alpha = (crop[:, :, 3:4].astype(np.float32) / 255.0)
    bgr_sprite = crop[:, :, [2, 1, 0]].astype(np.float32)

    out = frame_bgr.copy()
    roi = out[dy0:dy1, dx0:dx1].astype(np.float32)
    out[dy0:dy1, dx0:dx1] = np.clip(roi * (1.0 - alpha) + bgr_sprite * alpha, 0, 255).astype(np.uint8)
    return out


def _load_mouth_sprites(sprites_npz: str | Path) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Load (closed, half, wide) RGBA uint8 mouth sprites from koko_mouth_sprites.npz."""
    import cv2  # type: ignore

    sprites = np.load(str(sprites_npz))

    def _from_bgr_alp(bgr: np.ndarray, alp: np.ndarray) -> np.ndarray:
        rgb = bgr[:, :, [2, 1, 0]].astype(np.uint8)
        a = alp.squeeze()
        if a.dtype != np.uint8:
            a = np.clip(a * 255.0 if float(a.max()) <= 1.5 else a, 0, 255).astype(np.uint8)
        return np.dstack([rgb, a])

    if "half_bgr" in sprites and "half_alp" in sprites:
        half_sp = _from_bgr_alp(sprites["half_bgr"], sprites["half_alp"])
        wide_sp = _from_bgr_alp(sprites["wide_bgr"], sprites["wide_alp"])
        # Generate matching soft dark-brown anime closed smile line (Spec Section 4.1)
        sh, sw = half_sp.shape[:2]
        closed_sp = np.zeros((sh, sw, 4), dtype=np.uint8)
        pts = np.array(
            [
                [int(sw * 0.22), int(sh * 0.50)],
                [int(sw * 0.38), int(sh * 0.59)],
                [int(sw * 0.50), int(sh * 0.61)],
                [int(sw * 0.62), int(sh * 0.59)],
                [int(sw * 0.78), int(sh * 0.50)],
            ],
            dtype=np.int32,
        )
        thickness = max(2, int(round(sh * 0.06)))
        cv2.polylines(closed_sp, [pts], False, (92, 56, 48, 225), thickness=thickness, lineType=cv2.LINE_AA)
        return closed_sp, half_sp, wide_sp

    closed_sp = sprites["closed"]
    half_sp = sprites["half"] if "half" in sprites else sprites["half_open"]
    wide_sp = sprites["wide"] if "wide" in sprites else sprites["wide_open"]
    return closed_sp, half_sp, wide_sp


def _build_watercolor_mouth_sprites(sw: int = 128, sh: int = 84) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Generate style-matched soft watercolor-anime 3-state RGBA mouth sprites for KoKo."""
    import cv2  # type: ignore

    ink_rgba = (94, 58, 50, 235)        # Soft warm chocolate-brown ink outline
    cavity_rgba = (176, 98, 92, 240)    # Muted warm rose interior
    tongue_rgba = (228, 152, 146, 240)  # Soft peach-pink tongue
    teeth_rgba = (252, 246, 240, 245)   # Warm off-white upper teeth highlight

    # 1. Closed gentle smile curve
    closed = np.zeros((sh, sw, 4), dtype=np.uint8)
    c_pts = np.array(
        [[int(sw * 0.24), int(sh * 0.48)], [int(sw * 0.40), int(sh * 0.56)],
         [int(sw * 0.50), int(sh * 0.58)], [int(sw * 0.60), int(sh * 0.56)],
         [int(sw * 0.76), int(sh * 0.48)]],
        dtype=np.int32,
    )
    cv2.polylines(closed, [c_pts], False, ink_rgba, thickness=4, lineType=cv2.LINE_AA)

    # 2. Half-open soft oval mouth
    half = np.zeros((sh, sw, 4), dtype=np.uint8)
    cv2.ellipse(half, (sw // 2, int(sh * 0.52)), (int(sw * 0.24), int(sh * 0.16)), 0, 0, 360, cavity_rgba, -1, cv2.LINE_AA)
    cv2.ellipse(half, (sw // 2, int(sh * 0.58)), (int(sw * 0.16), int(sh * 0.09)), 0, 0, 360, tongue_rgba, -1, cv2.LINE_AA)
    cv2.ellipse(half, (sw // 2, int(sh * 0.45)), (int(sw * 0.18), int(sh * 0.05)), 0, 0, 180, teeth_rgba, -1, cv2.LINE_AA)
    cv2.ellipse(half, (sw // 2, int(sh * 0.52)), (int(sw * 0.24), int(sh * 0.16)), 0, 0, 360, ink_rgba, 3, cv2.LINE_AA)

    # 3. Wide-open cheerful anime D-mouth
    wide = np.zeros((sh, sw, 4), dtype=np.uint8)
    cv2.ellipse(wide, (sw // 2, int(sh * 0.52)), (int(sw * 0.30), int(sh * 0.27)), 0, 0, 360, cavity_rgba, -1, cv2.LINE_AA)
    cv2.ellipse(wide, (sw // 2, int(sh * 0.64)), (int(sw * 0.21), int(sh * 0.13)), 0, 0, 360, tongue_rgba, -1, cv2.LINE_AA)
    cv2.ellipse(wide, (sw // 2, int(sh * 0.38)), (int(sw * 0.23), int(sh * 0.07)), 0, 0, 180, teeth_rgba, -1, cv2.LINE_AA)
    cv2.ellipse(wide, (sw // 2, int(sh * 0.52)), (int(sw * 0.30), int(sh * 0.27)), 0, 0, 360, ink_rgba, 3, cv2.LINE_AA)

    return closed, half, wide


def apply_kuchipaku_v4(
    in_video: str | Path,
    vo_wav: str | Path,
    sprites_npz: str | Path | None,
    out_video: str | Path,
    mouth_box: Sequence[int],
    base_tilt_deg: float = 0.0,
    vo_delay_sec: float = 0.0,
    use_watercolor_style: bool = True,
) -> None:
    """Run Zero-GPU Real-Art Kuchipaku v4 on an anime clip using CPU OpenCV."""
    import cv2  # type: ignore
    from scipy.signal import savgol_filter  # type: ignore

    if use_watercolor_style or sprites_npz is None or not Path(sprites_npz).exists():
        closed_sp, half_sp, wide_sp = _build_watercolor_mouth_sprites()
    else:
        closed_sp, half_sp, wide_sp = _load_mouth_sprites(sprites_npz)

    cap = cv2.VideoCapture(str(in_video))
    fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    frames: list[np.ndarray] = []
    while True:
        ok, frm = cap.read()
        if not ok:
            break
        frames.append(frm)
    cap.release()
    if not frames:
        raise RuntimeError(f"No frames read from {in_video}")

    n_frames = len(frames)
    rms = compute_rms_envelope(vo_wav, n_frames, video_fps=fps, vo_delay_sec=vo_delay_sec)

    # Dark-ink upper-face PyrLK tracking (excludes bright steam/blush, clamped against chin drift)
    mx, my, mw, mh = [float(v) for v in mouth_box]
    init_cx, init_cy = mx + mw / 2.0, my + mh / 2.0

    gray0 = cv2.cvtColor(frames[0], cv2.COLOR_BGR2GRAY)
    upper_mask = np.zeros_like(gray0)
    uy0 = max(0, int(my - mh * 4.0))
    uy1 = max(uy0 + 10, int(my - mh * 0.4))
    ux0 = max(0, int(mx - mw * 2.0))
    ux1 = min(width, int(mx + mw * 3.0))
    upper_mask[uy0:uy1, ux0:ux1] = (gray0[uy0:uy1, ux0:ux1] < 130).astype(np.uint8) * 255

    pts0 = cv2.goodFeaturesToTrack(gray0, maxCorners=80, qualityLevel=0.05, minDistance=6, mask=upper_mask)
    dx_arr = np.zeros(n_frames, dtype=np.float32)
    dy_arr = np.zeros(n_frames, dtype=np.float32)
    scale_arr = np.ones(n_frames, dtype=np.float32)
    tilt_arr = np.zeros(n_frames, dtype=np.float32)

    if pts0 is not None and len(pts0) >= 4:
        prev_gray = gray0
        prev_pts = pts0
        cum_dx, cum_dy, cum_scale, cum_tilt = 0.0, 0.0, 1.0, 0.0
        for i in range(1, n_frames):
            cur_gray = cv2.cvtColor(frames[i], cv2.COLOR_BGR2GRAY)
            cur_pts, status, _ = cv2.calcOpticalFlowPyrLK(prev_gray, cur_gray, prev_pts, None)
            if cur_pts is not None and status is not None:
                good_old = prev_pts[status.ravel() == 1]
                good_new = cur_pts[status.ravel() == 1]
                if len(good_old) >= 4:
                    M, _ = cv2.estimateAffinePartial2D(good_old, good_new, method=cv2.RANSAC)
                    if M is not None:
                        step_scale = float(np.hypot(M[0, 0], M[1, 0]))
                        step_angle = float(np.degrees(np.arctan2(M[1, 0], M[0, 0])))
                        cum_dx = float(np.clip(cum_dx + float(M[0, 2]), -14.0, 14.0))
                        cum_dy = float(np.clip(cum_dy + float(M[1, 2]), -14.0, 14.0))
                        cum_scale = float(np.clip(cum_scale * step_scale, 0.92, 1.08))
                        cum_tilt = float(np.clip(cum_tilt - step_angle, -12.0, 12.0))
                    prev_pts = good_new.reshape(-1, 1, 2)
            dx_arr[i], dy_arr[i], scale_arr[i], tilt_arr[i] = cum_dx, cum_dy, cum_scale, cum_tilt
            prev_gray = cur_gray

    if n_frames >= 7:
        win = min(11, n_frames if n_frames % 2 == 1 else n_frames - 1)
        dx_arr = savgol_filter(dx_arr, win, 2)
        dy_arr = savgol_filter(dy_arr, win, 2)
        scale_arr = savgol_filter(scale_arr, win, 2)
        tilt_arr = savgol_filter(tilt_arr, win, 2)

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(out_video), fourcc, fps, (width, height))

    # 12fps anime mouth hold (step = 2 frames at 24fps)
    cadence = max(1, int(round(fps / 12.0)))
    cur_sprite = closed_sp
    for i, frm in enumerate(frames):
        if i % cadence == 0:
            e = float(rms[i])
            if e > 0.42:
                cur_sprite = wide_sp
            elif e > 0.14:
                cur_sprite = half_sp
            else:
                cur_sprite = closed_sp

        cx = init_cx + float(dx_arr[i])
        cy = init_cy + float(dy_arr[i])
        cur_w = mw * float(scale_arr[i])
        cur_h = mh * float(scale_arr[i])
        box_i = [int(cx - cur_w / 2), int(cy - cur_h / 2), int(cur_w), int(cur_h)]

        erased = erase_mouth_skin_plane(frm, box_i)
        composed = composite_sprite(
            erased,
            cur_sprite,
            center_xy=(cx, cy),
            target_w=cur_w,
            angle_deg=base_tilt_deg + float(tilt_arr[i]),
        )
        writer.write(composed)
    writer.release()
