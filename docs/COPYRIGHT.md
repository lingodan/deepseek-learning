# 版权、许可与引用

> 这是一个独立学习项目，不是 DeepSeek 官方产品；引用、转载与再分发前请按实际许可自行核对。以下不是法律意见。

## 1. 论文原文

- **权利归原作者 / DeepSeek-AI 等**。本项目只提供 **arXiv 官方链接** 和（本地阅读用的）下载脚本。
- arXiv 上不同论文的许可不一致：我们抽查到 **DeepSeek LLM、DeepSeekMoE、DeepSeek-Coder、DeepSeekMath** 使用 `arXiv nonexclusive-distrib 1.0`，**DeepSeek-Coder-V2** 为 CC BY 4.0；其它论文必须逐篇在 arXiv abs 页确认（“License”字段）。**不能默认所有论文都是同一种许可。**
- `public/pdfs/` 与 `dist/pdfs/` 不进入 Git（`.gitignore`）；`scripts/build_site.py --public` 不复制 PDF。GitHub Actions 使用 `--public`。因此公开部署的是链接和我们的解读，而不是论文全文 PDF。
- `scripts/download_papers.py` 仅用于你本机的学习阅读，不改变论文的许可；请勿把下载的 PDF 重新上传或公开分发。
- 每篇 PDF 的 manifest（本地 `public/pdfs/manifest.json`）记录来源 URL、版本、下载时间、字节数与 SHA-256。

## 2. 英文原文摘录与中文译文

- `content/deepseek-v2/reader.json` 中的 `en` 是 **DeepSeek-V2 主文的精选 22 段**（非全文），`zh` 是 AI 辅助的对应翻译，`note` 是独立的 AI 解读旁批。页面分别标注。
- 不做“将完整论文 / 完整译文重新公开分发”。摘录以研究、评论、教学说明为目的；作者如认为某段引用不妥，请通过仓库 issue 联系，我们会删除或改为链接。
- 在公开再分发任何更完整翻译前，请先确认许可或取得作者许可，并在 `content/reviews/` 中留下许可检查记录。
- 文中会出现论文里的图表描述、公式和数字引用；版权仍归原作者，文责由本项目自行承担。

## 3. 本站原创内容

- **代码与构建脚本**：MIT License（见仓库根 `LICENSE`）。
- **项目原创的解读文字、术语卡、公式讲解、学习路线**：CC BY-NC-SA 4.0（署名—非商业性使用—相同方式共享），除非单独标注。若需商业使用，请先联系维护者。
- 外部资源的名称与商标（DeepSeek 等）归其权利人所有，本项目不暗示任何背书或合作。

## 4. 第三方依赖

| 组件 | 版本 | 许可 | 用法 |
|---|---|---|---|
| [Python-Markdown](https://python-markdown.github.io/) | 3.5.2 | BSD 3-Clause | 构建时把解读 Markdown 渲染成 HTML |
| [KaTeX](https://katex.org/) | 本地 vendor | MIT | 浏览器内公式渲染（本地文件，无 CDN） |
| 系统字体 | — | 各系统字体许可 | CSS 使用系统字族，不分发字体文件 |

## 5. 内容声明

- **AI 解读 / AI 译文**现在是 AI 辅助生成，尚未经过独立人工审校；不要把它们当作原文的替代或权威来源。
- 引用请以 arXiv 版为准。如果本页的转述和原文冲突，以原文为准。
- 实验数字均为论文自报，除特别标注；本项目没有做独立复现。
- 发现错误请提 issue，并在内容审核记录中标明；不要直接静默改掉后声称已审核。

## 6. 联系 / 下架

如果版权持有者希望我们移除某段摘录、译文或摘要，请提供论文、章节与理由，我们会尽快删除相关内容并改用链接。项目没有仓库远程与联系邮箱前，通过本地 issue / 维护者渠道联系。
