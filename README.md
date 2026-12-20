# DeepSeek Papers · DeepSeek 论文研读室

> 一个给工程师的中文论文精读平台：先用人话建立直觉，再用双语原文、架构图、公式推导和可运行实验把机制想清楚。
>
> **当前交付：Sprint 0 + Sprint 1** · 首篇完整样板：**DeepSeek-V2** · 静态站点 · 无后端 · 无模型 API。

**在线访问：<https://lingodan.github.io/deepseek-learning/>**  ·  [GitHub 仓库](https://github.com/lingodan/deepseek-learning)

本地预览（开发服务器已在本会话启动）：<http://127.0.0.1:4321/>

## 立即运行

```bash
cd deepseek-papers

# Python 依赖只有 Markdown 解析；本地 .cache/pydeps 已装好
# 新机器: python3 -m pip install --target .cache/pydeps -r requirements.txt

python3 scripts/validate_content.py   # 内容校验
python3 scripts/build_site.py         # 生成 dist/
python3 -m http.server 4321 --bind 127.0.0.1 --directory dist
# → http://127.0.0.1:4321/
```

也可以 `npm run validate`、`npm run build`、`npm run serve`、`npm test`。

- **GitHub Pages**：推送到 `main` 后，`.github/workflows/pages.yml` 会自动 `validate → build --public → 发布 dist 到 gh-pages`，Pages 从 `gh-pages` 分支构建。已经上线：<https://lingodan.github.io/deepseek-learning/>。由于全站使用相对链接，不需要配置 `base`。
- **PDF 原文**：`python3 scripts/download_papers.py --all` 下载到 `public/pdfs/`，仅供本地阅读；默认公开构建不包含 PDF。详见 [docs/COPYRIGHT.md](docs/COPYRIGHT.md)。

## Sprint 0 + 1 实际完成了什么

### 已完成的用户功能

- **论文首页**：25 篇论文元数据、搜索（标题 / 中文名 / 标签 / 贡献）、按方向 / 难度筛选、按时间 / 难度排序、技术演进时间线、学习路线入口、术语 / 图谱 / 实验室入口、最近阅读与本地进度。
- **论文详情页**：元数据（作者、日期、arXiv、版本、分类、难度、预计阅读时间、官方代码），核心贡献，前置知识 / 前置论文 / 后续论文，原文 / PDF / 代码链接。
- **DeepSeek-V2 精读工作台（完整样板）**：
  - **L1 · 5 分钟速读**：通俗解释问题、方案、结果和常见误解；
  - **L2 · 30 分钟理解**：背景、KV cache、MLA、DeepSeekMoE、预训练、RL、局限；
  - **L3 · 逐节精读**：按论文 §1–§5 的“这一节做什么 / 为什么这样设计 / 容易误解”；
  - **L4 · 工程复现**：KV cache 公式、阵列维度、数字代入、Python 小实验；
  - **中英双语对照**：22 段主文精选段落，英文原文 / 中文译文 / 解读旁批，按段对齐；桌面左右、移动上下；段落定位 `#id`、收藏；
  - **自测**：6 道题，答案可展开；
  - **阅读控制**：字号、阅读宽度、深色模式、章节已读、进度条、笔记、推荐继续；
  - **公式解读**：5 个公式（Attention、KV cache、MLA 压缩、解耦 RoPE、专家均衡损失），含符号、维度、分步推导、数字例、Python；
  - **术语自动标注**：在解读 / 双语 / 公式中自动识别术语（全页最多 3 次/词），点击弹解释卡，可跳完整术语页；
  - **学习数据**：localStorage 保存进度、收藏、笔记、术语掌握；支持导出 / 导入 JSON 和导出 Markdown。
- **术语词典**：39 个术语；每个有英文全称、中文名、一句话、类比、定义、原理、数学表达、工程示例、相关概念、出现论文；支持搜索与“在学 / 已掌握 / 要复习”。
- **技术图谱**：25 个节点 / 25 条带原文依据的关系边 + 5 条阅读线索 + 关系证据表；区分继承 / 演进 / 方法沿用 / 概念关联等类型。
- **学习路线**：3 条路线（快速原理 / 技术演进 / 工程师实现），带顺序、前置、耗时、推荐部分、掌握程度检查（勾选状态本地保存）。
- **交互实验室**：KV cache 估算器，实时比较 MHA / GQA / MQA / MLA，可改层数、头数、序列长度、压缩维度、精度、batch。
- **75 秒竖屏短视频（声纹克隆版）**：DeepSeek-V2 §2.1.2「低秩键值联合压缩」——1080×1920、基于用户录音的 F5-TTS 声纹克隆配音（明亮 EQ）、OpenMono Nerd + Noto Sans SC 动态图形与字幕；用「开卷考试」类比讲清 KV cache → MLA。文件在 `video/`，页面入口在精读工作台顶部。在线：<https://lingodan.github.io/deepseek-learning/video/deepseek-v2-mla-75s.mp4>。
- **其他**：深色 / 浅色主题、KaTeX 本地公式渲染、移动端布局、404、关于页、README、文档、测试、GitHub Actions。

