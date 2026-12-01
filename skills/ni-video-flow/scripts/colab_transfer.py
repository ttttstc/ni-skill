#!/usr/bin/env python3
"""Chunked upload/download helper for google-colab-cli (>15 MB files with SHA-256 verification)."""
from __future__ import annotations

import argparse
import hashlib
import math
import shlex
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

REMOTE_MERGE = """import hashlib
from pathlib import Path
import shutil

chunk_dir = Path({chunk_dir!r})
target = Path({remote!r})
expected = {sha256!r}
target.parent.mkdir(parents=True, exist_ok=True)
h = hashlib.sha256()
with target.open("wb") as out:
    for part in sorted(chunk_dir.glob("part_*")):
        data = part.read_bytes()
        h.update(data)
        out.write(data)
actual = h.hexdigest()
shutil.rmtree(chunk_dir, ignore_errors=True)
if actual != expected:
    raise SystemExit(f"SHA256 mismatch: expected={{expected}} actual={{actual}}")
print(f"UPLOAD_OK {{target}} sha256={{actual}}", flush=True)
"""

REMOTE_PROBE = """import hashlib
from pathlib import Path

target = Path({remote!r})
if not target.exists():
    raise SystemExit(f"MISSING {{target}}")
h = hashlib.sha256()
with target.open("rb") as fh:
    while True:
        buf = fh.read(1024 * 1024)
        if not buf:
            break
        h.update(buf)
print(f"SIZE={{target.stat().st_size}} SHA256={{h.hexdigest()}}", flush=True)
"""

REMOTE_SPLIT = """from pathlib import Path

target = Path({remote!r})
chunk_dir = Path({chunk_dir!r})
chunk_size = {chunk_size!r}
chunk_dir.mkdir(parents=True, exist_ok=True)
count = 0
with target.open("rb") as fh:
    while True:
        buf = fh.read(chunk_size)
        if not buf:
            break
        (chunk_dir / f"part_{{count:04d}}").write_bytes(buf)
        count += 1
print(f"PARTS={{count}}", flush=True)
"""

REMOTE_CLEANUP = """import shutil
from pathlib import Path
shutil.rmtree(Path({chunk_dir!r}), ignore_errors=True)
print("CLEANED", flush=True)
"""


def run(cmd: list[str], dry_run: bool = False) -> subprocess.CompletedProcess[str]:
    if dry_run:
        print(shlex.join(cmd))
        return subprocess.CompletedProcess(cmd, 0, "", "")
    return subprocess.run(cmd, capture_output=True, text=True)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            buf = fh.read(1024 * 1024)
            if not buf:
                break
            h.update(buf)
    return h.hexdigest()


def upload_cmd(args: argparse.Namespace) -> int:
    if not args.local.exists():
        print(f"FAIL 找不到本地文件: {args.local}", file=sys.stderr)
        return 2
    size_bytes = args.local.stat().st_size
    threshold_bytes = int(args.threshold_mb * 1024 * 1024)
    if size_bytes <= threshold_bytes:
        p = run(["colab", "upload", "-s", args.session, str(args.local), args.remote], args.dry_run)
        if not args.dry_run and p.returncode != 0:
            print(p.stderr or p.stdout, file=sys.stderr)
        return p.returncode

    chunk_bytes = max(1, int(args.chunk_mb * 1024 * 1024))
    tag = uuid.uuid4().hex[:8]
    remote_dir = f"/content/_ni_chunks_{tag}"
    digest = sha256_file(args.local)
    num_chunks = max(1, math.ceil(max(1, size_bytes) / chunk_bytes))

    if args.dry_run:
        for i in range(num_chunks):
            print(shlex.join(["colab", "upload", "-s", args.session, f"{args.local}.part_{i:04d}", f"{remote_dir}/part_{i:04d}"]))
        print(shlex.join(["colab", "exec", "-s", args.session, "--timeout", "120", "-f", f"merge_chunks_{tag}.py"]))
        print(f"# verify sha256={digest} -> {args.remote} ({num_chunks} chunks)")
        return 0

    with tempfile.TemporaryDirectory(prefix="ni-ul-") as tmp:
        tmp_path = Path(tmp)
        with args.local.open("rb") as fh:
            for i in range(num_chunks):
                buf = fh.read(chunk_bytes)
                part = tmp_path / f"part_{i:04d}"
                part.write_bytes(buf)
                p = run(["colab", "upload", "-s", args.session, str(part), f"{remote_dir}/part_{i:04d}"])
                if p.returncode != 0:
                    print(p.stderr or p.stdout, file=sys.stderr)
                    return p.returncode
        merge_py = tmp_path / "merge_chunks.py"
        merge_py.write_text(
            REMOTE_MERGE.format(chunk_dir=remote_dir, remote=args.remote, sha256=digest),
            encoding="utf-8",
        )
        p = run(["colab", "exec", "-s", args.session, "--timeout", "180", "-f", str(merge_py)])
        print(p.stdout, end="")
        if p.returncode != 0:
            print(p.stderr, file=sys.stderr)
        return p.returncode


