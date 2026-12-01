#!/usr/bin/env python3
"""Render selected frames from a .blend (or .zip containing one) with Blender."""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

BLENDER_URL = "https://download.blender.org/release/Blender4.5/blender-4.5.9-linux-x64.tar.xz"


def ensure_blender(explicit: str | None) -> str:
    if explicit:
        return explicit
    found = shutil.which("blender")
    if found:
        return found
    root = Path("/content/blender")
    candidate = root / "blender-4.5.9-linux-x64" / "blender"
    if candidate.exists():
        return str(candidate)
    root.mkdir(parents=True, exist_ok=True)
    archive = root / "blender.tar.xz"
    print(f"downloading {BLENDER_URL}", flush=True)
    urllib.request.urlretrieve(BLENDER_URL, archive)
    with tarfile.open(archive) as tar:
        tar.extractall(root)
    return str(candidate)


def unpack(blend: Path) -> Path:
    if blend.suffix.lower() != ".zip":
        return blend
    out = Path("/content/blend_src")
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    with zipfile.ZipFile(blend) as zf:
        zf.extractall(out)
    matches = list(out.rglob("*.blend"))
    if not matches:
        raise SystemExit("zip 里没有 .blend")
    return matches[0]


def frames_from_json(path: Path) -> list[tuple[int, str]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    frames: list[tuple[int, str]] = []
    for shot in data.get("shots", []):
        sid = shot.get("id", "shot")
        frames.append((int(shot["start_frame"]), f"{sid}_start.png"))
        frames.append((int(shot["end_frame"]), f"{sid}_end.png"))
    return frames


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--blend", required=True, type=Path)
    ap.add_argument("--frames", help="comma-separated frame numbers")
    ap.add_argument("--frames-from", type=Path, help="shots.json from keyframes_from_previs.py")
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--blender")
    args = ap.parse_args()

    if not args.blend.exists():
        raise SystemExit(f"找不到 {args.blend}")
    blend = unpack(args.blend)
    blender = ensure_blender(args.blender)

    if args.frames_from:
        targets = frames_from_json(args.frames_from)
    elif args.frames:
        targets = [(int(x), f"frame_{int(x):04d}.png") for x in args.frames.split(",") if x.strip()]
    else:
        raise SystemExit("需要 --frames 或 --frames-from")

    args.out.mkdir(parents=True, exist_ok=True)
    for frame, name in targets:
        pattern = args.out / f"_tmp_{frame:04d}_"
        cmd = [blender, "-b", str(blend), "-o", str(pattern), "-F", "PNG", "-f", str(frame)]
        print(" ".join(cmd), flush=True)
        p = subprocess.run(cmd, capture_output=True, text=True)
        if p.returncode != 0:
            print(p.stdout[-2000:], file=sys.stderr)
            print(p.stderr[-2000:], file=sys.stderr)
            return p.returncode
        produced = sorted(args.out.glob(f"_tmp_{frame:04d}_*.png"))
        if not produced:
            print(f"FAIL frame {frame} 没有输出", file=sys.stderr)
            return 1
        produced[0].rename(args.out / name)
        print(f"OUTPUT {args.out / name}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