### 当前边界（不冒充已完成）

- **只有 DeepSeek-V2 做了 L1–L4 + 双语 + 公式 + 自测**。其余 24 篇只有已核实元数据与摘要，详情页明确显示“解读待建”。
- **双语是精选 22 段**，不是全文翻译；附录与作者列表未译。
- **译文与解读是 AI 辅助内容，尚待独立人工审校**；原文 / 译文 / AI 解读在页面上有清楚标签。引用与考试请回到 arXiv 原文。
- 自动论文流水线目前只实现“arXiv 元数据 → 草稿 JSON → 下载 PDF → 人工审校 → 校验 / 构建”的一段；**没有**自动整篇翻译或自动生成可信 L3。写入前必须通过 `validate_content.py`。
- 交互实验室目前只有 KV cache 计算器（Sprint 3 再做 Attention / MoE / MLA 动画）。
- 图谱是带证据的线路 + 关系表，不是可拖拽的力导向图；搜索是客户端子串搜索，没有 Pagefind 全文索引。
- 无独立人工审核记录、无 CI 浏览器 E2E（本次本地用 headless Chrome 跑了交互烟测）。

## 目录结构

```text
deepseek-papers/
├── README.md
├── package.json                 # npm run build / test / serve 等便捷入口
├── requirements.txt
├── content/                     # 内容与展示逻辑分离
│   ├── papers.json              # 25 篇论文元数据
│   ├── categories.json
│   ├── glossary.json            # 39 个术语
│   ├── formulas.json            # 5 个公式解读
│   ├── graph.json               # 节点 + 带证据的关系边
│   ├── paths.json               # 3 条学习路线
│   └── deepseek-v2/
│       ├── l1.md l2.md l3.md l4.md
│       ├── reader.json          # 18 节 / 22 段双语 + 旁批
│       ├── quiz.json
│       └── translations.json    # 译文校对输入（与 reader 对齐）
├── scripts/
│   ├── build_site.py            # 生成 74 个静态 HTML 页面
│   ├── validate_content.py      # 内容 schema / 引用 / 数学分隔符校验
│   ├── download_papers.py       # 批量下载本地 PDF + manifest（SHA-256）
│   ├── ingest_arxiv.py          # arXiv ID/URL → 元数据草稿 → 可选 PDF
│   └── lab_kv_cache.py          # L4 可运行 KV cache 计算
├── site/assets/                 # CSS + 原生 JS（app / reader / lab）+ 本地 KaTeX
├── public/pdfs/                 # 本地 PDF（.gitignore，不进入公开构建）
├── docs/                        # PRD、架构、数据模型、内容审核、版权、路线图
├── tests/                       # unittest：内容、站点构建、链接、管线、计算器
├── .github/workflows/pages.yml
└── dist/                        # 生成物（.gitignore）
```

## 内容入口

1. **第一次来**：<http://127.0.0.1:4321/read/deepseek-v2.html?view=l1> — 先看 5 分钟速读。
2. **想系统看**：首页 → 学习路线 → 路线 A。
3. **想查词**：任意阅读页点击带下划线的术语 → 解释卡 → 完整术语页。
4. **想验证**：L4 / 实验室 / 公式页；或运行 `python3 scripts/lab_kv_cache.py`。
5. **想记笔记**：阅读页底部；学习中心导出自带格式的 Markdown。

## 文档导航

- [docs/PRD.md](docs/PRD.md) — 产品需求与用户画像
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — 技术架构与数据流
- [docs/DATA_MODEL.md](docs/DATA_MODEL.md) — 内容与本地状态的数据模型
- [docs/CONTENT_GUIDE.md](docs/CONTENT_GUIDE.md) — 新增论文 / 翻译 / 审核操作说明
- [docs/REVIEW_GUIDE.md](docs/REVIEW_GUIDE.md) — 内容审核规范
- [docs/COPYRIGHT.md](docs/COPYRIGHT.md) — 版权与许可
- [docs/ROADMAP.md](docs/ROADMAP.md) — Sprint 2–4 迭代计划
- [docs/SPRINT_1_REPORT.md](docs/SPRINT_1_REPORT.md) — 本次交付与验收记录

## 许可证

代码与站点构建：MIT（见 [LICENSE](LICENSE)）；本项目原创解读文字：CC BY-NC-SA 4.0，详见 [docs/COPYRIGHT.md](docs/COPYRIGHT.md)。论文原文、英文摘录与译文的权利归原作者，本项目按研究与评论用途引用节选。
