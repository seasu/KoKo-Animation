# Changelog

All notable changes to **KoKo Studio Pipeline** (`studio.py` & `koko_studio/`) are documented here.
Routine episode scripts and backlog status updates are tracked in `BACKLOG.md` and `SESSION_STATE.md`.

## [5.3.9] - 2026-12-24

### Fixed
- `koko_studio/kuchipaku.py` (**Kuchipaku v4.2**):
  - Fixed ECC forward warp direction (`warp @ p0` directly instead of inverting `warp`), ensuring head-tilt rotation and large vertical head jumps track **with** KoKo's head instead of mirroring opposite.
  - Added **Skin-Boundary Guard** before `cv2.INPAINT_TELEA` so dark chin outlines, scarves, hair, or bright collars near the bottom of the erase ellipse never bleed into the face.
  - Added 2-level coarse-to-fine ECC pyramid (`0.25x -> 0.5x`) with generous ROI to track expressive jumps.
- `koko_studio/text_utils.py`: auto-wrap 16:9 subtitles >22 characters into two balanced lines so long sentences never clip at frame edges.

## [5.3.8] - 2026-12-24

### Improved
- `koko_studio/kuchipaku.py`: replaced flat 2D linear skin plane with boundary-matched `cv2.INPAINT_TELEA` + smooth Gaussian diffusion + cosine feathering, completely eliminating the pale oval halo against rosy anime cheeks across all lighting conditions.

## [5.3.7] - 2026-12-24

### Fixed
- `koko_studio/kuchipaku.py` & `episodes/ep06_weya_anime/script.json`: widened solid erase plateau from 0.72 to 0.82 and shifted Shot 3 erase box to `[588, 294, 74, 48]`, completely eliminating the faint upper-lip ghosting during the 00:23–00:25 laughing head-tilt.

## [5.3.6] - 2026-12-24

### Fixed
- `koko_studio/kuchipaku.py` & `episodes/ep06_weya_anime/script.json`: decoupled skin-plane erase width from drawn mouth sprite width (capped at 58px) and widened Shot 3 erase box to `[588, 300, 74, 42]`, eliminating the last 8px smile-corner artifact at 00:23–00:25.

## [5.3.5] - 2026-12-24

### Fixed
- `koko_studio/kuchipaku.py`: invert ECC warp matrix (`cv2.invertAffineTransform`) for exact forward Frame-0 -> Frame-i head tracking and restrict skin-plane sampling to bright cheek/philtrum pixels (zero chin/scarf smudge).
- `docs/characters/koko_anime.md` & `episodes/ep06_weya_anime/script.json`: established `mouth stays gently closed` rule for anime talking-shot `video_prompt` and pixel-measured mouth boxes (±1px).

## [5.3.4] - 2026-12-24

