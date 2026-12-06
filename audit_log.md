# AI 辅助研究与审计日志（Audit Log）

> **[模板示例数据]**：本文件用于全程追踪每次 AI 会话的模型版本、Prompt 模板、人工改动与事实核查状态。在投稿阶段可通过 `make disclosure` 自动生成中英文《AI 使用声明》。
> **注意**：构建独立审查包（`make audit-bundle`）时，本文件会被刻意排除，以防止确认偏误。

---

## 一、AI 辅助会话记录表

| session_id | date | stage | tool | model | prompt_file | files_modified | human_edits | fact_check_status | duration_min | notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| AUD-001 | 2026-12-01 | Phase 1: Protocol | Codex | gpt-5-codex | prompts/01_protocol.md | protocol.md | 人工收窄纳入年份至 2022+ 并确定 5 级证据等级 | Passed | 25 | 冻结前完成人工确认并生成 protocol.lock |
| AUD-002 | 2026-12-03 | Phase 3 & 4: Extraction | Claude Code | claude-sonnet-4-5 | prompts/03_evidence_extraction.md | evidence.csv, contradictions.md | 人工对照 PDF 核实 EV-001~003 并回写 TRUE；EV-005 暂留待核 | Partial (EV-005 pending) | 40 | 发现 EV-001 与 EV-002 存在场景分歧，登记为 CON-01 |
| AUD-003 | 2026-12-04 | Phase 5: Drafting | Codex | gpt-5-codex | prompts/05_evidence_gated_writing.md | manuscript.md | 修正 EV-002 的相关性表述，禁止因果外推 | Pending Independent Audit | 30 | 保留 1 处 [EVIDENCE NEEDED] 等待 EV-005 核实 |

---

## 二、人工核查与合规摘要

- **证据门控核查**：截至 `2026-12-04`，5 条提取记录中已有 3 条完成逐字原文与页码核对（`EV-001`、`EV-002`、`EV-003`）；`EV-004` 标记为 `author_inference` 禁止引用；`EV-005` 保持未核实状态。
- **独立审查状态**：待运行 `make audit-bundle` 后在空白新会话中执行 `prompts/06_independent_audit.md`。

---

## 三、方案修订变更记录（Protocol Amendments）

> 每次修改 `protocol.md` 并重新运行 `make freeze` 时，必须在此登记变更原因与审批人。

- `2026-12-01` (`v1.0`): 初始方案确认并冻结（Researcher A）。
