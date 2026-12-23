"""Tests for S2V num_clip, 1.0x sync, 9:16 crop/pan, BGM ducking, and SDPA patch."""

from pathlib import Path

from koko_studio.audio_utils import build_sidechain_mix_filter
from koko_studio.s2v_patch import SDPA_PATCH_MARKER, patch_wan22_attention
from koko_studio.video_utils import (
    build_16x9_normalize_vf,
    build_9x16_crop_vf,
    compute_s2v_num_clip,
    vo_delay_for_shot,
)


def test_compute_s2v_num_clip_pitfall3():
    assert compute_s2v_num_clip(3.8, end_card=False) == 1
    assert compute_s2v_num_clip(4.7, end_card=False) == 2
    assert compute_s2v_num_clip(5.4, end_card=False) == 2
    assert compute_s2v_num_clip(3.2, end_card=True) == 2


def test_s2v_1x_sync_never_uses_setpts_slowdown():
    assert vo_delay_for_shot(native_s2v=True) == 0.0
    assert vo_delay_for_shot(native_s2v=False) == 0.22

    vf_s2v = build_16x9_normalize_vf(target_duration_sec=6.0, native_s2v=True, source_duration_sec=5.1)
    assert "force_original_aspect_ratio=increase:flags=lanczos,crop=1248:704" in vf_s2v
    assert "tpad=stop_mode=clone" in vf_s2v
    assert "*PTS" not in vf_s2v

    vf_broll = build_16x9_normalize_vf(target_duration_sec=6.0, native_s2v=False, source_duration_sec=5.0)
    assert "*PTS" in vf_broll


def test_9x16_smart_framing():
    assert "(iw-396)/2" in build_9x16_crop_vf("center", 5.0)
    assert "(iw-396)*0.20" in build_9x16_crop_vf("left_focus", 5.0)
    assert "min(1,t/5.000)" in build_9x16_crop_vf("pan_left_to_right", 5.0)


def test_sidechain_mix_filter():
    fc = build_sidechain_mix_filter(0, 1, total_duration_sec=32.0, bgm_volume=0.22)
    assert "lowpass=f=6800" in fc
    assert "equalizer=f=2400" in fc
    assert "sidechaincompress=threshold=0.015:ratio=5.0:attack=20:release=450" in fc
    assert "loudnorm=I=-14:TP=-1.5:LRA=11" in fc


def test_wan22_sdpa_patch_idempotent(tmp_path: Path):
    fake_attn = tmp_path / "attention.py"
    fake_attn.write_text(
        "def flash_attention(q, k, v, q_lens=None, k_lens=None, dropout_p=0.0, softmax_scale=None, causal=False, dtype=None):\n"
        "    raise ImportError('no flash_attn')\n",
        encoding="utf-8",
    )
    assert patch_wan22_attention(fake_attn) is True
    assert SDPA_PATCH_MARKER in fake_attn.read_text(encoding="utf-8")
    assert "_koko_sdpa_fallback(" in fake_attn.read_text(encoding="utf-8")
    # Second call should be a no-op
    assert patch_wan22_attention(fake_attn) is False
