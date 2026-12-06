#!/usr/bin/env python3
"""高中历史教研特化版（--profile history-edu）与规则同步单元测试（零外部依赖）。"""

from __future__ import annotations

import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from build_audit_bundle import build_bundle  # noqa: E402
from protocol_lock import freeze_protocol  # noqa: E402
from sync_evidence_xlsx import export_csv_to_xlsx, import_xlsx_to_csv, read_evidence_csv  # noqa: E402
from validate_workflow import run_validation  # noqa: E402

HISTORY_DEMO = REPO_ROOT / "profiles" / "history-edu" / "demo"


def copy_history_demo(dst: Path) -> None:
    """复制历史教研模板示例到临时目录用于隔离测试。"""
    for rel in (
        "protocol.md",
        "search_log.csv",
        "evidence.csv",
        "contradictions.md",
        "manuscript.md",
        "audit_log.md",
        "sources/README.md",
    ):
        src_file = HISTORY_DEMO / rel
        dst_file = dst / rel
        dst_file.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_file, dst_file)
    freeze_protocol(dst)


class HistoryEduWorkflowTestCase(unittest.TestCase):
    def test_agents_and_claude_rules_sync(self) -> None:
        report = run_validation(REPO_ROOT, release_mode=False)
        self.assertFalse(
            any("规则文件不同步" in e for e in report.errors),
            f"仓库 AGENTS.md 与 CLAUDE.md 必须保持同步: {report.errors}",
        )

        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            for rel in (
                "protocol.md",
                "search_log.csv",
                "evidence.csv",
                "contradictions.md",
                "manuscript.md",
                "audit_log.md",
                "AGENTS.md",
                "CLAUDE.md",
            ):
                shutil.copy2(REPO_ROOT / rel, tmp_root / rel)
            freeze_protocol(tmp_root)
            claude_path = tmp_root / "CLAUDE.md"
            claude_path.write_text(
                claude_path.read_text(encoding="utf-8") + "\n- 额外未同步规则\n",
                encoding="utf-8",
            )
            diverged = run_validation(tmp_root, release_mode=False)
            self.assertTrue(
                any("规则文件不同步" in e for e in diverged.errors),
                f"AGENTS.md 与 CLAUDE.md 出现偏差时必须报错，实际: {diverged.errors}",
            )

    def test_history_demo_passes_draft_and_fails_release(self) -> None:
        draft_report = run_validation(
            HISTORY_DEMO, release_mode=False, profile="history-edu"
        )
        self.assertEqual(
            draft_report.errors,
            [],
            f"history-edu 示例草稿校验不应报错: {draft_report.errors}",
        )
        self.assertTrue(
            any("EVIDENCE NEEDED" in w for w in draft_report.warnings),
            "history-edu 示例应包含 [EVIDENCE NEEDED] 警告",
        )
        self.assertFalse(
            any("措辞分寸提醒" in w or "AI腔风险提示" in w or "实证落差门禁" in w for w in draft_report.warnings),
            f"干净示例不应误报风格/措辞/实证警告，实际: {draft_report.warnings}",
        )

        release_report = run_validation(
            HISTORY_DEMO, release_mode=True, profile="history-edu"
        )
        self.assertTrue(
            any("EVIDENCE NEEDED" in e for e in release_report.errors),
            "--release 模式必须拦截残留的 [EVIDENCE NEEDED]",
        )

        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            copy_history_demo(tmp_root)
            ms_path = tmp_root / "manuscript.md"
            cleaned = re.sub(
                r"\[EVIDENCE NEEDED[^\]]*\]",
                "已补充核验学生样卷边界说明 [STD-001]",
                ms_path.read_text(encoding="utf-8"),
            )
            ms_path.write_text(cleaned, encoding="utf-8")
            ok_release = run_validation(
                tmp_root, release_mode=True, profile="history-edu"
            )
            self.assertEqual(
                ok_release.errors,
                [],
                f"清理占位后定稿校验应通过: {ok_release.errors}",
            )

    def test_history_four_prefix_evidence_gates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            copy_history_demo(tmp_root)
            ms_path = tmp_root / "manuscript.md"
            original = ms_path.read_text(encoding="utf-8")
            ms_path.write_text(
                original + "\n违规引用未核实 [DAT-001]，推断 [LIT-003]，不存在 [SRC-999]。\n",
                encoding="utf-8",
            )
            report = run_validation(
                tmp_root, release_mode=False, profile="history-edu"
            )
            joined = "\n".join(report.errors)
            self.assertIn("DAT-001", joined)
            self.assertIn("LIT-003", joined)
            self.assertIn("SRC-999", joined)

    def test_gbt7714_citation_mapping(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            copy_history_demo(tmp_root)
            ms_path = tmp_root / "manuscript.md"
            original = ms_path.read_text(encoding="utf-8")

            # 1) 孤立文末文献 [4] + 悬空正文角标 [5]
            mutated = original.replace(
                "## 参考文献",
                "正文新增悬空引用 [5] 与相关说明。\n\n## 参考文献",
            )
            mutated += "\n[4] 某某. 孤立文献条目[J]. 历史研究, 2025(1): 10-15.\n"
            ms_path.write_text(mutated, encoding="utf-8")

            report = run_validation(
                tmp_root, release_mode=False, profile="history-edu"
            )
            joined = "\n".join(report.errors)
            self.assertIn("[孤立参考文献]", joined)
            self.assertIn("[4]", joined)
            self.assertIn("[悬空正文角标]", joined)
            self.assertIn("[5]", joined)

            # 2) 区间展开 [1-3] 与 Google Docs 转义 \[1\] 均可正确映射，Markdown 链接不误判
            body_part, ref_part = original.split("## 参考文献", 1)
            body_no_nums = re.sub(r"\[(?:1|2|3)\]", "", body_part)
            body_range = body_no_nums.replace(
                "[LIT-002]",
                "[LIT-002]\\[1-3\\] [参考链接](https://example.com)",
            )
            ms_path.write_text(body_range + "## 参考文献" + ref_part, encoding="utf-8")
            range_report = run_validation(
                tmp_root, release_mode=False, profile="history-edu"
            )
            self.assertFalse(
                any("参考文献" in e or "角标" in e for e in range_report.errors),
                f"区间展开与转义角标应正确匹配: {range_report.errors}",
            )

    def test_textbook_catalog_validation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            copy_history_demo(tmp_root)
            ms_path = tmp_root / "manuscript.md"
            original = ms_path.read_text(encoding="utf-8")

            # 错名 + 旧版课号 + 越界课号 + 合法课后接地图/书影不误报
            test_text = original.replace(
                "## 参考文献",
                "误写：《选择性必修2》第 7 课《古代的商业贸易与商业都市》。\n"
                "旧版：《中外历史纲要（上）》第 14 课《清朝前中期的鼎盛与危机》。\n"
                "越界：《选择性必修2》第 99 课《不存在的课程》。\n"
                "越界无课名：《选择性必修2》第 98 课（P.40）。\n"
                "地图引用：《中外历史纲要（上）》第 6 课《唐朝前期形势和边疆各族分布图（669年）》与《选择性必修3》第 9 课《丝绸之路路线示意图》。\n"
                "史料书影：《中外历史纲要（上）》第 7 课（P.42）《大唐六典》书影。\n\n## 参考文献",
            )
            ms_path.write_text(test_text, encoding="utf-8")
            report = run_validation(
                tmp_root, release_mode=False, profile="history-edu"
            )
            joined_err = "\n".join(report.errors)
            joined_warn = "\n".join(report.warnings)
            self.assertIn("[教材课名错误]", joined_err)
            self.assertIn("《古代的商业贸易》", joined_err)
            self.assertIn("[教材课号越界]", joined_err)
            self.assertIn("第 99 课", joined_err)
            self.assertIn("第 98 课", joined_err)
            self.assertIn("[教材版本课号差异]", joined_warn)
            self.assertIn("第 13 课", joined_warn)
            self.assertNotIn("唐朝前期形势", joined_err)
            self.assertNotIn("丝绸之路路线示意图", joined_err)
            self.assertNotIn("大唐六典", joined_err)

    def test_style_overclaim_ai_tone_and_quote_exemption(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            copy_history_demo(tmp_root)
            ms_path = tmp_root / "manuscript.md"
            original = ms_path.read_text(encoding="utf-8")

            # 引号内原文应豁免，正文非引号高危表述应触发告警
            quoted_only = original.replace(
                "## 参考文献",
                '原文引用：“一条鞭法彻底割断了人身束缚”。\n\n## 参考文献',
            )
            ms_path.write_text(quoted_only, encoding="utf-8")
            quoted_report = run_validation(
                tmp_root, release_mode=False, profile="history-edu"
            )
            self.assertFalse(
                any("彻底割断" in w for w in quoted_report.warnings),
                f"引号内逐字引文不应触发措辞警告: {quoted_report.warnings}",
            )

            unquoted = original.replace(
                "## 参考文献",
                "在当今教育数字化转型的背景下，赋役折银彻底割断了人身依附。\n\n## 参考文献",
            )
            ms_path.write_text(unquoted, encoding="utf-8")
            unquoted_report = run_validation(
                tmp_root, release_mode=False, profile="history-edu"
            )
            joined_warn = "\n".join(unquoted_report.warnings)
            self.assertIn("彻底割断", joined_warn)
            self.assertIn("AI腔风险提示", joined_warn)

    def test_empirical_gap_gate_and_dat_privacy(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            copy_history_demo(tmp_root)
            ms_path = tmp_root / "manuscript.md"
            original = ms_path.read_text(encoding="utf-8")
            cleaned_base = re.sub(
                r"\[EVIDENCE NEEDED[^\]]*\]",
                "补充说明 [STD-001]",
                original,
            )

            # 无已核实 DAT-xxx 却宣称“教学实践表明显著提升”
            overclaim_ms = cleaned_base.replace(
                "## 参考文献",
                "教学实践表明显著提升了学生的历史解释素养 [STD-001]。\n\n## 参考文献",
            )
            ms_path.write_text(overclaim_ms, encoding="utf-8")

            draft_rep = run_validation(
                tmp_root, release_mode=False, profile="history-edu"
            )
            self.assertTrue(
                any("实证落差门禁" in w for w in draft_rep.warnings),
                f"草稿期无 DAT-xxx 却写成效宣称应告警: {draft_rep.warnings}",
            )

            rel_rep = run_validation(
                tmp_root, release_mode=True, profile="history-edu"
            )
            self.assertTrue(
                any("实证落差门禁" in e for e in rel_rep.errors),
                f"定稿期无 DAT-xxx 却写成效宣称必须阻断: {rel_rep.errors}",
            )

            # 补入已核实 DAT-001 后放行，但若含未脱敏手机号则报错
            ev_path = tmp_root / "evidence.csv"
            ev_text = ev_path.read_text(encoding="utf-8")
            ev_verified = ev_text.replace(
                "FALSE,,,[历史教研模板示例] 尚未完成人工复核编码信度与隐私复检，正文须保留 [EVIDENCE NEEDED] 占位",
                "TRUE,Researcher A,2026-12-05,[历史教研模板示例] 已完成脱敏与编码复核",
            )
            ev_path.write_text(ev_verified, encoding="utf-8")
            ok_rel = run_validation(
                tmp_root, release_mode=True, profile="history-edu"
            )
            self.assertEqual(
                ok_rel.errors,
                [],
                f"核实 DAT-001 后定稿校验应通过: {ok_rel.errors}",
            )

            ev_path.write_text(
                ev_verified.replace("样本编号 S01-S46", "联系学生 13800138000"),
                encoding="utf-8",
            )
            privacy_rep = run_validation(
                tmp_root, release_mode=False, profile="history-edu"
            )
            self.assertTrue(
                any("学生隐私风险" in e for e in privacy_rep.errors),
                f"DAT-xxx 含手机号必须拦截: {privacy_rep.errors}",
            )

    def test_history_clean_room_roundtable_bundle(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            copy_history_demo(tmp_root)
            sample_source = tmp_root / "sources" / "sample_lesson.txt"
            sample_source.write_text("选必1第16课 P.94 教材摘录", encoding="utf-8")

            bundle_dir = tmp_root / "audit" / "bundle"
            manifest = build_bundle(tmp_root, bundle_dir, profile="history-edu")

            self.assertTrue((bundle_dir / "AUDIT_PROMPT.md").is_file())
            self.assertIn(
                "双视角圆桌",
                (bundle_dir / "AUDIT_PROMPT.md").read_text(encoding="utf-8"),
            )
            self.assertTrue((bundle_dir / "textbook_catalog.json").is_file())
            self.assertFalse((bundle_dir / "audit_log.md").exists())
            self.assertFalse((bundle_dir / "protocol.lock").exists())

            loaded = json.loads(
                (bundle_dir / "MANIFEST.json").read_text(encoding="utf-8")
            )
            self.assertEqual(loaded["profile"], "history-edu")
            self.assertEqual(len(manifest["included_files"]), 7)

    def test_history_demo_xlsx_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            csv_src = tmp_dir / "evidence.csv"
            xlsx_path = tmp_dir / "evidence.xlsx"
            csv_roundtrip = tmp_dir / "evidence_roundtrip.csv"

            shutil.copy2(HISTORY_DEMO / "evidence.csv", csv_src)
            exported_count = export_csv_to_xlsx(csv_src, xlsx_path)
            self.assertEqual(exported_count, 7)

            shutil.copy2(csv_src, csv_roundtrip)
            stats = import_xlsx_to_csv(xlsx_path, csv_roundtrip)
            self.assertEqual(stats["added"], 0)
            self.assertEqual(stats["modified"], 0)
            self.assertEqual(
                read_evidence_csv(csv_src),
                read_evidence_csv(csv_roundtrip),
            )


if __name__ == "__main__":
    unittest.main()
