#!/usr/bin/env python3
"""循证论文写作工作流单元测试（仅使用 Python 标准库）。"""

from __future__ import annotations

import csv
import json
import re
import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from build_audit_bundle import build_bundle  # noqa: E402
from export_ai_disclosure import render_disclosure  # noqa: E402
from protocol_lock import freeze_protocol  # noqa: E402
from sync_evidence_xlsx import (  # noqa: E402
    EVIDENCE_COLUMNS,
    col_index_to_letter,
    export_csv_to_xlsx,
    import_xlsx_to_csv,
    read_evidence_csv,
)
from validate_workflow import run_validation  # noqa: E402


def copy_workflow_repo(dst: Path) -> None:
    """复制最小完整工作流文件到临时目录用于隔离测试。"""
    for rel in (
        "protocol.md",
        "search_log.csv",
        "evidence.csv",
        "contradictions.md",
        "manuscript.md",
        "audit_log.md",
        "prompts/06_independent_audit.md",
        "prompts/01_protocol.md",
        "sources/README.md",
    ):
        src_file = REPO_ROOT / rel
        dst_file = dst / rel
        dst_file.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_file, dst_file)
    freeze_protocol(dst)


class EvidenceWorkflowTestCase(unittest.TestCase):
    def test_repo_default_passes_draft_and_fails_release(self) -> None:
        draft_report = run_validation(REPO_ROOT, release_mode=False)
        self.assertEqual(draft_report.errors, [], f"草稿校验不应报错: {draft_report.errors}")
        self.assertTrue(
            any("EVIDENCE NEEDED" in w for w in draft_report.warnings),
            "默认模板应包含至少 1 条 [EVIDENCE NEEDED] 警告",
        )

        release_report = run_validation(REPO_ROOT, release_mode=True)
        self.assertTrue(
            any("EVIDENCE NEEDED" in e for e in release_report.errors),
            "--release 模式必须拦截残留的 [EVIDENCE NEEDED]",
        )

        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            copy_workflow_repo(tmp_root)
            ms_path = tmp_root / "manuscript.md"
            cleaned = re.sub(
                r"\[EVIDENCE NEEDED[^\]]*\]",
                "待后续补充验证 [EV-001]",
                ms_path.read_text(encoding="utf-8"),
            )
            ms_path.write_text(cleaned, encoding="utf-8")

            ok_release = run_validation(tmp_root, release_mode=True)
            self.assertEqual(ok_release.errors, [], f"清理占位后定稿校验应通过: {ok_release.errors}")

    def test_protocol_tampering_detected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            copy_workflow_repo(tmp_root)
            proto_path = tmp_root / "protocol.md"
            proto_path.write_text(
                proto_path.read_text(encoding="utf-8") + "\n<!-- unauthorized edit -->\n",
                encoding="utf-8",
            )
            report = run_validation(tmp_root, release_mode=False)
            self.assertTrue(
                any("protocol.lock" in e for e in report.errors),
                f"擅自修改 protocol.md 后必须触发锁校验失败，实际: {report.errors}",
            )

    def test_unverified_and_inference_citations_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            copy_workflow_repo(tmp_root)
            ms_path = tmp_root / "manuscript.md"
            original = ms_path.read_text(encoding="utf-8")

            ms_path.write_text(
                original + "\n非法引用未核实 [EV-005]，非法引用推断 [EV-004]，不存在引用 [EV-999]。\n",
                encoding="utf-8",
            )
            report = run_validation(tmp_root, release_mode=False)
            joined = "\n".join(report.errors)
            self.assertIn("EV-005", joined)
            self.assertIn("EV-004", joined)
            self.assertIn("EV-999", joined)

    def test_missing_contradiction_coverage_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            copy_workflow_repo(tmp_root)
            ms_path = tmp_root / "manuscript.md"
            ms_path.write_text(
                ms_path.read_text(encoding="utf-8").replace("CON-01", "REMOVED_TAG"),
                encoding="utf-8",
            )
            report = run_validation(tmp_root, release_mode=False)
            self.assertTrue(
                any("CON-01" in e for e in report.errors),
                f"漏掉 CON-01 时必须报错，实际: {report.errors}",
            )

    def test_xlsx_roundtrip_and_shared_strings_import(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            csv_src = tmp_dir / "evidence.csv"
            xlsx_path = tmp_dir / "evidence.xlsx"
            csv_roundtrip = tmp_dir / "evidence_roundtrip.csv"

            shutil.copy2(REPO_ROOT / "evidence.csv", csv_src)
            exported_count = export_csv_to_xlsx(csv_src, xlsx_path)
            self.assertEqual(exported_count, 5)

            with zipfile.ZipFile(xlsx_path, "r") as zf:
                names = set(zf.namelist())
                self.assertTrue(
                    {
                        "[Content_Types].xml",
                        "xl/workbook.xml",
                        "xl/styles.xml",
                        "xl/worksheets/sheet1.xml",
                    }.issubset(names)
                )
                sheet_xml = zf.read("xl/worksheets/sheet1.xml").decode("utf-8")
                self.assertIn('ySplit="1"', sheet_xml)
                self.assertIn('<dataValidations count="3">', sheet_xml)

            shutil.copy2(csv_src, csv_roundtrip)
            stats = import_xlsx_to_csv(xlsx_path, csv_roundtrip)
            self.assertEqual(stats["added"], 0)
            self.assertEqual(stats["modified"], 0)
            self.assertEqual(
                read_evidence_csv(csv_src),
                read_evidence_csv(csv_roundtrip),
            )

            # 模拟 Microsoft Excel 重存后的 .xlsx：使用 sharedStrings（含富文本）、稀疏跳列、t="b" 布尔值及特殊字符
            excel_resaved = tmp_dir / "excel_resaved.xlsx"
            original_rows = read_evidence_csv(csv_src)
            shared_strings: list[str] = []
            ss_index: dict[str, int] = {}

            def intern_ss(val: str) -> int:
                if val not in ss_index:
                    ss_index[val] = len(shared_strings)
                    shared_strings.append(val)
                return ss_index[val]

            row_xml_parts: list[str] = []
            # 表头行
            hdr_cells = []
            for c_idx, col_name in enumerate(EVIDENCE_COLUMNS):
                coord = f"{col_index_to_letter(c_idx)}1"
                hdr_cells.append(f'<c r="{coord}" t="s"><v>{intern_ss(col_name)}</v></c>')
            row_xml_parts.append(f'<row r="1">{"".join(hdr_cells)}</row>')

            # 修改 EV-005：人工核实为布尔 True (t="b", <v>1</v>)，加入含中文、逗号与双引号的 notes，并留空部分单元格模拟稀疏坐标
            for r_idx, row in enumerate(original_rows, start=2):
                edited = dict(row)
                if edited["evidence_id"] == "EV-005":
                    edited["human_verified"] = "TRUE"
                    edited["verified_by"] = "Reviewer B"
                    edited["verified_at"] = "2026-12-05"
                    edited["notes"] = '人工复核 "p.205", 中文与逗号, 确认无误'

                cells_xml: list[str] = []
                for c_idx, col_name in enumerate(EVIDENCE_COLUMNS):
                    coord = f"{col_index_to_letter(c_idx)}{r_idx}"
                    val = edited[col_name]
                    if val == "":
                        # 刻意跳过空单元格，测试稀疏坐标还原能力
                        continue
                    if col_name == "human_verified":
                        bool_val = "1" if val == "TRUE" else "0"
                        cells_xml.append(f'<c r="{coord}" t="b"><v>{bool_val}</v></c>')
                    else:
                        cells_xml.append(f'<c r="{coord}" t="s"><v>{intern_ss(val)}</v></c>')
                row_xml_parts.append(f'<row r="{r_idx}">{"".join(cells_xml)}</row>')

            si_xml = []
            for idx, text in enumerate(shared_strings):
                if idx == 0:
                    # 首个共享字符串使用富文本 <r><t> 结构验证拼接支持
                    mid = max(1, len(text) // 2)
                    si_xml.append(
                        f'<si><r><t xml:space="preserve">{escape(text[:mid])}</t></r>'
                        f'<r><t xml:space="preserve">{escape(text[mid:])}</t></r></si>'
                    )
                else:
                    si_xml.append(f'<si><t xml:space="preserve">{escape(text)}</t></si>')

            shared_strings_xml = (
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                f'count="{len(shared_strings)}" uniqueCount="{len(shared_strings)}">'
                f'{"".join(si_xml)}</sst>'
            )
            resaved_sheet_xml = (
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                f'<sheetData>{"".join(row_xml_parts)}</sheetData>'
                "</worksheet>"
            )

            with zipfile.ZipFile(excel_resaved, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                zf.writestr(
                    "xl/workbook.xml",
                    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                    '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                    'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
                    '<sheets><sheet name="evidence" sheetId="1" r:id="rId1"/></sheets></workbook>',
                )
                zf.writestr(
                    "xl/_rels/workbook.xml.rels",
                    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
                    "</Relationships>",
                )
                zf.writestr("xl/sharedStrings.xml", shared_strings_xml)
                zf.writestr("xl/worksheets/sheet1.xml", resaved_sheet_xml)

            resaved_stats = import_xlsx_to_csv(excel_resaved, csv_roundtrip)
            self.assertEqual(resaved_stats["modified"], 1)
            self.assertEqual(resaved_stats["newly_verified"], 1)

            reloaded = {r["evidence_id"]: r for r in read_evidence_csv(csv_roundtrip)}
            self.assertEqual(reloaded["EV-005"]["human_verified"], "TRUE")
            self.assertEqual(reloaded["EV-005"]["verified_by"], "Reviewer B")
            self.assertEqual(
                reloaded["EV-005"]["notes"],
                '人工复核 "p.205", 中文与逗号, 确认无误',
            )

    def test_clean_room_audit_bundle_excludes_audit_log(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            copy_workflow_repo(tmp_root)
            sample_source = tmp_root / "sources" / "chen2024rct_example.txt"
            sample_source.write_text("Page 42: 93.2% vs 71.5%", encoding="utf-8")

            bundle_dir = tmp_root / "audit" / "bundle"
            manifest = build_bundle(tmp_root, bundle_dir)

            self.assertTrue((bundle_dir / "AUDIT_PROMPT.md").is_file())
            self.assertTrue((bundle_dir / "manuscript.md").is_file())
            self.assertTrue((bundle_dir / "protocol.md").is_file())
            self.assertTrue((bundle_dir / "evidence.csv").is_file())
            self.assertTrue((bundle_dir / "contradictions.md").is_file())
            self.assertTrue((bundle_dir / "sources" / "chen2024rct_example.txt").is_file())

            # 刻意排除的文件与 Prompt 绝不可出现在审查包中
            self.assertFalse((bundle_dir / "audit_log.md").exists())
            self.assertFalse((bundle_dir / "protocol.lock").exists())
            self.assertFalse((bundle_dir / "01_protocol.md").exists())
            self.assertFalse((bundle_dir / "sources" / "README.md").exists())

            loaded_manifest = json.loads((bundle_dir / "MANIFEST.json").read_text(encoding="utf-8"))
            self.assertIn("audit_log.md", loaded_manifest["excluded_items"])
            self.assertEqual(len(manifest["included_files"]), 6)

    def test_ai_disclosure_export(self) -> None:
        text = render_disclosure(REPO_ROOT)
        self.assertIn("gpt-5-codex", text)
        self.assertIn("claude-sonnet-4-5", text)
        self.assertIn("3 次", text)
        self.assertIn("95 分钟", text)
        self.assertIn("3 entries were manually verified", text)
        self.assertIn("中文投稿版", text)


if __name__ == "__main__":
    unittest.main()
