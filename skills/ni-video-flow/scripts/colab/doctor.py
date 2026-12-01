#!/usr/bin/env python3
"""Check the local Google Colab CLI toolchain."""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path


def find_tool(name: str) -> str:
    candidates: list[str] = []
    found = shutil.which(name)
    if found:
        candidates.append(found)
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        suffix = Path(ffmpeg).suffix
        candidates.append(str(Path(ffmpeg).with_name(name + suffix if suffix else name)))
    for candidate in candidates:
        try:
            if subprocess.run([candidate, "-version"], capture_output=True, timeout=10).returncode == 0:
                return candidate
        except Exception:  # noqa: BLE001
            continue
    return name


def run(cmd: list[str], timeout: int = 20) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, ((p.stdout or "") + (p.stderr or "")).strip()
    except Exception as exc:  # noqa: BLE001
        return 127, str(exc)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--deep", action="store_true", help="also check OAuth session")
    args = ap.parse_args()

    core = ["colab", "ffmpeg", "ffprobe"]
    ok = True
    for name in core:
        path = shutil.which(name) if name == "colab" else find_tool(name)
        probe = ["--help"] if name == "colab" else ["-version"]
        usable = False
        try:
            usable = subprocess.run([path, *probe], capture_output=True, timeout=15).returncode == 0
        except Exception:  # noqa: BLE001
            usable = False
        print(f"{'PASS' if usable else 'FAIL'} {name}: {path if usable else 'not found or broken'}")
        ok = ok and usable

    if shutil.which("colab"):
        rc, out = run(["colab", "--help"], timeout=15)
        print(f"{'PASS' if rc == 0 else 'FAIL'} colab CLI: {'ok' if rc == 0 else out.splitlines()[-1] if out else ''}")
        ok = ok and rc == 0
        if args.deep:
            rc2, out2 = run(["colab", "sessions"], timeout=25)
            print(f"{'PASS' if rc2 == 0 else 'WARN'} colab auth: {out2.splitlines()[-1] if out2 else ''}")

    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
