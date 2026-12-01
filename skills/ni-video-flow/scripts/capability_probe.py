#!/usr/bin/env python3
"""Probe local video capabilities and report ready / degraded / blocked."""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

from _media import find_tool


def cmd_ok(cmd: list[str], timeout: int = 15) -> tuple[bool, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        out = ((p.stdout or "") + (p.stderr or "")).strip()
        return p.returncode == 0, out.splitlines()[-1] if out else ""
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)


def http_ok(url: str, timeout: int = 3) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return 200 <= resp.status < 300
    except Exception:  # noqa: BLE001
        return False


def node_version() -> tuple[int, int, int] | None:
    node = shutil.which("node")
    if not node:
        return None
    import re
    p = subprocess.run([node, "-v"], capture_output=True, text=True)
    m = re.match(r"v(\d+)\.(\d+)\.(\d+)", p.stdout.strip())
    return tuple(map(int, m.groups())) if m else None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project-dir", type=Path, default=Path("."))
    ap.add_argument("--comfyui-url", default="http://127.0.0.1:8188")
    ap.add_argument("--fast", action="store_true", help="skip auth and localhost HTTP checks")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    ready: list[str] = []
    degraded: list[dict] = []
    blocked: list[dict] = []
    details: dict = {}

    for name in ["ffmpeg", "ffprobe"]:
        path = find_tool(name)
        ok, _ = cmd_ok([path, "-version"])
        if ok:
            ready.append(name)
        else:
            blocked.append({"name": name, "reason": "missing or broken"})
        details[name] = path

    gflow = shutil.which("gflow")
    if gflow:
        if args.fast:
            degraded.append({"name": "flow-auth", "reason": "not checked (--fast)"})
        else:
            ok, out = cmd_ok(["gflow", "auth", "status"])
            if ok:
                ready.append("gflow")
            else:
                blocked.append({"name": "flow-auth", "reason": out or "not logged in"})
        details["gflow"] = gflow
    else:
        blocked.append({"name": "gflow", "reason": "not found"})

    colab = shutil.which("colab")
    if colab:
        if args.fast:
            degraded.append({"name": "colab-auth", "reason": "not checked (--fast)"})
        else:
            ok, out = cmd_ok(["colab", "sessions"], timeout=20)
            if ok:
                ready.append("colab")
            else:
                blocked.append({"name": "colab-auth", "reason": out or "not logged in"})
        details["colab"] = colab
    else:
        blocked.append({"name": "colab", "reason": "not found"})

    version = node_version()
    if version and version >= (22, 19, 0) and shutil.which("npx"):
        ready.append("hyperframes")
        details["node"] = ".".join(map(str, version))
    elif shutil.which("node"):
        degraded.append({"name": "hyperframes", "reason": f"node {version or 'unknown'} < 22.19 or npx missing"})
    else:
        blocked.append({"name": "hyperframes", "reason": "node/npx not found"})

    if not args.fast and http_ok(f"{args.comfyui_url}/system_stats"):
        ready.append("comfyui")
    elif args.fast:
        degraded.append({"name": "comfyui", "reason": "skipped (--fast)"})
    else:
        blocked.append({"name": "comfyui", "reason": f"{args.comfyui_url} unreachable"})

    if shutil.which("blender"):
        ready.append("blender")
        details["blender"] = shutil.which("blender")
    else:
        degraded.append({"name": "blender", "reason": "local binary missing; use Colab blender_render.py"})

    root = args.project_dir
    cosy = root / "CosyVoice" / "pretrained_models" / "CosyVoice2-0.5B"
    if cosy.exists():
        ready.append("cosyvoice")
    else:
        degraded.append({"name": "cosyvoice", "reason": "CosyVoice2 model dir not found"})

    if (root / "ACE-Step").exists():
        ready.append("ace-step")
    else:
        degraded.append({"name": "ace-step", "reason": "ACE-Step repo not found"})

    flash = root / "FlashVSR_Plus" / "ckpts"
    if flash.exists():
        ready.append("flashvsr")
    else:
        degraded.append({"name": "flashvsr", "reason": "FlashVSR+ ckpts not found"})

    report = {"ready": ready, "degraded": degraded, "blocked": blocked, "details": details}
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print("READY   " + ", ".join(ready) if ready else "READY   (none)")
        for item in degraded:
            print(f"DEGRADE {item['name']}: {item['reason']}")
        for item in blocked:
            print(f"BLOCKED {item['name']}: {item['reason']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
