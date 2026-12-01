#!/usr/bin/env python3
"""Join video clips with optional slowmo/fades/contact-sheet, then verify with ffprobe."""
from __future__ import annotations

import argparse
import json
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

from _media import FFMPEG, FFPROBE

HERE = Path(__file__).resolve().parent


def run(cmd: list[str], dry_run: bool = False) -> subprocess.CompletedProcess[str]:
    if dry_run:
        print(shlex.join(cmd))
        return subprocess.CompletedProcess(cmd, 0, "", "")
    return subprocess.run(cmd, capture_output=True, text=True)


def probe(path: Path) -> dict:
    p = run([
        FFPROBE, "-v", "error", "-show_entries",
        "format=duration:stream=codec_type,width,height,avg_frame_rate",
        "-of", "json", str(path),
    ])
    if p.returncode != 0:
        raise RuntimeError(f"ffprobe failed for {path}: {p.stderr}")
    return json.loads(p.stdout)


def duration(path: Path) -> float:
    data = probe(path)
    return float(data.get("format", {}).get("duration", 0.0))


def has_audio(path: Path) -> bool:
    data = probe(path)
    return any(s.get("codec_type") == "audio" for s in data.get("streams", []))


def video_fps(path: Path) -> float:
    data = probe(path)
    video = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), {})
    raw = str(video.get("avg_frame_rate") or "24/1")
    if "/" in raw:
        num, den = raw.split("/", 1)
        if float(den) > 0 and float(num) > 0:
            return float(num) / float(den)
    try:
        val = float(raw)
        return val if val > 0 else 24.0
    except ValueError:
        return 24.0


def parse_slowmo_specs(specs: list[str] | None, total_clips: int) -> dict[int, float]:
    """Parse --slowmo specs ('0.75' for all clips, or '2:0.75' for 1-based clip index)."""
    mapping: dict[int, float] = {}
    if not specs:
        return mapping
    for spec in specs:
        if ":" in spec:
            idx_str, spd_str = spec.split(":", 1)
            try:
                idx = int(idx_str)
                speed = float(spd_str)
            except ValueError as exc:
                raise SystemExit(f"无效的 --slowmo 参数: {spec}") from exc
            if not 1 <= idx <= total_clips:
                raise SystemExit(f"--slowmo 镜头序号越界: {idx}（共 {total_clips} 段）")
            targets = [idx - 1]
        else:
            try:
                speed = float(spec)
            except ValueError as exc:
                raise SystemExit(f"无效的 --slowmo 速度: {spec}") from exc
            targets = list(range(total_clips))
        if not 0.1 <= speed <= 4.0:
            raise SystemExit(f"--slowmo 速度须在 0.1–4.0 之间: {speed}")
        if abs(speed - 1.0) > 1e-4:
            for t in targets:
                mapping[t] = speed
    return mapping


def atempo_chain(speed: float) -> str:
    """Build chained atempo filters within ffmpeg's [0.5, 2.0] per-filter range."""
    factors: list[float] = []
    rem = speed
    while rem < 0.5:
        factors.append(0.5)
        rem /= 0.5
    while rem > 2.0:
        factors.append(2.0)
        rem /= 2.0
    factors.append(rem)
    return ",".join(f"atempo={f:.4f}" for f in factors)


