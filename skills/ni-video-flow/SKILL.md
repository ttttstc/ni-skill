---
name: ni-video-flow
description: |
  参考视频拆解、视频复刻、仿拍或换商品时用 rea-video 分析原片并规划逐镜重制。用户给一个题材后，先以导演身份推荐技术栈、给完整制作方案，对齐整体思路后再写分镜和开拍。按镜头选择 Colab Blender 直出、MiniMax H3 或 Google Flow 生成视频，支持产品转台、超分和 Hyperframes 包装：名画动起来、单图动起来、中国/日本城市与地形航拍、穿越机/FPV 精确运镜、视频重绘（v2v 实验）、多镜头长片、HTML 动效/字幕/包装。每次生成前确认视觉风格、配音音色和 BGM；先生成关键帧和样片，再批量；预算优先 Colab CU。用户说“做视频”“给这个题材出个方案”“名画动起来”“单图动起来”“城市航拍”“穿越机”“FPV”“视频重绘”“v2v”“H3 出片”“视频模板”时触发。
---

# ni-video-flow

把一条视频拆成固定五段：需求与风格、素材、生成、组装、增强与验收。每段都有明确的输入输出，成熟场景直接套模板。

## 入口与内部路由

有参考片且要拆解、仿拍、换主体或复用节奏时，先走 [视频复刻](references/remake.md)。运行 `python scripts/route_video.py remake` 只做分流，按文档直接调用官方 `rea-video`。只要分析就交付报告并停止。需要复刻时把逐镜证据带入 D0，再按镜头选已有生成和合成路径。明确只对现成视频重绘、超分或配音时直接走对应模式。

在导演规划阶段，先按下方「模式路由」识别场景，再逐镜选生成方式。D0 运行 `python scripts/route_video.py fpv --exact`（将 fpv 换成实际模式），只输出建议，不会租机或提交生成。结合能力探测、授权和预算决定是否可执行。具体例子与教程见 [后端选型](references/backend-matrix.md)。

| 方式 | 选择依据 | 执行入口 |
|---|---|---|
| Colab 直接渲染 | 真实城市、精确 FPV、产品转台、固定几何或文字，已有视频超分 | Blender 逐帧渲染或独立增强，见 `references/colab-recipes.md` |
| MiniMax H3 | 文生、图生、名画、多镜头连续叙事、原生声音、实验重绘 | ComfyUI 工作流，可在 Colab 或已就绪的本地环境执行，见 `scripts/colab/comfyui_h3.py` |
| Google Flow | 指定 Flow、快速草稿、参考图生成或 Flow 原片增强 | 核对 gflow 登录、能力、积分和清晰度，见 `references/gflow-cli.md` |

`--backend colab|h3|flow` 表示明确选择，`--exact` 表示轨迹不可漂移，`--draft` 请求快速草稿，`--flow-source` 标记可在 Flow 内访问的原片。冲突或后端不可用时说明原因并给备选，不擅自跨计费渠道。用户只说“用 Colab”时先区分算力约束和直接渲染，H3 也可以用 Colab 算力。纯音频或包装跳过视频生成。

## 导演规划（D0）

用户给一个题材时，先当导演 + 技术制片，不要直接写提示词：

1. **澄清**：平台/用途、时长/比例、核心判断、必须出现的真实元素、视觉参考、旁白音色、BGM、预算、截止时间、可接受的风险。
2. **能力探测**：先跑 `python scripts/capability_probe.py --json`，拿到 `ready / degraded / blocked`，不要假设 Flow、Colab、ComfyUI、Blender 都可用。
3. **题材解读**：一句话判断、叙事结构、视觉母题、情绪曲线。
4. **技术选型**：基于能力探测，给推荐 + 备选 + 理由 + 成本 + 风险，不给菜单。规则见 `references/director.md`。
5. **导演方案**：按 `references/templates/director-brief.md` 写 `director-brief.md`，包含能力探测结果。
6. **对齐**：把结构、技术栈、预算、风险、回退讲清楚，等用户明确确认。
7. 确认后才写 `storyboard.md`，进入 G0。

`python scripts/check_director.py --brief director-brief.md` 校验方案完整性。没有 D0 对齐，不写分镜、不生成。

## 不可变要求

