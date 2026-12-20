# 技术架构

## 1. 技术选型与理由

| 层 | 选择 | 理由 |
|---|---|---|
| 内容 | JSON + Markdown（`content/`） | 双语段落与术语需要结构化、可校验；解读用 Markdown 好写、好审 |
| 构建 | Python 3 + `markdown`（唯一运行依赖） | 确定性、零前端打包、没有供应链负担。74 页 < 1 秒生成 |
| 页面 | 语义 HTML + CSS variables | 静态、可打印、GitHub Pages 直接部署；不需要客户端 hydration |
| 交互 | 原生 ES5+ JavaScript（`app.js` / `reader.js` / `lab.js`） | 小团队可读，无框架；页面用 data 属性声明行为 |
| 数学 | 本地 KaTeX（`site/assets/vendor/katex`） | 公式清晰且不依赖 CDN；公式源码留在 Markdown / JSON |
| 状态 | `localStorage['deeppapers:v1']` | 无后端，符合本地笔记 / Obsidian 导出需求 |
| 部署 | GitHub Actions → `gh-pages` 分支 | 构建前 validate，`--public` 跳过本地 PDF；Pages 从 `gh-pages` 构建 |

**为什么不用 Astro/React**：本项目的内容是高度结构化的“段落对齐 + 中文长文”，不是需要 hydration 的复杂应用；静态模板 + 少量原生 JS 更轻、更可审查。若 Sprint 3 的可视化需要，可在同一内容协议上引入 React island，不影响数据层。

## 2. 数据流

```text
arXiv 官方页面 / API ──(人工 / ingest_arxiv.py)──┐
DeepSeek 官方新闻、GitHub（人工核实）──────────┼──> content/*.json + *.md
原文 PDF（可选，download_papers.py）──────────┘              │
                                                              ▼
                                          scripts/validate_content.py
                                                              │  (0 errors)
                                                              ▼
                                          scripts/build_site.py
                                                              │
                                          ┌───────────────────┼───────────────────┐
                                          ▼                   ▼                   ▼
                                     dist/index.html     dist/papers/*.html   dist/read/*.html
                                          │                   │                   │
                                          └── 相对链接 + assets/{styles.css, app.js, reader.js, data.js}
                                                                                   │
                                                      localStorage: 进度/收藏/笔记/术语/路线
```

- **内容与展示逻辑分离**：`content/` 是唯一数据源，模板在 `scripts/build_site.py`，浏览器只读取生成的数据文件 `assets/data.js` 和 DOM 上的 `data-*`。
- **无网络构建之外大模型调用**：构建不调用任何模型 API；AI 内容是在开发阶段经审阅后写入的内容文件。
- **无后端**：所有动态行为在浏览器内完成。

## 3. 页面与入口

| 路由 | 生成函数（`build_site.py`） | 说明 |
|---|---|---|
| `/index.html` | `build_home` | 首页、筛选、时间线、继续阅读 |
| `/papers/<slug>.html` | `build_paper_detail` | 25 篇元数据 / 详情 |
| `/read/deepseek-v2.html` | `build_reader` | L1–L4 + 双语 + 自测 |
| `/glossary.html` | `build_glossary_index` | 术语索引 |
| `/glossary/<slug>.html` | `build_term_page` | 39 个术语完整卡 |
| `/formulas.html` | `build_formula_page` | 5 个公式解读 |
| `/graph.html` | `build_graph_page` | 线索、关系、证据表 |
| `/paths.html` | `build_paths_page` | 三条路线 + 自测清单 |
| `/lab.html` | `build_lab_page` | KV cache 计算器 |
| `/me.html` | `build_me_page` | 学习中心 / 导入导出 |
| `/about.html`、`/404.html` | `build_about_page`、`build_404` | 状态与边界 |

所有路由都用**相对链接**（`../assets/...`），所以被放在任意子路径（例如 `https://<user>.github.io/deepseek-papers/`）都能工作，不需要 `base` 配置。`dist/.nojekyll` 防止 GitHub 忽略下划线开头的资源。

## 4. 浏览器脚本

### `app.js`（所有页面）
- `loadState` / `normalize` / `saveState`：单一 localStorage 状态（见 DATA_MODEL）。
- 主题：首屏防闪内联脚本 + 按钮切换；写 `documentElement.dataset.theme`。
- 设置：字号 / 阅读宽度写入 CSS 变量 `--reader-font`、`--reader-width`。
- 术语自动标注：读取 `window.DS_TERMS`；按 alias 长度倒序构建正则（拉丁词加边界；跳过链接 / 代码 / 标题 / KaTeX）；每词每页最多 3 次；点击弹 popover，链接完整术语页。
- 首页过滤 / 排序：纯 DOM 操作，无依赖；按 dataset 判断。
- 学习中心：统计、最近阅读、收藏、笔记、术语掌握、JSON 导入导出、Markdown 导出。
- 路线勾选：存 `state.routes`。

