# 后端选型：H3 / Flow / Blender

## 角色

- **Blender**：不是生成模型，是“运镜和空间”的控制器。负责真实布局、相机路径、关键帧。
- **H3**：本地开源视频模型，图生视频、首尾帧、原生音频；L4 上 480p/544p；另有 experiment 的 `ref2va`/v2v 工作流。
- **Flow**：Google Flow 云端生成，积分制；gflow 支持 t2v/i2v/r2v，不支持 v2v。
- **Hyperframes**：不是生成模型，是“HTML/CSS/JS → 确定性 MP4”的动效/字幕/剪辑层；负责标题、字幕、图表、UI 动效、说明片、launch video、remake 和生成片段的后期包装。

## 决策树

```
需要精确运镜或真实空间布局？
├─ 是 → Blender
│   ├─ 招牌文字必须 100% 清晰 / 零 AI 盲盒 / 光追延时 → Blender L4 Cycles OptiX 硬渲直出（约 5 CU/960 帧）
│   ├─ 静帧底片 → i2v：H3（默认）｜Flow（备选）
│   └─ 视频底片 → H3 ComfyUI v2v（实验，需 probe）｜关键帧插值｜Blender 直出
└─ 否 → 直接生成
    ├─ 航拍/风景追求 4K 60fps 质感 → 低成本起草（544p/720p）→ 光流慢放 → L4 Real-ESRGAN(general-x4v3) + Practical-RIFE 60fps → 4K 母版 + 1080p Lanczos 交付
    ├─ 无审核/长片/音频/一致性 → H3 544p/768p
    ├─ 要 Flow 风格/精修 → Flow 720p
    ├─ 快速草稿 → Flow 360p
    ├─ 单图 → i2v（H3/Flow）
    ├─ 字幕/标题/图表/说明片/包装 → Hyperframes
    └─ 只有 T4 → H3 不生产：Flow 生成 ｜ Blender 关键帧 ｜ Hyperframes ｜ 等 L4/A100
```

## 对比

| 维度 | H3 on L4 | Flow | Blender | Hyperframes |
|---|---|---|---|---|
| 成本 | CU（0.28 CU/480p 段量级） | 积分（360p 1/秒，720p 3/秒；用户选） | CU（渲染时间） | 本地免费；云渲染另计 |
| 分辨率 | 480p/544p（L4） | 360p/720p | 任意 | 任意（HTML 画布） |
| 音频 | 原生音频 | 模型自带 | 无 | 可混入旁白/BGM |
| 审核 | 本地权重，无云端审核 | 有 | 无 | 无 |
| 控制 | 首尾帧、参考图 | 首尾帧、参考图 | 完全精确 | HTML/CSS 像素级 |
| 速度 | 冷启动约 5 分钟，之后快 | 提交即排队 | 逐帧渲染 | 无头 Chrome 逐帧 |
| 适合 | 长片、无审核、音频、批量 | 草稿、精修、风格 | 真实布局、精确运镜 | 字幕/标题/图表/说明片/包装 |

## bake-off（首个项目必做）

同一张关键帧、同一提示词、同一时长：

1. H3 544p 生成 1 段 5 秒；
2. Flow 360p 生成 1 段 5 秒；
3. 可选 Flow 720p 生成 1 段 5 秒；
4. 比较：构图、运动、细节、人脸/文字、音频、耗时、成本；
5. 记录结论到项目 `bakeoff.md`，再定主后端。

不凭感觉选。bake-off 的样片也算 G2 的一部分，给用户看。

## 成本换算

- L4：2.33 CU/hr；Pro 200 CU/月 ≈ 86 L4 小时。
- Flow Pro：1,000 积分/月；30 秒 360p 约 30 积分，30 秒 720p 约 90 积分。
- 一条 30 秒片子：H3 生成约 1 CU，超分约 0.3–0.5 CU，TTS/BGM 约 0.1–0.3 CU；合计约 1.5–2 CU。
- Flow 360p 草稿约 30 积分；720p 精修约 90 积分。

## 不做

- 不做 Flow UI 手动 v2v。
- 不做 Omni 1.2 Flash 付费 API。
- 不在 L4 上跑 H3 768p。
- 不用 A100 跑 Blender Cycles。

## v2v 的边界

- gflow：无 v2v。
- Flow UI：能，但需要手动网页操作，排除。
- Omni `edit`：能，但付费，排除。
- H3 ComfyUI：`v2v` / `rv2v`，用 `ref2va` UNET；实验模式，见 `v2v.md`。首次必须 probe 显存、ComfyUI 版本和工作流。
