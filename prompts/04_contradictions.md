# Phase 4 Prompt：文献矛盾与学术争议识别（Contradictions Registry）

> **适用工具**：Codex / Claude Code  
> **读写权限**：**只读** `protocol.md`、`evidence.csv`；可写 `contradictions.md` 并追加 `audit_log.md`。

---

请交叉对比 `evidence.csv` 中所有已提取（尤其是已完成人工核实的）证据条目，系统性识别相互冲突、效果方向相反或存在明显边界条件差异的结论，并更新 `contradictions.md`。

### 任务要求
1. 对每一处分歧分配独立编号（`## CON-01: ...`、`## CON-02: ...`）。
2. 明确列出冲突双方的 `EV-xxx` 编号、研究设计（例如 `RCT` vs. `cross_sectional`）、样本量与具体指标差异。
3. 深入分析产生矛盾的可能调节变量（任务复杂度、人群差异、测量口径、混杂因素控制程度、时间跨度等）。
4. 在每条 `CON-xx` 末尾写明**“正文写作强制要求”**，明确要求 `manuscript.md` 在写作时不得掩盖分歧，不得将相关性观察写成因果关系。

### 硬性红线
- **严禁“和稀泥”**：不要把尚无定论的矛盾写成“学界普遍认为……”。
- 仅可引用 `evidence.csv` 中真实存在的 `EV-xxx` 编号；完成后追加 `audit_log.md` 并运行 `make validate`。
