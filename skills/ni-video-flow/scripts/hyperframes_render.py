#!/usr/bin/env python3
"""Check prerequisites and render a Hyperframes project to MP4."""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from _media import FFPROBE


def node_version() -> tuple[int, int, int] | None:
    node = shutil.which("node")
    if not node:
        return None
    p = subprocess.run([node, "-v"], capture_output=True, text=True)
    m = re.match(r"v(\d+)\.(\d+)\.(\d+)", p.stdout.strip())
    return tuple(map(int, m.groups())) if m else None


def check(project: Path | None) -> bool:
    ok = True
    version = node_version()
    if version is None:
        print("FAIL node: not found")
        ok = False
    else:
        print(f"{'PASS' if version >= (22, 19, 0) else 'FAIL'} node: v{'.'.join(map(str, version))} (need >=22.19)")
        ok = ok and version >= (22, 19, 0)
    npx = shutil.which("npx")
    print(f"{'PASS' if npx else 'FAIL'} npx: {npx or 'not found'}")
    ok = ok and bool(npx)
    ffmpeg = shutil.which("ffmpeg")
    print(f"{'PASS' if ffmpeg else 'FAIL'} ffmpeg: {ffmpeg or 'not found'}")
    ok = ok and bool(ffmpeg)
    if project is not None:
        index = project / "index.html"
        print(f"{'PASS' if index.exists() else 'FAIL'} index.html: {index}")
        ok = ok and index.exists()
    return ok


def newest_mp4(project: Path, since: float) -> Path | None:
    candidates = [p for p in project.rglob("*.mp4") if p.stat().st_mtime >= since - 2]
    return max(candidates, key=lambda p: p.stat().st_mtime) if candidates else None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project", required=True, type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--init", action="store_true", help="run npx hyperframes init first")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if args.init:
        cmd = ["npx", "--yes", "hyperframes", "init", str(args.project)]
        if args.dry_run:
            print(" ".join(cmd))
        else:
            args.project.parent.mkdir(parents=True, exist_ok=True)
            p = subprocess.run(cmd, cwd=args.project.parent)
            if p.returncode != 0:
                return p.returncode

    if args.check:
        return 0 if check(args.project if args.project.exists() else None) else 1
    if not check(args.project if args.project.exists() else None):
        return 1

    started = time.time()
    cmd = ["npx", "--yes", "hyperframes", "render"]
    if args.dry_run:
        print(" ".join(cmd) + f"  # cwd={args.project}")
        return 0
    p = subprocess.run(cmd, cwd=args.project)
    if p.returncode != 0:
        return p.returncode

    produced = newest_mp4(args.project, started)
    if produced is None:
        print("FAIL render 完成但没有找到新的 MP4", file=sys.stderr)
        return 1
    target = args.out or produced
    if args.out and args.out != produced:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(produced, args.out)
    q = subprocess.run(
        [FFPROBE, "-v", "error", "-show_entries", "format=duration",
         "-show_entries", "stream=codec_type,width,height,avg_frame_rate", "-of", "json", str(target)],
        capture_output=True, text=True,
    )
    print(f"OUTPUT {target}")
    print(q.stdout.strip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
