#!/usr/bin/env python3
"""DeepSeek-V2 §2.1.2 — a narrated motion-graphics short (not a slide deck).

Outputs (in video/): deepseek-v2-mla-75s.mp4 + cover + srt + script.

Dependencies:
  - Pillow, numpy: bundled Python
  - edge-tts:  python -m pip install --target .cache/tts edge-tts
  - ffmpeg:    pip install --target .cache/video imageio-ffmpeg (or system ffmpeg)

Run: python3 video/build_motion_video.py
"""
from __future__ import annotations

import json
import math
import os
import random
import shutil
import subprocess
import sys
import time
import wave
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
BUILD = HERE / "motion-build"
BUILD.mkdir(exist_ok=True)

sys.path.insert(0, str(PROJECT / ".cache" / "video"))
try:
    import imageio_ffmpeg  # type: ignore
    FFMPEG = shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
    FFMPEG = shutil.which("ffmpeg")
if not FFMPEG:
    raise SystemExit("ffmpeg not found")

W, H = 1080, 1920
FPS = 30
VOICE = "zh-CN-XiaoxiaoNeural"
RATE = "+8%"
LEAD, GAP, TAIL = 0.45, 0.42, 0.50

BG = (5, 14, 12)
WHITE = (235, 247, 240)
MUTED = (132, 158, 149)
DIM = (72, 101, 93)
DIMLINE = (28, 58, 51)
CYAN = (99, 230, 193)
CYAN_D = (43, 117, 99)
CYAN_DD = (19, 59, 50)
AMBER = (255, 176, 108)
AMBER_D = (139, 88, 52)
CARD = (10, 27, 24)

FONTDIR = HERE / "fonts"
NOTO_SC = FONTDIR / "NotoSansSC" / "NotoSansSC-wght.ttf"
OPENMONO = FONTDIR / "OpenMonoNerd"


@lru_cache(maxsize=None)
def f_sans(size, bold=False):
    # Noto Sans SC (variable) for Chinese + fallback Latin.
    f = ImageFont.truetype(str(NOTO_SC), size)
    f.set_variation_by_name("Bold" if bold else "Regular")
    return f


@lru_cache(maxsize=None)
def f_mono(size, bold=True):
    # OpenMono Nerd is a monospaced Latin/digit/icon face (no CJK coverage).
    return ImageFont.truetype(str(OPENMONO / f"OpenMonoNerd-{'Bold' if bold else 'Medium'}.ttf"), size)


SCENES = [
    dict(say="大模型每写一个字，都像在参加开卷考试：得先把前面的笔记，从头翻一遍。",
         caption="大模型每写一个字，\n都像在参加开卷考试。"),
    dict(say="这本笔记叫 KV 缓存。上下文从四千到十二万八千，它也跟着变厚三十二倍。",
         caption="这本笔记，叫 KV 缓存。\n上下文 ×32，它也 ×32。"),
    dict(say="于是有人让几个注意力头共用笔记，比如 GQA、MQA。缓存省了，成绩却会掉一点。",
         caption="GQA / MQA：共用笔记\n缓存省了，成绩会掉一点。"),
    dict(say="深度求索的办法更绝：别带整本笔记，只带一张摘要卡。它叫 MLA。",
         caption="别带整本笔记，\n只带一张摘要卡。它叫 MLA。"),
    dict(say="一张五百一十二维的卡片，就装下一个 token 的键和值。需要的时候再展开；更妙的是，连展开都能被吸收进查询和输出的矩阵里。",
         caption="512 维摘要卡，装下 K 和 V。\n展开还能被 Q / O 吸收。"),
    dict(say="可位置信息怎么办？旋转位置编码和这种压缩不兼容。那就再加一条六十四维的小支路。",
         caption="RoPE 与低秩压缩不兼容\n再加一条 64 维的小支路。"),
    dict(say="结果，相对深度求索六十七 B，KV 缓存减少百分之九十三点三。最大吞吐量提升至五点七六倍；支持十二万八千上下文，每个 token 只激活两百一十亿个参数。",
         caption="相对 DeepSeek 67B：\nKV cache 减少 93.3% · 吞吐 5.76×\n128K 上下文 · 每 token 激活 21B"),
    dict(say="这就是 MLA。用一张低秩摘要卡，换掉了完整的 K 和 V。完整图解，在 DeepSeek Papers。",
         caption="MLA：一张低秩摘要卡\n完整图解在 DeepSeek Papers"),
]

TAGS = ["开卷考试", "KV CACHE ×32", "共享 KV", "LOW-RANK", "ABSORB", "ROPE / 64D", "RESULTS", "MLA"]

# ---------------------------------------------------------------------------
# Timing / audio
# ---------------------------------------------------------------------------
def run(cmd, **kw):
    subprocess.run(cmd, check=True, **kw)


