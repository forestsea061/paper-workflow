#!/usr/bin/env python3
"""零外部依赖的 evidence.csv <-> evidence.xlsx 双向同步工具。

100% 基于 Python 3.12 标准库（csv, zipfile, xml.etree.ElementTree）实现：
- export: 将 Git 真源 evidence.csv 导出为带冻结表头、状态底色、自动换行与下拉校验的 evidence.xlsx
- import: 从人工核实编辑后的 evidence.xlsx（兼容 Excel/WPS 保存的 sharedStrings 与布尔列）回写 evidence.csv
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

EVIDENCE_COLUMNS: list[str] = [
    "evidence_id",
    "citation_key",
    "doi",
    "authors_year",
    "title",
    "study_design",
    "sample_size",
    "method",
    "key_data",
    "claim_type",
    "evidence_level",
    "source_page",
    "source_paragraph",
    "verbatim_quote",
    "human_verified",
    "verified_by",
    "verified_at",
    "notes",
]

COLUMN_WIDTHS: dict[str, int] = {
    "evidence_id": 13,
    "citation_key": 22,
    "doi": 25,
    "authors_year": 20,
    "title": 36,
    "study_design": 18,
    "sample_size": 24,
    "method": 28,
    "key_data": 44,
    "claim_type": 20,
    "evidence_level": 15,
    "source_page": 13,
    "source_paragraph": 20,
    "verbatim_quote": 48,
    "human_verified": 16,
    "verified_by": 16,
    "verified_at": 15,
    "notes": 38,
}

CELL_REF_RE = re.compile(r"^([A-Za-z]+)([0-9]+)$")
ILLEGAL_XML_CHARS_RE = re.compile(r"[\x00-\x08\x0B\x0C\x0E-\x1F]")

NS_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
NS_REL_DOC = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS_REL_PKG = "http://schemas.openxmlformats.org/package/2006/relationships"


def sanitize_xml_text(value: str) -> str:
    """移除 XML 1.0 不允许的控制字符并转义特殊符号。"""
    cleaned = ILLEGAL_XML_CHARS_RE.sub("", value)
    return escape(cleaned)


def col_index_to_letter(idx_zero_based: int) -> str:
    """将 0-based 列序号转换为 Excel 列名（0 -> A, 25 -> Z, 26 -> AA）。"""
    idx = idx_zero_based + 1
    letters: list[str] = []
    while idx > 0:
        idx, rem = divmod(idx - 1, 26)
        letters.append(chr(ord("A") + rem))
    return "".join(reversed(letters))


def col_letter_to_index(letters: str) -> int:
    """将 Excel 列名转换为 0-based 列序号。"""
    idx = 0
    for ch in letters.upper():
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return idx - 1


def normalize_verified_flag(value: str) -> str:
    """规范化 human_verified 字段为 TRUE 或 FALSE。"""
    norm = value.strip().upper()
    if norm in {"TRUE", "1", "YES", "Y"}:
        return "TRUE"
    if norm in {"FALSE", "0", "NO", "N", ""}:
        return "FALSE"
    return value.strip()


def read_evidence_csv(csv_path: Path) -> list[dict[str, str]]:
    """读取 evidence.csv 并校验必须字段齐全。"""
    if not csv_path.is_file():
        raise FileNotFoundError(f"未找到证据真源 CSV: {csv_path}")

    with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames:
            raise ValueError(f"{csv_path} 缺少表头")
        missing = [col for col in EVIDENCE_COLUMNS if col not in reader.fieldnames]
        if missing:
            raise ValueError(f"{csv_path} 缺少必需列: {', '.join(missing)}")

        rows: list[dict[str, str]] = []
        for raw_row in reader:
            row = {col: (raw_row.get(col) or "") for col in EVIDENCE_COLUMNS}
            if not any(v.strip() for v in row.values()):
                continue
            row["human_verified"] = normalize_verified_flag(row["human_verified"])
            rows.append(row)
        return rows


def build_styles_xml() -> str:
    """生成符合 ECMA-376 规范的 xl/styles.xml（fill 0/1 保留，2 起为状态底色）。"""
    return """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <fonts count="2">
    <font>
      <sz val="11"/>
      <name val="Calibri"/>
    </font>
    <font>
      <b/>
      <sz val="11"/>
      <color rgb="FFFFFFFF"/>
      <name val="Calibri"/>
    </font>
  </fonts>
  <fills count="5">
    <fill>
      <patternFill patternType="none"/>
    </fill>
    <fill>
      <patternFill patternType="gray125"/>
    </fill>
    <fill>
      <patternFill patternType="solid">
        <fgColor rgb="FF1F4E78"/>
        <bgColor indexed="64"/>
      </patternFill>
    </fill>
    <fill>
      <patternFill patternType="solid">
        <fgColor rgb="FFE2EFDA"/>
        <bgColor indexed="64"/>
      </patternFill>
    </fill>
    <fill>
      <patternFill patternType="solid">
        <fgColor rgb="FFFFF2CC"/>
        <bgColor indexed="64"/>
      </patternFill>
    </fill>
  </fills>
  <borders count="2">
    <border>
      <left/>
      <right/>
      <top/>
      <bottom/>
      <diagonal/>
    </border>
    <border>
      <left style="thin"><color rgb="FFD0D7DE"/></left>
      <right style="thin"><color rgb="FFD0D7DE"/></right>
      <top style="thin"><color rgb="FFD0D7DE"/></top>
      <bottom style="thin"><color rgb="FFD0D7DE"/></bottom>
      <diagonal/>
    </border>
  </borders>
  <cellStyleXfs count="1">
    <xf numFmtId="0" fontId="0" fillId="0" borderId="0"/>
  </cellStyleXfs>
  <cellXfs count="4">
    <xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
    <xf numFmtId="0" fontId="1" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1">
      <alignment horizontal="center" vertical="center" wrapText="1"/>
    </xf>
    <xf numFmtId="0" fontId="0" fillId="3" borderId="1" xfId="0" applyFill="1" applyBorder="1" applyAlignment="1">
      <alignment vertical="top" wrapText="1"/>
    </xf>
    <xf numFmtId="0" fontId="0" fillId="4" borderId="1" xfId="0" applyFill="1" applyBorder="1" applyAlignment="1">
      <alignment vertical="top" wrapText="1"/>
    </xf>
  </cellXfs>
  <cellStyles count="1">
    <cellStyle name="Normal" xfId="0" builtinId="0"/>
  </cellStyles>
