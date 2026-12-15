from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
COLAB = SCRIPTS / "colab"
TEMPLATES = ROOT / "references" / "templates"


def run(args: list[str], timeout: int = 120) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True, timeout=timeout)


class ContractTest(unittest.TestCase):
    def test_frontmatter(self) -> None:
        text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\n"))
        front = text.split("---", 2)[1]
        data = yaml.safe_load(front)
        self.assertEqual(data["name"], "ni-video-flow")
        self.assertTrue(data["description"].strip())

    def test_required_sections(self) -> None:
        text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        for heading in ["入口与内部路由", "导演规划", "不可变要求", "结构化契约与独立评审", "分镜脚本", "工作流（D0 + 五段）", "文件"]:
            self.assertIn(heading, text)

    def test_templates(self) -> None:
        files = sorted(TEMPLATES.glob("*.yaml"))
        self.assertEqual(len(files), 8, files)
        for path in files:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
            for key in ["project", "mode", "storyboard", "director_brief", "aspect", "duration"]:
                self.assertIn(key, data, f"{path.name} missing {key}")
            if data["mode"] == "audio-post":
                continue
            if data["mode"] == "hyperframes":
                scenes = data.get("scenes") or []
                self.assertTrue(scenes, f"{path.name} has no scenes")
                self.assertLessEqual(
                    abs(sum(float(s["duration"]) for s in scenes) - float(data["duration"])), 1.0, path.name
                )
                continue
            shots = data.get("shots") or []
            self.assertTrue(shots, f"{path.name} has no shots")
            shot_sum = sum(float(s["duration"]) for s in shots)
            crossfade = float((data.get("post") or {}).get("crossfade") or 0)
            effective = shot_sum - crossfade * max(0, len(shots) - 1)
            self.assertLessEqual(abs(effective - float(data["duration"])), 1.0, path.name)
            for shot in shots:
                self.assertGreater(len((shot.get("prompt") or "").strip()), 40, f"{path.name} {shot.get('id')}")
                if data["mode"] != "v2v":
                    self.assertTrue(shot.get("start_frame"), f"{path.name} {shot.get('id')}")
                else:
                    self.assertTrue(shot.get("source_video"), f"{path.name} {shot.get('id')}")

    def test_fpv_sequence(self) -> None:
        data = yaml.safe_load((TEMPLATES / "fpv-15s.yaml").read_text(encoding="utf-8"))
        shots = data["shots"]
        self.assertEqual(len({s["prompt"] for s in shots}), 3)
        for previous, current in zip(shots, shots[1:]):
            self.assertEqual(previous["end_frame"], current["start_frame"])
        example = json.loads((TEMPLATES / "shot-plan.example.json").read_text(encoding="utf-8"))
        for key in ("id", "start_frame", "end_frame", "prompt"):
            self.assertEqual([s[key].strip() for s in shots], [s[key] for s in example["shots"]])
        with tempfile.TemporaryDirectory() as tmp:
            board = Path(tmp) / "storyboard.md"
            text = (TEMPLATES.parent / "storyboard.md").read_text(encoding="utf-8")
            board.write_text(text.split("````markdown")[1].split("````")[0], encoding="utf-8")
            result = run([SCRIPTS / "check_storyboard.py", "--storyboard", board,
                          "--project", TEMPLATES / "fpv-15s.yaml"])
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertNotIn("不完全一致", result.stdout)
        prompt = data["shots"][0]["prompt"]
        self.assertIn("Transform this 3D FPV drone previsualization", prompt)
        self.assertIn("Keep the exact fast FPV banked-roll camera motion", prompt)
        self.assertIn("only replace the look with", prompt)
        self.assertIn("no text, no watermark", prompt)

    def test_aerial_craft_doc(self) -> None:
        doc = ROOT / "references" / "aerial-fpv-craft.md"
        self.assertTrue(doc.exists(), "missing references/aerial-fpv-craft.md")
        text = doc.read_text(encoding="utf-8")
        for token in ["路线 A", "路线 B", "路线 C", "minterpolate", "60fps", "Lanczos", "OptiX"]:
            self.assertIn(token, text)

    def test_keyframe_inspection_doc(self) -> None:
        doc = ROOT / "references" / "keyframe-inspection.md"
        self.assertTrue(doc.exists(), "missing references/keyframe-inspection.md")
        text = doc.read_text(encoding="utf-8")
        for token in ["分模式检视矩阵", "6 项硬检视维度", "趁热微调", "inspect_keyframes.py"]:
            self.assertIn(token, text)

    def test_scripts_help(self) -> None:
        scripts = sorted(SCRIPTS.glob("*.py")) + sorted(COLAB.glob("*.py"))
        for script in scripts:
            p = run([script, "--help"], timeout=30)
            self.assertEqual(p.returncode, 0, f"{script.name}: {p.stderr[-500:]}")


