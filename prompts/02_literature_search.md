# Phase 2 Prompt：可复现文献检索与筛选登记（Literature Search）

> **适用工具**：Codex / Claude Code  
> **读写权限**：**只读** `protocol.md`（必须保持与 `protocol.lock` 一致）；可追加 `search_log.csv` 与 `audit_log.md`。

---

请严格按照已冻结的 `protocol.md` 中的研究问题与纳排标准，帮我设计检索式或登记本次文献检索结果至 `search_log.csv`。

### 任务要求
1. 先运行 `make verify-lock` 确认 `protocol.md` 未被篡改。
2. 针对目标数据库构建可复现的布尔检索式（`query`）与过滤条件（`filters`），保证后续补充文献时可直接复用。
3. 按照 `search_log.csv` 的 12 列格式追加记录（`search_id,date,database,query,filters,results_count,title_abstract_screened,fulltext_assessed,included_count,exclusion_reasons,operator,notes`），其中 `results_count >= title_abstract_screened >= fulltext_assessed >= included_count >= 0`。
4. 在 `exclusion_reasons` 中按类别汇总排除数量（例如：`非实证研究(12); 缺样本量(8)`）。

### 硬性红线
- **严禁**因为检索结果过多或过少而擅自修改 `protocol.md` 中的研究范围与纳排标准；如确需调整，必须停止并向人类请求正式修改方案。
- 本次会话结束后，向 `audit_log.md` 追加一条记录，并运行 `make validate` 确认检索表格式无误。
