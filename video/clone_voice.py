#!/usr/bin/env python3
"""Create the narration in the user's own voice with F5-TTS MLX.

Run with the Python 3.11 voice venv:
    HF_HOME="$PWD/.cache/hf" .cache/voice-venv/bin/python video/clone_voice.py

Inputs (local only, never committed):
  .cache/voice/ref-6.4s.wav         - 6.4s clip ending in silence, 24kHz mono
  .cache/voice/user-reference.m4a   - original user recording (voice sample)

Output: video/motion-build/clone-raw2/v01.wav … v08.wav (24kHz mono)
The clips are aligned to the timing of the previous voice-over so the motion
timeline stays in sync. Voice cloning consent: user supplied the recording for
this project.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
os.environ.setdefault("HF_HOME", str(PROJECT / ".cache" / "hf"))

import mlx.core as mx
from f5_tts_mlx.cfm import F5TTS
from f5_tts_mlx.generate import FRAMES_PER_SEC, SAMPLE_RATE, TARGET_RMS
from f5_tts_mlx.utils import convert_char_to_pinyin

REF = PROJECT / ".cache" / "voice" / "ref-6.4s.wav"
REF_TEXT = "大家好，今天我们来聊一聊人工智能。"
OUT = HERE / "motion-build" / "clone-raw2"

# Same script as build_motion_video.py, with a few pronunciation-oriented
# number/letter spellings for the cloned voice.
TARGET_DURATIONS = [6.892, 7.276, 8.481333, 6.540, 12.066667, 7.233333, 14.072000, 8.900000]
# Spoken-form normalization: numbers are written in Chinese for F5; only the
# acronyms that clearly survive zero-shot cloning are kept in Latin letters.
# The on-screen captions keep the compact technical notation.
SAYS = [
    "大模型每写一个字，都像在参加开卷考试：得先把前面的笔记，从头翻一遍。",
    "这本笔记叫 KV 缓存。上下文从四千到十二万八千，它也跟着变厚三十二倍。",
    "于是有人让几个注意力头共用笔记，比如 GQA、MQA。缓存省了，成绩却会掉一点。",
    "深度求索的办法更绝：别带整本笔记，只带一张摘要卡。它叫 MLA。",
    "一张五百一十二维的卡片，就装下一个 token 的键和值。需要的时候再展开；更妙的是，连展开都能被吸收进查询和输出的矩阵里。",
    "可位置信息怎么办？旋转位置编码和这种压缩不兼容。那就再加一条六十四维的小支路。",
    "结果，相对深度求索六十七 B，KV 缓存减少百分之九十三点三。最大吞吐量提升至五点七六倍；支持十二万八千上下文，每个 token 只激活两百一十亿个参数。",
    "这就是 MLA。用一张低秩摘要卡，换掉了完整的 K 和 V。完整图解，在 DeepSeek Papers。",
]
# Final takes. Scenes 5, 7 and 8 are generated as short phrase chunks and
# concatenated for clearer articulation. (text, target_seconds, seed)
TAKES = [
    [(SAYS[0], 6.892, 20261221)],
    [(SAYS[1], 7.276, 20261222)],
    [(SAYS[2], 8.481333, 20261223)],
    [(SAYS[3], 6.540, 20261224)],
    [("一张五百一十二维的卡片，就装下一个 token 的键和值。", 5.4, 20261235),
     ("需要的时候再展开；更妙的是，连展开都能被吸收进查询和输出的矩阵里。", 6.6, 20261236)],
    [(SAYS[5], 7.233333, 20261226)],
    [("结果，相对深度求索六十七 B，KV 缓存减少百分之九十三点三。", 5.8, 20261237),
     ("最大吞吐量提升至五点七六倍；支持十二万八千上下文，每个 token 只激活两百一十亿个参数。", 8.2, 20261238)],
    [("这就是 MLA。", 2.4, 20261239),
     ("用一张低秩摘要卡，换掉了完整的 K 和 V。", 3.9, 20261240),
     ("完整图解，在 DeepSeek Papers。", 2.5, 20261241)],
]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    audio, sr = sf.read(REF)
    if sr != SAMPLE_RATE:
        raise SystemExit(f"reference sample rate {sr} != {SAMPLE_RATE}")
    audio = mx.array(audio.astype(np.float32))
    rms = mx.sqrt(mx.mean(mx.square(audio)))
    if float(rms) < TARGET_RMS:
        audio = audio * TARGET_RMS / rms
    ref_samples = audio.shape[0]
    ref_duration = ref_samples / SAMPLE_RATE

    f5 = F5TTS.from_pretrained("lucasnewman/f5-tts-mlx")
    print("model loaded; reference", round(ref_duration, 2), "s", flush=True)

    for i, chunks in enumerate(TAKES, 1):
        out = OUT / f"v{i:02d}.wav"
        if out.exists() and "--force" not in sys.argv:
            print("skip existing", out.name, flush=True)
            continue
        pieces = []
        for text, target, seed in chunks:
            total = ref_duration + target
            frames = int(round(total * FRAMES_PER_SEC))
            txt = convert_char_to_pinyin([REF_TEXT + " " + text])
            wave, _ = f5.sample(
                mx.expand_dims(audio, axis=0),
                text=txt,
                duration=frames,
                steps=16,
                method="rk4",
                cfg_strength=2.0,
                sway_sampling_coef=-1.0,
                seed=seed,
            )
            wave = wave[ref_samples:]
            mx.eval(wave)
            pieces.append(np.asarray(wave, dtype=np.float32))
        data = np.concatenate(pieces)
        sf.write(out, data, SAMPLE_RATE)
        print("wrote", out.name, round(len(data) / SAMPLE_RATE, 2), "s", flush=True)

if __name__ == "__main__":
    main()
