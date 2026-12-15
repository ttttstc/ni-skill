#!/usr/bin/env python3
"""Validate shot-plan.json, asset-manifest.csv and edit-map.csv before generation/assembly."""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

PLACEHOLDER = re.compile(r"\{[^{}\n]+\}")
SHOT_KEYS = ["must_preserve", "must_avoid", "acceptance"]
EDIT_REQUIRED = ["shot_id", "source", "in", "out", "transition", "duration"]
ASSET_REQUIRED = ["id", "path", "kind", "source", "license"]


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def load_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def check_shot_plan(path: Path, errors: list[str], warnings: list[str]) -> tuple[set[str], dict[str, float]]:
    data = load_json(path)
    shots = data.get("shots") or []
    ids: set[str] = set()
    durations: dict[str, float] = {}
    if not shots:
        errors.append("shot-plan.json 没有 shots")
    for i, shot in enumerate(shots):
        sid = str(shot.get("id") or f"#{i + 1}")
        if sid in ids:
            errors.append(f"shot-plan: 重复 id {sid}")
        ids.add(sid)
        duration = float(shot.get("duration") or 0)
        if duration <= 0:
            errors.append(f"shot-plan {sid}: duration 必须 > 0")
        durations[sid] = duration
        prompt = (shot.get("prompt") or "").strip()
        if len(prompt) < 40:
            errors.append(f"shot-plan {sid}: 提示词太短")
        if PLACEHOLDER.search(prompt):
            errors.append(f"shot-plan {sid}: 提示词仍有占位符")
        for key in SHOT_KEYS:
            if not shot.get(key):
                errors.append(f"shot-plan {sid}: 缺少 {key}")
        mode = data.get("mode")
        shot_mode = mode if mode == "v2v" else shot.get("mode", mode)
        if shot_mode == "v2v" and not shot.get("source_video"):
            errors.append(f"shot-plan {sid}: v2v 需要 source_video")
        elif shot_mode != "t2v" and not shot.get("start_frame") and not shot.get("source_video"):
            errors.append(f"shot-plan {sid}: 缺少 start_frame 或 source_video")
    return ids, durations


def check_edit_map(path: Path, shot_ids: set[str], shot_durations: dict[str, float],
                   errors: list[str], warnings: list[str]) -> None:
    rows = load_csv(path)
    if not rows:
        errors.append("edit-map.csv 没有数据行")
    missing_cols = [c for c in EDIT_REQUIRED if c not in (rows[0].keys() if rows else [])]
    if missing_cols:
        errors.append(f"edit-map.csv 缺少列: {missing_cols}")
        return
    seen: set[str] = set()
    total = 0.0
    for i, row in enumerate(rows, 2):
        sid = (row.get("shot_id") or "").strip()
        if sid not in shot_ids:
            errors.append(f"edit-map 第 {i} 行: shot_id {sid} 不在 shot-plan 中")
            continue
        if sid in seen:
            errors.append(f"edit-map 第 {i} 行: shot_id {sid} 重复")
        seen.add(sid)
        try:
            start = float(row["in"])
            end = float(row["out"])
            duration = float(row["duration"])
        except ValueError:
            errors.append(f"edit-map 第 {i} 行: in/out/duration 不是数字")
            continue
        if duration <= 0:
            errors.append(f"edit-map 第 {i} 行: duration 必须 > 0")
        if abs((end - start) - duration) > 0.1:
            errors.append(f"edit-map 第 {i} 行: duration {duration} != out-in {end - start:.2f}")
        if sid in shot_durations and abs(duration - shot_durations[sid]) > 0.5:
            warnings.append(f"edit-map {sid}: 时长 {duration}s 与 shot-plan {shot_durations[sid]}s 不一致")
        total += duration
    missing = shot_ids - seen
    if missing:
        errors.append(f"edit-map 缺少镜头: {sorted(missing)}")
    shot_total = sum(shot_durations.values())
    if abs(total - shot_total) > 0.5:
        warnings.append(f"edit-map 总时长 {total:.2f}s 与 shot-plan {shot_total:.2f}s 不一致")


def check_asset_manifest(path: Path, project_dir: Path, check_files: bool,
                         errors: list[str], warnings: list[str]) -> None:
    rows = load_csv(path)
    if not rows:
        errors.append("asset-manifest.csv 没有数据行")
    missing_cols = [c for c in ASSET_REQUIRED if c not in (rows[0].keys() if rows else [])]
    if missing_cols:
        errors.append(f"asset-manifest.csv 缺少列: {missing_cols}")
        return
    seen: set[str] = set()
    for i, row in enumerate(rows, 2):
        aid = (row.get("id") or "").strip()
        if not aid:
            errors.append(f"asset-manifest 第 {i} 行: 缺少 id")
        if aid in seen:
            errors.append(f"asset-manifest 第 {i} 行: id {aid} 重复")
        seen.add(aid)
        for col in ["path", "kind", "source", "license"]:
            if not (row.get(col) or "").strip():
                errors.append(f"asset-manifest {aid}: 缺少 {col}")
        if check_files:
            asset = project_dir / (row.get("path") or "")
            if not asset.exists():
                errors.append(f"asset-manifest {aid}: 文件不存在 {asset}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project-dir", type=Path, default=Path("."))
    ap.add_argument("--shot-plan", type=Path)
    ap.add_argument("--asset-manifest", type=Path)
    ap.add_argument("--edit-map", type=Path)
    ap.add_argument("--check-files", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    root = args.project_dir
    shot_path = args.shot_plan or root / "shot-plan.json"
    asset_path = args.asset_manifest or root / "asset-manifest.csv"
    edit_path = args.edit_map or root / "edit-map.csv"

    errors: list[str] = []
    warnings: list[str] = []
    ids: set[str] = set()
    durations: dict[str, float] = {}

    for path, name in [(shot_path, "shot-plan.json"), (asset_path, "asset-manifest.csv"), (edit_path, "edit-map.csv")]:
        if not path.exists():
            errors.append(f"找不到 {name}: {path}")

    if shot_path.exists():
        ids, durations = check_shot_plan(shot_path, errors, warnings)
    if asset_path.exists():
        check_asset_manifest(asset_path, root, args.check_files, errors, warnings)
    if edit_path.exists() and ids:
        check_edit_map(edit_path, ids, durations, errors, warnings)

    report = {"status": "fail" if errors else "pass", "errors": errors, "warnings": warnings}
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        for w in warnings:
            print(f"WARN {w}")
        for e in errors:
            print(f"FAIL {e}")
        print(f"STATUS {'FAIL' if errors else 'PASS'}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
