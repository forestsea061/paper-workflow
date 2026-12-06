# AI 辅助研究与审计日志（History-Edu Demo）

> **[历史教研模板示例]**：记录每次 AI 辅助研究与审查操作，构建 Clean-Room 审查包时本文件会被刻意排除。

---

## 一、AI 辅助会话记录表

| session_id | date | stage | tool | model | prompt_file | files_modified | human_edits | fact_check_status | duration_min | notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| AUD-001 | 2026-12-01 | Phase 1: Protocol | Codex | gpt-5-codex | prompts/01_protocol.md | protocol.md | 人工确定跨册栏目互证研究边界并冻结方案 | Passed | 20 | 生成 protocol.lock |
| AUD-002 | 2026-12-03 | Phase 3-5: History Drafting | Codex | gpt-5-codex | prompts/history-edu/05_history_evidence_drafting.md | evidence.csv, contradictions.md, manuscript.md | 人工核对选必1/选必2课名页码；保留 DAT-001 待核占位 | Partial (DAT-001 pending) | 35 | 响应 CON-01 并完成 GB/T 7714 映射 |
