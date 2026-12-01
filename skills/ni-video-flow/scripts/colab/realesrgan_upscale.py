#!/usr/bin/env python3
"""Real-ESRGAN video upscale on Colab with x4plus or general-x4v3 and rawvideo pipe to FFmpeg."""
from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
import types
from pathlib import Path

MODEL_SPECS = {
    "x4plus": {
        "url": "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth",
        "default_path": Path("/content/RealESRGAN_x4plus.pth"),
    },
    "general-x4v3": {
        "url": "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesr-general-x4v3.pth",
        "default_path": Path("/content/realesr-general-x4v3.pth"),
    },
}


def mark(state: str, message: str = "") -> None:
    Path(f"/content/{state}").write_text(message, encoding="utf-8")


def patch_torchvision() -> None:
    import torchvision.transforms.functional as F

    module = types.ModuleType("torchvision.transforms.functional_tensor")
    module.rgb_to_grayscale = F.rgb_to_grayscale
    sys.modules["torchvision.transforms.functional_tensor"] = module


def ensure_model(path: Path, url: str) -> Path:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        print(f"downloading {url}", flush=True)
        subprocess.run(["wget", "-q", "-O", str(path), url], check=True)
    return path


def probe_fps(video: Path) -> str:
    p = subprocess.run(
        [
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=avg_frame_rate",
            "-of", "default=noprint_wrappers=1:nokey=1", str(video),
        ],
        capture_output=True, text=True,
    )
    raw = (p.stdout or "").strip()
    if p.returncode == 0 and raw and raw != "0/0":
        return raw
    return "24"


def pick_video_encoder() -> list[str]:
    p = subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", "color=c=black:s=64x64:d=0.1:r=24",
            "-c:v", "h264_nvenc", "-f", "null", "-",
        ],
        capture_output=True, text=True,
    )
    if p.returncode == 0:
        return ["-c:v", "h264_nvenc", "-preset", "p5", "-cq", "18"]
    return ["-c:v", "libx264", "-crf", "18", "-preset", "medium"]


def build_upsampler(model_name: str, model_path: Path, tile: int):
    from realesrgan import RealESRGANer

    if model_name == "general-x4v3":
        from realesrgan.archs.srvgg_arch import SRVGGNetCompact

        arch = SRVGGNetCompact(
            num_in_ch=3, num_out_ch=3, num_feat=64, num_conv=32, upscale=4, act_type="prelu"
        )
    else:
        from basicsr.archs.rrdbnet_arch import RRDBNet

        arch = RRDBNet(num_in_ch=3, num_out_ch=3, num_feat=64, num_block=23, num_grow_ch=32, scale=4)

    return RealESRGANer(
        scale=4,
        model_path=str(model_path),
        model=arch,
        tile=tile,
        tile_pad=10,
        pre_pad=0,
        half=True,
    )


def compute_output_size(in_w: int, in_h: int, scale: int, target_w: int, target_h: int) -> tuple[int, int]:
    w = target_w if target_w > 0 else in_w * scale
    h = target_h if target_h > 0 else in_h * scale
    return (w - (w % 2), h - (h % 2))


def upscale_pipe(
    input_path: Path,
    output_path: Path,
    upsampler,
    scale: int,
    target_w: int,
    target_h: int,
    fps_expr: str,
) -> None:
    import cv2

    cap = cv2.VideoCapture(str(input_path))
    if not cap.isOpened():
        raise RuntimeError(f"无法打开输入视频: {input_path}")
    try:
        in_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        in_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        out_w, out_h = compute_output_size(in_w, in_h, scale, target_w, target_h)
        vcodec = pick_video_encoder()
        output_path.parent.mkdir(parents=True, exist_ok=True)
        cmd = [
            "ffmpeg", "-y",
            "-f", "rawvideo", "-vcodec", "rawvideo",
            "-pix_fmt", "bgr24", "-s", f"{out_w}x{out_h}", "-r", fps_expr, "-i", "-",
            "-i", str(input_path),
            "-map", "0:v", "-map", "1:a?",
            *vcodec, "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-shortest",
            str(output_path),
        ]
        print(" ".join(cmd), flush=True)
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        idx = 0
        try:
            assert proc.stdin is not None
            while True:
                ok, frame = cap.read()
                if not ok:
                    break
                idx += 1
                result, _ = upsampler.enhance(frame, outscale=scale)
                if result.shape[1] != out_w or result.shape[0] != out_h:
                    result = cv2.resize(result, (out_w, out_h), interpolation=cv2.INTER_LANCZOS4)
                proc.stdin.write(result.tobytes())
                if idx % 50 == 0:
                    print(f"upscaled {idx}", flush=True)
            proc.stdin.close()
            stderr_data = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
            rc = proc.wait()
            if rc != 0:
                raise RuntimeError(f"ffmpeg pipe failed (rc={rc}): {stderr_data[-2000:]}")
        finally:
            if proc.poll() is None:
                proc.kill()
    finally:
        cap.release()


