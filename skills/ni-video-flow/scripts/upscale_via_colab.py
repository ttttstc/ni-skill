#!/usr/bin/env python3
"""Upscale (and optionally 60fps-interpolate / 1080p-deliver) a video on a Colab GPU session."""
from __future__ import annotations

import argparse
import shlex
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from _media import FFMPEG

HERE = Path(__file__).resolve().parent
SCRIPTS = {
    "flashvsr": HERE / "colab" / "flashvsr_upscale.py",
    "realesrgan": HERE / "colab" / "realesrgan_upscale.py",
}
RIFE_SCRIPT = HERE / "colab" / "rife_interpolate.py"
TRANSFER_SCRIPT = HERE / "colab_transfer.py"

START = """from pathlib import Path
import subprocess, sys
for marker in ("/content/DONE", "/content/FAILED"):
    Path(marker).unlink(missing_ok=True)
script = {script!r}
log_file = {log_file!r}
args = {args!r}
subprocess.Popen(
    [sys.executable, script, *args],
    stdout=open(log_file, "w"),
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
for log_name in ("/content/rife.log", "/content/upscale.log"):
    p = Path(log_name)
    if p.exists():
        print(f"=== {log_name} ===")
        print(p.read_text(errors="replace")[-3000:])
"""


def run(cmd: list[str], dry_run: bool) -> int:
    if dry_run:
        print(shlex.join(cmd))
        return 0
    return subprocess.run(cmd).returncode


def poll_remote(session: str, timeout: int, poll_interval: int, heartbeat: Path) -> int:
    deadline = time.time() + timeout
    while time.time() < deadline:
        heartbeat.touch()
        p = subprocess.run(
            ["colab", "exec", "-s", session, "--timeout", "45", "-f", "/content/remote_status.py"],
            capture_output=True, text=True,
        )
        state = (p.stdout or "") + (p.stderr or "")
        if "DONE" in state:
            return 0
        if "FAILED" in state:
            p = subprocess.run(
                ["colab", "exec", "-s", session, "--timeout", "30", "-f", "/content/remote_log.py"],
                capture_output=True, text=True,
            )
            print((p.stdout or "")[-4000:], file=sys.stderr)
            return 1
        time.sleep(poll_interval)
    print("FAIL 超时", file=sys.stderr)
    return 1


