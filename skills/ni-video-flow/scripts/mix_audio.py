#!/usr/bin/env python3
"""Mix voiceover and BGM into a video with optional sidechain ducking."""
from __future__ import annotations

import argparse
import json
import shlex
import subprocess
import sys
from pathlib import Path

from _media import FFMPEG, FFPROBE

H3_DEHARSH_EQ = "equalizer=f=2000:t=q:w=1.5:g=-3,equalizer=f=2700:t=q:w=1.2:g=-4,equalizer=f=3400:t=q:w=1.5:g=-3"


def probe(path: Path) -> dict:
    p = subprocess.run(
        [FFPROBE, "-v", "error", "-show_entries", "stream=codec_type", "-of", "json", str(path)],
        capture_output=True, text=True,
    )
    if p.returncode != 0:
        raise RuntimeError(p.stderr)
    return json.loads(p.stdout)


def has_audio(path: Path) -> bool:
    return any(s.get("codec_type") == "audio" for s in probe(path).get("streams", []))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--video", required=True, type=Path)
    ap.add_argument("--voice", type=Path)
    ap.add_argument("--bgm", type=Path)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--voice-gain-db", type=float, default=0.0)
    ap.add_argument("--bgm-gain-db", type=float, default=-14.0)
    ap.add_argument("--original-gain-db", type=float, default=-18.0)
    ap.add_argument("--ducking", action="store_true", default=True)
    ap.add_argument("--no-ducking", dest="ducking", action="store_false")
    ap.add_argument("--replace-audio", action="store_true", help="drop the video's original audio")
    ap.add_argument("--h3-deharsh", action="store_true", help="apply 3-band EQ (1.8-3.5 kHz cut) to tame MiniMax H3 harshness")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if not args.video.exists():
        raise SystemExit(f"找不到视频: {args.video}")
    if not args.voice and not args.bgm and not args.h3_deharsh:
        raise SystemExit("至少需要 --voice、--bgm 或 --h3-deharsh")

    video_has_audio = has_audio(args.video)
    if args.h3_deharsh and not args.voice and not args.bgm:
        if not video_has_audio:
            raise SystemExit("视频没有音轨，无法执行 --h3-deharsh")
        if args.replace_audio:
            raise SystemExit("--replace-audio 与单独 --h3-deharsh 冲突")
        cmd = [
            FFMPEG, "-y", "-i", str(args.video),
            "-filter_complex", f"[0:a]{H3_DEHARSH_EQ},alimiter=limit=0.95[a]",
            "-map", "0:v", "-map", "[a]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", str(args.output),
        ]
        if args.dry_run:
            print(shlex.join(cmd))
            return 0
        args.output.parent.mkdir(parents=True, exist_ok=True)
        p = subprocess.run(cmd, capture_output=True, text=True)
        if p.returncode != 0:
            raise RuntimeError(p.stderr)
        print(f"OUTPUT {args.output}")
        return 0

    inputs = ["-i", str(args.video)]
    filters: list[str] = []
    mixes: list[str] = []
    idx = 1
    voice_label = None
    bgm_label = None

    if args.voice:
        if not args.voice.exists():
            raise SystemExit(f"找不到配音: {args.voice}")
        inputs += ["-i", str(args.voice)]
        filters.append(f"[{idx}:a]highpass=f=80,volume={args.voice_gain_db}dB[vsrc]")
        voice_label = "[vsrc]"
        idx += 1

    if args.bgm:
        if not args.bgm.exists():
            raise SystemExit(f"找不到 BGM: {args.bgm}")
        inputs += ["-i", str(args.bgm)]
        filters.append(f"[{idx}:a]volume={args.bgm_gain_db}dB[bsrc]")
        bgm_label = "[bsrc]"
        idx += 1

    if voice_label and bgm_label and args.ducking:
        filters.append(f"{voice_label}asplit=2[v1][v2]")
        filters.append(f"{bgm_label}[v1]sidechaincompress=threshold=0.05:ratio=8:attack=20:release=400[bd]")
        mixes.extend(["[v2]", "[bd]"])
    else:
        if voice_label:
            mixes.append(voice_label)
        if bgm_label:
            mixes.append(bgm_label)

    if video_has_audio and not args.replace_audio:
        src_chain = f"{H3_DEHARSH_EQ}," if args.h3_deharsh else ""
        filters.append(f"[0:a]{src_chain}volume={args.original_gain_db}dB[o]")
        mixes.append("[o]")

    filters.append(
        "".join(mixes) + f"amix=inputs={len(mixes)}:duration=longest:dropout_transition=2,alimiter=limit=0.95[a]"
    )

    cmd = [FFMPEG, "-y", *inputs, "-filter_complex", ";".join(filters),
           "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
           "-shortest", str(args.output)]
    if args.dry_run:
        print(shlex.join(cmd))
        return 0

    args.output.parent.mkdir(parents=True, exist_ok=True)
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(p.stderr)
    print(f"OUTPUT {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
