# Hyperframes：HTML 动效、字幕与包装层

## 它是什么

Hyperframes 是 HeyGen 开源的 AI 视频编辑器/框架（Apache-2.0，93k+ stars）：把 HTML、CSS、JavaScript、媒体和可 seek 动画渲染成**确定性 MP4**。渲染器用无头 Chrome 逐帧 seek，再用 FFmpeg 编码；同样输入得到同样输出。

仓库：https://github.com/heygen-com/hyperframes
要求：Node.js 22.19+、FFmpeg、Chrome/Chromium。本机已满足（Node 24.21、ffmpeg 8.0.1、npx 11.7）。

**不需要 Colab，也不占 CU/GPU**：Hyperframes 在你本机用无头 Chrome 逐帧渲染，再用 FFmpeg 编码。云渲染/分享是可选的 HeyGen 账号功能，不是 Colab。只有 H3、Blender 渲染、FlashVSR+、CosyVoice2、ACE-Step 这些才需要 Colab GPU。

## 适用场景

| 场景 | 为什么用它 |
|---|---|
| 说明片 / 科普 / 无脸 YouTube | 脚本 → HTML 动效 + 旁白 + BGM，改文字就能改片 |
| 产品发布 / 功能演示 / 网站转视频 | 从 URL 或录屏生成 launch video，标题/图表/转场可控 |
| 字幕、标题、角标、数据图表、UI 动效 | HTML/CSS 精确排版，比 ffmpeg drawtext 强得多 |
| 代码 diff / PR walkthrough / changelog | 动画代码块和 diff，适合技术内容 |
| 播客 / UGC 多机位剪辑 | 切人、清理声音、加字幕、加音乐 |
| Remake 一条参考视频 | `/reverse-any-video` 把参考片重建成可编辑项目 |
| 生成片段的后期包装 | 把 H3/Flow/Blender 片段作为 `<video>` 放进去，加标题/字幕/图表后统一渲染 |
| Figma / Remotion / Lottie 迁移 | 对应 skill 可把现有资产接进来 |

## 不适用场景

- 真实城市航拍、名画动起来、FPV 预演、生成式实拍素材：这些用 H3/Flow/Blender。
- 纯生成镜头：Hyperframes 不生成实拍画面，只做合成/动效/剪辑。
- 需要 GPU 的视频模型推理：Hyperframes 本地渲染不占 GPU。

## 快速开始

```bash
npx hyperframes init my-video
cd my-video
npx hyperframes preview     # 浏览器实时预览
npx hyperframes render      # 渲染 MP4
```

- `npx hyperframes skills update` 安装核心 skills（Claude Code/Codex/Cursor 等可用）。
- 云渲染/分享可选：`npx hyperframes cloud render`、`npx hyperframes share`；本地渲染免费。
- Studio app 支持 Windows/macOS/Linux；CLI 在 Windows 上也可用。

## 最小 composition

```html
<div id="stage" data-composition-id="launch" data-start="0" data-width="1920" data-height="1080">
  <video class="clip" data-start="0" data-duration="6" data-track-index="0"
         src="intro.mp4" muted playsinline></video>

  <h1 id="title" class="clip" data-start="1" data-duration="4" data-track-index="1">
    Launch day
  </h1>

  <audio data-start="0" data-duration="6" data-track-index="2"
         data-volume="0.5" src="music.wav"></audio>

  <script src="https://cdn.jsdelivr.net/npm/gsap@3/dist/gsap.min.js"></script>
  <script>
    const tl = gsap.timeline({ paused: true });
    tl.from("#title", { opacity: 0, y: 40, duration: 0.8 }, 1);
    window.__timelines = window.__timelines || {};
    window.__timelines.launch = tl;
  </script>
</div>
```

- `data-start` / `data-duration` / `data-track-index` 定义时间线。
- 动画必须可 seek：用 GSAP timeline、CSS animation、Lottie、Three.js、WAAPI 或自定义 frame adapter；不要依赖 `Date.now()`/`Math.random()`。
- 预览直接在浏览器打开 `index.html` 也可以。

## 与 ni-video-flow 的接法

### 模式 A：整片用 Hyperframes

适合说明片、launch video、字幕/图表为主的内容：

```
storyboard.md → HTML composition → npx hyperframes render → ffprobe
```

- 音频用 CosyVoice2 旁白 + ACE-Step BGM，导入 `assets/`。
- 画面可以是 HTML 动效、图表、UI、图片；不需要生成模型。

### 模式 B：生成片段 + Hyperframes 包装

适合 H3/Flow/Blender 出片后的后期：

```
H3/Flow/Blender 片段 → assets/clip_*.mp4
→ index.html 里按时间线摆放，加标题/字幕/图表/转场
→ npx hyperframes render → final.mp4
```

- 比 `assemble.py` 的交叉淡化更适合文字/字幕/图表多的片子。
- 简单硬切/交叉淡化仍用 `assemble.py`，别为简单拼接引入 HTML。

### 模式 C：Remake

用 Hyperframes 的 `/reverse-any-video` skill 把参考视频重建成可编辑项目，再替换素材/文案/品牌。

## 验收

- `npx hyperframes render` 退出码为 0；
- 找到输出 MP4，`ffprobe` 校验分辨率/帧率/时长/音频；
- 抽 6–8 帧拼图目检文字、字幕、logo 位置；
- 同样输入重渲染一次，确认输出一致（确定性）。

## 许可与成本

- Apache-2.0，本地渲染无按次费用。
- 云渲染/分享走 HeyGen 账号，按官方条款。
- Studio app 有免费计划；Pro 付费。
