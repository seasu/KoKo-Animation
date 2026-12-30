"""Typed schema for publish.json (per-platform optimal times) and idempotent publish_log.json."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from koko_studio.schema import EpisodeScript

ALL_PLATFORMS = (
    "youtube_16x9",
    "youtube_shorts",
    "facebook",
    "threads",
    "x",
)

# Optimal Asia/Taipei (UTC+8) posting times per platform
OPTIMAL_TIME_SLOTS_TW: dict[str, str] = {
    "youtube_16x9": "18:00:00+08:00",   # After-work commute & dinner peak (TW)
    "facebook": "19:30:00+08:00",       # Post-dinner Reels peak (TW, cross-posts to IG)
    "youtube_shorts": "20:00:00+08:00", # 2h staggered after 16:9 to avoid notification clash
    "x": "20:00:00+08:00",              # JST 21:00 prime time in Japan + auto-reply YT link
    "threads": "21:00:00+08:00",        # Evening high-engagement discussion window (TW)
}


@dataclass
class PlatformPostSpec:
    enabled: bool = True
    publish_at: str = ""  # Optional per-platform ISO-8601 override
    title: str = ""
    caption: str = ""
    hashtags: list[str] = field(default_factory=list)
    privacy: str = "private"  # "private" (recommended for schedule/review) | "public" | "unlisted"

    def formatted_text(self) -> str:
        tags = " ".join(t if t.startswith("#") else f"#{t}" for t in self.hashtags)
        parts = [p for p in [self.caption.strip(), tags.strip()] if p]
        return "\n\n".join(parts)


@dataclass
class PublishConfig:
    episode_id: str
    publish_at: str  # Default ISO-8601 date/time fallback
    mode: str = "anime"
    lang: str = "ja-JP"
    category_id: str = ""  # Optional YouTube category override ("1" Film/Animation, "10" Music)
    gdrive_16x9_id: str = ""  # Optional Google Drive file ID for Modal-free GitHub Actions publish
    gdrive_9x16_id: str = ""
    gdrive_thumbnail_id: str = ""
    gdrive_srt_id: str = ""  # Optional external .srt CC subtitle file ID (requires youtube.force-ssl scope)
    media_16x9_url: str = ""  # Optional direct HTTPS asset URL (e.g., GitHub Release asset)
    media_9x16_url: str = ""
    media_thumbnail_url: str = ""
    media_srt_url: str = ""
    youtube_16x9: PlatformPostSpec = field(default_factory=PlatformPostSpec)
    youtube_shorts: PlatformPostSpec = field(default_factory=PlatformPostSpec)
    facebook: PlatformPostSpec = field(default_factory=PlatformPostSpec)
    threads: PlatformPostSpec = field(default_factory=PlatformPostSpec)
    x: PlatformPostSpec = field(default_factory=PlatformPostSpec)

    def get_platform(self, name: str) -> PlatformPostSpec:
        if name not in ALL_PLATFORMS:
            raise ValueError(f"Unknown platform: {name}. Choose from {ALL_PLATFORMS}")
        return getattr(self, name)

    def get_publish_at(self, name: str) -> str:
        spec = self.get_platform(name)
        return spec.publish_at or self.publish_at

    @classmethod
    def from_script(cls, script: EpisodeScript) -> "PublishConfig":
        """Auto-generate a dual-track publish.json with per-platform optimal posting times."""
        if script.publish_date and len(script.publish_date) == 8:
            d = script.publish_date
            date_prefix = f"{d[0:4]}-{d[4:6]}-{d[6:8]}"
        else:
            date_prefix = datetime.now(timezone.utc).strftime("%Y-%m-%d")

        def _slot(plat: str) -> str:
            return f"{date_prefix}T{OPTIMAL_TIME_SLOTS_TW[plat]}"

        summary = " ".join(s.subtitle_tc for s in script.shots[:2]).strip()
        is_anime = script.mode == "anime"

        base_tags = (
            ["KoKo", "台灣文化", "2D動畫", "日文配音", "AI動畫"]
            if is_anime
            else ["KoKo", "台灣文化", "台灣美食", "短影音", "AI影片"]
        )
        jp_tags = ["KoKo", "台湾グルメ", "猫耳", "オリジナルアニメ", "台湾文化"]

        return cls(
            episode_id=script.episode_id,
            publish_at=_slot("youtube_16x9"),
            mode=script.mode,
            lang=script.lang,
            youtube_16x9=PlatformPostSpec(
                enabled=True,
                publish_at=_slot("youtube_16x9"),
                title=f"{script.title_tc}｜可可的台灣日常（{'動漫日配' if is_anime else '實拍台配'}）",
                caption=f"{summary}\n\n喜歡這集的話記得訂閱＋按讚，留言告訴可可你想看哪個台灣節氣或美食！",
                hashtags=base_tags,
                privacy="private",
            ),
            youtube_shorts=PlatformPostSpec(
                enabled=True,
                publish_at=_slot("youtube_shorts"),
                title=f"{script.title_tc} #Shorts",
                caption=summary,
                hashtags=base_tags + ["Shorts"],
                privacy="private",
            ),
            facebook=PlatformPostSpec(
                enabled=False,  # Handled via Muse (personal profile auto-syncs to IG); not Meta Page API
                publish_at=_slot("facebook"),
                title=script.title_tc,
                caption=f"{script.title_tc}\n{summary}\n你也有聽過這個習俗嗎？留言跟我分享！",
                hashtags=base_tags,
                privacy="private",
            ),
            threads=PlatformPostSpec(
                enabled=False,  # Handled via Muse; not Threads Graph API
                publish_at=_slot("threads"),
                title=script.title_tc,
                caption=f"{script.title_tc} 🐱\n{summary}\n大家覺得呢？",
                hashtags=base_tags[:3],
                privacy="public",
            ),
            x=PlatformPostSpec(
                enabled=False,  # X.com switched to Pay-Per-Use in 2026; disabled by default ($0 policy)
                publish_at=_slot("x"),
                title=script.title_tc,
                caption=(
                    f"{script.title_tc} 🐱✨\n{summary}"
                    if not is_anime
                    else f"{script.title_tc} 🐱✨\n台湾の冬の豆知識をココがお届け！"
                ),
                hashtags=jp_tags if is_anime else base_tags[:3],
                privacy="public",
            ),
        )

    def save(self, path: str | Path) -> None:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(asdict(self), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> "PublishConfig":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        kwargs: dict[str, Any] = {
            "episode_id": data["episode_id"],
            "publish_at": data["publish_at"],
            "mode": data.get("mode", "anime"),
            "lang": data.get("lang", "ja-JP"),
            "category_id": data.get("category_id", ""),
            "gdrive_16x9_id": data.get("gdrive_16x9_id", ""),
            "gdrive_9x16_id": data.get("gdrive_9x16_id", ""),
            "gdrive_thumbnail_id": data.get("gdrive_thumbnail_id", ""),
            "gdrive_srt_id": data.get("gdrive_srt_id", ""),
            "media_16x9_url": data.get("media_16x9_url", ""),
            "media_9x16_url": data.get("media_9x16_url", ""),
            "media_thumbnail_url": data.get("media_thumbnail_url", ""),
            "media_srt_url": data.get("media_srt_url", ""),
        }
        for p in ALL_PLATFORMS:
            raw = data.get(p, {})
            kwargs[p] = PlatformPostSpec(
                enabled=bool(raw.get("enabled", False)),
                publish_at=raw.get("publish_at", ""),
                title=raw.get("title", ""),
                caption=raw.get("caption", ""),
                hashtags=list(raw.get("hashtags", [])),
                privacy=raw.get("privacy", "private"),
            )
        return cls(**kwargs)


class PublishLog:
    """Idempotent record of published posts per episode (prevents double-posting)."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.records: dict[str, dict[str, Any]] = {}
        if self.path.exists():
            self.records = json.loads(self.path.read_text(encoding="utf-8"))

    def is_published(self, platform: str) -> bool:
        rec = self.records.get(platform)
        return bool(rec and rec.get("status") == "published" and rec.get("post_id"))

    def get_url(self, platform: str) -> str:
        return str(self.records.get(platform, {}).get("url", ""))

    def mark_published(
        self,
        platform: str,
        post_id: str,
        url: str,
        *,
        title: str = "",
        text_snapshot: str = "",
        video_file: str = "",
        scheduled_for: str = "",
        reply_id: str = "",
        extra: dict[str, Any] | None = None,
    ) -> None:
        self.records[platform] = {
            "status": "published",
            "post_id": post_id,
            "url": url,
            "published_at": datetime.now(timezone.utc).isoformat(),
            "scheduled_for": scheduled_for,
            "video_file": video_file,
            "title": title,
            "text_snapshot": text_snapshot,
            "reply_id": reply_id,
            **(extra or {}),
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def render_publish_history_markdown(episodes_root: str | Path) -> str:
    """Scan episodes/*/publish_log.json and render a clean PUBLISH_HISTORY.md table."""
    root = Path(episodes_root)
    rows: list[str] = [
        "# KoKo Studio 已發佈影音總覽表（Publish History）",
        "",
        "> 本檔由 `publish.py` 自動生成，記錄每集於各平台的公開連結與發佈快照。",
        "",
        "| 集數 ID | 路線 | YouTube 16:9 | YT Shorts | Facebook | Threads | X.com |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    if root.exists():
        for ep_dir in sorted(p for p in root.iterdir() if p.is_dir()):
            log_path = ep_dir / "publish_log.json"
            if not log_path.exists():
                continue
            log = PublishLog(log_path)
            if not log.records:
                continue
            pub_path = ep_dir / "publish.json"
            mode = "-"
            if pub_path.exists():
                mode = PublishConfig.load(pub_path).mode

            def _cell(plat: str) -> str:
                rec = log.records.get(plat)
                if not rec or rec.get("status") != "published":
                    return "—"
                url = rec.get("url", "")
                return f"[已發佈]({url})" if url else "✅"

            rows.append(
                f"| `{ep_dir.name}` | `{mode}` | {_cell('youtube_16x9')} | {_cell('youtube_shorts')} | "
                f"{_cell('facebook')} | {_cell('threads')} | {_cell('x')} |"
            )

    if len(rows) == 6:
        rows.append("| *尚無自動發佈紀錄* | — | — | — | — | — | — |")

    return "\n".join(rows) + "\n"
