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

    print(f"=== DRY RUN | episode={cfg.episode_id} | mode={cfg.mode} ===")
    for name in targets:
        spec = cfg.get_platform(name)
        pub_at = cfg.get_publish_at(name)
        status = "SKIP (already published)" if log.is_published(name) else "READY"
        print(f"\n[{name}] status={status} | publish_at={pub_at} | privacy={spec.privacy}")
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
    """Execute actual platform uploads (works on GitHub Actions directly OR Modal container)."""
    from koko_studio.publisher.meta import publish_facebook_reel, publish_threads_video
    from koko_studio.publisher.x_twitter import publish_x_video
    from koko_studio.publisher.youtube import download_gdrive_file, upload_youtube_video

    cfg = PublishConfig(
        episode_id=cfg_dict["episode_id"],
        publish_at=cfg_dict["publish_at"],
        mode=cfg_dict.get("mode", "anime"),
        lang=cfg_dict.get("lang", "ja-JP"),
        category_id=cfg_dict.get("category_id", ""),
        gdrive_16x9_id=cfg_dict.get("gdrive_16x9_id", ""),
        gdrive_9x16_id=cfg_dict.get("gdrive_9x16_id", ""),
        gdrive_thumbnail_id=cfg_dict.get("gdrive_thumbnail_id", ""),
        gdrive_srt_id=cfg_dict.get("gdrive_srt_id", ""),
        media_16x9_url=cfg_dict.get("media_16x9_url", ""),
        media_9x16_url=cfg_dict.get("media_9x16_url", ""),
        media_thumbnail_url=cfg_dict.get("media_thumbnail_url", ""),
        media_srt_url=cfg_dict.get("media_srt_url", ""),
    )
    for p in ALL_PLATFORMS:
        if p in cfg_dict:
            raw = cfg_dict[p]
            setattr(
                cfg,
                p,
                cfg.get_platform(p).__class__(
                    enabled=bool(raw.get("enabled", False)),
                    publish_at=raw.get("publish_at", ""),
                    title=raw.get("title", ""),
                    caption=raw.get("caption", ""),
                    hashtags=list(raw.get("hashtags", [])),
                    privacy=raw.get("privacy", "private"),
                ),
            )

    final_dir = EPISODES_DIR / cfg.episode_id / "final"
    mp4_16x9 = final_dir / f"{cfg.episode_id}_16x9_{date_tag}.mp4"
    mp4_9x16 = final_dir / f"{cfg.episode_id}_9x16_{date_tag}.mp4"
    thumb_path: Path | None = None
    srt_path: Path | None = None

    cache_dir = Path("/tmp/koko_pub_cache") / cfg.episode_id

    def _download_direct(url: str, dest: Path) -> Path:
        import requests  # type: ignore
        dest.parent.mkdir(parents=True, exist_ok=True)
        with requests.get(url, stream=True, timeout=180) as r:
            r.raise_for_status()
            with dest.open("wb") as f:
                for chunk in r.iter_content(chunk_size=1024 * 1024):
                    if chunk:
                        f.write(chunk)
        return dest

    if "youtube_16x9" in platforms and not mp4_16x9.exists():
        if cfg.media_16x9_url:
            print(f"[HTTP] Downloading 16:9 from {cfg.media_16x9_url}...")
            mp4_16x9 = _download_direct(cfg.media_16x9_url, cache_dir / f"{cfg.episode_id}_16x9.mp4")
        elif cfg.gdrive_16x9_id:
            print(f"[GDRIVE] Downloading 16:9 from Google Drive ({cfg.gdrive_16x9_id})...")
            mp4_16x9 = download_gdrive_file(cfg.gdrive_16x9_id, cache_dir / f"{cfg.episode_id}_16x9.mp4")
    if "youtube_shorts" in platforms and not mp4_9x16.exists():
        if cfg.media_9x16_url:
            print(f"[HTTP] Downloading 9:16 from {cfg.media_9x16_url}...")
            mp4_9x16 = _download_direct(cfg.media_9x16_url, cache_dir / f"{cfg.episode_id}_9x16.mp4")
        elif cfg.gdrive_9x16_id:
            print(f"[GDRIVE] Downloading 9:16 from Google Drive ({cfg.gdrive_9x16_id})...")
            mp4_9x16 = download_gdrive_file(cfg.gdrive_9x16_id, cache_dir / f"{cfg.episode_id}_9x16.mp4")
    if "youtube_16x9" in platforms:
        if cfg.media_thumbnail_url:
            print(f"[HTTP] Downloading thumbnail from {cfg.media_thumbnail_url}...")
            thumb_path = _download_direct(cfg.media_thumbnail_url, cache_dir / "thumbnail.jpg")
        elif cfg.gdrive_thumbnail_id:
            print(f"[GDRIVE] Downloading thumbnail from Google Drive ({cfg.gdrive_thumbnail_id})...")
            thumb_path = download_gdrive_file(cfg.gdrive_thumbnail_id, cache_dir / "thumbnail.jpg")
        if cfg.media_srt_url:
            print(f"[HTTP] Downloading CC subtitles from {cfg.media_srt_url}...")
            srt_path = _download_direct(cfg.media_srt_url, cache_dir / "captions.srt")
        elif cfg.gdrive_srt_id:
            print(f"[GDRIVE] Downloading CC subtitles from Google Drive ({cfg.gdrive_srt_id})...")
            srt_path = download_gdrive_file(cfg.gdrive_srt_id, cache_dir / "captions.srt")

    yt_cat = cfg.category_id or ("10" if cfg.mode == "mv" else "1")
    public_base = os.environ.get("PUBLIC_MEDIA_BASE_URL", "").rstrip("/")

    results: dict[str, Any] = dict(existing_log)

    for name in platforms:
        if not force and results.get(name, {}).get("status") == "published":
            print(f"[SKIP] {name} already published: {results[name].get('url')}")
            continue

        spec = cfg.get_platform(name)
        pub_at = cfg.get_publish_at(name)
        video_used = ""
        text_snapshot = spec.formatted_text()
        if name == "youtube_16x9":
            video_used = mp4_16x9.name
            pl_env = "YOUTUBE_PLAYLIST_ANIME" if cfg.mode == "anime" else "YOUTUBE_PLAYLIST_LIVEACTION"
            res = upload_youtube_video(
                mp4_16x9,
                spec,
                publish_at_iso=pub_at,
                thumbnail_path=thumb_path,
                playlist_id=os.environ.get(pl_env, ""),
                category_id=yt_cat,
                caption_path=srt_path,
            )
        elif name == "youtube_shorts":
            video_used = mp4_9x16.name
            res = upload_youtube_video(
                mp4_9x16,
                spec,
                publish_at_iso=pub_at,
                category_id=yt_cat,
            )
        elif name == "facebook":
            video_used = mp4_9x16.name
            pub_url = f"{public_base}/{cfg.episode_id}/{mp4_9x16.name}" if public_base else ""
            res = publish_facebook_reel(
                pub_url,
                spec,
                publish_at_iso=pub_at,
                video_path=mp4_9x16,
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
        else:
            continue

        results[name] = {
            "status": "published",
            "post_id": res["post_id"],
            "url": res["url"],
            "published_at": datetime.now().isoformat(),
            "scheduled_for": pub_at,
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
    parser = argparse.ArgumentParser(description="KoKo Studio Social Publisher (Local / GitHub Actions / Modal)")
    parser.add_argument("--episode", required=True, help="Path to episode folder or script.json")
    parser.add_argument("--platforms", default="", help="Comma-separated platforms")
    parser.add_argument("--init-config", action="store_true", help="Generate publish.json from script.json")
    parser.add_argument("--dry-run", action="store_true", help="Preview platform copy without calling APIs")
    parser.add_argument("--local-runner", action="store_true", help="Run upload directly without Modal (for GitHub Actions)")
    parser.add_argument("--captions-only", action="store_true", help="Attach/update .srt CC captions on already-published youtube_16x9")
    parser.add_argument("--force", action="store_true", help="Re-publish even if already recorded in publish_log.json")
    args = parser.parse_args()

    ep_dir = _resolve_episode_dir(args.episode)
    pub_path = ep_dir / "publish.json"
    if args.init_config:
        script = EpisodeScript.load(ep_dir)
        cfg = PublishConfig.from_script(script)
        cfg.save(pub_path)
        print(f"[INIT] Wrote {pub_path}")
        return
    if args.dry_run:
        run_dry_run(ep_dir, args.platforms)
        return
    if args.captions_only:
        import requests  # type: ignore
        from koko_studio.publisher.youtube import download_gdrive_file, upload_youtube_captions

        cfg = PublishConfig.load(pub_path)
        log = PublishLog(ep_dir / "publish_log.json")
        yt_rec = log.records.get("youtube_16x9", {})
        video_id = yt_rec.get("post_id", "")
        if not video_id:
            raise RuntimeError(f"No published youtube_16x9 video_id found in {ep_dir / 'publish_log.json'}")
        srt_dest = Path("/tmp/koko_pub_cache") / cfg.episode_id / "captions.srt"
        srt_dest.parent.mkdir(parents=True, exist_ok=True)
        if cfg.media_srt_url:
            print(f"[HTTP] Downloading .srt from {cfg.media_srt_url}...")
            r = requests.get(cfg.media_srt_url, timeout=60)
            r.raise_for_status()
            srt_dest.write_bytes(r.content)
        elif cfg.gdrive_srt_id:
            print(f"[GDRIVE] Downloading .srt ({cfg.gdrive_srt_id})...")
            download_gdrive_file(cfg.gdrive_srt_id, srt_dest)
        else:
            raise RuntimeError("No media_srt_url or gdrive_srt_id configured in publish.json")
        res = upload_youtube_captions(video_id, srt_dest, language="zh-Hant")
        print(f"[CAPTIONS] {res['action']} track {res['caption_id']} ({res['language']}) -> https://www.youtube.com/watch?v={video_id}")
        return
    if args.local_runner:
        cfg = PublishConfig.load(pub_path)
        targets = _parse_platforms(args.platforms, cfg)
        log = PublishLog(ep_dir / "publish_log.json")
        script_path = ep_dir / "script.json"
        if script_path.exists():
            date_tag = EpisodeScript.load(ep_dir).publish_date or datetime.now().strftime("%Y%m%d")
        else:
            date_tag = datetime.now().strftime("%Y%m%d")
        updated = execute_publish(
            json.loads(pub_path.read_text(encoding="utf-8")),
            date_tag,
            targets,
            log.records,
            force=args.force,
        )
        (ep_dir / "publish_log.json").write_text(
            json.dumps(updated, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        repo_root = Path(__file__).resolve().parent
        (repo_root / "PUBLISH_HISTORY.md").write_text(
            render_publish_history_markdown(repo_root / "episodes"), encoding="utf-8"
        )
        print(f"[DONE] Local/GHA publish updated {ep_dir / 'publish_log.json'} and PUBLISH_HISTORY.md")
        return
    print("Tip: use `--dry-run`, `--local-runner` (GitHub Actions / zero-Modal), or `modal run publish.py`.")


if __name__ == "__main__":
    _cli_main()
