# gflow-cli 命令手册

## 安装与认证

```bash
uv tool install gflow-cli
uv tool run --from gflow-cli playwright install chromium

gflow auth login --browser chrome
gflow auth status
gflow credits user
gflow capabilities
gflow models list
gflow doctor
```

gflow 驱动的是你自己已登录的 Flow 会话，消耗该账号的 Flow 积分；不是 Gemini API Key。

## 模型

| 类型 | 模型 | 别名 | 限制 |
|---|---|---|---|
| 视频 | Omni 1.2 Flash | `omni-1.2` / `omni-1.2-flash` | 15 秒，7 张参考图 |
| 视频 | Omni Flash 1.1 | `omni-flash` | 10 秒；2026-12-05 退役 |
| 视频 | Veo 3.1 Fast | `veo-fast` | 8 秒，3 张参考图 |
| 图片 | Nano Banana 2.1 | `nano2` | 10 张参考图 |

`gflow models list` 看当前账号可用模型。

## 清晰度选择

Flow 生成前必须让用户选 360p 或 720p，不默认替用户选：

```bash
python scripts/flow_quote.py --seconds 30 --compare
# 360p: 30 credits
# 720p: 90 credits
```

| 档位 | 费率 | 30 秒 | 适用 |
|---|---:|---:|---|
| 360p | 约 1 积分/秒 | 约 30 积分 | 草稿、批量试错 |
| 720p | 约 3 积分/秒 | 约 90 积分 | 精修、交付 |

选定后：

```bash
gflow video i2v --initial-frame start.png "prompt" --resolution 360p
# 或
gflow video i2v --initial-frame start.png "prompt" --resolution 720p
```

Flow 自产、≤10 秒的片子优先用 `gflow video upscale --scale 1080p`。费率是推文实测，实际以 `gflow credits user` 前后差值校准。

## 视频生成

```bash
# 文生视频
gflow video t2v "prompt" --model omni-1.2-flash --duration 10 --resolution 360p --aspect 16:9

# 图生视频：首帧
gflow video i2v --initial-frame start.png "prompt" --model omni-1.2-flash --duration 8 --resolution 360p

# 首尾帧
gflow video i2v --initial-frame start.png --end-frame end.png "prompt" --model omni-1.2-flash --duration 8

# 参考图
gflow video r2v --ref ref.png "prompt"

# 自动选择
gflow video generate "prompt" --initial-frame start.png
```

`omni-1.2-flash` 带尾帧最长 10 秒；不带尾帧最长 15 秒。

## 积分控制

```bash
gflow credits user
gflow video t2v "..." --max-credits 10
gflow video chain --dry-run
gflow video extend --dry-run
```

- 视频消耗积分；图片不计积分但计入每日图片配额。
- 每个错误带 `charged: yes | no | maybe`；已计费请求不自动重试。
- 360p 约 1 积分/秒，720p 约 3 积分/秒（推文实测，需用余额前后对比校准）。

## 后期

```bash
gflow video assemble        # 本地拼接，免费
gflow video upscale --scale 1080p
gflow video captions
gflow video transcribe
```

Flow 自产、≤10 秒的片子优先用 `gflow video upscale --scale 1080p`；非 Flow 源或 2K/4K 再上 Colab。

## 批量

```bash
gflow run batch.json
gflow movie run manifest.json
gflow run --resume
```

批量前先 `--dry-run`；失败用 `--resume` 补缺失行。

## 输出

默认在 `$GFLOW_CLI_OUTPUT_DIR`（通常是 `~/Downloads/gflow-cli`）。用 `--out-file` 指定精确路径，`--json` 取机器可读输出。

## 限制

- 无 v2v 子命令；只有 t2v/i2v/r2v。
- 部分 UI 功能需要 headed 浏览器。
- 不支持跨多个 Google 账号汇总积分。
- Google 未提供公开 Flow API；条款仍适用于你的账号。
