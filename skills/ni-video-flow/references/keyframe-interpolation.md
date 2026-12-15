# 关键帧插值（v2v 的兜底）

> 如果 H3 ComfyUI 的 v2v/ref2va 在你的机器上 probe 通过，优先用 v2v（见 `v2v.md`）；关键帧插值是 v2v 不可用、或不想引入 ComfyUI 时的兜底。

## 背景

默认不走 Flow UI 手动 v2v，也不用付费 Omni。按所选后端消耗 CU 或积分、可自动化的替代是：**把 3D 预演切成短段，渲染每段首/尾帧，再用 i2v 首尾帧插值**。

## 流程

```
Blender 相机路径
→ 按 4–6 秒切段
→ 每段渲染 start.png / end.png
→ H3 用 --image 和 --end-image，Flow i2v 用 --initial-frame start.png --end-frame end.png
→ AI 在两端之间插值运动
→ 多段首尾相接
→ ffmpeg 组装
```

## 段长选择

| 段长 | 效果 | 适用 |
|---|---|---|
| 4 秒 | 漂移最小，段数多 | 复杂运镜、FPV、贴地 |
| 6 秒 | 平衡 | 城市航拍、环绕 |
| 8–10 秒 | 段数少，漂移风险高 | 远景、慢速、升空 |

复杂滚转/压弯用 4 秒；每段首尾帧都是精确的 3D 位置，段内由 AI 补。

## 提示词

按实际运动改写 FPV 示例，或城市航拍模板；强调：

```text
Keep the exact camera position and framing between the first and last frame. Interpolate the motion smoothly. Do not change the building layout.
```

## 限制

- 段内相机路径不是精确 3D；AI 可能加速、减速、漂移。
- 首尾帧差异越大，插值越不稳定；段太长会“飞”。
- 画面里出现人脸/文字时，插值可能糊；用短段或换 Blender 直出。

## 兜底

1. **Blender 直出**：资产质量够时，直接渲染成片，运镜 100% 精确；AI 只做超分。
2. **Flow i2v**：H3 不稳时换 Flow 360p 首尾帧，成本约 8 积分/段。
3. **缩短段长**：从 8 秒降到 4 秒，增加关键帧数量。

## 不做

- 不做 Flow UI 手动 v2v。
- 不做 Omni 付费 `edit`。
- 不把整段 30 秒底片直接喂给 i2v 当“首帧”期望它保留运动。

H3 v2v 见 `v2v.md`；它是实验模式，不是默认。
