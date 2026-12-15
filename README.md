# ni-skill

中文 | [English](./README.en.md)

**个人技能工具箱，让 AI Agent 帮你处理日常工作与创作。**

用于 Codex、Claude Code、OpenCode 等 AI Agent，收集我在资料整理、学习研究、写作、产品架构和视觉创作中使用的技能。按任务取用，每个技能都能独立调用。

## 先用起来

安装后，在对话中指定技能、目标和材料：

| 想做什么 | 可以这样说 |
|---|---|
| 深化任务 | 用 be-ambitious 深化这个任务，明确原始材料、专业方法和外部验收标准，先重写提示词 |
| 整理资料 | 用 ni-video2md 把这个公开视频转成 Markdown：〈链接〉 |
| 找电子书 | 用 ni-book-downloader 按书名下载电子书，先确认要文字版还是 PDF |
| 学习陌生领域 | 用 ni-fde-copilot 读这些资料，先出学习蓝图，确认后再写指南 |
| 设计产品架构 | 用 ni-design-with-docs，基于这些需求和资料形成可评审的架构基线 |
| 写一篇文章 | 用 ni-article-workflow 写一篇 Agent 工程实践文章，先确认研究结论与大纲 |
| 做一张海报 | 用 ni-poster，把这句话做成极简纸刊风格海报：〈文案〉 |
| 重构一张照片 | 用 ni-poster r，把这张旅行照重构成克制的超现实电影画面：〈照片〉 |
| 做金属光影动效 | 用 ni-picarts，把这张图做成浅浮雕金属擦拭互动网页，先做一张样片：〈图片〉 |
| 把方案讲清楚 | 用 ni-explain 把这段技术方案写清楚，去掉万能动词和含糊词 |
| 做一本文献可追溯的书 | 用 ni-poetry-book 把诗词、史料或 Markdown 文章排成可重建 PDF |
| 做王虹手写风演示 | 用 ni-wanghong-handwritten-style，按指令输出 PPT、视频或两者 |
| 做动态架构图 | 用 ni-live-panel 生成可单步播放、编辑文字的网页，也可输出 MP4 |
| 做风格化视频 | 用 ni-video-flow 给这个题材先出导演方案和技术选型，和我对齐后再写分镜 |

## 安装

**Codex：**把下面这句话交给 Agent：

> 帮我从 https://github.com/ttttstc/ni-skill 安装 skills 到 ~/.agents/skills/；已有同名技能先检查，不直接覆盖。安装后告诉我哪些技能需要额外依赖。

只需要一个技能时，加上“只安装 be-ambitious”。安装后开启新会话。

**Claude Code：**

```text
/plugin marketplace add ttttstc/ni-skill
/plugin install ni-skill@ni-skill
```

**OpenCode：**把下面这句话交给 Agent：

> 帮我从 https://github.com/ttttstc/ni-skill 安装所需 skills 到 ~/.config/opencode/skills/；已有同名技能先检查，不直接覆盖。只安装 be-ambitious 时，请复制完整的 skills/be-ambitious 目录。

也可手动将本仓库 `skills/` 下所需的完整子目录复制到对应位置，保留附带的说明和许可证：

| Agent | 用户级目录 | 当前项目目录 |
|---|---|---|
| Codex | `~/.agents/skills/` | `.agents/skills/` |
| Claude Code | `~/.claude/skills/` | `.claude/skills/` |
| OpenCode | `~/.config/opencode/skills/` | `.opencode/skills/` |

