# Phase 3 Prompt：逐篇证据提取与性质标注（Evidence Extraction）

> **适用工具**：Codex / Claude Code  
> **读写权限**：**只读** `protocol.md` 与 `sources/`；仅追加或更新未核实的 `evidence.csv` 行，并追加 `audit_log.md`。**严禁**修改任何 `human_verified` 为 `TRUE` 的已有记录，也**严禁**将新条目的 `human_verified` 设为 `TRUE`。

---

请阅读 `sources/` 中我指定的原始文献，按 `evidence.csv` 的 18 列规范逐条提取证据：
`evidence_id,citation_key,doi,authors_year,title,study_design,sample_size,method,key_data,claim_type,evidence_level,source_page,source_paragraph,verbatim_quote,human_verified,verified_by,verified_at,notes`

### 强制要求
1. **逐条独立编号**：按顺序分配 `EV-001`、`EV-002`...
2. **精确溯源定位**：必须准确填写 `doi`、`source_page`（具体页码）与 `source_paragraph`（章节及段落号），并在 `verbatim_quote` 中摘录**原始逐字英文或中文关键句**（严禁改写伪装成原文）。
3. **严格区分三种结论性质（`claim_type`）**：
   - `primary_finding`：该文献作者自己通过实验/调查直接得出的原始发现；
   - `secondary_citation`：该文献转引其他研究或综述里的结论（必须在 `notes` 中写明被转引出处，提示人工追溯一手文献）；
   - `author_inference`：阅读文献后产生的分析推断或假设（`evidence_level` 必须为 `V`，`verbatim_quote` 标明为推断备注）。
4. **严格标注研究设计（`study_design`）**：如 `RCT`、`cohort`、`cross_sectional`、`case_control`、`quasi_experimental`、`simulation`、`review`、`qualitative`、`not_applicable`。
5. **人工核验锁死为 `FALSE`**：新提取的所有记录，`human_verified` **必须填写 `FALSE`**，`verified_by` 与 `verified_at` **必须留空**。

### 完成后动作
1. 向 `audit_log.md` 追加本次提取会话记录；
2. 提示人类用户执行 `make excel` 生成 `evidence.xlsx`，对照原始 PDF 核对后再通过 `make sync-from-excel` 回写核实状态。
