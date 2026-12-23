# SESSION_STATE.md — Active Handoff Baton

- **Last Updated**: 2026-12-23 23:25 (+08:00)
- **Pipeline Version**: `5.3.0`
- **Production Cadence**: Continuous production within Modal monthly $30 free quota (Usage Limit $28)
- **GitHub Visibility**: Public (`https://github.com/seasu/KoKo-Animation`)
- **Google Drive Archive**: `KoKo-Animation` (`1ZDwUZW7mrAsg5Jf290X8vUlCnPdXUMag`) — `anime_jp/` + `liveaction_tw/`
- **Modal Workspace / Volume**: `seasuwang` (`main`) / `anime-studio-cache`
- **Active Episode**: `ep06_weya_anime` (2D Anime + `ja-JP` Japanese VO — Gate 1/2/3 PASSED, awaiting user review on Google Drive)
- **Current Gate**: User Final Approval → Next up: `ep07_spring_cleaning` (2027-01-31)

## Just Completed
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
1. Inspect `/vol/episodes/ep06_weya_liveaction/vo_jp/` to confirm whether existing Japanese VO files can be reused directly for `ep06_weya_anime`.
2. Create `episodes/ep06_weya_anime/script.json` (`mode: "anime"`, `lang: "ja-JP"`, anchored to `/vol/voices/koko_char_ref.jpg`).
3. Run Gate 1 keyframes and review before GPU video rendering:
   ```bash
   modal run studio.py --episode episodes/ep06_weya_anime --stage keyframes --download
   ```

## Open Items
- Tomorrow: import legacy `ep01`–`ep06` `script.json` files from the other machine into `episodes/`.
