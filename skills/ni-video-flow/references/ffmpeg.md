# FFmpeg 配方与验收

## 30 秒交叉淡化（博文原流程）

博文是 4 段 × 8 秒 + 交叉淡化拼 30 秒。注意：4×8 秒、3 个 1 秒交叉 = **29 秒**，不是 30 秒。要精确 30 秒，用 8/8/8/9 秒（T1 模板就是这么写的），或把交叉淡化改成 0.666 秒。

`scripts/assemble.py` 已封装：

```bash
python scripts/assemble.py s1.mp4 s2.mp4 s3.mp4 s4.mp4 \
  --output cut.mp4 --mode crossfade --crossfade 1 --target-duration 30
```

底层滤镜：

```text
[0:v][1:v]xfade=transition=fade:duration=1:offset=7[v1];
[v1][2:v]xfade=transition=fade:duration=1:offset=14[v2];
[v2][3:v]xfade=transition=fade:duration=1:offset=22[v3];
[0:a][1:a]acrossfade=d=1:c1=tri:c2=tri[a1];
[a1][2:a]acrossfade=d=1:c1=tri:c2=tri[a2];
[a2][3:a]acrossfade=d=1:c1=tri:c2=tri[a3]
```

offset 公式：第 i 个转场 = 前 i 段时长之和 − (i+1) × 淡化时长。

## 硬切拼接

```bash
# 同编码参数时
ffmpeg -f concat -safe 0 -i list.txt -c copy out.mp4

# 需要统一编码
ffmpeg -f concat -safe 0 -i list.txt -c:v libx264 -crf 18 -pix_fmt yuv420p -c:a aac out.mp4
```

`assemble.py --mode firstlast` 走这条路。

## 光流补帧慢放（修正 AI 航拍偏快）

AI 生成的航拍/FPV 常有相机推进偏快问题；直接降帧率会明显卡顿，用 `minterpolate` 补中割帧并同步 `atempo` 放慢原生环境音：

```bash
# 只对第 2 段做 0.75 倍光流慢放，其余原速，然后 0.70s 交叉淡化 + 头尾淡入淡出 + 出 4x2 接触表
python scripts/assemble.py s1.mp4 s2.mp4 s3.mp4 s4.mp4 \
  --output cut.mp4 --mode crossfade --crossfade 0.70 \
  --slowmo 2:0.75 --fade-in 0.6 --fade-out 1.5 \
  --contact-sheet cut_sheet.png
```

单片段光流慢放底层滤镜（`speed=0.75`，`fps` 保持原片帧率如 `24`）：

```bash
ffmpeg -i in.mp4 \
  -vf "setpts=(1/0.75)*PTS,minterpolate=fps=24:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1" \
  -af "atempo=0.75" -c:v libx264 -crf 18 -pix_fmt yuv420p -c:a aac out_slow.mp4
```

## 头尾淡入淡出

```bash
# 开头 0.6s 淡入，末尾 1.5s 淡出（假设总长 D 秒，st_out = D - 1.5）
ffmpeg -i cut.mp4 \
  -vf "fade=t=in:st=0:d=0.6,fade=t=out:st=28.5:d=1.5" \
  -af "afade=t=in:st=0:d=0.6,afade=t=out:st=28.5:d=1.5" \
  -c:v libx264 -crf 18 -pix_fmt yuv420p -c:a aac final_faded.mp4
```

`assemble.py --fade-in 0.6 --fade-out 1.5` 会按最终时长自动计算 `st_out`。

## 4K → 1080p 60fps Lanczos 超采样交付

4K 60fps 母版适合本地存档，直接传 X/公众号容易被重压缩压糊；用 Lanczos 缩小到 1080p 60fps 既抗压又锐利：

```bash
ffmpeg -i master_4k_60fps.mp4 \
  -vf "scale=1920:1080:flags=lanczos" \
  -c:v libx264 -crf 17 -preset slow -pix_fmt yuv420p \
  -c:a copy deliver_1080p_60fps.mp4
```

## 音频混音与 ducking

```bash
ffmpeg -i video.mp4 -i voice.wav -i bgm.wav \
  -filter_complex "\
[1:a]highpass=f=80,volume=0dB,asplit=2[v1][v2];\
[2:a]volume=-14dB[b];\
[b][v1]sidechaincompress=threshold=0.05:ratio=8:attack=20:release=400[bd];\
[v2][bd]amix=inputs=2:duration=longest:dropout_transition=2,alimiter=limit=0.95[a]" \
  -map 0:v -map "[a]" -c:v copy -c:a aac -b:a 192k -shortest out.mp4
```

`mix_audio.py` 已封装；先 `--dry-run` 看命令。

## MiniMax H3 音轨去刺耳三段 EQ

MiniMax H3 原生音轨常见在 `1.8–3.5 kHz` 频段偏尖锐刺耳；`mix_audio.py --h3-deharsh` 已封装三段 EQ（可单独精修原音轨，也可和配音/BGM 混音联动）：

```bash
# 仅对 H3 原生视频去刺耳（画面无损直拷）
python scripts/mix_audio.py --video h3_raw.mp4 --h3-deharsh --output h3_clean.mp4
```

底层音频滤镜：

```text
equalizer=f=2000:t=q:w=1.5:g=-3,equalizer=f=2700:t=q:w=1.2:g=-4,equalizer=f=3400:t=q:w=1.5:g=-3
```

## 响度

```bash
ffmpeg -i in.mp4 -af ebur128=peak=true -f null -
ffmpeg -i in.mp4 -af loudnorm=I=-16:TP=-1.5:LRA=11 -c:v copy out.mp4
```

旁白目标约 -16 LUFS；BGM 比旁白低 12–18 dB。

## 帧率与分辨率

```bash
# 统一 24fps
ffmpeg -i in.mp4 -vf fps=24 -c:v libx264 -crf 18 -pix_fmt yuv420p out.mp4

# 缩放到 1080p
ffmpeg -i in.mp4 -vf scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2 -c:a copy out.mp4
```

## 抽帧与接触表

```bash
# 每秒抽 1 帧
ffmpeg -i in.mp4 -vf fps=1 frames/%04d.png

# 接触表
python scripts/keyframe_sheet.py --video in.mp4 --count 8 --out sheet.png

# 长片末帧抽帧接力（抽取最后稳定帧作为下一段 start_frame）
ffmpeg -sseof -0.1 -i prev_clip.mp4 -update 1 -frames:v 1 next_start.png
```

## 字幕

- 优先 Hyperframes：HTML/CSS 排版，可改、可重渲。
- 简单烧录：

```bash
ffmpeg -i in.mp4 -vf "subtitles=subs.srt" -c:a copy out.mp4
```

## 验收

```bash
python scripts/qa_check.py --video final.mp4 --expected-duration 30 --expected-fps 24 --require-audio
```

检查项：

- 视频/音频流存在；
- 时长、帧率；
- 黑帧（blackdetect）；
- 冻结帧（freezedetect）；
- 响度（EBU R128）；
- 帧数 ≈ 时长 × fps。

## Windows 注意

- `_media.py` 会自动跳过坏掉的 ffprobe，选与 ffmpeg 同目录的可用版本。
- 路径尽量用正斜杠或 `Path.as_posix()`，避免 ffmpeg filter 里的反斜杠转义。
- 长滤镜链写成文件或脚本，不要手敲。