def download_cmd(args: argparse.Namespace) -> int:
    chunk_bytes = max(1, int(args.chunk_mb * 1024 * 1024))
    threshold_bytes = int(args.threshold_mb * 1024 * 1024)
    tag = uuid.uuid4().hex[:8]
    remote_dir = f"/content/_ni_dl_{tag}"

    if args.dry_run:
        print(shlex.join(["colab", "exec", "-s", args.session, "--timeout", "60", "-f", f"probe_{tag}.py"]))
        print(shlex.join(["colab", "download", "-s", args.session, args.remote, str(args.local)]))
        print(f"# fallback if > {args.threshold_mb:g} MB: chunk_mb={args.chunk_mb:g} into {remote_dir} + sha256 verify")
        return 0

    args.local.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="ni-dl-") as tmp:
        tmp_path = Path(tmp)
        probe_py = tmp_path / "probe.py"
        probe_py.write_text(REMOTE_PROBE.format(remote=args.remote), encoding="utf-8")
        p = run(["colab", "exec", "-s", args.session, "--timeout", "60", "-f", str(probe_py)])
        if p.returncode != 0:
            print(p.stderr or p.stdout, file=sys.stderr)
            return p.returncode

        size_bytes = 0
        remote_sha = ""
        for token in (p.stdout or "").split():
            if token.startswith("SIZE="):
                size_bytes = int(token.split("=", 1)[1])
            elif token.startswith("SHA256="):
                remote_sha = token.split("=", 1)[1].strip()

        if size_bytes <= threshold_bytes:
            dl = run(["colab", "download", "-s", args.session, args.remote, str(args.local)])
            if dl.returncode != 0:
                print(dl.stderr or dl.stdout, file=sys.stderr)
                return dl.returncode
            if remote_sha and sha256_file(args.local) != remote_sha:
                print(f"FAIL SHA-256 校验失败: {args.local}", file=sys.stderr)
                return 1
            print(f"DOWNLOAD_OK {args.local} sha256={remote_sha}")
            return 0

        split_py = tmp_path / "split.py"
        split_py.write_text(
            REMOTE_SPLIT.format(remote=args.remote, chunk_dir=remote_dir, chunk_size=chunk_bytes),
            encoding="utf-8",
        )
        sp = run(["colab", "exec", "-s", args.session, "--timeout", "180", "-f", str(split_py)])
        if sp.returncode != 0:
            print(sp.stderr or sp.stdout, file=sys.stderr)
            return sp.returncode

        parts_count = 0
        for token in (sp.stdout or "").split():
            if token.startswith("PARTS="):
                parts_count = int(token.split("=", 1)[1])
        if parts_count <= 0:
            print("FAIL 远端分片数为 0", file=sys.stderr)
            return 1

        clean_py = tmp_path / "cleanup.py"
        clean_py.write_text(REMOTE_CLEANUP.format(chunk_dir=remote_dir), encoding="utf-8")
        try:
            with args.local.open("wb") as out:
                for i in range(parts_count):
                    local_part = tmp_path / f"part_{i:04d}"
                    dp = run(["colab", "download", "-s", args.session, f"{remote_dir}/part_{i:04d}", str(local_part)])
                    if dp.returncode != 0:
                        print(dp.stderr or dp.stdout, file=sys.stderr)
                        return dp.returncode
                    out.write(local_part.read_bytes())
        finally:
            run(["colab", "exec", "-s", args.session, "--timeout", "60", "-f", str(clean_py)])

        actual_sha = sha256_file(args.local)
        if remote_sha and actual_sha != remote_sha:
            print(f"FAIL SHA-256 校验失败: expected={remote_sha} actual={actual_sha}", file=sys.stderr)
            return 1
        print(f"DOWNLOAD_OK {args.local} sha256={actual_sha} chunks={parts_count}")
        return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="action", required=True)

    ul = sub.add_parser("upload", help="upload file (chunked automatically above threshold)")
    ul.add_argument("--session", required=True)
    ul.add_argument("--local", required=True, type=Path)
    ul.add_argument("--remote", required=True)
    ul.add_argument("--chunk-mb", type=float, default=1.5)
    ul.add_argument("--threshold-mb", type=float, default=15.0)
    ul.add_argument("--dry-run", action="store_true")

    dl = sub.add_parser("download", help="download file (chunked automatically above threshold)")
    dl.add_argument("--session", required=True)
    dl.add_argument("--remote", required=True)
    dl.add_argument("--local", required=True, type=Path)
    dl.add_argument("--chunk-mb", type=float, default=4.0)
    dl.add_argument("--threshold-mb", type=float, default=15.0)
    dl.add_argument("--dry-run", action="store_true")

    args = ap.parse_args()
    if args.action == "upload":
        return upload_cmd(args)
    return download_cmd(args)


if __name__ == "__main__":
    sys.exit(main())
