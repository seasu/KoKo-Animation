"""Taiwan TTS pronunciation guards, Traditional->Simplified helper, and ASS subtitles."""

from __future__ import annotations

import re
from dataclasses import dataclass

# Pitfall #2: Taiwan polyphone & particle fixes before sending to Qwen3-TTS-Base
TW_PRONUNCIATION_REPLACEMENTS: tuple[tuple[str, str], ...] = (
    ("刈包", "挂包"),
    ("掛包", "挂包"),
    ("尾牙", "尾牙"),
    ("麻油雞", "麻油鸡"),
    ("湯圓", "汤圆"),
    ("鹹酥雞", "咸酥鸡"),
    ("蚵仔煎", "鹅阿煎"),
    ("喔", "哦"),
)

# Lightweight fallback Traditional->Simplified map when opencc is unavailable locally
_FALLBACK_T2S = str.maketrans(
    "這們來說時會過還點個為麼經發開關進樣當對著從給讓裡邊後頭無萬與氣樂學歡體實畫聲聽見觀視頻雙語繁簡轉換鏡運燈熱湯飯麵雞鴨魚肉菜湯圓聖誕節慶驚訝運氣貓耳條塊張種熱騰騰剛爐氣息",
    "这们来说时会过还点个为么经发开关进样当对着从给让里边后头无万与气乐学欢体实画声听见观视频双语繁简转换镜运灯热汤饭面鸡鸭鱼肉菜汤圆圣诞节庆惊讶运气猫耳条块张种热腾腾刚炉气息",
)


def prepare_tts_text(subtitle_tc: str, explicit_tts_text: str = "", lang: str = "zh-TW") -> str:
    """Prepare TTS input text while guarding against Cantonese drift & TW polyphones.

    Spec Section 3.2 (Pitfall #2):
    - Never feed Traditional Chinese directly into Qwen3-TTS (triggers Cantonese!).
    - Always convert zh-TW TTS text to Simplified Chinese and apply Taiwan polyphone fixes.
    - Keep visual subtitles 100% Traditional Chinese.
    """
    text = (explicit_tts_text or subtitle_tc).strip()
    if lang != "zh-TW":
        return text

    for src, dst in TW_PRONUNCIATION_REPLACEMENTS:
        text = text.replace(src, dst)

    try:
        from opencc import OpenCC  # type: ignore

        cc = OpenCC("t2s")
        text = cc.convert(text)
    except Exception:
        text = text.translate(_FALLBACK_T2S)

    # Re-apply trailing particle guard after conversion in case opencc kept 喔
    text = re.sub(r"喔(?=[！!？?。，,\s]|$)", "哦", text)
    return text


def wrap_subtitle_9x16(text: str, max_chars: int = 10) -> str:
    """Wrap Traditional Chinese subtitle for 9:16 vertical video (max 10 chars/line)."""
    clean = text.strip().replace("\\N", "\n")
    if "\n" in clean:
        return clean.replace("\n", r"\N")
    if len(clean) <= max_chars:
        return clean

    # Prefer breaking at Chinese punctuation near the middle
    punct_positions = [
        i + 1 for i, ch in enumerate(clean) if ch in "，、。！？：；… " and 3 <= i + 1 <= max_chars
    ]
    lines: list[str] = []
    remaining = clean
    while len(remaining) > max_chars:
        cut = max_chars
        local_punct = [
            i + 1 for i, ch in enumerate(remaining[:max_chars]) if ch in "，、。！？：；… "
        ]
        if local_punct and local_punct[-1] >= 4:
            cut = local_punct[-1]
        lines.append(remaining[:cut].strip())
        remaining = remaining[cut:].strip()
    if remaining:
        # Avoid dangling 1-2 char orphan line if we can rebalance
        if lines and len(remaining) <= 2 and len(lines[-1]) + len(remaining) <= max_chars + 1:
            lines[-1] = lines[-1] + remaining
        else:
            lines.append(remaining)
    _ = punct_positions
    return r"\N".join(lines)


