#!/usr/bin/env python3
"""Run delivery QA on a video: streams, duration, fps, black, freeze, loudness."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

from _media import FFMPEG, FFPROBE

BLACK = re.compile(r"black_start:([\d.]+) black_end:([\d.]+)")
FREEZE = re.compile(r"freeze_start:\s*([\d.]+)")
LUFS = re.compile(r"I:\s*(-?[\d.]+)\s*LUFS")


def probe(path: Path) -> dict:
    p = subprocess.run(
        [
            FFPROBE, "-v", "error", "-count_frames",
            "-show_entries", "format=duration:stream=codec_type,width,height,avg_frame_rate,nb_read_frames",
            "-of", "json", str(path),
        ],
        capture_output=True, text=True,
    )
    if p.returncode != 0:
        raise RuntimeError(p.stderr)
    return json.loads(p.stdout)


def filter_stderr(path: Path, vf: str) -> str:
    p = subprocess.run(
        [FFMPEG, "-hide_banner", "-nostats", "-i", str(path), "-vf", vf, "-an", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    return p.stderr


def audio_stderr(path: Path, af: str) -> str:
    p = subprocess.run(
        [FFMPEG, "-hide_banner", "-nostats", "-i", str(path), "-af", af, "-f", "null", "-"],
        capture_output=True, text=True,
    )
    return p.stderr


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--video", required=True, type=Path)
    ap.add_argument("--expected-duration", type=float)
    ap.add_argument("--tolerance", type=float, default=0.5)
    ap.add_argument("--expected-fps", type=float)
    ap.add_argument("--require-audio", action="store_true")
    ap.add_argument("--strict", action="store_true", help="treat black/freeze/loudness warnings as failures")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    if not args.video.exists():
        print(f"FAIL 找不到视频: {args.video}")
        return 1

    try:
        info = probe(args.video)
    except Exception as exc:  # noqa: BLE001
        print(f"FAIL ffprobe 失败: {exc}")
        return 1

    streams = info.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    duration = float(info.get("format", {}).get("duration", 0) or 0)
    fps = 0.0
    if video and video.get("avg_frame_rate"):
        num, _, den = video["avg_frame_rate"].partition("/")
        fps = float(num) / float(den or 1)
    frames = int(video.get("nb_read_frames") or 0) if video else 0

    checks: list[dict] = []

    def check(name: str, status: str, detail: str) -> None:
        checks.append({"name": name, "status": status, "detail": detail})

    if video is None:
        check("video_stream", "fail", "没有视频流")
    else:
        check("video_stream", "pass", f"{video.get('width')}x{video.get('height')} @ {fps:.3f} fps")

    if args.require_audio and audio is None:
        check("audio_stream", "fail", "没有音频流")
    elif audio is not None:
        check("audio_stream", "pass", "有音频流")

    if args.expected_duration is not None:
        delta = abs(duration - args.expected_duration)
        check("duration", "pass" if delta <= args.tolerance else "fail",
              f"{duration:.2f}s vs {args.expected_duration:.2f}s (±{args.tolerance}s)")
    else:
        check("duration", "pass", f"{duration:.2f}s")

    if args.expected_fps is not None and video is not None:
        delta = abs(fps - args.expected_fps)
        check("fps", "pass" if delta <= 0.5 else "fail",
              f"{fps:.3f} vs {args.expected_fps:.3f}")
    elif video is not None:
        check("fps", "pass", f"{fps:.3f}")

    if video is not None and duration > 0:
        expected = duration * fps
        delta = abs(frames - expected)
        check("frame_count", "warn" if delta > 2 else "pass",
              f"{frames} frames vs {expected:.1f} expected")

    black_text = filter_stderr(args.video, "blackdetect=d=0.1:pix_th=0.10")
    black = [(float(a), float(b)) for a, b in BLACK.findall(black_text)]
    long_black = [(a, b) for a, b in black if b - a >= 0.5]
    check("black", ("fail" if args.strict else "warn") if long_black else "pass",
          f"{len(long_black)} segments >= 0.5s" if long_black else "none")

    freeze_text = filter_stderr(args.video, "freezedetect=n=0.003:d=0.5")
    freezes = [float(x) for x in FREEZE.findall(freeze_text)]
    check("freeze", ("fail" if args.strict else "warn") if freezes else "pass",
          f"{len(freezes)} freeze starts" if freezes else "none")

    lufs = None
    if audio is not None:
        loud_text = audio_stderr(args.video, "ebur128=peak=true")
        values = LUFS.findall(loud_text)
        if values:
            lufs = float(values[-1])
            bad = lufs < -24 or lufs > -8
            check("loudness", ("fail" if args.strict else "warn") if bad else "pass",
                  f"{lufs:.1f} LUFS")
        else:
            check("loudness", "warn", "没有解析到 LUFS")

    failed = [c for c in checks if c["status"] == "fail"]
    report = {
        "video": str(args.video),
        "duration": round(duration, 3),
        "fps": round(fps, 3),
        "frames": frames,
        "lufs": lufs,
        "black_segments": black,
        "freeze_starts": freezes,
        "checks": checks,
        "status": "fail" if failed else "pass",
    }
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        for c in checks:
            print(f"{c['status'].upper():4} {c['name']}: {c['detail']}")
        print(f"STATUS {'FAIL' if failed else 'PASS'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
