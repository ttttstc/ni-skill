#!/usr/bin/env python3
"""Split a frame range into segments and emit the first/last keyframes to render."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def split_frames(frames: int, segments: int) -> list[tuple[int, int]]:
    if frames < 2:
        raise ValueError("frames must be >= 2")
    if segments < 1:
        raise ValueError("segments must be >= 1")
    base, rem = divmod(frames - 1, segments)
    spans: list[tuple[int, int]] = []
    start = 1
    for i in range(segments):
        length = base + (1 if i < rem else 0)
        end = start + length
        spans.append((start, end))
        start = end  # share the boundary frame
    spans[-1] = (spans[-1][0], frames)
    return spans


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--frames", type=int, required=True, help="total frames, 1-based inclusive")
    ap.add_argument("--segments", type=int, required=True)
    ap.add_argument("--fps", type=float, default=24.0)
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args()

    spans = split_frames(args.frames, args.segments)
    shots = []
    for i, (start, end) in enumerate(spans, 1):
        shots.append({
            "id": f"s{i}",
            "start_frame": start,
            "end_frame": end,
            "duration_seconds": round((end - start) / args.fps, 3),
            "start_keyframe": f"keyframes/s{i}_start.png",
            "end_keyframe": f"keyframes/s{i}_end.png",
        })
    data = {"frames": args.frames, "segments": args.segments, "fps": args.fps, "shots": shots}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(data, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
