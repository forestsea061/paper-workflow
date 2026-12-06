# 贡献指南（Contributing Guide）

欢迎改进本工作流的校验规则、Prompt 模板与零依赖同步工具。

## 提交约定

- 修改 `scripts/` 时请保持 **Python 3.12 标准库零依赖**，确保使用者无需安装任何第三方库即可直接运行。
- 修改 `AGENTS.md` 或 `CLAUDE.md` 时，请同步更新另一份文件，保证 Codex 与 Claude Code 遵守完全一致的红线规则（`validate_workflow.py` 与 CI 会自动校验两者正文一致性）。
- 提交 PR 前请运行全套验证并保证通过：
  ```bash
  make test
  make validate
  make validate-history
  ```
- 如果你新增了模板字段或修改了 `evidence.csv` 表头，请同步更新 [sync_evidence_xlsx.py](scripts/sync_evidence_xlsx.py) 中的 `EVIDENCE_COLUMNS`、`validate_workflow.py` 以及 `tests/` 中的对应测试。
