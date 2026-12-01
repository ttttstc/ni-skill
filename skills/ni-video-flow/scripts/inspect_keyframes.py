#!/usr/bin/env python3
"""Inspect keyframes / probe frames for exposure, missing-texture magenta, resolution consistency, and start/end pairs."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}


def collect_images(inputs: list[Path]) -> list[Path]:
    out: list[Path] = []
    seen: set[Path] = set()
    for p in inputs:
        if p.is_dir():
            for child in sorted(p.iterdir()):
                if child.is_file() and child.suffix.lower() in IMAGE_EXTS:
                    res = child.resolve()
                    if res not in seen:
                        seen.add(res)
                        out.append(child)
        else:
            res = p.resolve()
            if res not in seen:
                seen.add(res)
                out.append(p)
    return out


def resolve_ref(base_dir: Path, rel: str | None) -> Path | None:
    if not rel:
        return None
    p = Path(rel)
    if p.exists():
        return p
    return base_dir / p


def load_pairs(
    shot_plan: Path | None,
    shots_json: Path | None,
    images: list[Path],
) -> list[tuple[str, Path, Path]]:
    pairs: list[tuple[str, Path, Path]] = []
    if shot_plan:
        data = json.loads(shot_plan.read_text(encoding="utf-8"))
        base = shot_plan.parent
        for idx, shot in enumerate(data.get("shots", []), 1):
            sid = str(shot.get("id") or f"s{idx}")
            s_path = resolve_ref(base, shot.get("start_frame"))
            e_path = resolve_ref(base, shot.get("end_frame"))
            if s_path and e_path:
                pairs.append((sid, s_path, e_path))
        return pairs

    if shots_json:
        data = json.loads(shots_json.read_text(encoding="utf-8"))
        base = shots_json.parent
        for idx, shot in enumerate(data.get("shots", []), 1):
            sid = str(shot.get("id") or f"s{idx}")
            s_path = resolve_ref(base, shot.get("start_keyframe") or shot.get("start_frame"))
            e_path = resolve_ref(base, shot.get("end_keyframe") or shot.get("end_frame"))
            if s_path and e_path:
                pairs.append((sid, s_path, e_path))
        return pairs

    by_key: dict[tuple[Path, str], dict[str, Path]] = {}
    for p in images:
        m = re.match(r"^(.*)_(start|end)$", p.stem, re.IGNORECASE)
        if m:
            prefix = m.group(1)
            role = m.group(2).lower()
            by_key.setdefault((p.parent.resolve(), prefix), {})[role] = p
    for (_, prefix), roles in sorted(by_key.items(), key=lambda x: x[0][1]):
        if "start" in roles and "end" in roles:
            pairs.append((prefix, roles["start"], roles["end"]))
    return pairs


def analyze_image(
    path: Path,
    dark_threshold: float,
    bright_ratio_limit: float,
    magenta_ratio_limit: float,
) -> tuple[dict, list[str], list[str]]:
    fails: list[str] = []
    warns: list[str] = []
    if not path.exists():
        fails.append(f"{path}: 文件不存在")
        return {"path": str(path), "exists": False, "fails": [fails[-1]], "warns": []}, fails, warns

    try:
        with Image.open(path) as img:
            width, height = img.size
            rgb = img.convert("RGB")
    except Exception as exc:  # noqa: BLE001
        fails.append(f"{path}: 无法打开图片 ({exc})")
        return {"path": str(path), "exists": True, "corrupt": True, "fails": [fails[-1]], "warns": []}, fails, warns

    luma_hist = rgb.convert("L").histogram()
    total_px = max(1, sum(luma_hist))
    mean_luma = sum(val * count for val, count in enumerate(luma_hist)) / total_px
    overexposed_ratio = sum(luma_hist[246:]) / total_px

    resample = Image.Resampling.NEAREST if hasattr(Image, "Resampling") else Image.NEAREST
    sample = rgb.copy()
    sample.thumbnail((320, 320), resample)
    sample_px = list(sample.getdata())
    magenta_count = sum(1 for r, g, b in sample_px if r > 200 and g < 45 and b > 200)
    magenta_ratio = magenta_count / max(1, len(sample_px))

    div8 = (width % 8 == 0) and (height % 8 == 0)
    div16 = (width % 16 == 0) and (height % 16 == 0)
    img_fails: list[str] = []
    img_warns: list[str] = []

    if magenta_ratio >= magenta_ratio_limit:
        msg = f"{path}: 检出疑似 Blender 缺贴图洋红 (magenta) 区域 ({magenta_ratio:.2%})"
        img_fails.append(msg)
        fails.append(msg)
    if mean_luma < dark_threshold:
        msg = f"{path}: 画面偏暗可能吃黑 (mean_luma={mean_luma:.1f} < {dark_threshold})"
        img_warns.append(msg)
        warns.append(msg)
    if overexposed_ratio > bright_ratio_limit:
        msg = f"{path}: 高光过曝比例过高 ({overexposed_ratio:.2%} > {bright_ratio_limit:.0%})"
        img_warns.append(msg)
        warns.append(msg)
    if not div8:
        msg = f"{path}: 分辨率 {width}x{height} 未按 8 像素对齐"
        img_warns.append(msg)
        warns.append(msg)

    info = {
        "path": str(path),
        "exists": True,
        "width": width,
        "height": height,
        "aspect": round(width / max(1, height), 3),
        "div8": div8,
        "div16": div16,
        "mean_luma": round(mean_luma, 2),
        "overexposed_ratio": round(overexposed_ratio, 4),
        "magenta_ratio": round(magenta_ratio, 4),
        "fails": img_fails,
        "warns": img_warns,
    }
    return info, fails, warns


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("images", nargs="*", type=Path, help="keyframe image paths or directories")
    ap.add_argument("--shot-plan", type=Path, help="optional shot-plan.json for start/end pair checks")
    ap.add_argument("--shots", type=Path, help="optional shots.json from keyframes_from_previs.py")
    ap.add_argument("--dark-threshold", type=float, default=18.0)
    ap.add_argument("--bright-ratio", type=float, default=0.25)
    ap.add_argument("--magenta-ratio", type=float, default=0.005)
    ap.add_argument("--pair-luma-delta", type=float, default=70.0)
    ap.add_argument("--sheet", type=Path, help="optional output contact sheet path")
    ap.add_argument("--strict", action="store_true", help="treat warnings as failures")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    collected = collect_images(args.images)
    pairs = load_pairs(args.shot_plan, args.shots, collected)

    existing_keys = {p.resolve() for p in collected}
    for _, s_path, e_path in pairs:
        for p in (s_path, e_path):
            if p.resolve() not in existing_keys:
                existing_keys.add(p.resolve())
                collected.append(p)

    if not collected:
        raise SystemExit("请至少提供一张关键帧图片或 --shot-plan / --shots")

    results: list[dict] = []
    fails: list[str] = []
    warns: list[str] = []
    by_resolved: dict[Path, dict] = {}

    for path in collected:
        info, f_list, w_list = analyze_image(
            path, args.dark_threshold, args.bright_ratio, args.magenta_ratio
        )
        results.append(info)
        by_resolved[path.resolve()] = info
        fails.extend(f_list)
        warns.extend(w_list)

    dims = {(r["width"], r["height"]) for r in results if "width" in r}
    if len(dims) > 1:
        warns.append(f"批次分辨率不一致: {sorted(dims)}")

    pair_reports: list[dict] = []
    for sid, s_path, e_path in pairs:
        s_info = by_resolved.get(s_path.resolve(), {})
        e_info = by_resolved.get(e_path.resolve(), {})
        if "width" not in s_info or "width" not in e_info:
            continue
        p_issues: list[str] = []
        if (s_info["width"], s_info["height"]) != (e_info["width"], e_info["height"]):
            msg = (
                f"pair {sid}: 首尾帧分辨率不一致 "
                f"({s_info['width']}x{s_info['height']} vs {e_info['width']}x{e_info['height']})"
            )
            fails.append(msg)
            p_issues.append(msg)
        luma_delta = abs(s_info["mean_luma"] - e_info["mean_luma"])
        if luma_delta > args.pair_luma_delta:
            msg = f"pair {sid}: 首尾帧亮度跨度过大 (delta={luma_delta:.1f} > {args.pair_luma_delta})"
            warns.append(msg)
            p_issues.append(msg)
        pair_reports.append({
            "shot_id": sid,
            "start": str(s_path),
            "end": str(e_path),
            "luma_delta": round(luma_delta, 2),
            "issues": p_issues,
        })

    if args.sheet:
        valid_imgs = [Path(r["path"]) for r in results if r.get("exists") and not r.get("corrupt")]
        if valid_imgs:
            cmd = [
                sys.executable, str(HERE / "keyframe_sheet.py"),
                *[str(p) for p in valid_imgs],
                "--cols", "4", "--out", str(args.sheet),
            ]
            p = subprocess.run(cmd, capture_output=True, text=True)
            if p.returncode != 0:
                fails.append(f"生成接触表失败: {p.stderr.strip()}")

    failed = bool(fails) or (args.strict and bool(warns))
    status = "fail" if failed else ("warn" if warns else "pass")
    report = {
        "status": status,
        "count": len(results),
        "fails": fails,
        "warns": warns,
        "images": results,
        "pairs": pair_reports,
        "sheet": str(args.sheet) if args.sheet else None,
    }

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        for r in results:
            if "width" in r:
                print(
                    f"FRAME {r['path']} {r['width']}x{r['height']} "
                    f"luma={r['mean_luma']:.1f} overexp={r['overexposed_ratio']:.2%} "
                    f"magenta={r['magenta_ratio']:.2%}"
                )
        for w in warns:
            print(f"WARN {w}")
        for f in fails:
            print(f"FAIL {f}")
        print(f"STATUS {status.upper()}")

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
