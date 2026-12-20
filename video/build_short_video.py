#!/usr/bin/env python3
"""Build a 70-second vertical explainer for DeepSeek-V2 §2.1.2.

Dependencies: Pillow, macOS `say` (Tingting), and ffmpeg (or pip imageio-ffmpeg).
Run: python3 build_short_video.py
"""
from __future__ import annotations

import json
import math
import shutil
import subprocess
import sys
import wave
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent

# local ffmpeg from `python -m pip install --target .cache/video imageio-ffmpeg`
sys.path.insert(0, str(PROJECT / ".cache" / "video"))
try:
    import imageio_ffmpeg  # type: ignore

    FFMPEG = shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
    FFMPEG = shutil.which("ffmpeg")
if not FFMPEG:
    raise SystemExit("ffmpeg not found: install ffmpeg, or pip install imageio-ffmpeg into .cache/video")

W, H = 1080, 1920
BG = (247, 245, 238)
INK = (27, 40, 35)
MUTED = (93, 108, 101)
GREEN = (14, 107, 91)
GREEN_SOFT = (229, 241, 235)
WARM = (169, 86, 36)
WARM_SOFT = (247, 233, 218)
WHITE = (255, 253, 248)
LINE = (220, 214, 198)

SANS = "/System/Library/Fonts/Hiragino Sans GB.ttc"
SERIF = "/System/Library/Fonts/Supplemental/Songti.ttc"
VOICE = "Tingting"
RATE = "220"
LEAD = 0.35
GAP = 0.52
TAIL = 0.35

SCENES = [
    {
        "no": 1,
        "caption": "大模型每写一个字，\n都要回看前面的所有内容。\n这份越来越长的记忆，叫 KV cache。",
        "say": "大模型每写一个字，都要回看前面的所有内容。这份越来越长的记忆，叫 KV 缓存。",
    },
    {
        "no": 2,
        "caption": "上下文越长，它越占显存；\n每生成一步，还要重新读一遍。\n显存和带宽成了推理的瓶颈。",
        "say": "上下文越长，它越占显存；每生成一步，还要重新读一遍。显存和带宽成了瓶颈。",
    },
    {
        "no": 3,
        "caption": "以前的办法，是让多个头共享 K 和 V，\n比如 GQA、MQA。\n但效果会打折。",
        "say": "以前的办法，是让多个头共享 K 和 V，比如 GQA、MQA。但效果会打折。",
    },
    {
        "no": 4,
        "caption": "DeepSeek-V2 换了个思路，叫 MLA。\n不存完整的 K 和 V，\n只存一个低维压缩向量。",
        "say": "DeepSeek-V2 换了个思路，叫 MLA。不存完整的 K 和 V，只存一个低维压缩向量。",
    },
    {
        "no": 5,
        "caption": "需要时再展开；\n上投影还能吸收进查询和输出投影，\n不必真的展开完整 K 和 V。",
        "say": "需要时再展开；上投影还能吸收进查询和输出投影，不必真的展开完整 K 和 V。",
    },
    {
        "no": 6,
        "caption": "但 RoPE 位置编码，\n和低秩压缩不兼容。\nMLA 就加了一条小支路，\n单独携带位置。",
        "say": "但 RoPE 位置编码，和低秩压缩不兼容。MLA 就加了一条小支路，单独携带位置。",
    },
    {
        "no": 7,
        "caption": "每 token 只激活 210 亿参数，\n支持 12.8 万 token 上下文；\n相对 DeepSeek 67B，\nKV cache 减少 93.3%，\n最大生成吞吐 5.76×。",
        "say": "结果：每 token 只激活 210 亿参数，支持 12.8 万 token 上下文；相对 DeepSeek 67B，K V 缓存减少百分之九十三点三，最大生成吞吐提升到五点七六倍。",
    },
    {
        "no": 8,
        "caption": "一句话：MLA 用一张低秩摘要卡，\n替换了完整的 K 和 V。\n完整图解在 DeepSeek Papers。",
        "say": "一句话：MLA 用一张低秩摘要卡，替换了完整的 K 和 V。完整图解在 DeepSeek Papers。",
    },
]


def font(path: str, size: int, index: int = 0):
    return ImageFont.truetype(path, size, index=index)


