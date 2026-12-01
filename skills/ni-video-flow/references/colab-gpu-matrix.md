# GPU 选卡矩阵与费率

## 套餐附送 CU

| 套餐 | 每月 CU | 约等于 L4 小时 |
|---|---:|---:|
| Google AI Plus | 50 | 21 |
| Google AI Pro | 200 | 86 |
| Google AI Ultra 5x | 1,000 | 429 |
| Google AI Ultra 20x | 2,000 | 858 |

## 实测费率（2026-11-28/29）

| 卡型 | 显存 | 费率 | 实测场景 |
|---|---:|---:|---|
| Tesla T4 | 15 GB | 1.24 CU/hr | 冒烟、Cycles 探针 |
| NVIDIA L4 | 22.5 GB | 2.33 CU/hr | Cycles 生产、超分、H3 480/544p |
| A100-SXM4-80GB | 80 GB | 10.99 CU/hr | H3 768p、长片、大显存 ComfyUI |

费率随区域和负载浮动；每次开工前 `colab usage` 看实时读数。

## 真实账单样本

| 任务 | 卡型 | CU |
|---|---|---:|
| T4 借卡/还卡冒烟（10 秒自动释放） | T4 | 0.00 |
| 4K 狮子头双版试帧（27.3s → 22.5s 趁热调光） | T4 | 0.07 |
| 曼哈顿 2K 双帧探针（峰值显存仅 2.3 GB，白天 54.1s / 夜景 183.2s） | T4 | 0.21 |
| 曼哈顿 3 秒 1080p（90 帧，均速 9.96s/帧） | L4 | 0.68 |
| H3 480p 单段（aria2c 5 分钟冷启动） | L4 | 约 0.28 |
| 111 秒 2K《龙珠》全片（生成 + 双路 L4 超分） | A100 + 2×L4 | 约 29.6 |
| 111 秒 2K 超分（FlashVSR+ Turbo TC2，峰值 19.05 GB，2×L4 并行省 62%） | 2×L4 | 7.06 |

## 抢卡前先问

每次开 Colab 前，先问用户抢哪类机器；脚本不自动选、不自动切换。

| 任务 | 推荐 | 备选 | 不适用 |
|---|---|---|---|
| H3 | A100 80GB → 768p | L4 24GB（22.5GB 可用）→ 544p | L4 16GB、T4 |
| 冒烟（Blender / ffmpeg / probe） | T4 15GB | L4 24GB | A100（浪费） |
| 超分 | L4 24GB | A100 80GB（贵） | T4（仅小片段） |
| Blender | L4 24GB（RT Core） | T4 冒烟 | A100（不划算） |

```bash
# 先给用户看选项
python scripts/acquire_gpu.py --task h3 --recommend

# 用户选定后再抢
python scripts/acquire_gpu.py --session video --task h3 --gpu A100
python scripts/acquire_gpu.py --session video --task h3 --gpu L4
python scripts/acquire_gpu.py --session video --task smoke --gpu T4
```

- H3 拿到 A100 80GB 就直接 768p；L4 24GB 就 544p。
- L4 验到 16GB：`colab stop`，报告 `UNUSABLE`，问用户重抢还是换 A100。
- T4 只用于冒烟；H3 明确拒绝 T4。
- 用户没选之前，不执行 `colab new`。

## 只有 T4 时的生成流程

T4 是 15GB、Turing 架构、1.24 CU/hr。它能做冒烟和 Blender，但不能做 H3 生产：

| 任务 | T4 能不能做 |
|---|---|
| H3 768p / 544p 批量 | **不能**：15GB 不够，慢且易 OOM |
| H3 480p 单帧冒烟 | 勉强可试（int8 + offload），只验证链路，不批量 |
| H3 v2v | **不能** |
| Blender Cycles 单帧/小样 | 能（`--denoiser oidn`，低采样） |
| ffmpeg 拼接/混音/QA | 能 |
| Hyperframes 说明片/字幕 | 不需要 T4/Colab：本地 Node + Chrome + FFmpeg，CPU 渲染 |
| CosyVoice2 5 秒样音 | 能，慢 |
| ACE-Step 10 秒样段 | 能，慢（8GB 可跑） |
| FlashVSR+ 2K | 不建议；Real-ESRGAN 可以但慢 |

### 生产替代流程

```
D0 导演方案 / storyboard
→ 关键帧：T4 跑 Blender Cycles + OIDN；或用用户图/公版图
→ 生成：Google Flow（gflow i2v/t2v，360p/720p，云端，不占 T4）
→ 组装：ffmpeg assemble 或 Hyperframes（CPU）
→ 超分：Flow 自带 1080p（≤10s）优先；Real-ESRGAN on T4 备选（慢）
→ 音频：CosyVoice2 / ACE-Step on T4（小样）；正式可本地 CPU 或等 L4
→ QA：qa_check.py + 独立 critic
```

如果 Flow 也不可用：

- 说明片/动效/字幕 → Hyperframes；
- 3D 预景 → Blender 直出 + 超分；
- 无生成式实拍；不要硬上 H3。

如果 H3 是硬需求：**停**，等 A100 80GB 或 L4 24GB；T4 不是替代品。

## 显存峰值与 Pro 波动

| 场景 | 卡型 | 峰值显存 |
|---|---|---:|
| H3 768p 10 秒 | A100 80GB | 约 45.2 GB |
| 111 秒 2K 长片生成（11 段） | A100 80GB | 80.78 GB（98.6%，零 OOM） |

- **Pro 不保证 24GB 显存**：有创作者实际只分到 16GB；开工前先 `nvidia-smi` 看本次真实显存。
- 只有 15–16GB 时：H3 走 480p 量化权重，或 Blender 走 T4 光追；不要硬上 768p。
- Ultra 实测可双开 L4；Pro 同型号双开常见 412。

## 选卡规则（田忌赛马铁律）

1. **Blender Cycles**：L4。A100 无硬件 RT Core，Cycles 只比 L4 快约 15%，费率却是 4.7 倍（10.99 vs 2.33 CU/hr）。
2. **H3 480p/544p**：L4。22.5 GB 够用。
3. **H3 768p**：A100 80 GB。实测峰值显存约 45 GB，长片 11 段峰值 80.78 GB（98.6%）。
4. **超分（FlashVSR+ Turbo TC2）**：L4。实测 `2560×1440` 峰值显存仅 `19.05 GB`（零 offload），开 A100 等于闲置 60 GB 显存；2×L4 吞吐 `0.534 fps` 比单卡 A100（`0.444 fps`）快 20% 且省 62% 算力（`7.06 CU` vs `~18.5 CU`）。
5. **大显存长片**：A100 只留给 768p、多参考图、长片一致性。
6. **并行与并发上限**：Ultra 单账号实测并发上限为 **2 台 L4**（第 3/4 台报错）；按实得卡数动态分片，每台跑完独立 `colab stop`（早完早停）；Pro 同型号双开常见 412，改单卡顺序或 L4 + T4 混开。

## 缺货与回退

- L4 返回 503：`COLAB_CLI_RETRY_BACKOFF=1` 让 CLI 快速失败，脚本回退 T4 或稍后重试。
- 回退顺序：L4 → T4（降分辨率/降采样）→ 换时段。
- 不静默降级：回退后必须在结果里报告实际卡型、显存和耗时。

## 账单复核

1. 开工前：`colab usage` 记起始值。
2. 停机瞬间：记一次。
3. 30 分钟后：再记一次，作为最终值。
4. 输出 `CU 起始 → 结束（最终）`，并说明是否有延迟入账。
