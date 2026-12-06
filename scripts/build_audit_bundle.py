#!/usr/bin/env python3
"""构建用于独立会话审查的 Clean-Room 只读包（audit/bundle/）。

只复制独立审稿必需的材料（AUDIT_PROMPT.md, manuscript.md, protocol.md,
evidence.csv, contradictions.md 及 sources/ 文献），刻意排除 audit_log.md、
写作阶段 Prompt（01..05）、protocol.lock 与 .git/ 历史，避免确认偏误。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SUPPORTED_PROFILES = {"default", "history-edu"}

CORE_BUNDLE_FILES: list[tuple[str, str]] = [
    ("manuscript.md", "manuscript.md"),
    ("protocol.md", "protocol.md"),
    ("evidence.csv", "evidence.csv"),
    ("contradictions.md", "contradictions.md"),
]

EXCLUDED_ITEMS: list[str] = [
    "audit_log.md",
    "prompts/01_protocol.md",
    "prompts/02_literature_search.md",
    "prompts/03_evidence_extraction.md",
    "prompts/04_contradictions.md",
    "prompts/05_evidence_gated_writing.md",
    "prompts/history-edu/05_history_evidence_drafting.md",
    "prompts/history-edu/07_aigc_polish_guarded.md",
    "prompts/history-edu/08_rebuttal_evidence_response.md",
    "protocol.lock",
    ".git/",
]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _resolve_profile_file(root: Path, rel_root: str, rel_repo: str) -> Path:
    candidate = root / rel_root
    if candidate.is_file():
        return candidate
    return REPO_ROOT / rel_repo


def build_bundle(
    root: Path,
    output_dir: Path,
    profile: str = "default",
) -> dict[str, object]:
    """生成隔离审查目录并写入 MANIFEST.json。"""
    if profile not in SUPPORTED_PROFILES:
        raise ValueError(f"不支持的 profile: {profile}")

    if output_dir.exists():
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    included: list[dict[str, str]] = []

    if profile == "history-edu":
        audit_prompt_src = _resolve_profile_file(
            root,
            "prompts/history-edu/06_roundtable_clean_room.md",
            "prompts/history-edu/06_roundtable_clean_room.md",
        )
    else:
        audit_prompt_src = _resolve_profile_file(
            root,
            "prompts/06_independent_audit.md",
            "prompts/06_independent_audit.md",
        )
    if not audit_prompt_src.is_file():
        raise FileNotFoundError(f"缺少 Clean-Room 审查提示词: {audit_prompt_src}")

    audit_prompt_dst = output_dir / "AUDIT_PROMPT.md"
    shutil.copy2(audit_prompt_src, audit_prompt_dst)
    included.append({"path": "AUDIT_PROMPT.md", "sha256": sha256_file(audit_prompt_dst)})

    for src_rel, dst_rel in CORE_BUNDLE_FILES:
        src = root / src_rel
        if not src.is_file():
            raise FileNotFoundError(f"缺少 Clean-Room 审查必需文件: {src}")
        dst = output_dir / dst_rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        included.append({"path": dst_rel, "sha256": sha256_file(dst)})

    if profile == "history-edu":
        catalog_src = _resolve_profile_file(
            root,
            "textbook_catalog.json",
            "profiles/history-edu/textbook_catalog.json",
        )
        if catalog_src.is_file():
            catalog_dst = output_dir / "textbook_catalog.json"
            shutil.copy2(catalog_src, catalog_dst)
            included.append(
                {"path": "textbook_catalog.json", "sha256": sha256_file(catalog_dst)}
            )

    sources_src = root / "sources"
    sources_dst = output_dir / "sources"
    sources_dst.mkdir(parents=True, exist_ok=True)
    if sources_src.is_dir():
        for item in sorted(sources_src.rglob("*")):
            if not item.is_file():
                continue
            rel = item.relative_to(sources_src)
            if rel.as_posix() == "README.md":
                continue
            target = sources_dst / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, target)
            included.append(
                {
                    "path": f"sources/{rel.as_posix()}",
                    "sha256": sha256_file(target),
                }
            )

    manifest = {
        "purpose": "Clean-room independent audit bundle (isolated from drafting context)",
        "profile": profile,
        "included_files": included,
        "excluded_items": EXCLUDED_ITEMS,
    }
    manifest_path = output_dir / "MANIFEST.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return manifest


def parse_args() -> argparse.Namespace:
    default_root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="构建无历史上下文 Clean-Room 独立审查包")
    parser.add_argument("--root", type=Path, default=default_root, help="仓库根目录")
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="输出目录（默认: <root>/audit/bundle）",
    )
    parser.add_argument(
        "--profile",
        choices=sorted(SUPPORTED_PROFILES),
        default="default",
        help="工作流配置档（default 或 history-edu）",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = args.root.resolve()
    output_dir = (args.output or (root / "audit" / "bundle")).resolve()
    manifest = build_bundle(root, output_dir, profile=args.profile)

    print(f"[build_audit_bundle:{args.profile}] 已生成 Clean-Room 审查包: {output_dir}")
    print(f"  纳入文件数: {len(manifest['included_files'])} | 已刻意排除: {', '.join(EXCLUDED_ITEMS)}")
    print("\n下一步：请另开一个完全空白的 Codex / Claude Code 会话，避免带入写作历史：")
    print(f"  - Codex      : codex --cd {output_dir} \"请严格遵循 AUDIT_PROMPT.md 逐段审查 manuscript.md，并输出报告到 ../audit_report.md\"")
    print(f"  - Claude Code: 在全新会话中只输入 {output_dir}/AUDIT_PROMPT.md 与该目录下文件，输出 ../audit_report.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
