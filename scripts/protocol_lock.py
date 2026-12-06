#!/usr/bin/env python3
"""计算与校验 protocol.md 的 SHA-256 冻结锁（protocol.lock）。

写入标准 sha256sum 兼容格式（`<hex>  protocol.md`），可直接配合
`sha256sum -c protocol.lock` 或 `make verify-lock` 使用。
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path

LOCK_LINE_RE = re.compile(r"^([0-9a-fA-F]{64})\s+\*?(.+)$")


def compute_sha256(file_path: Path) -> str:
    """计算文件原始字节的 SHA-256 十六进制摘要。"""
    digest = hashlib.sha256()
    with file_path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def freeze_protocol(root: Path) -> int:
    """生成或更新 protocol.lock。"""
    protocol_path = root / "protocol.md"
    lock_path = root / "protocol.lock"

    if not protocol_path.is_file():
        print(f"错误: 未找到研究方案文件 {protocol_path}", file=sys.stderr)
        return 1

    sha256_hex = compute_sha256(protocol_path)
    lock_path.write_text(f"{sha256_hex}  protocol.md\n", encoding="utf-8")
    print(f"[protocol_lock] 已冻结 protocol.md -> {lock_path.name} ({sha256_hex})")
    return 0


def verify_protocol(root: Path) -> tuple[bool, str]:
    """校验 protocol.md 当前摘要与 protocol.lock 是否一致。"""
    protocol_path = root / "protocol.md"
    lock_path = root / "protocol.lock"

    if not protocol_path.is_file():
        return False, f"缺少研究方案文件: {protocol_path}"
    if not lock_path.is_file():
        return False, "缺少 protocol.lock（请先确认方案后运行 `make freeze`）"

    lock_lines = [
        line.strip()
        for line in lock_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not lock_lines:
        return False, "protocol.lock 内容为空"

    match = LOCK_LINE_RE.match(lock_lines[0])
    if not match:
        return False, f"protocol.lock 格式无效: {lock_lines[0]}"

    expected_hash = match.group(1).lower()
    target_name = match.group(2).strip()
    if target_name != "protocol.md":
        return False, f"protocol.lock 目标文件名不匹配: {target_name}"

    actual_hash = compute_sha256(protocol_path)
    if actual_hash != expected_hash:
        return (
            False,
            "protocol.md 与 protocol.lock 哈希不一致（方案冻结后疑似被改动）。"
            "若属人工正式修订，请先在 audit_log.md 登记原因后重新执行 `make freeze`。",
        )

    return True, f"protocol.md 校验通过 ({actual_hash})"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="研究方案 protocol.md 冻结与校验工具")
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="仓库根目录路径（默认: 脚本上级目录）",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("freeze", help="生成/更新 protocol.lock")
    subparsers.add_parser("verify", help="校验 protocol.md 与 protocol.lock 是否一致")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = args.root.resolve()
    if args.command == "freeze":
        return freeze_protocol(root)
    if args.command == "verify":
        ok, message = verify_protocol(root)
        print(f"[protocol_lock] {message}")
        return 0 if ok else 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
