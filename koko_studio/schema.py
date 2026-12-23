"""Typed schema and validation guardrails for KoKo Studio script.json."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from koko_studio.characters import EXPECTED_LANG_FOR_MODE
from koko_studio.config import FORBIDDEN_CAMERA_KEYWORDS

ModeType = Literal["liveaction", "anime"]
LangType = Literal["zh-TW", "ja-JP"]
PanType = Literal[
    "center",
    "left_focus",
    "right_focus",
    "pan_left_to_right",
    "pan_right_to_left",
]


@dataclass
class BgmSpec:
    instrument: str = "harp"
    prompt: str = ""
    duration_sec: float = 46.0
    seed: int = 42
    steps: int = 16
    volume: float = 0.22

    @property
    def filename(self) -> str:
        safe = self.instrument.strip().lower().replace(" ", "_")
        return f"bgm_solo_{safe}.wav"

    def build_prompt(self) -> str:
        base = self.prompt.strip()
        strict_guard = (
            f"strictly single instrument solo {self.instrument}, "
            "no drums, no percussion, no strings, no synth, no vocals, no sound effects"
        )
        if not base:
            return f"gentle warm {strict_guard}, clean studio recording"
        if "no vocals" in base.lower():
            return base
        return f"{base}, {strict_guard}"


@dataclass
class ShotSpec:
    shot_id: int
    subtitle_tc: str
    tts_text: str = ""
    keyframe_prompt: str = ""
    video_prompt: str = ""
    use_face_lock: bool = False
    use_char_ref: bool = False
    face_edit_prompt: str = ""
    native_s2v: bool = False
    end_card: bool = False
    pan_9x16: PanType = "center"
    seed: int = 1000
    duration_sec: float = 5.0
    kuchipaku_mouth_box: list[int] | None = None
    kuchipaku_base_tilt_deg: float = 0.0
    emotion: str = "default"

    @property
    def keyframe_name(self) -> str:
        return f"shot{self.shot_id}.jpg"

    @property
    def clip_name(self) -> str:
        return f"shot{self.shot_id}_silent.mp4"


@dataclass
class EpisodeScript:
    episode_id: str
    title_tc: str
    subtitle_cover_tc: str = ""
    publish_date: str = ""  # YYYYMMDD
    mode: ModeType = "liveaction"
    lang: LangType = "zh-TW"
    hero_ref_shot: int = 1
    bgm: BgmSpec = field(default_factory=BgmSpec)
    shots: list[ShotSpec] = field(default_factory=list)
    end_card_title_tc: str = ""
    end_card_cta_tc: str = "追蹤看更多"

    def validate(self) -> list[str]:
        """Return non-fatal QA warnings; raise ValueError on hard schema errors."""
        if not self.episode_id.strip():
            raise ValueError("episode_id is required")
        if self.mode not in ("liveaction", "anime"):
            raise ValueError(f"Unsupported mode: {self.mode}")
        if self.lang not in ("zh-TW", "ja-JP"):
            raise ValueError(f"Unsupported lang: {self.lang}")
        if not self.shots:
            raise ValueError("Episode must have at least one shot")

        seen_ids: set[int] = set()
        warnings: list[str] = []

        # Official KoKo Studio Dual-Track Rule: anime -> ja-JP, liveaction -> zh-TW
        expected_lang = EXPECTED_LANG_FOR_MODE.get(self.mode)
        if expected_lang and self.lang != expected_lang:
            warnings.append(
                f"Dual-track rule mismatch: mode='{self.mode}' normally uses lang='{expected_lang}', "
                f"but got lang='{self.lang}' (see docs/BRAND_AND_STYLES.md)."
            )
        for s in self.shots:
            if s.shot_id in seen_ids:
                raise ValueError(f"Duplicate shot_id: {s.shot_id}")
            seen_ids.add(s.shot_id)

            if s.use_face_lock and s.shot_id == self.hero_ref_shot:
                warnings.append(
                    f"Shot {s.shot_id} is hero_ref_shot and also has use_face_lock=True; "
                    "will generate with Z-Image-Turbo as the base reference."
                )

            # Pitfall #1 check: camera model names in b-roll / keyframe prompts
            prompt_lower = (s.keyframe_prompt or "").lower()
            for kw in FORBIDDEN_CAMERA_KEYWORDS:
                if kw in prompt_lower:
                    warnings.append(
                        f"Shot {s.shot_id} keyframe_prompt contains '{kw}' — "
                        "risk of physical camera/tripod hallucination (Spec Pitfall #1)."
                    )

            if self.mode == "anime" and s.native_s2v:
                warnings.append(
                    f"Shot {s.shot_id} has native_s2v=True in anime mode; "
                    "normally anime mode uses TI2V-5B + Zero-GPU Kuchipaku v4."
                )

        if self.hero_ref_shot not in seen_ids:
            raise ValueError(f"hero_ref_shot={self.hero_ref_shot} not found in shots")

        return warnings

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "EpisodeScript":
        bgm_raw = data.get("bgm", {})
        bgm = BgmSpec(
            instrument=bgm_raw.get("instrument", "harp"),
            prompt=bgm_raw.get("prompt", ""),
            duration_sec=float(bgm_raw.get("duration_sec", 46.0)),
            seed=int(bgm_raw.get("seed", 42)),
            steps=int(bgm_raw.get("steps", 16)),
            volume=float(bgm_raw.get("volume", 0.22)),
        )
        shots = [
            ShotSpec(
                shot_id=int(s["shot_id"]),
                subtitle_tc=s["subtitle_tc"],
                tts_text=s.get("tts_text", ""),
                keyframe_prompt=s.get("keyframe_prompt", ""),
                video_prompt=s.get("video_prompt", ""),
                use_face_lock=bool(s.get("use_face_lock", False)),
                use_char_ref=bool(s.get("use_char_ref", False)),
                face_edit_prompt=s.get("face_edit_prompt", ""),
                native_s2v=bool(s.get("native_s2v", False)),
                end_card=bool(s.get("end_card", False)),
                pan_9x16=s.get("pan_9x16", "center"),
                seed=int(s.get("seed", 1000 + int(s["shot_id"]))),
                duration_sec=float(s.get("duration_sec", 5.0)),
                kuchipaku_mouth_box=s.get("kuchipaku_mouth_box"),
                kuchipaku_base_tilt_deg=float(s.get("kuchipaku_base_tilt_deg", 0.0)),
                emotion=s.get("emotion", "default"),
            )
            for s in data.get("shots", [])
        ]
        shots.sort(key=lambda x: x.shot_id)
        return cls(
            episode_id=data["episode_id"],
            title_tc=data.get("title_tc", data["episode_id"]),
            subtitle_cover_tc=data.get("subtitle_cover_tc", ""),
            publish_date=data.get("publish_date", ""),
            mode=data.get("mode", "liveaction"),
            lang=data.get("lang", "zh-TW"),
            hero_ref_shot=int(data.get("hero_ref_shot", shots[0].shot_id if shots else 1)),
            bgm=bgm,
            shots=shots,
            end_card_title_tc=data.get("end_card_title_tc", ""),
            end_card_cta_tc=data.get("end_card_cta_tc", "追蹤看更多"),
        )

    @classmethod
    def load(cls, episode_path: str | Path) -> "EpisodeScript":
        p = Path(episode_path)
        if p.is_dir():
            p = p / "script.json"
        if not p.exists():
            raise FileNotFoundError(f"script.json not found at: {p}")
        with p.open("r", encoding="utf-8") as f:
            data = json.load(f)
        script = cls.from_dict(data)
        script.validate()
        return script
