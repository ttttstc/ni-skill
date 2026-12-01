#!/usr/bin/env python3
"""Check the local toolchain for ni-video-flow."""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys

from _media import find_tool


def run(cmd: list[str], timeout: int = 20) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, ((p.stdout or "") + (p.stderr or "")).strip()
    except Exception as exc:  # noqa: BLE001
        return 127, str(exc)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--deep", action="store_true", help="also check gflow auth and credits")
    args = ap.parse_args()

    core = ["ffmpeg", "ffprobe"]
    optional = ["gflow", "colab"]
    ok = True

    for name in core:
        path = find_tool(name)
        usable = False
        try:
            usable = subprocess.run([path, "-version"], capture_output=True, timeout=10).returncode == 0
        except Exception:  # noqa: BLE001
            usable = False
        print(f"{'PASS' if usable else 'FAIL'} {name}: {path if usable else 'not found or broken'}")
        ok = ok and usable

    for name in optional:
        path = shutil.which(name)
        print(f"{'PASS' if path else 'WARN'} {name}: {path or 'not found (optional)'}")

    if shutil.which("gflow"):
        rc, out = run(["gflow", "auth", "status"])
        tail = out.splitlines()[-1] if out else ""
        print(f"{'PASS' if rc == 0 else 'WARN'} gflow auth: {tail}")
        if args.deep and rc == 0:
            rc2, out2 = run(["gflow", "credits", "user"], timeout=40)
            print(f"{'PASS' if rc2 == 0 else 'WARN'} gflow credits: {out2.splitlines()[-1] if out2 else ''}")

    if shutil.which("colab"):
        rc, out = run(["colab", "--help"], timeout=15)
        print(f"{'PASS' if rc == 0 else 'WARN'} colab CLI: {'ok' if rc == 0 else out.splitlines()[-1] if out else ''}")

    node = shutil.which("node")
    if node:
        p = subprocess.run([node, "-v"], capture_output=True, text=True)
        m = re.match(r"v(\d+)\.(\d+)\.(\d+)", p.stdout.strip())
        version = tuple(map(int, m.groups())) if m else (0, 0, 0)
        usable = version >= (22, 19, 0)
        print(f"{'PASS' if usable else 'WARN'} node: v{'.'.join(map(str, version))} (Hyperframes 需要 >=22.19)")
    else:
        print("WARN node: not found (Hyperframes optional)")

    npx = shutil.which("npx")
    print(f"{'PASS' if npx else 'WARN'} npx: {npx or 'not found (Hyperframes optional)'}")

    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
