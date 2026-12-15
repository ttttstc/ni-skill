# 流水线：逐步命令与成本

> CU 是估算，首次跑完用 `colab usage` 前后差值校准。`upscale_via_colab.py` / `tts_narrate.py` 会自动启动 `colab_guard.py` watchdog 并在 `finally` 里 `colab stop`；自己写会话脚本时也必须加。
>
> 租机按 colab-cli.md 和已授权机型范围执行。下面的 GPU 命令在就绪的运行环境中执行，先上传脚本和输入，工作流 JSON 为外部依赖。
>
> Flow 回退：每次先让用户选 360p/720p，并跑 `python scripts/flow_quote.py --seconds <秒> --compare` 报积分；不要默认选 360p。

## T1 painting-30s

```bash
# 0 能力探测 + 契约
python scripts/capability_probe.py --json
python scripts/check_contracts.py --project-dir . --check-files

# 1 关键帧
python scripts/frames_from_painting.py painting.jpg --out keyframes --count 4 --aspect 16:9
python scripts/keyframe_sheet.py keyframes/*.png --out keyframes_sheet.png

# 2 生成（H3，ComfyUI 工作流；每段 8 秒）
python scripts/colab/comfyui_h3.py \
  --workflow h3_i2v.json \
  --image keyframes/painting_01.png \
  --prompt "Animate this classical painting ..." \
  --duration 8 --output clips/s1.mp4

# 3 组装
python scripts/assemble.py clips/s1.mp4 clips/s2.mp4 clips/s3.mp4 clips/s4.mp4 \
  --output cut.mp4 --mode crossfade --crossfade 1

# 4 超分
python scripts/upscale_via_colab.py cut.mp4 --output final_1080p.mp4 --method flashvsr --height 1152 --width 2048 --gpu L4

# 5 配音/BGM
python scripts/tts_narrate.py --text-file narration.txt --sample voice.wav --output voice.wav
python scripts/colab/ace_step_bgm.py --prompt "soft piano, museum ambience, no vocals" --duration 32 --output bgm.wav
python scripts/mix_audio.py --video final_1080p.mp4 --voice voice.wav --bgm bgm.wav --output final.mp4
```

预算：约 1–1.5 CU。回退：Flow 360p，4 段约 32 积分。

## T2 china-city-aerial-30s

```bash
# 1 数据检查
python scripts/check_osm_coverage.py --bbox "39.88,116.36,39.93,116.42" --out data_report.json

# 2 Blender 关键帧（3 段 × 10 秒）
python scripts/keyframes_from_previs.py --frames 721 --segments 3 --out shots.json
# 在 Colab 上渲染首/尾帧
python scripts/colab/blender_render.py \
  --blend city.zip --frames-from shots.json --out /content/keyframes

# 3 生成（每段首尾帧）
python scripts/colab/comfyui_h3.py --workflow h3_i2v.json \
  --image keyframes/s1_start.png --end-image keyframes/s1_end.png \
  --prompt "Transform this 3D city previsualization ..." --duration 10 --output clips/s1.mp4

# 4 组装 + 超分 + 混音
python scripts/assemble.py clips/*.mp4 --output cut.mp4 --mode firstlast --contact-sheet cut_sheet.png
python scripts/upscale_via_colab.py cut.mp4 --output final_1080p.mp4 --method flashvsr --height 1152 --width 2048 --gpu L4
python scripts/mix_audio.py --video final_1080p.mp4 --voice voice.wav --bgm bgm.wav --output final.mp4
```

**自然航拍 / 4K 60fps 高质感增强配方（路线 C，见 `references/aerial-fpv-craft.md`）**：

```bash
# 对过快镜头（如 s2）做 0.75x 光流慢放 + 0.70s 音画交叉淡化 + 头尾淡入淡出 + 自动接触表
python scripts/assemble.py clips/s1.mp4 clips/s2.mp4 clips/s3.mp4 clips/s4.mp4 \
  --output cut_720p.mp4 --mode crossfade --crossfade 0.70 \
  --slowmo 2:0.75 --fade-in 0.6 --fade-out 1.5 --contact-sheet cut_sheet.png

# 同一台 L4 上串行跑 Real-ESRGAN(general-x4v3) 4K 管道超分 + RIFE 60fps 补帧 + 1080p Lanczos 社媒版
python scripts/upscale_via_colab.py cut_720p.mp4 --output master_4k_60fps.mp4 \
  --method realesrgan --model general-x4v3 --width 3840 --height 2160 \
  --target-fps 60 --deliver-1080p deliver_1080p_60fps.mp4 --gpu L4
```

