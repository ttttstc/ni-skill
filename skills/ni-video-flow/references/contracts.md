# 结构化契约：shot-plan / asset-manifest / edit-map

分镜是给人看的；这三份是给脚本和 critic 看的。它们把「拍什么、用什么、怎么剪」变成可校验的中间产物。

## 1. shot-plan.json（G1 后、G2 前）

```json
{
  "project": "fpv-15s",
  "fps": 24,
  "aspect": "16:9",
  "shots": [
    {
      "id": "s1",
      "duration": 5,
      "start_frame": "keyframes/s1_start.png",
      "end_frame": "keyframes/s1_end.png",
      "prompt": "完整提示词",
      "must_preserve": ["必须保留的布局/主体/运镜"],
      "must_avoid": ["文字", "水印", "漂移"],
      "acceptance": ["可判定的验收点"]
    }
  ]
}
```

- `prompt` 必须完整，不能有 `{...}` 占位符。
- `must_preserve` / `must_avoid` / `acceptance` 不能为空。
- v2v 镜头用 `source_video` 代替 `start_frame`。纯文生镜头在 shots 内标记 `mode: t2v`，保留完整提示词与验收要求，可无首帧。

## 2. asset-manifest.csv（生成前）

```csv
id,path,kind,source,license,sha256,notes
a1,keyframes/s1_start.png,keyframe,blender,own,,rendered from fpv.blend
a2,assets/voice.wav,voice,cosyvoice2,apache-2.0,,5s reference voice
```

- `license` 必填：`own`、`public-domain`、`apache-2.0`、`cc-by-4.0`、`licensed` 等。
- `source` 写来源：blender、cosyvoice2、ace-step、OSM、PLATEAU、用户提供。
- `--check-files` 会检查路径是否存在。

## 3. edit-map.csv（组装前）

```csv
shot_id,source,in,out,transition,duration,audio,notes
s1,clips/s1.mp4,0,5,cut,5,h3-native,
s2,clips/s2.mp4,0,5,crossfade-0.5,5,h3-native,
```

- `shot_id` 必须与 shot-plan 一一对应。
- `duration` 必须等于 `out - in`。
- `transition`：`cut`、`crossfade-N`、`fade-N`。
- `audio`：`h3-native`、`voice`、`bgm`、`mute`。

## 校验

```bash
python scripts/check_contracts.py --project-dir . --check-files
```

- 不过校验，不进 G2/G3。
- `shot-plan` 在 G1 关键帧确认后写；`edit-map` 在组装前写；`asset-manifest` 在第一次生成前写。
- 用户改镜头后，三份一起更新，重新校验。

## 和门禁的关系

| 门禁 | 用到的契约 |
|---|---|
| G1 关键帧 | shot-plan 的 start/end frame、must_preserve |
| G2 样片 | shot-plan 的 prompt、acceptance、must_avoid |
| G3 成本 | shot-plan 的镜头数/时长 + edit-map 的总时长 |
| 验收 | edit-map 的帧数/时长 + asset-manifest 的 rights |
