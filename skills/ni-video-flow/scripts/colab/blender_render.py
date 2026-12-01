#!/usr/bin/env python3
"""Render selected frames or full frame sequences from a .blend (or .zip) with Blender."""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path

BLENDER_URL = "https://download.blender.org/release/Blender4.5/blender-4.5.9-linux-x64.tar.xz"

INIT_SCRIPT = """import bpy
scene = bpy.context.scene
engine = {engine!r}
device = {device!r}
denoiser = {denoiser!r}
samples = {samples!r}

if engine:
    scene.render.engine = engine

if samples is not None and hasattr(scene, "cycles"):
    scene.cycles.samples = samples

if device and hasattr(scene, "cycles"):
    prefs = bpy.context.preferences.addons["cycles"].preferences
    if device == "CPU":
        scene.cycles.device = "CPU"
    else:
        prefs.compute_device_type = device
        prefs.get_devices()
        for dev in prefs.devices:
            dev.use = (dev.type == device)
        scene.cycles.device = "GPU"

if denoiser and hasattr(scene, "cycles"):
    if denoiser == "none":
        scene.cycles.use_denoising = False
    else:
        scene.cycles.use_denoising = True
        scene.cycles.denoiser = "OPENIMAGEDENOISE" if denoiser == "oidn" else "OPTIX"
"""


def ensure_blender(explicit: str | None) -> str:
    if explicit:
        return explicit
    found = shutil.which("blender")
    if found:
        return found
    root = Path("/content/blender")
    candidate = root / "blender-4.5.9-linux-x64" / "blender"
    if candidate.exists():
        return str(candidate)
    root.mkdir(parents=True, exist_ok=True)
    archive = root / "blender.tar.xz"
    print(f"downloading {BLENDER_URL}", flush=True)
    urllib.request.urlretrieve(BLENDER_URL, archive)
    with tarfile.open(archive) as tar:
        tar.extractall(root)
    return str(candidate)


def unpack(blend: Path) -> Path:
    if blend.suffix.lower() != ".zip":
        return blend
    out = Path("/content/blend_src")
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    with zipfile.ZipFile(blend) as zf:
        zf.extractall(out)
    matches = list(out.rglob("*.blend"))
    if not matches:
        raise SystemExit("zip 里没有 .blend")
    return matches[0]


