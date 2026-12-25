---
name: literature-review
description: 端到端自动化文献调研与研究现状分析工作流。当用户给定研究方向/课题，需要系统检索近几年学术文献、去重筛选、引文追踪、调用 MinerU 解析精读、构建横向对比矩阵、绘制研究脉络图并输出有可追溯文献依据的综述报告时调用。
---

# 自动化文献调研与研究现状分析（`literature-review`）

本 Skill 将科研文献调研固化为**五阶段漏斗式工作流**，确保从广域检索到深度综述的每一步都**可复现、可审计、零幻觉引用**，最终交付 5 项标准成果：

| 交付文件 | 路径（相对于任务目录） | 内容说明 |
| --- | --- | --- |
| 📚 `references.bib` | `deliverables/references.bib` | 由真实元数据自动生成的标准 BibTeX 文献库 |
| 📝 `notes.md` | `deliverables/notes.md` | 所有精读论文的结构化笔记汇总（由 `notes/<citekey>.md` 合并） |
| 📊 `comparison.xlsx` | `deliverables/comparison.xlsx` | 按技术路线分类的多维度文献横向对比矩阵 |
| 📈 `roadmap.svg` | `deliverables/roadmap.svg` | 领域研究演进脉络图 / 漏斗统计图（矢量 SVG） |
| 📄 `report.md` | `deliverables/report.md` | 有据可查的研究现状、技术路线、空白与创新点分析报告 |

---

## 硬性红线（不可违反）

1. **禁止编造任何文献、DOI、作者、年份或实验数值**：所有文献元数据必须来自 OpenAlex / Zotero / 原文 PDF；所有 BibTeX 必须由 `scripts/export_bib.py` 生成。
2. **每条判断必须可追溯**：`report.md` 中的每一项技术对比、优缺点归纳和研究空白判断，必须附带 `[@citekey]` 引用键，且对应依据可在 `notes/<citekey>.md` 中查证。
3. **防上下文爆仓**：第 03 阶段禁止一次性把多篇长 PDF 全文塞进主对话；必须**逐篇精读（或子 Agent 并行精读）→ 立即落盘 `notes/<citekey>.md`**，第 04/05 阶段只基于精读笔记与对比表进行归纳。
4. **保留两处人工把关门禁（Human-in-the-loop）**：
   - **门禁 1（第 02 阶段结束）**：展示去重筛选后的精读清单、入选/排除理由及缺失全文 PDF 清单，待研究者确认后再进入 MinerU 精读（若用户明确要求“全自动跑完不要停顿”除外）。
   - **门禁 2（第 05 阶段交付前）**：必须运行 `scripts/verify_citations.py` 校验 100% 引用真实存在，并在交付说明中提示研究者复核创新点判断。
5. **漏斗数量留痕**：在每个阶段结束时记录实际文献数量（检索数 → 去重后 → 标题摘要初筛 → 精读数 → 核心代表作数），用于报告开头和 `roadmap.svg` 标注。

---

## 工作目录约定

每个新课题在 `workspace/<topic-slug>/`（或默认 `workspace/`）下按以下目录存放中间与最终产物：

```text
workspace/<topic-slug>/
├── raw/            # 01: openalex_raw.json, zotero_raw.json, search_log.md
├── screened/       # 02: deduped.json, screened.json, screening_log.md, missing_pdfs.md
├── pdfs/           # 02→03: 已获取的全文 PDF（<citekey>.pdf）
├── parsed/         # 03: MinerU 解析输出的 Markdown（<citekey>/...）
├── notes/          # 03: 单篇结构化精读笔记（<citekey>.md）
└── deliverables/   # 最终 5 项交付成果
```

所有 Python 脚本统一通过项目根目录的 `uv run python skills/literature-review/scripts/<script>.py ...` 运行。

---

## 五阶段漏斗执行流程

### 阶段 01：文献检索（广覆盖）
先阅读 `references/search-strategy.md`。
1. 解析用户课题，拆解为**核心对象、关键问题、方法关键词**三个维度，扩展中英文同义词、缩写与近义术语，制定 2~4 组检索式并写入 `raw/search_log.md`。
2. **优先调用 OpenAlex MCP** 检索目标年份（默认近 5 年 + 少量高被引奠基论文）的文献，保存题目、作者、年份、期刊/会议、摘要、DOI、被引次数、OA 链接及引文 ID 到 `raw/openalex_raw.json`。
   - 若 OpenAlex MCP 未登录或需批量拉取，调用脚本：`uv run python skills/literature-review/scripts/openalex_search.py search --query "..." --from-year 2021 --limit 100 --out workspace/raw/openalex_raw.json`。
3. **同步检查 Zotero 本地库**（优先调用 Zotero MCP；或由脚本只读查询本地 `zotero.sqlite`），把与课题相关的已有收藏导出为 `raw/zotero_raw.json`。

