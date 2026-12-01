#!/usr/bin/env python3
"""Run FlashVSR+ video super-resolution on a Colab VM."""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

REPO_URL = "https://github.com/OpenImagingLab/FlashVSR_Plus.git"


def mark(state: str, message: str = "") -> None:
    Path(f"/content/{state}").write_text(message, encoding="utf-8")


def ensure_repo(repo: Path) -> None:
    if not (repo / "inference" / "run_stream.py").exists():
        subprocess.run(["git", "clone", "--depth", "1", REPO_URL, str(repo)], check=True)
    marker = repo / ".ni_installed"
    if not marker.exists():
        subprocess.run([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"], cwd=repo, check=True)
        subprocess.run([sys.executable, "-m", "pip", "install", "-e", ".", "--no-deps"], cwd=repo, check=True)
        marker.write_text("ok", encoding="utf-8")


def check_ckpts(repo: Path, mode: str) -> None:
    need = [repo / "ckpts" / "TCDecoder.ckpt", repo / "ckpts" / mode / "dit.safetensors"]
    missing = [str(p) for p in need if not p.exists()]
    if missing:
        raise SystemExit(
            "缺少权重：" + ", ".join(missing) + "\n"
            "从 https://huggingface.co/ruchangyao/FlashVSR_plus 下载，按 README 放到 ckpts/。"
        )


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", required=True, type=Path)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--repo-dir", type=Path, default=Path("/content/FlashVSR_Plus"))
    ap.add_argument("--mode", choices=["turbo", "base", "v1"], default="turbo")
    ap.add_argument("--height", type=int, default=1152)
    ap.add_argument("--width", type=int, default=2048)
    ap.add_argument("--temporal-compression", type=int, choices=[1, 2, 4], default=4)
    ap.add_argument("--decode-every", default="auto")
    args = ap.parse_args()

    try:
        ensure_repo(args.repo_dir)
        check_ckpts(args.repo_dir, args.mode)
        cmd = [
            sys.executable, "-m", "inference.run_stream",
            "--input", str(args.input),
            "--mode", args.mode,
            "--output", str(args.output),
            "--height", str(args.height),
            "--width", str(args.width),
            "--temporal-compression", str(args.temporal_compression),
            "--decode-every", str(args.decode_every),
        ]
        print(" ".join(cmd), flush=True)
        p = subprocess.run(cmd, cwd=args.repo_dir)
        if p.returncode != 0:
            mark("FAILED", f"exit {p.returncode}")
            return p.returncode
        mark("DONE")
        print(f"OUTPUT {args.output}", flush=True)
        return 0
    except Exception as exc:  # noqa: BLE001
        mark("FAILED", str(exc))
        print(f"FAIL {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
