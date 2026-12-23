"""Tests for script.json schema validation and QA guardrails."""

from pathlib import Path

from koko_studio.schema import EpisodeScript


def test_load_ep07_template():
    ep_dir = Path(__file__).resolve().parents[1] / "episodes" / "ep07_template"
    script = EpisodeScript.load(ep_dir)
    assert script.episode_id == "ep07_template"
    assert script.mode == "liveaction"
    assert script.lang == "zh-TW"
    assert len(script.shots) == 4
    assert script.validate() == []
    assert script.bgm.filename == "bgm_solo_harp.wav"
    assert "no vocals" in script.bgm.build_prompt()


def test_pitfall1_camera_keyword_warning():
    script = EpisodeScript.from_dict(
        {
            "episode_id": "ep_test",
            "title_tc": "測試",
            "shots": [
                {
                    "shot_id": 1,
                    "subtitle_tc": "測試字幕",
                    "keyframe_prompt": "delicious food shot on ARRI Alexa Mini",
                }
            ],
        }
    )
    warnings = script.validate()
    assert any("arri" in w.lower() for w in warnings)