def apply_slowmo(
    clips: list[Path],
    slowmo_map: dict[int, float],
    tmp_dir: Path,
    dry_run: bool,
) -> tuple[list[Path], list[float], list[bool]]:
    out_clips: list[Path] = []
    durations: list[float] = []
    audios: list[bool] = []
    for i, clip in enumerate(clips):
        orig_dur = duration(clip)
        orig_audio = has_audio(clip)
        speed = slowmo_map.get(i)
        if speed is None:
            out_clips.append(clip)
            durations.append(orig_dur)
            audios.append(orig_audio)
            continue

        src_fps = video_fps(clip)
        pts_scale = 1.0 / speed
        vf = (
            f"setpts={pts_scale:.6f}*PTS,"
            f"minterpolate=fps={src_fps:.3f}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1"
        )
        slow_out = tmp_dir / f"slow_{i + 1:02d}.mp4"
        cmd = [FFMPEG, "-y", "-i", str(clip), "-vf", vf]
        if orig_audio:
            cmd += ["-af", atempo_chain(speed), "-c:a", "aac", "-b:a", "192k", "-shortest"]
        else:
            cmd += ["-an"]
        cmd += ["-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p", str(slow_out)]
        p = run(cmd, dry_run)
        if not dry_run and p.returncode != 0:
            raise RuntimeError(f"slowmo failed for {clip}: {p.stderr}")
        out_clips.append(slow_out)
        durations.append(orig_dur / speed if dry_run else duration(slow_out))
        audios.append(orig_audio)
    return out_clips, durations, audios


def build_fade_filters(total_dur: float, fade_in: float, fade_out: float) -> tuple[list[str], list[str]]:
    if fade_in < 0 or fade_out < 0:
        raise SystemExit("fade_in / fade_out 不能为负数")
    if fade_in + fade_out > 0 and fade_in + fade_out >= total_dur:
        raise SystemExit(f"淡入淡出总时长 ({fade_in + fade_out:.2f}s) 必须小于成片时长 ({total_dur:.2f}s)")
    v_fades: list[str] = []
    a_fades: list[str] = []
    if fade_in > 0:
        v_fades.append(f"fade=t=in:st=0:d={fade_in:.3f}")
        a_fades.append(f"afade=t=in:st=0:d={fade_in:.3f}")
    if fade_out > 0:
        st_out = max(0.0, total_dur - fade_out)
        v_fades.append(f"fade=t=out:st={st_out:.3f}:d={fade_out:.3f}")
        a_fades.append(f"afade=t=out:st={st_out:.3f}:d={fade_out:.3f}")
    return v_fades, a_fades


