#!/usr/bin/env python3
"""根据 audit_log.md 与 evidence.csv 生成投稿用中英文《AI 使用声明》。"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from sync_evidence_xlsx import normalize_verified_flag  # noqa: E402


def parse_audit_sessions(audit_log_path: Path) -> list[dict[str, str]]:
    """解析 audit_log.md 中的 Markdown 会话审计表。"""
    if not audit_log_path.is_file():
        raise FileNotFoundError(f"未找到审计日志: {audit_log_path}")

    headers: list[str] | None = None
    sessions: list[dict[str, str]] = []

    for raw_line in audit_log_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not (line.startswith("|") and line.endswith("|")):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 8:
            continue

        if headers is None and cells[0] == "session_id":
            headers = cells
            continue
        if headers is None:
            continue
        if all(set(c) <= {"-", ":"} for c in cells if c):
            continue
        if len(cells) < len(headers):
            cells.extend([""] * (len(headers) - len(cells)))
        sessions.append({headers[i]: cells[i] for i in range(len(headers))})

    return sessions


def summarize_evidence_stats(evidence_csv_path: Path) -> dict[str, int]:
    """统计 evidence.csv 中总证据数、已核实数、待核实数与推断条数。"""
    stats = {"total": 0, "verified": 0, "pending": 0, "inference": 0}
    if not evidence_csv_path.is_file():
        return stats

    with evidence_csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            if not any((v or "").strip() for v in row.values()):
                continue
            stats["total"] += 1
            if (row.get("claim_type") or "").strip() == "author_inference":
                stats["inference"] += 1
            if normalize_verified_flag(row.get("human_verified") or "") == "TRUE":
                stats["verified"] += 1
            else:
                stats["pending"] += 1
    return stats


def render_disclosure(root: Path) -> str:
    """生成符合学术出版惯例的中英文 AI 使用声明 Markdown。"""
    sessions = parse_audit_sessions(root / "audit_log.md")
    ev_stats = summarize_evidence_stats(root / "evidence.csv")

    tools: list[str] = []
    models: list[str] = []
    stages: list[str] = []
    total_minutes = 0

    for row in sessions:
        tool = row.get("tool", "").strip()
        model = row.get("model", "").strip()
        stage = row.get("stage", "").strip()
        if tool and tool not in tools:
            tools.append(tool)
        if model and model not in models:
            models.append(model)
        if stage and stage not in stages:
            stages.append(stage)
        try:
            total_minutes += int(float(row.get("duration_min", "0").strip() or "0"))
        except ValueError:
            pass

    tools_str = ", ".join(tools) if tools else "N/A"
    models_str = ", ".join(models) if models else "N/A"
    stages_str = "; ".join(stages) if stages else "N/A"

    return (
        "# 投稿用 AI 使用声明（AI Usage Disclosure）\n\n"
        "> 本文件由 `scripts/export_ai_disclosure.py` 根据 `audit_log.md` 与 `evidence.csv` 自动聚合生成。\n\n"
        "## 统计摘要（Audit Summary）\n\n"
        f"- **记录的 AI 辅助会话数**：{len(sessions)} 次\n"
        f"- **使用的智能体工具**：{tools_str}\n"
        f"- **使用的模型版本**：{models_str}\n"
        f"- **累计记录辅助耗时**：{total_minutes} 分钟\n"
        f"- **证据核验统计**：共提取 {ev_stats['total']} 条记录，其中人工逐字核实 {ev_stats['verified']} 条，"
        f"待核实 {ev_stats['pending']} 条（含推断备忘 {ev_stats['inference']} 条，未作实证引用）\n\n"
        "---\n\n"
        "## English Version (ICMJE / Elsevier / Nature Style)\n\n"
        "During the preparation of this work, the authors used AI coding and writing assistants "
        f"({tools_str}; models: {models_str}) across {len(sessions)} logged sessions "
        f"(total recorded duration: {total_minutes} minutes) covering the following stages: {stages_str}. "
        "All research scope definitions (`protocol.md`), literature inclusion criteria, and conflict logs "
        "(`contradictions.md`) were controlled by the human authors under a SHA-256 protocol lock. "
        f"Of the {ev_stats['total']} extracted evidence entries in `evidence.csv`, "
        f"{ev_stats['verified']} entries were manually verified against primary sources (including page numbers "
        "and verbatim quotes) prior to drafting, and only human-verified empirical records were permitted "
        "as citations in the manuscript. An independent clean-room audit session without drafting history was "
        "conducted to inspect citation support, numeric accuracy, causal phrasing, and counterevidence coverage. "
        "The authors reviewed and edited all content as needed and take full responsibility for the accuracy, "
        "integrity, and originality of the published article.\n\n"
        "---\n\n"
        "## 中文投稿版（适用于国内核心期刊 / 学位论文 AI 使用说明）\n\n"
        f"在本文研究与撰写过程中，作者在方案规范梳理、文献检索记录及结构化初稿辅助等环节使用了人工智能辅助工具"
        f"（{tools_str}；涉及模型：{models_str}），共记录 {len(sessions)} 次辅助会话，累计耗时约 {total_minutes} 分钟。"
        "本研究全部研究问题、文献纳入与排除标准均由作者预先设定并通过哈希锁固定；"
        f"在所提取的 {ev_stats['total']} 条文献证据中，仅经过作者对照原始文献页码与逐字原文人工核实的 "
        f"{ev_stats['verified']} 条记录获准进入正文引用，作者推断条目均未作为实证依据引用。"
        "初稿完成后，作者通过隔离写作历史的独立审查流程逐段核查了引用匹配度、统计数字准确性、因果外推边界及反例覆盖情况。"
        "作者已对全稿内容进行了最终审阅与修订，并对论文的学术真实性、规范性与全部结论承担全部责任。\n"
    )


def parse_args() -> argparse.Namespace:
    default_root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="根据 audit_log.md 导出中英文 AI 使用声明")
    parser.add_argument("--root", type=Path, default=default_root, help="仓库根目录")
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="可选输出文件路径（省略则打印到标准输出）",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = args.root.resolve()
    content = render_disclosure(root)

    if args.output:
        out_path = args.output.resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(content, encoding="utf-8")
        print(f"[export_ai_disclosure] 已生成 AI 使用声明: {out_path}")
    else:
        print(content)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
