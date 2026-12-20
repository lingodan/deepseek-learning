# Sprint 0 + Sprint 1 交付报告

- 日期：2026-12-20
- 在线地址：<https://lingodan.github.io/deepseek-learning/>
- 仓库：<https://github.com/lingodan/deepseek-learning>
- 本地预览：<http://127.0.0.1:4321/> （开发服务器：`python3 -m http.server 4321 --bind 127.0.0.1 --directory dist`）
- 首篇完整样板：DeepSeek-V2（arXiv:2405.04434v5）

## 1. Sprint 0 完成项

- 目标用户画像与使用场景（PRD：工科背景、开发者、久未读论文）
- 产品信息架构（首页 / 论文详情 / 精读工作台 / 术语 / 公式 / 图谱 / 路线 / 实验室 / 学习中心）
- 内容数据模型与 ID 约定：`docs/DATA_MODEL.md`
- 技术架构、构建流程与 GitHub Pages 设计：`docs/ARCHITECTURE.md`
- 内容审核规范、版权许可、Sprint 2–4 路线图
- 工程初始化：git、包入口、依赖、Actions、测试目录

## 2. Sprint 1 完整阅读闭环

| 需求 | 结果 |
|---|---|
| 论文下载 | 25/25 篇 PDF 已下载到 `public/pdfs/`（约 63 MB）；manifest 记录 arXiv ID、来源、版本、字节、SHA-256 |
| 章节解析 | DeepSeek-V2 主文：18 个 section（摘要 + 17 个正文节），22 段精选双语段落；稳定 `v2-...` ID |
| 中英文对照 | 22 段 en/zh 对齐 + 22 条旁批；桌面左右、移动上下；支持段落定位、收藏、显示模式切换 |
| 分层解读 | V2 完整 L1 / L2 / L3 / L4；其他 24 篇标 `metadata` 与“解读待建” |
| 术语解释 | 39 个术语全字段；阅读页自动标注 + popover；完整术语页 + 掌握状态 |
| 公式解读 | 5 个 V2 相关公式：Purpose / Symbols / dims / derivation / numeric / Python / caveat |
| 阅读进度 | localStorage：18 节完成状态、当前 view、滚动位置、最近阅读；可恢复 |
| GitHub Pages 构建 | `build_site.py --public` → 74 HTML（不含 PDF）；Actions workflow；相对链接，无 base 配置问题 |
| 交互实验室 | KV cache 估算器（MHA/GQA/MQA/MLA；默认 9.06 GB for 128K V2 MLA） |
| 学习路线 / 图谱 | 3 条路线；25 节点 / 25 条带证据关系边；5 条线索 |
| 个人学习中心 | 统计、收藏、笔记、术语掌握、JSON 导入导出、Markdown 导出、重置 |
| 视觉/适配 | 浅色 / 深色、字号、宽度、移动端、打印样式、skip link、ARIA 状态 |
| 文档 | README、PRD、架构、数据模型、内容指南、审核规范、版权、路线图、本报告 |

## 3. 验收证据（本次实际执行）

```text
python3 scripts/validate_content.py
  VALIDATION OK
  papers=25 glossary=39 formulas=5 paths=3 graph_edges=25 reader_sections=18 quiz=6

python3 -m unittest discover -s tests
  Ran 23 tests — OK

python3 scripts/build_site.py --out dist
  Built 74 HTML pages into dist/

内部链接检查（dist 全部 html 的 href/src）
  broken = 0

PDF 下载
  Downloaded OK: 25/25 ; total 66,229,543 bytes

headless Chrome（CDP）冒烟测试
  reader: view l1 → l2 → bilingual；term popover: 上下文窗口；收藏 1 段；标记 1 节；
         笔记写入 localStorage → reload 后 view=bilingual / 已读 1/18 / 笔记与收藏都还在；
         字号 19px、宽度 wide 生效；console errors: 0
  lab: 默认 MLA 9.06 GB（128K）；序列 131072→4096 后 283.1 MB
  home: 25 条 → 搜索 "MLA" 得 3 条
  glossary: 搜索 "KV" 得 2 条
  term mastery: mla → mastered
```

注：headless 测试为一次性本地脚本，尚未进入 CI；建议 Sprint 3 加入 Playwright。

## 4. 未完成 / 明确不计为已完成

- 其余 24 篇只有 metadata；没有 L1–L4、没有双语；详情页明确标“解读待建”。
- DeepSeek-V2 的双语为 22 段精选（主文论证链），非全文；附录未译。
- 译文、解读、旁批是 AI 辅助内容，**没有独立人工审校**。
- 自动 pipeline 没有实现自动翻译 / 自动 L3；`ingest_arxiv.py` 只做元数据草稿与可选 PDF。
- 交互实验室只有 KV cache 估算器；其余交互在 Sprint 3。
- 没有全文搜索（Pagefind）、没有图谱拖拽、没有服务端账号、没有云同步。
- 已同步到 GitHub `lingodan/deepseek-learning`，`main` 与 `gh-pages` 已推送，Pages 已上线。自动部署工作流已改为构建并发布 `gh-pages`。

## 5. 下一步（Sprint 2 第一周建议）

1. 把 V3、R1、DeepSeekMath、DeepSeekMoE 按 V2 的 reader schema 补内容。
2. 将 `ingest_arxiv.py` 与提取 step 合并，生成段落 ID + 审核清单；给 `reader.json` 增加 `reviewed_by/at`。
3. 每个 claim 附 §/式/表 号；给 review 流程建 `content/reviews/`。
4. 把摘要级事实（例如 93.3% 相对谁）写成自动检查（数字与 baseline 必须同段出现）。
