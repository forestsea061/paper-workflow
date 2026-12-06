# Evidence-First Paper Workflow（循证 AI 论文写作与独立审查工作流）

[![Verify Evidence Workflow](https://github.com/forestsea061/paper-workflow/actions/workflows/verify-workflow.yml/badge.svg)](https://github.com/forestsea061/paper-workflow/actions/workflows/verify-workflow.yml)
[![Code License: MIT](https://img.shields.io/badge/Code%20License-MIT-blue.svg)](LICENSE-CODE)
[![Paper & Docs License: CC BY 4.0](https://img.shields.io/badge/Paper%20License-CC%20BY%204.0-lightgrey.svg)](LICENSE-PAPER)

一套专为 **Codex** 与 **Claude Code** 设计的**6 文件循证论文写作 + Clean-Room 独立审查**开源工作流。

它把系统综述（PRISMA）的严谨性、软件工程的契约校验门禁（Evidence Gate）与无上下文代码审查（Clean-Room Audit）结合在一起，专门解决 AI 辅助写论文时的 4 大痛点：

1. **防跑题**：用冻结锁（`protocol.lock`）锁定研究范围、纳排标准与大纲，禁止 Agent 边检索边修改研究目标；
2. **防幻觉**：强制区分一手发现、转引与作者推断，未人工核实的证据禁止入稿，缺证据处必须标 `[EVIDENCE NEEDED]`；
3. **防和稀泥**：专门设立 `contradictions.md` 登记文献分歧（`CON-xx`），校验脚本强制要求正文覆盖每一处学术争议；
4. **独立对抗审稿**：一键生成剥离写作历史与 `audit_log.md` 的 Clean-Room 审查包，在独立会话中逐段排查引用失真、数字错误、因果外推与反例遗漏。

---

## 一、核心架构图

```mermaid
flowchart LR
    P["1. protocol.md + protocol.lock (方案冻结)"] --> S["2. search_log.csv (可复现检索)"]
    S --> E["3. evidence.csv <-> evidence.xlsx (双向同步 + 人工核实)"]
    E --> C["4. contradictions.md (矛盾台账 CON-xx)"]
    E --> M["5. manuscript.md (证据门控写作 / EVIDENCE NEEDED)"]
    C --> M
    M --> V["validate_workflow.py (自动化硬门禁)"]
    V --> B["build_audit_bundle.py (隔离构建 Clean-Room 审查包)"]
    B --> A["6. 独立 Agent 会话审查 -> audit_report.md"]
    A --> L["audit_log.md -> export_ai_disclosure.py (投稿 AI 使用声明)"]
```

---

## 二、为什么采用 `evidence.csv` 真源 + `evidence.xlsx` 双向同步？

- **为什么 Git 真源用 `evidence.csv`**：`.xlsx` 是二进制压缩包，在 GitHub Pull Request 中无法逐行对比改动（`git diff`），也极易引发分支合并冲突；而纯文本 CSV 让每次证据增删与核实状态变化都清晰可审、可直接被 CI 脚本解析。
- **为什么配套双向同步 `evidence.xlsx`**：人工核查大量文献摘录和原文逐字引文时，Excel 的列宽、自动换行、冻结表头、状态颜色高亮和下拉校验（`claim_type`、`evidence_level`、`human_verified`）远比纯文本舒服。
- **零外部依赖实现**：[sync_evidence_xlsx.py](scripts/sync_evidence_xlsx.py) 100% 基于 Python 标准库实现原生 OOXML（`.xlsx`）读写，**无需安装 `openpyxl` 或 `pandas`** 即可生成带样式和下拉验证的 Excel 文件，并在人工核实后无损回写到 `evidence.csv`。

---

## 三、仓库目录结构

```text
evidence-first-paper-workflow/
├── AGENTS.md                         # Codex 全局红线与状态机规则
├── CLAUDE.md                         # Claude Code 全局规则（与 AGENTS.md 同步）
├── protocol.md                       # ① 研究问题、纳排标准、证据等级、论文大纲
├── protocol.lock                     #    protocol.md 的 SHA-256 冻结校验锁
├── search_log.csv                    # ② 可复现检索日志
├── evidence.csv                      # ③ 证据库 Git 真源（18 字段）
├── contradictions.md                 # ④ 文献矛盾与争议台账（CON-xx）
├── manuscript.md                     # ⑤ 证据门控论文草稿（[EV-xxx] / [EVIDENCE NEEDED]）
├── audit_log.md                      # ⑥ AI 模型、Prompt、人工修订与耗时审计日志
├── sources/                          # 原始文献 PDF 或文本摘录目录（大文件不入 Git）
├── prompts/                          # 6 个分阶段 Prompt 模板（01_protocol ~ 06_independent_audit）
├── audit/                            # 独立审查报告模板与 Clean-Room 打包输出目录
├── scripts/
│   ├── protocol_lock.py              # 冻结 / 校验 protocol.md 哈希锁
│   ├── sync_evidence_xlsx.py         # evidence.csv <-> evidence.xlsx 零依赖双向同步
│   ├── validate_workflow.py          # 7 项工作流硬门禁（草稿模式 / --release 定稿模式）
│   ├── build_audit_bundle.py         # 构建隔离历史对话与 audit_log.md 的审查包
│   └── export_ai_disclosure.py       # 从 audit_log.md 生成中英文投稿 AI 使用声明
├── tests/
│   └── test_workflow.py              # 完整单元测试（覆盖正常路径与所有违规拦截）
├── .github/workflows/
│   └── verify-workflow.yml           # GitHub Actions 自动验证门禁与测试
└── Makefile                          # 快捷命令入口
```

---

## 四、在 Codex / Claude Code 中的 6 步实操流

> 仓库内置了一套完整标注为 **`[模板示例数据]`** 的最小演进样例，克隆后即可直接运行全套命令体验。

1. **制定并冻结研究方案（Phase 1）**  
   使用 [prompts/01_protocol.md](prompts/01_protocol.md) 与 Agent 共同完善 `protocol.md`，人工确认后立即冻结：
   ```bash
   make freeze
   ```
2. **执行并记录文献检索（Phase 2）**  
   使用 [prompts/02_literature_search.md](prompts/02_literature_search.md) 运行检索并记录筛选漏斗到 `search_log.csv`。
3. **提取证据并转入 Excel 人工核实（Phase 3）**  
   将文献放入 `sources/`，使用 [prompts/03_evidence_extraction.md](prompts/03_evidence_extraction.md) 提取条目到 `evidence.csv`（`human_verified` 自动保持 `FALSE`），然后导出 Excel 人工核对原文：
   ```bash
   make excel                # 生成带颜色标识与下拉菜单的 evidence.xlsx
   # 人工对照原文核实后，将对应行的 human_verified 改为 TRUE 并填入 verified_by / verified_at
   make sync-from-excel      # 将核实结果回写到 Git 真源 evidence.csv
   ```
4. **梳理相互矛盾的文献结论（Phase 4）**  
   使用 [prompts/04_contradictions.md](prompts/04_contradictions.md) 登记学术争议至 `contradictions.md`（使用 `CON-01`、`CON-02` 编号）。
5. **证据门控撰写与门禁校验（Phase 5）**  
   使用 [prompts/05_evidence_gated_writing.md](prompts/05_evidence_gated_writing.md) 撰写 `manuscript.md`，并随时运行校验：
   ```bash
   make validate             # 草稿校验：检查锁、未核实引用、推断误用、矛盾覆盖，并列出 [EVIDENCE NEEDED]
   make release-check        # 定稿校验：只要仍有 [EVIDENCE NEEDED] 即阻断通过
   ```
6. **构建 Clean-Room 审查包 & 独立会话审计（Phase 6）**  
   初稿完成后，运行打包命令生成只包含审查必要材料的干净目录：
   ```bash
   make audit-bundle
   ```
   随后**新建一个完全空白、无历史写作上下文的 Codex 或 Claude Code 会话**，让它只读取 `audit/bundle/`（遵循 `audit/bundle/AUDIT_PROMPT.md`）并输出 `audit/audit_report.md`。最后生成投稿所需 AI 使用声明：
   ```bash
   make disclosure           # 生成中英文 AI 使用声明至 audit/ai_disclosure.md
   ```

---

## 五、CI 与脚本自动化门禁清单

`scripts/validate_workflow.py`（以及 `.github/workflows/verify-workflow.yml`）会自动拦截以下违规行为：

- **协议篡改**：`protocol.md` 与 `protocol.lock` SHA-256 不一致；
- **越权引用**：`manuscript.md` 引用了不存在的 `EV-xxx`、尚未人工核实的条目（`human_verified != TRUE`），或把 `author_inference` 当作实证结论引用；
- **转引提醒**：当正文引用 `secondary_citation` 时自动给出提示，督促回溯一手原文；
- **粉饰争议**：`contradictions.md` 中记录的 `CON-xx` 未在 `manuscript.md` 中得到回应；
- **缺口清零检查**：草稿模式输出 `[EVIDENCE NEEDED]` 待补列表，`--release` 定稿模式直接报错阻断；
- **基础数据规范**：CSV 表头与枚举值合法性、检索漏斗数量合理性、`audit_log.md` 会话记录完整性、敏感凭据与超大文件扫描。

---

## 六、可选导出格式（Word / PDF）

如本机已安装 [Pandoc](https://pandoc.org/)，可使用 `Makefile` 一键将 `manuscript.md` 导出为导师批注用的 `.docx` 或 PDF：

```bash
make word   # 导出至 build/manuscript.docx
make pdf    # 导出至 build/manuscript.pdf（需同时配置 LaTeX/Typst PDF 引擎）
```

---

## 七、高中历史教研特化版（`--profile history-edu`）

面向《中学历史教学参考》《历史教学》等中学历史教研论文，本仓库内置可独立启用的 **`history-edu`** 配置档（`profiles/history-edu/` + `prompts/history-edu/`），在保持通用工作流零外部依赖的前提下新增以下特化门禁：

1. **四类学科证据前缀**：支持 `[LIT-xxx]`（期刊/专著）、`[STD-xxx]`（课标/统编教材）、`[SRC-xxx]`（原始史料）、`[DAT-xxx]`（课堂实证与学生样卷）；并在 `DAT-xxx` 字段中拦截疑似未脱敏手机号与身份证号。
2. **GB/T 7714 正文-文末一一映射**：自动提取正文数字角标（支持 `[1]`、`[1-3]` 及导出转义形式）与文末 `## 参考文献`，阻断“文末孤立文献”与“正文悬空角标”，并检查 `[J]/[M]/[S]` 文献类型标识。
3. **统编全五册标准课名校验**：依据 [textbook_catalog.json](profiles/history-edu/textbook_catalog.json) 核验《中外历史纲要（上/下）》及《选择性必修 1/2/3》全部课号与课名，拦截混写错名，并对 2019 旧版与现行修订版《纲要（上）》课序差异给出版本提醒。
4. **措辞分寸、去 AI 腔与 D0/D1 实证落差门禁**：依据 [style_rules.json](profiles/history-edu/style_rules.json) 扫描高危绝对化表述与中文教研 AI 腔（自动豁免引号内原文史料/教材摘录）；若台账中尚无已核实 `DAT-xxx` 课堂实证数据，则在正文宣称“教学实践表明显著提升”时触发告警或定稿阻断。
5. **Clean-Room 双视角圆桌审查与保护锁润色**：`make audit-bundle-history` 将 [06_roundtable_clean_room.md](prompts/history-edu/06_roundtable_clean_room.md)（一线历史教研员 vs 教育实证测量专家）与教材目录打包至独立审查目录；配套 [07_aigc_polish_guarded.md](prompts/history-edu/07_aigc_polish_guarded.md) 与 [08_rebuttal_evidence_response.md](prompts/history-edu/08_rebuttal_evidence_response.md) 用于不伤及史料页码的降 AI 腔润色与期刊返修回应。

**快速体验内置历史教研模板示例（或指定自己的论文目录）**：

```bash
make validate-history                              # 运行 profiles/history-edu/demo 示例草稿门禁
make audit-bundle-history                          # 构建 Clean-Room 双视角圆桌审查包
HISTORY_ROOT=/path/to/your-history-paper make validate-history
HISTORY_ROOT=/path/to/your-history-paper make release-check-history
```

---

## 八、开源协议与引用

- **双开源协议**（详见 [LICENSE](LICENSE)）：
  - 脚本、测试与自动化工作流（`scripts/`、`tests/`、`.github/`、`Makefile`）：[MIT License](LICENSE-CODE)
  - 论文框架、提示词模板与文档（`protocol.md`、`prompts/`、`docs`、`README.md`）：[CC BY 4.0](LICENSE-PAPER)
- **引用本工作流**：点击 GitHub 右侧栏 **"Cite this repository"**（元数据定义于 [CITATION.cff](CITATION.cff)）。
