# Phase 1 Prompt：研究方案制定与边界锁定（Protocol Design）

> **适用工具**：Codex / Claude Code  
> **读写权限**：可读写 `protocol.md`、追加 `audit_log.md`；**禁止**提前撰写 `manuscript.md` 或修改其他阶段文件。

---

请作为系统综述方法学顾问，协助我制定并完善 `protocol.md`。

### 任务要求
1. 明确列出 2-3 个可验证的核心研究问题（`RQ1`, `RQ2`, ...）。
2. 使用 PICO/PECO 或清晰的范围界定框架写明研究对象、干预/暴露、对照与结局指标。
3. 制定可操作、客观的**文献纳入标准（Inclusion Criteria）**与**排除标准（Exclusion Criteria）**。
4. 明确证据等级（Level I–V），区分 RCT、队列研究、横断面研究、综述转引（`secondary_citation`）与作者推断（`author_inference`）。
5. 确定固定的论文章节大纲。

### 约束条件
- **禁止**在本阶段开始撰写 `manuscript.md` 正文。
- 如果我的研究目标存在过于宽泛或无法验证之处，请先提出尖锐的质疑和收窄建议，再更新 `protocol.md`。
- 本次会话结束后，请提醒我执行 `make freeze` 锁定 `protocol.md`，并在 `audit_log.md` 中追加本次会话记录。
