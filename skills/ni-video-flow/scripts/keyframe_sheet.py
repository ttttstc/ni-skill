#!/usr/bin/env python3
"""Build a labelled contact sheet from images or evenly sampled video frames."""
from __future__ import annotations

import argparse
import math
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from _media import FFMPEG, FFPROBE


def extract_frames(video: Path, count: int, out_dir: Path) -> list[Path]:
    p = subprocess.run(
        [FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
        capture_output=True, text=True,
    )
    if p.returncode != 0:
        raise RuntimeError(p.stderr)
    total = float(p.stdout.strip())
    frames: list[Path] = []
    for i in range(count):
        t = total * (i + 0.5) / count
        out = out_dir / f"frame_{i + 1:02d}.png"
        q = subprocess.run(
            [FFMPEG, "-y", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1", str(out)],
            capture_output=True, text=True,
        )
        if q.returncode != 0:
            raise RuntimeError(q.stderr)
        frames.append(out)
    return frames


def sheet(images: list[Path], out: Path, cols: int, thumb_w: int) -> None:
    if not images:
        raise SystemExit("没有图片")
    thumbs: list[Image.Image] = []
    for image in images:
        img = Image.open(image).convert("RGB")
        ratio = thumb_w / img.width
        thumbs.append(img.resize((thumb_w, max(1, int(img.height * ratio))), Image.LANCZOS))

    rows = math.ceil(len(thumbs) / cols)
    cell_h = max(t.height for t in thumbs) + 28
    sheet_img = Image.new("RGB", (cols * thumb_w + (cols - 1) * 8, rows * cell_h), "white")
    draw = ImageDraw.Draw(sheet_img)
    try:
        font = ImageFont.load_default()
    except Exception:  # noqa: BLE001
        font = None

    for idx, thumb in enumerate(thumbs):
        r, c = divmod(idx, cols)
        x = c * (thumb_w + 8)
        y = r * cell_h
        sheet_img.paste(thumb, (x, y))
        draw.rectangle([x, y, x + thumb_w - 1, y + thumb.height - 1], outline=(200, 200, 200))
        draw.text((x + 4, y + thumb.height + 4), f"{idx + 1:02d}", fill=(20, 20, 20), font=font)

    out.parent.mkdir(parents=True, exist_ok=True)
    sheet_img.save(out)
    print(f"OUTPUT {out} {sheet_img.width}x{sheet_img.height} tiles={len(thumbs)}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("images", nargs="*", type=Path)
    ap.add_argument("--video", type=Path)
    ap.add_argument("--count", type=int, default=8, help="frames to sample when --video is used")
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--cols", type=int, default=4)
    ap.add_argument("--thumb-width", type=int, default=480)
    args = ap.parse_args()

    if args.video:
        with tempfile.TemporaryDirectory(prefix="ni-keyframes-") as tmp:
            frames = extract_frames(args.video, args.count, Path(tmp))
            sheet(frames, args.out, args.cols, args.thumb_width)
    else:
        images = [p for p in args.images if p.exists()]
        if len(images) != len(args.images):
            raise SystemExit("部分图片不存在")
        sheet(images, args.out, args.cols, args.thumb_width)
    return 0


if __name__ == "__main__":
    sys.exit(main())
