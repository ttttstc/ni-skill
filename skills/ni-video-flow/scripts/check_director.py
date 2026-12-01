#!/usr/bin/env python3
"""Validate a director brief (D0) before writing the storyboard."""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

SECTIONS = [
    "能力探测",
    "题材解读",
    "目标与受众",
    "创作方向",
    "技术选型",
    "镜头规划",
    "音频方案",
    "制作流程与预算",
    "风险与回退",
    "待确认",
]
TECH = ["生成", "3D", "配音", "配乐", "超分", "包装"]
PLACEHOLDER = re.compile(r"\{[^{}\n]+\}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--brief", required=True, type=Path)
    args = ap.parse_args()

    if not args.brief.exists():
        print(f"FAIL 找不到导演方案: {args.brief}")
        return 1
    text = args.brief.read_text(encoding="utf-8")

    errors: list[str] = []
    warnings: list[str] = []

    for section in SECTIONS:
        if section not in text:
            errors.append(f"缺少章节：{section}")

    for tech in TECH:
        if not re.search(rf"\|\s*{re.escape(tech)}", text):
            errors.append(f"技术选型表缺少环节：{tech}")

    if "CU" not in text:
        errors.append("缺少 CU 预算")
    if not re.search(r"(时长|比例)", text):
        errors.append("缺少时长/比例")
    if PLACEHOLDER.search(text):
        errors.append(f"仍有占位符：{PLACEHOLDER.findall(text)[:5]}")
    if "TODO" in text.upper():
        errors.append("仍有 TODO")

    if "待确认" in text and "- [ ]" not in text:
        warnings.append("待确认章节没有未勾选项")

    for w in warnings:
        print(f"WARN {w}")
    for e in errors:
        print(f"FAIL {e}")
    if errors:
        return 1
    print(f"PASS director brief: {args.brief}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