def format_ass_time(seconds: float) -> str:
    """Format seconds into ASS timestamp H:MM:SS.cc."""
    s = max(0.0, float(seconds))
    cs_total = int(round(s * 100))
    cs = cs_total % 100
    sec_total = cs_total // 100
    sec = sec_total % 60
    min_total = sec_total // 60
    mins = min_total % 60
    hrs = min_total // 60
    return f"{hrs}:{mins:02d}:{sec:02d}.{cs:02d}"


@dataclass
class SubtitleEvent:
    start_sec: float
    end_sec: float
    text_tc: str
    style: str = "Default"


def build_ass_subtitles(
    events: list[SubtitleEvent],
    aspect: str = "16x9",
    font_name: str = "Noto Sans CJK TC",
) -> str:
    """Generate ASS subtitle script matching v5 spec Section 3.5.4.

    - 16:9: PlayRes 1248x704, Bold 64px, Outline 4.0, MarginV 34
    - 9:16: PlayRes 720x1280, Bold 58px, Outline 4.2, MarginV 195, MarginR 46, max 10 chars/line
    """
    if aspect == "16x9":
        play_x, play_y = 1248, 704
        font_size, outline, margin_l, margin_r, margin_v = 64, 4.0, 40, 40, 34
        cover_top_size, cover_bot_size, cover_sub_size = 98, 102, 32
        cover_top_mv, cover_bot_mv, cover_sub_mv = 22, 68, 20
    elif aspect == "9x16":
        play_x, play_y = 720, 1280
        font_size, outline, margin_l, margin_r, margin_v = 58, 4.2, 36, 46, 195
        cover_top_size, cover_bot_size, cover_sub_size = 86, 90, 28
        cover_top_mv, cover_bot_mv, cover_sub_mv = 95, 250, 198
    else:
        raise ValueError(f"Unsupported aspect: {aspect}")

    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {play_x}
PlayResY: {play_y}
ScaledBorderAndShadow: yes
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font_name},{font_size},&H00FFFFFF,&H000000FF,&H00181818,&H80000000,-1,0,0,0,100,100,1,0,1,{outline},1.5,2,{margin_l},{margin_r},{margin_v},1
Style: CoverTop,{font_name},{cover_top_size},&H0045E5FF,&H000000FF,&H00000000,&HB0000000,-1,0,0,0,100,100,2,0,1,7.0,3.5,8,28,28,{cover_top_mv},1
Style: CoverBottom,{font_name},{cover_bot_size},&H00FFFFFF,&H000000FF,&H00000000,&HB0000000,-1,0,0,0,100,100,2,0,1,7.5,3.5,2,28,28,{cover_bot_mv},1
Style: CoverSub,{font_name},{cover_sub_size},&H00E8E8E8,&H000000FF,&H00000000,&HA0000000,-1,0,0,0,100,100,1,0,1,3.0,1.5,2,28,28,{cover_sub_mv},1
Style: Cover,{font_name},{cover_top_size},&H0045E5FF,&H000000FF,&H00000000,&HB0000000,-1,0,0,0,100,100,2,0,1,7.0,3.5,8,28,28,{cover_top_mv},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header.rstrip("\n")]
    for ev in events:
        if ev.style in ("Cover", "CoverTop", "CoverBottom", "CoverSub"):
            txt = ev.text_tc.strip().replace("\n", r"\N")
        else:
            if aspect == "9x16":
                txt = wrap_subtitle_9x16(ev.text_tc, max_chars=10)
            else:
                raw_tc = ev.text_tc.strip()
                txt = (
                    wrap_subtitle_9x16(raw_tc, max_chars=21)
                    if ("\n" not in raw_tc and len(raw_tc) > 22)
                    else raw_tc.replace("\n", r"\N")
                )
        start_s = format_ass_time(ev.start_sec)
        end_s = format_ass_time(ev.end_sec)
        lines.append(f"Dialogue: 0,{start_s},{end_s},{ev.style},,0,0,0,,{txt}")
    return "\n".join(lines) + "\n"
