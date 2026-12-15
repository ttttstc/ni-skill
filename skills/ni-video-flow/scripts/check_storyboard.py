#!/usr/bin/env python3
"""Validate storyboard.md against project.yaml before any generation."""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml

PLACEHOLDER = re.compile(r"\{[^{}\n]+\}")


def read_yaml(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def read_storyboard(path: Path) -> tuple[int, list[str]]:
    text = path.read_text(encoding="utf-8")
    sections = re.split(r"^###\s+Shot\s+", text, flags=re.MULTILINE)[1:]
    prompts = []
    for section in sections:
        blocks = re.findall(r"```text\n(.*?)```", section, flags=re.DOTALL)
        prompts.append("\n".join(blocks).strip())
    return len(sections), prompts


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--storyboard", required=True, type=Path)
    ap.add_argument("--project", required=True, type=Path)
    args = ap.parse_args()

    errors: list[str] = []
    warnings: list[str] = []

    if not args.storyboard.exists():
        errors.append(f"找不到分镜脚本: {args.storyboard}")
    if not args.project.exists():
        errors.append(f"找不到项目 YAML: {args.project}")
    if errors:
        for e in errors:
            print(f"FAIL {e}")
        return 1

    project = read_yaml(args.project)
    mode = project.get("mode")
    gates = project.get("gates") or {}
    if gates.get("d0_director") != "confirmed":
        warnings.append("d0_director 不是 confirmed；先完成导演方案对齐")

    if mode in {"audio-post", "hyperframes"}:
        script = (project.get("inputs") or {}).get("script")
        if not script:
            errors.append(f"{mode} 模式需要 inputs.script")
        if mode == "hyperframes":
            scenes = project.get("scenes") or []
            if not scenes:
                errors.append("hyperframes 模式需要 scenes")
            scene_sum = sum(float(s.get("duration") or 0) for s in scenes)
            total = float(project.get("duration") or 0)
            if total and abs(scene_sum - total) > 1.0:
                errors.append(f"hyperframes 场景时长 {scene_sum}s 与目标 {total}s 不一致")
            for s in scenes:
                if not s.get("title") and not s.get("text"):
                    errors.append(f"{s.get('id', 'scene')}: 至少需要 title 或 text")
        for e in errors:
            print(f"FAIL {e}")
        if errors:
            return 1
        print(f"PASS {mode} script={script}")
        return 0

    shots = project.get("shots") or []
    if not shots:
        errors.append("project.yaml 的 shots 为空")
    if mode == "v2v" and not (project.get("inputs") or {}).get("source_video"):
        errors.append("v2v 模式需要 inputs.source_video")

    sb_count, sb_prompts = read_storyboard(args.storyboard)
    if sb_count == 0:
        errors.append("storyboard.md 没有 '### Shot N' 段落")
    if sb_count and sb_count != len(shots):
        errors.append(f"分镜段数 {sb_count} 与 YAML shots 数 {len(shots)} 不一致")

    for i, shot in enumerate(shots):
        sid = shot.get("id", f"#{i + 1}")
        prompt = (shot.get("prompt") or "").strip()
        if len(prompt) < 40:
            errors.append(f"{sid}: 提示词太短（{len(prompt)} 字符）")
        if PLACEHOLDER.search(prompt):
            errors.append(f"{sid}: 提示词仍有占位符 {PLACEHOLDER.findall(prompt)}")
        shot_mode = mode if mode == "v2v" else shot.get("mode", mode)
        if not shot.get("start_frame") and shot_mode not in {"v2v", "t2v"}:
            errors.append(f"{sid}: 缺少 start_frame")
        if shot_mode == "v2v" and not (shot.get("source_video") or (project.get("inputs") or {}).get("source_video")):
            errors.append(f"{sid}: v2v 需要 source_video")
        if float(shot.get("duration") or 0) <= 0:
            errors.append(f"{sid}: duration 必须 > 0")
        if i < len(sb_prompts):
            sb_prompt = sb_prompts[i]
            if not sb_prompt:
                errors.append(f"{sid}: storyboard 中缺少提示词代码块")
            elif PLACEHOLDER.search(sb_prompt):
                errors.append(f"{sid}: storyboard 提示词仍有占位符")
            elif prompt and sb_prompt.strip() != prompt.strip():
                warnings.append(f"{sid}: storyboard 与 YAML 的提示词不完全一致")

    total = float(project.get("duration") or 0)
    shot_sum = sum(float(s.get("duration") or 0) for s in shots)
    crossfade = float((project.get("post") or {}).get("crossfade") or 0)
    effective = shot_sum - crossfade * max(0, len(shots) - 1)
    if total and abs(effective - total) > 1.0:
        errors.append(f"时长不对：镜头加和 {shot_sum}s，扣转场后 {effective:.2f}s，目标 {total}s")

    gates = project.get("gates") or {}
    if gates.get("g0_style") != "confirmed":
        warnings.append("g0_style 不是 confirmed；确认后才能生成")
    for w in warnings:
        print(f"WARN {w}")
    for e in errors:
        print(f"FAIL {e}")
    if errors:
        return 1
    print(f"PASS storyboard={args.storyboard} shots={len(shots)} effective={effective:.2f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
