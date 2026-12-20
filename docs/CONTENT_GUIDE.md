# 新增论文操作说明

## 0. 原则

- **论文自己写的话 ≠ 我们的解读**。在内容层始终分 `en` / `zh` / `note`，页面用“原文 / AI 译文 / 解读旁批”标签区分。
- **不编造**：引用以 arXiv 版为准；不确定的章节 / 数字不要写进内容，或者写“待核实”。
- 先有引用，再写结论。重要主张至少回看论文的 §、公式编号、表号。
- **未达到质量线就保持 `metadata`**，不要在 `status` 里标 `sample`。

## 1. 论文入库（最小步骤）

1. 用脚本抓 arXiv 元数据草稿：
   ```bash
   python3 scripts/ingest_arxiv.py 2405.04434 --download
   ```
   产物在 `content/incoming/2405.04434.json`（draft）和 `public/pdfs/2405.04434.pdf`。
2. 人工核对：标题、作者、首次公开日期、最新版本、arXiv 许可、官方代码仓库。
   - 官方入口：arXiv abs 页、DeepSeek 官方新闻 / GitHub（`github.com/deepseek-ai`）。
   - 需要核对的字段见 `docs/DATA_MODEL.md` §1。
3. 把条目写入 `content/papers.json`（分配唯一 `slug`、categories、difficulty、prior/next）。**未完成的论文 `status` 保持 `metadata`**。
4. 为它添加一个详情页入口是自动的 —— `build_site.py` 会为所有 `papers.json` 条目生成 `/papers/<slug>.html`。

## 2. 首篇完整样板的可复用流程

把同一条流程用到下一篇论文：

1. **取原文 / 章节**：下载 arXiv HTML（如 `https://arxiv.org/html/<id>`）或 PDF；用章节 ID 与段落 ID 生成 `reader.json`。
2. **选段落**：优先摘要、贡献、核心方法、关键数字、局限；必须标明“精选段落，不是全文”。
3. **逐段翻译**：
   - 每段 `en` 保留原文；`zh` 忠实翻译，保留引用、数字、单位、`$...$` 公式、编号。
   - 术语首次出现保留英文并加中文（如 `KV cache（键值缓存）`）。
   - 不改写结论，不加原文没有的限定。
   - 每段加一个 `note`（旁批），但旁批单独放在「解读旁批」。
4. **四层解读**：写 `l1.md` / `l2.md` / `l3.md` / `l4.md`。
   - L1：问题 → 旧办法 → 新办法 → 结果 → 误读。
   - L2：背景、机制、对比、实验、局限。
   - L3：按论文章节逐节“本节做什么 / 为什么这样设计 / 易误解”。
   - L4：至少一个可在普通笔记本跑的实验（计算或小模拟）。
5. **公式**：加入 `formulas.json`；必须包含 `purpose`、`symbols`、维度、`derivation` ≥3、`numeric`、`code`、`caveat`。
6. **术语**：把新术语补到 `glossary.json`；同步相关论文的 `papers` 数组和 `related`。
7. **关系**：只有论文明确写出“基于 / 采用 / 继续训练 / 方法沿用”时才加 graph edge，并写 `evidence`。
8. **测试 & 构建**：
   ```bash
   python3 scripts/validate_content.py
   python3 -m unittest discover -s tests -v
   python3 scripts/build_site.py --out dist
   ```
9. **审核**：按 `docs/REVIEW_GUIDE.md` 逐条过；新手稿件必须由另一个人看一遍事实与翻译。
10. 在 Sprint 计划 / changelog 里标明状态：metadata → L1/L2 → L1–L4 / 已审核。

## 3. 章节 / 段落 ID 规则

- arXiv HTML 的 section id：`S2.SS1.SSS2` → `v2-s2-ss1-sss2`。
- 段落：`<section-id>-p<序号>`（从 1 起）。
- ID 一经写入 **只增不改**；修改段落文本时保留 ID，避免进度 / 收藏丢联。
- 不要把不同版本的同一段重编号；需要的话加 `version` 字段。

## 4. 翻译规范（简版）

| 原文 | 推荐中文 | 处理 |
|---|---|---|
| Multi-head Latent Attention (MLA) | 多头潜在注意力（MLA） | 首次出现英文 + 中文，之后可保留 MLA |
| KV cache | KV cache（键值缓存） | 或统一“KV 缓存”，同篇需一致 |
| low-rank joint compression | 低秩联合压缩 | 与术语词典一致 |
| fine-grained expert segmentation | 细粒度专家切分 | 与 DeepSeekMoE 原词一致 |
| token dropping | token 丢弃 | 不翻成“丢词”以免歧义 |
| decoupled RoPE | 解耦 RoPE | 保留 RoPE |

- 数字、单位、比较对象不能丢（如“relative to DeepSeek 67B”）。
- 公式保持原样；`$` 必须成对。
- 不要用总结代替翻译；不要把“我们报告”改成“事实是”。
- 对 AI 翻译保持审校记录：审校人、日期、已知疑点。

## 5. 写解读的语气

- 对久未读论文的工科读者：先直觉后术语，第一次出现给类比，然后马上说明类比的局限。
- 不要把“论文报告”写成“证明成立”。写“论文报告 / 在……设置下”。
- 避免空泛修饰。**每条重点要能回到一个章节、一个图、一个数字或一个公式**。
- 如果还不能确定某点，写“待核实”，并在 review 清单中登记。

## 6. 内容文件校验

`python3 scripts/validate_content.py` 会拦截以下错误：

- 缺失必填字段、重复 slug、非法日期 / arXiv ID；
- 前置术语不在 glossary、related / papers 引用不存在的项；
- `reader` 段落 en / zh / note 为空、ID 重复、`$` 不配对；
- 公式缺 `numeric` / `code` / `derivation`；
- graph edge 无 evidence；路线引用的论文不存在；quiz 缺 q/a。

CI 上如果失败，构建会停止；不允许跳过 gate 直接部署。
