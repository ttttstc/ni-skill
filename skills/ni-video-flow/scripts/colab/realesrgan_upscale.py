#!/usr/bin/env python3
"""Frame-based Real-ESRGAN upscale, used when FlashVSR+ is unavailable."""
from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

MODEL_URL = "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth"


def mark(state: str, message: str = "") -> None:
    Path(f"/content/{state}").write_text(message, encoding="utf-8")


def patch_torchvision() -> None:
    import types
    import torchvision.transforms.functional as F
    module = types.ModuleType("torchvision.transforms.functional_tensor")
    module.rgb_to_grayscale = F.rgb_to_grayscale
    sys.modules["torchvision.transforms.functional_tensor"] = module


def ensure_model(path: Path) -> Path:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        print(f"downloading {MODEL_URL}", flush=True)
        subprocess.run(["wget", "-q", "-O", str(path), MODEL_URL], check=True)
    return path


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", required=True, type=Path)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--scale", type=int, choices=[2, 4], default=4)
    ap.add_argument("--model-path", type=Path, default=Path("/content/RealESRGAN_x4plus.pth"))
    ap.add_argument("--tile", type=int, default=0)
    args = ap.parse_args()

    try:
        patch_torchvision()
        from basicsr.archs.rrdbnet_arch import RRDBNet
        from realesrgan import RealESRGANer

        model_path = ensure_model(args.model_path)
        model = RRDBNet(num_in_ch=3, num_out_ch=3, num_feat=64, num_block=23, num_grow_ch=32, scale=4)
        upsampler = RealESRGANer(
            scale=4,
            model_path=str(model_path),
            model=model,
            tile=args.tile,
            tile_pad=10,
            pre_pad=0,
            half=True,
        )

        with tempfile.TemporaryDirectory(prefix="ni-esrgan-") as tmp:
            frames = Path(tmp) / "in"
            out = Path(tmp) / "out"
            frames.mkdir()
            out.mkdir()
            subprocess.run(["ffmpeg", "-y", "-i", str(args.input), str(frames / "%08d.png")], check=True)
            for i, frame in enumerate(sorted(frames.glob("*.png")), 1):
                import cv2
                img = cv2.imread(str(frame), cv2.IMREAD_UNCHANGED)
                result, _ = upsampler.enhance(img, outscale=args.scale)
                cv2.imwrite(str(out / frame.name), result)
                if i % 50 == 0:
                    print(f"upscaled {i}", flush=True)
            silent = Path(tmp) / "silent.mp4"
            subprocess.run(
                ["ffmpeg", "-y", "-framerate", "24", "-i", str(out / "%08d.png"),
                 "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", str(silent)],
                check=True,
            )
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(silent), "-i", str(args.input),
                 "-map", "0:v", "-map", "1:a?", "-c:v", "copy", "-c:a", "aac", "-shortest", str(args.output)],
                check=True,
            )
        mark("DONE")
        print(f"OUTPUT {args.output}", flush=True)
        return 0
    except Exception as exc:  # noqa: BLE001
        mark("FAILED", str(exc))
        print(f"FAIL {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
