---
name: ni-colab-rent
description: 用 Colab CLI 租用、抢占、核验或释放 Google Colab GPU 会话。适用于循环抢 L4 24GB 和 A100、排查申请超时和确认停机计费。只管理机器，不执行用户工作负载。
---

# 租用 Colab GPU

只查状态或询问方法时，不创建或停止会话。申请前核对已有的算力消耗授权、机型和预算。抢机只申请可用容量，不抢停已有会话。

## 连接与查重

在同一个 PowerShell 7 进程中配置代理并预热端点。示例使用本机 7890 端口，按实际代理调整，已有可用配置时沿用。预热失败先排查连接，不把网络错误当作缺卡。

```powershell
$ErrorActionPreference = 'Stop'
$env:HTTPS_PROXY = 'http://127.0.0.1:7890'
$env:HTTP_PROXY = $env:HTTPS_PROXY
curl.exe -sS -I --max-time 15 -x $env:HTTPS_PROXY https://colab.clients6.google.com/
if ($LASTEXITCODE -ne 0) { throw 'Colab 端点连接失败' }
colab sessions
colab usage
```

记录原有会话和消耗速率。若查询失败，先恢复查询。为新申请选一个未占用的 `$name`，例如 `$name = 'gpu-' + [guid]::NewGuid().ToString('N').Substring(0,8)`。重试沿用同一名称。

## 循环抢机

1. 默认每轮依次申请 **L4 24GB → A100**，只租一台。先执行 `colab new -s $name --gpu L4`，再按下条规则决定是否执行 `colab new -s $name --gpu A100`。用户限定机型时只循环申请指定机型。
2. 任一申请成功立即退出循环并验机。仅在返回 503 或明确缺卡且经 `colab sessions` 确认未分配后，才尝试下一机型。整轮缺卡时按服务端要求等待，未指定间隔则逐轮退避，再从首选机型开始。不要自动改用其他机型。
3. 超时、断连或响应不明时，先查 `colab sessions` 和 `colab status -s $name`。已分配就核验该会话，状态不明则报告可能仍在计费，不重复创建。认证、权限、额度或余额问题直接报告，不换卡重试。
4. 为 CLI 调用设置有限超时。临时查询失败可退避重试，每次申请前检查停止条件，用户取消、到达约定期限、触及预算上限或额度耗尽时停止申请。不要用 `colab restart-kernel` 恢复连接。

## 验机与交接

用 `colab status -s $name` 核对会话，再把以下探针保存为本地临时 Python 文件，用 `colab exec -s $name -f $probePath --timeout 30` 执行。

```python
import subprocess

subprocess.run(["nvidia-smi"], check=True)
subprocess.run(["df", "-h", "/content"], check=True)
```

核对实际 GPU 型号是否与本次申请一致，L4 应为 24GB 规格。记录实测显存、驱动报告的 CUDA 版本和可用磁盘。用 `colab usage` 查询账户消耗速率。交接时报告会话名、实测配置、申请轮次和当前计费状态。只租机时保留已验收的会话，明确由谁停机并给出带实际会话名的停止命令。不要自行启动业务任务。

## 释放与复核

从申请开始用 `try/finally` 管理本次会话。验机失败、取消或未能交接时，在 `finally` 中清理已确认属于本次的新会话。若由调用方接管，调用方应在使用结束或异常退出时立即执行同样的清理。单独要求停机时只操作指定目标。

```powershell
colab stop -s $name
colab sessions
colab usage
```

确认目标已消失。没有其他会话时，核对 `No active sessions found on server.` 和 `Usage rate: 0.00/hr`。有其他会话时对照申请前的记录，不为归零执行全停。停机或复核失败时报告会话名、未确认项和可能持续的消耗，不宣称已停费。