预算：约 1–2 CU。回退：OSM 数据不足改远景；H3 不稳时经确认再换 Flow。

## T3 fpv-15s：穿越机模式

先跑 `python scripts/route_video.py fpv --exact`。严格轨迹走直出，在已配置的 Colab 中先用 `python scripts/colab/blender_render.py --blend fpv.zip --frames 1 --out probe` 检查单帧。短样通过后执行 `python scripts/colab/blender_render.py --blend fpv.zip --start 1 --end 360 --out frames --resume`，按 24 fps 编码。转台同理，按转台帧数和帧率调整。

以下是允许漂移的 H3 分支。15 秒有 360 个帧间隔，预演需包含第 361 帧作为结束锚点。边界为 1、121、241、361。若换成 Flow，沿用同样的锚点，查 gflow-cli.md 的首尾帧命令并确认模型支持 5 秒。

```bash
# 1 Blender 预演：3 段 × 5 秒，渲染首/尾帧
python scripts/keyframes_from_previs.py --frames 361 --segments 3 --out shots.json
python scripts/colab/blender_render.py \
  --blend fpv.zip --frames-from shots.json --out /content/keyframes

# 2 允许段内漂移才做首尾帧生成。按 YAML 分段替换输入、提示词和输出。
python scripts/colab/comfyui_h3.py --workflow h3_i2v.json \
  --image keyframes/s1_start.png --end-image keyframes/s1_end.png \
  --prompt "Transform this 3D FPV drone previsualization into a continuous low flight above a wet avenue at blue hour. Keep the exact fast FPV banked-roll camera motion at the entrance to the right turn. Hold the street width and vanishing point, only replace the look with reflected shop lights and rain haze. Finish at the corner before the tower. 24 fps, no text, no watermark. Ambient sound: tires on wet pavement and rising wind." \
  --duration 5 --output clips/s1.mp4

# 3 组装 + 超分
python scripts/assemble.py clips/*.mp4 --output cut.mp4 --mode firstlast
python scripts/upscale_via_colab.py cut.mp4 --output final_1080p.mp4 --method flashvsr --height 1152 --width 2048 --gpu L4
```

预算：约 0.6–1 CU。限制：段内 AI 插值可能漂移；不接受就 Blender 直出。

## T4 longform-60s

```bash
# 1 镜头表 + 角色参考图（先过 inspect_keyframes.py 体检）
python scripts/inspect_keyframes.py refs/*.png keyframes/s1_start.png --sheet refs_sheet.png

# 2 逐段生成并用末帧抽帧接力下一段首帧
ffmpeg -sseof -0.1 -i clips/s1.mp4 -update 1 -frames:v 1 keyframes/s2_start.png
python scripts/inspect_keyframes.py keyframes/s2_start.png --strict

# 3 组装 + 可选 H3 音轨去刺耳 EQ + 超分 + 旁白/BGM 混音
python scripts/assemble.py clips/*.mp4 --output cut.mp4 --mode firstlast --contact-sheet cut_sheet.png
python scripts/mix_audio.py --video cut.mp4 --h3-deharsh --output cut_clean.mp4
python scripts/upscale_via_colab.py cut_clean.mp4 --output final_2k.mp4 --method flashvsr --mode turbo --height 1440 --width 2560 --gpu L4
```

预算：约 2.5–4 CU（L4 单卡约 0.28 CU/段；A100 768p 11 段长片参考《龙珠》实测约 22.5 CU + 双路 L4 2K 超分约 7.06 CU）。L4 不够 768p 时上 A100，或拆两条 30 秒。

## T5 audio-post

