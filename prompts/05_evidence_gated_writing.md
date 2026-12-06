# Phase 5 Prompt：证据门控论文撰写（Evidence-Gated Drafting）

> **适用工具**：Codex / Claude Code  
> **读写权限**：**只读** `protocol.md`、`evidence.csv`、`contradictions.md`；仅可写 `manuscript.md` 并追加 `audit_log.md`。**严禁**修改 `protocol.md` 或修改 `evidence.csv` 的核验状态。

---

请严格按照 `protocol.md` 中的固定大纲，仅根据 `evidence.csv` 中已经人工核实的证据与 `contradictions.md` 的争议台账，撰写或修订 `manuscript.md`。

### 绝对遵守的 5 条门控纪律
1. **只许引用已核实非推断证据**：每个包含数据、发现或文献观点的句子，必须紧跟方括号证据编号（例如 `[EV-001]` 或 `[EV-001, EV-002]`）。所引用的条目在 `evidence.csv` 中必须同时满足：
   - `human_verified == TRUE`；
   - `claim_type != author_inference`。
2. **禁止隐瞒二次转引**：引用 `claim_type == secondary_citation` 的条目时，行文中必须明确表述为“据某某综述转引……”，不可写成一手实验发现。
3. **缺证据强制留空标记**：凡是论证需要支撑但 `evidence.csv` 中尚无已核实证据（包括 `human_verified == FALSE` 的条目）之处，**严禁自行补充结论、估算数字或编造引用**，必须原地写入 `[EVIDENCE NEEDED: 具体缺失的证据内容]`。
4. **必须显式回应全部矛盾**：`contradictions.md` 中的每一条 `CON-xx` 编号都必须在 `manuscript.md` 中被明确引用并展开对比讨论，禁止把争议写成共识。
5. **严禁因果越界**：对 `study_design` 为 `cross_sectional` 或 `observational` 的证据，只能使用“相关”“关联”“伴随”等描述，绝不允许写成“导致”“引起”“证明因果”。

### 完成后校验
完成初稿后，立即在 `audit_log.md` 追加本次会话记录，并运行：
```bash
make validate
```
确保 `Errors: 0`（草稿期允许保留清晰的 `[EVIDENCE NEEDED]` Warning）。
