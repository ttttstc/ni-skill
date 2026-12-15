# 五段工作流与模板 schema

## 阶段

| 阶段 | 输入 | 输出 | 人工门禁 |
|---|---|---|---|
| D0 导演规划 | 题材 | `capability_probe` 报告、`director-brief.md` | 对齐 |
| 0 需求与风格 | 用途、参考、文案 | `storyboard.md`、`style`、`voice`、`bgm`、`budget` | G0 |
| 1 素材 | 名画 / bbox / .blend / 底片 | 关键帧、数据报告 | G1 |
| 2 生成 | 关键帧 + 提示词 | 4–8 秒样片 → 全片 | G2、G3 |
| 3 组装 | 片段 + 配音 + BGM | 无声/有声成片 | — |
| 4 增强 | 成片 | 1080p/2K | — |
| 5 验收 | 成片 | ffprobe/拼图/账单 | 用户目检 |

## 六道门禁

### D0 导演对齐

用户给题材后，先给导演方案和技术选型：

- 先跑 `capability_probe.py`，拿 `ready / degraded / blocked`；
- 题材解读、叙事结构、视觉母题；
- 技术栈推荐 + 备选 + 理由 + 成本 + 风险；
- 镜头规划（beat sheet）、音频方案、预算、时间、风险与回退；
- 写入 `director-brief.md`，跑 `check_director.py`；
- 用户明确确认后才写 `storyboard.md`。

### G0 风格确认（每次生成前）

必须先有 `storyboard.md`，并给用户看/听：

- 猜色/风格参考、5 秒配音样音、10 秒 BGM 样段；
- 音频方案：H3 原生环境音 / TTS 旁白 / BGM 的比例；
- 比例、时长、帧率、分辨率；
- **Flow 生成时：360p 还是 720p**，附预计积分（`flow_quote.py`）；
- CU 预算。

用户明确确认后才进入生成。沉默、旧版本确认、模糊好评都不算。

### G1 关键帧确认

详见 `references/keyframe-inspection.md`，统一先跑 `python scripts/inspect_keyframes.py keyframes/*.png --sheet g1_sheet.png` 自动体检（拦截缺失、洋红缺贴图、过暗/过曝、分辨率不一致、首尾帧亮度突变）：

- 名画：4 张裁切帧拼图 + 安全边距检查。
- 城市 / 3D：Blender **先出第 1 帧（或白天+夜景双帧探针）** + 峰值显存/单帧耗时外推 + 数据充足度报告；发现光比偏暗等小问题在 `colab_guard.py` 守护下**趁热微调**出第 2 版预览再批渲。
- i2v / 长片：首帧与角色参考图检查；多段接力抽上段末帧过 `inspect_keyframes.py`。
- t2v（纯自然风光起草）：可跳过前置静帧阻断，改在生成低分辨率草稿后检视 **4×2 接触表**。
- v2v：源视频时长/帧率/音频检查，抽 6–8 帧确认。

### G2 样片确认

先生成 1 段 4–8 秒，由干净上下文的 critic 按 `critic.md` 评审；无硬失败且 8 项 ≥ 7 才批量；最多 2 轮。

### G1.5 结构化契约

G1 后写 `shot-plan.json`；第一次生成前写 `asset-manifest.csv` 和预计剪辑表 `edit-map.csv`，组装前用实测时长更新。纯文生将已确认的提示词文件列作输入素材。`check_contracts.py` 不过，不进 G2/G3。

### G3 成本确认

批量、720p、A100、双开之前，报 `CU 预算 / Flow 积分预算`，等确认。Flow 生成前必须先让用户选 360p 或 720p，并报预计积分。

## 模板 YAML schema

```yaml
project: hongkong-fpv          # 项目 slug
mode: fpv                     # painting | i2v | t2v | v2v | turntable | city3d | fpv | longform | audio-post | hyperframes
director_brief: director-brief.md  # D0 导演方案，生成前必须对齐
storyboard: storyboard.md      # 分镜脚本，生成前必须确认
aspect: "16:9"                 # 16:9 | 9:16
fps: 24
resolution: "1080p"            # 1080p | 2K
duration: 15                   # 秒

inputs:
  source_image: null           # 名画/单图 i2v
  source_video: null           # v2v 源视频
  bbox: null                   # [south, west, north, east]
  previs: scene.blend          # Blender 工程
  script: narration.md         # 旁白文案

style:
  reference: null              # 参考图
  notes: "夜雨霓虹，FPV 低空"

voice:
  model: cosyvoice2
  sample: voice.wav
  language: zh
  emotion: calm
  speed: 1.0

bgm:
  model: ace-step
  prompt: "cinematic synth, low pulse, night city"
  duration: 15

shots:
  - id: s1
    start_frame: keyframes/s1_start.png
    end_frame: keyframes/s1_end.png
    prompt: "..."              # 模板原文或填空题
    backend: h3                # colab | h3 | flow
    model: null                # flow 时使用
    resolution: 544p
    duration: 5

budget:
  cu_max: 1.0
  flow_credits_max: 0

flow:
  resolution: null             # 360p | 720p；生成前问用户
  max_credits: 0               # --max-credits 兜底

post:
  assemble: crossfade
  crossfade: 0.5
  upscale: flashvsr
  mix: true

gates:
  d0_director: pending         # pending | confirmed
  g0_style: pending            # pending | confirmed
  g1_keyframes: pending
  g2_sample: pending
  g3_cost: pending
```

## 规则

- `duration` 必须等于所有 `shots[].duration` 之和减去转场重叠；脚本会校验。
- `backend: h3` 时 `model` 留空；`backend: flow` 时填 `omni-1.2-flash` 或 `veo-fast`。
- `resolution` 对 H3 只允许 `480p`/`544p`（L4）；`768p` 必须 A100。
- `budget.cu_max` 是硬上限；超了停下来问用户，不自动加卡。
- D0、G0、G1 确认并获样片预算授权后才能试生成。G2 样片与 G3 成本确认后才可批量。
- 直出用 `backend: colab`，输入为场景文件，记录起止帧、帧率和试渲首帧。纯文生镜头声明 `mode: t2v`，不填伪造首帧。仅超分时直接按原片执行后期，无需虚构生成镜头。
