#!/usr/bin/env python3
"""Single attempt for one authorized GPU class. The caller handles rotation.

No automatic switching and no automatic T4. `--recommend` prints task-specific
options; `--gpu` acquires exactly the chosen class and verifies VRAM.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROBE = HERE / "colab" / "probe_gpu.py"

RECOMMENDATIONS = {
    "h3": [
        "A100 80GB -> H3 768p（首选，显存够）",
        "L4 24GB（22.5GB 可用）-> H3 544p（备选）",
        "L4 16GB 不可用；T4 15GB 不用于 H3",
    ],
    "smoke": [
        "T4 15GB -> Blender / ffmpeg / 小 probe 冒烟（最便宜）",
        "L4 24GB -> 更快，适合稍大的冒烟",
        "A100 80GB -> 不建议，浪费 CU",
    ],
    "upscale": [
        "L4 24GB -> 推荐（2.33 CU/hr）",
        "A100 80GB -> 备选，贵（10.99 CU/hr）",
        "T4 15GB -> 只适合小片段试跑，慢",
    ],
    "blender": [
        "L4 24GB -> 推荐（有 RT Core）",
        "T4 15GB -> 冒烟 / 低成本单帧",
        "A100 80GB -> 不划算",
    ],
    "general": [
        "A100 80GB -> 大显存任务",
        "L4 24GB -> 通用生产",
        "T4 15GB -> 冒烟 / 低成本",
    ],
}


def last_line(text: str) -> str:
    lines = [line for line in text.splitlines() if line.strip()]
    return lines[-1] if lines else ""


def try_new(session: str, gpu: str, timeout: int) -> tuple[bool, str]:
    cmd = ["colab", "new", "-s", session, "--gpu", gpu]
    env = os.environ.copy()
    env.setdefault("COLAB_CLI_RETRY_BACKOFF", "1")
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env)
        return p.returncode == 0, last_line((p.stdout or "") + (p.stderr or ""))
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)


def probe_vram(session: str) -> tuple[float | None, str]:
    try:
        p = subprocess.run(
            ["colab", "exec", "-s", session, "--timeout", "60", "-f", str(PROBE)],
            capture_output=True, text=True, timeout=120,
        )
        text = (p.stdout or "") + (p.stderr or "")
        if p.returncode != 0:
            return None, text.strip()
        m = re.search(r"(\d+)\s*MiB", text)
        return (int(m.group(1)) / 1024.0 if m else None), text.strip()
    except Exception as exc:  # noqa: BLE001
        return None, str(exc)


def stop(session: str) -> None:
    subprocess.run(["colab", "stop", "-s", session], capture_output=True, text=True)


def print_recommendations(task: str) -> None:
    print(f"RECOMMEND task={task}")
    for line in RECOMMENDATIONS[task]:
        print(f"- {line}")
    print("NEED_USER_CHOICE 按已授权的机型范围指定 --gpu，授权不明时先确认。")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--session")
    ap.add_argument("--task", choices=sorted(RECOMMENDATIONS), default="general")
    ap.add_argument("--gpu", choices=["A100", "L4", "T4"])
    ap.add_argument("--recommend", action="store_true")
    ap.add_argument("--min-a100-gb", type=float, default=70.0)
    ap.add_argument("--min-l4-gb", type=float, default=20.0)
    ap.add_argument("--timeout", type=int, default=300)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if args.recommend or not args.gpu:
        print_recommendations(args.task)
        return 0 if args.recommend else 2

    if not args.session:
        print("FAIL 需要 --session", file=sys.stderr)
        return 2
    if args.gpu == "T4" and args.task == "h3":
        print("REJECT T4: not usable for H3 (15GB too small; use A100 or L4 24GB)", file=sys.stderr)
        return 2

    if args.dry_run:
        print(f"colab new -s {args.session} --gpu {args.gpu}")
        if args.gpu == "A100":
            print(f"verify A100: nvidia-smi memory >= {args.min_a100_gb:.0f} GB")
        elif args.gpu == "L4":
            print(f"verify L4: nvidia-smi memory >= {args.min_l4_gb:.0f} GB; 16 GB -> reject")
        else:
            print("verify T4: smoke only; no H3")
        return 0

    if shutil.which("colab") is None:
        print("FAIL colab CLI not found", file=sys.stderr)
        return 2

    ok, detail = try_new(args.session, args.gpu, args.timeout)
    if not ok:
        print(f"UNAVAILABLE {args.gpu}: {detail}", file=sys.stderr)
        print("NEED_USER_DECISION 先查会话，只有确认缺卡且未分配时才按授权范围轮换。", file=sys.stderr)
        return 2

    vram, output = probe_vram(args.session)
    if vram is None:
        stop(args.session)
        print(f"UNVERIFIED {args.gpu}: probe failed: {last_line(output)}", file=sys.stderr)
        return 2

    if args.gpu == "A100":
        if vram >= args.min_a100_gb:
            print(f"ACQUIRED A100 vram={vram:.1f}GB profile=h3-768p session={args.session}")
            return 0
        stop(args.session)
        print(f"UNUSABLE A100 vram={vram:.1f}GB (need >= {args.min_a100_gb:.0f}GB)", file=sys.stderr)
        return 2

    if args.gpu == "L4":
        if vram >= args.min_l4_gb:
            print(f"ACQUIRED L4 vram={vram:.1f}GB profile=h3-544p session={args.session}")
            return 0
        stop(args.session)
        print(
            f"UNUSABLE L4 vram={vram:.1f}GB (need >= {args.min_l4_gb:.0f}GB); "
            "16GB 不算可用机器。问用户是否重抢或换 A100。",
            file=sys.stderr,
        )
        return 2

    print(f"ACQUIRED T4 vram={vram:.1f}GB profile=t4-smoke session={args.session}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
