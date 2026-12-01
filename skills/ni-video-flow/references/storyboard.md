# 分镜脚本（Storyboard）

> 前置：先完成 D0 导演方案（`director-brief.md`）并与用户对齐。分镜是在导演方案确认后的详细执行稿。

## 为什么必须先写

视频生成不是“一句提示词出片”。在花 CU/积分之前，先把整条片子的镜头、时长、运镜、首尾帧、逐镜提示词、音频方案写清楚。LLM 负责引导用户把意图补全，用户确认后才进入关键帧和生成。

## 硬规则

1. 没有 `storyboard.md`，不生成任何视频。
2. 每个镜头必须有**完整、可直接复制的提示词**，不能留 `{...}` 占位符。
3. 提示词必须写清：主体、环境、景别、运镜、光线、材质/风格、负面约束、环境音。
4. 推文里已给出的提示词逐字复用，不改写。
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

```markdown
# 分镜脚本：hongkong-fpv-15s

## 1. 项目信息
- 用途/平台：公众号内文
- 比例/时长/帧率/分辨率：16:9 / 15s / 24fps / 1080p
- 视觉风格：香港中环夜景、霓虹、贴地 FPV
- 声音方案：H3 原生环境音，无旁白
- 预算：1 CU

## 2. 全局约束
- 主体/角色一致性：中环天际线与 Two IFC 轮廓不变
- 场景/建筑布局：以 Blender 底片为准
- 禁止项：no text, no watermark, no logo, no warped faces, no flicker
- 转场规则：首尾帧硬接

## 3. 镜头表
| # | 时长 | 景别 | 运镜 | 画面内容 | 首帧 | 尾帧 | 转场 | 音频 |
|---|------|------|------|----------|------|------|------|------|
| 1 | 5s | 低空 | 贴街疾驰 | 中环街道 | s1_start.png | s1_end.png | 硬接 | 风声/车流 |
| 2 | 5s | 低空 | 压弯 | 转角 | s2_start.png | s2_end.png | 硬接 | 风声 |
| 3 | 5s | 仰冲 | 拉升 | Two IFC 玻璃幕墙 | s3_start.png | s3_end.png | — | 风声 |

## 4. 逐镜提示词

### Shot 1
- 首帧：`keyframes/s1_start.png`
- 尾帧：`keyframes/s1_end.png`
- 提示词：
```text
Transform this 3D FPV drone previsualization into hyper-realistic cinema FPV racing drone footage blasting low at car-roof height down Central Hong Kong's skyscraper canyon at night, banking sharply around a turn and rocketing straight up the illuminated glass facade of Two IFC. Keep the exact fast FPV banked-roll camera motion, speed ramp, and building silhouettes — only replace the look with ultra-real glowing skyscrapers, dense neon Hong Kong signage, bright street traffic headlights, shimmering glass reflections, crisp night haze. Shot on DJI Avata cinema FPV drone, 24fps, no text, no watermark. Ambient sound: thrilling FPV aerodynamic wind whoosh, rapid speed rush past skyscrapers, distant urban traffic.
```
- 负面约束：no text, no watermark, no logo
- 音频：H3 原生环境音
- 验收点：建筑轮廓不漂移、速度感足
```

## 确认清单（G0）

- [ ] 项目信息完整
- [ ] 每个镜头有完整提示词
- [ ] 时长加和正确
- [ ] 首/尾帧路径明确
- [ ] 音频方案明确
- [ ] 预算明确
- [ ] 用户逐条确认
