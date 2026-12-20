#!/usr/bin/env python3
"""Tiny, runnable KV-cache calculator for the DeepSeek-V2 reading lab.

Run:  python3 scripts/lab_kv_cache.py

All values are *theoretical KV-cache element counts*. They ignore
allocator overhead, fragmentation, alignment and activations. This is a
teaching model, not a serving benchmark.
"""
from __future__ import annotations

from dataclasses import dataclass

# DeepSeek-V2 main-model hyper-parameters, Section 3.1.2 of arXiv:2405.04434v5.
V2 = dict(layers=60, heads=128, head_dim=128, groups=8, d_c=512, d_rope=64)


@dataclass(frozen=True)
class KVConfig:
    layers: int
    heads: int
    head_dim: int
    groups: int = 8
    d_c: int = 512
    d_rope: int = 64


def per_token_per_layer(scheme: str, cfg: KVConfig) -> int:
    """KV-cache *elements* for one token in one layer."""
    if scheme == "mha":
        return 2 * cfg.heads * cfg.head_dim
    if scheme == "gqa":
        return 2 * cfg.groups * cfg.head_dim
    if scheme == "mqa":
        return 2 * cfg.head_dim
    if scheme == "mla":
        return cfg.d_c + cfg.d_rope
    raise ValueError(f"unknown scheme: {scheme}")


def kv_elements(scheme: str, seq_len: int, batch: int = 1, cfg: KVConfig | None = None) -> int:
    """Total KV-cache elements for a batch and a sequence."""
    cfg = cfg or KVConfig(**V2)
    return per_token_per_layer(scheme, cfg) * cfg.layers * seq_len * batch


def pretty(n: int) -> str:
    if n >= 10**9:
        return f"{n / 10**9:.2f} B elements"
    if n >= 10**6:
        return f"{n / 10**6:.2f} M elements"
    return f"{n:,} elements"


def main() -> None:
    cfg = KVConfig(**V2)
    print("DeepSeek-V2 main-model configuration:", cfg)
    print("\nPer token per layer:")
    for scheme in ("mha", "gqa", "mqa", "mla"):
        print(f"  {scheme:>3}: {per_token_per_layer(scheme, cfg):>7,} elements")

    print("\nAt 128K tokens, batch=1, BF16 (2 bytes/element):")
    for scheme in ("mha", "gqa", "mqa", "mla"):
        n = kv_elements(scheme, 128 * 1024, cfg=cfg)
        print(f"  {scheme:>3}: {pretty(n):>18}  = {n * 2 / 1e9:>8.2f} GB")

    print("\nSanity check: MLA (d_c + d_rope) equals GQA with 2.25 groups:")
    print("  MLA per layer =", cfg.d_c + cfg.d_rope)
    print("  GQA(2.25)     =", 2 * 2.25 * cfg.head_dim)

    print("\nTeaching caveats:")
    print("  * 93.3% in the paper is relative to *DeepSeek 67B*, not to an arbitrary MHA.")
    print("  * These counts exclude activations, temporary buffers and framework overhead.")
    print("  * FP8/BF16 cache quantization and kernel choices change the real footprint.")


if __name__ == "__main__":
    main()