0. **先导演、后执行**：用户给题材后，先产出 `director-brief.md`（导演方案 + 技术选型），与用户对齐后才写分镜和生成。
1. **生成前必须先写完整分镜**：LLM 主动引导用户补全信息，并由 LLM 起草 `storyboard.md`——项目信息、全局约束、镜头表、逐镜完整提示词、首尾帧、音频方案、预算。用户只做确认/修改，不需要自己写分镜。没有分镜，不生成。
2. **每次生成前必须做 G0 风格确认**：分镜 + 视觉参考、5 秒配音样音、10 秒 BGM 样段、语言/情感/语速、音频方案、比例/时长/分辨率、预算。用户逐条确认后才允许生成。
3. **G1 关键帧确认**：按 `references/keyframe-inspection.md` 分级检视——先跑 `python scripts/inspect_keyframes.py` 做曝光/洋红缺贴图/尺寸/首尾跨度体检，3D/城市渲染必跑第 1 帧（或白天+夜景双帧探针）并支持趁热微调，纯 t2v 改看草稿 4×2 接触表；确认后才生成。
4. **G2 样片确认**：先生成 1 段 4–8 秒，由干净上下文的 critic 按 `references/critic.md` 评审；无硬失败且 8 项 ≥ 7 才批量；最多 2 轮。
5. **G3 成本确认**：批量、720p、A100、双开之前报 CU/积分预算。**Flow 生成前必须让用户选 360p 或 720p**，并报预计积分；不默认替用户选。
6. **CU 优先**：同等适配时优先 Colab CU。Flow 草稿或对比样片也需积分授权。
7. **v2v 默认不走 Flow/付费通道**：gflow 无 v2v，Flow UI 手动和 Omni 付费都不用；H3 ComfyUI 的 v2v/ref2va 作为实验模式，首次必须 probe 显存和工作流。没有 v2v 条件时，用 Blender 关键帧 + 首尾帧插值替代。
8. **中国数据只用 WGS-84 体系**：OSM、Esri、Sentinel-2、Copernicus/SRTM/ALOS 可直接对齐；天地图 CGCS2000 与 WGS-84 差异 ±10cm 内可用；高德/百度/腾讯 GCJ-02 不直接混用。
9. **素材与版权**：名画只用公版并记录作者/来源；OSM 建筑高度缺失时标 `inferred`，体块补空缺时标 `illustrative`；发布保留 credit。
10. **产物必须校验**：`ffprobe` 检查分辨率、帧率、时长、音频流；关键帧拼图供用户目检。
11. **Colab 兜底关机**：每个命名会话必须启动 `scripts/colab_guard.py` watchdog；最大时长或心跳过期时自动 `colab stop`。正常结束也要在 `finally` 里 stop，并用 `colab sessions` 确认已释放。只有明确要保留时才用 `--keep`，并在结果里说明仍在计费。
12. **按任务租机**：沿用已确认的预算和机型范围。两者都适配且获授权时按 L4 24GB → A100 循环，抢到一台即停。H3 768p 只选 A100 80GB，Blender 直出优先限定 L4。详见 `references/colab-cli.md`。

## 结构化契约与独立评审

- G1 后写 `shot-plan.json`；第一次生成前写 `asset-manifest.csv` 和预计剪辑表 `edit-map.csv`，组装前用实测时长更新。纯文生将已确认的提示词文件列作输入素材。
- `python scripts/check_contracts.py --project-dir . --check-files` 不过，不进 G2/G3。
- G2 样片和最终交付由干净上下文的 critic 按 `references/critic.md` 评审；最多 2 轮，每轮只改一个变量。
- 硬失败一票否决；第 3 轮仍不过就停，不硬发。

## 模式路由

