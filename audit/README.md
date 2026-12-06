# 独立审查与审计输出目录（Audit）

本目录用于存放两类产物：

1. **`audit/bundle/`（自动生成，不入 Git）**：运行 `make audit-bundle` 后生成的 Clean-Room 审查只读包，仅包含 `AUDIT_PROMPT.md`、`manuscript.md`、`protocol.md`、`evidence.csv`、`contradictions.md`、`sources/` 与 `MANIFEST.json`，**刻意排除 `audit_log.md` 与写作阶段的 Prompt**。
2. **`audit/audit_report.md`（独立审查会话输出）**：在全新的无历史上下文会话中完成逐段审校后保存的审查报告（格式参考 [audit_report.template.md](audit_report.template.md)）。
3. **`audit/ai_disclosure.md`（自动生成，不入 Git）**：运行 `make disclosure` 后生成的中英文投稿用《AI 使用声明》。
