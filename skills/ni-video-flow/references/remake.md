# 从参考片到分镜

复刻入口只调用上游 [rea-video](https://github.com/JuneYaooo/rea-video) 的拆解和规划命令。工具负责记录原片，当前 Agent 负责判断哪些内容保留、哪些要换，并把方案交给本技能已有的镜头生产流程。只要分析时止于第 1 步，只要方案时止于第 2 步。

## 1. 本地拆解

使用用户提供或获准使用的本地视频。只有链接时，先确认能合法取得可读取的原片。为每个参考片选独立输出目录，避免覆盖此前的分析和替换意图。检查 `rea-video decompose --help`、`ffmpeg -version`、`ffprobe -version`。缺少 CLI 时按[官方安装说明](https://github.com/JuneYaooo/rea-video/blob/main/docs/en/cli.md)使用独立 Python 环境，按需启用 OCR、ASR。无需安装其他复刻或生成服务。Windows 上若 ffprobe 无输出就退出，优先检查它和 ffmpeg 是否来自同一套可用发行包。

```powershell
$ErrorActionPreference = 'Stop'
rea-video decompose ref.mp4 -o out/ref --no-vlm --lang zh
if ($LASTEXITCODE) { throw '拆解失败，检查媒体、依赖与输出目录' }
rea-video summary out/ref/breakdown.json
```

显式传 `--no-vlm` 覆盖本机偏好，不调用外部视觉 API。首次执行可能下载本地模型。缺少音轨或未启用 OCR、ASR 时，说明哪些结论无法核实。不要为补齐数据自动改用付费服务。

先读 `out/ref/VIDEO.md`、`storyboard.jpg` 和 `report.html`，再按需查 `breakdown.json` 的 shots、packaging 和 audio。复看切点前后、快速转场、遮挡和动作峰值。把测得的时间码与推测的制作方式、模型、提示词分开。低置信镜头标为待核，重点镜头可按上游 `review` 和 `apply-review` 流程看帧修正。只做分析时交付报告、镜头索引与不确定项，不租机。

## 2. 复刻方案

区分结构节奏、主体替换、画面风格、相机路径和字幕包装。选取用户要的维度，逐镜列出保留项和替换项。按[上游意图格式](https://github.com/JuneYaooo/rea-video/blob/main/skills/rea-video/SKILL.md)填写 `out/ref/remake/intent.yaml`。需要替换主体时填写 swaps，并检查动作、材质和遮挡是否适合新主体。例子如下。

```yaml
mode: match
model: minimax-h3
swaps:
  - from: 陶瓷杯
    to: 带盖保温瓶
adapt:
  - at: 2.5
    source: 握住杯柄提起
    why: 保温瓶没有杯柄
    now: 握住瓶身提起，保持原来的运动方向和落点
```

用 `rea-video models` 确认上游支持的模型标识。默认按原片制作方式规划。以下命令只按 H3 能力估计镜头分组，无需启动 GPU。

```powershell
rea-video plan out/ref --model minimax-h3 --mode match
```

明确要全片生成且适合首尾帧时才改用 `--mode ai --strategy frames`。不加 `--rewrite-prompts`。读取更新后的报告第二部分与 `breakdown.json` 的 production_plan，检查终端警告和计划中的 checks，退出码为零也可能有未解决项。模型模板不能证明本机工作流支持同样的参考输入。Flow 是渠道，按实际模型核对能力，不把 H3 分组直接套给 Flow。

把「原镜 ID 和起止时间、保留项、替换项、拟用后端、预算、待核风险」纳入 D0 导演方案。只给备选成本，不提交生成。用户确认后再写分镜。

## 3. 回到 ni-video-flow

保留原镜 ID 到新镜 ID 的对应关系。把 `route_video.py remake` 返回的 shot_constraints 应用到相关生成镜头，再用具体模式分流，不递归调用 remake。

| 原片要求 | 交接方式 |
|---|---|
| 精确航拍或 FPV | 用 `fpv --exact` 或 `city3d --exact` 规划 Blender 直出。缺场景或相机数据时说明可近似的部分。 |
| 换主体、保留动作 | 先验 H3 的参考视频工作流。只需关键姿态时用首尾帧桥接。Flow 仅用实际支持的图像或文字输入。 |
| 字幕、图表、录屏、静图推拉 | 复用获准素材、重录界面或本地制作包装，按原节奏放回时间轴。 |

不调用 `rea-video remake`、`remake-run` 或 `assemble` 等会交给其他工具的命令。沿用本技能 G0–G3，先验最难的短段，再批量制作。用现有 `scripts/assemble.py` 或本地包装流程合成。只对已授权的镜头消耗 Colab CU 或 Flow 积分。

交付前按对应时间码对照原片和成片，检查切点、运动方向、主体连续性、字幕与音画同步。逐项确认替换已完成，未授权的原片画面、声音及占位镜头不得进入成片。交付成片、拆解报告、镜头对应表和实耗。
