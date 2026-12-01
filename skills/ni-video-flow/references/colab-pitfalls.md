# Colab 实测坑与处理

## 1. 长任务用 `colab exec` 干等

**现象**：本地休眠或 WebSocket 断开后 CLI 永久卡住，`trap cleanup EXIT` 不触发，A100 空转一晚烧掉几十 CU。

**处理**：远端 `subprocess.Popen(..., start_new_session=True)` 后台跑，写 `DONE`/`FAILED` 状态文件；本地 `colab exec --timeout 45` 短轮询；`try/finally` 里 `colab stop`。再叠加一层 `scripts/colab_guard.py` watchdog：最大时长或心跳过期自动 stop，防止本地进程直接被杀。

## 2. 大文件单次上传

**现象**：`colab upload` 把文件 base64 后塞进单次 HTTP PUT；>15 MB 在代理环境超时，且传 25 分钟不跑内核会被空闲回收。

**处理**：1.5 MB 分片上传、4 MB 分片回传；开机 10 秒内先启动远端任务，再流式喂文件。

## 3. T4 上 Blender 默认 denoiser 崩溃

**现象**：`--denoiser optix` 在 Colab T4 上 rc=1。

**处理**：显式 `--denoiser oidn`；T4 用 Cycles + OptiX + OIDN。

## 4. L4 缺货 503

**现象**：`colab new --gpu L4` 重试 3 分钟后 503。

**处理**：`COLAB_CLI_RETRY_BACKOFF=1` 快速失败；回退 T4 或换时段；结果里报告实际卡型。

## 5. Blender 贴图丢失

**现象**：上云后渲染出粉色材质。

**处理**：本地 `文件 → 外部数据 → 打包资源`；或用 `bpy.ops.file.pack_all()`。

## 6. Pro 双开 L4 报 412

**现象**：同型号双开 L4 在 Pro 账号常见 412。

**处理**：单卡顺序跑；或 L4 + T4 混开；Ultra 账号实测可双开。

## 7. CU 延迟入账

**现象**：停机瞬间看到的 CU 比实际少；30 分钟后才结清。

**处理**：停机 30 分钟后复查 `colab usage`；报告最终值，不报停机瞬间值。

## 8. A100 跑 Blender 不划算

**现象**：A100 无 RT Core，Cycles 只比 L4 快约 15%，费率是 4.7 倍。

**处理**：Blender 用 L4；A100 只给 H3 768p、大显存 ComfyUI、长片。

## 9. H3 冷启动误判

**现象**：社区传“首次 80 分钟”；实际用 aria2c 16 线程拉 55 GB 权重约 5 分钟。

**处理**：`aria2c -x 16 -s 16`；权重目录按工作流 loader 节点；失败时看下载日志，不要重复整包下载。

## 10. 海报式结论

**现象**：把推文里的 CU 数字当成本次结果。

**处理**：只报本次 `colab usage` 前后差值；推文数字只作预算参考。

## 11. Pro 显存不保证

**现象**：以为 Pro 一定有 24GB，实际只分到 16GB，768p 直接 OOM。

**处理**：开工前 `nvidia-smi` 看真实显存；15–16GB 走 H3 480p 量化或 Blender T4；不要硬上 768p。
