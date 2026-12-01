"""Resolve working ffmpeg/ffprobe binaries (skip broken PATH entries)."""
from __future__ import annotations

import shutil
import subprocess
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
            p = subprocess.run([candidate, "-version"], capture_output=True, timeout=10)
            if p.returncode == 0:
                return candidate
        except Exception:  # noqa: BLE001
            continue
    return name


FFMPEG = find_tool("ffmpeg")
FFPROBE = find_tool("ffprobe")
