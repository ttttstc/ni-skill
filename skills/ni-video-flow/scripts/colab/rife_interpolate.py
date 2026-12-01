#!/usr/bin/env python3
"""Interpolate video frame rate (e.g. 24fps -> 60fps) via Practical-RIFE with FFmpeg minterpolate fallback."""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path


def mark(state: str, message: str = "") -> None:
    Path(f"/content/{state}").write_text(message, encoding="utf-8")


def probe_fps(video: Path) -> float:
    p = subprocess.run(
        [
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=avg_frame_rate",
            "-of", "json", str(video),
        ],
        capture_output=True, text=True,
    )
    if p.returncode != 0:
        return 24.0
    streams = json.loads(p.stdout).get("streams", [])
    raw = str((streams[0] if streams else {}).get("avg_frame_rate") or "24/1")
    if "/" in raw:
        num, den = raw.split("/", 1)
        if float(den) > 0 and float(num) > 0:
            return float(num) / float(den)
    try:
        val = float(raw)
        return val if val > 0 else 24.0
    except ValueError:
        return 24.0


def rife_available(repo_dir: Path) -> bool:
    script = repo_dir / "inference_video.py"
    train_log = repo_dir / "train_log"
    if not script.exists() or not train_log.exists():
        return False
    return any(train_log.glob("*.pkl"))


def run_practical_rife(
    input_path: Path,
    output_path: Path,
    target_fps: float,
    src_fps: float,
    repo_dir: Path,
) -> None:
    exp = max(1, math.ceil(math.log2(max(1.01, target_fps / max(1.0, src_fps)))))
    mult = 2 ** exp
    help_proc = subprocess.run(
        [sys.executable, "inference_video.py", "--help"],
        cwd=repo_dir, capture_output=True, text=True,
    )
    help_txt = (help_proc.stdout or "") + (help_proc.stderr or "")

    with tempfile.TemporaryDirectory(prefix="ni-rife-") as tmp:
        raw_out = Path(tmp) / "rife_raw.mp4"
        cmd = [sys.executable, "inference_video.py", "--fp16", "--video", str(input_path), "--output", str(raw_out)]
        if "--multi" in help_txt:
            cmd += ["--multi", str(mult)]
        else:
            cmd += ["--exp", str(exp)]
        print(" ".join(cmd), flush=True)
        p = subprocess.run(cmd, cwd=repo_dir)
        if p.returncode != 0 or not raw_out.exists():
            raise RuntimeError(f"Practical-RIFE failed (rc={p.returncode})")

        output_path.parent.mkdir(parents=True, exist_ok=True)
        mux_cmd = [
            "ffmpeg", "-y",
            "-i", str(raw_out), "-i", str(input_path),
            "-map", "0:v", "-map", "1:a?",
            "-vf", f"fps={target_fps:g}",
            "-c:v", "libx264", "-crf", "17", "-preset", "medium", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-shortest",
            str(output_path),
        ]
        print(" ".join(mux_cmd), flush=True)
        subprocess.run(mux_cmd, check=True)


def run_minterpolate_fallback(input_path: Path, output_path: Path, target_fps: float) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y", "-i", str(input_path),
        "-vf", f"minterpolate=fps={target_fps:g}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1",
        "-c:v", "libx264", "-crf", "17", "-preset", "medium", "-pix_fmt", "yuv420p",
        "-c:a", "copy",
        str(output_path),
    ]
    print(" ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)


def export_deliver_1080p(master: Path, deliver_path: Path, target_fps: float) -> None:
    deliver_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y", "-i", str(master),
        "-vf", f"scale=1920:1080:flags=lanczos,fps={target_fps:g}",
        "-c:v", "libx264", "-crf", "17", "-preset", "slow", "-pix_fmt", "yuv420p",
        "-c:a", "copy",
        str(deliver_path),
    ]
    print(" ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", required=True, type=Path)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--target-fps", type=float, default=60.0)
    ap.add_argument("--repo-dir", type=Path, default=Path("/content/Practical-RIFE"))
    ap.add_argument("--no-fallback", action="store_true", help="fail instead of falling back to ffmpeg minterpolate")
    ap.add_argument("--deliver-1080p", type=Path, help="optional Lanczos 1920x1080 delivery output")
    args = ap.parse_args()

    try:
        src_fps = probe_fps(args.input)
        used_fallback = False
        if rife_available(args.repo_dir):
            try:
                run_practical_rife(args.input, args.output, args.target_fps, src_fps, args.repo_dir)
            except Exception as exc:  # noqa: BLE001
                if args.no_fallback:
                    raise
                print(f"WARN Practical-RIFE failed ({exc}), falling back to ffmpeg minterpolate", flush=True)
                run_minterpolate_fallback(args.input, args.output, args.target_fps)
                used_fallback = True
        else:
            if args.no_fallback:
                raise SystemExit(f"找不到 Practical-RIFE ({args.repo_dir})，且指定了 --no-fallback")
            print(f"WARN Practical-RIFE missing at {args.repo_dir}, falling back to ffmpeg minterpolate", flush=True)
            run_minterpolate_fallback(args.input, args.output, args.target_fps)
            used_fallback = True

        if args.deliver_1080p:
            export_deliver_1080p(args.output, args.deliver_1080p, args.target_fps)

        mark("DONE", "fallback=minterpolate" if used_fallback else "rife")
        print(f"OUTPUT {args.output}", flush=True)
        if args.deliver_1080p:
            print(f"DELIVER {args.deliver_1080p}", flush=True)
        return 0
    except Exception as exc:  # noqa: BLE001
        mark("FAILED", str(exc))
        print(f"FAIL {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
