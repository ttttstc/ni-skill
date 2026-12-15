# 分镜脚本（Storyboard）

> 前置：先完成 D0 导演方案（`director-brief.md`）并与用户对齐。分镜是在导演方案确认后的详细执行稿。

## 为什么必须先写

视频生成不是“一句提示词出片”。在花 CU/积分之前，先把整条片子的镜头、时长、运镜、首尾帧、逐镜提示词、音频方案写清楚。LLM 负责引导用户把意图补全，用户确认后才进入关键帧和生成。

## 硬规则

1. 没有 `storyboard.md`，不生成任何视频。
2. 每个镜头必须有**完整、可直接复制的提示词**，不能留 `{...}` 占位符。
3. 提示词必须写清：主体、环境、景别、运镜、光线、材质/风格、负面约束、环境音。
4. 逐镜写清起止状态，连续拍摄时复用上一段的尾帧。
5. 时长加和必须等于成片时长（交叉淡化按重叠扣减）。
6. 用户改任何镜头，G0/G1 失效，重新确认。
7. 分镜和 `project.yaml` 的 `shots` 必须一一对应。

## 结构

```markdown
# 分镜脚本：{project}

## 1. 项目信息
- 用途/平台：
- 比例/时长/帧率/分辨率：
- 视觉风格：参考图、色调、光线、质感
- 声音方案：旁白、BGM、环境音
- 预算：CU / Flow 积分

## 2. 全局约束
- 主体/角色一致性：
- 场景/建筑布局：
- 禁止项：no text, no watermark, no logo, no warped faces, no flicker
- 转场规则：
- 数据来源与标注（城市项目）：osm / inferred / illustrative

## 3. 镜头表
| # | 时长 | 景别 | 运镜 | 画面内容 | 首帧 | 尾帧 | 转场 | 音频 |
|---|------|------|------|----------|------|------|------|------|
| 1 | 8s | 全景 | 缓推 | ... | s1_start.png | s1_end.png | 交叉淡化 1s | 环境音 |

## 4. 逐镜提示词

### Shot 1
- 目的：
- 首帧：`keyframes/s1_start.png`
- 尾帧：`keyframes/s1_end.png`
- 提示词：
```text
（完整英文/中文提示词，可直接复制到 H3 或 Flow）
```
- 负面约束：no text, no watermark, ...
- 音频：
- 验收点：

### Shot 2
...
```

## 引导问题（LLM 先问，再写）

1. 这条片子给谁看、发在哪、多长？
2. 视觉参考是什么？写实/风格化？白天/黄昏/夜景？
3. 有没有必须出现的建筑、地标、角色、道具？
4. 旁白是谁的声音？语言、情感、语速？
5. BGM 什么风格？要不要环境音/音效？
6. 预算是多少 CU？最多几条？
7. 哪些镜头必须精确运镜？哪些可以交给 AI？

## 示例：FPV 15 秒

````markdown
# 分镜脚本：fpv-15s

## 1. 项目信息
- 用途/平台：公众号内文
- 比例/时长/帧率/分辨率：16:9 / 15s / 24fps / 1080p
- 视觉风格：蓝调时刻、雨后湿街、贴地 FPV
- 声音方案：H3 原生环境音，无旁白
- 预算：1 CU

## 2. 全局约束
- 主体/角色一致性：街道与玻璃塔楼 轮廓不变
- 场景/建筑布局：以 Blender 底片为准
- 禁止项：no text, no watermark, no logo, no warped faces, no flicker
- 转场规则：首尾帧硬接

## 3. 镜头表
| # | 时长 | 景别 | 运镜 | 画面内容 | 首帧 | 尾帧 | 转场 | 音频 |
|---|------|------|------|----------|------|------|------|------|
| 1 | 5s | 低空 | 贴街疾驰 | 湿街 | s1_start.png | s1_end.png | 硬接 | 风声/车流 |
| 2 | 5s | 低空 | 压弯 | 转角 | s1_end.png | s2_end.png | 硬接 | 风声 |
| 3 | 5s | 仰冲 | 拉升 | 塔楼 玻璃幕墙 | s2_end.png | s3_end.png | — | 风声 |

## 4. 逐镜提示词

### Shot 1
- 首帧：`keyframes/s1_start.png`
- 尾帧：`keyframes/s1_end.png`
- 提示词：
```text
Transform this 3D FPV drone previsualization into a continuous low flight above a wet avenue at blue hour. Keep the exact fast FPV banked-roll camera motion at the entrance to the right turn. Hold the street width and vanishing point, only replace the look with reflected shop lights and rain haze. Finish at the corner before the tower. 24 fps, no text, no watermark. Ambient sound: tires on wet pavement and rising wind.
```
- 验收点：入弯前道路宽度稳定，保持前进

### Shot 2
- 首帧：`keyframes/s1_end.png`
- 尾帧：`keyframes/s2_end.png`
- 提示词：
```text
Enter the same right turn at roof height. Roll right past the corner, keeping the near pillar on the right and the glass tower ahead. Ease the roll back to level at the foot of the tower, maintaining forward speed and blue-hour reflections. 24 fps, no text, no watermark. Ambient sound: a short wind surge over continuous traffic.
```
- 验收点：右倾后回正，塔楼仍在正前方

### Shot 3
- 首帧：`keyframes/s2_end.png`
- 尾帧：`keyframes/s3_end.png`
- 提示词：
```text
From level flight at the tower base, pitch up along the glass facade. Keep the vertical mullions stable and the same blue-hour sky reflected in the windows. Clear the roof, ease forward and reveal the distant skyline without a cut. 24 fps, no text, no watermark. Ambient sound: traffic fades into open wind.
```
- 验收点：幕墙竖线无扭曲，屋顶揭示无跳切
````

## 确认清单（G0）

- [ ] 项目信息完整
- [ ] 每个镜头有完整提示词
- [ ] 时长加和正确
- [ ] 首/尾帧路径明确
- [ ] 音频方案明确
- [ ] 预算明确
- [ ] 用户逐条确认
