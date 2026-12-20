# 数据模型

所有内容都在 `content/`，与模板 / 浏览器逻辑解耦。JSON 在 `validate_content.py` 中受校验；未知字段允许保留，便于演进。

## 1. `papers.json`（数组，25 条）

| 字段 | 类型 | 说明 |
|---|---|---|
| `slug` | string | 稳定 URL 名，如 `deepseek-v2`；跨文件引用用它 |
| `short` / `title` / `zh` | string | 短名 / 英文全名 / 中文名 |
| `date` | ISO date | 首次公开日期；用于时间线与排序 |
| `authors` | string | 第一作者等（含缩写） |
| `arxiv` | string | 如 `2405.04434` |
| `absUrl` / `pdfUrl` | URL | 官方 arXiv 入口 |
| `codeUrl` | URL \| null | 官方 GitHub 仓库 |
| `cats` | string[] | 对应 categories.json 的 slug |
| `difficulty` | 1–5 | 入门 / 轻量 / 进阶 / 硬核 / 专家 |
| `minutes` | int | 预计**通读**分钟（不是 L1 用时） |
| `prereq` | string[] | 前置术语 slug（必须存在于 glossary） |
| `prior` / `next` | string[] | 前置 / 后续论文 slug（不要臆测：无证据则空） |
| `tags` | string[] | 搜索 / 展示标签 |
| `one` | string | 一句话摘要（AI 辅助） |
| `contrib` | string | 核心贡献（AI 辅助） |
| `versionNote` | string | 版本 / 日期 |
| `status` | string | `sample`（Sprint1 完整样板）或 `metadata`（仅元数据） |

> `status == sample` 必须且只能有一篇（当前 `deepseek-v2`）。其它论文不得标 complete。

## 2. `deepseek-v2/reader.json`

```json
{
  "paperSlug": "deepseek-v2",
  "titleEn": "DeepSeek-V2",
  "scopeNote": "本页是主文精选双语段落（22 段）…",
  "sourceVersion": "arXiv:2405.04434v5",
  "sections": [
    {
      "id": "v2-s2-ss1-sss2",
      "titleEn": "2.1.2 Low-Rank Key-Value Joint Compression",
      "titleZh": "2.1.2 键值联合低秩压缩",
      "level": 4,
      "paragraphs": [
        {"id": "v2-s2-ss1-sss2-p1", "en": "...", "zh": "...", "note": "..."}
      ]
    }
  ]
}
```

- **section ID**：`v2-` + 原论文章节 ID 的小写（`S2.SS1.SSS2` → `v2-s2-ss1-sss2`）。用于 TOC、已读进度、在 reader 中的 anchor。
- **paragraph ID**：`<section-id>-p<序号>`，稳定；用于 `#` 定位与收藏。
- `en`：原文抽出的英文段落，数学公式用 `$...$` LaTeX；**不是全文**。
- `zh`：AI 辅助翻译，与 en 段落一一对应；保留术语首次缩写。
- `note`：AI 解读旁批，与翻译分开显示。
- 22 段，18 个 section（摘要 + 17 个正文节）。附录、作者、完整附录没有翻译。

原始提取中间文件 `source.json` / `selected_source.json` 保存在 `.local/`（gitignore，非公开）。

## 3. `deepseek-v2/quiz.json`

`[{ "q": "问题", "a": "参考答案" }]`，当前 6 题。UI `details` 折叠答案；勾选“我已完成自测”写 `papers['deepseek-v2'].quizDone`。

## 4. `glossary.json`（39 条）

| 字段 | 说明 |
|---|---|
| `slug` | URL；如 `mla` |
| `en` / `full` / `zh` | 术语、英文全称、中文 |
| `aliases` | 自动标注用别名（大小写不敏感，最长匹配优先） |
| `one` | 一句话解释 |
| `analogy` | 通俗类比（含局限） |
| `definition` | 专业定义 |
| `how` | 工作原理 |
| `math` | 数学表达（`$...$`；KaTeX 渲染） |
| `example` | 具体例子 |
| `related` | 相关术语 slug（必须存在） |
| `papers` | 出现在哪些论文 slug |

## 5. `formulas.json`（5 条）

`id`, `tag`, `title`, `paper`, `paperSection`, `tex`（无 `$` 定界符）, `purpose`,
`symbols:[{sym,meaning,shape}]`, `prereq:string[]`, `derivation:string[]`(≥3), `numeric`,
`code`（真实可运行的 Python 字符串）, `intuition`, `caveat`, `related:string[]`。

## 6. `paths.json`（3 条）

`id`, `tag`, `title`, `audience`, `duration`, `goal`, `prereq`, `items:[{paper,focus,hours}]`,
`checks:string[]`。UI 勾选 `data-route-check=<path-id>-<n>`，写入 `state.routes`。

## 7. `graph.json`

```json
{
  "nodes": ["deepseek-moe", "..."],
  "edges": [
    {"from":"deepseek-v2","to":"deepseek-v3","type":"inherits",
     "label":"MLA + DeepSeekMoE","evidence":"V3 摘要、§2.1"}
  ]
}
```

`type ∈ {inherits, extends, base, method, adopted, related, lineages, continues}`。
**每条边必须有 `label` 与 `evidence`**；图不表示所有可能关系，只保留论文能支撑的。`nodes` 必须是 papers slug。

## 8. 本地状态（`localStorage['deeppapers:v1']`）

```ts
interface State {
  version: 1;
  theme: 'light' | 'dark' | null;
  settings: { fontSize: number; width: 'narrow'|'medium'|'wide' };
  papers: Record<string, PaperState>;
  terms: Record<string, 'learning'|'mastered'|'review'>;
  routes: Record<string, true>;
}
interface PaperState {
  sections: string[];      // v2 section ids marked read
  favorites: string[];     // paragraph ids
  note: string;            // markdown text, plain textarea
  quizDone: boolean;
  lastViewed: number;      // epoch ms
  lastView: 'l1'|'l2'|'l3'|'l4'|'bilingual'|'quiz';
  lastScroll: number;      // px
}
```

## 9. 浏览器数据与导出

- `window.DS_TERMS`：glossary 的强精简版（slug/en/full/zh/aliases/one/analogy）。
- `window.DS_PAPERS`：papers 的完整镜像（用于继续阅读、学习中心）。
- `window.DS_PARA_INDEX`：段落 id → `{section, zh(截断), en(截断), url}`，用于“我的收藏”。
- `window.DS_SAMPLE_SECTION_COUNT`：18。
- `assets/data.js` 由 build 生成，勿手改。

## 10. 数据不变量（由测试保证）

1. 所有跨文件 slug 引用存在；`prereq` 必须是 glossary 项。
2. 所有句子里的 `$` 成对（英 / 中分行计数为偶）。
3. `reader` section/paragraph ID 唯一；22 段每段 `en/zh/note` 非空。
4. 每条 graph edge 有 label 与 evidence；端点在 nodes。
5. 至少 8 个指定必收论文、18 个必收术语。
6. 只有一篇 `status: sample`；其它只有 `metadata`。
7. 任何内部 HTML 链接必须解析到文件。
