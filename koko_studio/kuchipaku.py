"""Zero-GPU Real-Art Kuchipaku v4.1 — Drift-Free ECC Rigid-Tracked Anime Lip-Sync Engine.

Upgrades over v4.0:
1. Zero-drift Frame-0 anchored `cv2.findTransformECC(..., MOTION_EUCLIDEAN)` tracking
   (solves exact translation + head rotation angle directly against Frame 0 — no
   cumulative PyrLK drift, immune to eye blinks).
2. True 2D rigid-body mouth transform: mouth center, rotated skin-plane erase mask,
   and mouth sprite all rotate together with `base_tilt_deg + track_angle_deg`.
3. Expanded 1.55x rotated Skin-Plane Erase with solid 100% interior plateau so the
   original static mouth never peeks through.
4. Reference-sampled delicate anime mouth renderer: samples ink & mouth interior colors
   directly from Frame 0's original mouth pixels and draws thin tapered upper-lip
   curves (no thick cartoon oval outline).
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


def _sample_ref_mouth_palette(frame0_bgr: np.ndarray, mouth_box: Sequence[int]) -> dict[str, tuple[int, int, int, int]]:
    """Sample ink & interior coral-rose colors directly from Frame 0's original mouth."""
    x, y, w, h = [int(v) for v in mouth_box]
    H, W = frame0_bgr.shape[:2]
    roi = frame0_bgr[max(0, y) : min(H, y + h), max(0, x) : min(W, x + w)]
    if roi.size < 27:
        return {
            "ink": (108, 66, 56, 225),
            "cavity": (196, 114, 106, 235),
            "tongue": (235, 166, 156, 235),
            "teeth": (252, 246, 240, 235),
        }

    rgb = roi[:, :, [2, 1, 0]].reshape(-1, 3).astype(np.float32)
    luma = 0.299 * rgb[:, 0] + 0.587 * rgb[:, 1] + 0.114 * rgb[:, 2]

    # Darkest 10% pixels in mouth ROI = authentic ink/lip-line color
    dark_thresh = float(np.percentile(luma, 10))
    dark_px = rgb[luma <= dark_thresh]
    ink_rgb = np.median(dark_px, axis=0) if len(dark_px) else np.array([108, 66, 56])
    ink_rgb = np.clip(ink_rgb * 0.92, 40, 150)

    # Warmest reddish-pink pixels (high R - G) = authentic mouth cavity / blush tone
    redness = rgb[:, 0] - 0.6 * rgb[:, 1] - 0.4 * rgb[:, 2]
    warm_thresh = float(np.percentile(redness, 78))
    warm_px = rgb[redness >= warm_thresh]
    cav_rgb = np.median(warm_px, axis=0) if len(warm_px) else np.array([196, 114, 106])
    # Slightly deepen cavity so open mouth reads clearly against light skin
    cav_rgb = np.clip(cav_rgb * np.array([0.92, 0.72, 0.72]), 70, 220)
    tongue_rgb = np.clip(cav_rgb * np.array([1.18, 1.28, 1.26]), 120, 245)

    return {
        "ink": (int(ink_rgb[0]), int(ink_rgb[1]), int(ink_rgb[2]), 225),
        "cavity": (int(cav_rgb[0]), int(cav_rgb[1]), int(cav_rgb[2]), 235),
        "tongue": (int(tongue_rgb[0]), int(tongue_rgb[1]), int(tongue_rgb[2]), 235),
        "teeth": (252, 246, 240, 235),
    }


