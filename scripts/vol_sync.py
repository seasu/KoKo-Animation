#!/usr/bin/env python3
"""Modal Volume status & download helper for KoKo Studio (`anime-studio-cache`).

Usage:
    python3 scripts/vol_sync.py status
    python3 scripts/vol_sync.py download ep06_weya_liveaction --target final
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

VOLUME_NAME = "anime-studio-cache"


def _modal_ls(remote_path: str) -> list[dict]:
    cmd = ["modal", "volume", "ls", VOLUME_NAME, remote_path, "--json"]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        return []
    # Filter out any non-JSON warning lines before '['
    raw = proc.stdout
    idx = raw.find("[")
    if idx == -1:
        return []
    return json.loads(raw[idx:])


def cmd_status() -> None:
    episodes = _modal_ls("episodes")
    if not episodes:
        print("No episodes found on volume.")
        return

    print(f"{'Episode':<28} {'KF':>4} {'VO':>4} {'Clips':>6} {'Finals':>7}  Latest Final")
    print("-" * 82)
    for ep in sorted(episodes, key=lambda x: x["filename"]):
        ep_name = ep["filename"].split("/")[-1]
        kfs = _modal_ls(f"episodes/{ep_name}/keyframes")
        vo_tw = _modal_ls(f"episodes/{ep_name}/vo_tw")
        vo_jp = _modal_ls(f"episodes/{ep_name}/vo_jp")
        clips = _modal_ls(f"episodes/{ep_name}/clips")
        finals = _modal_ls(f"episodes/{ep_name}/final")
        latest = max((f["created_modified"] for f in finals), default="-")
        print(
            f"{ep_name:<28} {len(kfs):>4} {max(len(vo_tw), len(vo_jp)):>4} "
            f"{len(clips):>6} {len(finals):>7}  {latest}"
        )


def cmd_download(episode_id: str, target: str, out_dir: str) -> None:
    remote = f"episodes/{episode_id}/{target}" if target != "all" else f"episodes/{episode_id}"
    dest = Path(out_dir) / episode_id / (target if target != "all" else "")
    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["modal", "volume", "get", VOLUME_NAME, remote, str(dest), "--force"]
    print(f"Running: {' '.join(cmd)}")
    subprocess.run(cmd, check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="KoKo Studio Modal Volume helper")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status", help="Show all episodes progress on anime-studio-cache")

    dl = sub.add_parser("download", help="Download episode artifacts locally")
    dl.add_argument("episode_id", help="e.g. ep06_weya_liveaction")
    dl.add_argument("--target", default="final", choices=["final", "keyframes", "vo_tw", "vo_jp", "clips", "all"])
    dl.add_argument("--out", default="downloads", help="Local destination folder")

    args = parser.parse_args()
    if args.cmd == "status":
        cmd_status()
    elif args.cmd == "download":
        cmd_download(args.episode_id, args.target, args.out)


if __name__ == "__main__":
    main()
