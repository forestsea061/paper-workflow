#!/usr/bin/env python3
"""高中历史教研特化版校验规则（零外部依赖，仅使用 Python 3.12 标准库）。

提供以下 4 项特化检查：
1. check_gbt7714_citation_mapping: 正文数字角标 [1]/[1-3] 与文末参考文献一一映射及 GB/T 7714 文献类型标识核查
2. check_textbook_citations: 统编版高中历史全五册标准课名/课号/版本校验
3. check_style_and_overclaims: 措辞分寸表、AI 腔高频模式与 D0/D1 实证落差门禁（自动豁免引号内原文）
4. check_dat_privacy: DAT-xxx 课堂实证数据脱敏检查（拦截疑似未脱敏手机号与身份证号）
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Protocol

REF_HEADING_RE = re.compile(
    r"^#{1,3}\s*\*{0,2}参考文献(?:[（(][^）)\n]*[）)])?\*{0,2}\s*$",
    re.MULTILINE,
)
REF_ENTRY_RE = re.compile(r"^\s*(?:[-*]\s*)?\\?\[(\d+)\\?\]\s*(.+)$", re.MULTILINE)
GBT_TYPE_CODE_RE = re.compile(r"\\?\[(?:J|M|S|D|N|C|R|P|G|EB/OL|J/OL|M/OL)\\?\]")

FENCED_CODE_RE = re.compile(r"```[\s\S]*?```")
INLINE_CODE_RE = re.compile(r"`[^`\n]*`")
QUOTED_TEXT_RE = re.compile(r'“[^”\n]*”|「[^」\n]*」|『[^』\n]*』|"[^"\n]*"')

EVIDENCE_NEEDED_RE = re.compile(r"\[EVIDENCE NEEDED(?::[^\]]*)?\]")
MD_LINK_RE = re.compile(r"\[[^\]]+\]\([^)\n]+\)")
MD_REF_DEF_RE = re.compile(r"^\s*\[[^\]]+\]:\s*\S+.*$", re.MULTILINE)
NUMERIC_CITE_RE = re.compile(
    r"\\?\[(\s*\d+(?:\s*(?:[-–—~]\s*\d+|[,，;；]\s*\d+))*\s*)\\?\]"
)

PHONE_RE = re.compile(r"(?<![\d.])1[3-9]\d{9}(?!\d)")
ID_CARD_RE = re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")
MAP_TITLE_SUFFIX_RE = re.compile(r"图(?:[（(][^）)\n]*[）)])?$")


class ReportSink(Protocol):
    def add_error(self, msg: str) -> None: ...
    def add_warning(self, msg: str) -> None: ...
    def add_info(self, msg: str) -> None: ...


def normalize_title(title: str) -> str:
    """规范化课名标点与空白以便精确比对。"""
    cleaned = re.sub(r"\s+", "", title)
    return (
        cleaned.replace("：", ":")
        .replace("——", "-")
        .replace("—", "-")
        .replace("“", '"')
        .replace("”", '"')
    )


def split_body_and_references(manuscript_text: str) -> tuple[str, str | None]:
    """将手稿拆分为正文与「参考文献」节。"""
    match = REF_HEADING_RE.search(manuscript_text)
    if match is None:
        return manuscript_text, None
    return manuscript_text[: match.start()], manuscript_text[match.end() :]


def strip_quotes_and_code(text: str) -> str:
    """移除代码块、行内代码与引号内逐字引文，避免误伤原始史料与教材引文。"""
    cleaned = FENCED_CODE_RE.sub(" ", text)
    cleaned = INLINE_CODE_RE.sub(" ", cleaned)
    cleaned = QUOTED_TEXT_RE.sub(" ", cleaned)
    return cleaned


def _expand_numeric_group(group_text: str) -> list[int]:
    numbers: list[int] = []
    parts = re.split(r"[,，;；]", group_text)
    for part in parts:
        token = part.strip()
        if not token:
            continue
        range_match = re.match(r"^(\d+)\s*[-–—~]\s*(\d+)$", token)
        if range_match:
            start = int(range_match.group(1))
            end = int(range_match.group(2))
            if start <= end and (end - start) <= 100:
                numbers.extend(range(start, end + 1))
            else:
                numbers.extend([start, end])
        elif token.isdigit():
            numbers.append(int(token))
    return numbers


def check_gbt7714_citation_mapping(
    manuscript_text: str,
    report: ReportSink,
    release_mode: bool = False,
) -> None:
    """校验正文数字角标与文末参考文献列表是否一一映射，并检查 GB/T 7714 类型标识。"""
    body_text, ref_text = split_body_and_references(manuscript_text)

    clean_body = FENCED_CODE_RE.sub(" ", body_text)
    clean_body = INLINE_CODE_RE.sub(" ", clean_body)
    clean_body = EVIDENCE_NEEDED_RE.sub(" ", clean_body)
    clean_body = MD_REF_DEF_RE.sub(" ", clean_body)
    clean_body = MD_LINK_RE.sub(" ", clean_body)

    body_nums: set[int] = set()
    for match in NUMERIC_CITE_RE.finditer(clean_body):
        for num in _expand_numeric_group(match.group(1)):
            body_nums.add(num)

    ref_nums: set[int] = set()
    if ref_text is not None:
        seen_ref_entries: set[int] = set()
        for match in REF_ENTRY_RE.finditer(ref_text):
            num = int(match.group(1))
            entry_body = match.group(2).strip()
            if num in seen_ref_entries:
                report.add_warning(
                    f"[参考文献重复编号] 文末参考文献存在重复编号 [{num}]"
                )
            seen_ref_entries.add(num)
            ref_nums.add(num)
            if not GBT_TYPE_CODE_RE.search(entry_body):
                report.add_warning(
                    f"[GB/T 7714 标识提醒] 参考文献 [{num}] 未检测到标准文献类型标识（如 [J]/[M]/[S]/[D]）"
                )

        if body_nums and not ref_nums:
            report.add_error(
                "[参考文献缺失条目] 正文标注了数字角标，但「参考文献」节未解析到任何 `[n]` 格式条目"
            )
    elif body_nums:
        report.add_error(
            "[缺少参考文献节] 正文标注了数字角标，但手稿缺少 `## 参考文献` 节"
        )

    if not body_nums and ref_text is None:
        msg = "manuscript.md 尚未建立「## 参考文献」及正文 GB/T 7714 数字角标映射"
        if release_mode:
            report.add_warning(msg)
        else:
            report.add_info(msg)
        return

    for num in sorted(ref_nums - body_nums):
        report.add_error(
            f"[孤立参考文献] 文末参考文献 [{num}] 未在正文中标注对应角标（违反 GB/T 7714 一一映射规范）"
        )

    for num in sorted(body_nums - ref_nums):
        report.add_error(
            f"[悬空正文角标] 正文标注了角标 [{num}]，但文末「参考文献」中未找到对应条目"
        )


def check_textbook_citations(
    manuscript_text: str,
    catalog_path: Path,
    report: ReportSink,
) -> None:
    """对照统编版高中历史全五册目录核验课名、课号与修订版本差异。"""
    if not catalog_path.is_file():
        report.add_warning(f"未找到统编教材目录配置文件，跳过课名校验: {catalog_path}")
        return

    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    books = catalog.get("books", [])
    alias_to_book: dict[str, dict[str, object]] = {}
    all_aliases: list[str] = []
    for book in books:
        for alias in book.get("aliases", []):
            alias_to_book[alias] = book
            all_aliases.append(alias)

    if not all_aliases:
        return

    # 按长度降序排列，防止短别名抢先匹配
    all_aliases.sort(key=len, reverse=True)
    alias_pattern = "|".join(re.escape(a) for a in all_aliases)
    citation_re = re.compile(
        rf"《?(?P<book>{alias_pattern})》?[^。\n；;《》第]{{0,16}}?第\s*(?P<num>\d+)\s*课\s*《(?P<title>[^》\n]{{2,40}})》"
    )
    lesson_only_re = re.compile(
        rf"《?(?P<book>{alias_pattern})》?[^。\n；;《》第]{{0,16}}?第\s*(?P<num>\d+)\s*课(?!\s*《)"
    )

    body_without_code = FENCED_CODE_RE.sub(" ", manuscript_text)
    for match in citation_re.finditer(body_without_code):
        alias = match.group("book")
        book = alias_to_book[alias]
        canonical_name = str(book["canonical_name"])
        lessons: dict[str, str] = book.get("lessons", {})  # type: ignore[assignment]
        legacy_lessons: dict[str, str] = book.get("legacy_2019_lessons", {})  # type: ignore[assignment]

        num_str = str(int(match.group("num")))
        cited_title = match.group("title").strip()
        norm_cited = normalize_title(cited_title)

        expected_current = lessons.get(num_str)
        expected_legacy = legacy_lessons.get(num_str)

        if expected_current is None and expected_legacy is None:
            report.add_error(
                f"[教材课号越界] 《{canonical_name}》不存在第 {num_str} 课（共 {len(lessons)} 课），"
                f"请核查《{cited_title}》所属册别与课号"
            )
            continue

        if expected_current is not None and norm_cited == normalize_title(expected_current):
            continue

        if expected_legacy is not None and norm_cited == normalize_title(expected_legacy):
            cur_num = next(
                (k for k, v in lessons.items() if normalize_title(v) == norm_cited),
                None,
            )
            if cur_num is not None:
                report.add_warning(
                    f"[教材版本课号差异] 《{canonical_name}》第 {num_str} 课《{cited_title}》"
                    f"为 2019 旧版课号，现行修订版为第 {cur_num} 课，请核对所引教材印次"
                )
            else:
                report.add_warning(
                    f"[教材版本课名差异] 《{canonical_name}》第 {num_str} 课《{cited_title}》"
                    f"为 2019 旧版课名，现行修订版为《{expected_current}》，请核对所引教材印次"
                )
            continue

        if MAP_TITLE_SUFFIX_RE.search(cited_title):
            continue

        if expected_current is not None:
            report.add_error(
                f"[教材课名错误] 《{canonical_name}》第 {num_str} 课被写作《{cited_title}》，"
                f"现行统编教材标准课名为《{expected_current}》"
            )

    for match in lesson_only_re.finditer(body_without_code):
        alias = match.group("book")
        book = alias_to_book[alias]
        canonical_name = str(book["canonical_name"])
        lessons = book.get("lessons", {})  # type: ignore[assignment]
        legacy_lessons = book.get("legacy_2019_lessons", {})  # type: ignore[assignment]
        num_str = str(int(match.group("num")))
        if num_str not in lessons and num_str not in legacy_lessons:
            report.add_error(
                f"[教材课号越界] 《{canonical_name}》不存在第 {num_str} 课（共 {len(lessons)} 课），"
                "请核查所属册别与课号"
            )


def check_style_and_overclaims(
    manuscript_text: str,
    evidence_map: dict[str, dict[str, str]],
    rules_path: Path,
    report: ReportSink,
    release_mode: bool = False,
) -> None:
    """检查绝对化/争议词、中文教研 AI 腔及 D0/D1 无实证数据时的成效宣称越界。"""
    if not rules_path.is_file():
        report.add_warning(f"未找到写作风格规则配置，跳过措辞检查: {rules_path}")
        return

    rules = json.loads(rules_path.read_text(encoding="utf-8"))
    body_only, _ = split_body_and_references(manuscript_text)
    prose = strip_quotes_and_code(body_only)

    # 1. 高危绝对化/争议表述扫描
    for item in rules.get("overclaim_terms", []):
        term = item["term"]
        suggestion = item["suggestion"]
        if term.isascii():
            hit = re.search(rf"\b{re.escape(term)}\b", prose, flags=re.IGNORECASE)
        else:
            hit = re.search(re.escape(term), prose)
        if hit:
            report.add_warning(
                f"[措辞分寸提醒] 正文出现高风险绝对化/争议表述「{term}」：{suggestion}"
            )

    # 2. 中文教研高频 AI 腔扫描
    for item in rules.get("ai_tone_patterns", []):
        label = item["label"]
        pattern = item["pattern"]
        suggestion = item["suggestion"]
        hit = re.search(pattern, prose)
        if hit:
            snippet = hit.group(0).strip()
            report.add_warning(
                f"[AI腔风险提示] 命中「{label}」（示例片段：「{snippet}」）：{suggestion}"
            )

    # 3. D0/D1 实证落差门禁：无已人工核实 DAT-xxx 时禁止写出已证明教学成效
    has_verified_dat = any(
        ev_id.startswith("DAT-")
        and row.get("human_verified") == "TRUE"
        and row.get("claim_type") != "author_inference"
        for ev_id, row in evidence_map.items()
    )
    if not has_verified_dat:
        for item in rules.get("empirical_effectiveness_patterns", []):
            hit = re.search(item["pattern"], prose)
            if hit:
                snippet = hit.group(0).strip()
                msg = (
                    f"[实证落差门禁] 证据台账尚无已人工核实的 DAT-xxx 课堂实证数据，"
                    f"但正文出现成效宣称「{snippet}」；请降级为教学设计构想/预设方案，"
                    "或补录脱敏核验后的 DAT-xxx 样本。"
                )
                if release_mode:
                    report.add_error(msg)
                else:
                    report.add_warning(msg)


def check_dat_privacy(
    evidence_map: dict[str, dict[str, str]],
    report: ReportSink,
) -> None:
    """检查 DAT-xxx 教学实证数据中是否残留未脱敏手机号或身份证号。"""
    for ev_id, row in sorted(evidence_map.items()):
        if not ev_id.startswith("DAT-"):
            continue
        for val in row.values():
            if not val:
                continue
            if PHONE_RE.search(val) or ID_CARD_RE.search(val):
                report.add_error(
                    f"[学生隐私风险] {ev_id} 疑似包含未脱敏手机号或身份证号，请立即脱敏"
                )
                break
