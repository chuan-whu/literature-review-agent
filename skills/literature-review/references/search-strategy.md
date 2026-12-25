# 阶段 01：文献检索策略规范

## 1. 关键词三维拆解法

拿到研究方向后，不要只用一句长自然语言直接检索，先拆成三个维度并列出中英文核心词、同义词与常用缩写：

| 维度 | 作用 | 示例（地理流聚类） |
| --- | --- | --- |
| **A. 研究对象** | 锚定领域与数据类型 | origin-destination flow, OD flow, spatial flow, mobility flow, trajectory flow, 地理流, OD流 |
| **B. 核心任务 / 方法** | 锚定算法类别 | clustering, flow clustering, spatial clustering, community detection, 流聚类 |
| **C. 关键科学问题 / 约束** | 锚定细分痛点 | length heterogeneity, varying length, heterogeneous density, weak connectivity, 流长不均, 密度异质, 弱连接 |

## 2. 检索式组合策略（宽进严出）

设计 2~4 组互补检索式，避免单次检索遗漏：
1. **主检索式（宽覆盖）**：`(A) AND (B)`，限定近 5 年（例如 `2021-2026`），按相关性与被引排序分别抓前 50~100 篇。
2. **痛点聚焦式（高精度）**：`(A) AND (B) AND (C)`，不限被引，捕捉最新针对具体痛点（如弱连接、密度异质）的新论文。
3. **奠基经典式（补脉络）**：`(A) AND (B)`，不限年份，按 `cited_by_count:desc` 取前 15~20 篇，用于梳理领域演进源头。
4. **中文核心补充（按需）**：在 Zotero 已有中文库或中文关键词检索中补充国内代表成果。

## 3. OpenAlex 检索要点

- 优先抓取字段：`id`, `doi`, `title`, `publication_year`, `authorships`, `primary_location.source.display_name`, `cited_by_count`, `abstract_inverted_index`（还原为纯文本摘要）, `open_access.oa_url`, `referenced_works`, `cited_by_api_url`。
- 过滤噪音：排除明显非学术论文条目（`type:article|preprint|book-chapter`），避免纯数据集/勘误混入。
- 每次检索必须把检索式、时间窗口、命中总数与拉取条数记录到 `raw/search_log.md`，做到可复现。
