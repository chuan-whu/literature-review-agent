# 阶段 03：单篇结构化精读笔记模板

每篇精读论文单独保存为 `workspace/notes/<citekey>.md`。禁止编造原文中不存在的公式、数据集或数值；若某项在原文中未提及，明确写 `未报告`。

```markdown
---
citekey: AuthorYearKeyword
title: 论文完整标题
authors: Author A, Author B
year: 2024
venue: Journal / Conference Name
doi: 10.xxxx/xxxxx
route: 所属技术路线（如：密度聚类 / 图与社区发现 / 层次聚类 / 深度学习表征等）
source_level: full_text | abstract_only
parse_engine: mineru | pypdf_fallback | abstract_only
---

# [citekey] 论文简称（年份）

## 1. 研究问题与动机
- 针对的具体痛点（例如：流长不均、密度异质、弱连接、噪声敏感等）：
- 现有方法的不足（作者视角，附原文依据章节，如 Section 1 / 2）：

## 2. 核心思想与技术方法
- **方法分类 / 技术路线**：
- **核心机制**（用 3~5 条清晰概括，关键定义/公式保留准确符号）：
- **关键设计要素**（随课题动态适配，如地理流聚类关注：距离度量、邻域/空间关系定义、核心参数与自适应策略）：

## 3. 实验设置与关键结果
- **数据集**（真实/合成数据集名称、规模）：
- **对比基线（Baselines）**：
- **评价指标与核心结论**（仅摘录原文明确给出的定量/定性结论，标注表/图号，如 Table 2, Fig. 6）：

## 4. 主要创新点
1. ...
2. ...

## 5. 局限性与未解决问题
- **作者自述局限**（如 Section 5 / Discussion）：
- **本调研视角观察到的不足**（与课题核心问题对照）：

## 6. 可追溯原文摘录 / 线索
- 关键句或章节定位（用于最终报告核验）：
```
