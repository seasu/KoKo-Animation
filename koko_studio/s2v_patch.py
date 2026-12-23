"""4D PyTorch native SDPA fallback patch for Wan2.2 attention.py (Spec Section 3.4).

Avoids slow/fragile flash-attn wheel compilation on Modal Slim Debian containers by
injecting a 4D (B, L, H, D) -> (B, H, L, D) PyTorch F.scaled_dot_product_attention
implementation directly into `/opt/Wan2.2/wan/modules/attention.py`.
"""

from __future__ import annotations

from pathlib import Path

SDPA_PATCH_MARKER = "# KOKO_STUDIO_4D_SDPA_PATCH"

SDPA_HELPER_CODE = f'''
{SDPA_PATCH_MARKER}
def _koko_sdpa_fallback(q, k, v, q_lens=None, k_lens=None, dropout_p=0.0, softmax_scale=None, causal=False, dtype=None, **kwargs):
    import torch
    import torch.nn.functional as F

    target_dtype = dtype if dtype is not None else q.dtype
    orig_dtype = q.dtype
    # Input layout in Wan2.2 is 4D: (B, L, H, D)
    q_t = q.to(target_dtype).transpose(1, 2)  # (B, H, Lq, D)
    k_t = k.to(target_dtype).transpose(1, 2)  # (B, H, Lk, D)
    v_t = v.to(target_dtype).transpose(1, 2)  # (B, H, Lk, D)

    attn_mask = None
    if k_lens is not None:
        b, _, lq, _ = q_t.shape
        lk = k_t.shape[2]
        mask = torch.zeros((b, 1, 1, lk), dtype=torch.bool, device=q_t.device)
        for i in range(b):
            valid_k = int(k_lens[i])
            if valid_k < lk:
                mask[i, :, :, valid_k:] = True
        attn_mask = torch.zeros((b, 1, 1, lk), dtype=target_dtype, device=q_t.device)
        attn_mask.masked_fill_(mask, float("-inf"))

    out = F.scaled_dot_product_attention(
        q_t,
        k_t,
        v_t,
        attn_mask=attn_mask,
        dropout_p=dropout_p,
        is_causal=causal,
        scale=softmax_scale,
    )
    return out.transpose(1, 2).to(orig_dtype)
'''


def patch_wan22_attention(attention_py_path: str | Path = "/opt/Wan2.2/wan/modules/attention.py") -> bool:
    """Idempotently patch Wan2.2 attention.py to route flash_attention() to 4D PyTorch SDPA."""
    path = Path(attention_py_path)
    if not path.exists():
        raise FileNotFoundError(f"Wan2.2 attention.py not found at {path}")

    src = path.read_text(encoding="utf-8")
    if SDPA_PATCH_MARKER in src:
        return False

    # Inject helper near top of file and intercept flash_attention(...) entry
    target = "def flash_attention("
    idx = src.find(target)
    if idx == -1:
        raise RuntimeError(f"Could not find `{target}` in {path}")

    # Find end of function signature line(s)
    colon_idx = src.find("):", idx)
    if colon_idx == -1:
        raise RuntimeError("Could not locate end of flash_attention signature")
    line_end = src.find("\n", colon_idx)

    injection = (
        "\n    return _koko_sdpa_fallback("
        "q, k, v, q_lens=q_lens, k_lens=k_lens, dropout_p=dropout_p, "
        "softmax_scale=softmax_scale, causal=causal, dtype=dtype)\n"
    )
    patched = src[:idx] + SDPA_HELPER_CODE + "\n" + src[idx : line_end + 1] + injection + src[line_end + 1 :]
    path.write_text(patched, encoding="utf-8")
    return True