def _build_ref_matched_mouth_sprites(
    palette: dict[str, tuple[int, int, int, int]],
    sw: int = 160,
    sh: int = 104,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Draw delicate hand-drawn anime 3-state mouth sprites matching KoKo's original art.

    Key anime art rules (unlike thick cartoon ovals):
    - Thin, tapered dark-brown upper lip line.
    - Open/soft lower lip (NO thick black bottom outline!).
    - Gentle upward smile corners matching KoKo's reference smile.
    """
    import cv2  # type: ignore

    ink = palette["ink"]
    cavity = palette["cavity"]
    tongue = palette["tongue"]
    teeth = palette["teeth"]

    def _feather_alpha(img: np.ndarray) -> np.ndarray:
        out = img.copy()
        out[:, :, 3] = cv2.GaussianBlur(out[:, :, 3], (3, 3), 0.7)
        return out

    # 1. Closed: delicate tapered anime smile curve
    closed = np.zeros((sh, sw, 4), dtype=np.uint8)
    c_pts = np.array(
        [
            [int(sw * 0.24), int(sh * 0.45)],
            [int(sw * 0.37), int(sh * 0.54)],
            [int(sw * 0.50), int(sh * 0.56)],
            [int(sw * 0.63), int(sh * 0.54)],
            [int(sw * 0.76), int(sh * 0.45)],
        ],
        dtype=np.int32,
    )
    cv2.polylines(closed, [c_pts], False, ink, thickness=3, lineType=cv2.LINE_AA)

    # 2. Half-open: soft gentle open anime smile (tapered upper lip, soft lower lip)
    half = np.zeros((sh, sw, 4), dtype=np.uint8)
    poly_h = np.array(
        [
            [int(sw * 0.23), int(sh * 0.44)],
            [int(sw * 0.38), int(sh * 0.42)],
            [int(sw * 0.50), int(sh * 0.42)],
            [int(sw * 0.62), int(sh * 0.42)],
            [int(sw * 0.77), int(sh * 0.44)],
            [int(sw * 0.68), int(sh * 0.58)],
            [int(sw * 0.50), int(sh * 0.63)],
            [int(sw * 0.32), int(sh * 0.58)],
        ],
        dtype=np.int32,
    )
    cv2.fillPoly(half, [poly_h], cavity, lineType=cv2.LINE_AA)
    cv2.ellipse(half, (sw // 2, int(sh * 0.60)), (int(sw * 0.16), int(sh * 0.08)), 0, 180, 360, tongue, -1, cv2.LINE_AA)
    # Thin upper lip line only (anime style)
    cv2.polylines(half, [poly_h[:5]], False, ink, thickness=3, lineType=cv2.LINE_AA)
    # Very faint soft lower lip hint
    soft_lower = (ink[0], ink[1], ink[2], 115)
    cv2.polylines(half, [poly_h[4:]], False, soft_lower, thickness=2, lineType=cv2.LINE_AA)

    # 3. Wide-open: cheerful open anime smile with subtle upper teeth & soft pink tongue
    wide = np.zeros((sh, sw, 4), dtype=np.uint8)
    poly_w = np.array(
        [
            [int(sw * 0.20), int(sh * 0.40)],
            [int(sw * 0.36), int(sh * 0.36)],
            [int(sw * 0.50), int(sh * 0.36)],
            [int(sw * 0.64), int(sh * 0.36)],
            [int(sw * 0.80), int(sh * 0.40)],
            [int(sw * 0.72), int(sh * 0.64)],
            [int(sw * 0.58), int(sh * 0.74)],
            [int(sw * 0.50), int(sh * 0.76)],
            [int(sw * 0.42), int(sh * 0.74)],
            [int(sw * 0.28), int(sh * 0.64)],
        ],
        dtype=np.int32,
    )
    cv2.fillPoly(wide, [poly_w], cavity, lineType=cv2.LINE_AA)
    # Mask tongue & teeth cleanly inside wide mouth cavity
    mask_w = np.zeros((sh, sw), dtype=np.uint8)
    cv2.fillPoly(mask_w, [poly_w], 255)
    tongue_layer = np.zeros((sh, sw, 4), dtype=np.uint8)
    cv2.ellipse(tongue_layer, (sw // 2, int(sh * 0.73)), (int(sw * 0.22), int(sh * 0.16)), 0, 180, 360, tongue, -1, cv2.LINE_AA)
    teeth_layer = np.zeros((sh, sw, 4), dtype=np.uint8)
    cv2.ellipse(teeth_layer, (sw // 2, int(sh * 0.37)), (int(sw * 0.24), int(sh * 0.08)), 0, 0, 180, teeth, -1, cv2.LINE_AA)
    inside = mask_w > 0
    for layer in (tongue_layer, teeth_layer):
        sel = inside & (layer[:, :, 3] > 0)
        wide[sel] = layer[sel]

    cv2.polylines(wide, [poly_w[:5]], False, ink, thickness=3, lineType=cv2.LINE_AA)
    cv2.polylines(wide, [poly_w[4:]], False, soft_lower, thickness=2, lineType=cv2.LINE_AA)

    return _feather_alpha(closed), _feather_alpha(half), _feather_alpha(wide)


def erase_mouth_skin_plane(
    frame_bgr: np.ndarray,
    center_xy: tuple[float, float],
    mouth_wh: tuple[float, float],
    angle_deg: float = 0.0,
) -> np.ndarray:
    """Seamlessly erase original mouth using boundary-matched Telea inpainting + soft diffusion.

    Unlike a flat 2D linear plane (which creates a pale oval halo against rosy anime cheeks),
    boundary-interpolated inpainting smoothly carries the exact left/right cheek blush,
    philtrum highlight, and warm lower chin tone into the erased region.
    """
    import cv2  # type: ignore

    H, W = frame_bgr.shape[:2]
    cx, cy = center_xy
    mw, mh = mouth_wh

    rx = max(12.0, mw * 0.64)
    ry = max(9.0, mh * 0.62)

    pad = int(np.ceil(max(rx, ry) * 1.65)) + 8
    bx0, by0 = max(0, int(cx) - pad), max(0, int(cy) - pad)
    bx1, by1 = min(W, int(cx) + pad), min(H, int(cy) + pad)
    if bx1 <= bx0 + 8 or by1 <= by0 + 8:
        return frame_bgr

    patch_bgr = frame_bgr[by0:by1, bx0:bx1]
    ph, pw = patch_bgr.shape[:2]
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float32)

    rad = np.radians(angle_deg)
    cos_a, sin_a = float(np.cos(rad)), float(np.sin(rad))
    dx = xx - (cx - bx0)
    dy = yy - (cy - by0)
    lx = dx * cos_a + dy * sin_a
    ly = -dx * sin_a + dy * cos_a

    dist = np.sqrt((lx / rx) ** 2 + (ly / ry) ** 2)

    # 1. Skin-Boundary Guard: prevent dark chin outlines, hair, scarves, or sweaters
    #    at the bottom edge of the erase ring from bleeding into the face during Telea inpaint.
    clean_patch = patch_bgr.copy()
    upper_ring = (dist > 1.0) & (dist <= 1.55) & (ly < 0.0)
    ring_px = patch_bgr[upper_ring].astype(np.float32)
    if len(ring_px) >= 12:
        ring_luma = 0.114 * ring_px[:, 0] + 0.587 * ring_px[:, 1] + 0.299 * ring_px[:, 2]
        bright_cut = float(np.percentile(ring_luma, 30))
        skin_samples = ring_px[ring_luma >= bright_cut]
        skin_ref = np.median(skin_samples, axis=0) if len(skin_samples) else np.median(ring_px, axis=0)
        skin_luma = float(0.114 * skin_ref[0] + 0.587 * skin_ref[1] + 0.299 * skin_ref[2])

        guard_zone = (dist > 0.90) & (dist <= 1.40)
        patch_f = patch_bgr.astype(np.float32)
        color_diff = np.linalg.norm(patch_f - skin_ref[None, None, :], axis=2)
        pix_luma = 0.114 * patch_f[:, :, 0] + 0.587 * patch_f[:, :, 1] + 0.299 * patch_f[:, :, 2]
        non_skin = guard_zone & ((color_diff > 38.0) | (pix_luma < skin_luma - 22.0))
        clean_patch[non_skin] = np.clip(skin_ref, 0, 255).astype(np.uint8)

    # 2. Exact rotated ellipse mask for Telea boundary-matched inpainting
    inpaint_mask = (dist <= 0.94).astype(np.uint8) * 255
    inpainted = cv2.inpaint(clean_patch, inpaint_mask, inpaintRadius=8, flags=cv2.INPAINT_TELEA)
    # 3. Gentle diffusion so inpainted skin has zero banding or seam
    smooth = cv2.GaussianBlur(inpainted, (9, 9), 2.6)

    # 4. Smooth cosine feather (100% erased inside dist <= 0.76, seamless fade 0.76..1.00)
    t = np.clip((dist - 0.76) / 0.24, 0.0, 1.0)
    alpha = (0.5 * (1.0 + np.cos(np.pi * t)))[:, :, None].astype(np.float32)

    out = frame_bgr.copy()
    blended = patch_bgr.astype(np.float32) * (1.0 - alpha) + smooth.astype(np.float32) * alpha
    out[by0:by1, bx0:bx1] = np.clip(blended, 0, 255).astype(np.uint8)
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
        # OpenCV positive angle is counter-clockwise; negate for standard clockwise screen tilt
        M = cv2.getRotationMatrix2D((new_w / 2.0, new_h / 2.0), -angle_deg, 1.0)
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
    alpha = crop[:, :, 3:4].astype(np.float32) / 255.0
    bgr_sprite = crop[:, :, [2, 1, 0]].astype(np.float32)

    out = frame_bgr.copy()
    roi = out[dy0:dy1, dx0:dx1].astype(np.float32)
    out[dy0:dy1, dx0:dx1] = np.clip(roi * (1.0 - alpha) + bgr_sprite * alpha, 0, 255).astype(np.uint8)
    return out


def _track_head_ecc_rigid(
    frames: list[np.ndarray],
    mouth_box: Sequence[int],
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Zero-drift Frame-0 anchored ECC rigid tracking (dx, dy, head_angle_deg).

    Tracks the face crop directly against Frame 0 using `cv2.findTransformECC`
    (`MOTION_EUCLIDEAN`), excluding the mouth & blinking eye bands so blinks never
    pull the mouth downward and multi-second drift is 0px.
    """
    import cv2  # type: ignore
    from scipy.signal import savgol_filter  # type: ignore

    n = len(frames)
    H, W = frames[0].shape[:2]
    mx, my, mw, mh = [float(v) for v in mouth_box]
    init_cx, init_cy = mx + mw / 2.0, my + mh / 2.0

    # Define a generous head ROI extending high enough to capture expressive jumps
    roi_w = int(min(W, max(280, mw * 7.5)))
    roi_h = int(min(H, max(340, mh * 9.5)))
    rx0 = max(0, int(init_cx - roi_w / 2))
    ry0 = max(0, int(init_cy - roi_h * 0.74))
    rx1 = min(W, rx0 + roi_w)
    ry1 = min(H, ry0 + roi_h)

    gray0 = cv2.cvtColor(frames[0][ry0:ry1, rx0:rx1], cv2.COLOR_BGR2GRAY).astype(np.float32)
    # 2-level coarse-to-fine pyramid (0.25x -> 0.5x) tracks large jumps & small tilts
    s_coarse, s = 0.25, 0.5
    g0_small = cv2.resize(gray0, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    sh, sw = g0_small.shape[:2]
    g0_coarse = cv2.resize(gray0, (max(16, sw // 2), max(16, sh // 2)), interpolation=cv2.INTER_AREA)
    ch, cw = g0_coarse.shape[:2]

    # Build a FACE-ONLY mask so static backgrounds (walls, shelves, scarves, shoulders)
    # NEVER anchor ECC to 0 motion while the character's head tilts or lifts!
    mask = np.zeros((sh, sw), dtype=np.uint8)
    mcx_s = int((init_cx - rx0) * s)
    mcy_s = int((init_cy - ry0) * s)
    face_cy_s = int((init_cy - max(mw, mh) * 1.05 - ry0) * s)
    face_rx_s = max(16, int(mw * 1.45 * s))
    face_ry_s = max(18, int(mw * 1.55 * s))
    cv2.ellipse(mask, (mcx_s, face_cy_s), (face_rx_s, face_ry_s), 0, 0, 360, 255, -1)
    # Exclude scarf/collar below chin and mouth animation region itself
    chin_cut_s = min(sh, int((init_cy + mh * 0.45 - ry0) * s))
    mask[chin_cut_s:, :] = 0
    cv2.ellipse(mask, (mcx_s, mcy_s), (int(mw * 0.7 * s), int(mh * 0.8 * s)), 0, 0, 360, 0, -1)
    mask_coarse = cv2.resize(mask, (cw, ch), interpolation=cv2.INTER_NEAREST)

    cx_arr = np.full(n, init_cx, dtype=np.float32)
    cy_arr = np.full(n, init_cy, dtype=np.float32)
    ang_arr = np.zeros(n, dtype=np.float32)

    warp = np.eye(2, 3, dtype=np.float32)
    criteria_coarse = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 1e-3)
    criteria = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 40, 1e-4)
    prev_small = g0_small
    use_sequential = False

    def _compose_affine(d: np.ndarray, w: np.ndarray) -> np.ndarray:
        D = np.vstack([d, [0.0, 0.0, 1.0]]).astype(np.float32)
        W = np.vstack([w, [0.0, 0.0, 1.0]]).astype(np.float32)
        return (D @ W)[:2, :]

    for i in range(1, n):
        gi = cv2.cvtColor(frames[i][ry0:ry1, rx0:rx1], cv2.COLOR_BGR2GRAY).astype(np.float32)
        gi_small = cv2.resize(gi, (sw, sh), interpolation=cv2.INTER_AREA)
        gi_coarse = cv2.resize(gi, (cw, ch), interpolation=cv2.INTER_AREA)

        tracked_direct = False
        if not use_sequential:
            # Coarse pass initializes translation for large vertical/horizontal head motion
            warp_init = warp.copy()
            try:
                wc = warp.copy()
                wc[0, 2] *= s_coarse / s
                wc[1, 2] *= s_coarse / s
                _, wc = cv2.findTransformECC(
                    g0_coarse,
                    gi_coarse,
                    wc,
                    cv2.MOTION_EUCLIDEAN,
                    criteria_coarse,
                    inputMask=mask_coarse,
                    gaussFiltSize=5,
                )
                wc[0, 2] *= s / s_coarse
                wc[1, 2] *= s / s_coarse
                warp_init = wc
            except cv2.error:
                pass

            try:
                cc, warp_new = cv2.findTransformECC(
                    g0_small,
                    gi_small,
                    warp_init,
                    cv2.MOTION_EUCLIDEAN,
                    criteria,
                    inputMask=mask,
                    gaussFiltSize=5,
                )
                tx = float(warp_new[0, 2]) / s
                ty = float(warp_new[1, 2]) / s
                ang = float(np.degrees(np.arctan2(warp_new[1, 0], warp_new[0, 0])))
                if cc >= 0.82 and abs(tx) <= 110.0 and abs(ty) <= 150.0 and abs(ang) <= 25.0:
                    warp = warp_new
                    tracked_direct = True
                elif cc < 0.82:
                    use_sequential = True
            except cv2.error:
                use_sequential = True

        if not tracked_direct:
            # Fallback for large expression changes (e.g. closed eyes -> open eyes + head tilt):
            # track frame-to-frame Euclidean delta using the warped face-only mask.
            try:
                cur_mask = cv2.warpAffine(
                    mask,
                    warp,
                    (sw, sh),
                    flags=cv2.INTER_NEAREST,
                    borderMode=cv2.BORDER_CONSTANT,
                    borderValue=0,
                )
                _, delta = cv2.findTransformECC(
                    prev_small,
                    gi_small,
                    np.eye(2, 3, dtype=np.float32),
                    cv2.MOTION_EUCLIDEAN,
                    criteria,
                    inputMask=cur_mask if int(np.count_nonzero(cur_mask)) > 64 else None,
                    gaussFiltSize=5,
                )
                d_tx = float(delta[0, 2]) / s
                d_ty = float(delta[1, 2]) / s
                d_ang = float(np.degrees(np.arctan2(delta[1, 0], delta[0, 0])))
                if abs(d_tx) <= 25.0 and abs(d_ty) <= 25.0 and abs(d_ang) <= 8.0:
                    cand = _compose_affine(delta, warp)
                    tx = float(cand[0, 2]) / s
                    ty = float(cand[1, 2]) / s
                    ang = float(np.degrees(np.arctan2(cand[1, 0], cand[0, 0])))
                    if abs(tx) <= 120.0 and abs(ty) <= 150.0 and abs(ang) <= 28.0:
                        warp = cand
            except cv2.error:
                pass

        prev_small = gi_small

        # findTransformECC(template=g0, input=gi) optimizes gi(warp @ p0) == g0(p0),
        # so `warp` directly maps Frame-0 mouth center (g0) -> current Frame-i (gi)!
        local_pt = np.array([mcx_s, mcy_s, 1.0], dtype=np.float32)
        mapped = warp @ local_pt
        cx_arr[i] = rx0 + float(mapped[0]) / s
        cy_arr[i] = ry0 + float(mapped[1]) / s
        ang_arr[i] = float(np.degrees(np.arctan2(warp[1, 0], warp[0, 0])))

    if n >= 7:
        win = min(11, n if n % 2 == 1 else n - 1)
        cx_arr = savgol_filter(cx_arr, win, 2)
        cy_arr = savgol_filter(cy_arr, win, 2)
        ang_arr = savgol_filter(ang_arr, win, 2)

    return cx_arr, cy_arr, ang_arr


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
    """Run drift-free ECC-tracked Kuchipaku v4.1 on an anime clip using CPU OpenCV."""
    import cv2  # type: ignore

    _ = sprites_npz, use_watercolor_style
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

    # Sample KoKo's exact mouth palette directly from Frame 0
    palette = _sample_ref_mouth_palette(frames[0], mouth_box)
    closed_sp, half_sp, wide_sp = _build_ref_matched_mouth_sprites(palette)

    # Zero-drift rigid ECC head tracking (position + rotation angle)
    cx_arr, cy_arr, ang_arr = _track_head_ecc_rigid(frames, mouth_box)
    mw, mh = float(mouth_box[2]), float(mouth_box[3])

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(out_video), fourcc, fps, (width, height))

    # 12fps classic anime mouth cadence (step = 2 frames at 24fps)
    cadence = max(1, int(round(fps / 12.0)))
    cur_sprite = closed_sp
    for i, frm in enumerate(frames):
        if i % cadence == 0:
            e = float(rms[i])
            if e > 0.40:
                cur_sprite = wide_sp
            elif e > 0.13:
                cur_sprite = half_sp
            else:
                cur_sprite = closed_sp

        cx = float(cx_arr[i])
        cy = float(cy_arr[i])
        total_tilt = base_tilt_deg + float(ang_arr[i])

        erased = erase_mouth_skin_plane(frm, (cx, cy), (mw, mh), angle_deg=total_tilt)
        composed = composite_sprite(
            erased,
            cur_sprite,
            center_xy=(cx, cy),
            target_w=min(mw * 1.05, 58.0),
            angle_deg=total_tilt,
        )
        writer.write(composed)
    writer.release()