def sans(size: int):
    return font(SANS, size, 0)


def sans_b(size: int):
    return font(SANS, size, 2)


def serif(size: int):
    return font(SERIF, size, 0)


def arrow(d, p1, p2, color=GREEN, width=6, head=24):
    x1, y1 = p1
    x2, y2 = p2
    d.line((x1, y1, x2, y2), fill=color, width=width)
    a = math.atan2(y2 - y1, x2 - x1)
    for sign in (-1, 1):
        ang = a + math.pi + sign * math.pi / 6.5
        d.line((x2, y2, x2 + head * math.cos(ang), y2 + head * math.sin(ang)), fill=color, width=width)


def wrap(draw, text, f, maxw):
    out, cur = [], ""
    for ch in text:
        if ch == "\n":
            if cur:
                out.append(cur)
                cur = ""
            continue
        if draw.textlength(cur + ch, font=f) > maxw and cur:
            out.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        out.append(cur)
    return out


def caption(draw, text):
    draw.rounded_rectangle((64, 1300, 1016, 1772), radius=28, fill=WHITE, outline=LINE, width=3)
    draw.text((102, 1330), "字 幕", font=sans_b(25), fill=WARM)
    f = sans(42)
    lines = []
    for block in text.split("\n"):
        lines.extend(wrap(draw, block, f, 830))
    while len(lines) > 5 and f.size > 30:
        f = sans(f.size - 2)
        lines = []
        for block in text.split("\n"):
            lines.extend(wrap(draw, block, f, 830))
    y = 1378
    for line in lines:
        draw.text((102, y), line, font=f, fill=INK)
        y += int(f.size * 1.55)


def new_slide(no: int):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.text((84, 74), "DeepSeek-V2 · §2.1.2 低秩键值联合压缩", font=sans_b(29), fill=GREEN)
    d.text((996, 78), f"{no:02d} / 08", font=sans_b(25), fill=MUTED, anchor="ra")
    d.line((84, 132, 996, 132), fill=LINE, width=2)
    d.line((84, 132, 84 + int(912 * no / 8), 132), fill=GREEN, width=4)
    d.text((84, 1834), "DeepSeek Papers · 中文论文解读", font=sans(26), fill=MUTED)
    d.text((996, 1836), "arXiv:2405.04434v5", font=sans(24), fill=MUTED, anchor="ra")
    return img, d


def slide_01():
    img, d = new_slide(1)
    d.text((84, 245), "每写一个字，", font=serif(102), fill=INK)
    d.text((84, 388), "都要回看", font=serif(102), fill=INK)
    d.text((84, 515), "前面的所有内容", font=serif(96), fill=INK)
    d.rounded_rectangle((84, 830, 996, 1155), radius=34, fill=GREEN_SOFT, outline=GREEN, width=3)
    d.text((540, 872), "KV cache", font=sans_b(142), fill=GREEN, anchor="ma")
    d.text((540, 1048), "Key-Value Cache · 键值缓存", font=sans(42), fill=INK, anchor="ma")
    caption(d, SCENES[0]["caption"])
    return img


def slide_02():
    img, d = new_slide(2)
    d.text((84, 236), "上下文 ×32，", font=serif(102), fill=INK)
    d.text((84, 384), "缓存也 ×32", font=serif(102), fill=INK)
    d.text((84, 548), "4K  →  128K", font=sans_b(88), fill=GREEN)
    d.text((84, 700), "KV cache 元素数", font=sans_b(43), fill=MUTED)
    d.text((84, 760), "×32", font=serif(256), fill=WARM)
    d.text((648, 800), "上下文长度", font=sans(38), fill=INK)
    d.text((648, 850), "线性增长", font=sans(38), fill=INK)
    d.text((648, 945), "显存 ↑ 带宽 ↑", font=sans_b(40), fill=GREEN)
    d.text((84, 1080), "每生成一步，都要把历史的 K/V 再读一遍。", font=sans(44), fill=INK)
    caption(d, SCENES[1]["caption"])
    return img


