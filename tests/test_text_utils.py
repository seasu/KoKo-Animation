"""Tests for Taiwan TTS pronunciation guards and ASS subtitle generation."""

from koko_studio.text_utils import (
    SubtitleEvent,
    build_ass_subtitles,
    format_ass_time,
    prepare_tts_text,
    wrap_subtitle_9x16,
)


def test_tw_pronunciation_guards():
    # Pitfall #2: 刈包 -> 挂包, trailing 喔 -> 哦
    out = prepare_tts_text("熱騰騰的刈包超好吃喔！", lang="zh-TW")
    assert "挂包" in out
    assert "刈包" not in out
    assert out.endswith("哦！")
    assert "喔" not in out


def test_wrap_subtitle_9x16_max_10_chars():
    wrapped = wrap_subtitle_9x16("熱騰騰的刈包一打開，花生粉跟控肉香氣超迷人！", max_chars=10)
    lines = wrapped.split(r"\N")
    assert len(lines) >= 2
    assert all(len(line) <= 11 for line in lines)


def test_build_ass_subtitles_both_aspects():
    events = [SubtitleEvent(start_sec=0.0, end_sec=3.25, text_tc="這是繁體中文字幕喔！")]
    ass_16 = build_ass_subtitles(events, aspect="16x9")
    ass_9 = build_ass_subtitles(events, aspect="9x16")

    assert "PlayResX: 1248" in ass_16
    assert "Noto Sans CJK TC,64" in ass_16
    assert "34,1" in ass_16
    assert "這是繁體中文字幕喔！" in ass_16

    assert "PlayResX: 720" in ass_9
    assert "Noto Sans CJK TC,58" in ass_9
    assert ",46,195,1" in ass_9
    assert format_ass_time(65.5) == "0:01:05.50"