| 用户说 | 模式 | 模板 |
|---|---|---|
| 参考片拆解、仿拍、复刻 | `remake` | `references/remake.md`，先拆解，再按实际镜头选模板 |
| 给一个题材，还没定方案 | `director` | `references/director.md` + `templates/director-brief.md` |
| 产品转台、固定物体展示 | `turntable` | `references/backend-matrix.md` 的转台配方，沿用 city3d 的镜头结构，不需要地理数据 |
| 仅增强已有视频 | `upscale` | `references/backend-matrix.md`，不重新生成 |
| 说明片、图表、标题和字幕包装 | `hyperframes` | `references/hyperframes.md` 与 `references/templates/hyperframes-explainer-60s.yaml` |
| 公版名画动起来 | `painting` | `references/templates/painting-30s.yaml` |
| 单图动起来 | `i2v` | `references/templates/i2v-8s.yaml` |
| 视频重绘/换主体（实验） | `v2v` | `references/templates/v2v-restyle-15s.yaml` + `references/v2v.md` |
| 城市和地形航拍 | `city3d` | `references/data-sources.md`，中国另查 `references/china-data.md`，按地点调整 `references/templates/china-city-aerial-30s.yaml` |
| 穿越机/FPV、精确运镜 | `fpv` | 先读 `references/aerial-fpv-craft.md` 和 `references/pipelines.md` 的 T3，允许插值时用 `references/templates/fpv-15s.yaml` |
| 多镜头、长片、角色一致性 | `longform` | `references/templates/longform-60s.yaml` |
| 已有视频，只加配音/配乐 | `audio-post` | `references/templates/audio-post.yaml` |
| 单段文生视频 | `t2v` | 沿用 i2v 镜头结构，声明 mode 为 t2v 并移除图片输入，使用文生工作流 |

## 分镜脚本（生成前必做）

在选模板和写提示词之前，先引导用户补全信息，产出 `storyboard.md`：

1. 问清用途、平台、时长、比例、参考、必须出现的地标/角色、旁白音色、BGM 风格、预算。
2. 写项目信息、全局约束、镜头表、逐镜完整提示词、首/尾帧、转场、音频、验收点。
3. 每个镜头必须有完整、可直接复制的提示词；不能留 `{...}` 占位符。
4. 时长加和必须等于成片时长（交叉淡化按重叠扣减）。
5. 跑 `python scripts/check_storyboard.py --storyboard storyboard.md --project project.yaml` 校验。
6. 把分镜逐条给用户确认（G0）；用户改任何镜头，G0/G1 失效，重新确认。

模板与示例见 `references/storyboard.md`。

## 提示词规则

- 教程仅示范运镜。根据实际地点、主体和每镜起止状态改写，下一镜接上一镜的尾帧和运动方向，见 `references/prompt-templates.md`。
- 重绘时可按这一结构填空：`Transform this ... into ... → Keep the exact ... → only replace the look with ... → Shot on ..., no text, no watermark → Ambient sound: ...`。
- 不把「电影感」「高级感」这类空词写进提示词；写具体的相机、光线、材质、声音。
- 生成前把最终提示词原文给用户看一遍，和 G0 一起确认。

## 工作流（D0 + 五段）

```
D0 导演方案与技术选型：题材 → 澄清 → 方案 → 用户对齐
0 分镜与风格确认（G0）：storyboard.md + 视觉参考 + 配音样音 + BGM 样段 + 预算
1 素材层：名画/静图 ｜ 真实地理数据 + Blender ｜ 用户底片
2 生成层：Colab Blender 直出 ｜ MiniMax H3 ｜ Google Flow
3 组装层：ffmpeg 拼接、首尾帧衔接、配音/BGM 混音 ｜ Hyperframes 包装
4 增强层：FlashVSR+ 1080p/2K ｜ Real-ESRGAN 备选
5 验收层：ffprobe + 关键帧拼图 + 音频波形 + CU 账单
```

每段的详细命令见 `references/workflow.md` 和 `references/pipelines.md`。

## 模板用法

1. 复制对应 YAML 到项目目录。模板是示例，按选型重填每镜 backend、输入、分辨率和预算。直出镜头填写相机、帧范围和渲染参数，不调用生成模型。
2. 先按 `references/director.md` 写 `director-brief.md`，跑 `check_director.py`，和用户对齐 D0。
3. 按 `references/storyboard.md` 写 `storyboard.md`，填 `project`、`inputs`、`shots`、`budget`。
4. 跑 `check_storyboard.py` 校验分镜与 YAML 一致。
5. 跑 G0：把分镜、`style_reference`、`voice_sample`、`bgm_sample` 给用户逐条确认。
6. 再跑 G1：生成关键帧拼图，连同数据充足度报告给用户确认。
7. 生成 1 段样片（G2），确认后批量。
8. 组装、超分、混音、验收；报 CU 账单。

YAML 字段说明见 `references/workflow.md`。

## 默认参数