</styleSheet>
"""


def build_sheet_xml(rows: list[dict[str, str]]) -> str:
    """生成严格按 ECMA-376 元素顺序排列的 xl/worksheets/sheet1.xml。"""
    max_col_letter = col_index_to_letter(len(EVIDENCE_COLUMNS) - 1)
    max_row = max(1, len(rows) + 1)

    col_defs: list[str] = []
    for idx, col_name in enumerate(EVIDENCE_COLUMNS, start=1):
        width = COLUMN_WIDTHS.get(col_name, 20)
        col_defs.append(
            f'<col min="{idx}" max="{idx}" width="{width}" customWidth="1"/>'
        )

    sheet_rows: list[str] = []
    header_cells = [
        f'<c r="{col_index_to_letter(c_idx)}1" s="1" t="inlineStr">'
        f'<is><t xml:space="preserve">{sanitize_xml_text(col_name)}</t></is></c>'
        for c_idx, col_name in enumerate(EVIDENCE_COLUMNS)
    ]
    sheet_rows.append(f'<row r="1" ht="24" customHeight="1">{"".join(header_cells)}</row>')

    for r_idx, row in enumerate(rows, start=2):
        is_verified = normalize_verified_flag(row.get("human_verified", "")) == "TRUE"
        is_inference = row.get("claim_type", "").strip() == "author_inference"
        style_id = "2" if (is_verified and not is_inference) else "3"

        cells: list[str] = []
        for c_idx, col_name in enumerate(EVIDENCE_COLUMNS):
            coord = f"{col_index_to_letter(c_idx)}{r_idx}"
            val = row.get(col_name, "")
            cells.append(
                f'<c r="{coord}" s="{style_id}" t="inlineStr">'
                f'<is><t xml:space="preserve">{sanitize_xml_text(val)}</t></is></c>'
            )
        sheet_rows.append(f'<row r="{r_idx}">{"".join(cells)}</row>')

    claim_col = col_index_to_letter(EVIDENCE_COLUMNS.index("claim_type"))
    level_col = col_index_to_letter(EVIDENCE_COLUMNS.index("evidence_level"))
    verified_col = col_index_to_letter(EVIDENCE_COLUMNS.index("human_verified"))

    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">\n'
        f'  <dimension ref="A1:{max_col_letter}{max_row}"/>\n'
        '  <sheetViews>\n'
        '    <sheetView tabSelected="1" workbookViewId="0">\n'
        '      <pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>\n'
        '    </sheetView>\n'
        '  </sheetViews>\n'
        '  <sheetFormatPr defaultRowHeight="20"/>\n'
        f'  <cols>{"".join(col_defs)}</cols>\n'
        f'  <sheetData>{"".join(sheet_rows)}</sheetData>\n'
        f'  <autoFilter ref="A1:{max_col_letter}{max_row}"/>\n'
        '  <dataValidations count="3">\n'
        f'    <dataValidation type="list" allowBlank="0" showErrorMessage="1" sqref="{claim_col}2:{claim_col}1000">\n'
        '      <formula1>"primary_finding,secondary_citation,author_inference"</formula1>\n'
        '    </dataValidation>\n'
        f'    <dataValidation type="list" allowBlank="0" showErrorMessage="1" sqref="{level_col}2:{level_col}1000">\n'
        '      <formula1>"I,II,III,IV,V"</formula1>\n'
        '    </dataValidation>\n'
        f'    <dataValidation type="list" allowBlank="0" showErrorMessage="1" sqref="{verified_col}2:{verified_col}1000">\n'
        '      <formula1>"TRUE,FALSE"</formula1>\n'
        '    </dataValidation>\n'
        '  </dataValidations>\n'
        '</worksheet>\n'
    )


def export_csv_to_xlsx(csv_path: Path, xlsx_path: Path) -> int:
    """将 evidence.csv 导出为原生 OOXML 格式的 evidence.xlsx。"""
    rows = read_evidence_csv(csv_path)
    xlsx_path.parent.mkdir(parents=True, exist_ok=True)

    content_types_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
        '  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
        '  <Default Extension="xml" ContentType="application/xml"/>\n'
        '  <Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>\n'
        '  <Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>\n'
        '  <Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>\n'
        '</Types>\n'
    )

    root_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
        '  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>\n'
        '</Relationships>\n'
    )

    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">\n'
        '  <sheets>\n'
        '    <sheet name="evidence" sheetId="1" r:id="rId1"/>\n'
        '  </sheets>\n'
        '</workbook>\n'
    )

    workbook_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
        '  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>\n'
        '  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>\n'
        '</Relationships>\n'
    )

    with zipfile.ZipFile(xlsx_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types_xml.encode("utf-8"))
        zf.writestr("_rels/.rels", root_rels_xml.encode("utf-8"))
        zf.writestr("xl/workbook.xml", workbook_xml.encode("utf-8"))
        zf.writestr("xl/_rels/workbook.xml.rels", workbook_rels_xml.encode("utf-8"))
        zf.writestr("xl/styles.xml", build_styles_xml().encode("utf-8"))
        zf.writestr("xl/worksheets/sheet1.xml", build_sheet_xml(rows).encode("utf-8"))

    return len(rows)


def _load_shared_strings(zf: zipfile.ZipFile) -> list[str]:
    """读取 xl/sharedStrings.xml（若存在），兼容富文本 <r><t> 拼接。"""
    if "xl/sharedStrings.xml" not in zf.namelist():
        return []
    root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
    strings: list[str] = []
    for si in root.findall(f"{{{NS_MAIN}}}si"):
        parts = [t.text or "" for t in si.iter(f"{{{NS_MAIN}}}t")]
        strings.append("".join(parts))
    return strings


def _resolve_evidence_sheet_path(zf: zipfile.ZipFile) -> str:
    """优先查找名为 evidence 的工作表，否则取工作簿首个工作表。"""
    names = set(zf.namelist())
    if "xl/workbook.xml" in names and "xl/_rels/workbook.xml.rels" in names:
        wb_root = ET.fromstring(zf.read("xl/workbook.xml"))
        rels_root = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
        rel_map: dict[str, str] = {}
        for rel in rels_root.findall(f"{{{NS_REL_PKG}}}Relationship"):
            rid = rel.attrib.get("Id", "")
            target = rel.attrib.get("Target", "").lstrip("/")
            if not target.startswith("xl/"):
                target = f"xl/{target}"
            rel_map[rid] = target

        sheets = wb_root.findall(f".//{{{NS_MAIN}}}sheet")
        chosen_rid: str | None = None
        for sheet in sheets:
            if sheet.attrib.get("name", "").strip().lower() == "evidence":
                chosen_rid = sheet.attrib.get(f"{{{NS_REL_DOC}}}id")
                break
        if chosen_rid is None and sheets:
            chosen_rid = sheets[0].attrib.get(f"{{{NS_REL_DOC}}}id")
        if chosen_rid and chosen_rid in rel_map and rel_map[chosen_rid] in names:
            return rel_map[chosen_rid]

    if "xl/worksheets/sheet1.xml" in names:
        return "xl/worksheets/sheet1.xml"
    raise ValueError("无法在 .xlsx 中定位工作表")


def _extract_cell_text(cell: ET.Element, shared_strings: list[str]) -> str:
    """兼容 sharedStrings、inlineStr、formula string、boolean 与 numeric 单元格。"""
    cell_type = cell.attrib.get("t", "")
    if cell_type == "s":
        v_el = cell.find(f"{{{NS_MAIN}}}v")
        if v_el is None or v_el.text is None:
            return ""
        idx = int(v_el.text.strip())
        return shared_strings[idx] if 0 <= idx < len(shared_strings) else ""
    if cell_type == "inlineStr":
        is_el = cell.find(f"{{{NS_MAIN}}}is")
        if is_el is None:
            return ""
        return "".join((t.text or "") for t in is_el.iter(f"{{{NS_MAIN}}}t"))
    if cell_type == "b":
        v_el = cell.find(f"{{{NS_MAIN}}}v")
        if v_el is None or v_el.text is None:
            return ""
        return "TRUE" if v_el.text.strip() in {"1", "true", "TRUE"} else "FALSE"
    v_el = cell.find(f"{{{NS_MAIN}}}v")
    return "" if (v_el is None or v_el.text is None) else v_el.text


def read_xlsx_rows(xlsx_path: Path) -> list[dict[str, str]]:
    """从 .xlsx 中读取数据行并映射到标准 EVIDENCE_COLUMNS。"""
    if not xlsx_path.is_file():
        raise FileNotFoundError(f"未找到 Excel 文件: {xlsx_path}")

    with zipfile.ZipFile(xlsx_path, "r") as zf:
        shared_strings = _load_shared_strings(zf)
        sheet_path = _resolve_evidence_sheet_path(zf)
        sheet_root = ET.fromstring(zf.read(sheet_path))

    raw_table: list[list[str]] = []
    for row_el in sheet_root.findall(f".//{{{NS_MAIN}}}sheetData/{{{NS_MAIN}}}row"):
        row_cells: dict[int, str] = {}
        fallback_col = 0
        for cell_el in row_el.findall(f"{{{NS_MAIN}}}c"):
            coord = cell_el.attrib.get("r", "")
            match = CELL_REF_RE.match(coord)
            if match:
                col_idx = col_letter_to_index(match.group(1))
                fallback_col = col_idx + 1
            else:
                col_idx = fallback_col
                fallback_col += 1
            row_cells[col_idx] = _extract_cell_text(cell_el, shared_strings)

        if not row_cells:
            raw_table.append([])
            continue
        max_col = max(row_cells.keys())
        dense_row = [row_cells.get(i, "") for i in range(max_col + 1)]
        raw_table.append(dense_row)

    while raw_table and not any(cell.strip() for cell in raw_table[-1]):
        raw_table.pop()

    if not raw_table:
        raise ValueError(f"{xlsx_path} 工作表为空")

    headers = [h.strip() for h in raw_table[0]]
    header_index = {name: idx for idx, name in enumerate(headers) if name}
    missing = [col for col in EVIDENCE_COLUMNS if col not in header_index]
    if missing:
        raise ValueError(f"{xlsx_path} 表头缺少必需列: {', '.join(missing)}")

    parsed_rows: list[dict[str, str]] = []
    for raw_row in raw_table[1:]:
        if not any(cell.strip() for cell in raw_row):
            continue
        item: dict[str, str] = {}
        for col in EVIDENCE_COLUMNS:
            idx = header_index[col]
            item[col] = raw_row[idx] if idx < len(raw_row) else ""
        item["human_verified"] = normalize_verified_flag(item["human_verified"])
        parsed_rows.append(item)

    return parsed_rows


def import_xlsx_to_csv(
    xlsx_path: Path,
    csv_path: Path,
    dry_run: bool = False,
) -> dict[str, int]:
    """将 evidence.xlsx 审阅结果回写到 evidence.csv 并统计变更摘要。"""
    new_rows = read_xlsx_rows(xlsx_path)
    existing_by_id: dict[str, dict[str, str]] = {}
    if csv_path.is_file():
        for row in read_evidence_csv(csv_path):
            ev_id = row.get("evidence_id", "").strip()
            if ev_id:
                existing_by_id[ev_id] = row

    added = 0
    modified = 0
    newly_verified = 0
    for row in new_rows:
        ev_id = row.get("evidence_id", "").strip()
        old_row = existing_by_id.get(ev_id)
        if old_row is None:
            added += 1
            if row["human_verified"] == "TRUE":
                newly_verified += 1
        elif row != old_row:
            modified += 1
            if old_row.get("human_verified") != "TRUE" and row["human_verified"] == "TRUE":
                newly_verified += 1

    if not dry_run:
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        with csv_path.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(
                fh,
                fieldnames=EVIDENCE_COLUMNS,
                lineterminator="\n",
            )
            writer.writeheader()
            writer.writerows(new_rows)

    return {
        "total": len(new_rows),
        "added": added,
        "modified": modified,
        "newly_verified": newly_verified,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="evidence.csv <-> evidence.xlsx 零依赖双向同步工具")
    subparsers = parser.add_subparsers(dest="command", required=True)

    default_root = Path(__file__).resolve().parent.parent

    exp_p = subparsers.add_parser("export", help="将 evidence.csv 导出为带样式与校验的 evidence.xlsx")
    exp_p.add_argument("--root", type=Path, default=default_root, help="仓库根目录")
    exp_p.add_argument("--input", type=Path, default=None, help="输入 CSV 路径（默认 <root>/evidence.csv）")
    exp_p.add_argument("--output", type=Path, default=None, help="输出 XLSX 路径（默认 <root>/evidence.xlsx）")

    imp_p = subparsers.add_parser("import", help="将 evidence.xlsx 中的核实修订回写到 evidence.csv")
    imp_p.add_argument("--root", type=Path, default=default_root, help="仓库根目录")
    imp_p.add_argument("--input", type=Path, default=None, help="输入 XLSX 路径（默认 <root>/evidence.xlsx）")
    imp_p.add_argument("--output", type=Path, default=None, help="输出 CSV 路径（默认 <root>/evidence.csv）")
    imp_p.add_argument("--dry-run", action="store_true", help="仅统计变更但不写回 CSV")

    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = args.root.resolve()

    if args.command == "export":
        csv_path = (args.input or (root / "evidence.csv")).resolve()
        xlsx_path = (args.output or (root / "evidence.xlsx")).resolve()
        count = export_csv_to_xlsx(csv_path, xlsx_path)
        print(f"[sync_evidence] 已导出 {count} 条证据到 {xlsx_path}")
        return 0

    if args.command == "import":
        xlsx_path = (args.input or (root / "evidence.xlsx")).resolve()
        csv_path = (args.output or (root / "evidence.csv")).resolve()
        stats = import_xlsx_to_csv(xlsx_path, csv_path, dry_run=args.dry_run)
        mode_tag = "（dry-run 未写回）" if args.dry_run else ""
        print(
            f"[sync_evidence] 已同步 {stats['total']} 条证据至 {csv_path}{mode_tag} | "
            f"新增: {stats['added']} | 修改: {stats['modified']} | 新核实: {stats['newly_verified']}"
        )
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
