"""Tests for multi-platform publishing schema, idempotency, YouTube metadata, and X reply-link."""

from pathlib import Path

from koko_studio.publish_schema import PublishConfig, PublishLog, render_publish_history_markdown
from koko_studio.publisher.x_twitter import build_x_post_and_reply
from koko_studio.publisher.youtube import build_youtube_metadata
from koko_studio.schema import EpisodeScript


def test_publish_config_dual_track_generation(tmp_path: Path):
    anime_dir = Path(__file__).resolve().parents[1] / "episodes" / "ep08_anime_template"
    anime_script = EpisodeScript.load(anime_dir)
    cfg = PublishConfig.from_script(anime_script)
    assert cfg.publish_at == "2027-02-01T18:00:00+08:00"
    assert cfg.get_publish_at("youtube_16x9") == "2027-02-01T18:00:00+08:00"
    assert cfg.get_publish_at("facebook") == "2027-02-01T19:30:00+08:00"
    assert cfg.get_publish_at("youtube_shorts") == "2027-02-01T20:00:00+08:00"
    assert cfg.get_publish_at("x") == "2027-02-01T20:00:00+08:00"
    assert cfg.get_publish_at("threads") == "2027-02-01T21:00:00+08:00"
    assert cfg.youtube_16x9.enabled is True
    assert cfg.youtube_shorts.enabled is True
    assert cfg.x.enabled is False
    assert "#Shorts" in cfg.youtube_shorts.title

    out = tmp_path / "publish.json"
    cfg.save(out)
    reloaded = PublishConfig.load(out)
    assert reloaded.episode_id == "ep08_anime_template"
    assert reloaded.x.hashtags == cfg.x.hashtags


def test_publish_log_idempotency(tmp_path: Path):
    log_path = tmp_path / "publish_log.json"
    log = PublishLog(log_path)
    assert log.is_published("youtube_16x9") is False

    log.mark_published("youtube_16x9", "vid123", "https://www.youtube.com/watch?v=vid123")
    log2 = PublishLog(log_path)
    assert log2.is_published("youtube_16x9") is True
    assert log2.get_url("youtube_16x9") == "https://www.youtube.com/watch?v=vid123"


def test_youtube_metadata_schedule_forces_private():
    anime_dir = Path(__file__).resolve().parents[1] / "episodes" / "ep08_anime_template"
    cfg = PublishConfig.from_script(EpisodeScript.load(anime_dir))
    body = build_youtube_metadata(cfg.youtube_16x9, publish_at_iso=cfg.publish_at)
    assert body["status"]["privacyStatus"] == "private"
    assert body["status"]["publishAt"] == cfg.publish_at
    assert body["snippet"]["categoryId"] == "1"


def test_x_post_strips_external_url_and_puts_in_reply():
    anime_dir = Path(__file__).resolve().parents[1] / "episodes" / "ep08_anime_template"
    cfg = PublishConfig.from_script(EpisodeScript.load(anime_dir))
    cfg.x.caption = "Check this out https://youtube.com/watch?v=abc"
    main_text, reply_text = build_x_post_and_reply(cfg.x, youtube_url="https://www.youtube.com/watch?v=vid123")
    assert "http" not in main_text
    assert "https://www.youtube.com/watch?v=vid123" in reply_text


def test_publish_log_snapshot_and_history_markdown(tmp_path: Path):
    ep_dir = tmp_path / "ep06_weya_anime"
    ep_dir.mkdir()
    log = PublishLog(ep_dir / "publish_log.json")
    log.mark_published(
        "youtube_16x9",
        "yt_abc",
        "https://www.youtube.com/watch?v=yt_abc",
        title="尾牙動漫版",
        text_snapshot="完整文案 #KoKo",
        video_file="ep06_weya_anime_16x9_20270123.mp4",
        scheduled_for="2027-01-23T18:00:00+08:00",
    )
    assert log.records["youtube_16x9"]["text_snapshot"] == "完整文案 #KoKo"
    md = render_publish_history_markdown(tmp_path)
    assert "`ep06_weya_anime`" in md
    assert "[已發佈](https://www.youtube.com/watch?v=yt_abc)" in md
