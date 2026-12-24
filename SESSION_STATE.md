# SESSION_STATE.md — Active Handoff Baton

- **Last Updated**: 2026-12-24 12:35 (+08:00)
- **Pipeline Version**: `5.3.9`
- **Production Cadence**: Continuous production within Modal monthly $30 free quota (Usage Limit $28)
- **GitHub Visibility**: Public (`https://github.com/seasu/KoKo-Animation`)
- **Google Drive Archive**: `KoKo-Animation` (`1ZDwUZW7mrAsg5Jf290X8vUlCnPdXUMag`) — `anime_jp/` + `liveaction_tw/`
- **Modal Workspace / Volume**: `seasuwang` (`main`) / `anime-studio-cache`
- **Active Episode**: `ep09_lunar_new_year_day` (2027-02-06 — Next up after Jan 1 Modal quota reset!)
- **Current Gate**: Ready to start `ep09_lunar_new_year_day` (`ep08_lunar_new_year_eve` completed, archived & YouTube-scheduled)

## Just Completed
- Produced **`ep08_lunar_new_year_eve`** (除夕圍爐年夜飯, `2027-02-05`, 55s dual 16:9 & 9:16 masters, Japanese VO + solo piano BGM, passed ALL 3 QA Gates on the very first try with zero re-rolls!), uploaded to Google Drive (`1VQ6WWh8ELvlLP6o4C_tZpYy1jvAVh79r`), and scheduled on YouTube 16:9 + Shorts.
- Finalized `$0` Publishing Architecture: **YouTube 16:9 + Shorts** fully automated via Modal `koko-social-secrets` + GitHub Actions (`MODAL_TOKEN_ID/SECRET`, verified green run `#51482473056`); **Facebook Personal (→IG) & Threads** handled via Muse; **X.com** disabled by default (2026 Pay-Per-Use).
- Live-scheduled `ep02_christmas_secrets` on YouTube 16:9 (`12/25 18:00`, `rXYSXRE_z-E`) & Shorts (`12/25 20:00`, `tICjhsyR0X0`) and logged to `PUBLISH_HISTORY.md`.
- Produced **`ep07_spring_cleaning`** (送神＆年前大掃除／辦年貨, `2027-01-31`, 51s dual 16:9 & 9:16 masters, Japanese VO + solo acoustic guitar BGM, passed all 3 QA Gates including Shot 5 spring couplets & doors-closed re-render) and archived to Google Drive (`1ak3RYaxL4sYk3ZZDbyBqkx4IVzjeCaej`).
- Fixed `studio.py` ACE-Step `generate_bgm` CUDA tensor -> CPU NumPy conversion before `soundfile.write`.
- Upgraded to **v5.3.9** (`Kuchipaku v4.2`): fixed ECC forward warp direction (`warp @ p0` directly instead of inverting `warp`), added Skin-Boundary Guard before `cv2.INPAINT_TELEA` (zero chin/scarf/collar bleed), added 2-level coarse-to-fine ECC pyramid, and added 16:9 subtitle auto-wrapping (>22 chars).
- Remastered `ep02_christmas_secrets`, `ep03_new_years_day`, `ep04_minor_cold`, and `ep05_winter_vacation` with split high-impact Frame-0 cover titles + Kuchipaku v4.2 lip-sync, created canonical `episodes/ep02..ep05/{script,publish}.json`, and updated dual masters in-place on Google Drive.
- Rebuilt unified KoKo Studio Pipeline v5 (`studio.py` + `koko_studio/*` + `scripts/vol_sync.py` + `scripts/handoff.py`).
- Synced official character reference `assets/koko_char_ref.jpg` to both GitHub and Modal Volume (`/vol/voices/koko_char_ref.jpg`).
- Formalized Dual-Track Brand Guide (`docs/BRAND_AND_STYLES.md`), separate character cards (`docs/characters/koko_anime.md`, `koko_liveaction.md`), `BACKLOG.md`, and cross-machine `AGENTS.md` protocol.
- Completed full production of `ep06_weya_anime` (6 anime keyframes anchored to `koko_char_ref.jpg`, 6 Japanese VO lines with katakana `ウェイヤー`, 6x L40S TI2V-5B renders, CFR xfade + top-aligned cover fix, 54s dual 16:9 & 9:16 masters uploaded to Google Drive `1DKQOb3xbmjzcGrfXIHTfaDp54-MB3495`).
- Upgraded to `v5.3.0`: dropped Bluesky, added per-platform optimal posting slots + hourly GitHub Actions Cron, and added `use_char_ref` for anime `Qwen-Image-Edit` anchoring.
- Backed up `ep01`–`ep06` dual masters (12 MP4s) and track-specific `assets/` (`anime_jp` vs `liveaction_tw`) into Google Drive `KoKo-Animation` and documented Folder IDs in `docs/PUBLISHING_SPEC.md` & `AGENTS.md`.
- Added `.github/workflows/publish.yml` (manual + daily 18:00 Taipei Cron), full publish snapshot logging, and auto-generated `PUBLISH_HISTORY.md` (`v5.2.0`).
- Built zero-cost multi-platform publishing engine (`publish.py`, `koko_studio/publisher/*`, `docs/PUBLISHING_SPEC.md`) for YouTube (16:9 + Shorts), Facebook Reels, Threads, X.com (reply-link flow), and Bluesky.
- Inspected `ep06_weya_liveaction` on Modal Volume: confirmed 6-shot structure, `bgm_solo_harp.wav` (reusable), and existing `vo_jp/` folder.

## Next Exact Actions
1. Tomorrow: import legacy `ep01`–`ep06` `script.json` files from the other machine into `episodes/`.
2. Start `ep07_spring_cleaning` (`2027-01-31`, `mode: "anime"`, `lang: "ja-JP"`) following the proven `v5.3.8` Kuchipaku v4.1 + Telea + high-impact Frame-0 cover SOP.
3. Configure `koko-social-secrets` on Modal + `MODAL_TOKEN_ID/SECRET` on GitHub Actions to enable automated optimal-slot publishing.

## Open Items
- Tomorrow: import legacy `ep01`–`ep06` `script.json` files from the other machine into `episodes/`.
