# AGENTS.md — KoKo Studio Cross-Machine AI Handoff Protocol

> Every AI Agent (Antigravity, Codex, Cursor, Claude Code, etc.) working in this repository MUST follow this protocol so work continues seamlessly across machines and sessions.

---

## 1. Session Start SOP (Mandatory Before Any Work)

1. Sync latest repository state:
   ```bash
   git pull --rebase origin main
   ```
2. Read these 3 files first (in order):
   - `SESSION_STATE.md` — current active episode, Gate status, and exact next step
   - `BACKLOG.md` — full episode schedule and engineering backlog
   - `docs/BRAND_AND_STYLES.md` — official dual-track rules & tone
3. If working on an episode, also read the matching character bible:
   - Anime track (`mode: "anime"`): `docs/characters/koko_anime.md`
   - Live-action track (`mode: "liveaction"`): `docs/characters/koko_liveaction.md`
4. Verify Modal cloud volume state:
   ```bash
   python3 scripts/vol_sync.py status
   ```

---

## 2. Production & Engineering Rules (Non-Negotiable)

1. **Dual-Track Language Rule**:
   - `mode: "anime"` → **MUST use `lang: "ja-JP"`** (`/vol/voices/koko_jp_v1_ref.wav`, Zero-GPU Kuchipaku v4, Traditional Chinese visual subtitles).
   - `mode: "liveaction"` → **MUST use `lang: "zh-TW"`** (`/vol/voices/koko_tw_v1_ref.wav`, zero pitch-shift, Simplified + TW polyphone guard for TTS, Traditional Chinese visual subtitles, `Wan2.2-S2V-14B`).
2. **Mandatory 3-Gate QA**:
   - Never run expensive GPU video rendering (`--stage render`) before Gate 1 (Keyframes) and Gate 2 (Audio) are reviewed and approved.
   - Use `--reassemble-only` ($0.01 CPU) for subtitle, framing, cover, or mix tweaks.
3. **Zero-Rebuild Cache Discipline**:
   - Do not modify `pip_install` lists in `koko_studio/modal_images.py` unless strictly required.
4. **Repository & Archive Hygiene**:
   - NEVER commit `.mp4`, `.wav`, `.npz`, `.env`, `.modal.toml`, or temporary review outputs (except canonical character refs explicitly whitelisted in `.gitignore`, e.g. `assets/koko_char_ref.jpg`).
   - **Hot working storage**: Modal Volume `anime-studio-cache` (`/vol/`).
   - **Cold master archive**: Google Drive `KoKo-Animation` (`1ZDwUZW7mrAsg5Jf290X8vUlCnPdXUMag`), split by track (`anime_jp/` with JP voice + 2D char ref + Kuchipaku sprites vs `liveaction_tw/` with TW voice ref) and by aspect ratio in filenames (`_16x9_` / `_9x16_`). See `docs/PUBLISHING_SPEC.md` Section 6 for exact Folder IDs.
5. **No Silent Pipeline Shortcuts (Mandatory Escalation)**:
   - NEVER silently disable, skip, or downgrade any required pipeline stage (e.g., Kuchipaku lip-sync, S2V, QA gates, cover title, dual-aspect output).
   - If a step hits a visual/technical mismatch or blocker, STOP, report the exact issue to the user, and propose concrete options before proceeding.

---

## 3. Versioning & Documentation Rules

- **When to bump version** (`python3 scripts/handoff.py --bump patch|minor`):
  - `PATCH` (`5.0.x`): bug fixes, filter tweaks, prompt guards, QA check fixes in `studio.py` or `koko_studio/`.
  - `MINOR` (`5.x.0`): new pipeline stage, new model integration, S2V speedup, or major workflow capability.
  - **Do NOT bump version** for routine episode production (`episodes/epXX/script.json`), `BACKLOG.md`, or `SESSION_STATE.md` updates.
- Whenever version is bumped, add a dated entry under `CHANGELOG.md`.

---

## 4. Session End / Handoff SOP (Mandatory Before Finishing or Switching Machines)

1. Update `BACKLOG.md` (check off completed Gates/tasks and update episode status).
2. Update `SESSION_STATE.md` (keep under 35 lines: what was just completed, active episode/gate, exact next command to run, any open user decisions).
3. Run the pre-push handoff verification script:
   ```bash
   python3 scripts/handoff.py
   ```
4. Commit using Conventional Commits (`feat:`, `fix:`, `docs:`, `chore:`, `ep:`) and push:
   ```bash
   git add .
   git commit -m "<type>: <concise summary>"
   git push origin main
   ```
