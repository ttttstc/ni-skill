#!/usr/bin/env python3
"""Run CosyVoice2 narration locally or on a Colab session."""
from __future__ import annotations

import argparse
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REMOTE = HERE / "colab" / "cosyvoice_tts.py"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--text")
    ap.add_argument("--text-file", type=Path)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--session", help="Colab session name; omit with --local")
    ap.add_argument("--local", action="store_true")
    ap.add_argument("--keep", action="store_true", help="keep the Colab session after download")
    ap.add_argument("--guard-minutes", type=float, default=30.0)
    ap.add_argument("--no-guard", action="store_true")
    ap.add_argument("--repo-dir", default="CosyVoice")
    ap.add_argument("--repo-dir-remote", default="/content/CosyVoice")
    ap.add_argument("--model-dir", default="pretrained_models/CosyVoice2-0.5B")
    ap.add_argument("--prompt-wav", type=Path)
    ap.add_argument("--prompt-text", default="")
    ap.add_argument("--instruct", default="")
    ap.add_argument("--mode", choices=["zero_shot", "instruct", "cross_lingual"], default="instruct")
    ap.add_argument("--sample-seconds", type=float, default=0.0)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if not REMOTE.exists():
        print(f"FAIL 找不到 {REMOTE}", file=sys.stderr)
        return 2

    base = [
        "--mode", args.mode,
        "--prompt-text", args.prompt_text,
        "--instruct", args.instruct,
        "--sample-seconds", str(args.sample_seconds),
        "--model-dir", args.model_dir,
    ]

    if args.local:
        cmd = [sys.executable, str(REMOTE), "--output", str(args.output), "--repo-dir", args.repo_dir, *base]
        if args.prompt_wav:
            cmd += ["--prompt-wav", str(args.prompt_wav)]
        if args.text_file:
            cmd += ["--text-file", str(args.text_file)]
        elif args.text:
            cmd += ["--text", args.text]
        else:
            print("FAIL --local 需要 --text 或 --text-file", file=sys.stderr)
            return 2
        if args.dry_run:
            print(shlex.join(cmd))
            return 0
        return subprocess.run(cmd).returncode

    if not args.session:
        print("FAIL 需要 --local 或 --session", file=sys.stderr)
        return 2

    tmp_text = None
    if args.text_file:
        text_path = args.text_file
    elif args.text:
        tmp = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8")
        tmp.write(args.text)
        tmp.close()
        tmp_text = Path(tmp.name)
        text_path = tmp_text
    else:
        print("FAIL 需要 --text 或 --text-file", file=sys.stderr)
        return 2

    env = [
        "NI_TTS_TEXT_FILE=/content/narration.txt",
        "NI_TTS_OUTPUT=/content/voice.wav",
        f"NI_TTS_MODEL={args.model_dir}",
        f"NI_TTS_REPO_DIR={args.repo_dir_remote}",
        f"NI_TTS_MODE={args.mode}",
        f"NI_TTS_PROMPT_TEXT={args.prompt_text}",
        f"NI_TTS_INSTRUCT={args.instruct}",
        f"NI_TTS_SAMPLE_SECONDS={args.sample_seconds}",
    ]
    if args.prompt_wav:
        env.append("NI_TTS_PROMPT_WAV=/content/prompt.wav")

    commands = [
        ["colab", "upload", "-s", args.session, str(text_path), "/content/narration.txt"],
        ["colab", "upload", "-s", args.session, str(REMOTE), "/content/cosyvoice_tts.py"],
    ]
    if args.prompt_wav:
        commands.append(["colab", "upload", "-s", args.session, str(args.prompt_wav), "/content/prompt.wav"])
    exec_cmd = ["colab", "exec", "-s", args.session, "--timeout", "0", "-f", "/content/cosyvoice_tts.py"]
    for item in env:
        exec_cmd += ["--env", item]
    commands.append(exec_cmd)
    commands.append(["colab", "download", "-s", args.session, "/content/voice.wav", str(args.output)])

    guard = None
    try:
        if not args.keep and not args.no_guard:
            guard_cmd = [
                sys.executable, str(HERE / "colab_guard.py"),
                "--session", args.session,
                "--max-minutes", str(args.guard_minutes),
            ]
            if args.dry_run:
                print(shlex.join(guard_cmd) + " &")
            else:
                guard = subprocess.Popen(guard_cmd)

        for cmd in commands:
            if args.dry_run:
                print(shlex.join(cmd))
                continue
            p = subprocess.run(cmd)
            if p.returncode != 0:
                return p.returncode
    finally:
        if guard is not None:
            guard.terminate()
            try:
                guard.wait(timeout=10)
            except subprocess.TimeoutExpired:
                guard.kill()
        if not args.keep and not args.dry_run:
            subprocess.run(["colab", "stop", "-s", args.session])
        if tmp_text:
            tmp_text.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