def slide_03():
    img, d = new_slide(3)
    d.text((84, 240), "以前的办法：", font=serif(90), fill=INK)
    d.text((84, 360), "共享 K / V", font=serif(90), fill=GREEN)
    cards = [("GQA", "分组共享"), ("MQA", "所有头共享")]
    for i, (name, desc) in enumerate(cards):
        x = 84 + i * 456
        d.rounded_rectangle((x, 530, x + 440, 800), radius=24, fill=WHITE, outline=LINE, width=3)
        d.text((x + 220, 575), name, font=sans_b(110), fill=GREEN, anchor="ma")
        d.text((x + 220, 715), desc, font=sans(40), fill=MUTED, anchor="ma")
    d.text((540, 840), "缓存更小", font=sans_b(58), fill=GREEN, anchor="ma")
    d.rounded_rectangle((84, 950, 996, 1110), radius=24, fill=WARM_SOFT, outline=WARM, width=3)
    d.text((540, 984), "但效果会打折", font=sans_b(62), fill=WARM, anchor="ma")
    d.text((84, 1180), "MHA / GQA / MQA 的消融：论文附录 D.1", font=sans(32), fill=MUTED)
    caption(d, SCENES[2]["caption"])
    return img


def slide_04():
    img, d = new_slide(4)
    d.text((84, 225), "MLA：只存一张", font=serif(96), fill=INK)
    d.text((84, 352), "低维摘要", font=serif(96), fill=GREEN)
    d.text((540, 530), "输入 h_t · 5120 维", font=sans(38), fill=MUTED, anchor="ma")
    d.rounded_rectangle((250, 585, 830, 715), radius=24, fill=WHITE, outline=LINE, width=3)
    d.text((540, 610), "h_t", font=sans_b(82), fill=INK, anchor="ma")
    arrow(d, (540, 715), (540, 835), width=7, head=28)
    d.text((575, 750), "W^DKV 下投影", font=sans(40), fill=GREEN)
    d.rounded_rectangle((200, 840, 880, 1020), radius=30, fill=GREEN_SOFT, outline=GREEN, width=3)
    d.text((540, 850), "c_t^KV", font=sans_b(94), fill=GREEN, anchor="ma")
    d.text((540, 948), "512 维 · 压缩潜在向量", font=sans(40), fill=INK, anchor="ma")
    d.text((540, 1055), "只缓存它", font=sans_b(48), fill=WARM, anchor="ma")
    d.text((540, 1140), "K 和 V 共用同一个潜在向量", font=sans(40), fill=MUTED, anchor="ma")
    caption(d, SCENES[3]["caption"])
    return img


def slide_05():
    img, d = new_slide(5)
    d.text((84, 240), "需要时，再投影回 K / V", font=serif(84), fill=INK)
    d.rounded_rectangle((84, 500, 450, 700), radius=26, fill=GREEN_SOFT, outline=GREEN, width=3)
    d.text((267, 528), "c_t^KV", font=sans_b(76), fill=GREEN, anchor="ma")
    d.text((267, 630), "512 维", font=sans(36), fill=INK, anchor="ma")
    for i, (label, yy) in enumerate((("K", 420), ("V", 780))):
        d.rounded_rectangle((680, yy, 996, yy + 190), radius=26, fill=WHITE, outline=LINE, width=3)
        d.text((838, yy + 34), label, font=sans_b(108), fill=INK, anchor="ma")
        arrow(d, (450, 600), (680, yy + 95), color=GREEN, width=6, head=24)
        d.text((470, yy + 20 if i == 0 else yy + 130), "W^UK" if i == 0 else "W^UV", font=sans(36), fill=GREEN)
    d.rounded_rectangle((84, 1010, 996, 1150), radius=24, fill=WARM_SOFT, outline=WARM, width=3)
    d.text((540, 1036), "上投影可以吸收进 Q / O", font=sans_b(54), fill=WARM, anchor="ma")
    d.text((540, 1112), "推理时不必显式展开完整 K / V", font=sans(36), fill=INK, anchor="ma")
    caption(d, SCENES[4]["caption"])
    return img