```bash
python scripts/tts_narrate.py --text-file narration.txt --sample voice.wav --instruct "温柔、克制" --output voice.wav
python scripts/colab/ace_step_bgm.py --prompt "cinematic ambient, slow pulse, no vocals" --duration 32 --output bgm.wav
python scripts/mix_audio.py --video input.mp4 --voice voice.wav --bgm bgm.wav --output final.mp4
```

预算：约 0.1–0.3 CU。

## T7 i2v-8s：单图动起来

```bash
# 1 首帧确认
python scripts/keyframe_sheet.py input.png --out keyframe_sheet.png

# 2 生成（H3 544p，8 秒）
python scripts/colab/comfyui_h3.py --workflow h3_i2v.json \
  --image input.png \
  --prompt "Animate this image with a subtle cinematic push-in. Keep the subject, composition and lighting consistent. No new objects, no text, no watermark. Ambient sound: natural room tone." \
  --duration 8 --output clips/s1.mp4

# 3 超分
python scripts/upscale_via_colab.py clips/s1.mp4 --output final_1080p.mp4 --method flashvsr --height 1152 --width 2048 --gpu L4

# 4 QA
python scripts/qa_check.py --video final_1080p.mp4 --expected-duration 8 --expected-fps 24
```

预算：约 0.3–1 CU。备选：Flow 360p，约 8 积分/8 秒。

## T8 v2v-restyle-15s：视频重绘（实验）

```bash
# 0 前提：ComfyUI 0.30+、H3 ref2va 权重、MiniMaxH3_Director 节点；先 probe
# 1 源视频检查
ffprobe -v error -show_entries format=duration -show_entries stream=codec_type,width,height,avg_frame_rate -of json source.mp4

# 2 源视频放到 ComfyUI input/，用 v2v 工作流生成
python scripts/colab/comfyui_h3.py --workflow minimax_h3_director_v2v.json \
  --video source.mp4 \
  --prompt "Restyle this video into hyper-realistic cinema footage. Keep the exact camera motion, cuts, timing, subject layout and motion. Replace only the look with realistic materials, lighting and atmosphere. No text, no watermark. Keep the original soundtrack." \
  --duration 15 --output clips/restyled.mp4

# 3 抽帧对比源片 + 超分
python scripts/keyframe_sheet.py --video clips/restyled.mp4 --count 8 --out restyled_sheet.png
python scripts/upscale_via_colab.py clips/restyled.mp4 --output final_1080p.mp4 --method flashvsr --height 1152 --width 2048 --gpu L4

# 4 QA
python scripts/qa_check.py --video final_1080p.mp4 --expected-duration 15 --expected-fps 24 --require-audio
```

预算：约 1–2 CU（首次部署另算）。限制与授权见 `references/v2v.md`。

## T6 Hyperframes

说明片、launch video、字幕/标题/图表、代码 diff、UGC/播客剪辑：见 `references/hyperframes.md` 和 `templates/hyperframes-explainer-60s.yaml`。

```bash
npx hyperframes init video-project
cd video-project
# 写 index.html，放素材到 assets/
npx hyperframes preview
npx hyperframes render
```

- 本地渲染免费，不需要 GPU，也不需要 Colab CU；Node 22.19+、Chrome/Chromium 和 ffmpeg。
- 生成片段也可以作为 `<video class="clip">` 放进 Hyperframes，加标题/字幕/图表后统一渲染。
- 简单硬切/交叉淡化仍用 `assemble.py`，不要为简单拼接引入 HTML。

## 通用验收

```bash
python scripts/check_contracts.py --project-dir . --check-files
python scripts/qa_check.py --video final.mp4 --expected-duration 30 --expected-fps 24 --require-audio
ffprobe -v error -show_entries format=duration,size -show_entries stream=codec_type,width,height,avg_frame_rate -of json final.mp4
python scripts/keyframe_sheet.py --video final.mp4 --out contact_sheet.png --count 8
```

- 独立 critic 按 `critic.md` 评审：无硬失败、8 项 ≥ 7；最多 2 轮。
- 分辨率、帧率、时长、音频流符合模板；
- 关键帧拼图无穿帮/水印/文字；
- CU 账单：起始 → 结束（30 分钟后复查）。
