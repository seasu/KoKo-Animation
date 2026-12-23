#!/usr/bin/env python3
"""KoKo Studio Social Publisher — Local CLI (--init-config / --dry-run) & Modal Cloud Runner.

Usage (Local, $0, no API calls):
    python3 publish.py --episode episodes/ep07_template --init-config
    python3 publish.py --episode episodes/ep07_template --dry-run

Usage (Modal Cloud with `koko-social-secrets`):
    modal run publish.py --episode episodes/ep07_template --platforms youtube_16x9,youtube_shorts,facebook,threads
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

from koko_studio.config import EPISODES_DIR, VOL_MOUNT, VOLUME_NAME
from koko_studio.publish_schema import (
    ALL_PLATFORMS,
    PublishConfig,
    PublishLog,
    render_publish_history_markdown,
)
from koko_studio.publisher.x_twitter import build_x_post_and_reply
from koko_studio.schema import EpisodeScript


def _resolve_episode_dir(episode: str) -> Path:
    p = Path(episode)
    return p if p.is_dir() else p.parent


def _parse_platforms(platforms_arg: str, cfg: PublishConfig) -> list[str]:
    if not platforms_arg.strip():
        return [p for p in ALL_PLATFORMS if cfg.get_platform(p).enabled]
    selected = [x.strip() for x in platforms_arg.split(",") if x.strip()]
    for name in selected:
        if name not in ALL_PLATFORMS:
            raise ValueError(f"Unknown platform '{name}'. Valid: {', '.join(ALL_PLATFORMS)}")
    return selected


def run_dry_run(ep_dir: Path, platforms_arg: str = "") -> None:
    script = EpisodeScript.load(ep_dir)
    pub_path = ep_dir / "publish.json"
    cfg = PublishConfig.load(pub_path) if pub_path.exists() else PublishConfig.from_script(script)
    log = PublishLog(ep_dir / "publish_log.json")
    targets = _parse_platforms(platforms_arg, cfg)

    print(f"=== DRY RUN | episode={cfg.episode_id} | mode={cfg.mode} | publish_at={cfg.publish_at} ===")
    for name in targets:
        spec = cfg.get_platform(name)
        status = "SKIP (already published)" if log.is_published(name) else "READY"
        print(f"\n[{name}] status={status} | privacy={spec.privacy}")
        print(f"  Title: {spec.title}")
        if name == "x":
            main_t, reply_t = build_x_post_and_reply(spec, youtube_url="<youtube_16x9_url>")
            print(f"  Main Post (no URL): {main_t}")
            print(f"  Auto Reply: {reply_t}")
        else:
            print(f"  Text:\n    " + spec.formatted_text().replace("\n", "\n    "))


def execute_publish(
    cfg_dict: dict[str, Any],
    date_tag: str,
    platforms: list[str],
    existing_log: dict[str, Any],
    force: bool = False,
) -> dict[str, Any]:
    """Execute actual platform uploads (runs inside Modal container with secrets)."""
    from koko_studio.publisher.bluesky import publish_bluesky_video
    from koko_studio.publisher.meta import publish_facebook_reel, publish_threads_video
    from koko_studio.publisher.x_twitter import publish_x_video
    from koko_studio.publisher.youtube import upload_youtube_video

    cfg = PublishConfig(
        episode_id=cfg_dict["episode_id"],
        publish_at=cfg_dict["publish_at"],
        mode=cfg_dict.get("mode", "anime"),
        lang=cfg_dict.get("lang", "ja-JP"),
    )
    for p in ALL_PLATFORMS:
        if p in cfg_dict:
            raw = cfg_dict[p]
            setattr(
                cfg,
                p,
                cfg.get_platform(p).__class__(
                    enabled=bool(raw.get("enabled", False)),
                    title=raw.get("title", ""),
                    caption=raw.get("caption", ""),
                    hashtags=list(raw.get("hashtags", [])),
                    privacy=raw.get("privacy", "private"),
                ),
            )

    final_dir = EPISODES_DIR / cfg.episode_id / "final"
    mp4_16x9 = final_dir / f"{cfg.episode_id}_16x9_{date_tag}.mp4"
    mp4_9x16 = final_dir / f"{cfg.episode_id}_9x16_{date_tag}.mp4"
    public_base = os.environ.get("PUBLIC_MEDIA_BASE_URL", "").rstrip("/")

    results: dict[str, Any] = dict(existing_log)

    for name in platforms:
        if not force and results.get(name, {}).get("status") == "published":
            print(f"[SKIP] {name} already published: {results[name].get('url')}")
            continue

        spec = cfg.get_platform(name)
        video_used = ""
        text_snapshot = spec.formatted_text()
        if name == "youtube_16x9":
            video_used = mp4_16x9.name
            pl_env = "YOUTUBE_PLAYLIST_ANIME" if cfg.mode == "anime" else "YOUTUBE_PLAYLIST_LIVEACTION"
            res = upload_youtube_video(
                mp4_16x9,
                spec,
                publish_at_iso=cfg.publish_at,
                playlist_id=os.environ.get(pl_env, ""),
            )
        elif name == "youtube_shorts":
            video_used = mp4_9x16.name
            res = upload_youtube_video(mp4_9x16, spec, publish_at_iso=cfg.publish_at)
        elif name == "facebook":
            video_used = mp4_9x16.name
            if not public_base:
                raise RuntimeError("PUBLIC_MEDIA_BASE_URL is required for Facebook Graph API URL upload.")
            res = publish_facebook_reel(
                f"{public_base}/{cfg.episode_id}/{mp4_9x16.name}",
                spec,
                publish_at_iso=cfg.publish_at,
            )
        elif name == "threads":
            video_used = mp4_9x16.name
            if not public_base:
                raise RuntimeError("PUBLIC_MEDIA_BASE_URL is required for Threads API URL upload.")
            res = publish_threads_video(f"{public_base}/{cfg.episode_id}/{mp4_9x16.name}", spec)
        elif name == "x":
            yt_url = results.get("youtube_16x9", {}).get("url", "")
            vid = mp4_16x9 if mp4_16x9.exists() else mp4_9x16
            video_used = vid.name
            main_t, reply_t = build_x_post_and_reply(spec, youtube_url=yt_url)
            text_snapshot = f"{main_t}\n---\n[Reply] {reply_t}" if reply_t else main_t
            res = publish_x_video(vid, spec, youtube_url=yt_url)
        elif name == "bluesky":
            vid = mp4_9x16 if mp4_9x16.exists() else mp4_16x9
            video_used = vid.name
            res = publish_bluesky_video(vid, spec)
        else:
            continue

        results[name] = {
            "status": "published",
            "post_id": res["post_id"],
            "url": res["url"],
            "published_at": datetime.now().isoformat(),
            "scheduled_for": cfg.publish_at,
            "video_file": video_used,
            "title": spec.title,
            "text_snapshot": text_snapshot,
            "reply_id": res.get("reply_id", ""),
        }
        print(f"[PUBLISHED] {name} -> {res['url']}")

    return results


# Optional Modal cloud wrapper when invoked via `modal run publish.py ...`
try:
    import modal

    pub_image = (
        modal.Image.debian_slim(python_version="3.11")
        .pip_install(
            "requests>=2.32.0",
            "google-api-python-client>=2.150.0",
            "google-auth>=2.35.0",
            "tweepy>=4.14.0",
        )
        .add_local_python_source("koko_studio")
    )
    app = modal.App("koko-studio-publisher")
    vol = modal.Volume.from_name(VOLUME_NAME, create_if_missing=True)

    @app.function(
        image=pub_image,
        cpu=2.0,
        volumes={str(VOL_MOUNT): vol},
        secrets=[modal.Secret.from_name("koko-social-secrets")],
        timeout=900,
    )
    def publish_remote(
        cfg_dict: dict[str, Any],
        date_tag: str,
        platforms: list[str],
        existing_log: dict[str, Any],
        force: bool = False,
    ) -> dict[str, Any]:
        vol.reload()
        return execute_publish(cfg_dict, date_tag, platforms, existing_log, force=force)

    @app.local_entrypoint()
    def modal_main(
        episode: str,
        platforms: str = "",
        init_config: bool = False,
        dry_run: bool = False,
        force: bool = False,
    ) -> None:
        ep_dir = _resolve_episode_dir(episode)
        script = EpisodeScript.load(ep_dir)
        pub_path = ep_dir / "publish.json"
        if init_config or not pub_path.exists():
            cfg = PublishConfig.from_script(script)
            cfg.save(pub_path)
            print(f"[INIT] Wrote {pub_path}")
            if init_config:
                return
        if dry_run:
            run_dry_run(ep_dir, platforms)
            return

        cfg = PublishConfig.load(pub_path)
        targets = _parse_platforms(platforms, cfg)
        log = PublishLog(ep_dir / "publish_log.json")
        date_tag = script.publish_date or datetime.now().strftime("%Y%m%d")
        updated = publish_remote.remote(
            json.loads(pub_path.read_text(encoding="utf-8")),
            date_tag,
            targets,
            log.records,
            force,
        )
        (ep_dir / "publish_log.json").write_text(
            json.dumps(updated, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        repo_root = Path(__file__).resolve().parent
        (repo_root / "PUBLISH_HISTORY.md").write_text(
            render_publish_history_markdown(repo_root / "episodes"), encoding="utf-8"
        )
        print(f"[DONE] Updated {ep_dir / 'publish_log.json'} and PUBLISH_HISTORY.md")
except ImportError:
    pass


def _cli_main() -> None:
    parser = argparse.ArgumentParser(description="KoKo Studio Social Publisher (Local dry-run / init)")
    parser.add_argument("--episode", required=True, help="Path to episode folder or script.json")
    parser.add_argument("--platforms", default="", help="Comma-separated platforms")
    parser.add_argument("--init-config", action="store_true", help="Generate publish.json from script.json")
    parser.add_argument("--dry-run", action="store_true", help="Preview platform copy without calling APIs")
    args = parser.parse_args()

    ep_dir = _resolve_episode_dir(args.episode)
    script = EpisodeScript.load(ep_dir)
    pub_path = ep_dir / "publish.json"
    if args.init_config:
        cfg = PublishConfig.from_script(script)
        cfg.save(pub_path)
        print(f"[INIT] Wrote {pub_path}")
        return
    if args.dry_run:
        run_dry_run(ep_dir, args.platforms)
        return
    print("Tip: use `--dry-run` locally, or `modal run publish.py --episode ...` to publish with Modal Secrets.")


if __name__ == "__main__":
    _cli_main()