def slide_06():
    img, d = new_slide(6)
    d.text((84, 236), "RoPE 走一条小支路", font=serif(84), fill=INK)
    d.text((84, 385), "主路 · 内容", font=sans_b(36), fill=MUTED)
    d.rounded_rectangle((84, 438, 996, 610), radius=24, fill=WHITE, outline=LINE, width=3)
    d.text((540, 470), "压缩向量 c_KV", font=sans_b(66), fill=INK, anchor="ma")
    d.text((540, 552), "不带 RoPE", font=sans(36), fill=MUTED, anchor="ma")
    d.text((84, 700), "小支路 · 位置", font=sans_b(36), fill=WARM)
    d.rounded_rectangle((84, 752, 996, 924), radius=24, fill=WARM_SOFT, outline=WARM, width=3)
    d.text((540, 785), "RoPE  q^R / k^R", font=sans_b(66), fill=WARM, anchor="ma")
    d.text((540, 870), "64 维", font=sans(36), fill=INK, anchor="ma")
    d.text((540, 1000), "RoPE 和低秩压缩不兼容", font=sans_b(50), fill=INK, anchor="ma")
    d.text((540, 1080), "所以把位置信息单独放一条小支路", font=sans(40), fill=MUTED, anchor="ma")
    caption(d, SCENES[5]["caption"])
    return img


