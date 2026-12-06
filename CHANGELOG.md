# 更新日志（Changelog）

本文件记录循证 AI 论文写作工作流模板与脚本的迭代版本。

## [0.1.0] - 2026-12-05

### Added
- 建立 6 文件核心工作流：`protocol.md`、`search_log.csv`、`evidence.csv`、`contradictions.md`、`manuscript.md`、`audit_log.md`。
- 添加 Codex (`AGENTS.md`) 与 Claude Code (`CLAUDE.md`) 同步规则文件及 6 个分阶段 Prompt 模板。
- 实现零第三方依赖的 `evidence.csv` ↔ `evidence.xlsx` 原生 OOXML 双向同步工具（支持冻结表头、状态着色与下拉校验）。
- 实现 7 项工作流硬门禁校验脚本 `scripts/validate_workflow.py` 与 `protocol.lock` 哈希锁定工具。
- 实现 Clean-Room 审查打包脚本 `scripts/build_audit_bundle.py` 与投稿用 AI 使用声明导出脚本 `scripts/export_ai_disclosure.py`。
- 添加 GitHub Actions CI 工作流与 `tests/test_workflow.py` 单元测试套件。
