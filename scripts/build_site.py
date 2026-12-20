#!/usr/bin/env python3
"""Build DeepSeek Papers into a static, GitHub-Pages-friendly site.

Usage:
    python3 scripts/build_site.py [--out dist] [--public]
"""
from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"
SITE = ROOT / "site"
DEFAULT_OUT = ROOT / "dist"

# Local developer convenience (also documented in README).
for extra in (ROOT / ".cache" / "pydeps", ROOT / ".vendor"):
    if extra.exists() and str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

try:
    import markdown  # type: ignore
except ImportError:  # pragma: no cover
    print("Missing dependency: markdown. Run: python3 -m pip install -r requirements.txt", file=sys.stderr)
    raise SystemExit(1)

sys.path.insert(0, str(ROOT / "scripts"))
try:
    from validate_content import load_content, validate_content  # type: ignore
except Exception:  # pragma: no cover
    load_content = None
    validate_content = None


README_TITLE = "DeepSeek Papers"
BUILD_DATE = "2026-12-20"
DIFFICULTY = {1: "入门", 2: "轻量", 3: "进阶", 4: "硬核", 5: "专家"}
REL_TYPES = {
    "inherits": "架构继承",
    "extends": "演进",
    "base": "基座 / 继续训练",
    "method": "方法沿用",
    "adopted": "已被采用",
    "related": "概念关联",
    "lineages": "同一条路线",
    "continues": "继续预训练",
}


def esc(s) -> str:
    return html.escape(str(s if s is not None else ""), quote=True)


def read_json(name: str):
    return json.loads((CONTENT / name).read_text(encoding="utf-8"))


PAPERS = read_json("papers.json")
PAPER_BY_SLUG = {p["slug"]: p for p in PAPERS}
CATS = read_json("categories.json")
CAT_BY_SLUG = {c["slug"]: c for c in CATS}
GLOSSARY = read_json("glossary.json")
TERM_BY_SLUG = {t["slug"]: t for t in GLOSSARY}
FORMULAS = read_json("formulas.json")
PATHS = read_json("paths.json")
GRAPH = read_json("graph.json")

# 手工图谱坐标（单位与 graphSvg 的 viewBox 相同）。
# 上带：架构与训练；中带：推理与数学；下带：代码与多模态。
# 坐标是“阅读排版”，不是时间轴：带内从左到右表示承接方向。
GRAPH_NODE_CENTERS = {
    "nsa": (520, 40),
    "mhc": (705, 40),
    "engram": (885, 40),
    "deepseek-moe": (62, 96),
    "deepseek-v2": (200, 96),
    "deepseek-v3": (345, 96),
    "deepseek-v3.2": (520, 96),
    "deepseek-v4": (705, 96),
    "deepseek-v4.1-flash": (885, 96),
    "deepseek-coder": (62, 222),
    "deepseek-math": (200, 222),
    "deepseek-r1": (520, 222),
    "deepseek-prover": (345, 330),
    "deepseek-prover-v1.5": (520, 330),
    "deepseek-prover-v2": (705, 330),
    "deepseek-math-v2": (885, 222),
    "deepseek-coder-v2": (120, 455),
    "deepseek-vl": (300, 455),
    "deepseek-vl2": (300, 545),
    "janus": (470, 455),
    "janus-pro": (470, 545),
    "deepseek-ocr": (640, 455),
    "deepseek-ocr2": (640, 545),
    "deepseek-llm": (835, 455),
    "dsec": (935, 455),
}

READER = read_json("deepseek-v2/reader.json")
QUIZ = read_json("deepseek-v2/quiz.json")
READER_SECTIONS = READER["sections"]
READER_PARAGRAPHS = [p for s in READER_SECTIONS for p in s["paragraphs"]]
READER_SECTION_COUNT = len(READER_SECTIONS)

# Some convenience indexes shared with the browser (assets/data.js).
PARA_INDEX = {}
for sec in READER_SECTIONS:
    for p in sec["paragraphs"]:
        zh = re.sub(r"\s+", " ", p["zh"]).strip()
        PARA_INDEX[p["id"]] = {
            "section": sec["titleZh"],
            "zh": zh[:130] + ("…" if len(zh) > 130 else ""),
            "en": p["en"][:140],
            "paper": "deepseek-v2",
            "url": f"read/deepseek-v2.html?view=bilingual#{p['id']}",
        }


def md(text: str) -> str:
    return markdown.markdown(
        text,
        extensions=["tables", "fenced_code", "sane_lists"],
        output_format="html5",
    )


def link_cat(slug: str) -> str:
    return CAT_BY_SLUG.get(slug, {}).get("name", slug)


def term_link(slug: str, text: str | None = None) -> str:
    t = TERM_BY_SLUG.get(slug)
    if not t:
        return esc(text or slug)
    return f'<a href="{{root}}glossary/{slug}.html">{esc(text or t["zh"])}</a>'


def paper_link(slug: str, root: str = "", text: str | None = None) -> str:
    p = PAPER_BY_SLUG.get(slug)
    if not p:
        return esc(text or slug)
    return f'<a href="{root}papers/{slug}.html">{esc(text or p["short"])}</a>'


def nav_html(root: str, active: str) -> str:
    items = [
        ("home", "首页", "index.html"),
        ("papers", "论文库", "index.html#papers"),
        ("paths", "学习路线", "paths.html"),
        ("graph", "图谱", "graph.html"),
        ("glossary", "术语", "glossary.html"),
        ("lab", "实验室", "lab.html"),
        ("me", "我的学习", "me.html"),
    ]
    out = []
    for key, label, href in items:
        cls = ' class="active"' if key == active else ""
        out.append(f'<a href="{root}{href}"{cls}>{label}</a>')
    return "".join(out)


def page_shell(title, description, body, *, root="", active="", page="", body_attrs="", extra_scripts=""):
    full_title = f"{title} · DeepSeek Papers 论文研读室" if title else "DeepSeek Papers 论文研读室"
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="{esc(description)}">
  <meta name="color-scheme" content="light dark">
  <title>{esc(full_title)}</title>
  <script>try{{var s=JSON.parse(localStorage.getItem('deeppapers:v1')||'{{}}');var t=s.theme||((window.matchMedia&&matchMedia('(prefers-color-scheme: dark)').matches)?'dark':'light');document.documentElement.dataset.theme=t;}}catch(e){{}}</script>
  <link rel="icon" href="{root}assets/favicon.svg" type="image/svg+xml">
  <link rel="stylesheet" href="{root}assets/styles.css">
  <link rel="stylesheet" href="{root}assets/vendor/katex/katex.min.css">
  <script defer src="{root}assets/vendor/katex/katex.min.js"></script>
  <script defer src="{root}assets/vendor/katex/auto-render.min.js"></script>
  <script defer src="{root}assets/data.js"></script>
  <script defer src="{root}assets/app.js"></script>
  {extra_scripts}
</head>
<body data-page="{esc(page)}" data-root="{esc(root)}" {body_attrs}>
  <a class="skip-link" href="#main">跳到正文</a>
  <header class="site-header">
    <div class="shell nav-shell">
      <a class="brand" href="{root}index.html" aria-label="DeepSeek Papers 首页"><span class="brand-mark">DS</span>DeepSeek Papers<small>论文研读室</small></a>
      <nav class="site-nav" aria-label="主导航">{nav_html(root, active)}</nav>
      <div class="nav-tools">
        <button class="theme-toggle" id="themeToggle" type="button" aria-label="切换主题">深色</button>
      </div>
    </div>
  </header>
  <main id="main">
{body}
  </main>
  <footer class="footer">
    <div class="shell foot-row">
      <div><strong>DeepSeek Papers</strong> · 独立学习项目，不是 DeepSeek 官方产品。论文原文版权归原作者；本项目的解读为 AI 辅助生成，引用请以 arXiv 原文为准。</div>
      <div><a href="{root}about.html">关于本项目</a> · <a href="{root}index.html#papers">论文库</a> · Sprint 1 · {BUILD_DATE}</div>
    </div>
  </footer>
