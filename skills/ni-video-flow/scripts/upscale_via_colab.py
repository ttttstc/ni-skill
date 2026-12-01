#!/usr/bin/env python3
"""Upscale a video on a Colab L4 session, with background job and polling."""
from __future__ import annotations

import argparse
import shlex
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = {
    "flashvsr": HERE / "colab" / "flashvsr_upscale.py",
    "realesrgan": HERE / "colab" / "realesrgan_upscale.py",
}

START = """import subprocess, sys
args = {args!r}
subprocess.Popen(
    [sys.executable, "/content/upscale.py", *args],
    stdout=open("/content/upscale.log", "w"),
    stderr=subprocess.STDOUT,
    start_new_session=True,
)
print("STARTED")
"""

STATUS = """from pathlib import Path
if Path("/content/DONE").exists():
    print("DONE")
elif Path("/content/FAILED").exists():
    print("FAILED")
else:
    print("RUNNING")
"""

LOG = """from pathlib import Path
p = Path("/content/upscale.log")
print(p.read_text(errors="replace")[-4000:] if p.exists() else "no log")
"""


def run(cmd: list[str], dry_run: bool) -> int:
    if dry_run:
        print(shlex.join(cmd))
        return 0
    return subprocess.run(cmd).returncode


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", required=True, type=Path)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--method", choices=sorted(SCRIPTS), default="flashvsr")
    ap.add_argument("--session", default="ni-upscale")
    ap.add_argument("--gpu", choices=["A100", "L4", "T4"])
    ap.add_argument("--height", type=int, default=1152)
    ap.add_argument("--width", type=int, default=2048)
    ap.add_argument("--mode", default="turbo")
    ap.add_argument("--timeout", type=int, default=3600)
    ap.add_argument("--poll", type=int, default=30)
    ap.add_argument("--guard-minutes", type=float, default=120.0)
    ap.add_argument("--no-guard", action="store_true")
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    remote = SCRIPTS[args.method]
    if not remote.exists():
        print(f"FAIL 找不到 {remote}", file=sys.stderr)
        return 2
    if not args.input.exists():
        print(f"FAIL 找不到 {args.input}", file=sys.stderr)
        return 2

    ups_args = ["--input", "/content/input.mp4", "--output", "/content/output.mp4"]
    if args.method == "flashvsr":
        ups_args += ["--mode", args.mode, "--height", str(args.height), "--width", str(args.width)]
    else:
        ups_args += ["--scale", "4"]

    with tempfile.TemporaryDirectory(prefix="ni-colab-") as tmp:
        tmp_path = Path(tmp)
        start = tmp_path / "remote_start.py"
        status = tmp_path / "remote_status.py"
        log = tmp_path / "remote_log.py"
        start.write_text(START.format(args=ups_args), encoding="utf-8")
        status.write_text(STATUS, encoding="utf-8")
        log.write_text(LOG, encoding="utf-8")

        session = args.session
        heartbeat = tmp_path / "heartbeat"
        guard = None
        commands = [
            ["colab", "upload", "-s", session, str(args.input), "/content/input.mp4"],
            ["colab", "upload", "-s", session, str(remote), "/content/upscale.py"],
            ["colab", "upload", "-s", session, str(start), "/content/remote_start.py"],
            ["colab", "upload", "-s", session, str(status), "/content/remote_status.py"],
            ["colab", "upload", "-s", session, str(log), "/content/remote_log.py"],
            ["colab", "exec", "-s", session, "--timeout", "0", "-f", "/content/remote_start.py"],
        ]
        try:
            if not args.gpu:
                subprocess.run([
                    sys.executable, str(HERE / "acquire_gpu.py"),
                    "--task", "upscale", "--recommend",
                ])
                print("NEED_USER_CHOICE 先问用户抢哪类机器，再用 --gpu A100|L4|T4 重跑。", file=sys.stderr)
                return 2

            acquire = [
                sys.executable, str(HERE / "acquire_gpu.py"),
                "--session", session, "--task", "upscale", "--gpu", args.gpu,
            ]
            if args.dry_run:
                acquire.append("--dry-run")
            rc = run(acquire, False)
            if rc != 0:
                return rc

            if not args.keep and not args.no_guard:
                guard_cmd = [
                    sys.executable, str(HERE / "colab_guard.py"),
                    "--session", session,
                    "--max-minutes", str(args.guard_minutes),
                    "--heartbeat", str(heartbeat),
                    "--stale-minutes", "10",
                ]
                if args.dry_run:
                    print(shlex.join(guard_cmd) + " &")
                else:
                    guard = subprocess.Popen(guard_cmd)

            for cmd in commands:
                heartbeat.touch()
                rc = run(cmd, args.dry_run)
                if rc != 0:
                    return rc
            if args.dry_run:
                print(shlex.join(["colab", "poll", "/content/remote_status.py", f"timeout={args.timeout}s"]))
                print(shlex.join(["colab", "download", "-s", session, "/content/output.mp4", str(args.output)]))
                return 0

            deadline = time.time() + args.timeout
            while time.time() < deadline:
                heartbeat.touch()
                p = subprocess.run(
                    ["colab", "exec", "-s", session, "--timeout", "45", "-f", "/content/remote_status.py"],
                    capture_output=True, text=True,
                )
                state = (p.stdout or "") + (p.stderr or "")
                if "DONE" in state:
                    break
                if "FAILED" in state:
                    p = subprocess.run(
                        ["colab", "exec", "-s", session, "--timeout", "30", "-f", "/content/remote_log.py"],
                        capture_output=True, text=True,
                    )
                    print((p.stdout or "")[-4000:], file=sys.stderr)
                    return 1
                time.sleep(args.poll)
            else:
                print("FAIL 超时", file=sys.stderr)
                return 1

            args.output.parent.mkdir(parents=True, exist_ok=True)
            rc = run(["colab", "download", "-s", session, "/content/output.mp4", str(args.output)], False)
            return rc
        finally:
            if guard is not None:
                guard.terminate()
                try:
                    guard.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    guard.kill()
            if not args.keep:
                subprocess.run(["colab", "stop", "-s", session])


if __name__ == "__main__":
    sys.exit(main())