def local_deliver_1080p(master: Path, deliver_path: Path, dry_run: bool) -> int:
    deliver_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        FFMPEG, "-y", "-i", str(master),
        "-vf", "scale=1920:1080:flags=lanczos",
        "-c:v", "libx264", "-crf", "17", "-preset", "slow", "-pix_fmt", "yuv420p",
        "-c:a", "copy", str(deliver_path),
    ]
    return run(cmd, dry_run)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", required=True, type=Path)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--method", choices=sorted(SCRIPTS), default="flashvsr")
    ap.add_argument("--model", choices=["x4plus", "general-x4v3"], help="Real-ESRGAN model variant")
    ap.add_argument("--session", default="ni-upscale")
    ap.add_argument("--gpu", choices=["A100", "L4", "T4"])
    ap.add_argument("--height", type=int, default=1152)
    ap.add_argument("--width", type=int, default=2048)
    ap.add_argument("--mode", default="turbo")
    ap.add_argument("--target-fps", type=float, help="optional 2nd-stage interpolation target fps (e.g. 60) via RIFE")
    ap.add_argument("--deliver-1080p", type=Path, help="optional Lanczos 1920x1080 social-media delivery output")
    ap.add_argument("--chunk-threshold-mb", type=float, default=15.0, help="auto-chunk files larger than this MB via colab_transfer.py")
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
    if args.target_fps and not RIFE_SCRIPT.exists():
        print(f"FAIL 找不到 {RIFE_SCRIPT}", file=sys.stderr)
        return 2
    if not args.input.exists():
        print(f"FAIL 找不到 {args.input}", file=sys.stderr)
        return 2

    upscale_remote_out = "/content/upscaled.mp4" if args.target_fps else "/content/output.mp4"
    ups_args = ["--input", "/content/input.mp4", "--output", upscale_remote_out]
    remote_deliver = False
    if args.method == "flashvsr":
        ups_args += ["--mode", args.mode, "--height", str(args.height), "--width", str(args.width)]
    else:
        ups_args += ["--scale", "4", "--target-width", str(args.width), "--target-height", str(args.height)]
        if args.model:
            ups_args += ["--model", args.model]
        if args.deliver_1080p and not args.target_fps:
            ups_args += ["--deliver-1080p", "/content/deliver_1080p.mp4"]
            remote_deliver = True

    rife_args: list[str] = []
    if args.target_fps:
        rife_args = [
            "--input", "/content/upscaled.mp4",
            "--output", "/content/output.mp4",
            "--target-fps", f"{args.target_fps:g}",
        ]
        if args.deliver_1080p:
            rife_args += ["--deliver-1080p", "/content/deliver_1080p.mp4"]
            remote_deliver = True

    with tempfile.TemporaryDirectory(prefix="ni-colab-") as tmp:
        tmp_path = Path(tmp)
        start = tmp_path / "remote_start.py"
        status = tmp_path / "remote_status.py"
        log = tmp_path / "remote_log.py"
        start.write_text(
            START.format(script="/content/upscale.py", log_file="/content/upscale.log", args=ups_args),
            encoding="utf-8",
        )
        status.write_text(STATUS, encoding="utf-8")
        log.write_text(LOG, encoding="utf-8")

        session = args.session
        heartbeat = tmp_path / "heartbeat"
        guard = None
        threshold_bytes = int(args.chunk_threshold_mb * 1024 * 1024)
        if args.input.stat().st_size > threshold_bytes and TRANSFER_SCRIPT.exists():
            upload_input_cmd = [
                sys.executable, str(TRANSFER_SCRIPT), "upload",
                "--session", session, "--local", str(args.input),
                "--remote", "/content/input.mp4",
                "--threshold-mb", f"{args.chunk_threshold_mb:g}",
            ]
        else:
            upload_input_cmd = ["colab", "upload", "-s", session, str(args.input), "/content/input.mp4"]

        commands = [
            upload_input_cmd,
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
                print("# remote upscale:", shlex.join([str(remote), *ups_args]))
                print(shlex.join(["colab", "poll", "/content/remote_status.py", f"timeout={args.timeout}s"]))
            else:
                rc = poll_remote(session, args.timeout, args.poll, heartbeat)
                if rc != 0:
                    return rc

            if args.target_fps:
                rife_start = tmp_path / "remote_rife_start.py"
                rife_start.write_text(
                    START.format(script="/content/rife_interpolate.py", log_file="/content/rife.log", args=rife_args),
                    encoding="utf-8",
                )
                rife_cmds = [
                    ["colab", "upload", "-s", session, str(RIFE_SCRIPT), "/content/rife_interpolate.py"],
                    ["colab", "upload", "-s", session, str(rife_start), "/content/remote_rife_start.py"],
                    ["colab", "exec", "-s", session, "--timeout", "0", "-f", "/content/remote_rife_start.py"],
                ]
                for cmd in rife_cmds:
                    heartbeat.touch()
                    rc = run(cmd, args.dry_run)
                    if rc != 0:
                        return rc
                if args.dry_run:
                    print("# remote rife:", shlex.join([str(RIFE_SCRIPT), *rife_args]))
                    print(shlex.join(["colab", "poll", "/content/remote_status.py", f"timeout={args.timeout}s"]))
                else:
                    rc = poll_remote(session, args.timeout, args.poll, heartbeat)
                    if rc != 0:
                        return rc

            if args.dry_run:
                print(shlex.join(["colab", "download", "-s", session, "/content/output.mp4", str(args.output)]))
                if remote_deliver and args.deliver_1080p:
                    print(shlex.join(["colab", "download", "-s", session, "/content/deliver_1080p.mp4", str(args.deliver_1080p)]))
                elif args.deliver_1080p:
                    local_deliver_1080p(args.output, args.deliver_1080p, True)
                return 0

            args.output.parent.mkdir(parents=True, exist_ok=True)
            if TRANSFER_SCRIPT.exists():
                dl_cmd = [
                    sys.executable, str(TRANSFER_SCRIPT), "download",
                    "--session", session, "--remote", "/content/output.mp4",
                    "--local", str(args.output), "--threshold-mb", f"{args.chunk_threshold_mb:g}",
                ]
            else:
                dl_cmd = ["colab", "download", "-s", session, "/content/output.mp4", str(args.output)]
            rc = run(dl_cmd, False)
            if rc != 0:
                return rc
            if remote_deliver and args.deliver_1080p:
                args.deliver_1080p.parent.mkdir(parents=True, exist_ok=True)
                if TRANSFER_SCRIPT.exists():
                    dl_1080 = [
                        sys.executable, str(TRANSFER_SCRIPT), "download",
                        "--session", session, "--remote", "/content/deliver_1080p.mp4",
                        "--local", str(args.deliver_1080p), "--threshold-mb", f"{args.chunk_threshold_mb:g}",
                    ]
                else:
                    dl_1080 = ["colab", "download", "-s", session, "/content/deliver_1080p.mp4", str(args.deliver_1080p)]
                rc = run(dl_1080, False)
            elif args.deliver_1080p:
                rc = local_deliver_1080p(args.output, args.deliver_1080p, False)
            return rc
        finally:
            if guard is not None:
                guard.terminate()
                try:
                    guard.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    guard.kill()
            if not args.keep and not args.dry_run:
                subprocess.run(["colab", "stop", "-s", session])


if __name__ == "__main__":
    sys.exit(main())