</body>
</html>
"""


# ---------------------------------------------------------------------------
# HOME
# ---------------------------------------------------------------------------
def paper_card_html(p: dict) -> str:
    cat_names = " ".join(link_cat(c) for c in p["cats"][:2])
    tag_html = "".join(f'<span class="tag">{esc(t)}</span>' for t in p.get("tags", [])[:2])
    diff_dots = "●" * p["difficulty"] + "○" * (5 - p["difficulty"])
    search = " ".join([
        p["short"], p["title"], p["zh"], p["one"], p.get("contrib", ""), " ".join(p.get("tags", [])), cat_names
    ]).lower()
    sample = p.get("status") == "sample"
    badge = '<span class="sample-badge">完整样板</span>' if sample else ""
    status = "完整样板 · 从这里开始" if sample else "元数据已核实 · 解读待建"
    return f'''<a class="paper-card{" sample" if sample else ""}" href="papers/{p["slug"]}.html"
  data-slug="{esc(p["slug"])}" data-cats="{esc(" ".join(p["cats"]))}" data-diff="{p["difficulty"]}"
  data-date="{esc(p["date"])}" data-short="{esc(p["short"])}" data-search="{esc(search)}">
  <span class="card-top">
    <span class="date">{esc(p["date"][:7].replace("-", "."))}</span>
    <span class="tag">{esc(CAT_BY_SLUG.get(p["cats"][0], {}).get("name", p["cats"][0]))}</span>
    {badge}
  </span>
  <h3>{esc(p["short"])}</h3>
  <p class="zh">{esc(p["zh"])}</p>
  <p class="one">{esc(p["one"])}</p>
  <span class="card-bottom">
    {tag_html}
    <span class="tag" title="阅读难度：{p["difficulty"]}/5">{diff_dots}</span>
    <span class="status-dot">{status}</span>
  </span>
</a>'''


def route_card_html(path: dict) -> str:
    return f'''<a class="route-card" href="paths.html#{esc(path["id"])}">
  <span class="tag green">路线 {esc(path["tag"])}</span>
  <h3>{esc(path["title"])}</h3>
  <p>{esc(path["goal"])}</p>
  <span class="meta">{esc(path["duration"])} · {len(path["items"])} 篇</span>
</a>'''


def build_home() -> str:
    latest = sorted(PAPERS, key=lambda x: x["date"], reverse=True)
    cards = "\n".join(paper_card_html(p) for p in latest)
    options = "\n".join(f'<option value="{esc(c["slug"])}">{esc(c["name"])}</option>' for c in CATS)
    routes = "\n".join(route_card_html(p) for p in PATHS)
    timeline = "\n".join(
        f'<li class="timeline-item"><span class="t-date">{esc(p["date"][:7].replace("-", "."))}</span>'
        f'<span class="t-body"><a href="papers/{p["slug"]}.html">{esc(p["short"])}</a><span class="t-zh">{esc(p["zh"])}</span></span></li>'
        for p in sorted(PAPERS, key=lambda x: x["date"])
    )
    tool_cards = [
        ("术语词典", f"{len(GLOSSARY)} 个 AI 术语：英文全称、类比、定义、数学表达、论文出处。", "glossary.html"),
        ("技术图谱", f"{len(GRAPH['nodes'])} 个节点 / {len(GRAPH['edges'])} 条有证据的关系边：谁继承谁、谁用了谁的方法。", "graph.html"),
        ("交互实验室", "在浏览器里改层数、序列长度、压缩维度，算 KV cache 与 MLA 缓存。", "lab.html"),
        ("我的学习中心", "阅读进度、收藏段落、笔记、术语掌握与 Markdown 导出 —— 数据只存在本地。", "me.html"),
    ]
    tools = "\n".join(
        f'<a class="route-card" href="{href}"><h3>{esc(t)}</h3><p>{esc(desc)}</p><span class="meta">进入 →</span></a>'
        for t, desc, href in tool_cards
    )

    body = f'''
<section class="hero-home">
  <div class="shell hero-grid">
    <div>
      <p class="eyebrow">DeepSeek Papers · 中文论文精读</p>
      <h1>读懂 DeepSeek，<br>从<em>一张图、一个公式</em>开始。</h1>
      <p class="lede">不是把论文翻译一遍。先用人话建立直觉，再用架构图、逐段双语、公式推导和可运行的实验，把「为什么这样设计」想清楚。</p>
      <div class="hero-actions">
        <a class="btn primary" href="read/deepseek-v2.html?view=l1">从 DeepSeek-V2 开始 →</a>
        <a class="btn quiet" href="paths.html">选一条学习路线</a>
      </div>
      <blockquote class="hero-quote">
        <p>先能画出机制，再谈读过论文。</p>
        <footer>本项目的阅读方法：瓶颈 → 设计 → 证据 → 代价</footer>
      </blockquote>
    </div>
    <aside class="hero-side">
      <h2>这里有什么</h2>
      <div class="stat"><strong>{len(PAPERS)}</strong><span>篇 DeepSeek 论文 · 元数据、分类与时间线</span></div>
      <div class="stat"><strong>1</strong><span>篇完整样板：DeepSeek-V2（L1–L4 + 双语 + 公式 + 自测）</span></div>
      <div class="stat"><strong>{len(GLOSSARY)}</strong><span>个术语 · 阅读时自动标注，悬停可查</span></div>
      <div class="stat"><strong>{len(FORMULAS)}</strong><span>个公式解读 · 符号、维度、代入例、代码</span></div>
    </aside>
  </div>
</section>

<section class="section">
  <div class="shell">
    <div class="home-grid">
      <div class="continue-box">
        <div id="continueMount">
          <p class="eyebrow">继续阅读</p>
          <h3>DeepSeek-V2 <span class="muted small">· 强、省、快的混合专家模型</span></h3>
          <p>从最核心的一篇开始：先用 5 分钟读懂它想解决什么，再进入 30 分钟与双语对照。</p>
          <div class="hero-actions" style="margin-top:12px">
            <a class="btn primary" href="read/deepseek-v2.html?view=l1">5 分钟速读 →</a>
            <a class="btn quiet" href="read/deepseek-v2.html?view=bilingual">双语对照</a>
          </div>
        </div>
        <div id="recentWrap" hidden>
          <p class="recent-heading">最近阅读</p>
          <ul class="recent-list" id="recentList"></ul>
        </div>
      </div>
      <div>
        <p class="eyebrow">你的阅读记录</p>
        <p class="muted">开始 <strong data-home-stat="started">0</strong> 篇 · 读完 <strong data-home-stat="read">0</strong> 节 · 收藏 <strong data-home-stat="favorites">0</strong> 段</p>
        <p class="small muted">数据只保存在此浏览器。可以导出为 JSON，或在“我的学习”里导出 Markdown 笔记。</p>
        <div class="hero-actions" style="margin-top:12px">
          <a class="btn quiet" href="me.html">打开学习中心</a>
        </div>
      </div>
    </div>
  </div>
</section>

<section class="section">
  <div class="shell">
    <div class="section-heading">
      <div><p class="eyebrow">Pathways</p><h2>三条学习路线</h2></div>
      <p>不知道从哪读？先选一个目标。每条路线都有顺序、耗时与掌握程度检查。</p>
    </div>
    <div class="route-cards">{routes}</div>
  </div>
</section>

<section class="section" id="papers">
  <div class="shell">
    <div class="section-heading">
      <div><p class="eyebrow">Library</p><h2>论文库</h2></div>
      <p>25 篇元数据；全部链接已核实。带「完整样板」的《DeepSeek-V2》已打通精读闭环，其余论文的分层解读按 Sprint 2 逐步补齐。</p>
    </div>
    <div class="filter-bar">
      <label class="sr-only" for="paperSearch">搜索论文</label>
      <input type="search" id="paperSearch" placeholder="搜索标题、中文名、贡献、标签…" autocomplete="off">
      <label class="sr-only" for="categoryFilter">技术方向</label>
      <select id="categoryFilter"><option value="">全部方向</option>{options}</select>
      <label class="sr-only" for="difficultyFilter">阅读难度</label>
      <select id="difficultyFilter">
        <option value="all">全部难度</option>
        <option value="low">入门 / 轻量（1–2）</option>
        <option value="mid">进阶（3）</option>
        <option value="high">硬核 / 专家（4–5）</option>
      </select>
      <label class="sr-only" for="sortSelect">排序</label>
      <select id="sortSelect">
        <option value="date-desc">最新优先</option>
        <option value="date-asc">最早优先</option>
        <option value="diff-asc">难度从低到高</option>
        <option value="diff-desc">难度从高到低</option>
        <option value="title">按名称</option>
      </select>
    </div>
    <div class="filter-note"><span>显示 <strong id="paperCount">{len(PAPERS)}</strong> / {len(PAPERS)} 篇</span><span>按发布时间 · 技术方向 · 阅读难度筛选</span></div>
    <div class="paper-grid" id="paperGrid">
{cards}
    </div>
    <div class="empty-state" id="emptyState">没有匹配的论文。试试更短的关键词，或把筛选条件改为“全部方向”。</div>
  </div>
</section>

<section class="section">
  <div class="shell">
    <div class="section-heading">
      <div><p class="eyebrow">Timeline</p><h2>技术演进时间线</h2></div>
      <p>按首次公开时间排序。时间线只表示先后；因果关系请看<a href="graph.html">技术图谱</a>里的关系与证据。</p>
    </div>
    <ol class="timeline">{timeline}</ol>
  </div>
</section>

<section class="section">
  <div class="shell">
    <div class="section-heading">
      <div><p class="eyebrow">Workbench</p><h2>工具入口</h2></div>
      <p>读论文时，遇到术语查词典；想弄清来龙去脉看图谱；想算数字去实验室；读完把收获留在学习中心。</p>
    </div>
    <div class="route-cards">{tools}</div>
  </div>
</section>
'''
    return page_shell(
        "首页",
        "DeepSeek Papers：用中文解读、双语对照、公式推导与交互实验读懂 DeepSeek 的经典论文。",
        body,
        root="",
        active="home",
        page="home",
    )


# ---------------------------------------------------------------------------
# PAPER DETAIL
# ---------------------------------------------------------------------------
def build_paper_detail(p: dict, local_pdf: bool = False) -> str:
    slug = p["slug"]
    is_sample = p.get("status") == "sample"
    cats = " · ".join(link_cat(c) for c in p["cats"])
    dots = "●" * p["difficulty"] + "○" * (5 - p["difficulty"])
    prereq = "".join(
        f'<li>{term_link(t)}</li>' for t in p.get("prereq", [])
    ) or "<li>—</li>"
    prereq = prereq.replace("{root}", "../../")
    prior = "".join(f'<li>{paper_link(s, "../../")}</li>' for s in p.get("prior", [])) or "<li>—</li>"
    later = "".join(f'<li>{paper_link(s, "../../")}</li>' for s in p.get("next", [])) or "<li>—</li>"
    code_link = f'<a href="{esc(p["codeUrl"])}" target="_blank" rel="noopener noreferrer">打开官方代码仓库 ↗</a>' if p.get("codeUrl") else "暂无官方独立代码仓库"
    if is_sample:
        status = '<div class="status-banner status-complete"><strong>完整样板</strong>：L1–L4 解读、22 段双语对照、5 个公式解读、自测与阅读进度均已打通。 <a href="../../read/deepseek-v2.html">进入精读工作台 →</a></div>'
        action = '<a class="btn primary" href="../../read/deepseek-v2.html?view=l1">开始精读 →</a>'
        layers = '''
<div class="side-card read-box">
  <h3>四层阅读</h3>
  <p>从 5 分钟到工程复现，按你现在需要的时间选。</p>
  <div class="layer-list">
    <a class="layer-link" href="../../read/deepseek-v2.html?view=l1"><span class="l-level">L1</span><span><b>5 分钟速读</b><small>不碰公式，先知道它在解决什么</small></span></a>
    <a class="layer-link" href="../../read/deepseek-v2.html?view=l2"><span class="l-level">L2</span><span><b>30 分钟理解</b><small>背景、架构、实验与局限</small></span></a>
    <a class="layer-link" href="../../read/deepseek-v2.html?view=l3"><span class="l-level">L3</span><span><b>逐节精读</b><small>跟原文段落一一对应</small></span></a>
    <a class="layer-link" href="../../read/deepseek-v2.html?view=l4"><span class="l-level">L4</span><span><b>工程复现</b><small>KV cache 估算与 MLA 形状实验</small></span></a>
    <a class="layer-link" href="../../read/deepseek-v2.html?view=bilingual"><span class="l-level">原文</span><span><b>中英双语对照</b><small>22 段原文 + 译文 + 旁批</small></span></a>
    <a class="layer-link" href="../../read/deepseek-v2.html?view=quiz"><span class="l-level">自测</span><span><b>6 题小测</b><small>合上论文，看看能不能讲出来</small></span></a>
    <a class="layer-link" href="../../formulas.html"><span class="l-level">公式</span><span><b>5 个公式解读</b><small>符号、维度、代入例、Python</small></span></a>
  </div>
</div>'''
    else:
        status = '<div class="status-banner"><strong>当前仅完成元数据</strong>：标题、作者、日期、原文/代码链接与分类已核实；分层解读和双语对照尚未建设，不标记为已完成。首篇完整样板是 <a href="../../read/deepseek-v2.html">DeepSeek-V2</a>。</div>'
        action = '<a class="btn primary" href="../../read/deepseek-v2.html">先读完整样板 DeepSeek-V2 →</a>'
        layers = '<div class="side-card"><h3>解读状态</h3><p>这篇论文还没有完成 L1–L4 的分层解读。当前页面只提供已核实的元数据、核心贡献摘要与原文入口。</p></div>'

    local_pdf_link = (
        f'<a class="btn quiet" href="../../pdfs/{esc(slug)}.pdf" target="_blank" rel="noopener">本地 PDF 副本</a>'
        if local_pdf else ''
    )

    body = f'''
<div class="shell">
  <nav class="breadcrumb" aria-label="面包屑"><a href="../../index.html">首页</a><span>/</span><a href="../../index.html#papers">论文库</a><span>/</span><span class="here">{esc(p["short"])}</span></nav>
</div>
<header class="paper-hero">
  <div class="shell">
    <div class="paper-overline">
      <span class="tag">{esc(p["date"][:7].replace("-", "."))}</span>
      <span class="tag">{cats}</span>
      <span class="tag">难度 {dots} {DIFFICULTY[p["difficulty"]]}</span>
      <span class="tag">约 {p["minutes"]} 分钟 · 通读</span>
    </div>
    <h1>{esc(p["short"])}</h1>
    <p class="title-en">{esc(p["title"])}</p>
    <p class="one-large">{esc(p["one"])}</p>
    <div class="paper-actions">
      {action}
      <a class="btn quiet" href="{esc(p["pdfUrl"])}" target="_blank" rel="noopener noreferrer">官方 PDF ↗</a>
      {local_pdf_link}
      <a class="btn quiet" href="{esc(p["absUrl"])}" target="_blank" rel="noopener noreferrer">arXiv 摘要页 ↗</a>
    </div>
    <div class="paper-meta-grid">
      <div class="paper-meta"><span class="meta-label">中文名称</span><span class="meta-value">{esc(p["zh"])}</span></div>
      <div class="paper-meta"><span class="meta-label">作者</span><span class="meta-value">{esc(p["authors"])}</span></div>
      <div class="paper-meta"><span class="meta-label">arXiv</span><span class="meta-value"><a href="{esc(p["absUrl"])}" target="_blank" rel="noopener noreferrer">{esc(p["arxiv"])} ↗</a></span></div>
      <div class="paper-meta"><span class="meta-label">阅读难度</span><span class="meta-value">{dots} {DIFFICULTY[p["difficulty"]]}</span></div>
      <div class="paper-meta"><span class="meta-label">技术分类</span><span class="meta-value">{cats}</span></div>
      <div class="paper-meta"><span class="meta-label">预计阅读</span><span class="meta-value">约 {p["minutes"]} 分钟（通读）</span></div>
      <div class="paper-meta"><span class="meta-label">官方代码</span><span class="meta-value">{code_link}</span></div>
      <div class="paper-meta"><span class="meta-label">版本</span><span class="meta-value">{esc(p.get("versionNote", "arXiv 当前版"))}</span></div>
    </div>
  </div>
</header>
<div class="shell paper-layout">
  <div>
    {status}
    <div class="prose" data-term-scope>
      <h2>这篇论文在讲什么</h2>
      <p>{esc(p["one"])}</p>
      <h2>核心贡献</h2>
      <p>{esc(p["contrib"])}</p>
      <h2>关键词</h2>
      <p>{" ".join(f'<span class="tag">{esc(t)}</span>' for t in p.get("tags", [])) or "—"}</p>
      <h2>原文与版本</h2>
      <p>官方原文：<a href="{esc(p["absUrl"])}" target="_blank" rel="noopener noreferrer">arXiv:{esc(p["arxiv"])} ↗</a>；PDF：<a href="{esc(p["pdfUrl"])}" target="_blank" rel="noopener noreferrer">arxiv.org/pdf/{esc(p["arxiv"])} ↗</a>。</p>
      <p class="small muted">版本：{esc(p.get("versionNote", "arXiv 当前版"))}。元数据核对日期：{BUILD_DATE}。</p>
      <h2>怎么进入原文</h2>
      <p>先读摘要和引言，再抓 1–2 张关键图；第一遍不要从 Related Work 读到附录。读的时候只问四个问题：<strong>瓶颈是什么 → 新机制是什么 → 证据是什么 → 代价是什么</strong>。</p>
      <p class="small muted">本文的「一句话」与「核心贡献」是 AI 辅助的阅读摘要，不是原文。引用请以 arXiv 版为准。</p>
    </div>
  </div>
  <aside class="paper-side">
    {layers}
    <div class="side-card"><h3>前置知识</h3><ul>{prereq}</ul></div>
    <div class="side-card"><h3>前置论文</h3><ul>{prior}</ul></div>
    <div class="side-card"><h3>后续论文</h3><ul>{later}</ul></div>
    <div class="side-card"><h3>官方入口</h3><p><a href="{esc(p["absUrl"])}" target="_blank" rel="noopener noreferrer">arXiv 摘要</a> · <a href="{esc(p["pdfUrl"])}" target="_blank" rel="noopener noreferrer">PDF</a></p><p>{code_link}</p></div>
  </aside>
</div>
'''
    body = body.replace("../../", "../")
    return page_shell(
        p["short"],
        f'{p["short"]}（{p["zh"]}）— {p["one"]}',
        body,
        root="../",
        active="papers",
        page="paper",
        body_attrs=f'data-slug="{esc(slug)}"',
    )


# ---------------------------------------------------------------------------
# READER (DeepSeek-V2 sample)
# ---------------------------------------------------------------------------
def build_reader() -> str:
    l1 = md((CONTENT / "deepseek-v2/l1.md").read_text(encoding="utf-8"))
    l2 = md((CONTENT / "deepseek-v2/l2.md").read_text(encoding="utf-8"))
    l3 = md((CONTENT / "deepseek-v2/l3.md").read_text(encoding="utf-8"))
    l4 = md((CONTENT / "deepseek-v2/l4.md").read_text(encoding="utf-8"))

    toc_items = []
    bilingual_sections = []
    for sec in READER_SECTIONS:
        sid = sec["id"]
        toc_items.append(
            f'<li><a href="#{sid}" data-toc-link="{sid}">{esc(sec["titleZh"])}<span class="read-mark" data-toc-mark="{sid}"></span></a></li>'
        )
        pairs = []
        for p in sec["paragraphs"]:
            pid = p["id"]
            pairs.append(f'''<div class="pair" id="{pid}" data-pair="{pid}">
  <div class="pair-col pair-en"><span class="para-label">EN · 论文原文</span><p lang="en">{esc(p["en"])}</p></div>
  <div class="pair-col pair-zh"><span class="para-label">ZH · AI 译文</span><p>{esc(p["zh"])}</p>
    {f'<p class="pair-note"><strong>解读旁批</strong>{esc(p["note"])}</p>' if p.get("note") else ""}
  </div>
  <div class="pair-tools"><a class="pair-anchor" href="#{pid}" aria-label="定位这一段">#{pid}</a><button class="fav-btn" type="button" data-fav-toggle="{pid}" aria-pressed="false">☆ 收藏</button></div>
</div>''')
        mark_label = "标记本节已读"
        bilingual_sections.append(f'''<section class="bilingual-section" data-section="{sid}">
  <h2 id="{sid}">{esc(sec["titleZh"])}<span class="en">{esc(sec["titleEn"])}</span></h2>
  <div class="section-mark"><button type="button" data-section-mark="{sid}" aria-pressed="false">{mark_label}</button></div>
  {''.join(pairs)}
</section>''')

    quiz_html = []
    for i, q in enumerate(QUIZ, 1):
        quiz_html.append(f'''<li class="quiz-item"><span class="qnum">Q{i:02d}</span>{esc(q["q"])}
  <details><summary>查看参考答案</summary><p>{esc(q["a"])}</p></details></li>''')
    quiz_block = f'''
<section class="view" id="quiz" data-term-scope>
  <div class="view-head"><span class="tag green">自测</span><span class="kicker">约 10 分钟 · 先合上论文再答</span></div>
  <p class="view-desc">6 道自测题：答对不是目的，能指出“我为什么这样答”才算。每题下面可以展开参考答案。</p>
  <ol class="quiz-list">{''.join(quiz_html)}</ol>
  <label class="quiz-done"><input type="checkbox" id="quizDone"> 我已完成这组自测</label>
</section>'''

    bilingual = f'''
<section class="view" id="bilingual" data-term-scope>
  <div class="view-head"><span class="tag green">双语对照</span><span class="kicker">精选主文段落 · 22 段</span></div>
  <div class="bilingual-note">{esc(READER["scopeNote"])} <a href="{esc("https://arxiv.org/pdf/2405.04434")}" target="_blank" rel="noopener noreferrer">官方全文 PDF ↗</a></div>
  <p class="small muted" style="margin-bottom:22px">英文段落左侧、中文译文与 AI 旁批右侧同段对齐；点 <code>#段落ID</code> 可复制定位，点 ☆ 可收藏段落。译文为 AI 辅助翻译，若有歧义以原文为准。</p>
  {''.join(bilingual_sections)}
</section>'''

    toc = "\n".join(toc_items)
    body = f'''
<div class="shell reader-hero">
  <nav class="breadcrumb" aria-label="面包屑"><a href="../index.html">首页</a><span>/</span><a href="../index.html#papers">论文库</a><span>/</span><a href="../papers/deepseek-v2.html">DeepSeek-V2</a><span>/</span><span class="here">精读工作台</span></nav>
  <h1>DeepSeek-V2 精读工作台</h1>
  <p class="subtitle">强、省、快的混合专家语言模型 · 从 5 分钟到工程复现</p>
  <div class="reader-meta">
    <span class="tag">arXiv:2405.04434v5</span>
    <span class="tag">DeepSeek-AI · 2024-05</span>
    <span class="tag green">完整样板</span>
    <a class="tag" href="../video/deepseek-v2-mla-75s.mp4" target="_blank" rel="noopener">▶ 75 秒视频 ↗</a>
    <a class="tag" href="../papers/deepseek-v2.html">论文元数据 →</a>
  </div>
  <div class="reader-progress-wrap">
    <div class="reader-progress-top"><span><strong id="readerProgressText">已读 0 / {READER_SECTION_COUNT} 节</strong></span><span class="muted small">进度只保存在此浏览器</span></div>
    <div class="reader-progress-bar"><i id="readerProgressBar"></i></div>
  </div>
</div>
<div class="shell">
  <div class="reader-controls">
    <div class="mode-tabs" role="tablist" aria-label="阅读模式">
      <button class="mode-tab" type="button" role="tab" aria-selected="false" data-view="l1">L1 · 5 分钟</button>
      <button class="mode-tab" type="button" role="tab" aria-selected="false" data-view="l2">L2 · 30 分钟</button>
      <button class="mode-tab" type="button" role="tab" aria-selected="false" data-view="l3">L3 · 逐节精读</button>
      <button class="mode-tab" type="button" role="tab" aria-selected="false" data-view="l4">L4 · 工程复现</button>
      <button class="mode-tab" type="button" role="tab" aria-selected="false" data-view="bilingual">中英双语</button>
      <button class="mode-tab" type="button" role="tab" aria-selected="false" data-view="quiz">自测</button>
    </div>
    <div class="reader-tools">
      <span>字号</span>
      <span class="tool-group"><button class="tool-btn" type="button" data-font-step="-1" aria-label="减小字号">A−</button><span id="fontValue">18</span><button class="tool-btn" type="button" data-font-step="1" aria-label="增大字号">A+</button></span>
      <span>宽度</span>
      <span class="tool-group">
        <button class="tool-btn" type="button" data-width="narrow" aria-pressed="false">窄</button>
        <button class="tool-btn" type="button" data-width="medium" aria-pressed="false">中</button>
        <button class="tool-btn" type="button" data-width="wide" aria-pressed="false">宽</button>
      </span>
      <a class="small text-link" href="../formulas.html">公式解读</a>
      <a class="small text-link" href="../me.html">我的笔记</a>
    </div>
  </div>
</div>
<div class="shell reader-layout">
  <aside class="reader-side" aria-label="章节目录">
    <p class="side-title">双语原文目录</p>
    <ol class="toc">{toc}</ol>
    <p class="side-title">快捷入口</p>
    <p class="small"><a href="../formulas.html">5 个公式解读 →</a></p>
    <p class="small"><a href="../lab.html">KV cache 实验室 →</a></p>
  </aside>
  <div class="reader-main">
    <section class="view" id="l1" data-ai-note data-term-scope aria-label="AI 阅读解读 · 非论文原文">
      <div class="view-head"><span class="tag green">L1 · 5 分钟速读</span><span class="kicker">约 5 分钟</span></div>
      {l1}
    </section>
    <section class="view" id="l2" data-ai-note data-term-scope aria-label="AI 阅读解读 · 非论文原文">
      <div class="view-head"><span class="tag green">L2 · 30 分钟理解</span><span class="kicker">约 30 分钟</span></div>
      {l2}
    </section>
    <section class="view" id="l3" data-ai-note data-term-scope aria-label="AI 阅读解读 · 非论文原文">
      <div class="view-head"><span class="tag green">L3 · 逐节精读</span><span class="kicker">配合双语对照</span></div>
      {l3}
    </section>
    <section class="view" id="l4" data-ai-note data-term-scope aria-label="AI 阅读解读 · 非论文原文">
      <div class="view-head"><span class="tag green">L4 · 工程复现</span><span class="kicker">可在普通笔记本上跑</span></div>
      {l4}
    </section>
    {bilingual}
    {quiz_block}
    <div class="reader-end">
      <div class="note-box">
        <label for="paperNote">我的阅读笔记（保存在此浏览器）</label>
        <textarea id="paperNote" placeholder="用三句话写：它解决什么？最关键的机制？我还不确定什么？"></textarea>
        <p class="save-hint" id="noteSaved">还没有输入。写完后自动保存。</p>
      </div>
      <p class="small muted" style="margin-top:18px">本页的 L1–L4、旁批与测验是 AI 阅读解读，不是论文原文；英文原文与中文译文为精选段落，非全文。完整原文请看 <a href="https://arxiv.org/abs/2405.04434" target="_blank" rel="noopener noreferrer">arXiv:2405.04434 ↗</a>。</p>
    </div>
  </div>
</div>
'''
    return page_shell(
        "DeepSeek-V2 精读工作台",
        "DeepSeek-V2 的 L1 速读、L2 理解、L3 逐节精读、L4 工程复现、中英双语对照、自测与阅读进度。",
        body,
        root="../",
        active="papers",
        page="reader",
        body_attrs='data-slug="deepseek-v2"',
        extra_scripts='<script defer src="../assets/reader.js"></script>',
    )


# ---------------------------------------------------------------------------
# GLOSSARY
# ---------------------------------------------------------------------------
def build_glossary_index() -> str:
    cards = []
    for t in sorted(GLOSSARY, key=lambda x: (x["zh"], x["en"])):
        search = " ".join([t["en"], t["full"], t["zh"], t["one"], " ".join(t.get("aliases", []))]).lower()
        cards.append(f'''<a class="term-card" href="glossary/{t["slug"]}.html" data-term-slug="{esc(t["slug"])}" data-search="{esc(search)}">
  <h3>{esc(t["zh"])}</h3><div class="en">{esc(t["en"])}</div>
  <p>{esc(t["one"])}</p><span class="mastery" data-mastery-label></span>
</a>''')
    body = f'''
<header class="page-header">
  <div class="shell">
    <p class="eyebrow">Glossary · 术语词典</p>
    <h1>术语词典</h1>
    <p class="lede">AI 术语不是背定义，而是知道它在论文的哪一步起作用。这里每个术语都有：一句话解释、类比、专业定义、工作原理、数学表达、工程示例、相关概念与出现论文。</p>
    <div class="filter-bar" style="margin-top:28px">
      <label class="sr-only" for="glossarySearch">搜索术语</label>
      <input type="search" id="glossarySearch" placeholder="搜索术语：MLA、KV cache、GRPO…" autocomplete="off">
      <span class="term-index-count">当前显示 <strong id="glossaryCount">{len(GLOSSARY)}</strong> / {len(GLOSSARY)} 个术语</span>
    </div>
  </div>
</header>
<div class="shell" style="padding-bottom:62px">
  <div class="term-grid" id="termGrid">
{chr(10).join(cards)}
  </div>
  <div class="empty-state" id="glossaryEmpty" style="margin-top:18px">没有匹配的术语。换个短词试试。</div>
</div>
'''
    return page_shell(
        "术语词典",
        "DeepSeek Papers 的 AI 术语词典：Token、Attention、KV cache、MoE、MLA、GRPO 等。",
        body,
        root="",
        active="glossary",
        page="glossary",
    )


def build_term_page(t: dict) -> str:
    slug = t["slug"]
    def paper_chip(p):
        return f'<a class="tag" href="../papers/{p}.html">{esc(PAPER_BY_SLUG[p]["short"])}</a>' if p in PAPER_BY_SLUG else esc(p)
    related = "".join(
        f'<a class="tag green" href="{s}.html">{esc(TERM_BY_SLUG[s]["zh"]) if s in TERM_BY_SLUG else s}</a>'
        for s in t.get("related", []) if s in TERM_BY_SLUG
    )
    used = " ".join(paper_chip(p) for p in t.get("papers", []) if p in PAPER_BY_SLUG)
    math_html = f'<div class="math">{esc(t["math"])}</div>' if t.get("math") else '<p class="muted">这个术语没有单独的核心公式。</p>'
    body = f'''
<div class="shell term-page">
  <nav class="breadcrumb" aria-label="面包屑"><a href="../index.html">首页</a><span>/</span><a href="../glossary.html">术语</a><span>/</span><span class="here">{esc(t["zh"])}</span></nav>
  <header class="page-header">
    <p class="eyebrow">Term · {esc(slug)}</p>
    <h1>{esc(t["zh"])}</h1>
    <p class="term-en">{esc(t["en"])} {f'· {esc(t["full"])}' if t.get("full") and t["full"] != t["en"] else ""}</p>
    <p class="lede" style="margin-top:16px">{esc(t["one"])}</p>
    <div class="mastery-row">
      <button class="mastery-btn" type="button" data-mastery="learning">在学</button>
      <button class="mastery-btn" type="button" data-mastery="mastered">✓ 已掌握</button>
      <button class="mastery-btn" type="button" data-mastery="review">↻ 要复习</button>
    </div>
    <div class="paper-actions">
      <button class="btn quiet" type="button" data-back>← 返回刚才的阅读</button>
      <a class="btn quiet" href="../glossary.html">全部术语</a>
    </div>
  </header>
  <div class="term-detail-grid">
    <div class="prose" data-term-scope>
      <div class="term-field"><h2>一句话解释</h2><p>{esc(t["one"])}</p></div>
      <div class="term-field"><h2>通俗类比</h2><p class="analogy">{esc(t["analogy"])}</p></div>
      <div class="term-field"><h2>专业定义</h2><p>{esc(t["definition"])}</p></div>
      <div class="term-field"><h2>工作原理</h2><p>{esc(t["how"])}</p></div>
      <div class="term-field"><h2>数学表达</h2>{math_html}</div>
      <div class="term-field"><h2>工程示例</h2><p>{esc(t["example"])}</p></div>
      <div class="term-field"><h2>相关概念</h2><div class="related-links">{related or '<span class="muted">—</span>'}</div></div>
      <div class="term-field"><h2>出现在这些论文</h2><div class="related-links">{used or '<span class="muted">—</span>'}</div></div>
    </div>
    <aside class="paper-side">
      <div class="side-card"><h3>怎么往前走</h3><p>先把“一句话解释”和“类比”讲给一个没读过论文的人听；再尝试从专业定义里指出一个边界条件。</p></div>
      <div class="side-card"><h3>术语的边界</h3><p>类比只是脚手架，不是定义。比如 KV cache 不是“永久记忆”，MoE 也不是“多模型投票”。</p></div>
    </aside>
  </div>
</div>
'''
    return page_shell(
        f'{t["zh"]}（{t["en"]}）',
        f'{t["zh"]}：{t["one"]}',
        body,
        root="../",
        active="glossary",
        page="term",
        body_attrs=f'data-slug="{esc(slug)}"',
    )


# ---------------------------------------------------------------------------
# FORMULAS
# ---------------------------------------------------------------------------
def build_formula_page() -> str:
    blocks = []
    for f in FORMULAS:
        sym_rows = "".join(
            f'<tr><td><span class="mono nowrap">{esc(s["sym"])}</span></td><td>{esc(s["meaning"])}</td><td>{esc(s.get("shape", ""))}</td></tr>'
            for s in f.get("symbols", [])
        )
        steps = "".join(f"<li>{esc(x)}</li>" for x in f.get("derivation", []))
        related = "".join(
            f'<a class="tag green" href="glossary/{s}.html">{esc(TERM_BY_SLUG[s]["zh"])}</a>'
            for s in f.get("related", []) if s in TERM_BY_SLUG
        )
        blocks.append(f'''
<article class="formula-card" id="{esc(f["id"])}">
  <div class="eyebrow-row"><span class="tag green">{esc(f["tag"])}</span><span class="kicker">{esc(f.get("paperSection", ""))}</span></div>
  <h2>{esc(f["title"])}</h2>
  <div class="formula-tex">$${esc(f["tex"])}$$</div>
  <h3>这个公式在做什么</h3><p>{esc(f["purpose"])}</p>
  <h3>符号与维度</h3>
  <table class="symbol-table"><thead><tr><th>符号</th><th>含义</th><th>形状 / 取值</th></tr></thead><tbody>{sym_rows}</tbody></table>
  <h3>需要先知道</h3><ul>{''.join(f'<li>{esc(x)}</li>' for x in f.get("prereq", []))}</ul>
  <h3>一步一步来</h3><ol>{steps}</ol>
  <h3>数字代入</h3><p>{esc(f["numeric"])}</p>
  <h3>Python 小例子</h3>
  <pre><code>{esc(f["code"])}</code></pre>
  <h3>直觉</h3><blockquote>{esc(f["intuition"])}</blockquote>
  <h3>边界与易错点</h3><p class="small muted">{esc(f["caveat"])}</p>
  <p class="small">相关术语：{related or "—"}</p>
</article>''')
    body = f'''
<header class="page-header shell">
  <p class="eyebrow">Formula Decoder · 公式解读</p>
  <h1>把公式翻译成直觉</h1>
  <p class="lede">不是把公式再抄一遍：每个公式都给出目的、符号、维度、分步推导、数字代入、Python 示例和“哪里容易误解”。这些公式都来自 <a href="papers/deepseek-v2.html">DeepSeek-V2</a> 及其前置知识。</p>
  <div class="hero-actions">
    <a class="btn quiet" href="read/deepseek-v2.html?view=l4">在 L4 工程复现里做实验 →</a>
    <a class="btn quiet" href="lab.html">打开 KV cache 实验室 →</a>
  </div>
</header>
<div class="shell shell-narrow" style="padding-bottom:64px" data-term-scope>
{''.join(blocks)}
</div>
'''
    return page_shell(
        "公式解读",
        "DeepSeek-V2 的 Attention、KV cache、MLA 压缩、解耦 RoPE 与 MoE 均衡损失公式解读。",
        body,
        root="",
        active="papers",
        page="formulas",
    )


# ---------------------------------------------------------------------------
# GRAPH
# ---------------------------------------------------------------------------
def build_graph_page() -> str:
    edges = GRAPH["edges"]
    nodes = GRAPH["nodes"]
    # Lane definitions are editorial groupings (they are not claims about causality).
    lanes = [
        ("架构主线", ["deepseek-moe", "deepseek-v2", "deepseek-v3", "deepseek-v3.2", "mhc", "engram", "deepseek-v4", "deepseek-v4.1-flash"], "从 MoE/MLA 到 DSA/CSA、mHC、Engram 与 V4。架构继承的边有原文依据。"),
        ("推理主线", ["deepseek-math", "deepseek-r1", "deepseek-v3.2", "deepseek-math-v2"], "GRPO → RLVR → 可扩展 RL / 自验证数学推理。"),
        ("长上下文", ["nsa", "deepseek-v3.2", "deepseek-v4", "deepseek-v4.1-flash"], "原生可训练稀疏 → DSA → CSA/HCA → CSA2/FP4 KV；同属一条问题线，不代表同一个算法。"),
        ("数学与证明", ["deepseek-prover", "deepseek-prover-v1.5", "deepseek-prover-v2", "deepseek-math-v2"], "从合成数据、证明助手反馈，到子目标分解与 verifier-as-reward。"),
        ("代码与多模态", ["deepseek-coder", "deepseek-coder-v2", "deepseek-vl", "deepseek-vl2", "janus", "janus-pro", "deepseek-ocr", "deepseek-ocr2"], "代码、视觉语言、统一理解/生成、OCR 四条分支。")
    ]
    lane_html = []
    for title, seq, note in lanes:
        chain = []
        for i, slug in enumerate(seq):
            p = PAPER_BY_SLUG.get(slug)
            if not p:
                continue
            if i:
                chain.append('<span class="arrow">→</span>')
            chain.append(f'<a href="papers/{slug}.html">{esc(p["short"])}</a>')
        lane_html.append(f'<div class="lane"><h3>{esc(title)}</h3><p class="lane-note">{esc(note)}</p><div class="lane-chain">{"".join(chain)}</div></div>')

    rows = []
    for e in edges:
        a = PAPER_BY_SLUG.get(e["from"], {"short": e["from"]})
        b = PAPER_BY_SLUG.get(e["to"], {"short": e["to"]})
        rows.append(
            f'<tr><td>{esc(a["short"])} → {esc(b["short"])}</td><td>{esc(REL_TYPES.get(e["type"], e["type"]))}</td>'
            f'<td>{esc(e["label"])}</td><td class="small muted">{esc(e.get("evidence", ""))}</td></tr>'
        )

    # The graph is a hand-laid SVG (no force layout, no client-side JavaScript).
    # Every node and every edge must be in the output: the table below is the
    # canonical evidence list, and the picture is the scannable overview.
    missing_centers = [slug for slug in nodes if slug not in GRAPH_NODE_CENTERS]
    if missing_centers:
        raise ValueError(f"graph nodes without a diagram position: {missing_centers}")

    node_geo = {}
    for slug in nodes:
        label = PAPER_BY_SLUG[slug]["short"]
        width = max(44, round(len(label) * 6.5 + 18))
        cx, cy = GRAPH_NODE_CENTERS[slug]
        node_geo[slug] = {"cx": cx, "cy": cy, "w": width, "label": label}

    def left(slug):
        g = node_geo[slug]
        return (g["cx"] - g["w"] / 2, g["cy"])

    def right(slug):
        g = node_geo[slug]
        return (g["cx"] + g["w"] / 2, g["cy"])

    def top(slug):
        g = node_geo[slug]
        return (g["cx"], g["cy"] - 15)

    def bottom(slug):
        g = node_geo[slug]
        return (g["cx"], g["cy"] + 15)

    def line(p1, p2):
        return f"M {p1[0]:.1f} {p1[1]:.1f} L {p2[0]:.1f} {p2[1]:.1f}"

    edge_path_map = {
        # 架构主线
        ("deepseek-moe", "deepseek-v2"): line(right("deepseek-moe"), left("deepseek-v2")),
        ("deepseek-v2", "deepseek-v3"): line(right("deepseek-v2"), left("deepseek-v3")),
        ("deepseek-v3", "deepseek-v3.2"): line(right("deepseek-v3"), left("deepseek-v3.2")),
        ("deepseek-v3.2", "deepseek-v4"): line(right("deepseek-v3.2"), left("deepseek-v4")),
        ("deepseek-v4", "deepseek-v4.1-flash"): line(right("deepseek-v4"), left("deepseek-v4.1-flash")),
        ("nsa", "deepseek-v3.2"): line(bottom("nsa"), top("deepseek-v3.2")),
        ("mhc", "deepseek-v4"): line(bottom("mhc"), top("deepseek-v4")),
        ("engram", "deepseek-v4.1-flash"): line(bottom("engram"), top("deepseek-v4.1-flash")),
        # 跨过 V3.2 的两条架构边：走主线下方，不穿过节点
        ("deepseek-v3", "deepseek-v4"): "M 365 111 C 365 148, 690 148, 690 111",
        ("deepseek-v2", "deepseek-v4"): "M 182 111 C 182 196, 720 196, 720 111",
        # 推理 / 数学
        ("deepseek-coder", "deepseek-math"): line(right("deepseek-coder"), left("deepseek-math")),
        ("deepseek-math", "deepseek-r1"): line(right("deepseek-math"), left("deepseek-r1")),
        ("deepseek-v3", "deepseek-r1"): "M 332 111 C 332 160, 495 155, 495 207",
        ("deepseek-math", "deepseek-prover"): "M 200 237 C 200 270, 285 280, 320 315",
        ("deepseek-prover", "deepseek-prover-v1.5"): line(right("deepseek-prover"), left("deepseek-prover-v1.5")),
        ("deepseek-prover-v1.5", "deepseek-prover-v2"): line(right("deepseek-prover-v1.5"), left("deepseek-prover-v2")),
        ("deepseek-v3", "deepseek-prover-v2"): "M 365 111 C 365 145, 380 166, 415 166 L 610 166 Q 625 166 625 181 L 625 285 Q 625 300 640 300 L 690 300 Q 705 300 705 315",
        ("deepseek-prover-v1.5", "deepseek-math-v2"): "M 594 330 C 650 280, 760 250, 827 222",
        ("deepseek-v3.2", "deepseek-math-v2"): "M 550 111 C 610 160, 750 160, 860 207",
        # 代码与多模态
        ("deepseek-v2", "deepseek-coder-v2"): "M 172 111 C 150 140, 132 175, 132 222 L 132 385 C 132 418, 139 432, 150 440",
        ("deepseek-coder", "deepseek-coder-v2"): "M 62 237 C 62 300, 75 370, 90 440",
        ("deepseek-v2", "deepseek-vl2"): "M 230 111 C 255 150, 285 300, 310 530",
        ("deepseek-vl", "deepseek-vl2"): "M 292 470 L 292 530",
        ("janus", "janus-pro"): line(bottom("janus"), top("janus-pro")),
        ("deepseek-ocr", "deepseek-ocr2"): line(bottom("deepseek-ocr"), top("deepseek-ocr2")),
    }
    missing_paths = [(e["from"], e["to"]) for e in edges if (e["from"], e["to"]) not in edge_path_map]
    if missing_paths:
        raise ValueError(f"graph edges without a diagram path: {missing_paths}")

    incident = {e["from"] for e in edges} | {e["to"] for e in edges}
    isolated = [slug for slug in nodes if slug not in incident]

    edge_svg = []
    for e in edges:
        etype = e["type"]
        a = node_geo[e["from"]]["label"]
        b = node_geo[e["to"]]["label"]
        marker = {"adopted": "arrowWarm", "method": "arrowMethod"}.get(etype, "arrow")
        title = f'{a} → {b} · {REL_TYPES.get(etype, etype)} · {e["label"]} · 依据：{e.get("evidence", "")}'
        edge_svg.append(
            f'<g class="graph-edge {esc(etype)}" data-from="{esc(e["from"])}" data-to="{esc(e["to"])}">'
            f'<title>{esc(title)}</title>'
            f'<path d="{edge_path_map[(e["from"], e["to"])]}" marker-end="url(#{marker})"></path>'
            f'</g>'
        )

    node_svg = []
    for slug in nodes:
        g = node_geo[slug]
        label = g["label"]
        date = PAPER_BY_SLUG[slug].get("date", "")
        cls = "graph-node" + (" is-isolated" if slug in isolated else "")
        node_svg.append(
            f'<a class="{cls}" href="papers/{slug}.html" data-node="{esc(slug)}" aria-label="{esc(label)}：打开论文">'
            f'<title>{esc(label)} · {esc(date)}</title>'
            f'<rect x="{g["cx"] - g["w"] / 2:.1f}" y="{g["cy"] - 15:.1f}" width="{g["w"]}" height="30" rx="6"></rect>'
            f'<text x="{g["cx"]:.1f}" y="{g["cy"]:.1f}" text-anchor="middle" dominant-baseline="central">{esc(label)}</text>'
            f'</a>'
        )

    isolated_note = ""
    if isolated:
        isolated_note = '<text class="graph-caption" x="787" y="418">暂无已录入的关系边</text>'

    body = f'''
<header class="page-header">
  <div class="shell">
    <p class="eyebrow">Evolution Graph · 技术演进图谱</p>
    <h1>不是“时间线”，是关系线</h1>
    <p class="lede">这里的边只有两类：论文明确写了“基于 / 采用 / 继续训练”，或我们标成“概念关联”。不把同一年发表误写成“因果”；不靠猜测补边。</p>
  </div>
</header>
<div class="shell">
  <div class="graph-layout">
    <div>
      <div class="graph-canvas" id="graphCanvas">
        <svg id="graphSvg" viewBox="0 0 1000 600" role="group" aria-label="DeepSeek 技术演进关系图：{len(nodes)} 个论文节点、{len(edges)} 条带证据的关系边">
          <title>DeepSeek 技术演进关系图</title>
          <desc>按主题分成三条带的手工关系图：上方是架构主线（DeepSeekMoE → V2 → V3 → V3.2 → V4 → V4.1-Flash），中间是推理与数学，下方是代码与多模态。节点可打开论文页面，连线悬停可看关系说明与证据；完整列表见下方表格。</desc>
          <defs>
            <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path class="graph-arrow-default" d="M 0 0 L 10 5 L 0 10 z"/></marker>
            <marker id="arrowWarm" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path class="graph-arrow-warm" d="M 0 0 L 10 5 L 0 10 z"/></marker>
            <marker id="arrowMethod" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path class="graph-arrow-method" d="M 0 0 L 10 5 L 0 10 z"/></marker>
          </defs>
          <g id="graphEdges">{''.join(edge_svg)}</g>
          <g id="graphNodes">{''.join(node_svg)}</g>
          <g id="graphNotes" aria-hidden="true">{isolated_note}</g>
        </svg>
        <div class="graph-legend">
          <span>灰色实线：继承 / 演进 / 基座 / 同路线</span><span class="adopted">橙色：已被采用</span><span class="method">绿色：方法沿用</span><span class="related">虚线：概念关联</span>
        </div>
      </div>
      <p class="small muted" style="margin-top:10px">这是按“技术线索”手工排版的示意图；完整关系、类型与证据见下表。共 {len(nodes)} 个节点 / {len(edges)} 条关系。{("其中 " + esc("、".join(node_geo[s]["label"] for s in isolated)) + " 暂无已录入的关系边，单列在右下角。") if isolated else ""}</p>
    </div>
    <aside class="paper-side">
      <div class="side-card"><h3>怎么读图谱</h3><p>箭头从左向右表示承接方向，颜色和线型区分关系类型；虚线只是一条概念关联。节点可点击进入论文，连线悬停可看说明与依据。</p></div>
      <div class="side-card"><h3>四条硬证据</h3><ul><li>V3 §2.1：MLA + DeepSeekMoE 继承自 V2。</li><li>R1 §2：从 V3-Base 开始 RL。</li><li>V4 §2.2：采用 mHC。</li><li>V4.1 §2.4.2：整合 Engram。</li></ul></div>
      <div class="side-card"><h3>边界</h3><p>没有画出的“关系”不等于不存在；只保留原文能直接支撑的边。</p></div>
    </aside>
  </div>

  <div class="section-heading"><div><p class="eyebrow">Tracks</p><h2>五条阅读线索</h2></div><p>同一篇论文可以同时出现在多条线索里，因为它在解决不止一个问题。</p></div>
  <div class="lane-list">{''.join(lane_html)}</div>

  <div class="section-heading" style="margin-top:38px"><div><p class="eyebrow">Edges</p><h2>关系与证据</h2></div><p>表格里的“证据”可以回到论文的对应章节核对。</p></div>
  <div style="overflow:auto"><table class="edge-table"><thead><tr><th>关系</th><th>类型</th><th>说明</th><th>依据</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>
</div>
'''
    return page_shell(
        "技术演进图谱",
        "DeepSeek 的技术继承、方法沿用与概念关联图谱：每条边都带原文依据。",
        body,
        root="",
        active="graph",
        page="graph",
    )


# ---------------------------------------------------------------------------
# PATHS
# ---------------------------------------------------------------------------
def build_paths_page() -> str:
    parts = []
    for path in PATHS:
        items = []
        for i, item in enumerate(path["items"], 1):
            p = PAPER_BY_SLUG.get(item["paper"])
            if not p:
                continue
            url = f'papers/{p["slug"]}.html'
            items.append(f'''<li class="path-item"><span class="n">{i:02d}</span>
  <span><a href="{url}">{esc(p["short"])}</a><span class="focus">{esc(item["focus"])}</span></span>
  <span class="hrs">{esc(item["hours"])}</span></li>''')
        checks = "".join(
            f'<li><label style="cursor:pointer"><input type="checkbox" data-route-check="{esc(path["id"])}-{i}" style="margin-right:7px;accent-color:var(--accent)"> {esc(c)}</label></li>'
            for i, c in enumerate(path.get("checks", []))
        )
        parts.append(f'''
<section class="path-section" id="{esc(path["id"])}">
  <div class="path-top"><span class="path-letter">{esc(path["tag"])}</span><h2>{esc(path["title"])}</h2><span class="duration">{esc(path["duration"])}</span></div>
  <p class="path-goal"><strong>目标：</strong>{esc(path["goal"])}<br><span class="muted small">适合：{esc(path["audience"])} · 预计 {esc(path["duration"])}</span><br><span class="muted small"><strong>前置：</strong>{esc(path.get("prereq", ""))}</span></p>
  <ol class="path-items">{''.join(items)}</ol>
  <h3 style="margin:17px 0 0;font-size:18px">掌握程度检查</h3>
  <ul class="path-checks">{checks}</ul>
</section>''')
    body = f'''
<header class="page-header">
  <div class="shell">
    <p class="eyebrow">Learning Paths · 学习路线</p>
    <h1>三条路线，三个目标</h1>
    <p class="lede">不要从“最新论文”开始，而是从你的目标开始。路线 A 建立直觉，路线 B 理解演进，路线 C 面向工程实现。勾选清单会保存在此浏览器。</p>
  </div>
</header>
<div class="shell"><div class="path-list">{''.join(parts)}</div></div>
'''
    return page_shell(
        "学习路线",
        "三条 DeepSeek 论文学习路线：快速理解核心原理、系统掌握技术演进、从软件工程师视角看底层实现。",
        body,
        root="",
        active="paths",
        page="paths",
    )


# ---------------------------------------------------------------------------
# LAB
# ---------------------------------------------------------------------------
def build_lab_page() -> str:
    body = f'''
<header class="page-header">
  <div class="shell">
    <p class="eyebrow">Lab · 交互实验室</p>
    <h1>把 KV cache 算给你看</h1>
    <p class="lede">改层数、头数、序列长度、压缩维度，实时比较 MHA / GQA / MQA / MLA 的 KV cache。数字是理论元素数，不含激活与框架开销——它帮你建立量级感，不替代 benchmark。</p>
  </div>
</header>
<div class="shell lab-grid">
  <section class="lab-panel">
    <h2>KV cache 估算器</h2>
    <p>默认值是 DeepSeek-V2 的主模型配置（60 层、128 头、每头 128 维、d_c=512、d_rope=64）。</p>
    <div class="lab-form">
      <label>方案 <select id="labScheme"><option value="mla" selected>MLA</option><option value="gqa">GQA</option><option value="mqa">MQA</option><option value="mha">MHA</option></select></label>
      <label>层数 l <input id="labLayers" type="number" value="60" min="1" max="300" step="1"></label>
      <label>query 头数 n_h <input id="labHeads" type="number" value="128" min="1" max="512" step="1"></label>
      <label>每头维度 d_h <input id="labHeadDim" type="number" value="128" min="1" max="1024" step="1"></label>
      <label>GQA 组数 n_g <input id="labGroups" type="number" value="8" min="1" max="512" step="1"></label>
      <label>MLA 压缩维度 d_c <input id="labDC" type="number" value="512" min="1" max="16384" step="1"></label>
      <label>MLA RoPE 维度 d_h^R <input id="labDRope" type="number" value="64" min="0" max="1024" step="1"></label>
      <label>序列长度 L <input id="labSeq" type="number" value="131072" min="1" max="4194304" step="1"></label>
      <label>batch <input id="labBatch" type="number" value="1" min="1" max="4096" step="1"></label>
      <label>每元素字节 <select id="labBytes"><option value="2" selected>BF16 / 2 B</option><option value="1">FP8 / 1 B</option><option value="4">FP32 / 4 B</option></select></label>
    </div>
    <div class="lab-result">
      <p>当前方案：<strong id="labSchemeName">MLA</strong></p>
      <div class="big"><span id="labGB">9.06</span><small> GB</small></div>
      <p id="labElements">34,560 个元素 / token · × 131072 tokens</p>
      <div class="bar-out"><i id="labBar" style="width:20%"></i></div>
      <table class="lab-table" aria-label="四种方案对比">
        <thead><tr><th>方案</th><th>每层每 token</th><th>总大小</th><th>相对 MHA</th></tr></thead>
        <tbody id="labTableBody"></tbody>
      </table>
    </div>
    <p class="lab-caveat" style="margin-top:18px">只算 KV cache 的理论元素数：答案 = 每层每 token 元素数 × 层数 × 序列长度 × batch × 每元素字节数。不含激活、临时缓冲、内存对齐与框架开销。论文的 “−93.3%” 是相对 DeepSeek 67B，不是这个计算器的基准。</p>
  </section>
  <aside>
    <div class="lab-panel" style="margin-bottom:16px">
      <h2>看什么</h2>
      <p>把序列长度从 4K 改到 128K：KV cache 按长度线性增长。把方案从 MHA 改成 MLA：每层每 token 从 32768 变成 576 个元素。</p>
      <p><a class="text-link" href="formulas.html#kv-cache">读公式推导 →</a></p>
      <p><a class="text-link" href="read/deepseek-v2.html?view=l4">在 L4 里跑 Python →</a></p>
      <p><a class="text-link" href="read/deepseek-v2.html?view=bilingual#v2-s2-ss1-sss4">回到论文 Table 1 →</a></p>
    </div>
    <div class="lab-panel">
      <h2>这个页面的边界</h2>
      <p>这是 Sprint 1 的首个实验：把 DeepSeek-V2 的 KV cache 公式变成可点的数字。完整的 Attention 演示、MoE 路由、MLA 压缩动画在 Sprint 3 继续。</p>
      <p>所有计算都在你的浏览器里完成，不调用外部 API。</p>
    </div>
  </aside>
</div>
'''
    return page_shell(
        "交互实验室",
        "在浏览器里实时计算 DeepSeek-V2 的 MHA、GQA、MQA、MLA 的 KV cache 大小。",
        body,
        root="",
        active="lab",
        page="lab",
        extra_scripts='<script defer src="assets/lab.js"></script>',
    )


# ---------------------------------------------------------------------------
# ME
# ---------------------------------------------------------------------------
def build_me_page() -> str:
    body = f'''
<header class="page-header">
  <div class="shell">
    <p class="eyebrow">Personal Learning Centre · 我的学习</p>
    <h1>你的学习，只存在本地</h1>
    <p class="lede">阅读进度、收藏段落、读书笔记、术语掌握都保存在这个浏览器的 localStorage 里。这里可以导出 JSON 作为备份，也可以导出 Markdown 笔记放进 Obsidian。</p>
  </div>
</header>
<div class="shell" style="padding-bottom:60px">
  <div class="me-grid">
    <div class="me-stat"><span class="big" data-me-stat="started">0</span><span>已开始阅读的论文</span></div>
    <div class="me-stat"><span class="big" data-me-stat="read">0</span><span>已标记读完的章节</span></div>
    <div class="me-stat"><span class="big" data-me-stat="favorites">0</span><span>收藏的重点段落</span></div>
    <div class="me-stat"><span class="big" data-me-stat="notes">0</span><span>写过笔记的论文</span></div>
    <div class="me-stat"><span class="big" data-me-stat="mastered">0</span><span>已掌握的术语</span></div>
    <div class="me-stat"><span class="big">{len(PAPERS)}</span><span>论文库总篇数（元数据）</span></div>
  </div>
  <section class="me-section"><h2>阅读进度</h2><div id="meProgress"></div></section>
  <section class="me-section"><h2>收藏段落</h2><div id="meFavorites"></div></section>
  <section class="me-section"><h2>我的笔记</h2><div id="meNotes"></div></section>
  <section class="me-section"><h2>术语掌握</h2><div id="meTerms"></div></section>
  <section class="me-section">
    <h2>数据与导出</h2>
    <p class="muted">你的数据不会上传到任何服务器。导出的 JSON 可再导入；Markdown 可放入 Obsidian。</p>
    <div class="data-actions">
      <button class="btn quiet" id="exportJson" type="button">导出进度 JSON</button>
      <button class="btn quiet" id="exportMarkdown" type="button">导出 Markdown 笔记</button>
      <button class="btn quiet" id="importJson" type="button">导入 JSON</button>
      <input type="file" id="importFile" accept="application/json,.json">
      <button class="btn quiet" id="resetState" type="button">清空全部记录</button>
    </div>
  </section>
</div>
'''
    return page_shell(
        "我的学习",
        "DeepSeek Papers 的个人学习中心：本地阅读进度、收藏、笔记与导出。",
        body,
        root="",
        active="me",
        page="me",
    )


# ---------------------------------------------------------------------------
# ABOUT
# ---------------------------------------------------------------------------
def build_about_page() -> str:
    body = f'''
<header class="page-header">
  <div class="shell">
    <p class="eyebrow">About · 关于本项目</p>
    <h1>DeepSeek Papers 是什么</h1>
    <p class="lede">一个开源的、静态的 DeepSeek 论文研读项目。它想帮工程师把“我听说过 MLA”变成“我能画出它、算出来、说出它省了什么”。</p>
  </div>
</header>
<div class="shell shell-narrow" style="padding-bottom:64px">
  <div class="prose">
    <h2>当前状态：Sprint 1 完成</h2>
    <ul>
      <li><strong>已打通完整阅读闭环的首篇样板：DeepSeek-V2</strong>——L1 5 分钟速读、L2 30 分钟理解、L3 逐节精读、L4 工程复现、22 段中英双语对照、5 个公式解读、6 道自测、阅读进度 / 收藏 / 笔记。</li>
      <li><strong>论文库：</strong>{len(PAPERS)} 篇 DeepSeek 相关论文的元数据（含指定八篇及后续重要成果），支持搜索、方向筛选、难度筛选与排序。</li>
      <li><strong>术语词典：</strong>{len(GLOSSARY)} 个术语；阅读时自动标注，悬停/点击显示解释卡，可跳转完整术语页并标记“在学 / 已掌握 / 要复习”。</li>
      <li><strong>学习工具：</strong>三条学习路线、{len(GRAPH['nodes'])} 节点 / {len(GRAPH['edges'])} 条带证据的技术图谱、KV cache 计算实验室、学习中心与 JSON / Markdown 导出。</li>
      <li><strong>其他经典论文：</strong>已核实元数据与链接，但分层解读与双语对照尚未建设——页面会明确标“解读待建”，不会冒充已完成。</li>
    </ul>
    <h2>内容边界</h2>
    <p>“原文”永远指 arXiv 官方论文；“译文”是 AI 辅助的精选段落翻译；“解读 / 旁批 / 速读”是 AI 辅助的阅读材料。三者在本项目中用不同标签区分。引用、考试或研究请回到原文核对。</p>
    <p>我们不做“完整原文重新公开分发”。批量下载脚本只用于你的本地阅读；默认公开构建不包含 PDF。请遵守每篇论文在 arXiv 上的许可；如要公开再分发译文，请先确认作者许可。</p>
    <h2>技术选择</h2>
    <p>纯静态输出：Python 3 + Markdown 内容 → HTML/CSS/原生 JavaScript；公式用本地 KaTeX，所有阅读状态留在 localStorage；无后端、无数据库、不调用大模型 API。默认子路径相对链接，适合 GitHub Pages。</p>
    <h2>致谢与来源</h2>
    <p>论文版权归 DeepSeek-AI 及各作者。元数据来自 arXiv、Nature 与 DeepSeek 官方仓库。这是一个独立学习项目，不代表 DeepSeek 官方。</p>
    <h2>继续迭代</h2>
    <p>Sprint 2 将按论文补全 L1–L4 与双语对照；Sprint 3 将扩展 Attention / MoE / GRPO 交互实验；Sprint 4 将完善自动内容流水线与社区审核流程。详见项目仓库的 <code>docs/ROADMAP.md</code>。</p>
  </div>
</div>
'''
    return page_shell(
        "关于",
        "关于 DeepSeek Papers 项目：当前状态、内容边界、技术选择与版权说明。",
        body,
        root="",
        active="",
        page="about",
    )


# ---------------------------------------------------------------------------
# 404
# ---------------------------------------------------------------------------
def build_404() -> str:
    body = '''
<header class="page-header">
  <div class="shell">
    <p class="eyebrow">404</p>
    <h1>这一页还没有。</h1>
    <p class="lede">可能是链接写错了，或者这篇解读还在路上。先回到论文库或首篇样板 DeepSeek-V2。</p>
    <div class="hero-actions"><a class="btn primary" href="index.html">回到首页</a><a class="btn quiet" href="read/deepseek-v2.html">DeepSeek-V2 精读</a></div>
  </div>
</header>
'''
    return page_shell("找不到页面", "404", body, root="", active="", page="404")


# ---------------------------------------------------------------------------
# ASSET HELPERS
# ---------------------------------------------------------------------------
def write_data_js(out: Path) -> None:
    minimal_terms = [
        {k: t.get(k) for k in ("slug", "en", "full", "zh", "aliases", "one", "analogy")}
        for t in GLOSSARY
    ]
    data = {
        "terms": minimal_terms,
        "papers": {p["slug"]: p for p in PAPERS},
        "paraIndex": PARA_INDEX,
    }
    js = "/* Generated by scripts/build_site.py — do not edit by hand. */\n"
    js += "window.DS_TERMS = " + json.dumps(minimal_terms, ensure_ascii=False) + ";\n"
    js += "window.DS_PAPERS = " + json.dumps(data["papers"], ensure_ascii=False) + ";\n"
    js += "window.DS_PARA_INDEX = " + json.dumps(PARA_INDEX, ensure_ascii=False) + ";\n"
    js += f"window.DS_SAMPLE_SECTION_COUNT = {READER_SECTION_COUNT};\n"
    (out / "assets" / "data.js").write_text(js, encoding="utf-8")


def write_favicon(out: Path) -> None:
    svg = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="#0e6b5b"/><path d="M20 19h9.5c10.8 0 17.2 4.4 17.2 13.1C46.7 40 40 44 30.5 44H20zm9 7v11h1.4c5.6 0 8.3-1.7 8.3-5.6 0-3.8-2.7-5.4-8.3-5.4z" fill="#fffdf8"/><circle cx="48" cy="20" r="4" fill="#f2b27f"/></svg>'''
    (out / "assets" / "favicon.svg").write_text(svg, encoding="utf-8")


def copy_static(out: Path, public: bool) -> None:
    assets = out / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    for name in ("styles.css", "app.js", "reader.js", "lab.js"):
        src = SITE / "assets" / name
        if src.exists():
            shutil.copy2(src, assets / name)
    vendor = SITE / "assets" / "vendor"
    if vendor.exists():
        shutil.copytree(vendor, assets / "vendor", dirs_exist_ok=True)
    write_data_js(out)
    write_favicon(out)
    # Public short video (original, no paper PDFs): included in both local and public builds.
    videodir = ROOT / "public" / "video"
    if videodir.exists():
        shutil.copytree(videodir, out / "video", dirs_exist_ok=True)
    # Local-only PDFs: included in local preview if present; skipped for public builds.
    if not public:
        pdfdir = ROOT / "public" / "pdfs"
        if pdfdir.exists():
            (out / "pdfs").mkdir(parents=True, exist_ok=True)
            for pdf in pdfdir.glob("*.pdf"):
                shutil.copy2(pdf, out / "pdfs" / pdf.name)


def write_page(path: Path, html_text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(html_text)


def build(out: Path, public: bool = False) -> None:
    if validate_content is not None and load_content is not None:
        content = load_content()
        errors = validate_content(content)
        if errors:
            raise SystemExit("Content validation failed:\n - " + "\n - ".join(errors))
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    copy_static(out, public)

    write_page(out / "index.html", build_home())
    write_page(out / "glossary.html", build_glossary_index())
    write_page(out / "graph.html", build_graph_page())
    write_page(out / "paths.html", build_paths_page())
    write_page(out / "lab.html", build_lab_page())
    write_page(out / "me.html", build_me_page())
    write_page(out / "formulas.html", build_formula_page())
    write_page(out / "about.html", build_about_page())
    write_page(out / "404.html", build_404())
    write_page(out / "read" / "deepseek-v2.html", build_reader())

    for p in PAPERS:
        has_local_pdf = (not public) and (ROOT / "public" / "pdfs" / f'{p["slug"]}.pdf').exists()
        write_page(out / "papers" / f'{p["slug"]}.html', build_paper_detail(p, local_pdf=has_local_pdf))
    for t in GLOSSARY:
        write_page(out / "glossary" / f'{t["slug"]}.html', build_term_page(t))

    (out / ".nojekyll").write_text("", encoding="utf-8")
    (out / "robots.txt").write_text("User-agent: *\nAllow: /\n", encoding="utf-8")
    print(f"Built {len(list(out.rglob('*.html')))} HTML pages into {out}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--public", action="store_true", help="omit local-only PDFs (for GitHub Pages)")
    args = parser.parse_args()
    build(Path(args.out).resolve(), public=args.public)


if __name__ == "__main__":
    main()
