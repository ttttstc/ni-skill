#!/usr/bin/env python3
"""Generate instrumental BGM with ACE-Step (Apache-2.0)."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--prompt", required=True, help="style tags, e.g. 'cinematic ambient, slow piano, no vocals'")
    ap.add_argument("--lyrics", default="", help="leave empty for instrumental")
    ap.add_argument("--duration", type=float, default=30.0)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--checkpoint", default="")
    ap.add_argument("--bf16", action="store_true", default=True)
    ap.add_argument("--cpu-offload", action="store_true")
    ap.add_argument("--infer-step", type=int, default=60)
    ap.add_argument("--guidance-scale", type=float, default=15.0)
    ap.add_argument("--seed", type=int, default=1)
    args = ap.parse_args()

    try:
        from acestep.pipeline_ace_step import ACEStepPipeline
    except Exception as exc:  # noqa: BLE001
        print("FAIL 无法导入 ACE-Step。先执行：", file=sys.stderr)
        print("  git clone https://github.com/ace-step/ACE-Step.git && cd ACE-Step", file=sys.stderr)
        print("  pip install -r requirements.txt && pip install -e .", file=sys.stderr)
        print(f"DETAIL {exc}", file=sys.stderr)
        return 2

    args.output.parent.mkdir(parents=True, exist_ok=True)
    pipeline = ACEStepPipeline(
        checkpoint_dir=args.checkpoint,
        dtype="bfloat16" if args.bf16 else "float32",
        cpu_offload=args.cpu_offload,
    )
    pipeline(
        audio_duration=args.duration,
        prompt=args.prompt,
        lyrics=args.lyrics,
        infer_step=args.infer_step,
        guidance_scale=args.guidance_scale,
        scheduler_type="euler",
        cfg_type="apg",
        omega_scale=10.0,
        manual_seeds=str(args.seed),
        guidance_interval=0.5,
        guidance_interval_decay=0.0,
        min_guidance_scale=3.0,
        use_erg_tag=True,
        use_erg_lyric=True,
        use_erg_diffusion=True,
        oss_steps="",
        guidance_scale_text=0.0,
        guidance_scale_lyric=0.0,
        save_path=str(args.output),
    )
    print(f"OUTPUT {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
