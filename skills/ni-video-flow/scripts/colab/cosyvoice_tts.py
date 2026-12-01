#!/usr/bin/env python3
"""Generate a 5s voice sample or a full narration with CosyVoice2."""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

SENTENCE = re.compile(r"(?<=[。！？!?；;])\s*")


def split_text(text: str, max_chars: int = 60) -> list[str]:
    parts = [p.strip() for p in SENTENCE.split(text) if p.strip()]
    chunks: list[str] = []
    for part in parts:
        while len(part) > max_chars:
            chunks.append(part[:max_chars])
            part = part[max_chars:]
        if part:
            chunks.append(part)
    return chunks or [text]


def env_or(value, key: str):
    return value if value is not None else os.environ.get(key)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--text")
    ap.add_argument("--text-file", type=Path)
    ap.add_argument("--output", type=Path)
    ap.add_argument("--repo-dir", type=Path, default=Path("CosyVoice"))
    ap.add_argument("--model-dir", default="pretrained_models/CosyVoice2-0.5B")
    ap.add_argument("--prompt-wav", type=Path)
    ap.add_argument("--prompt-text", default="")
    ap.add_argument("--instruct", default="")
    ap.add_argument("--mode", choices=["zero_shot", "instruct", "cross_lingual"], default="instruct")
    ap.add_argument("--sample-seconds", type=float, default=0.0, help=">0 只生成样音")
    args = ap.parse_args()

    args.repo_dir = Path(os.environ.get("NI_TTS_REPO_DIR", args.repo_dir))
    args.model_dir = os.environ.get("NI_TTS_MODEL", args.model_dir)
    args.mode = os.environ.get("NI_TTS_MODE", args.mode)
    args.prompt_text = os.environ.get("NI_TTS_PROMPT_TEXT", args.prompt_text)
    args.instruct = os.environ.get("NI_TTS_INSTRUCT", args.instruct)
    args.sample_seconds = float(os.environ.get("NI_TTS_SAMPLE_SECONDS", args.sample_seconds))
    output = args.output or (Path(os.environ["NI_TTS_OUTPUT"]) if os.environ.get("NI_TTS_OUTPUT") else None)
    if output is None:
        print("FAIL 需要 --output 或 NI_TTS_OUTPUT", file=sys.stderr)
        return 2

    text = env_or(args.text, "NI_TTS_TEXT") or ""
    text_file = args.text_file or (Path(os.environ["NI_TTS_TEXT_FILE"]) if os.environ.get("NI_TTS_TEXT_FILE") else None)
    if text_file:
        text = text_file.read_text(encoding="utf-8").strip()
    if not text:
        print("FAIL 需要 --text 或 --text-file", file=sys.stderr)
        return 2
    if args.sample_seconds > 0:
        text = text[: max(10, int(args.sample_seconds * 5))]

    repo = args.repo_dir.resolve()
    sys.path.insert(0, str(repo / "third_party" / "Matcha-TTS"))
    sys.path.insert(0, str(repo))
    try:
        import torch
        import torchaudio
        from cosyvoice.cli.cosyvoice import AutoModel
    except Exception as exc:  # noqa: BLE001
        print("FAIL 无法导入 CosyVoice/torchaudio。先在 Colab 或本地安装 CosyVoice 与依赖。", file=sys.stderr)
        print(f"DETAIL {exc}", file=sys.stderr)
        return 2

    prompt_wav = args.prompt_wav or (Path(os.environ["NI_TTS_PROMPT_WAV"]) if os.environ.get("NI_TTS_PROMPT_WAV") else None)
    if args.mode in {"zero_shot", "instruct", "cross_lingual"} and not prompt_wav:
        print("FAIL 需要 --prompt-wav（3–10 秒干净人声参考）", file=sys.stderr)
        return 2

    cosyvoice = AutoModel(model_dir=str(args.model_dir))
    chunks = split_text(text)
    pieces: list[torch.Tensor] = []
    for chunk in chunks:
        if args.mode == "zero_shot":
            gen = cosyvoice.inference_zero_shot(chunk, args.prompt_text, str(prompt_wav))
        elif args.mode == "cross_lingual":
            gen = cosyvoice.inference_cross_lingual(chunk, str(prompt_wav))
        else:
            gen = cosyvoice.inference_instruct2(chunk, args.instruct or "用自然的语气说<|endofprompt|>", str(prompt_wav))
        for _, item in enumerate(gen):
            pieces.append(item["tts_speech"])

    audio = torch.cat(pieces, dim=-1) if len(pieces) > 1 else pieces[0]
    output.parent.mkdir(parents=True, exist_ok=True)
    torchaudio.save(str(output), audio, cosyvoice.sample_rate)
    print(f"OUTPUT {output} chunks={len(pieces)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
