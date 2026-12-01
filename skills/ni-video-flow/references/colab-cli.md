# google-colab-cli 命令手册

## 安装与验证

```bash
uv tool install google-colab-cli
# 或
pip install google-colab-cli

colab version
colab help
```

macOS / Linux / Windows 均可运行；本文命令在 Windows 的 Git Bash 与 PowerShell 下都可用。

## 认证

```bash
colab usage
```

首次执行会打印 Google OAuth 链接。在浏览器选中有 CU 余额的账号，勾选：

1. Google 云端硬盘（`drive.file`）
2. Colab 资源
3. Google Cloud 数据与电子邮件地址

三个都勾，缺一个会报 401。授权码粘回终端。

也可用 ADC：

```bash
gcloud auth application-default login \
  --scopes=openid,https://www.googleapis.com/auth/cloud-platform,https://www.googleapis.com/auth/userinfo.email,https://www.googleapis.com/auth/colaboratory
colab --auth adc <command>
```

## 会话

| 命令 | 用途 |
|---|---|
| `colab new -s NAME --gpu L4` | 新建命名会话 |
| `colab sessions` | 列出活动会话 |
| `colab status -s NAME` | 查看状态 |
| `colab restart-kernel -s NAME` | 重启 kernel |
| `colab stop -s NAME` | 停止并释放 |
| `colab url -s NAME --open` | 获取/打开网页 |
| `colab logout` | 清除本地认证 |

GPU 选项：`T4`、`L4`、`G4`、`H100`、`A100`；TPU：`v5e1`、`v6e1`。`--high-mem` 需 Pro/Pro+，L4 忽略。

## 执行

```bash
# 一次性：新 VM → 运行 → 销毁
colab run --gpu L4 script.py

# 保留 VM 以便排查
colab run --gpu L4 --keep script.py

# 命名会话内执行本地脚本
colab exec -s NAME -f script.py

# stdin
echo 'print("hi")' | colab exec -s NAME

# REPL / SSH
colab repl -s NAME
colab ssh -s NAME
```

`colab exec --timeout 0` 表示不超时；**长任务不要用它干等**，用“远端后台 + 状态文件 + 本地短轮询”。

## 文件

```bash
colab ls -s NAME /content
colab upload -s NAME local.bin /content/local.bin
colab download -s NAME /content/out.mp4 ./out.mp4
colab rm -s NAME /content/old.bin
```

> `colab upload` 对 >15 MB 文件在代理环境下容易超时，见 `pitfalls.md` 的分片方案。

## 包与工具

```bash
colab install -s NAME torch transformers
colab drivemount -s NAME
colab auth -s NAME
colab log -s NAME -o execution_log.md
```

## 抢卡前先问

每次开 Colab 前先问用户抢哪类机器，脚本不自动选：

```bash
python scripts/acquire_gpu.py --task h3 --recommend
python scripts/acquire_gpu.py --session video --task h3 --gpu A100
python scripts/acquire_gpu.py --session video --task smoke --gpu T4
```

- H3：A100 80GB → 768p；L4 24GB → 544p；L4 16GB 不可用；T4 拒绝。
- 冒烟：T4 15GB 可以用；Blender/ffmpeg/probe 都行。
- 超分/Blender：L4 24GB 优先；A100 贵，T4 只适合小片段。
- 用户没选之前不 `colab new`。

## 兜底关机

每个命名会话都必须配一个本地 watchdog。主流程正常结束会 stop；watchdog 负责主流程崩溃、本地休眠、WebSocket 断开的情况：

```bash
python scripts/colab_guard.py \
  --session video \
  --max-minutes 120 \
  --heartbeat /tmp/ni-colab-heartbeat \
  --stale-minutes 10 &
```

- `--max-minutes`：硬上限，到了就 `colab stop`。
- `--heartbeat`：主流程每轮轮询前 `touch` 一次；超过 `--stale-minutes` 没更新，视为主流程已死，自动 stop。
- `--grace-minutes`：心跳文件一直没出现时的宽限（默认 5 分钟）。
- 正常结束时：先 terminate watchdog，再 `colab stop`，然后 `colab sessions` 确认没有残留。

`scripts/upscale_via_colab.py` 和 `scripts/tts_narrate.py` 已经内置这个 watchdog；自己写脚本时照上面的模式加。

## CU 与费用

```bash
colab usage
colab pay
```

`colab usage` 显示当前余额和使用率；`colab pay` 打开订阅页。停机后 CU 可能延迟入账，30 分钟后复查。

## 环境变量

| 变量 | 用途 |
|---|---|
| `COLAB_CLI_RETRY_BACKOFF=1` | 卡型缺货时快速失败，便于回退 |
| `COLAB_CLI_OAUTH_CONFIG` | 自定义 OAuth 客户端配置 |
| `--config` | 自定义会话状态文件 |

## 已知限制

- 同型号并发：Ultra 可双开 L4；Pro 同型号双开常见 412。
- 空闲回收：长时间不执行内核代码会被回收；大文件传输时先让远端跑起来。
- Windows 下路径分隔符用 Git Bash 的 `/c/...` 或 PowerShell 的 `C:\...` 均可。
