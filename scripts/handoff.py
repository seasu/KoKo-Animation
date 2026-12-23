#!/usr/bin/env python3
"""Pre-push cross-machine handoff verifier & SemVer version bumper.

Usage:
    python3 scripts/handoff.py                 # Verify syntax, tests, versions, hygiene
    python3 scripts/handoff.py --bump patch    # Bump 5.0.0 -> 5.0.1 in pyproject & __init__
    python3 scripts/handoff.py --bump minor    # Bump 5.0.0 -> 5.1.0
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYPROJECT = ROOT / "pyproject.toml"
INIT_PY = ROOT / "koko_studio" / "__init__.py"
FORBIDDEN_EXTS = {".mp4", ".mov", ".mkv", ".wav", ".mp3", ".flac", ".npz"}
WHITELIST_PATHS = {"assets/koko_char_ref.jpg"}


def read_versions() -> tuple[str, str]:
    pyp_txt = PYPROJECT.read_text(encoding="utf-8")
    init_txt = INIT_PY.read_text(encoding="utf-8")
    m1 = re.search(r'^version\s*=\s*"(\d+\.\d+\.\d+)"', pyp_txt, re.M)
    m2 = re.search(r'^__version__\s*=\s*"(\d+\.\d+\.\d+)"', init_txt, re.M)
    if not m1 or not m2:
        raise RuntimeError("Could not parse semantic version from pyproject.toml or __init__.py")
    return m1.group(1), m2.group(1)


def bump_version(part: str) -> str:
    v1, v2 = read_versions()
    if v1 != v2:
        raise RuntimeError(f"Version mismatch before bump: pyproject={v1}, __init__={v2}")
    major, minor, patch = [int(x) for x in v1.split(".")]
    if part == "major":
        major, minor, patch = major + 1, 0, 0
    elif part == "minor":
        minor, patch = minor + 1, 0
    elif part == "patch":
        patch += 1
    else:
        raise ValueError(f"Unsupported bump part: {part}")

    new_ver = f"{major}.{minor}.{patch}"
    PYPROJECT.write_text(
        re.sub(r'^version\s*=\s*"\d+\.\d+\.\d+"', f'version = "{new_ver}"', PYPROJECT.read_text(encoding="utf-8"), count=1, flags=re.M),
        encoding="utf-8",
    )
    INIT_PY.write_text(
        re.sub(r'^__version__\s*=\s*"\d+\.\d+\.\d+"', f'__version__ = "{new_ver}"', INIT_PY.read_text(encoding="utf-8"), count=1, flags=re.M),
        encoding="utf-8",
    )
    print(f"[BUMP] {v1} -> {new_ver} (remember to update CHANGELOG.md!)")
    return new_ver


def run_checks() -> bool:
    ok = True

    # 1. Version sync check
    v1, v2 = read_versions()
    if v1 != v2:
        print(f"[FAIL] Version mismatch: pyproject.toml={v1} vs koko_studio/__init__.py={v2}")
        ok = False
    else:
        print(f"[OK] Version synced: {v1}")

    # 2. Syntax check
    py_files = (
        [str(ROOT / "studio.py"), str(ROOT / "publish.py")]
        + [str(p) for p in (ROOT / "koko_studio").glob("*.py")]
        + [str(p) for p in (ROOT / "koko_studio" / "publisher").glob("*.py")]
        + [str(p) for p in (ROOT / "scripts").glob("*.py")]
    )
    proc = subprocess.run([sys.executable, "-m", "py_compile", *py_files], capture_output=True, text=True)
    if proc.returncode != 0:
        print(f"[FAIL] py_compile error:\n{proc.stderr}")
        ok = False
    else:
        print(f"[OK] Syntax check passed ({len(py_files)} files)")

    # 3. Unit tests (pytest if installed, otherwise direct runner)
    test_proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    if test_proc.returncode == 0:
        print(f"[OK] pytest passed: {test_proc.stdout.strip()}")
    elif "No module named pytest" in test_proc.stderr:
        inline = (
            "import tempfile, pathlib, tests.test_schema as ts, tests.test_text_utils as tt, "
            "tests.test_video_audio_utils as tv, tests.test_qa_and_anime as tq, "
            "tests.test_publisher as tp; "
            "ts.test_load_ep07_template(); ts.test_pitfall1_camera_keyword_warning(); "
            "tt.test_tw_pronunciation_guards(); tt.test_wrap_subtitle_9x16_max_10_chars(); "
            "tt.test_build_ass_subtitles_both_aspects(); tv.test_compute_s2v_num_clip_pitfall3(); "
            "tv.test_s2v_1x_sync_never_uses_setpts_slowdown(); tv.test_9x16_smart_framing(); "
            "tv.test_sidechain_mix_filter(); tv.test_wan22_sdpa_patch_idempotent(pathlib.Path(tempfile.mkdtemp())); "
            "tq.test_load_ep08_anime_template(); tq.test_character_profiles_and_dual_track_guard(); "
            "tq.test_emotion_voice_ref_fallback(); tq.test_qa_text_similarity(); "
            "tp.test_publish_config_dual_track_generation(pathlib.Path(tempfile.mkdtemp())); "
            "tp.test_publish_log_idempotency(pathlib.Path(tempfile.mkdtemp())); "
            "tp.test_youtube_metadata_schedule_forces_private(); "
            "tp.test_x_post_strips_external_url_and_puts_in_reply(); "
            "tp.test_publish_log_snapshot_and_history_markdown(pathlib.Path(tempfile.mkdtemp()))"
        )
        p2 = subprocess.run([sys.executable, "-c", inline], cwd=str(ROOT), env={**subprocess.os.environ, "PYTHONPATH": str(ROOT)}, capture_output=True, text=True)
        if p2.returncode != 0:
            print(f"[FAIL] Unit tests failed:\n{p2.stderr}")
            ok = False
        else:
            print("[OK] All 19 unit tests passed (built-in runner)")
    else:
        print(f"[FAIL] pytest failed:\n{test_proc.stdout}\n{test_proc.stderr}")
        ok = False

    # 4. Git hygiene: ensure no forbidden large media or secret files are tracked/untracked
    git_ls = subprocess.check_output(["git", "status", "--porcelain"], cwd=str(ROOT), text=True)
    bad_files: list[str] = []
    for line in git_ls.splitlines():
        if not line.strip():
            continue
        rel = line[3:].strip().strip('"')
        if rel in WHITELIST_PATHS:
            continue
        ext = Path(rel).suffix.lower()
        name = Path(rel).name
        if ext in FORBIDDEN_EXTS or name in {".env", ".modal.toml"}:
            bad_files.append(rel)
    if bad_files:
        print(f"[FAIL] Forbidden media/secret files detected in git status: {bad_files}")
        ok = False
    else:
        print("[OK] Git hygiene passed (no large media or secrets)")

    # 5. Required handoff docs exist
    for req in ("AGENTS.md", "SESSION_STATE.md", "BACKLOG.md", "CHANGELOG.md"):
        if not (ROOT / req).exists():
            print(f"[FAIL] Missing required handoff file: {req}")
            ok = False
    if ok:
        print("[READY] All handoff checks passed — safe to git commit & push!")
    return ok


def main() -> None:
    parser = argparse.ArgumentParser(description="KoKo Studio cross-machine handoff verifier")
    parser.add_argument("--bump", choices=["patch", "minor", "major"], help="Bump SemVer before checking")
    args = parser.parse_args()

    if args.bump:
        bump_version(args.bump)
    if not run_checks():
        sys.exit(1)


if __name__ == "__main__":
    main()