class FramesTest(unittest.TestCase):
    def test_painting_frames(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            image = tmp_path / "painting.png"
            canvas = Image.new("RGB", (640, 360), "white")
            canvas.putpixel((320, 180), (200, 40, 40))
            canvas.save(image)
            out = tmp_path / "keyframes"
            p = run([SCRIPTS / "frames_from_painting.py", image, "--out", out, "--count", "4"])
            self.assertEqual(p.returncode, 0, p.stderr)
            files = sorted(out.glob("painting_*.png"))
            self.assertEqual(len(files), 4)
            with Image.open(files[0]) as img:
                self.assertEqual(img.size, (960, 544))

    def test_previs_segments(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "shots.json"
            p = run([SCRIPTS / "keyframes_from_previs.py", "--frames", "90", "--segments", "3", "--out", out])
            self.assertEqual(p.returncode, 0, p.stderr)
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(len(data["shots"]), 3)
            self.assertEqual(data["shots"][0]["start_frame"], 1)
            self.assertEqual(data["shots"][-1]["end_frame"], 90)

    def test_keyframe_sheet(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            paths = []
            for i in range(4):
                path = tmp_path / f"{i}.png"
                Image.new("RGB", (320, 180), (20 * i, 40, 80)).save(path)
                paths.append(path)
            out = tmp_path / "sheet.png"
            p = run([SCRIPTS / "keyframe_sheet.py", *paths, "--out", out])
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertTrue(out.exists())


class AssembleTest(unittest.TestCase):
    def test_crossfade(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            clips = []
            for i, freq in enumerate([440, 660]):
                clip = tmp_path / f"clip{i}.mp4"
                subprocess.run(
                    [
                        "ffmpeg", "-y",
                        "-f", "lavfi", "-i", "testsrc=size=320x180:rate=24",
                        "-f", "lavfi", "-i", f"sine=frequency={freq}",
                        "-t", "1", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(clip),
                    ],
                    capture_output=True, check=True,
                )
                clips.append(clip)
            out = tmp_path / "out.mp4"
            p = run([
                SCRIPTS / "assemble.py", *clips, "--output", out,
                "--mode", "crossfade", "--crossfade", "0.2", "--target-duration", "1.8",
            ])
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertTrue(out.exists())

    def test_slowmo_fade_and_contact_sheet(self) -> None:
        sys.path.insert(0, str(SCRIPTS))
        from _media import FFMPEG, FFPROBE

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            clip = tmp_path / "clip.mp4"
            subprocess.run(
                [
                    FFMPEG, "-y",
                    "-f", "lavfi", "-i", "testsrc=size=160x96:rate=24",
                    "-f", "lavfi", "-i", "sine=frequency=440",
                    "-t", "1", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(clip),
                ],
                capture_output=True, check=True,
            )
            out = tmp_path / "slow.mp4"
            sheet = tmp_path / "sheet.png"
            p = run([
                SCRIPTS / "assemble.py", clip, "--output", out,
                "--mode", "concat", "--slowmo", "1:0.75",
                "--fade-in", "0.2", "--fade-out", "0.2",
                "--contact-sheet", sheet,
            ])
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            self.assertTrue(out.exists())
            self.assertTrue(sheet.exists())

            info = subprocess.run(
                [
                    FFPROBE, "-v", "error",
                    "-show_entries", "format=duration:stream=codec_type",
                    "-of", "json", str(out),
                ],
                capture_output=True, text=True, check=True,
            )
            data = json.loads(info.stdout)
            dur = float(data["format"]["duration"])
            self.assertGreaterEqual(dur, 1.08)
            self.assertLessEqual(dur, 1.58)
            self.assertTrue(any(s.get("codec_type") == "audio" for s in data.get("streams", [])))


class UpscaleDryRunTest(unittest.TestCase):
    def test_realesrgan_rife_deliver_dry_run(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            src = tmp_path / "input.mp4"
            src.write_bytes(b"placeholder")
            out = tmp_path / "master_4k.mp4"
            deliver = tmp_path / "deliver_1080p.mp4"
            p = run([
                SCRIPTS / "upscale_via_colab.py",
                "--input", src, "--output", out,
                "--method", "realesrgan", "--model", "general-x4v3",
                "--width", "3840", "--height", "2160",
                "--target-fps", "60",
                "--deliver-1080p", deliver,
                "--gpu", "L4", "--dry-run",
            ])
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            self.assertIn("rife_interpolate.py", p.stdout)
            self.assertIn("general-x4v3", p.stdout)
            self.assertIn("--deliver-1080p", p.stdout)


class InspectKeyframesTest(unittest.TestCase):
    def test_pass_and_sheet(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            s1 = tmp_path / "s1_start.png"
            s2 = tmp_path / "s1_end.png"
            Image.new("RGB", (640, 360), (90, 110, 130)).save(s1)
            Image.new("RGB", (640, 360), (105, 120, 140)).save(s2)
            sheet = tmp_path / "g1_sheet.png"
            p = run([SCRIPTS / "inspect_keyframes.py", s1, s2, "--sheet", sheet, "--json"])
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            report = json.loads(p.stdout)
            self.assertEqual(report["status"], "pass")
            self.assertEqual(len(report["pairs"]), 1)
            self.assertTrue(sheet.exists())

    def test_magenta_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            bad = tmp_path / "pink.png"
            Image.new("RGB", (320, 180), (255, 0, 255)).save(bad)
            p = run([SCRIPTS / "inspect_keyframes.py", bad, "--json"])
            self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
            report = json.loads(p.stdout)
            self.assertEqual(report["status"], "fail")
            self.assertTrue(any("洋红" in f for f in report["fails"]))

    def test_dark_strict_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            dark = tmp_path / "dark.png"
            Image.new("RGB", (320, 180), (4, 4, 4)).save(dark)
            p = run([SCRIPTS / "inspect_keyframes.py", dark, "--strict", "--json"])
            self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
            report = json.loads(p.stdout)
            self.assertEqual(report["status"], "fail")


class ColabTransferTest(unittest.TestCase):
    def test_chunked_upload_dry_run(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            big = tmp_path / "big.bin"
            big.write_bytes(b"a" * 1024)
            p = run([
                SCRIPTS / "colab_transfer.py", "upload",
                "--session", "demo", "--local", big,
                "--remote", "/content/big.bin",
                "--chunk-mb", "0.0005", "--threshold-mb", "0", "--dry-run",
            ])
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            self.assertIn("part_0000", p.stdout)
            self.assertIn("merge_chunks", p.stdout)


class QaTest(unittest.TestCase):
    def test_qa_pass(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            clip = tmp_path / "clip.mp4"
            subprocess.run(
                [
                    "ffmpeg", "-y",
                    "-f", "lavfi", "-i", "testsrc=size=320x180:rate=24",
                    "-f", "lavfi", "-i", "sine=frequency=440",
                    "-t", "1", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(clip),
                ],
                capture_output=True, check=True,
            )
            p = run([
                SCRIPTS / "qa_check.py", "--video", clip,
                "--expected-duration", "1", "--expected-fps", "24", "--require-audio",
            ])
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            self.assertIn("STATUS PASS", p.stdout)


class MixTest(unittest.TestCase):
    def test_mix(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            video = tmp_path / "video.mp4"
            subprocess.run(
                [
                    "ffmpeg", "-y",
                    "-f", "lavfi", "-i", "testsrc=size=320x180:rate=24",
                    "-f", "lavfi", "-i", "sine=frequency=440",
                    "-t", "1", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(video),
                ],
                capture_output=True, check=True,
            )
            voice = tmp_path / "voice.wav"
            bgm = tmp_path / "bgm.wav"
            for path, freq in [(voice, 300), (bgm, 200)]:
                subprocess.run(
                    ["ffmpeg", "-y", "-f", "lavfi", "-i", f"sine=frequency={freq}", "-t", "1", str(path)],
                    capture_output=True, check=True,
                )
            out = tmp_path / "mixed.mp4"
            p = run([
                SCRIPTS / "mix_audio.py",
                "--video", video, "--voice", voice, "--bgm", bgm, "--output", out,
            ])
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertTrue(out.exists())

    def test_h3_deharsh(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            video = tmp_path / "h3.mp4"
            subprocess.run(
                [
                    "ffmpeg", "-y",
                    "-f", "lavfi", "-i", "testsrc=size=320x180:rate=24",
                    "-f", "lavfi", "-i", "sine=frequency=2500",
                    "-t", "1", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(video),
                ],
                capture_output=True, check=True,
            )
            out = tmp_path / "h3_clean.mp4"
            p = run([
                SCRIPTS / "mix_audio.py",
                "--video", video, "--h3-deharsh", "--output", out,
            ])
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            self.assertTrue(out.exists())


class GuardTest(unittest.TestCase):
    def test_deadline(self) -> None:
        p = run([
            SCRIPTS / "colab_guard.py",
            "--session", "demo", "--max-minutes", "0.001",
            "--check-interval", "0.01", "--dry-run",
        ])
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("GUARD_STOP", p.stdout)

    def test_stale_heartbeat(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            heartbeat = Path(tmp) / "hb"
            heartbeat.write_text("x", encoding="utf-8")
            old = 1_600_000_000
            import os
            os.utime(heartbeat, (old, old))
            p = run([
                SCRIPTS / "colab_guard.py",
                "--session", "demo", "--max-minutes", "10",
                "--heartbeat", heartbeat, "--stale-minutes", "0.001",
                "--check-interval", "0.01", "--dry-run",
            ])
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertIn("GUARD_STOP", p.stdout)


class DirectorTest(unittest.TestCase):
    def _brief(self, tech: bool = True, placeholder: bool = False) -> str:
        rows = ""
        if tech:
            rows = "\n".join(
                f"| {name} | 推荐 | 备选 | 理由 | 0.3 CU | 风险 |"
                for name in ["生成", "3D", "配音", "配乐", "超分", "包装"]
            )
        body = f"""# 导演方案：测试

## 0. 能力探测
ready: ffmpeg, colab；blocked: flow-auth。

## 1. 题材解读
一句话。

## 2. 目标与受众
- 平台：公众号
- 时长：30 秒
- 比例：16:9

## 3. 创作方向
写实城市航拍。

## 4. 技术选型

| 环节 | 推荐 | 备选 | 为什么 | 成本 | 风险 |
|---|---|---|---|---|---|
{rows}

## 5. 镜头规划
3 段 × 10 秒。

## 6. 音频方案
CosyVoice2 + ACE-Step。

## 7. 制作流程与预算
约 2 CU。

## 8. 风险与回退
OSM 数据不足改远景。

## 9. 待确认
- [ ] 结构
"""
        if placeholder:
            body += "\n{待填}\n"
        return body

    def test_valid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "director-brief.md"
            path.write_text(self._brief(), encoding="utf-8")
            p = run([SCRIPTS / "check_director.py", "--brief", path])
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_missing_tech_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "director-brief.md"
            path.write_text(self._brief(tech=False), encoding="utf-8")
            p = run([SCRIPTS / "check_director.py", "--brief", path])
            self.assertEqual(p.returncode, 1, p.stdout)

    def test_placeholder_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "director-brief.md"
            path.write_text(self._brief(placeholder=True), encoding="utf-8")
            p = run([SCRIPTS / "check_director.py", "--brief", path])
            self.assertEqual(p.returncode, 1, p.stdout)


class AcquireTest(unittest.TestCase):
    def test_recommend(self) -> None:
        p = run([SCRIPTS / "acquire_gpu.py", "--task", "h3", "--recommend"])
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("A100", p.stdout)
        self.assertIn("L4", p.stdout)
        self.assertIn("T4", p.stdout)
        self.assertIn("NEED_USER_CHOICE", p.stdout)

    def test_no_gpu_asks(self) -> None:
        p = run([SCRIPTS / "acquire_gpu.py", "--task", "h3"])
        self.assertEqual(p.returncode, 2)
        self.assertIn("NEED_USER_CHOICE", p.stdout)

    def test_t4_h3_rejected(self) -> None:
        p = run([SCRIPTS / "acquire_gpu.py", "--task", "h3", "--gpu", "T4", "--session", "demo", "--dry-run"])
        self.assertEqual(p.returncode, 2)
        self.assertIn("not usable for H3", p.stderr)

    def test_l4_dry_run(self) -> None:
        p = run([SCRIPTS / "acquire_gpu.py", "--task", "h3", "--gpu", "L4", "--session", "demo", "--dry-run"])
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("verify L4", p.stdout)


class FlowQuoteTest(unittest.TestCase):
    def test_compare(self) -> None:
        p = run([SCRIPTS / "flow_quote.py", "--seconds", "30", "--compare", "--json"])
        self.assertEqual(p.returncode, 0, p.stderr)
        data = json.loads(p.stdout)
        self.assertEqual(data["credits"]["360p"], 30)
        self.assertEqual(data["credits"]["720p"], 90)


class RoutingTest(unittest.TestCase):
    def test_routes(self) -> None:
        for args, backend, operation, previs in [
            ("remake", "rea-video", "decompose", False),
            ("fpv --exact", "colab", "blender-render", False),
            ("turntable", "colab", "blender-render", False),
            ("city3d --draft", "flow", "first-last", True),
            ("fpv --backend h3", "h3", "first-last", True),
            ("painting", "h3", "painting", False),
            ("t2v --draft", "flow", "t2v", False),
            ("longform", "h3", "longform", False),
            ("i2v --backend flow", "flow", "i2v", False),
            ("v2v", "h3", "v2v-probe", False),
            ("upscale", "colab", "upscale", False),
            ("upscale --flow-source", "flow", "upscale", False),
            ("hyperframes", "post", "hyperframes", False),
            ("audio-post", "post", "audio-post", False),
        ]:
            with self.subTest(args=args):
                result = run([SCRIPTS / "route_video.py", *args.split()])
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout), dict(backend=backend, operation=operation, previs=previs))

    def test_remake_defers_generation_choices(self) -> None:
        result = run([SCRIPTS / "route_video.py", "remake", "--backend", "h3", "--exact"])
        self.assertEqual(result.returncode, 0, result.stderr)
        route = json.loads(result.stdout)
        self.assertEqual(route["backend"], "rea-video")
        self.assertEqual(route["operation"], "decompose")
        self.assertEqual(route["shot_constraints"], {"backend": "h3", "exact": True, "draft": False})

    def test_conflicts(self) -> None:
        for args in ("v2v --backend flow", "fpv --exact --backend h3", "upscale --backend flow",
                     "audio-post --backend h3", "t2v --backend colab"):
            with self.subTest(args=args):
                result = run([SCRIPTS / "route_video.py", *args.split()])
                self.assertEqual(result.returncode, 2)
                self.assertFalse(result.stdout)


class ContractsTest(unittest.TestCase):
    def _make(self, tmp: Path, valid: bool = True) -> None:
        (tmp / "s1.png").write_bytes(b"x")
        shot = {
            "id": "s1",
            "duration": 5,
            "start_frame": "s1.png",
            "prompt": "Transform this 3D previsualization into photoreal footage. Keep the exact camera motion and layout. No text, no watermark.",
            "must_preserve": ["layout"],
            "must_avoid": ["text"],
            "acceptance": ["stable"],
        }
        if not valid:
            del shot["acceptance"]
        plan = {"project": "t", "fps": 24, "shots": [shot]}
        (tmp / "shot-plan.json").write_text(json.dumps(plan), encoding="utf-8")
        (tmp / "asset-manifest.csv").write_text(
            "id,path,kind,source,license\n"
            "a1,s1.png,keyframe,blender,own\n",
            encoding="utf-8",
        )
        (tmp / "edit-map.csv").write_text(
            "shot_id,source,in,out,transition,duration\n"
            "s1,clips/s1.mp4,0,5,cut,5\n",
            encoding="utf-8",
        )

    def test_text_only_shot_requires_explicit_mode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._make(root)
            path = root / "shot-plan.json"
            data = json.loads(path.read_text(encoding="utf-8"))
            shot = data["shots"][0]
            del shot["start_frame"]
            board = root / "storyboard.md"
            board.write_text("### Shot 1\n```text\n" + shot["prompt"] + "\n```\n", encoding="utf-8")
            for mode, expected in (("t2v", 0), ("i2v", 1), ("v2v", 1)):
                shot["mode"] = mode
                path.write_text(json.dumps(data), encoding="utf-8")
                for cmd in ([SCRIPTS / "check_storyboard.py", "--storyboard", board, "--project", path],
                            [SCRIPTS / "check_contracts.py", "--project-dir", root]):
                    result = run(cmd)
                    self.assertEqual(result.returncode, expected, result.stdout)

    def test_valid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            self._make(tmp_path)
            p = run([SCRIPTS / "check_contracts.py", "--project-dir", tmp_path, "--check-files"])
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_invalid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            self._make(tmp_path, valid=False)
            p = run([SCRIPTS / "check_contracts.py", "--project-dir", tmp_path])
            self.assertEqual(p.returncode, 1, p.stdout)


class ProbeTest(unittest.TestCase):
    def test_fast_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = run([SCRIPTS / "capability_probe.py", "--json", "--fast", "--project-dir", tmp])
            self.assertEqual(p.returncode, 0, p.stderr)
            report = json.loads(p.stdout)
            for key in ["ready", "degraded", "blocked", "details"]:
                self.assertIn(key, report)
            self.assertIn("ffmpeg", report["ready"])


class CriticContractTest(unittest.TestCase):
    def test_critic_sections(self) -> None:
        text = (ROOT / "references" / "critic.md").read_text(encoding="utf-8")
        for heading in ["硬失败", "负向清单", "最多 2 轮", "verdict"]:
            self.assertIn(heading, text)


class StoryboardTest(unittest.TestCase):
    def _project(self, prompt: str) -> str:
        return yaml.safe_dump(
            {
                "project": "t",
                "mode": "fpv",
                "storyboard": "storyboard.md",
                "duration": 5,
                "shots": [
                    {
                        "id": "s1",
                        "duration": 5,
                        "start_frame": "s1.png",
                        "end_frame": None,
                        "prompt": prompt,
                    }
                ],
                "post": {"crossfade": 0},
                "gates": {"g0_style": "confirmed"},
            },
            allow_unicode=True,
        )

    def _storyboard(self, prompt: str) -> str:
        return f"""# 分镜脚本

## 4. 逐镜提示词

### Shot 1
- 提示词：
```text
{prompt}
```
"""

    def test_valid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            prompt = "Transform this 3D FPV drone previsualization into hyper-realistic cinema FPV footage. Keep the exact camera motion. No text, no watermark."
            (tmp_path / "storyboard.md").write_text(self._storyboard(prompt), encoding="utf-8")
            project = tmp_path / "project.yaml"
            project.write_text(self._project(prompt), encoding="utf-8")
            p = run([
                SCRIPTS / "check_storyboard.py",
                "--storyboard", tmp_path / "storyboard.md",
                "--project", project,
            ])
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_placeholder_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            prompt = "Transform this scene into {style}. Keep the exact camera motion and layout."
            (tmp_path / "storyboard.md").write_text(self._storyboard(prompt), encoding="utf-8")
            project = tmp_path / "project.yaml"
            project.write_text(self._project(prompt), encoding="utf-8")
            p = run([
                SCRIPTS / "check_storyboard.py",
                "--storyboard", tmp_path / "storyboard.md",
                "--project", project,
            ])
            self.assertEqual(p.returncode, 1, p.stdout)

    def test_v2v(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            prompt = "Restyle this video. Keep the exact camera motion, cuts and timing. No text, no watermark."
            (tmp_path / "storyboard.md").write_text(self._storyboard(prompt), encoding="utf-8")
            project = tmp_path / "project.yaml"
            project.write_text(
                yaml.safe_dump(
                    {
                        "project": "v",
                        "mode": "v2v",
                        "storyboard": "storyboard.md",
                        "duration": 5,
                        "inputs": {"source_video": "source.mp4"},
                        "shots": [
                            {
                                "id": "s1",
                                "duration": 5,
                                "source_video": "source.mp4",
                                "prompt": prompt,
                            }
                        ],
                        "post": {"crossfade": 0},
                        "gates": {"d0_director": "confirmed", "g0_style": "confirmed"},
                    },
                    allow_unicode=True,
                ),
                encoding="utf-8",
            )
            p = run([
                SCRIPTS / "check_storyboard.py",
                "--storyboard", tmp_path / "storyboard.md",
                "--project", project,
            ])
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)


class OsmTest(unittest.TestCase):
    def test_dry_run(self) -> None:
        p = run([SCRIPTS / "check_osm_coverage.py", "--bbox", "39.88,116.36,39.93,116.42", "--dry-run"])
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("out count", p.stdout)


if __name__ == "__main__":
    unittest.main()