### `reader.js`（仅 `/read/deepseek-v2.html`）
- 6 个 view 的切换（`l1/l2/l3/l4/bilingual/quiz`），`aria-selected` 同步，`?view=` 初始状态。
- 视图内锚点跳转（例如 L3 的“回到双语”→ `#bilingual` / `#v2-...`）/ `hashchange`。
- 已读章节数组、进度条、TOC 标记。
- 收藏段落（`aria-pressed` + `.is-fav`）。
- 笔记 debounce 保存；自测完成标记。
- 字号 +/-（15–24）、宽度 narrow/medium/wide（CSS var 660/760/930）。
- 滚动位置 debounce 保存，首页“继续阅读”带 `restore=1` 回到上次位置。
- `initialiseView`：URL `?view` / `localStorage.lastView` / hash 的优先级：hash → query → lastView。

### `lab.js`（仅 `/lab.html`）
- 读取 10 个输入值 → 每层每 token 元素数 → 乘以 $l · L · batch · bytes$ → 与 MHA 对比；同步渲染表、条、元素数。
- 公式与 `scripts/lab_kv_cache.py` 相同；页面标注“理论值，不含激活、allocator、碎片”。

## 5. 内容验证与构建守卫

`scripts/validate_content.py` 是 CI 的 gate：

- 25 篇：唯一 slug，必有字段，日期/arXiv ID 格式，分类、状态、相关论文、先修术语存在；
- 必含指定 8 篇 + 后续重要论文；
- 39 个术语：必填字段、相关词 / 论文引用存在；
- reader：section / paragraph ID 唯一；en / zh / note 非空；每个 `$` 数量为偶；
- 5 个公式：必填字段、symbols、derivation≥3、numeric、code；
- graph：边端点在节点中、类型合法、label+evidence 非空；
- paths / quiz / 术语先修引用。

`tests/test_site.py` 另做：构建 74 页成功、内部链接全部解析、公开构建不含 PDF、home 25 张卡、reader 6 个 view / 22 段、中文与原文标签分开、占位符不残留。

## 6. 本地存储 schema

`localStorage['deeppapers:v1']`：

```json
{
  "version": 1,
  "theme": "dark",
  "settings": {"fontSize": 18, "width": "medium"},
  "papers": {
    "deepseek-v2": {
      "sections": ["v2-abstract", "v2-s1"],
      "favorites": ["v2-abstract-p1"],
      "note": "我的笔记",
      "quizDone": false,
      "lastViewed": 1766200000000,
      "lastView": "bilingual",
      "lastScroll": 1200
    }
  },
  "terms": {"mla": "mastered", "kv-cache": "learning"},
  "routes": {"route-a-0": true}
}
```

- 无账号、无上传；更换浏览器不会同步——需要导出 / 导入 JSON。
- import 时用 `normalize` 规整（限制 fontSize 15–24、width 枚举、数组去重）；`reset` 需 `confirm`。

## 7. 构建与部署

1. `validate_content.py` 失败则 build 立即退出。
2. `build_site.py` 总是删除并重建输出目录，避免陈旧页面。
3. `--public` 完全不复制 `public/pdfs`；本地预览构建则可包含。
4. `site/assets/vendor/katex` 随仓库提交（MIT），不需要运行时 CDN。
5. GitHub Actions：`checkout → setup-python 3.12 → pip install -r requirements.txt → validate → build --public → peaceiris/actions-gh-pages@v4 发布 dist 到 gh-pages`，Pages 从 `gh-pages` 分支构建。在线地址：<https://lingodan.github.io/deepseek-learning/>。

## 8. 可访问性与适配

- 语义 `<header> / <nav> / <main> / <footer> / <article>`、skip link、`aria-label`、`aria-selected`、`aria-pressed`。
- 响应式：`@media (max-width: 1000px/720px)`；双语段落在 <720px 时上下排列。
- `prefers-color-scheme` 作为默认；手动切换后写入 state；`color-scheme` 适配表单控件。
- `prefers-reduced-motion` 关闭平滑滚动 / 过渡。
- 公式 KaTeX 保留屏幕阅读器 MathML（KaTeX 输出）；代码块可横向滚动。
- 打印样式隐藏导航 / 控件 / 侧栏；由于 view 默认 display:none，打印只保留内容（目前会打印所有 view，如不需要请浏览器选择打印区域）。

## 9. 已知技术债务

- 内容不能模板化自动生成 L1–L4；`ingest_arxiv.py` 只到元数据 / PDF 草稿。
- 没有服务端搜索索引 / Pagefind；仅快速客户端子串搜索。
- 图谱 SVG 为手工坐标的示意，不适合大图自动布局；未做缩放/拖拽。
- 英文段落来自 arXiv HTML 的文本抽取（MathML→LaTeX 的 `$...$`），个别公式的相邻空格可能不完美。
- 还没有将“已审校”状态写进内容的结构化字段；当前窗口/页面一致标“AI 译文 / AI 解读”。
