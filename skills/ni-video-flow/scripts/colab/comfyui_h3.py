#!/usr/bin/env python3
"""Submit a ComfyUI workflow (with placeholder tokens) and download its video."""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

TOKENS = {
    "__PROMPT__": "prompt",
    "__IMAGE__": "image",
    "__END_IMAGE__": "end_image",
    "__VIDEO__": "video",
    "__DURATION__": "duration",
}


def replace(node, values: dict):
    if isinstance(node, dict):
        return {k: replace(v, values) for k, v in node.items()}
    if isinstance(node, list):
        return [replace(v, values) for v in node]
    if isinstance(node, str):
        for token, key in TOKENS.items():
            if token in node and values.get(key) is not None:
                node = node.replace(token, str(values[key]))
        return node
    return node


def post_json(url: str, payload: dict) -> dict:
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def get_json(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--workflow", required=True, type=Path, help="ComfyUI workflow JSON with __PROMPT__/__IMAGE__ tokens")
    ap.add_argument("--prompt", default="")
    ap.add_argument("--image", type=Path)
    ap.add_argument("--end-image", type=Path)
    ap.add_argument("--video", type=Path, help="source video for v2v workflows")
    ap.add_argument("--duration", type=float)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--server", default="http://127.0.0.1:8188")
    ap.add_argument("--timeout", type=int, default=3600)
    ap.add_argument("--poll", type=int, default=10)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    workflow = json.loads(args.workflow.read_text(encoding="utf-8"))
    values = {
        "prompt": args.prompt,
        "image": args.image.name if args.image else None,
        "end_image": args.end_image.name if args.end_image else None,
        "video": args.video.name if args.video else None,
        "duration": args.duration,
    }
    patched = replace(workflow, values)
    text = json.dumps(patched, ensure_ascii=False)
    remaining = [t for t in TOKENS if t in text]
    if remaining:
        print(f"FAIL 工作流里仍有未替换的占位符: {remaining}", file=sys.stderr)
        return 2
    if args.dry_run:
        print(text[:4000])
        return 0

    client_id = str(uuid.uuid4())
    try:
        queued = post_json(f"{args.server}/prompt", {"prompt": patched, "client_id": client_id})
    except Exception as exc:  # noqa: BLE001
        print(f"FAIL 无法连接 ComfyUI: {exc}", file=sys.stderr)
        return 2
    prompt_id = queued.get("prompt_id")
    if not prompt_id:
        print(f"FAIL 提交失败: {queued}", file=sys.stderr)
        return 1
    print(f"prompt_id={prompt_id}", flush=True)

    deadline = time.time() + args.timeout
    while time.time() < deadline:
        history = get_json(f"{args.server}/history/{prompt_id}")
        entry = history.get(prompt_id)
        if entry and entry.get("status", {}).get("completed"):
            outputs = entry.get("outputs", {})
            for node in outputs.values():
                for key in ("gifs", "videos", "images"):
                    for item in node.get(key, []):
                        filename = item.get("filename", "")
                        if filename.endswith((".mp4", ".webm")):
                            query = urllib.parse.urlencode({
                                "filename": filename,
                                "subfolder": item.get("subfolder", ""),
                                "type": item.get("type", "output"),
                            })
                            data = urllib.request.urlopen(f"{args.server}/view?{query}", timeout=300).read()
                            args.output.parent.mkdir(parents=True, exist_ok=True)
                            args.output.write_bytes(data)
                            print(f"OUTPUT {args.output}", flush=True)
                            return 0
            print("FAIL 完成但没找到视频输出", file=sys.stderr)
            return 1
        time.sleep(args.poll)
    print("FAIL 超时", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
