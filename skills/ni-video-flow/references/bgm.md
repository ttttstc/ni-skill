# 配乐与音效

## 默认：ACE-Step

- 许可证：Apache-2.0，可商用。
- 能力：纯器乐风格、19 种语言、时长控制、Extend/Repainting；优化后 8GB 显存。
- 速度：A100 生成 1 分钟约 2–5 秒；L4 也够快。
- 部署：见 `references/colab-recipes.md`。

### 提示词

```text
cinematic ambient, slow synth pulse, night city, no drums, no vocals, 30 seconds
```

- 写风格、乐器、情绪、节奏、时长；
- 纯 BGM 明确写 `no vocals`；
- 需要鼓点写 `subtle percussion`；不要写“史诗感”这类空词。

### 时长

- 目标时长 + 2 秒余量，剪辑时裁。
- 需要循环时用 `Extend` 或后期交叉淡化。

## 备选

| 模型 | 许可证 | 适用 |
|---|---|---|
| Stable Audio Open | Stability Community License；年收入 < $1M 可商用 | 音效、环境音、实地录音；最长 47s，44.1kHz 立体声 |
| MMAudio | MIT | 视频转音效（Foley），给无声片段补脚步/风声/城市底噪 |
| DiffRhythm | Apache-2.0 | 整曲生成，快速；适合有唱段的片子 |
| MusicGen | CC-BY-NC 4.0 | **非商用**，商用项目不用 |
| HunyuanVideo-Foley | Tencent 自定义许可 | 视频 Foley；用前查条款 |

## 混音

### 轨道

- 旁白：-16 LUFS 左右；
- BGM：比旁白低 12–18 dB，用 sidechain ducking；
- 环境音：比 BGM 低 6–10 dB；
- H3 原生音频：保留为底噪，或替换为 TTS+BGM。

### ffmpeg 思路

```bash
ffmpeg -i video.mp4 -i voice.wav -i bgm.wav \
  -filter_complex "\
[1:a]highpass=f=80,volume=1.0[v];\
[2:a]volume=0.25[b];\
[b][v]sidechaincompress=threshold=0.05:ratio=8:attack=20:release=400[bd];\
[v][bd]amix=inputs=2:duration=first:dropout_transition=2[a]" \
  -map 0:v -map "[a]" -c:v copy -c:a aac -b:a 192k out.mp4
```

`scripts/mix_audio.py` 封装了常用参数；先 `--dry-run` 看命令。

## 检查

- [ ] 旁白清晰，不被 BGM 盖住；
- [ ] 无爆音/削波；
- [ ] 片头/片尾有淡入淡出；
- [ ] 循环 BGM 接缝听不出来；
- [ ] 版权/许可已记录。
