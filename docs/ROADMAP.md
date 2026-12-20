# 后续迭代计划

## Sprint 2 · 内容扩展（下一阶段）

**目标**：把 DeepSeek-V2 的样板方法复制到更多论文，同时让内容生产可重复、可审核。

1. 优先补齐（按学习价值）：
   - DeepSeek-V3：§2 架构 / §3 FP8 / §4 训练 / 成本表
   - DeepSeek-R1：§2 GRPO 与奖励 / §3 流程 / 局限；R1-Zero 的“aha”证据边界
   - DeepSeekMath：GRPO 原文 §4.1；DeepSeekMoE：§3 专家切分
   - NSA + V3.2：稀疏注意力机制、DSA 的 indexer / top-k
2. 统一内容生产：
   - 把 `ingest_arxiv.py` 扩展到 **HTML/PDF 章节抽取 + 段落 ID 生成 + 双语骨架**；
   - 引入上下文术语表 / 分段翻译 / 断点续传 / 缓存；
   - **人工审核 gate**：`reviewed_by`/`reviewed_at`、逐段 diff、许可检查字段；未审校不得 `sample`；
   - 校验：每段语言、引用、公式分隔符、长度；确保“原文/译文/解读”分离。
3. 提升 L3：至少覆盖核心方法章节的逐段旁批；将“原段—译文—旁批”做成可跳转的固定链接。
4. 论文详情页：把 `prior`/`next` 的“关系—证据”补齐，区分“直接采用”与“同主题”。

**完成判据**：R1、V3 有 L1–L4 + 至少 15 段双语 + 每个至少 1 个公式/实验；`validate_content.py` + 链接检查全绿；审核记录可追溯。

## Sprint 3 · 交互式学习

1. **Attention 可视化**：小矩阵 Q/K/V，逐步显示相似度、softmax、加权和；可切 softmax 温度。
2. **MoE 路由**：给 8 个 token × 4 个专家打分 → top-k → 专家负载；加一个“不加均衡约束”的对照。
3. **MLA 压缩**：改 $d_c$ / $d_h^R$ 看 cache 形状与大小；示意 latent → 上投影。
4. **GRPO 奖励**：可改 G 与 reward 数组，实时显示组内 advantage；全相同→全 0。
5. **蒸馏流程**：teacher → sampled reasoning → student；标注这是概念示意，不是精确训练模拟。
6. 交互式图谱（筛选关系类型 / 阅读线索 / 节点聚焦）；用 `data-model` 的 graph edges 继续维护证据。
7. 学习路线自测结果持久化；Pagefind 全文搜索（论文 + 术语 + 解读）；术语递归跳转的返回位置。

**完成判据**：每个组件能修改参数；算法输出保持一致；页面在 375px 与 1440px 可用；有截图 run book；无外部 API。

## Sprint 4 · 持续运营与自动化

1. 论文更新流水线：`arxiv_id → metadata → HTML/PDF → sections → 术语抽取 → 翻译队列 → 审校 → build`；
   支持缓存、断点续传、重试、版本记录、变更日志。
2. GitHub Actions：validate、test、链接检查、Pages 部署；按周定时检查 arXiv 新版本 / 新论文。
3. 内容治理：审校面板、贡献指南、issue 模板、版本 diff、许可字段与撤回机制。
4. 无障碍与性能：axe 检查、键盘试玩、字号 theme 记忆、打印版。
5. 国际化：英文解读索引（可选），但所有 AI 解读仍需标记与审校。

## 已知技术债（按优先级）

| 优先级 | 问题 | 处理建议 |
|---|---|---|
| P0 | 双语译文 / 解读未独立人审 | Sprint 2 审核流程；加 `reviewed_at`/`reviewer` 字段 |
| P0 | 许可因论文而异 | 每篇读 arXiv License；在 `papers.json` / docs 里记录；公开构建默认不含 PDF |
| P1 | 仅 V2 有 L1–L4 | Sprint 2 先 V3、R1、DeepSeekMath、DeepSeekMoE |
| P1 | 内容抽取（HTML→段落/公式）非通用 | 封装 extractor + 单元测试 + 失败报告 |
| P1 | 没有全文搜索 / Pagefind | Sprint 3 引入构建时索引 |
| P2 | 图谱为手工边表，非力导向 | Sprint 3 用 D3/原生 SVG 做可选交互层；继续保持 evidence 字段 |
| P2 | 双语 `en` 中相邻公式空格略粗 | 改进 `text_of()`（MathML → placeholder → KaTeX），不改变段落 ID |
| P2 | 路线勾选不入导出 Markdown | add `routes` 到 MarkdownExport / me 统计 |
| P3 | 没有浏览器 E2E 进 CI | 在 GitHub Actions 用 Playwright / Chrome headless 跑 reader 交互 smoke |
| P3 | `ingest_arxiv.py` 只到元数据 + PDF | 扩展到抽取、段落 ID、草稿；翻译仍由审校人工确认 |