def upscale_png_frames(
    input_path: Path,
    output_path: Path,
    upsampler,
    scale: int,
    target_w: int,
    target_h: int,
    fps_expr: str,
) -> None:
    import cv2

    with tempfile.TemporaryDirectory(prefix="ni-esrgan-") as tmp:
        frames = Path(tmp) / "in"
        out = Path(tmp) / "out"
        frames.mkdir()
        out.mkdir()
        subprocess.run(["ffmpeg", "-y", "-i", str(input_path), str(frames / "%08d.png")], check=True)
        for i, frame in enumerate(sorted(frames.glob("*.png")), 1):
            img = cv2.imread(str(frame), cv2.IMREAD_UNCHANGED)
            result, _ = upsampler.enhance(img, outscale=scale)
            if target_w > 0 and target_h > 0:
                out_w, out_h = compute_output_size(img.shape[1], img.shape[0], scale, target_w, target_h)
                if result.shape[1] != out_w or result.shape[0] != out_h:
                    result = cv2.resize(result, (out_w, out_h), interpolation=cv2.INTER_LANCZOS4)
            cv2.imwrite(str(out / frame.name), result)
            if i % 50 == 0:
                print(f"upscaled {i}", flush=True)
        silent = Path(tmp) / "silent.mp4"
        vcodec = pick_video_encoder()
        subprocess.run(
            ["ffmpeg", "-y", "-framerate", fps_expr, "-i", str(out / "%08d.png"),
             *vcodec, "-pix_fmt", "yuv420p", str(silent)],
            check=True,
        )
        output_path.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(silent), "-i", str(input_path),
             "-map", "0:v", "-map", "1:a?", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", str(output_path)],
            check=True,
        )


def export_deliver_1080p(master: Path, deliver_path: Path) -> None:
    deliver_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y", "-i", str(master),
        "-vf", "scale=1920:1080:flags=lanczos",
        "-c:v", "libx264", "-crf", "17", "-preset", "slow", "-pix_fmt", "yuv420p",
        "-c:a", "copy", str(deliver_path),
    ]
    print(" ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", required=True, type=Path)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--model", choices=sorted(MODEL_SPECS), default="x4plus")
    ap.add_argument("--scale", type=int, choices=[2, 4], default=4)
    ap.add_argument("--model-path", type=Path)
    ap.add_argument("--tile", type=int, default=0)
    ap.add_argument("--target-width", type=int, default=0, help="optional exact output width (e.g. 3840)")
    ap.add_argument("--target-height", type=int, default=0, help="optional exact output height (e.g. 2160)")
    ap.add_argument("--no-pipe", action="store_true", help="write intermediate PNG frames instead of rawvideo pipe")
    ap.add_argument("--deliver-1080p", type=Path, help="optional Lanczos 1920x1080 social-media delivery output")
    args = ap.parse_args()

    try:
        patch_torchvision()
        spec = MODEL_SPECS[args.model]
        model_path = ensure_model(args.model_path or spec["default_path"], spec["url"])
        upsampler = build_upsampler(args.model, model_path, args.tile)
        fps_expr = probe_fps(args.input)

        if args.no_pipe:
            upscale_png_frames(
                args.input, args.output, upsampler, args.scale, args.target_width, args.target_height, fps_expr
            )
        else:
            upscale_pipe(
                args.input, args.output, upsampler, args.scale, args.target_width, args.target_height, fps_expr
            )

        if args.deliver_1080p:
            export_deliver_1080p(args.output, args.deliver_1080p)

        mark("DONE")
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