| 项 | 默认 | 可改 |
|---|---|---|
| 比例 | 16:9 | 9:16 |
| 生成分辨率 | H3 544p；Flow 由用户选 360p/720p | H3 480p/768p；Flow 1080p 超分 |
| 帧率 | 24 fps | 60 fps（Practical-RIFE / `minterpolate` 补帧，见 `references/aerial-fpv-craft.md`） |
| 交付分辨率 | 1080p（支持 4K→1080p Lanczos 超采样） | 2K / 4K 母版 |
| 单段时长 | 5–10 秒 | 3–15 秒 |
| 转场 | 交叉淡化 0.5–1 秒 | 首尾帧硬接 |
| 配音 | CosyVoice2-0.5B | GPT-SoVITS / IndexTTS2 |
| 配乐 | ACE-Step | Stable Audio Open（环境音） |

## 数据与后端边界

- 中国城市：OSM 建筑覆盖和高度完整性因城市而异；先跑 `scripts/check_osm_coverage.py`，不足时按 `references/china-data.md` 降级。
- 日本城市：PLATEAU + PLATEAU GIS Converter（CityGML → glTF/OBJ）。
- H3 在 L4 只跑 480p/544p；768p 需要 A100。部署与工作流见 `references/colab-recipes.md`。
- Flow 的可用模型、档位和余额先查当前账号，费率以 `gflow credits user` 前后对比为准。每次生成前让用户选 360p（约 1 积分/秒）或 720p（约 3 积分/秒），用 `python scripts/flow_quote.py --seconds <秒> --compare` 报成本。
- Hyperframes 是「HTML 动效/字幕/包装」层，不是生成模型：适合说明片、launch video、字幕/标题/图表、代码 diff、UGC/播客剪辑；不适合真实城市航拍、名画动效、FPV 预演。**本地 CPU 渲染，不需要 Colab、不占 CU/GPU**；生成片段仍由 H3/Flow/Blender 负责。
- 只有 T4 时：H3 不生产；走 Flow + Blender 关键帧 + Hyperframes，或等 L4 24GB/A100。详见 `references/colab-gpu-matrix.md`。
- 不默认使用任何付费 API。

## 文件

- `references/workflow.md`：D0 + 五段、六道门禁、模板 schema。
- `references/contracts.md`：shot-plan / asset-manifest / edit-map 三份契约。
- `references/critic.md`：独立 critic 的 8 项评分、硬失败、负向清单。
- `references/director.md`：导演流程、澄清问题、技术选型矩阵、对齐话术。
- `references/storyboard.md`：分镜脚本结构、引导问题、示例。
- `references/backend-matrix.md`：H3 / Flow / Blender 选型与 bake-off。
- `references/prompt-templates.md`：推文原文提示词 + 镜头语法 + 具体质感词库。
- `references/aerial-fpv-craft.md`：航拍/FPV 三条高质感路线、6 条硬标准与翻车修法。
- `references/keyframe-inspection.md`：G1 关键帧分级检视矩阵、6 项维度与趁热微调。
- `references/china-data.md`、`data-sources.md`、`blender-city.md`。
- `references/keyframe-interpolation.md`：v2v 不可用时的关键帧插值兜底。
- `references/v2v.md`：H3 ComfyUI v2v/ref2va 实验模式、通道对比、验收与授权。
- `references/ffmpeg.md`：交叉淡化、混音、响度、抽帧、QA 配方。
- `references/tts.md`、`bgm.md`、`hyperframes.md`：配音、配乐、包装。
- `references/pipelines.md`：逐步命令与成本账。
- `references/colab-cli.md`、`colab-gpu-matrix.md`、`colab-recipes.md`、`colab-pitfalls.md`：GPU 执行层。
- `references/templates/`：导演方案 + 八个项目模板（含 i2v、v2v、Hyperframes）。
- `scripts/`：doctor、能力探测、导演/分镜/契约校验、assemble、关键帧与 `inspect_keyframes.py`、OSM 覆盖、混音、TTS 包装、超分/补帧包装、`colab_transfer.py` 分片传输、Colab 兜底关机、Hyperframes 渲染、FFmpeg QA。
- `scripts/colab/`：在 Colab 上运行的 GPU 脚本（含 `blender_render.py`、`realesrgan_upscale.py`、`rife_interpolate.py` 等）。
- `tests/test_contract.py`：契约与模板 schema 校验。
