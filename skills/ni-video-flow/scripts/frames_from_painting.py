#!/usr/bin/env python3
"""Cut one painting/photo into N first-frame crops with slight zoom/offset."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageOps


def crop_zoom(img: Image.Image, zoom: float, dx: float, dy: float) -> Image.Image:
    """zoom<1 crops a smaller region; dx/dy are -1..1 offsets within the slack."""
    w, h = img.size
    cw, ch = int(w * zoom), int(h * zoom)
    max_x, max_y = w - cw, h - ch
    x = int(max_x * (0.5 + dx / 2))
    y = int(max_y * (0.5 + dy / 2))
    return img.crop((x, y, x + cw, y + ch))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("image", type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--count", type=int, default=4)
    ap.add_argument("--aspect", default="16:9")
    ap.add_argument("--width", type=int, default=960)
    ap.add_argument("--height", type=int, default=544)
    args = ap.parse_args()

    if not args.image.exists():
        raise SystemExit(f"找不到图片: {args.image}")

    img = Image.open(args.image).convert("RGB")
    aw, ah = (int(x) for x in args.aspect.split(":"))
    target_ratio = aw / ah
    src_ratio = img.width / img.height
    if src_ratio > target_ratio:
        new_w = int(img.height * target_ratio)
        img = img.crop(((img.width - new_w) // 2, 0, (img.width + new_w) // 2, img.height))
    else:
        new_h = int(img.width / target_ratio)
        img = img.crop((0, (img.height - new_h) // 2, img.width, (img.height + new_h) // 2))

    presets = [
        (1.0, 0.0, 0.0),
        (0.78, -0.5, 0.2),
        (0.66, 0.4, -0.3),
        (0.88, 0.0, 0.1),
    ]
    while len(presets) < args.count:
        presets.append((0.75 + 0.05 * (len(presets) % 3), 0.0, 0.0))

    args.out.mkdir(parents=True, exist_ok=True)
    for i in range(args.count):
        zoom, dx, dy = presets[i]
        crop = crop_zoom(img, zoom, dx, dy)
        crop = ImageOps.fit(crop, (args.width, args.height), Image.LANCZOS)
        path = args.out / f"painting_{i + 1:02d}.png"
        crop.save(path)
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