安装后的结构应为 `<skills 目录>/<技能名>/SKILL.md`。具体目录约定见 [Codex](https://developers.openai.com/codex/skills)、[Claude Code](https://code.claude.com/docs/en/skills) 和 [OpenCode](https://opencode.ai/docs/skills/) 官方文档。

依赖按需配置：网页抓取需要 Node.js 与浏览器；本地视频转写需要 Python 和 Whisper 等工具；微信草稿推送需要公众号凭证；3D 建模需要图像生成与图生 3D 服务；ni-picarts 需要图像生成，金属浮雕互动流程另需 Python（Pillow、NumPy），自动浏览器验收需要 Node.js 和 Playwright。具体配置见各技能文档。
ni-poetry-book 需要 LaTeX、Ghostscript 和本机提供的 Anthropic Serif 英文字体，中文字体随包附带；ni-wanghong-handwritten-style 需要浏览器，视频模式还需 Node.js、ffmpeg 和 ffprobe，并附带手写字体；ni-live-panel 需要 Python、Chrome/Chromium 和 ffmpeg，Windows 原生运行另需 websocket-client。详细依赖与平台限制见各技能文档。
ni-video-flow 需要 ffmpeg/ffprobe、Python（Pillow、PyYAML）；生成走 Google Flow（gflow-cli）或 Google Colab（google-colab-cli，需要 Google AI 订阅附带的 CU）。Colab 侧可选安装 FlashVSR+、ComfyUI + MiniMax H3、CosyVoice2、ACE-Step。HTML 动效/字幕/包装模式另需 Node.js 22.19+、npx 和 Hyperframes（Apache-2.0，本地渲染免费）。详细配方与选卡见技能文档。

## 按场景选工具

| 场景 | 技能与用途 |
|---|---|
| 云端算力 | [ni-colab-rent](./skills/ni-colab-rent/SKILL.md)：租用 Colab GPU，按 L4 24GB → A100 的顺序循环抢机，支持验机和停机计费核对 |
| 任务深化 | [be-ambitious](./skills/be-ambitious/SKILL.md)：保持任务目标与范围，明确专业做法、原始材料、具体工具和外部验收，用动作与预期效果重写提示词；[安装与来源](./skills/be-ambitious/README.md) |
| 资料整理 | [ni-url2md](./skills/ni-url2md/SKILL.md)：网页转 Markdown；[ni-video2md](./skills/ni-video2md/SKILL.md)：公开视频本地转写；[douyin-bulk-transcript-exporter](./skills/douyin-bulk-transcript-exporter/SKILL.md)：抖音博主逐字稿批量归档；[ni-book-downloader](./skills/ni-book-downloader/SKILL.md)：按书名下载电子书，严格区分文字版与 PDF |
| 学习与研究 | [ni-fde-copilot](./skills/ni-fde-copilot/SKILL.md)：专业资料学习蓝图与指南；[ni-unknown-first](./skills/ni-unknown-first/SKILL.md)：识别未知与下一步；[ni-research](./skills/ni-research/SKILL.md)：深度研究、讨论结论与文章大纲 |
| 产品与架构 | [ni-design-with-docs](./skills/ni-design-with-docs/SKILL.md)：产品架构基线；[think-like-architect](./skills/think-like-architect/SKILL.md)：首层架构决策 |
| 写作与表达 | [ni-radar](./skills/ni-radar/SKILL.md)：选题推荐；[ni-writer](./skills/ni-writer/SKILL.md)：文章写作；[ni-book-writer](./skills/ni-book-writer/SKILL.md)：书稿与章节；[ni-tech-report](./skills/ni-tech-report/SKILL.md)：技术汇报；[ni-explain](./skills/ni-explain/SKILL.md)：讲清楚（技术方案/汇报）；[ni-readme-guide](./skills/ni-readme-guide/SKILL.md)：中英文 README；[ni-poetry-book](./skills/ni-poetry-book/SKILL.md)：诗词、史料和技术文章排成可校验 PDF 书籍 |
| 文章处理 | [ni-inspect](./skills/ni-inspect/SKILL.md)：发布前检查；[ni-formatter](./skills/ni-formatter/SKILL.md)：排版；[ni-article-image-gen](./skills/ni-article-image-gen/SKILL.md)：配图提示词；[ni-draft](./skills/ni-draft/SKILL.md)：推送微信草稿箱 |
| 视觉创作 | [ni-poster](./skills/ni-poster/SKILL.md)：ZINE 风格海报与纪实照片超现实重构（五种模式）；[ni-picarts](./skills/ni-picarts/SKILL.md)：金属浅浮雕、东方色域地景海报、照片厚涂微景观海报；[ni-3d-model](./skills/ni-3d-model/SKILL.md)：多视图审核与带纹理 GLB 生成验收；[ni-wanghong-handwritten-style](./skills/ni-wanghong-handwritten-style/SKILL.md)：王虹手写风 PPT 或视频；[ni-live-panel](./skills/ni-live-panel/SKILL.md)：可单步播放、编辑文字的动态架构图；[ni-video-flow](./skills/ni-video-flow/SKILL.md)：用 rea-video 拆解参考片并规划复刻，按镜头选择 Colab 直出、MiniMax H3 或 Google Flow，支持名画、航拍、FPV、转台、长片和 Hyperframes 包装 |

需要串联文章生产时，用 [ni-article-workflow](./skills/ni-article-workflow/SKILL.md) 从选题、研究和大纲推进到初稿，支持断点续跑。默认先确认研究结论、大纲和写作授权；审稿、配图、排版与推送草稿箱另行调用。

## License

[MIT](./LICENSE)
