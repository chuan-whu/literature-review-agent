# 自动化文献调研 Agent 工作区（`literature-review-agent`）

本项目把「五阶段漏斗式科研文献调研」封装为可重复调用的 Agent 工作区（兼容 **Codex / Orca / Claude Code**）。

## 目录结构

```text
literature-review-agent/
├── AGENTS.md                 # Agent 行为规范与科研红线（Codex / Orca 自动加载）
├── CLAUDE.md                 # Claude Code 入口（指向 AGENTS.md）
├── pyproject.toml            # 项目独立 uv Python 环境（openpyxl/requests/pypdf/pyyaml）
├── .codex/config.toml        # Codex 项目级 MCP 配置（OpenAlex + Zotero）
├── .mcp.json                 # Claude Code / 通用 MCP 配置（OpenAlex + Zotero）
├── skills/                   # 已自动 Junction 映射到 .codex/skills、.claude/skills、.agents/skills
│   ├── literature-review/    # ★ 核心五阶段文献调研 Skill（含模板与 7 个脚本）
│   ├── xlsx/                 # Anthropic 官方 Excel 技能（高质量对比矩阵）
│   ├── excalidraw-diagram/   # 架构/脉络图绘制与视觉自检技能
│   └── pdf/                  # Anthropic 官方 PDF 技能（MinerU 兜底）
└── workspace/                # 调研任务产物目录（raw / screened / pdfs / parsed / notes / deliverables）
```

## 首次使用前检查（2 分钟）

1. **首次在 Codex 中信任本目录 & 登录 OpenAlex MCP**：
   - 首次在 `literature-review-agent` 目录打开 Codex 时确认信任该项目，项目级 `.codex/config.toml` 中的 `openalex` 与 `zotero` MCP 会自动生效。
   - 运行 `codex mcp login openalex` 完成 OpenAlex OAuth 登录即可享受高额度稳定检索；若使用脚本直连 REST API，也可以去 [openalex.org](https://openalex.org/rest-api) 申请免费 API Key 并设置环境变量 `OPENALEX_API_KEY`（匿名访问在高峰期可能触发 429 限流，脚本已内置自动等待重试）。
2. **Zotero 本地联动**：
   - 打开 **Zotero 7+** → `编辑 -> 设置 -> 高级` → 勾选 **“允许此计算机上的其他应用程序与 Zotero 通信”**（供 `zotero-mcp-server` 实时读写）；
   - 即使 Zotero 未打开，内置脚本 `openalex_search.py zotero` 也能只读快照检索你的 `~/Zotero/zotero.sqlite` 并提取已有 PDF 附件。
3. **MinerU 解析**：
   - 如果后续安装了 `mineru` CLI，`mineru_parse.py` 会自动调用；
   - 如果使用你本机已装的 **MinerU 桌面端**，把导出的 Markdown 放到 `workspace/<topic>/parsed/<citekey>/` 即可被自动识别；
   - 若临时无 MinerU 结果，脚本支持 `--fallback-pypdf` 降级解析并自动打标提醒复核。

## 快速开始（直接发给 Codex）

在 Orca 或终端里进入本目录启动 Codex，直接发送：

> 使用 $literature-review，系统调研近五年地理流聚类领域的研究进展，重点关注流长不均、密度异质及弱连接问题，总结已有方法的技术路线、优势与局限性，分析潜在的研究创新点。

或切换任何新方向：

> 使用 $literature-review，调研基于大语言模型的地理空间智能体研究进展。

## 最终 5 项交付成果

运行完成后，在 `workspace/<topic>/deliverables/` 下会生成：
- `references.bib`（真实元数据 BibTeX 文献库）
- `notes.md`（结构化精读笔记汇总）
- `comparison.xlsx`（多维度横向对比矩阵 + 公式汇总）
- `roadmap.svg`（领域技术演进脉络图）
- `report.md`（全引用可追溯的研究现状与创新点报告）
