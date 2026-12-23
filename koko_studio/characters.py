"""Structured Character Profile Registry for KoKo Studio Dual-Track Pipeline."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from koko_studio.config import (
    CHAR_REF_PATH,
    KOKO_VISUAL_PROMPT_ANIME,
    KOKO_VISUAL_PROMPT_LIVEACTION,
    MOUTH_SPRITES_PATH,
    VOICE_REFS,
)


@dataclass(frozen=True)
class CharacterProfile:
    character_id: str
    display_name: str
    mode: str  # "anime" | "liveaction"
    default_lang: str  # "ja-JP" | "zh-TW"
    voice_ref_wav: Path
    char_ref_image: Path | None
    lip_sync_engine: str
    visual_prompt: str
    tone_summary: str
    doc_path: str


CHARACTER_PROFILES: dict[str, CharacterProfile] = {
    "koko_anime": CharacterProfile(
        character_id="koko_anime",
        display_name="KoKo（2D 動漫版）",
        mode="anime",
        default_lang="ja-JP",
        voice_ref_wav=VOICE_REFS["ja-JP"]["wav"],
        char_ref_image=CHAR_REF_PATH,
        lip_sync_engine="kuchipaku_v4",
        visual_prompt=KOKO_VISUAL_PROMPT_ANIME,
        tone_summary="溫暖治癒、好奇心旺盛的日系番劇少女口吻（日文配音＋繁中字幕）",
        doc_path="docs/characters/koko_anime.md",
    ),
    "koko_liveaction": CharacterProfile(
        character_id="koko_liveaction",
        display_name="KoKo（實拍真人版）",
        mode="liveaction",
        default_lang="zh-TW",
        voice_ref_wav=VOICE_REFS["zh-TW"]["wav"],
        char_ref_image=None,
        lip_sync_engine="wan22_s2v_14b",
        visual_prompt=KOKO_VISUAL_PROMPT_LIVEACTION,
        tone_summary="親切自然的台灣鄰家少女口吻，零大陸腔、零播音腔（台灣中文配音＋繁中字幕）",
        doc_path="docs/characters/koko_liveaction.md",
    ),
}

EXPECTED_LANG_FOR_MODE: dict[str, str] = {
    "anime": "ja-JP",
    "liveaction": "zh-TW",
}


def get_character_for_mode(mode: str) -> CharacterProfile:
    key = "koko_anime" if mode == "anime" else "koko_liveaction"
    return CHARACTER_PROFILES[key]


_ = MOUTH_SPRITES_PATH