def synth():
    audio_dir = BUILD / "voice"
    audio_dir.mkdir(exist_ok=True)
    env = os.environ.copy()
    env["PYTHONPATH"] = str(PROJECT / ".cache" / "tts") + os.pathsep + env.get("PYTHONPATH", "")
    for i, s in enumerate(SCENES, 1):
        mp3 = audio_dir / f"v{i:02d}.mp3"
        wav = audio_dir / f"v{i:02d}.wav"
        run([sys.executable, "-m", "edge_tts", "--voice", VOICE, "--rate=" + RATE,
             "--text", s["say"], "--write-media", str(mp3)], env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        run([FFMPEG, "-y", "-loglevel", "error", "-i", str(mp3), "-ar", "48000", "-ac", "1",
             "-c:a", "pcm_s16le", str(wav)])
    return audio_dir


def wav_len(p):
    with wave.open(str(p), "rb") as w:
        return w.getnframes() / w.getframerate()


def build_audio(audio_dir):
    durs = [wav_len(audio_dir / f"v{i:02d}.wav") for i in range(1, 9)]
    out = BUILD / "narration.wav"
    sr = 48000
    lead = b"\0\0" * int(LEAD * sr)
    gap = b"\0\0" * int(GAP * sr)
    tail = b"\0\0" * int(TAIL * sr)
    chunks = [lead]
    starts, ends = [], []
    t = LEAD
    for i, d in enumerate(durs):
        starts.append(t)
        with wave.open(str(audio_dir / f"v{i+1:02d}.wav"), "rb") as w:
            chunks.append(w.readframes(w.getnframes()))
        t += d
        ends.append(t)
        if i < 7:
            chunks.append(gap)
            t += GAP
    chunks.append(tail)
    t += TAIL
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(b"".join(chunks))
    # each scene starts at its voice start; the first scene starts at 0 (with a short lead-in).
    cuts = [0.0] + starts[1:] + [t]
    return out, t, starts, ends, cuts


def srt_time(t):
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def write_docs(starts, ends, cuts):
    def wrap_say(s):
        # compact subtitle text (use the on-screen caption for the SRT too)
        return s
    srt = []
    for i, s in enumerate(SCENES):
        srt.append(f"{i+1}\n{srt_time(starts[i])} --> {srt_time(ends[i] + (GAP if i < 7 else TAIL))}\n{s['caption']}\n")
    (HERE / "deepseek-v2-mla-75s.srt").write_text("\n".join(srt), encoding="utf-8")
    md = ["# DeepSeek-V2 §2.1.2 · 短视频口播稿（声纹克隆版）", "",
          f"时长：约 {cuts[-1]:.0f} 秒 · 1080×1920 · 30fps", "",
          "配音：F5-TTS MLX zero-shot 声纹克隆（用户本人提供的录音）+ 高频提亮 EQ。", "",
          "字体：OpenMono Nerd（英文 / 数字 / 公式） + Noto Sans SC（中文）。", "",
          "来源：DeepSeek-V2, arXiv:2405.04434v5, §2.1.2", "",
          "风格：开卷考试类比 · 动态图形 · 无 PPT 式要点页", ""]
    for i, s in enumerate(SCENES):
        md += [f"## 镜头 {i+1:02d}  ({cuts[i]:.1f}s → {cuts[i+1]:.1f}s)", "", "**配音**", "", s["say"], "", "**画面文字**", "", s["caption"].replace("\n", "  \n"), ""]
    md += ["## 数字口径", "",
           "相对 DeepSeek 67B 的论文报告值：KV cache −93.3%，最大生成吞吐 5.76×，训练成本 −42.5%；128K 上下文；236B 总参数 / 21B 激活。",
           "", "每层每 token 的 MHA K+V 元素数为 2×128×128=32,768；MLA 主 latent 为 512 维（另有 64 维 RoPE 支路）。",
           "", "AI 辅助内容，非 DeepSeek 官方；引用以论文为准。"]
    (HERE / "deepseek-v2-mla-75s-script.md").write_text("\n".join(md) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Drawing helpers
# ---------------------------------------------------------------------------
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


def mix(a, b, t):
    return a + (b - a) * t


def tc(alpha=255):
    return CYAN + (int(alpha),)


def rounded(d, xy, r=24, fill=None, outline=None, width=2):
    d.rounded_rectangle(xy, radius=r, fill=fill, outline=outline, width=width)


def arrow(d, p1, p2, color=CYAN, width=4, head=18):
    x1, y1 = p1; x2, y2 = p2
    d.line((x1, y1, x2, y2), fill=color, width=width)
    a = math.atan2(y2 - y1, x2 - x1)
    for sign in (-1, 1):
        ang = a + math.pi + sign * math.pi / 6.5
        d.line((x2, y2, x2 + head * math.cos(ang), y2 + head * math.sin(ang)), fill=color, width=width)


def glow_dot(d, x, y, r, color=CYAN, alpha=130):
    for k in range(4, 0, -1):
        rr = r + k * 5
        d.ellipse((x - rr, y - rr, x + rr, y + rr), fill=color + (alpha // (k + 1),))
    d.ellipse((x - r, y - r, x + r, y + r), fill=color + (255,))


def wrap_text(draw, text, font, maxw):
    out = []
    for para in text.split("\n"):
        cur = ""
        for ch in para:
            if draw.textlength(cur + ch, font=font) > maxw and cur:
                out.append(cur); cur = ch
            else:
                cur += ch
        if cur:
            out.append(cur)
    return out


def make_bg():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    x = xx / W; y = yy / H
    g1 = np.exp(-(((x - .5) * 1.0) ** 2 + ((y - .30) * .9) ** 2) * 4.5)
    g2 = np.exp(-(((x - .55) * .8) ** 2 + ((y - .84) * .7) ** 2) * 6.0)
    r = np.full((H, W), 4.0, np.float32) + 7 * (1 - y) ** 2
    g = np.full((H, W), 12.0, np.float32) + 21 * (1 - y) + 11 * g1 + 5 * g2
    b = np.full((H, W), 11.0, np.float32) + 18 * (1 - y) + 10 * g1 + 6 * g2
    img = np.stack([r, g, b], axis=-1)
    noise = np.random.default_rng(3).normal(0, 1.3, (H, W, 1)).astype(np.float32)
    img += noise
    out = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(out)
    for gy in range(150, H, 64):
        for gx in range(44, W, 64):
            d.point((gx, gy), fill=(22, 52, 46))
    return out


BG_IMG = make_bg()
_rng = np.random.default_rng(7)
STARS = [(float(_rng.uniform(0, W)), float(_rng.uniform(0, H)), float(_rng.uniform(.25, .9)),
          float(_rng.uniform(0, 6.28)), float(_rng.uniform(.8, 2.0))) for _ in range(52)]


def ambient(d, t):
    for x0, y0, speed, phase, r in STARS:
        y = (y0 - t * speed * 10) % H
        a = int(15 + 18 * (0.5 + 0.5 * math.sin(t * 1.2 + phase)))
        if a > 0:
            d.ellipse((x0 - r, y - r, x0 + r, y + r), fill=(100, 230, 190, a))


def top_hud(d, idx, t, total):
    d.text((84, 48), "DEEPSEEK-V2   ///   LOW-RANK KV COMPRESSION", font=f_mono(23), fill=CYAN_D)
    d.text((84, 86), f"{idx+1:02d}   {TAGS[idx]}", font=f_sans(34, True), fill=WHITE)
    d.text((996, 88), f"{idx+1:02d} / 08", font=f_mono(28), fill=DIM, anchor="ra")
    d.line((84, 136, 996, 136), fill=DIMLINE, width=2)
    x = 84 + int(912 * clamp(t / total))
    d.line((84, 136, x, 136), fill=CYAN, width=4)
    d.ellipse((x - 5, 131, x + 5, 141), fill=CYAN)


def foot_hud(d):
    d.text((84, 1812), "DEEPSEEK PAPERS   ///   中文论文解读", font=f_sans(22), fill=DIM)
    d.text((996, 1812), "ARXIV:2405.04434v5", font=f_mono(22), fill=DIM, anchor="ra")


def captions(d, i):
    text = SCENES[i]["caption"]
    font = f_sans(44, True)
    lines = wrap_text(d, text, font, 858)
    if len(lines) > 3:
        font = f_sans(40, True)
        lines = wrap_text(d, text, font, 858)
    d.rounded_rectangle((72, 1410, 1008, 1762), radius=28, fill=(4, 16, 13, 205), outline=(35, 86, 74, 225), width=2)
    d.rounded_rectangle((96, 1454, 102, 1682), radius=3, fill=CYAN + (230,))
    lh = int(font.size * 1.55)
    total = lh * len(lines)
    y = 1586 - total // 2
    for ln in lines:
        d.text((138, y), ln, font=font, fill=WHITE)
        y += lh


def readout(d, xy, label, value, label_size=30, value_size=90, color=CYAN, right=False, mono=True):
    x, y = xy
    anchor = "ra" if right else "la"
    d.text((x, y), label.upper(), font=f_mono(label_size), fill=MUTED, anchor=anchor)
    f = f_mono(value_size) if mono else f_sans(value_size, True)
    d.text((x, y + label_size + 10), value, font=f, fill=color, anchor=anchor)


# ---------------------------------------------------------------------------
# Scene 1 — open-book exam
# ---------------------------------------------------------------------------
def scene1(d, img, lt, dur):
    title = "大模型的开卷考试"
    a = ease(clamp(lt / .7))
    d.text((84, 207 + int((1 - a) * 28)), title, font=f_sans(88, True), fill=WHITE)
    d.text((84, 322), "每写一个字，都要翻一遍前文", font=f_sans(37), fill=CYAN)

    chars = "大模型每写一个字"
    n = len(chars)
    x0, w, gap = 100, 93, 15
    for i, ch in enumerate(chars):
        start = 1.15 + i * .24
        if lt < start:
            continue
        k = ease(clamp((lt - start) / .35))
        x = x0 + i * (w + gap)
        y = 545 + int((1 - k) * 18)
        hot = i == n - 1 and lt < 5.5
        fill = (12, 41, 35) if not hot else (20, 74, 62)
        outline = CYAN if hot else CYAN_DD
        rounded(d, (x, y, x + w, y + 108), 18, outline=outline, width=2)
        d.text((x + w // 2, y + 14), str(i + 1).zfill(2), font=f_mono(17), fill=CYAN_D, anchor="ma")
        d.text((x + w // 2, y + 48), ch, font=f_sans(47, True), fill=WHITE if hot else (201, 224, 215), anchor="ma")

    scan_p = ease(clamp((lt - 2.65) / 2.2))
    if scan_p > 0:
        d.line((100, 716, 994, 716), fill=DIMLINE, width=2)
        sx = mix(982, 144, scan_p)
        d.line((sx, 716, 982, 716), fill=CYAN, width=4)
        glow_dot(d, sx, 716, 6, CYAN, 110)
        d.text((max(84, sx - 180), 735), "读取前文", font=f_sans(26), fill=CYAN_D)

    if lt > 4.25:
        a2 = ease(clamp((lt - 4.25) / .7))
        yy = 850 - int((1 - a2) * 25)
        d.text((540, yy), "KV CACHE", font=f_mono(108), fill=CYAN, anchor="ma")
        d.text((540, yy + 128), "每个 token 的 K 和 V，都被记下来", font=f_sans(36), fill=MUTED, anchor="ma")


# ---------------------------------------------------------------------------
# Scene 2 — context ×32
# ---------------------------------------------------------------------------
def scene2(d, img, lt, dur):
    d.text((84, 205), "这本笔记，越来越厚", font=f_sans(82, True), fill=WHITE)
    # 32 bars in two rows
    n = 1 + int(31 * ease(clamp((lt - .55) / 3.4)))
    cols, rows = 16, 2
    cw, ch, gx, gy = 44, 24, 8, 12
    start_x = (W - (cols * cw + (cols - 1) * gx)) // 2
    start_y = 390
    for i in range(32):
        r, c = divmod(i, cols)
        x = start_x + c * (cw + gx)
        y = start_y + r * (ch + gy)
        on = i < n
        rounded(d, (x, y, x + cw, y + ch), 6,
                fill=(27, 100, 84) if on else (13, 35, 30),
                outline=CYAN if i == n - 1 else CYAN_DD, width=2 if i == n - 1 else 1)
        if i == n - 1:
            glow_dot(d, x + cw // 2, y + ch // 2, 4, CYAN, 110)
    d.text((84, 512), "4K", font=f_mono(90), fill=CYAN)
    d.text((996, 512), "128K", font=f_mono(90), fill=CYAN, anchor="ra")
    d.text((540, 512), "上下文长度", font=f_sans(27), fill=MUTED, anchor="ma")
    d.text((84, 675), "KV CACHE", font=f_mono(34), fill=MUTED)
    d.text((996, 675), "×32", font=f_mono(40), fill=AMBER, anchor="ra")
    # big ×32 appears
    a = ease(clamp((lt - 1.3) / .6))
    if a > 0:
        d.text((540, 730 + int((1 - a) * 24)), "×32", font=f_mono(252), fill=AMBER, anchor="ma")
    # bandwidth readout
    yy = 1030
    d.line((84, yy, 996, yy), fill=DIMLINE, width=2)
    d.text((84, yy + 18), "显存 ↑", font=f_sans(40, True), fill=CYAN)
    d.text((540, yy + 18), "带宽 ↑", font=f_sans(40, True), fill=CYAN, anchor="ma")
    d.text((996, yy + 18), "每生成一步，都要重读", font=f_sans(30), fill=MUTED, anchor="ra")


# ---------------------------------------------------------------------------
# Scene 3 — shared KV (GQA / MQA)
# ---------------------------------------------------------------------------
def scene3(d, img, lt, dur):
    d.text((84, 205), "共享 KV：省了，但…", font=f_sans(82, True), fill=WHITE)
    heads = 8
    xs = [120 + i * 108 for i in range(heads)]
    for i, x in enumerate(xs):
        on = i < 1 + int(7 * ease(clamp((lt - .3) / 1.2)))
        d.ellipse((x - 28, 370 - 28, x + 28, 370 + 28), outline=CYAN if on else CYAN_DD,
                  fill=(15, 47, 40) if on else (10, 24, 21), width=2)
        if on:
            d.text((x, 370), "Q", font=f_mono(23), fill=CYAN, anchor="mm")

    stage = 0 if lt < dur * .50 else 1
    if stage == 0:
        # GQA: 2 groups of 4 heads -> 2 KV blocks
        groups = [(0, 4, 330, "组 1"), (4, 8, 750, "组 2")]
        for i0, i1, cx, name in groups:
            rounded(d, (cx - 158, 700, cx + 158, 824), 22, fill=(15, 48, 41), outline=CYAN_D, width=2)
            d.text((cx, 722), "KV", font=f_mono(64), fill=CYAN, anchor="ma")
            d.text((cx, 776), name, font=f_sans(26), fill=MUTED, anchor="ma")
            for i in range(i0, i1):
                arrow(d, (xs[i], 402), (cx - 90 + (i - i0) * 60, 696), width=2, head=13, color=CYAN_D)
    else:
        # MQA: all 8 -> 1 shared block
        rounded(d, (322, 700, 758, 824), 22, fill=(15, 48, 41), outline=CYAN_D, width=2)
        d.text((540, 722), "一组 KV", font=f_sans(52, True), fill=CYAN, anchor="ma")
        for i in range(heads):
            arrow(d, (xs[i], 402), (450 + i * 25, 696), width=2, head=13, color=CYAN_D)

    if stage == 0:
        d.text((84, 840), "GQA", font=f_mono(60), fill=CYAN)
        d.text((230, 858), "4 个头共用一组 KV", font=f_sans(33), fill=MUTED)
    else:
        d.text((84, 840), "MQA", font=f_mono(60), fill=CYAN)
        d.text((230, 858), "所有头共用一组 KV", font=f_sans(33), fill=MUTED)

    # "quality tax" band
    if lt > dur * .58:
        a = ease(clamp((lt - dur * .58) / .6))
        y = 930
        d.rounded_rectangle((84, y, 996, y + 130), 22, fill=(30, 22, 15), outline=AMBER_D, width=2)
        d.text((120, y + 26), "缓存 ↓", font=f_sans(47, True), fill=CYAN)
        d.text((380, y + 26), "效果 ↓", font=f_sans(47, True), fill=AMBER)
        d.text((640, y + 36), "共享让 K/V 更省", font=f_sans(28), fill=MUTED)
        d.text((640, y + 75), "但信息也少了", font=f_sans(28), fill=MUTED)


# ---------------------------------------------------------------------------
# Scene 4 — compression
# ---------------------------------------------------------------------------
def _grid(d, lt, dur):
    cols, rows = 14, 12
    sx, sy, cw, ch = 80, 535, 22, 24
    for i in range(cols * rows):
        r, c = divmod(i, cols)
        x = sx + c * 26
        y = sy + r * 29
        # cells fade as the "compression wave" passes; fixed per-cell start
        start = 1.9 + (c / cols) * 1.7 + (r % 3) * .08
        a = int(220 * (1 - clamp((lt - start) / .8)))
        if a <= 0:
            continue
        d.rounded_rectangle((x, y, x + cw, y + ch), 4, fill=(22, 108, 92, a),
                            outline=(30, 74, 62, min(a, 180)), width=1)


def scene4(d, img, lt, dur):
    d.text((84, 205), "别带整本，只带摘要", font=f_sans(82, True), fill=WHITE)
    # big count labels
    d.text((84, 330), "32,768", font=f_mono(104), fill=(177, 219, 205))
    d.text((996, 330), "512", font=f_mono(128), fill=CYAN, anchor="ra")
    d.text((84, 480), "每层每 token 的 K + V 元素", font=f_sans(30), fill=MUTED)
    d.text((996, 480), "c_KV 维数", font=f_sans(30), fill=MUTED, anchor="ra")
    _grid(d, lt, dur)
    # compression arrow
    arrow(d, (490, 670), (692, 670), width=4, head=18, color=CYAN_D)
    d.text((586, 620), "W_DKV", font=f_mono(28), fill=CYAN_D, anchor="ma")
    # target card
    rounded(d, (696, 540, 996, 790), 28, fill=(10, 42, 35), outline=CYAN, width=2)
    d.text((846, 560), "c_KV", font=f_mono(74), fill=CYAN, anchor="ma")
    d.text((846, 665), "512 维", font=f_sans(40, True), fill=WHITE, anchor="ma")
    d.text((846, 722), "压缩摘要", font=f_sans(26), fill=MUTED, anchor="ma")
    # particle stream
    prng = random.Random(11)
    for j in range(90):
        bx = 80 + prng.randrange(14) * 26; by = 535 + prng.randrange(12) * 29
        delay = prng.uniform(1.6, 4.2); travel = prng.uniform(.6, 1.2)
        u = clamp((lt - delay) / travel)
        if 0 < u < 1:
            x = mix(bx, 846 + (j % 11) * 9, ease(u))
            y = mix(by, 665 + math.sin(j * 1.3) * 28, ease(u))
            d.ellipse((x - 2, y - 2, x + 2, y + 2), fill=CYAN + (int(200 * (1 - u * .4)),))
    # formula
    d.text((540, 1030), "c_KV = W_DKV · h_t", font=f_mono(57), fill=CYAN, anchor="ma")
    d.text((540, 1122), "K 和 V 共用同一个压缩向量", font=f_sans(36), fill=MUTED, anchor="ma")


# ---------------------------------------------------------------------------
# Scene 5 — up-projection & absorption
# ---------------------------------------------------------------------------
def _chip(d, x, y, w, h, text, fill=(25, 55, 47), color=CYAN, fsize=33):
    rounded(d, (x, y, x + w, y + h), 12, fill=fill, outline=CYAN_D, width=2)
    font = f_sans(fsize, True) if any("\u4e00" <= ch <= "\u9fff" for ch in text) else f_mono(fsize)
    d.text((x + w / 2, y + h / 2), text, font=font, fill=color, anchor="mm")


def scene5(d, img, lt, dur):
    d.text((84, 205), "展开？还能被“吸收”", font=f_sans(82, True), fill=WHITE)
    # c_KV at left
    rounded(d, (84, 480, 350, 640), 26, fill=(12, 45, 38), outline=CYAN, width=2)
    d.text((216, 500), "c_KV", font=f_mono(64), fill=CYAN, anchor="ma")
    d.text((216, 590), "512 维", font=f_sans(28), fill=MUTED, anchor="ma")
    # arrows to K / V
    arrow(d, (354, 530), (720, 510), width=4, head=18, color=CYAN_D)
    arrow(d, (354, 590), (720, 720), width=4, head=18, color=CYAN_D)
    d.text((520, 480), "W_UK", font=f_mono(29), fill=CYAN_D)
    d.text((520, 640), "W_UV", font=f_mono(29), fill=CYAN_D)
    _chip(d, 730, 444, 250, 120, "K", (14, 38, 33), WHITE, 68)
    _chip(d, 730, 700, 250, 120, "V", (14, 38, 33), WHITE, 68)
    # absorption chips / boxes
    a = ease(clamp((lt - dur * .43) / .8))
    if a > 0:
        yy = 850
        # shrink the picture above a bit? we just use lower band
        d.rounded_rectangle((84, yy, 996, 1280), 22, fill=(8, 24, 21), outline=(40, 87, 75), width=2)
        d.text((110, yy + 18), "更妙的一步：上投影能被吸收进 Q / O", font=f_sans(30), fill=CYAN)
        # Q row
        _chip(d, 110, 950, 150, 64, "W_UK", (38, 29, 17), AMBER, 27)
        arrow(d, (270, 982), (415, 982), color=AMBER_D, width=3, head=15)
        _chip(d, 430, 926, 250, 112, "Q 投影", (16, 49, 42), CYAN, 38)
        # O row
        _chip(d, 110, 1090, 150, 64, "W_UV", (38, 29, 17), AMBER, 27)
        arrow(d, (270, 1122), (415, 1122), color=AMBER_D, width=3, head=15)
        _chip(d, 430, 1066, 250, 112, "O 投影", (16, 49, 42), CYAN, 38)
        d.text((700, 942), "吸收", font=f_sans(44, True), fill=AMBER)
        d.text((700, 1008), "不必显式展开 K/V", font=f_sans(30), fill=MUTED)
        d.text((540, 1210), "→ 直接在压缩空间里算注意力", font=f_sans(32, True), fill=CYAN, anchor="ma")


# ---------------------------------------------------------------------------
# Scene 6 — RoPE branch
# ---------------------------------------------------------------------------
def scene6(d, img, lt, dur):
    d.text((84, 205), "位置信息，走一条小支路", font=f_sans(80, True), fill=WHITE)
    # main line with flowing pulses
    y = 560
    d.line((84, y, 996, y), fill=CYAN_D, width=4)
    d.text((84, y - 55), "主路  c_KV", font=f_sans(33, True), fill=CYAN)
    for j in range(12):
        x = 100 + int((lt * 115 + j * 82) % 890)
        a = 70 + int(100 * (0.5 + 0.5 * math.sin(j + lt * 4)))
        glow_dot(d, x, y, 4, CYAN, a)
    # branch
    bx = 600
    d.line((bx, y, bx, 770), fill=AMBER_D, width=3)
    d.ellipse((bx - 8, y - 8, bx + 8, y + 8), fill=AMBER)
    # rotating clock ring
    cx, cy = bx, 950
    for k in range(32):
        ang = k * math.pi / 16 + lt * .35
        r1, r2 = 176, 194 if k % 4 else 204
        d.line((cx + r1 * math.cos(ang), cy + r1 * math.sin(ang),
                cx + r2 * math.cos(ang), cy + r2 * math.sin(ang)), fill=AMBER_D, width=2)
    # rotating hand
    phi = lt * .9
    d.line((cx, cy, cx + 152 * math.cos(phi), cy + 152 * math.sin(phi)), fill=AMBER, width=5)
    glow_dot(d, cx + 152 * math.cos(phi), cy + 152 * math.sin(phi), 8, AMBER, 120)
    d.ellipse((cx - 16, cy - 16, cx + 16, cy + 16), fill=AMBER)
    d.text((cx, cy + 265), "RoPE", font=f_mono(64), fill=AMBER, anchor="ma")
    d.text((cx, cy + 350), "64 维 · 只带位置", font=f_sans(37), fill=WHITE, anchor="ma")


# ---------------------------------------------------------------------------
# Scene 7 — results
# ---------------------------------------------------------------------------
def scene7(d, img, lt, dur):
    d.text((84, 205), "结果：更小、更快、更长", font=f_sans(82, True), fill=WHITE)
    d.text((84, 310), "vs. DEEPSEEK 67B · 论文报告值", font=f_sans(28), fill=AMBER)
    # KV bar
    p = ease(clamp((lt - .5) / 1.6))
    d.text((84, 390), "KV CACHE", font=f_mono(30), fill=MUTED)
    d.text((84, 435), "↓ 93.3%", font=f_mono(168), fill=CYAN)
    bx0, bx1, by = 84, 996, 720
    d.line((bx0, by, bx1, by), fill=DIMLINE, width=2)
    # original full, then remaining 6.7%
    d.rectangle((bx0, by - 20, bx0 + int(912 * mix(1, .067, p)), by + 20), fill=CYAN_D)
    d.rectangle((bx0, by - 20, bx0 + int(912 * .067), by + 20), fill=CYAN)
    d.text((996, by + 28), "100% → 6.7%", font=f_mono(26), fill=MUTED, anchor="ra")
    # throughput
    v = mix(1.0, 5.76, ease(clamp((lt - 1.6) / 1.6)))
    d.text((84, 835), "生成吞吐", font=f_sans(32), fill=MUTED)
    d.text((84, 880), f"↑ {v:.2f}×", font=f_mono(156), fill=AMBER)
    # context / active
    d.line((84, 1130, 996, 1130), fill=DIMLINE, width=2)
    d.text((84, 1150), "128K", font=f_mono(112), fill=CYAN)
    d.text((390, 1200), "上下文", font=f_sans(34), fill=WHITE)
    d.text((996, 1170), "21B", font=f_mono(82), fill=WHITE, anchor="ra")
    d.text((996, 1263), "激活 / token", font=f_sans(28), fill=MUTED, anchor="ra")
    d.text((84, 1284), "236B 总参数", font=f_sans(32), fill=MUTED)


# ---------------------------------------------------------------------------
# Scene 8 — end
# ---------------------------------------------------------------------------
def scene8(d, img, lt, dur):
    # big MLA
    a = ease(clamp(lt / .6))
    d.text((540, 330 - int((1 - a) * 25)), "MLA", font=f_mono(250), fill=CYAN, anchor="ma")
    d.text((540, 595), "LOW-RANK  ATTENTION", font=f_mono(28), fill=MUTED, anchor="ma")
    d.text((540, 690), "一张低秩摘要卡", font=f_sans(62, True), fill=WHITE, anchor="ma")
    d.text((540, 780), "换掉完整的 K 和 V", font=f_sans(48), fill=MUTED, anchor="ma")
    # glowing card motif
    rounded(d, (330, 900, 750, 1080), 28, fill=(12, 43, 36), outline=CYAN, width=2)
    d.text((540, 925), "c_KV", font=f_mono(70), fill=CYAN, anchor="ma")
    d.text((540, 1010), "512 维", font=f_sans(30), fill=WHITE, anchor="ma")
    for k in range(3):
        d.ellipse((300 - k * 12, 870 - k * 12, 780 + k * 12, 1110 + k * 12),
                  outline=CYAN_DD, width=2)
    d.rounded_rectangle((84, 1190, 996, 1300), 24, fill=(8, 25, 21), outline=(42, 95, 82), width=2)
    d.text((540, 1210), "lingodan.github.io/deepseek-learning", font=f_mono(34), fill=CYAN, anchor="ma")
    d.text((540, 1249), "DeepSeek Papers · 完整双语 · 公式 · 互动实验", font=f_sans(28), fill=MUTED, anchor="ma")


DRAW = [scene1, scene2, scene3, scene4, scene5, scene6, scene7, scene8]


def render(t, total, cuts):
    # locate the scene
    idx = 0
    for i in range(8):
        if cuts[i] <= t < cuts[i + 1]:
            idx = i
    img = BG_IMG.copy()
    d = ImageDraw.Draw(img, "RGBA")
    ambient(d, t)
    top_hud(d, idx, t, total)
    foot_hud(d)
    local = t - cuts[idx]
    dur = cuts[idx + 1] - cuts[idx]
    DRAW[idx](d, img, local, dur)
    captions(d, idx)
    return img


# ---------------------------------------------------------------------------
# Encoding
# ---------------------------------------------------------------------------
def build_cover():
    img = BG_IMG.copy()
    d = ImageDraw.Draw(img, "RGBA")
    ambient(d, 0.2)
    top_hud(d, 0, 0.1, 64)
    foot_hud(d)
    d.text((84, 250), "大模型每写一个字，", font=f_sans(72, True), fill=MUTED)
    d.text((84, 340), "都像在参加", font=f_sans(72, True), fill=MUTED)
    d.text((84, 500), "开卷考试", font=f_sans(170, True), fill=WHITE)
    d.text((84, 740), "一本越来越厚的笔记", font=f_sans(57, True), fill=CYAN)
    d.text((84, 820), "和一张 512 维的摘要卡", font=f_sans(57, True), fill=CYAN)
    rounded(d, (84, 980, 996, 1140), 26, fill=(8, 28, 23), outline=CYAN_D, width=2)
    d.text((540, 1002), "DeepSeek-V2  §2.1.2", font=f_mono(49), fill=WHITE, anchor="ma")
    d.text((540, 1072), "75 秒读懂 MLA", font=f_sans(42, True), fill=AMBER, anchor="ma")
    d.text((540, 1500), "DeepSeek Papers", font=f_sans(72, True), fill=CYAN, anchor="ma")
    d.text((540, 1590), "lingodan.github.io/deepseek-learning", font=f_mono(34), fill=MUTED, anchor="ma")
    img.save(HERE / "deepseek-v2-mla-75s-cover.png", optimize=True)


def encode(narration, total):
    out = HERE / "deepseek-v2-mla-75s.mp4"
    nframes = int(round(total * FPS))
    cmd = [FFMPEG, "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-", "-i", str(narration), "-filter:a", "loudnorm=I=-16:TP=-1.5:LRA=7",
           "-t", f"{total:.3f}", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", "-shortest", str(out)]
    t0 = time.time()
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(nframes):
        img = render(i / FPS, total, CUTS)
        p.stdin.write(img.tobytes())
        if i % 120 == 0:
            print(f"  frame {i}/{nframes}  ({time.time()-t0:.0f}s)", flush=True)
    p.stdin.close()
    rc = p.wait()
    if rc != 0:
        raise SystemExit(f"ffmpeg failed: {rc}")
    print(f"written {out}  frames={nframes}  {time.time()-t0:.0f}s")
    return out


# set by main (or preview)
CUTS = None


def main():
    global CUTS
    if "--voice-dir" in sys.argv:
        audio_dir = Path(sys.argv[sys.argv.index("--voice-dir") + 1]).resolve()
    else:
        audio_dir = synth()
    narration, total, starts, ends, CUTS = build_audio(audio_dir)
    write_docs(starts, ends, CUTS)
    build_cover()
    encode(narration, total)
    print("total:", round(total, 2), "seconds")
    print("durs:", [round(e - s, 2) for s, e in zip(starts, ends)])


def preview_only():
    """Write one frame around the middle of each scene for layout QA (not used in the final)."""
    global CUTS
    audio_dir = BUILD / "voice"
    if "--voice-dir" in sys.argv:
        audio_dir = Path(sys.argv[sys.argv.index("--voice-dir") + 1]).resolve()
    elif not (audio_dir / "v01.wav").exists():
        audio_dir = synth()
    narration, total, starts, ends, cuts = build_audio(audio_dir)
    CUTS = cuts
    out = BUILD / "preview"
    out.mkdir(exist_ok=True)
    for i in range(8):
        t = cuts[i] + (cuts[i + 1] - cuts[i]) * .62
        render(t, total, cuts).save(out / f"scene-{i+1:02d}.png")
    print("previews in", out)
    rows, thumb_w = [], 270
    thumbs = [Image.open(out / f"scene-{i+1:02d}.png").resize((thumb_w, 480)) for i in range(8)]
    sheet = Image.new("RGB", (thumb_w * 4, 480 * 2), "black")
    for i, im in enumerate(thumbs):
        sheet.paste(im, ((i % 4) * thumb_w, (i // 4) * 480))
    sheet.save(BUILD / "preview-sheet.png")


if __name__ == "__main__":
    if "--preview" in sys.argv:
        preview_only()
    else:
        main()
