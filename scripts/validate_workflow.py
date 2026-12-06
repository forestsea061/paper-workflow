#!/usr/bin/env python3
"""循证 AI 论文写作工作流门禁校验脚本（零外部依赖）。

执行 7 项自动化门禁：
1. check_protocol_lock: 校验 protocol.md 与 protocol.lock SHA-256 一致性
2. check_search_log: 校验 search_log.csv 表头、唯一 ID 与检索漏斗整数约束
3. check_evidence_table: 校验 evidence.csv 表头、唯一 EV-xxx、枚举值与已核实必填字段
4. check_contradictions: 校验 contradictions.md 中的 CON-xx 与引用的 EV-xxx 存在性
5. check_manuscript_gates:
   - 拦截未定义、未人工核实（human_verified != TRUE）及推断型（author_inference）引用
   - 对二次转引（secondary_citation）输出溯源提示
   - 检查 contradictions.md 中全部 CON-xx 是否均在正文中回应
   - 统计 [EVIDENCE NEEDED] 占位符（草稿期 Warn，--release 定稿模式 Error）
6. check_audit_log: 核验 audit_log.md 至少包含 1 条有效 AI 会话审计记录
7. check_hygiene: 检查凭据泄露与 >5 MB 大文件
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from history_edu_checks import (  # noqa: E402
    check_dat_privacy,
    check_gbt7714_citation_mapping,
    check_style_and_overclaims,
    check_textbook_citations,
)
from protocol_lock import verify_protocol  # noqa: E402
from sync_evidence_xlsx import EVIDENCE_COLUMNS, normalize_verified_flag  # noqa: E402

REPO_ROOT = SCRIPTS_DIR.parent
SUPPORTED_PROFILES = {"default", "history-edu"}

SEARCH_LOG_COLUMNS = [
    "search_id",
    "date",
    "database",
    "query",
    "filters",
    "results_count",
    "title_abstract_screened",
    "fulltext_assessed",
    "included_count",
    "exclusion_reasons",
    "operator",
    "notes",
]

VALID_CLAIM_TYPES = {"primary_finding", "secondary_citation", "author_inference"}
VALID_EVIDENCE_LEVELS = {"I", "II", "III", "IV", "V"}
EVIDENCE_ID_RE = re.compile(r"^EV-[0-9]{3,}$")
EV_TOKEN_RE = re.compile(r"\b(EV-[0-9]{3,})\b")
BRACKET_CITE_RE = re.compile(r"\[(\s*EV-[0-9]{3,}(?:\s*[,;]\s*EV-[0-9]{3,})*\s*)\]")

HISTORY_EVIDENCE_ID_RE = re.compile(r"^(?:EV|LIT|STD|SRC|DAT)-[0-9]{3,}$")
HISTORY_EV_TOKEN_RE = re.compile(r"\b((?:EV|LIT|STD|SRC|DAT)-[0-9]{3,})\b")
HISTORY_BRACKET_CITE_RE = re.compile(
    r"\[(\s*(?:EV|LIT|STD|SRC|DAT)-[0-9]{3,}(?:\s*[,;]\s*(?:EV|LIT|STD|SRC|DAT)-[0-9]{3,})*\s*)\]"
)

CON_HEADING_RE = re.compile(r"^#{2,4}\s+(CON-[0-9]{2,})\b", re.MULTILINE)
CON_TOKEN_RE = re.compile(r"\b(CON-[0-9]{2,})\b")
EVIDENCE_NEEDED_RE = re.compile(r"\[EVIDENCE NEEDED(?::([^\]]*))?\]")

MAX_FILE_BYTES = 5 * 1024 * 1024
SKIP_HYGIENE_DIRS = {".git", "build", "__pycache__", ".venv", "venv", "tests"}


def get_id_patterns(
    profile: str = "default",
) -> tuple[re.Pattern[str], re.Pattern[str], re.Pattern[str]]:
    """根据工作流配置返回证据 ID 校验与引用提取正则。"""
    if profile == "history-edu":
        return (
            HISTORY_EVIDENCE_ID_RE,
            HISTORY_EV_TOKEN_RE,
            HISTORY_BRACKET_CITE_RE,
        )
    return EVIDENCE_ID_RE, EV_TOKEN_RE, BRACKET_CITE_RE

SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("GitHub Classic Token", re.compile(r"ghp_[A-Za-z0-9]{20,}")),
    ("GitHub Fine-grained Token", re.compile(r"github_pat_[A-Za-z0-9_]{20,}")),
    ("OpenAI-style API Key", re.compile(r"\bsk-[A-Za-z0-9]{20,}")),
    ("AWS Access Key ID", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Private Key Block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
]


@dataclass
class ValidationReport:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    infos: list[str] = field(default_factory=list)

    def add_error(self, msg: str) -> None:
        self.errors.append(msg)

    def add_warning(self, msg: str) -> None:
        self.warnings.append(msg)

    def add_info(self, msg: str) -> None:
        self.infos.append(msg)


def check_protocol_lock(root: Path, report: ValidationReport, ignore_lock: bool = False) -> None:
    """校验 protocol.md 冻结锁。"""
    if ignore_lock:
        report.add_info("[protocol_lock] 已按 --ignore-lock 跳过方案冻结锁校验。")
        return
    ok, msg = verify_protocol(root)
    if not ok:
        report.add_error(f"[方案锁校验失败] {msg}")


def check_search_log(root: Path, report: ValidationReport) -> None:
    """校验 search_log.csv 表头、唯一 ID 与漏斗计数约束。"""
    path = root / "search_log.csv"
    if not path.is_file():
        report.add_error("缺少检索日志文件 search_log.csv")
        return

    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames:
            report.add_error("search_log.csv 缺少表头")
            return
        missing = [c for c in SEARCH_LOG_COLUMNS if c not in reader.fieldnames]
        if missing:
            report.add_error(f"search_log.csv 缺少列: {', '.join(missing)}")
            return

        seen_ids: set[str] = set()
        for row_num, row in enumerate(reader, start=2):
            if not any((v or "").strip() for v in row.values()):
                continue
            sid = (row.get("search_id") or "").strip()
            if not sid:
                report.add_error(f"search_log.csv 第 {row_num} 行缺少 search_id")
            elif sid in seen_ids:
                report.add_error(f"search_log.csv 存在重复 search_id: {sid}")
            seen_ids.add(sid)

            counts: dict[str, int] = {}
            valid_ints = True
            for col in (
                "results_count",
                "title_abstract_screened",
                "fulltext_assessed",
                "included_count",
            ):
                raw = (row.get(col) or "").strip()
                try:
                    val = int(raw)
                except ValueError:
                    report.add_error(
                        f"search_log.csv 第 {row_num} 行 ({sid}) 字段 {col}='{raw}' 不是有效整数"
                    )
                    valid_ints = False
                    continue
                if val < 0:
                    report.add_error(
                        f"search_log.csv 第 {row_num} 行 ({sid}) 字段 {col} 不能为负数"
                    )
                    valid_ints = False
                counts[col] = val

            if valid_ints:
                if not (
                    counts["results_count"]
                    >= counts["title_abstract_screened"]
                    >= counts["fulltext_assessed"]
                    >= counts["included_count"]
                    >= 0
                ):
                    report.add_error(
                        f"search_log.csv 第 {row_num} 行 ({sid}) 筛选漏斗数量不满足递减约束: "
                        f"{counts['results_count']} >= {counts['title_abstract_screened']} >= "
                        f"{counts['fulltext_assessed']} >= {counts['included_count']}"
                    )


def check_evidence_table(
    root: Path,
    report: ValidationReport,
    profile: str = "default",
) -> dict[str, dict[str, str]]:
    """校验 evidence.csv 结构与字段规范，并返回按 evidence_id 索引的字典。"""
    id_re, _, _ = get_id_patterns(profile)
    path = root / "evidence.csv"
    evidence_map: dict[str, dict[str, str]] = {}
    if not path.is_file():
        report.add_error("缺少证据真源文件 evidence.csv")
        return evidence_map

    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames:
            report.add_error("evidence.csv 缺少表头")
            return evidence_map
        missing = [c for c in EVIDENCE_COLUMNS if c not in reader.fieldnames]
        if missing:
            report.add_error(f"evidence.csv 缺少必需列: {', '.join(missing)}")
            return evidence_map

        id_hint = (
            "EV-001 或 LIT-001/STD-001/SRC-001/DAT-001"
            if profile == "history-edu"
            else "EV-001"
        )
        for row_num, raw in enumerate(reader, start=2):
            row = {col: (raw.get(col) or "").strip() for col in EVIDENCE_COLUMNS}
            if not any(row.values()):
                continue

            ev_id = row["evidence_id"]
            if not id_re.match(ev_id):
                report.add_error(
                    f"evidence.csv 第 {row_num} 行 evidence_id '{ev_id}' 格式无效（应类似 {id_hint}）"
                )
            elif ev_id in evidence_map:
                report.add_error(f"evidence.csv 存在重复 evidence_id: {ev_id}")
            else:
                evidence_map[ev_id] = row

            claim_type = row["claim_type"]
            if claim_type not in VALID_CLAIM_TYPES:
                report.add_error(
                    f"evidence.csv {ev_id} 的 claim_type='{claim_type}' 非法"
                )

            level = row["evidence_level"]
            if level not in VALID_EVIDENCE_LEVELS:
                report.add_error(
                    f"evidence.csv {ev_id} 的 evidence_level='{level}' 非法（应为 I~V）"
                )

            verified = normalize_verified_flag(row["human_verified"])
            if verified not in {"TRUE", "FALSE"}:
                report.add_error(
                    f"evidence.csv {ev_id} 的 human_verified='{row['human_verified']}' 非法（应为 TRUE 或 FALSE）"
                )
            row["human_verified"] = verified

            if claim_type != "author_inference":
                for req_col in ("doi", "source_page", "key_data"):
                    if not row[req_col]:
                        report.add_error(
                            f"evidence.csv {ev_id} 属于 {claim_type}，必须填写 {req_col}"
                        )

            if verified == "TRUE":
                if not row["verified_by"] or not row["verified_at"]:
                    report.add_error(
                        f"evidence.csv {ev_id} 已标记 human_verified=TRUE，必须填写 verified_by 与 verified_at"
                    )

    return evidence_map


def check_contradictions(
    root: Path,
    evidence_map: dict[str, dict[str, str]],
    report: ValidationReport,
    profile: str = "default",
) -> list[str]:
    """解析 contradictions.md 中登记的 CON-xx 编号并校验其引用的证据编号。"""
    _, token_re, _ = get_id_patterns(profile)
    path = root / "contradictions.md"
    if not path.is_file():
        report.add_error("缺少文献矛盾台账 contradictions.md")
        return []

    text = path.read_text(encoding="utf-8")
    con_ids: list[str] = []
    for match in CON_HEADING_RE.finditer(text):
        cid = match.group(1)
        if cid not in con_ids:
            con_ids.append(cid)

    for ev_ref in sorted(set(token_re.findall(text))):
        if ev_ref not in evidence_map:
            report.add_error(
                f"contradictions.md 引用了未在 evidence.csv 定义的证据编号: {ev_ref}"
            )

    return con_ids


def extract_manuscript_citations(text: str, profile: str = "default") -> list[str]:
    """提取正文中 [...] 格式的证据引用，排除 [EVIDENCE NEEDED: ...] 占位符。"""
    _, token_re, bracket_re = get_id_patterns(profile)
    stripped = EVIDENCE_NEEDED_RE.sub(" ", text)
    cited: list[str] = []
    for match in bracket_re.finditer(stripped):
        group_text = match.group(1)
        for ev_id in token_re.findall(group_text):
            cited.append(ev_id)
    return cited


def check_manuscript_gates(
    root: Path,
    evidence_map: dict[str, dict[str, str]],
    con_ids: list[str],
    report: ValidationReport,
    release_mode: bool = False,
    profile: str = "default",
) -> None:
    """校验 manuscript.md 的已核实引用门禁、矛盾覆盖与 [EVIDENCE NEEDED]。"""
    path = root / "manuscript.md"
    if not path.is_file():
        report.add_error("缺少手稿文件 manuscript.md")
        return

    text = path.read_text(encoding="utf-8")

    # 1. 证据引用门禁
    cited_ids = extract_manuscript_citations(text, profile=profile)
    if not cited_ids:
        label = "[EV/LIT/STD/SRC/DAT-xxx]" if profile == "history-edu" else "[EV-xxx]"
        report.add_warning(f"manuscript.md 中未检测到任何 {label} 证据引用")

    seen_cited: set[str] = set()
    for ev_id in cited_ids:
        if ev_id in seen_cited:
            continue
        seen_cited.add(ev_id)

        entry = evidence_map.get(ev_id)
        if entry is None:
            report.add_error(f"[未定义引用] manuscript.md 引用了不存在的证据编号: {ev_id}")
            continue
        if entry["claim_type"] == "author_inference":
            report.add_error(
                f"[推断越权引用] manuscript.md 严禁将 author_inference 条目 {ev_id} 当作实证引用"
            )
            continue
        if entry["human_verified"] != "TRUE":
            report.add_error(
                f"[未核实引用阻断] manuscript.md 引用了尚未人工核实的证据 {ev_id} (human_verified={entry['human_verified']})"
            )
            continue
        if entry["claim_type"] == "secondary_citation":
            report.add_info(
                f"[二次转引提醒] 正文引用了综述转引条目 {ev_id}，定稿前请优先追溯一手文献原文。"
            )

    # 2. 矛盾覆盖校验
    mentioned_cons = set(CON_TOKEN_RE.findall(text))
    for cid in con_ids:
        if cid not in mentioned_cons:
            report.add_error(
                f"[矛盾未回应] contradictions.md 中登记的争议 {cid} 未在 manuscript.md 中提及"
            )

    # 3. [EVIDENCE NEEDED] 缺口检查
    gaps = [
        (m.group(1) or "未填写缺失说明").strip()
        for m in EVIDENCE_NEEDED_RE.finditer(text)
    ]
    for idx, detail in enumerate(gaps, start=1):
        msg = f"[待补证据 #{idx}] manuscript.md 存在未填补的 [EVIDENCE NEEDED: {detail}]"
        if release_mode:
            report.add_error(msg)
        else:
            report.add_warning(msg)


def check_audit_log(root: Path, report: ValidationReport) -> None:
    """校验 audit_log.md 存在且至少包含一条有效 AI 会话记录。"""
    path = root / "audit_log.md"
    if not path.is_file():
        report.add_error("缺少审计日志文件 audit_log.md")
        return

    lines = path.read_text(encoding="utf-8").splitlines()
    data_rows = 0
    for line in lines:
        stripped = line.strip()
        if not stripped.startswith("|") or not stripped.endswith("|"):
            continue
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        if len(cells) < 8:
            continue
        first = cells[0]
        if first in {"session_id", "---", ":---"} or set(first) <= {"-", ":"}:
            continue
        if first:
            data_rows += 1

    if data_rows == 0:
        report.add_error("audit_log.md 会话记录表中至少需要 1 条有效 AI 会话审计记录")


def check_hygiene(root: Path, report: ValidationReport) -> None:
    """检查潜在密钥泄露与超大文件（跳过脚本自身与测试目录）。"""
    scripts_dir = root / "scripts"
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if set(rel.parts) & SKIP_HYGIENE_DIRS:
            continue
        if path.parent.resolve() == scripts_dir.resolve():
            continue

        size = path.stat().st_size
        if size > MAX_FILE_BYTES:
            report.add_error(
                f"[超大文件] {rel.as_posix()} 大小为 {size / (1024 * 1024):.2f} MB（超过 5 MB 限制）"
            )

        if path.suffix.lower() in {".xlsx", ".pdf", ".docx", ".zip", ".png", ".jpg"}:
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for label, pattern in SECRET_PATTERNS:
            if pattern.search(content):
                report.add_error(f"[疑似凭据泄露] {rel.as_posix()} 命中模式: {label}")


def check_rules_sync(root: Path, report: ValidationReport) -> None:
    """若同时存在 AGENTS.md 与 CLAUDE.md，校验二者共享规则正文保持完全同步。"""
    agents_path = root / "AGENTS.md"
    claude_path = root / "CLAUDE.md"
    if not (agents_path.is_file() and claude_path.is_file()):
        return

    marker = "\n## 一、"
    agents_text = agents_path.read_text(encoding="utf-8")
    claude_text = claude_path.read_text(encoding="utf-8")
    a_idx = agents_text.find(marker)
    c_idx = claude_text.find(marker)
    if a_idx == -1 or c_idx == -1 or agents_text[a_idx:] != claude_text[c_idx:]:
        report.add_error(
            "[规则文件不同步] AGENTS.md 与 CLAUDE.md 正文规则存在差异，请保持完全同步。"
        )


def _resolve_profile_config(root: Path, filename: str) -> Path:
    local = root / filename
    if local.is_file():
        return local
    return REPO_ROOT / "profiles" / "history-edu" / filename


def run_validation(
    root: Path,
    release_mode: bool = False,
    ignore_lock: bool = False,
    profile: str = "default",
) -> ValidationReport:
    """执行全部工作流门禁检查（支持 default 与 history-edu 两种 profile）。"""
    if profile not in SUPPORTED_PROFILES:
        raise ValueError(f"不支持的 profile: {profile}")

    report = ValidationReport()
    check_rules_sync(root, report)
    check_protocol_lock(root, report, ignore_lock=ignore_lock)
    check_search_log(root, report)
    evidence_map = check_evidence_table(root, report, profile=profile)
    con_ids = check_contradictions(root, evidence_map, report, profile=profile)
    check_manuscript_gates(
        root,
        evidence_map,
        con_ids,
        report,
        release_mode=release_mode,
        profile=profile,
    )
    if profile == "history-edu":
        check_dat_privacy(evidence_map, report)
        manuscript_path = root / "manuscript.md"
        if manuscript_path.is_file():
            manuscript_text = manuscript_path.read_text(encoding="utf-8")
            check_gbt7714_citation_mapping(
                manuscript_text,
                report,
                release_mode=release_mode,
            )
            check_textbook_citations(
                manuscript_text,
                _resolve_profile_config(root, "textbook_catalog.json"),
                report,
            )
            check_style_and_overclaims(
                manuscript_text,
                evidence_map,
                _resolve_profile_config(root, "style_rules.json"),
                report,
                release_mode=release_mode,
            )
    check_audit_log(root, report)
    check_hygiene(root, report)
    return report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="循证 AI 论文写作工作流门禁校验脚本")
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="仓库根目录路径（默认: 脚本上级目录）",
    )
    parser.add_argument(
        "--release",
        action="store_true",
        help="定稿发布门禁模式（任何 [EVIDENCE NEEDED] 均视为 Error）",
    )
    parser.add_argument(
        "--ignore-lock",
        action="store_true",
        help="仅在方案尚未冻结的初始起草阶段跳过 protocol.lock 校验",
    )
    parser.add_argument(
        "--profile",
        choices=sorted(SUPPORTED_PROFILES),
        default="default",
        help="校验配置档（default 或 history-edu）",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = args.root.resolve()
    report = run_validation(
        root,
        release_mode=args.release,
        ignore_lock=args.ignore_lock,
        profile=args.profile,
    )

    mode = "RELEASE" if args.release else "DRAFT"
    profile_tag = f":{args.profile}" if args.profile != "default" else ""
    print(
        f"[validate_workflow:{mode}{profile_tag}] Errors: {len(report.errors)} | "
        f"Warnings: {len(report.warnings)} | Infos: {len(report.infos)}"
    )
    for item in report.errors:
        print(f"  ERROR: {item}")
    for item in report.warnings:
        print(f"  WARN : {item}")
    for item in report.infos:
        print(f"  INFO : {item}")

    return 1 if report.errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