def frames_from_json(path: Path) -> list[tuple[int, str]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    frames: list[tuple[int, str]] = []
    for shot in data.get("shots", []):
        sid = shot.get("id", "shot")
        frames.append((int(shot["start_frame"]), f"{sid}_start.png"))
        frames.append((int(shot["end_frame"]), f"{sid}_end.png"))
    return frames


def missing_ranges(out_dir: Path, start: int, end: int) -> list[tuple[int, int]]:
    missing = [
        f for f in range(start, end + 1)
        if not ((out_dir / f"frame_{f:04d}.png").exists() and (out_dir / f"frame_{f:04d}.png").stat().st_size > 0)
    ]
    if not missing:
        return []
    ranges: list[tuple[int, int]] = []
    seg_s = seg_e = missing[0]
    for f in missing[1:]:
        if f == seg_e + 1:
            seg_e = f
        else:
            ranges.append((seg_s, seg_e))
            seg_s = seg_e = f
    ranges.append((seg_s, seg_e))
    return ranges


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--blend", required=True, type=Path)
    ap.add_argument("--frames", help="comma-separated frame numbers")
    ap.add_argument("--frames-from", type=Path, help="shots.json from keyframes_from_previs.py")
    ap.add_argument("--start", type=int, help="sequence start frame (inclusive, use with --end)")
    ap.add_argument("--end", type=int, help="sequence end frame (inclusive, use with --start)")
    ap.add_argument("--engine", choices=["CYCLES", "BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"])
    ap.add_argument("--device", choices=["OPTIX", "CUDA", "CPU"])
    ap.add_argument("--denoiser", choices=["oidn", "optix", "none"])
    ap.add_argument("--samples", type=int)
    ap.add_argument("--resume", action="store_true", help="skip existing non-empty frames in --start/--end mode")
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--blender")
    args = ap.parse_args()

    has_seq = args.start is not None or args.end is not None
    if has_seq and (args.start is None or args.end is None):
        raise SystemExit("--start 与 --end 必须成对使用")
    if has_seq and (args.frames or args.frames_from):
        raise SystemExit("--start/--end 与 --frames/--frames-from 互斥")
    if has_seq and args.start > args.end:
        raise SystemExit(f"--start ({args.start}) 不能大于 --end ({args.end})")

    if not args.blend.exists():
        raise SystemExit(f"找不到 {args.blend}")
    blend = unpack(args.blend)
    blender = ensure_blender(args.blender)
    args.out.mkdir(parents=True, exist_ok=True)

    need_init = any(v is not None for v in (args.engine, args.device, args.denoiser, args.samples))
    with tempfile.TemporaryDirectory(prefix="ni-blender-") as tmp:
        init_args: list[str] = []
        if need_init:
            init_py = Path(tmp) / "init_render.py"
            init_py.write_text(
                INIT_SCRIPT.format(
                    engine=args.engine,
                    device=args.device,
                    denoiser=args.denoiser,
                    samples=args.samples,
                ),
                encoding="utf-8",
            )
            init_args = ["-P", str(init_py)]

        if has_seq:
            ranges = missing_ranges(args.out, args.start, args.end) if args.resume else [(args.start, args.end)]
            if not ranges:
                expected = args.end - args.start + 1
                print(f"OUTPUT {args.out} frames={expected} (all cached)", flush=True)
                return 0
            pattern = args.out / "frame_####"
            for seg_s, seg_e in ranges:
                cmd = [
                    blender, "-b", str(blend), *init_args,
                    "-o", str(pattern), "-F", "PNG",
                    "-s", str(seg_s), "-e", str(seg_e), "-a",
                ]
                print(" ".join(cmd), flush=True)
                p = subprocess.run(cmd, capture_output=True, text=True)
                if p.returncode != 0:
                    print(p.stdout[-2000:], file=sys.stderr)
                    print(p.stderr[-2000:], file=sys.stderr)
                    return p.returncode
            produced = [
                args.out / f"frame_{f:04d}.png"
                for f in range(args.start, args.end + 1)
                if (args.out / f"frame_{f:04d}.png").exists() and (args.out / f"frame_{f:04d}.png").stat().st_size > 0
            ]
            expected = args.end - args.start + 1
            if len(produced) < expected:
                print(f"FAIL 预期 {expected} 帧，实得 {len(produced)} 帧", file=sys.stderr)
                return 1
            print(f"OUTPUT {args.out} frames={len(produced)}", flush=True)
            return 0

        if args.frames_from:
            targets = frames_from_json(args.frames_from)
        elif args.frames:
            targets = [(int(x), f"frame_{int(x):04d}.png") for x in args.frames.split(",") if x.strip()]
        else:
            raise SystemExit("需要 --frames、--frames-from 或 --start/--end")

        for frame, name in targets:
            pattern = args.out / f"_tmp_{frame:04d}_"
            cmd = [blender, "-b", str(blend), *init_args, "-o", str(pattern), "-F", "PNG", "-f", str(frame)]
            print(" ".join(cmd), flush=True)
            p = subprocess.run(cmd, capture_output=True, text=True)
            if p.returncode != 0:
                print(p.stdout[-2000:], file=sys.stderr)
                print(p.stderr[-2000:], file=sys.stderr)
                return p.returncode
            produced = sorted(args.out.glob(f"_tmp_{frame:04d}_*.png"))
            if not produced:
                print(f"FAIL frame {frame} 没有输出", file=sys.stderr)
                return 1
            produced[0].rename(args.out / name)
            print(f"OUTPUT {args.out / name}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