### 阶段 02：文献筛选与引文追踪（精准收敛）
先阅读 `references/screening.md`。
1. **确定性去重**：运行 `scripts/deduplicate.py` 合并 `openalex_raw.json` 与 `zotero_raw.json`，按规范化 DOI 与标题去重并统一分配 `<citekey>`（格式 `FirstAuthorYearKeyword`），输出 `screened/deduped.json`。
2. **相关性初筛**：逐条审查标题与摘要，按纳入/排除标准分为 `include` / `maybe` / `exclude`，输出 `screened/screened.json` 与人类可读的 `screened/screening_log.md`（每篇须注明入选/排除理由）。
3. **引文滚雪球追踪**：对高相关核心种子论文（通常 5~10 篇），调用 OpenAlex MCP 或 `scripts/openalex_search.py snowball` 追踪其关键参考文献（Backward）与高被引后续研究（Forward），将遗漏的重要文献并入并再次去重。
4. **PDF 原文收集**：运行 `scripts/fetch_oa_pdf.py`：
   - 优先匹配本地 Zotero 附件；
   - 其次尝试自动下载 OpenAlex OA / arXiv PDF 到 `pdfs/`；
   - 未能自动获取的论文生成 `screened/missing_pdfs.md`（附 DOI 与链接）。
5. **🚦 人工把关门禁 1**：向用户汇报漏斗统计（原始 → 去重 → 入选 → 已获全文 / 缺失全文），请用户确认精读清单，或把缺失 PDF 拖入 `pdfs/` 后继续（也可同意对缺失全文的论文仅基于摘要/元数据做标注性记录）。

### 阶段 03：文献精读（MinerU 解析 + 结构化笔记）
先阅读 `references/reading-template.md`。
1. **全文解析**：运行 `scripts/mineru_parse.py --input-dir workspace/pdfs --output-dir workspace/parsed`：
   - 自动检测并优先调用本机 `mineru` CLI 或 MinerU 云端 API（需配置 `MINERU_API_TOKEN`）；
   - 也支持直接读取用户用 MinerU 桌面客户端导出的 Markdown 目录；
   - 对未配置 MinerU CLI/Token 的环境，可临时降级使用 `pypdf`（并参考 `pdf` skill）提取文本，同时在笔记顶部显式标注 `parse_engine: pypdf_fallback` 以提醒复核公式/表格。
2. **逐篇精读并落盘**：严格按 `references/reading-template.md` 为每篇入选论文生成 `notes/<citekey>.md`，提取：研究问题、核心思想、技术方法、关键公式/参数、实验数据与指标、创新点、局限性，以及原文关键佐证位置（章节/图/表号）。
   - 缺失全文仅靠摘要分析的论文，必须在笔记顶部标注 `source_level: abstract_only`，避免在后续结论中过度推断。
3. **汇总精读笔记与生成 BibTeX**：
   - 合并所有 `notes/<citekey>.md` 生成 `deliverables/notes.md`（带目录索引）；
   - 运行 `scripts/export_bib.py` 生成 `deliverables/references.bib`。

### 阶段 04：对比分析（方法分类 + 横向矩阵）
先阅读 `references/comparison-schema.md`。
1. 基于 `notes/*.md` 归纳领域内 **3~6 条清晰的技术路线 / 方法范式**。
2. 结合课题重点设计对比维度（例如在地理流聚类场景下：技术路线、距离度量、邻域/连通定义、核心参数与敏感性、流长不均/密度异质/弱连接处理能力、时间复杂度、实验数据集、代表优势与局限性），将结构化数据写入 `screened/comparison_data.json`。
3. 运行 `scripts/build_comparison.py --input workspace/screened/comparison_data.json --output workspace/deliverables/comparison.xlsx` 生成格式化的科研级对比矩阵（含“文献对比矩阵”与“技术路线汇总”双工作表、冻结表头、自动换行、分类着色、公式汇总）。如需进一步复杂透视或美化，结合 `xlsx` skill 完善。

### 阶段 05：知识提炼（脉络图 + 综述报告 + 引用核验）
先阅读 `references/review-template.md`。
1. **绘制研究脉络图 (`deliverables/roadmap.svg`)**：
   - 推荐直接生成结构清晰的矢量 SVG（时间轴演进 + 技术路线分支 + 关键节点标注，或结合 `excalidraw-diagram` skill 设计并导出），并渲染为 PNG 视觉自检，确保无文字重叠、无截断、配色克制清晰。
2. **撰写调研报告 (`deliverables/report.md`)**：
   - 严格遵循 `references/review-template.md`，包含：调研范围与漏斗统计、技术路线演进脉络、核心问题专项对比、现有方法共性局限、潜在研究空白与可落地创新点、参考文献表。
   - **每条重要结论必须绑定 `[@citekey]` 依据**。
3. **强制引用一致性核验**：
   ```bash
   uv run python skills/literature-review/scripts/verify_citations.py \
     --report workspace/deliverables/report.md \
     --bib workspace/deliverables/references.bib \
     --notes-dir workspace/notes
   ```
   若存在未定义引用键或元数据缺失，必须修正后重新运行直至通过。
4. **🚦 人工把关门禁 2**：向用户汇报 5 项交付物的完整路径、漏斗统计数据、引用核验通过状态，并列出建议人工复核的关键创新点与 `abstract_only` 文献清单。