def slide_07():
    img, d = new_slide(7)
    d.text((84, 235), "结果：更小、更快、更长", font=serif(82), fill=INK)
    stats = [("-93.3%", "KV cache"), ("5.76×", "最大生成吞吐"), ("-42.5%", "训练成本"), ("128K", "上下文长度")]
    for i, (num, label) in enumerate(stats):
        x = 84 + (i % 2) * 460
        y = 420 + (i // 2) * 270
        d.rounded_rectangle((x, y, x + 440, y + 235), radius=24, fill=WHITE, outline=LINE, width=3)
        d.text((x + 220, y + 24), num, font=serif(96), fill=GREEN, anchor="ma")
        d.text((x + 220, y + 160), label, font=sans_b(38), fill=INK, anchor="ma")
    d.text((84, 1015), "相对 DeepSeek 67B · 论文报告值", font=sans_b(44), fill=WARM)
    d.text((84, 1095), "236B 总参数 · 21B 激活 / token", font=sans(40), fill=MUTED)
    caption(d, SCENES[6]["caption"])
    return img


def slide_08():
    img, d = new_slide(8)
    d.text((84, 235), "一句话记住", font=serif(74), fill=WARM)
    d.text((84, 365), "完整的 K / V", font=serif(94), fill=INK)
    d.text((84, 490), "换成", font=serif(72), fill=MUTED)
    d.text((84, 585), "一张低秩摘要卡", font=serif(94), fill=GREEN)
    d.text((84, 760), "512 维摘要，替代每头完整的 K/V", font=sans(42), fill=MUTED)
    d.rounded_rectangle((84, 920, 996, 1180), radius=28, fill=GREEN_SOFT, outline=GREEN, width=3)
    d.text((540, 950), "完整双语 + 公式 + 互动实验", font=sans_b(46), fill=INK, anchor="ma")
    d.text((540, 1020), "DeepSeek Papers", font=sans_b(64), fill=GREEN, anchor="ma")
    d.text((540, 1100), "lingodan.github.io/deepseek-learning", font=sans(38), fill=INK, anchor="ma")
    caption(d, SCENES[7]["caption"])
    return img


DRAWERS = [slide_01, slide_02, slide_03, slide_04, slide_05, slide_06, slide_07, slide_08]


def wav_duration(p: Path) -> float:
    with wave.open(str(p), "rb") as w:
        return w.getnframes() / w.getframerate()


def synth_audio(outdir: Path):
    outdir.mkdir(parents=True, exist_ok=True)
    paths, durs = [], []
    for s in SCENES:
        aiff = outdir / f"voice-{s['no']:02d}.aiff"
        wav = outdir / f"voice-{s['no']:02d}.wav"
        subprocess.run(["say", "-v", VOICE, "-r", RATE, "-o", str(aiff), s["say"]], check=True)
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(aiff), "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(wav)], check=True)
        paths.append(wav)
        durs.append(wav_duration(wav))
    return paths, durs


def build_track(wavs, durs):
    """Concatenate voice with lead/gaps, return narration.wav and precise timings."""
    out = HERE / "audio" / "narration.wav"
    out.parent.mkdir(exist_ok=True)
    sr = 48000
    frames = bytearray()
    def silence(sec):
        return b"\x00\x00" * int(round(sec * sr))
    frames += silence(LEAD)
    t = LEAD
    starts, ends = [], []
    for i, wav in enumerate(wavs):
        starts.append(t)
        with wave.open(str(wav), "rb") as w:
            frames += w.readframes(w.getnframes())
        t += durs[i]
        ends.append(t)
        if i != len(wavs) - 1:
            t += GAP
            frames += silence(GAP)
    frames += silence(TAIL)
    t += TAIL
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(frames)
    return out, t, starts, ends


def srt_time(t):
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def write_srt(starts, ends, durs):
    def block(s, start, end):
        nl = "\n".join(s["caption"].split("\n"))
        return f"{s['no']}\n{srt_time(start)} --> {srt_time(end)}\n{nl}\n"
    out = "\n".join(block(s, starts[i], ends[i] + (GAP if i < len(SCENES) - 1 else TAIL)) for i, s in enumerate(SCENES))
    (HERE / "deepseek-v2-mla-70s.srt").write_text(out, encoding="utf-8")
    return out


def write_script(starts, ends):
    lines = ["# DeepSeek-V2 §2.1.2 低秩键值联合压缩 · 短视频脚本", "", "时长：约 70 秒 · 竖屏 1080×1920 · 配音：Tingting（macOS 中文）", "", "来源：arXiv:2405.04434v5 · DeepSeek-V2 §2.1.2", ""]
    for i, s in enumerate(SCENES):
        lines += [f"## {s['no']:02d} · {starts[i]:.1f}s–{ends[i]:.1f}s", "", s["say"], "", "画面文字：", ""]
        lines += [line for line in s["caption"].split("\n")]
        lines += [""]
    lines += ["## 结尾画面文字", "", "完整双语 + 公式 + 互动实验，DeepSeek Papers", "https://lingodan.github.io/deepseek-learning/", "", "## 数字口径", "", "相对 DeepSeek 67B 的论文报告值；KV cache −93.3%、最大生成吞吐 5.76×、训练成本 −42.5%；128K 上下文；236B 总参数，21B 激活 / token。", "", "原视频基于论文与课程解读制作；AI 辅助内容，非官方。"]
    (HERE / "deepseek-v2-mla-70s-script.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return "\n".join(lines)


def make_slides():
    sd = HERE / "slides"
    sd.mkdir(exist_ok=True)
    for i, fn in enumerate(DRAWERS):
        img = fn()
        img.save(sd / f"slide-{i + 1:02d}.png", optimize=True)
    # cover = first frame; add badge if not there
    cover = Image.open(sd / "slide-01.png").convert("RGB")
    d = ImageDraw.Draw(cover)
    d.rounded_rectangle((84, 1195, 300, 1260), radius=20, fill=WARM)
    d.text((192, 1208), "70 秒读懂", font=sans_b(34), fill=(255, 248, 238), anchor="ma")
    cover.save(HERE / "deepseek-v2-mla-70s-cover.png", optimize=True)


def encode(total, wavs, durs, starts, ends):
    # list of images + display durations from voice timing:
    # slide 1 starts at t=0; scene i starts at starts[i] for i>=1.
    cuts = [0.0] + starts[1:] + [total]
    lines = []
    for i in range(len(SCENES)):
        lines.append(f"file '{HERE / 'slides' / f'slide-{i + 1:02d}.png'}'")
        lines.append(f"duration {cuts[i + 1] - cuts[i]:.4f}")
    lines.append(f"file '{HERE / 'slides' / 'slide-08.png'}'")
    (HERE / "slides.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    out = HERE / "deepseek-v2-mla-70s.mp4"
    cmd = [FFMPEG, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(HERE / "slides.txt"),
           "-i", str(HERE / "audio" / "narration.wav"), "-t", f"{total:.3f}",
           "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
           "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", "-shortest", str(out)]
    subprocess.run(cmd, check=True)
    return out


def main():
    audio, durs = synth_audio(HERE / "audio")
    wav, total, starts, ends = build_track(audio, durs)
    write_srt(starts, ends, durs)
    write_script(starts, ends)
    make_slides()
    out = encode(total, audio, durs, starts, ends)
    print("video:", out)
    print("duration:", round(total, 2), "s")
    print("voices:", [round(x, 2) for x in durs])


if __name__ == "__main__":
    main()
