#!/usr/bin/env python3
"""Join video clips with hard cuts or crossfades, then verify with ffprobe."""
from __future__ import annotations

import argparse
import json
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

from _media import FFMPEG, FFPROBE


def run(cmd: list[str], dry_run: bool = False) -> subprocess.CompletedProcess[str]:
    if dry_run:
        print(shlex.join(cmd))
        return subprocess.CompletedProcess(cmd, 0, "", "")
    return subprocess.run(cmd, capture_output=True, text=True)


def probe(path: Path) -> dict:
    p = run([
        FFPROBE, "-v", "error", "-show_entries",
        "format=duration:stream=codec_type,width,height,avg_frame_rate",
        "-of", "json", str(path),
    ])
    if p.returncode != 0:
        raise RuntimeError(f"ffprobe failed for {path}: {p.stderr}")
    return json.loads(p.stdout)


def duration(path: Path) -> float:
    data = probe(path)
    return float(data.get("format", {}).get("duration", 0.0))


def has_audio(path: Path) -> bool:
    data = probe(path)
    return any(s.get("codec_type") == "audio" for s in data.get("streams", []))


def concat(clips: list[Path], output: Path, dry_run: bool) -> None:
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as fh:
        for clip in clips:
            fh.write("file '{}'\n".format(clip.resolve().as_posix().replace("'", "'\\''")))
        list_path = Path(fh.name)
    try:
        audio = all(has_audio(c) for c in clips)
        cmd = [
            FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", str(list_path),
            "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p",
        ]
        if audio:
            cmd += ["-c:a", "aac", "-b:a", "192k"]
        else:
            cmd += ["-an"]
        cmd.append(str(output))
        p = run(cmd, dry_run)
        if not dry_run and p.returncode != 0:
            raise RuntimeError(p.stderr)
    finally:
        list_path.unlink(missing_ok=True)


def crossfade(clips: list[Path], output: Path, fade: float, dry_run: bool) -> None:
    durations = [duration(c) for c in clips]
    if any(d <= fade for d in durations):
        raise SystemExit(f"每个片段必须长于交叉淡化时长 {fade}s")
    audio = all(has_audio(c) for c in clips)

    inputs: list[str] = []
    for clip in clips:
        inputs += ["-i", str(clip)]

    filters: list[str] = []
    offset = durations[0] - fade
    last_v = "0:v"
    for i in range(1, len(clips)):
        out = f"v{i}"
        filters.append(f"[{last_v}][{i}:v]xfade=transition=fade:duration={fade}:offset={offset:.3f}[{out}]")
        last_v = out
        offset += durations[i] - fade

    maps = ["-map", f"[{last_v}]"]
    if audio:
        last_a = "0:a"
        for i in range(1, len(clips)):
            out = f"a{i}"
            filters.append(f"[{last_a}][{i}:a]acrossfade=d={fade}:c1=tri:c2=tri[{out}]")
            last_a = out
        maps += ["-map", f"[{last_a}]"]
        acodec = ["-c:a", "aac", "-b:a", "192k"]
    else:
        acodec = ["-an"]

    cmd = [FFMPEG, "-y", *inputs, "-filter_complex", ";".join(filters), *maps,
           "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p",
           *acodec, str(output)]
    p = run(cmd, dry_run)
    if not dry_run and p.returncode != 0:
        raise RuntimeError(p.stderr)


def verify(path: Path) -> float:
    data = probe(path)
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), {})
    audio = any(s.get("codec_type") == "audio" for s in streams)
    duration = float(data.get("format", {}).get("duration", 0))
    print(
        f"OUTPUT {path} duration={duration:.2f}s "
        f"video={video.get('width')}x{video.get('height')}@{video.get('avg_frame_rate')} audio={audio}"
    )
    return duration


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("clips", nargs="+", type=Path)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--mode", choices=["concat", "firstlast", "crossfade"], default="crossfade")
    ap.add_argument("--crossfade", type=float, default=0.5)
    ap.add_argument("--target-duration", type=float)
    ap.add_argument("--tolerance", type=float, default=0.5)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    clips = [c for c in args.clips if c.exists()]
    if len(clips) != len(args.clips):
        missing = [str(c) for c in args.clips if not c.exists()]
        raise SystemExit(f"找不到片段: {missing}")
    if not clips:
        raise SystemExit("至少需要一个片段")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.mode == "crossfade" and len(clips) > 1:
        crossfade(clips, args.output, args.crossfade, args.dry_run)
    else:
        concat(clips, args.output, args.dry_run)

    if not args.dry_run:
        actual = verify(args.output)
        if args.target_duration is not None and abs(actual - args.target_duration) > args.tolerance:
            print(
                f"FAIL target duration {args.target_duration}s, got {actual:.2f}s "
                f"(tolerance {args.tolerance}s)"
            )
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
