# CLAUDE.md — 循证 AI 论文写作与独立审查工作流规则（Claude Code 规范）

本仓库实现了面向 **Claude Code / Codex** 的「6 文件循证论文写作 + Clean-Room 独立审查」工作流。Claude Code 在本仓库执行任何读写任务时，必须严格遵守以下阶段规范与 6 条硬红线。

> 注：本文件与 [AGENTS.md](AGENTS.md) 保持规则完全同步。

---

## 一、6 核心文件与状态机阶段

| 阶段 | 核心文件 | 职责边界 |
| :--- | :--- | :--- |
| **Phase 1: 方案制定** | `protocol.md` (+ `protocol.lock`) | 锁定研究问题（RQ）、文献纳排标准、证据等级与固定大纲；一旦执行 `make freeze` 冻结即禁止随意修改。 |
| **Phase 2: 文献检索** | `search_log.csv` | 记录数据库、检索式、日期、筛选漏斗与排除原因；仅可按冻结的 `protocol.md` 检索。 |
| **Phase 3: 证据提取** | `evidence.csv` ↔ `evidence.xlsx` | 逐篇提取关键数据、样本量、研究设计、DOI、页码、段落及逐字引文，区分一手发现、转引与推断。`evidence.csv` 为 Git 真源，`evidence.xlsx` 仅作人工审阅界面。 |
| **Phase 4: 矛盾识别** | `contradictions.md` | 使用 `CON-xx` 编号专门登记不同文献间的冲突结论、研究设计差异与调节变量。 |
| **Phase 5: 证据门控写作** | `manuscript.md` | 严格基于人工已核实（`human_verified=TRUE`）且非 `author_inference` 的证据撰写，每个实证断言必须附 `[EV-xxx]`，缺证据写 `[EVIDENCE NEEDED: ...]`。 |
| **Phase 6: 独立审查与审计** | `audit_log.md` & `audit/bundle/` | 每次 AI 操作后追加记录至 `audit_log.md`；初稿完成后通过 `make audit-bundle` 生成只读隔离包，**另开无历史上下文的新会话**逐段审计并输出 `audit/audit_report.md`。 |

---

## 二、6 条绝对硬红线（Hard Rules）

1. **冻结后严禁擅自修改 `protocol.md`**：只要仓库存在 `protocol.lock`（或进入 Phase 2 及以后阶段），任何 Agent 均不得修改 `protocol.md`。若人类研究团队确需修订方案，必须由人工决定、说明理由并重新执行 `make freeze`，同时在 `audit_log.md` 记录变更。
2. **严禁 Agent 自行把 `human_verified` 设为 `TRUE`**：在向 `evidence.csv` 提取新条目时，`human_verified` 必须强制设为 `FALSE`，`verified_by` 和 `verified_at` 留空。只能由人类审阅原始文献后在 `evidence.xlsx`（配合 `make excel` / `make sync-from-excel`）或手动确认后标记为 `TRUE`。
3. **严禁凭空补充未核实结论、数字或引用**：`manuscript.md` 中禁止出现未在 `evidence.csv` 核实通过的数据或文献。缺少证据时，**必须**就地保留 `[EVIDENCE NEEDED: 具体缺失内容]` 占位符。
4. **严禁把 `author_inference` 当作实证发现引用**：`claim_type=author_inference` 仅可用于记录作者推理备忘，禁止在 `manuscript.md` 作为实证引用；引用 `claim_type=secondary_citation` 时必须明确注明“转引自某某综述”，不得伪装为一手实证，并提示人工追溯一手文献。
5. **严禁抹平 `contradictions.md` 中的学术分歧**：`contradictions.md` 中登记的每一条 `CON-xx`，都必须在 `manuscript.md` 中显式出现并客观讨论分歧来源（研究设计、样本或任务复杂度差异），不得写成已达成共识。
6. **强制审计日志与 Clean-Room 独立审查隔离**：
   - 每次 AI 会话结束时，必须向 `audit_log.md` 追加一条结构化记录（模型、Prompt、改动文件、事实核查状态与耗时）。
   - 执行 Phase 6 独立审查时，**严禁**在写作同一会话中进行，**严禁**读取 `audit_log.md` 或 `prompts/01..05_*.md`，只能以 `audit/bundle/` 中的只读审查包作为全部输入。

---

## 三、各阶段 Prompt 模板位置

- `prompts/01_protocol.md` — 制定与评审 `protocol.md`
- `prompts/02_literature_search.md` — 检索与登记 `search_log.csv`
- `prompts/03_evidence_extraction.md` — 逐篇提取 `evidence.csv`（强制未核实）
- `prompts/04_contradictions.md` — 交叉对比生成 `contradictions.md`
- `prompts/05_evidence_gated_writing.md` — 基于已核实证据撰写 `manuscript.md`
- `prompts/06_independent_audit.md` — Clean-Room 独立审查（逐段核对 4 项风险）
- 高中历史教研特化版（`--profile history-edu`，支持 `LIT/STD/SRC/DAT` 四类证据前缀）：
  - `prompts/history-edu/05_history_evidence_drafting.md` — 历史教研证据门控写作（含 5 类防编造红旗、GB/T 7714 映射与 D0/D1 实证门禁）
  - `prompts/history-edu/06_roundtable_clean_room.md` — Clean-Room 双视角圆桌盲审（教研员 vs 实证测量专家）
  - `prompts/history-edu/07_aigc_polish_guarded.md` — 事实保护锁式去 AI 腔润色
  - `prompts/history-edu/08_rebuttal_evidence_response.md` — 期刊返修证据指针回应

---

## 四、常用检验与同步命令

```bash
make validate              # 运行全套工作流门禁（锁校验、证据门禁、矛盾覆盖、敏感扫描）
make release-check         # 定稿发布门禁（只要仍有 [EVIDENCE NEEDED] 即报错阻断）
make excel                 # 从 Git 真源 evidence.csv 导出带样式与下拉校验的 evidence.xlsx
make sync-from-excel       # 将人工在 evidence.xlsx 中勾选核实后的结果回写 evidence.csv
make audit-bundle          # 生成隔离了写作对话和 audit_log.md 的独立审查包 audit/bundle/
make disclosure            # 从 audit_log.md 生成投稿用中英文 AI 使用声明
make validate-history      # 运行历史教研特化版门禁（课名核对、GB/T 7714 映射、措辞/AI腔、隐私检查）
make release-check-history # 历史教研定稿门禁（存在 [EVIDENCE NEEDED] 或无 DAT-xxx 实证宣称即阻断）
make audit-bundle-history  # 生成双视角圆桌 Clean-Room 独立审查包
make test                  # 运行全部自动化单元测试
```
