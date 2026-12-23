"""Tests for Automated QA Gate, Emotion Voice Ref fallback, and 2D Anime template."""

from pathlib import Path

from koko_studio.config import VOICE_REFS, resolve_voice_ref
from koko_studio.qa_gate import text_similarity
from koko_studio.schema import EpisodeScript


def test_load_ep08_anime_template():
    ep_dir = Path(__file__).resolve().parents[1] / "episodes" / "ep08_anime_template"
    script = EpisodeScript.load(ep_dir)
    assert script.episode_id == "ep08_anime_template"
    assert script.mode == "anime"
    assert script.validate() == []
    assert script.shots[0].kuchipaku_mouth_box == [590, 395, 68, 42]
    assert script.shots[0].emotion == "warm"


def test_emotion_voice_ref_fallback():
    wav, txt = resolve_voice_ref("zh-TW", "surprised")
    # Since /vol doesn't exist locally, it must gracefully fall back to default ref
    assert wav == VOICE_REFS["zh-TW"]["wav"]
    assert txt == VOICE_REFS["zh-TW"]["txt"]


def test_qa_text_similarity():
    assert text_similarity("热腾腾的挂包超好吃哦！", "热腾腾的挂包超好吃哦") == 1.0
    assert text_similarity("热腾腾的挂包", "完全不一样的句子") < 0.3