def concat(
    clips: list[Path],
    durations: list[float],
    audios: list[bool],
    output: Path,
    fade_in: float,
    fade_out: float,
    dry_run: bool,
) -> None:
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as fh:
        for clip in clips:
            fh.write("file '{}'\n".format(clip.resolve().as_posix().replace("'", "'\\''")))
        list_path = Path(fh.name)
    try:
        audio = all(audios)
        v_fades, a_fades = build_fade_filters(sum(durations), fade_in, fade_out)
        cmd = [FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", str(list_path)]
        if v_fades:
            cmd += ["-vf", ",".join(v_fades)]
        cmd += ["-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p"]
        if audio:
            if a_fades:
                cmd += ["-af", ",".join(a_fades)]
            cmd += ["-c:a", "aac", "-b:a", "192k"]
        else:
            cmd += ["-an"]
        cmd.append(str(output))
        p = run(cmd, dry_run)
        if not dry_run and p.returncode != 0:
            raise RuntimeError(p.stderr)
    finally:
        list_path.unlink(missing_ok=True)


def crossfade(
    clips: list[Path],
    durations: list[float],
    audios: list[bool],
    output: Path,
    fade: float,
    fade_in: float,
    fade_out: float,
    dry_run: bool,
) -> None:
    if any(d <= fade for d in durations):
        raise SystemExit(f"每个片段必须长于交叉淡化时长 {fade}s")
    audio = all(audios)

    inputs: list[str] = []
    for clip in clips:
        inputs += ["-i", str(clip)]

    filters: list[str] = []
    offset = durations[0] - fade
    last_v = "0:v"
    for i in range(1, len(clips)):
        out = f"v{i}"
        filters.append(f"[{last_v}][{i}:v]xfade=transition=fade:duration={fade}:offset={offset:.3f}[{out}]")
        last_v = out
        offset += durations[i] - fade

    total_dur = sum(durations) - fade * max(0, len(clips) - 1)
    v_fades, a_fades = build_fade_filters(total_dur, fade_in, fade_out)
    if v_fades:
        filters.append(f"[{last_v}]{','.join(v_fades)}[vout]")
        last_v = "vout"

    maps = ["-map", f"[{last_v}]"]
    if audio:
        last_a = "0:a"
        for i in range(1, len(clips)):
            out = f"a{i}"
            filters.append(f"[{last_a}][{i}:a]acrossfade=d={fade}:c1=tri:c2=tri[{out}]")
            last_a = out
        if a_fades:
            filters.append(f"[{last_a}]{','.join(a_fades)}[aout]")
            last_a = "aout"
        maps += ["-map", f"[{last_a}]"]
        acodec = ["-c:a", "aac", "-b:a", "192k"]
    else:
        acodec = ["-an"]

    cmd = [FFMPEG, "-y", *inputs, "-filter_complex", ";".join(filters), *maps,
           "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p",
           *acodec, str(output)]
    p = run(cmd, dry_run)
    if not dry_run and p.returncode != 0:
        raise RuntimeError(p.stderr)


def verify(path: Path) -> float:
    data = probe(path)
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), {})
    audio = any(s.get("codec_type") == "audio" for s in streams)
    dur = float(data.get("format", {}).get("duration", 0))
    print(
        f"OUTPUT {path} duration={dur:.2f}s "
        f"video={video.get('width')}x{video.get('height')}@{video.get('avg_frame_rate')} audio={audio}"
    )
    return dur


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("clips", nargs="+", type=Path)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--mode", choices=["concat", "firstlast", "crossfade"], default="crossfade")
    ap.add_argument("--crossfade", type=float, default=0.5)
    ap.add_argument("--slowmo", action="append", help="optical-flow slowmo speed ('0.75' for all or '2:0.75' for 1-based clip)")
    ap.add_argument("--fade-in", type=float, default=0.0, help="opening fade-in seconds (video + audio)")
    ap.add_argument("--fade-out", type=float, default=0.0, help="closing fade-out seconds (video + audio)")
    ap.add_argument("--contact-sheet", type=Path, help="optional 4x2 contact sheet output path")
    ap.add_argument("--target-duration", type=float)
    ap.add_argument("--tolerance", type=float, default=0.5)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    clips = [c for c in args.clips if c.exists()]
    if len(clips) != len(args.clips):
        missing = [str(c) for c in args.clips if not c.exists()]
        raise SystemExit(f"找不到片段: {missing}")
    if not clips:
        raise SystemExit("至少需要一个片段")

    slowmo_map = parse_slowmo_specs(args.slowmo, len(clips))
    args.output.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="ni-assemble-") as tmp:
        proc_clips, durations, audios = apply_slowmo(clips, slowmo_map, Path(tmp), args.dry_run)
        if args.mode == "crossfade" and len(proc_clips) > 1:
            crossfade(proc_clips, durations, audios, args.output, args.crossfade, args.fade_in, args.fade_out, args.dry_run)
        else:
            concat(proc_clips, durations, audios, args.output, args.fade_in, args.fade_out, args.dry_run)

    if args.contact_sheet:
        sheet_cmd = [
            sys.executable, str(HERE / "keyframe_sheet.py"),
            "--video", str(args.output), "--count", "8", "--cols", "4",
            "--out", str(args.contact_sheet),
        ]
        p = run(sheet_cmd, args.dry_run)
        if not args.dry_run and p.returncode != 0:
            raise RuntimeError(f"contact sheet failed: {p.stderr}")

    if not args.dry_run:
        actual = verify(args.output)
        if args.target_duration is not None and abs(actual - args.target_duration) > args.tolerance:
            print(
                f"FAIL target duration {args.target_duration}s, got {actual:.2f}s "
                f"(tolerance {args.tolerance}s)"
            )
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