### Improved
- Upgraded `koko_studio/kuchipaku.py` to **Kuchipaku v4.1**:
  - Replaced sequential PyrLK with zero-drift Frame-0 anchored `cv2.findTransformECC(MOTION_EUCLIDEAN)` rigid tracking (eliminates drift & blink pull, tracks true head rotation angle).
  - Expanded rotated Skin-Plane Erase to 1.55x with solid 100% inner plateau so original static mouth never peeks through.
  - Added Frame-0 reference palette sampler & delicate hand-drawn anime mouth renderer (thin tapered upper lip, soft lower lip, matching KoKo's watercolor art).

## [5.3.3] - 2026-12-23

### Fixed
- `koko_studio/kuchipaku.py` & `studio.py`: run Zero-GPU Kuchipaku v4 AFTER 24fps CFR normalization with exact `vo_delay_sec` alignment, add style-matched watercolor 3-state mouth sprites for `koko_char_ref.jpg`, and clamp PyrLK optical flow drift to ±14px so anime lip-sync stays pixel-accurate across the full dialogue.

## [5.3.2] - 2026-12-23

### Changed
- Upgraded Frame-0 thumbnail cover in `koko_studio/text_utils.py` & `studio.py` to split top golden headline (`CoverTop`, 98px/86px) + bottom white punchline (`CoverBottom`, 102px/90px) + credit (`CoverSub`), keeping KoKo's face 100% clear in social thumbnails.

## [5.3.1] - 2026-12-23

### Fixed
- `studio.py`: pass explicit `width=1248, height=704` + aspect-preserving cover-crop in `generate_facelock_keyframe` so portrait character refs never stretch horizontally; fix directory download path in `_download_vol_path`.
- `koko_studio/video_utils.py` & `studio.py`: enforce 24fps CFR after `setpts`/`tpad` and before `xfade` so multi-shot assemblies never drop frames or truncate.
- `koko_studio/text_utils.py`: move `Cover` title style to top-center (`Alignment=8`) and delay Shot 1 VO/subtitle past cover transition so cover text never overlaps Shot 1 subtitles.
- `koko_studio/kuchipaku.py`: support actual `half_bgr`/`half_alp`/`wide_bgr`/`wide_alp` keys in `koko_mouth_sprites.npz` with procedural closed-smile curve generation.

## [5.3.0] - 2026-12-23

### Added
- Per-platform optimal Asia/Taipei posting times in `publish.json` (`youtube_16x9` 18:00, `facebook` 19:30, `youtube_shorts` 20:00, `x` 20:00 / JST 21:00, `threads` 21:00) and hourly GitHub Actions schedule (`0 * * * *`, unlimited free on Public Repo).
- `use_char_ref` flag on `ShotSpec` so `anime` mode Shot 1 can directly anchor `Qwen-Image-Edit` to `/vol/voices/koko_char_ref.jpg`.

### Removed
- Removed unused Bluesky publisher integration to keep focus on YouTube, Facebook (→IG), Threads, and X.com.

## [5.2.0] - 2026-12-23

### Added
- GitHub Actions automated social publishing workflow (`.github/workflows/publish.yml`) supporting manual `workflow_dispatch` (with safe `dry_run` default) and daily 18:00 Taipei (`10:00 UTC`) Cron scan.
- Full per-platform publish snapshot logging (`title`, `text_snapshot`, `video_file`, `scheduled_for`, `reply_id`) in `publish_log.json` and automatic `PUBLISH_HISTORY.md` table generation.
- Documented 3-tier $0 physical media archival strategy in `docs/PUBLISHING_SPEC.md`.

## [5.1.0] - 2026-12-23

### Added
- Zero-cost multi-platform social publishing subsystem (`publish.py`, `koko_studio/publish_schema.py`, `koko_studio/publisher/*`, `docs/PUBLISHING_SPEC.md`):
  - **Phase 1**: YouTube Data API v3 (16:9 + `#Shorts` + native `publishAt` scheduling + playlist routing), Facebook Page Reels (Meta Graph API with IG cross-post support), and Threads API.
  - **Phase 2**: X.com Free Tier (native MP4 video + anti-throttling auto-reply YouTube link) and Bluesky AT Protocol native video.
  - Idempotent `publish_log.json` anti-duplicate guard, `--init-config` auto-copy generator, and `--dry-run` zero-cost preview.

## [5.0.0] - 2026-12-23

### Added
- Unified Modal orchestrator `studio.py` supporting both `liveaction` (`zh-TW` + Wan2.2-S2V-14B) and `anime` (`ja-JP` + Wan2.2-TI2V-5B + Zero-GPU Kuchipaku v4).
- Modular `koko_studio/` library: `config.py`, `schema.py`, `characters.py`, `text_utils.py`, `audio_utils.py`, `video_utils.py`, `s2v_patch.py`, `kuchipaku.py`, `qa_gate.py`, `modal_images.py`.
- Dual-track brand guide (`docs/BRAND_AND_STYLES.md`), separate character bibles (`docs/characters/koko_anime.md`, `koko_liveaction.md`), and canonical character reference (`assets/koko_char_ref.jpg` synced to `/vol/voices/koko_char_ref.jpg`).
- Cross-machine AI handoff protocol (`AGENTS.md`, `CLAUDE.md`, `SESSION_STATE.md`, `BACKLOG.md`, `scripts/handoff.py`, `scripts/vol_sync.py`).
- Local unit test suite (`tests/`) validating schema guardrails, TW pronunciation fixes, ASS subtitles, S2V `num_clip`, 9:16 crop/pan, BGM sidechain ducking, and Wan2.2 4D SDPA patch.
