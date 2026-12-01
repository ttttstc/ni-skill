#!/usr/bin/env python3
"""Quote Flow credits for a given duration and resolution (ask the user first)."""
from __future__ import annotations

import argparse
import json
import sys

RATES = {"360p": 1.0, "720p": 3.0}


def quote(seconds: float, resolution: str) -> float:
    return seconds * RATES[resolution]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seconds", type=float, required=True, help="total video seconds")
    ap.add_argument("--resolution", choices=sorted(RATES))
    ap.add_argument("--compare", action="store_true", help="show 360p and 720p side by side")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    if not args.compare and not args.resolution:
        print("FAIL 需要 --resolution 或 --compare", file=sys.stderr)
        return 2

    if args.compare:
        report = {res: round(quote(args.seconds, res), 1) for res in RATES}
        if args.json:
            print(json.dumps({"seconds": args.seconds, "credits": report}, ensure_ascii=False, indent=2))
        else:
            print(f"{args.seconds:g}s Flow 预估：")
            for res, credits in report.items():
                print(f"- {res}: {credits:g} credits")
            print("问用户选 360p 还是 720p；不要默认。")
        return 0

    credits = round(quote(args.seconds, args.resolution), 1)
    if args.json:
        print(json.dumps({"seconds": args.seconds, "resolution": args.resolution, "credits": credits}, ensure_ascii=False))
    else:
        print(f"{args.resolution} {args.seconds:g}s ≈ {credits:g} credits")
    return 0


if __name__ == "__main__":
    sys.exit(main())
