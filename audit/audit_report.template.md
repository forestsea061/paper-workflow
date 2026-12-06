# 独立 Clean-Room 审查报告（Audit Report）

- **审查会话日期**：YYYY-MM-DD
- **审查工具与模型**：（填写如 Codex / Claude Code 及具体模型版本）
- **审查范围**：`audit/bundle/`（无历史写作对话，未读取 `audit_log.md`）
- **总体评级**：`PASS` / `MINOR_REVISION` / `MAJOR_REVISION`

---

## 一、逐段审查摘要统计

| 问题类型标签 | 发现数量 | 严重程度分布 |
| :--- | :--- | :--- |
| `CITATION_MISMATCH`（引用不支持结论 / 转引误作一手） | 0 | - |
| `NUMERIC_ERROR`（数字、样本量、统计量或页码错误） | 0 | - |
| `CAUSAL_OVERCLAIM`（相关性写成因果性 / 超出研究设计外推） | 0 | - |
| `OMITTED_COUNTEREVIDENCE`（遗漏反例或 `CON-xx` 争议未覆盖） | 0 | - |

---

## 二、逐条问题清单（须附原文反证）

> 若某项检查未发现问题，请明确写出“已逐段核对，未发现问题”，并列出抽查核对过的证据编号。

### [问题编号 AUD-R-001] 示例条目格式
- **问题类型**：`CITATION_MISMATCH` / `NUMERIC_ERROR` / `CAUSAL_OVERCLAIM` / `OMITTED_COUNTEREVIDENCE`
- **定位（`manuscript.md` 章节与原句）**：
- **涉及证据 / 矛盾编号**：`EV-xxx` / `CON-xx`
- **原文反证（页码 + 逐字摘录）**：
- **修改建议**：

---

## 三、待人工复核的 `[EVIDENCE NEEDED]` 核对

- 列出手稿中所有剩余的 `[EVIDENCE NEEDED]` 占位及缺失字段。
