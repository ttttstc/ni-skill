#!/usr/bin/env python3
"""Fallback watchdog: stop a Colab session on deadline or stale heartbeat.

Run this next to a named Colab session. The main wrapper touches the heartbeat
file while it works; if the wrapper dies or exceeds the deadline, this process
runs `colab stop -s SESSION`.
"""
from __future__ import annotations

import argparse
import signal
import subprocess
import sys
import time
from pathlib import Path


def stop(session: str, dry_run: bool) -> None:
    cmd = ["colab", "stop", "-s", session]
    if dry_run:
        print("GUARD_STOP " + " ".join(cmd), flush=True)
        return
    try:
        subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    except Exception as exc:  # noqa: BLE001
        print(f"GUARD_FAIL {exc}", flush=True)
        return
    print(f"GUARD_STOP session={session}", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--session", required=True)
    ap.add_argument("--max-minutes", type=float, default=120.0)
    ap.add_argument("--heartbeat", type=Path)
    ap.add_argument("--stale-minutes", type=float, default=10.0)
    ap.add_argument("--grace-minutes", type=float, default=5.0,
                    help="stop if the heartbeat file never appears after this long")
    ap.add_argument("--check-interval", type=float, default=30.0)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    # Parent-managed shutdown: when the wrapper terminates us after a normal
    # stop, do not issue another stop.
    def _exit(signum, frame):  # noqa: ARG001
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, _exit)
    signal.signal(signal.SIGINT, _exit)

    start = time.time()
    while True:
        now = time.time()
        if args.max_minutes > 0 and now - start >= args.max_minutes * 60:
            stop(args.session, args.dry_run)
            return 0

        if args.heartbeat:
            if args.heartbeat.exists():
                age = now - args.heartbeat.stat().st_mtime
                if args.stale_minutes > 0 and age >= args.stale_minutes * 60:
                    stop(args.session, args.dry_run)
                    return 0
            elif args.grace_minutes > 0 and now - start >= args.grace_minutes * 60:
                stop(args.session, args.dry_run)
                return 0

        time.sleep(max(0.01, args.check_interval))

    return 0


if __name__ == "__main__":
    sys.exit(main())
