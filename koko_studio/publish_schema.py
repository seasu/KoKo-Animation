"""Typed schema for publish.json and idempotent publish_log.json."""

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
    "bluesky",
)


@dataclass
class PlatformPostSpec:
    enabled: bool = True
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
    publish_at: str  # ISO-8601 e.g. "2027-01-23T18:00:00+08:00"
    mode: str = "anime"
    lang: str = "ja-JP"
    youtube_16x9: PlatformPostSpec = field(default_factory=PlatformPostSpec)
    youtube_shorts: PlatformPostSpec = field(default_factory=PlatformPostSpec)
    facebook: PlatformPostSpec = field(default_factory=PlatformPostSpec)
    threads: PlatformPostSpec = field(default_factory=PlatformPostSpec)
    x: PlatformPostSpec = field(default_factory=PlatformPostSpec)
    bluesky: PlatformPostSpec = field(default_factory=PlatformPostSpec)

    def get_platform(self, name: str) -> PlatformPostSpec:
        if name not in ALL_PLATFORMS:
            raise ValueError(f"Unknown platform: {name}. Choose from {ALL_PLATFORMS}")
        return getattr(self, name)

    @classmethod
    def from_script(cls, script: EpisodeScript, default_hour: str = "18:00:00+08:00") -> "PublishConfig":
        """Auto-generate a sensible dual-track publish.json draft from EpisodeScript."""
        if script.publish_date and len(script.publish_date) == 8:
            d = script.publish_date
            pub_iso = f"{d[0:4]}-{d[4:6]}-{d[6:8]}T{default_hour}"
        else:
            pub_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT10:00:00Z")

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
            publish_at=pub_iso,
            mode=script.mode,
            lang=script.lang,
            youtube_16x9=PlatformPostSpec(
                enabled=True,
                title=f"{script.title_tc}｜可可的台灣日常（{'動漫日配' if is_anime else '實拍台配'}）",
                caption=f"{summary}\n\n喜歡這集的話記得訂閱＋按讚，留言告訴可可你想看哪個台灣節氣或美食！",
                hashtags=base_tags,
                privacy="private",
            ),
            youtube_shorts=PlatformPostSpec(
                enabled=True,
                title=f"{script.title_tc} #Shorts",
                caption=summary,
                hashtags=base_tags + ["Shorts"],
                privacy="private",
            ),
            facebook=PlatformPostSpec(
                enabled=True,
                title=script.title_tc,
                caption=f"{script.title_tc}\n{summary}\n你也有聽過這個習俗嗎？留言跟我分享！",
                hashtags=base_tags,
                privacy="private",
            ),
            threads=PlatformPostSpec(
                enabled=True,
                title=script.title_tc,
                caption=f"{script.title_tc} 🐱\n{summary}\n大家覺得呢？",
                hashtags=base_tags[:3],
                privacy="public",
            ),
            x=PlatformPostSpec(
                enabled=is_anime,
                title=script.title_tc,
                caption=(
                    f"{script.title_tc} 🐱✨\n{summary}"
                    if not is_anime
                    else f"{script.title_tc} 🐱✨\n台湾の冬の豆知識をココがお届け！"
                ),
                hashtags=jp_tags if is_anime else base_tags[:3],
                privacy="public",
            ),
            bluesky=PlatformPostSpec(
                enabled=is_anime,
                title=script.title_tc,
                caption=f"{script.title_tc} 🐱✨\n{summary}",
                hashtags=jp_tags[:4] if is_anime else base_tags[:3],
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
        }
        for p in ALL_PLATFORMS:
            raw = data.get(p, {})
            kwargs[p] = PlatformPostSpec(
                enabled=bool(raw.get("enabled", False)),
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
        "| 集數 ID | 路線 | YouTube 16:9 | YT Shorts | Facebook | Threads | X.com | Bluesky |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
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
                f"{_cell('facebook')} | {_cell('threads')} | {_cell('x')} | {_cell('bluesky')} |"
            )

    if len(rows) == 6:
        rows.append("| *尚無自動發佈紀錄* | — | — | — | — | — | — | — |")

    return "\n".join(rows) + "\n"
