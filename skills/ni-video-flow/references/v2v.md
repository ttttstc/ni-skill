# v2v：视频重绘/编辑

## 结论

v2v 不是不能用，而是**不在默认链路**里。四条通道：

| 通道 | 能否 v2v | 状态 |
|---|---|---|
| gflow CLI | 不能 | 只有 t2v / i2v / r2v |
| Flow UI 手动 | 能 | 需要网页操作，用户排除 |
| Omni 1.2 Flash `edit` | 能 | 付费 API，用户排除 |
| **H3 ComfyUI** | **能** | `v2v` / `rv2v`，用 `ref2va` UNET；实验模式，需 probe |

## H3 ComfyUI v2v

社区 `AIMixer/ComfyUI_MiniMaxH3_Director` 提供：

- `task_type`: `v2v`（源视频时间轴编辑）、`rv2v`（源视频 + 参考图/音频）；
- 工作流：`minimax_h3_director_v2v.json`、`minimax_h3_director_rv2v.json`；
- UNET：`minimax_h3_ref2va_pruned_int8_convrot.safetensors`；
- CLIP：`qwen3vl_32b_minimax_h3_*`，type 选 `minimax`；
- Video/Audio VAE：官方 H3 VAE；
- ComfyUI 版本：Director README 要求 v0.30.0+；官方 H3 教程可能要求更新版本，**首次运行以实际节点校验为准**；
- 声画：v2v 可选生成新声音 / 保留原声 / 静音；
- 段间引导：可把上一段末尾运动钉入下一段，适合长片。

`D3voz/openjutsu` 用 H3 做换人/换物，保留原片运镜、剪辑和音轨，在 RTX 4060 Ti 16GB 上跑过（int8 权重从内存流式加载）。这说明 H3 v2v 不是纸面能力，但它的部署和自定义节点比 i2v 重。

## 适用场景

- 3D 预演底片 → 真实感重绘（博文香港 FPV 那条）；
- 换人物/换服装/换物体，保留运镜和剪辑；
- 移除某物、替换背景、局部重绘；
- 已有视频的风格迁移；
- 长片分段 v2v + 段间引导。

## 不适用

- 没有源视频、只想从文字/图生成 → 用 t2v/i2v；
- 要求完全确定性、零漂移 → 用 Blender 直出或 Hyperframes；
- 换脸/换人没有授权 → 不做。

## 提示词

风格重绘：

```text
Restyle this video into {target style}. Keep the exact camera motion, cuts, timing, subject layout and motion. Replace only the look with {materials/lighting/atmosphere}. No text, no watermark. Keep the original soundtrack.
```

换主体/换物：

```text
Replace {subject} with {new subject}. Keep the camera motion, cuts, timing, background and soundtrack unchanged. Match the original lighting and perspective. No text, no watermark.
```

## 流程

```
源视频 ≤15s → ffprobe 检查（时长/帧率/音频）
→ ComfyUI 0.30+ + H3 ref2va + Director 节点
→ 上传源视频到时间轴，切段（可选 PySceneDetect）
→ 写提示词/参考图 → 采样
→ 下载 → ffprobe + 抽帧对比源片
→ 可选 FlashVSR+ 超分
```

## 显存与成本

- L4 22.5GB：先 probe 480p/544p；768p 需要 A100 80GB；
- openjutsu 在 16GB 显卡上跑过 int8 流式，但速度慢；
- 成本按 CU 计，跑完 `colab usage` 前后对账；
- 首次部署需要下载 `ref2va` 权重和自定义节点，耗时较长。

## 验收

- 时长与源视频一致（±1 帧）；
- 运镜/剪辑点一致；
- 主体身份一致（换人场景检查授权）；
- 音频保留或按预期替换；
- 无闪烁、无穿帮、无水印；
- 抽 6–8 帧与源片并排对比。

## 回退

1. H3 v2v 不稳 → 关键帧插值（`keyframe-interpolation.md`）；
2. 运镜必须精确 → Blender 直出 + 超分；
3. 只改风格不改运动 → 先做 i2v 首尾帧，再拼接。

## 权利与合规

- 换脸、换人、换声需本人授权；不模仿在世公众人物；
- 源视频必须有使用权；
- 发布时保留必要 credit；
- 不生成误导性内容。
