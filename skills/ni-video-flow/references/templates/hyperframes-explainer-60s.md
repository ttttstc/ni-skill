# T6 Hyperframes：说明片 / 字幕 / 包装

- 输入：文案或脚本、H3/Flow/Blender 片段、图片/图表、旁白、BGM。
- 输出：HTML composition + 确定性 MP4。
- 适合：说明片、launch video、字幕/标题/图表、代码 diff、PR walkthrough、UGC/播客剪辑、remake。
- 不适合：真实城市航拍、名画动效、FPV 预演、生成式实拍。

## 步骤

```bash
# 1. 建项目
npx hyperframes init video-project
cd video-project

# 2. 放素材
# assets/clip_01.mp4, assets/bgm.wav, assets/voice.wav, assets/logo.svg ...

# 3. 写 index.html：用 data-start/data-duration/data-track-index 排时间线
#    用 GSAP/CSS/Lottie/Three.js 做可 seek 动画

# 4. 预览
npx hyperframes preview

# 5. 渲染
npx hyperframes render

# 6. 验收
ffprobe -v error -show_entries format=duration -show_entries stream=codec_type,width,height,avg_frame_rate -of json out.mp4
```

## 与生成片段组合

```html
<div id="stage" data-composition-id="city" data-start="0" data-width="1920" data-height="1080">
  <video class="clip" data-start="0" data-duration="10" data-track-index="0"
         src="assets/city_s1.mp4" muted playsinline></video>
  <video class="clip" data-start="10" data-duration="10" data-track-index="0"
         src="assets/city_s2.mp4" muted playsinline></video>

  <h1 id="title" class="clip" data-start="0.5" data-duration="4" data-track-index="1">
    城市航拍
  </h1>
  <p id="caption" class="clip" data-start="10.5" data-duration="4" data-track-index="1">
    从街口升到云端
  </p>

  <audio data-start="0" data-duration="20" data-track-index="2" data-volume="0.4"
         src="assets/bgm.wav"></audio>
</div>
```

## 规则

- 动画必须可 seek：不要用 `Date.now()`、`Math.random()`、未绑定的 CSS transition。
- 文字与字幕用 HTML/CSS 排版，不烧进生成画面。
- 片段的尺寸/帧率统一；Hyperframes 负责合成，不负责把 544p 变 1080p（超分仍走 FlashVSR+）。
- 简单硬切/交叉淡化用 `assemble.py`；需要标题/字幕/图表/UI 动效才用 Hyperframes。
- 渲染后必须 ffprobe + 抽帧目检。
