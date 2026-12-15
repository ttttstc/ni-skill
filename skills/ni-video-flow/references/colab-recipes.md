# Colab 配方

## Blender 渲染

### 方案 A：bpy 模块

```python
# probe：确认 bpy 可用
import bpy
print(bpy.app.version_string)
```

`pip install bpy` 需要与 Colab Python 版本匹配。失败则用方案 B。

### 方案 B：官方 tarball

```bash
wget -q https://download.blender.org/release/Blender4.5/blender-4.5.9-linux-x64.tar.xz
tar -xf blender-4.5.9-linux-x64.tar.xz
./blender-4.5.9-linux-x64/blender -b scene.blend -o /content/frames/#### -F PNG -f 1
```

### 渲染要点

- 大型工程（>100 MB 资产/贴图）直接在 Colab 机房 `git clone --depth 1` 并云端导出，冷启动仅约 1 分钟，不要在本地导出后走慢速上传。
- 先在本地 `文件 → 外部数据 → 打包资源`，否则上云贴图丢失，渲染出粉色材质；探针帧用 `scripts/inspect_keyframes.py` 自动检测洋红缺贴图。
- T4 必须 `--denoiser oidn`；默认 optix 会以 rc=1 崩溃。
- Cycles + OptiX + OIDN；先跑第 1 帧（或白天+夜景双帧探针，0.07–0.21 CU），发现光比偏暗趁热在同会话调参再跑满；采样 32–96 按测试。
- 只渲染关键帧时用 `-f 1,31,61,90` 或 Python 脚本设置帧。
- 整段 Cycles OptiX 硬渲直出（模式 B）：用 `scripts/colab/blender_render.py --blend scene.zip --start 1 --end 960 --engine CYCLES --device OPTIX --denoiser oidn --resume --out /content/frames`（支持 `--resume` 断点续渲，已存在非空帧自动跳过），拉回本地后用 `ffmpeg -framerate 24 -i frame_%04d.png` 合成并配音。
- 输出后用 `ffprobe`/文件数校验帧数。

## FlashVSR+ 超分

```bash
git clone https://github.com/OpenImagingLab/FlashVSR_Plus.git
cd FlashVSR_Plus
python3.10 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install -e . --no-deps
```

权重放到：

```text
ckpts/
├── turbo/{dit.safetensors,lq_proj_in.safetensors}
├── base/{dit.safetensors,lq_proj_in.safetensors}
├── TCDecoder.ckpt
└── Wan2.1_VAE.pth          # 仅 VAE decoder 需要
prompt_tensor/posi_prompt.pth
```

运行：

```bash
python -m inference.run_stream \
  --input in.mp4 --mode turbo \
  --output out.mp4 \
  --height 1152 --width 2048
```

- 输入宽高必须能被 128 整除。16:9 用 2048×1152；9:16 用 1152×2048；4K 用 3840×2176（约 16:9）。
- 2K（`2560×1440`）实测基线：`Turbo TC2`（`--temporal-compression 2`）在 L4 22.5 GB 上峰值显存 `19.05 GB` 零 offload；2× L4 并行吞吐 `0.534 fps` 比单卡 A100 快 20% 且省 62% 算力（单账号上限 2 台 L4）。
- 边界规则：Google Flow 自产 ≤10 秒片源升 1080p 优先用 `gflow video upscale --scale 1080p`（先确认当前账号报价）；非 Flow 片源或 2K/4K 再上 Colab。
- 大运动视频 `--temporal-compression 2` 或 `1`。
- 长视频 `--decode-every 28` 降显存。
- CLI 会保留输入帧率和音频。

## Real-ESRGAN 超分

支持默认逐帧 PNG 或 **rawvideo 管道直出 MP4**（推荐用于 4K 长片，避免中间 PNG 撑爆 Colab 磁盘；`h264_nvenc` 不可用时自动回退 `libx264`）：

- `--model x4plus`：通用强质感（`RealESRGAN_x4plus.pth`）；
- `--model general-x4v3`：更锐利的风景/纹理/建筑细节（`realesr-general-x4v3.pth`），配合 `--target-width 3840 --target-height 2160` 直出 4K；
- `--deliver-1080p out_1080p.mp4`：同时从 4K Lanczos 下采样输出社媒抗压 1080p 版。

```bash
pip install realesrgan
# 常见 torchvision 兼容补丁（scripts/colab/realesrgan_upscale.py 已内置）
python - <<'PY'
import sys, types
import torchvision.transforms.functional as F
m = types.ModuleType("torchvision.transforms.functional_tensor")
m.rgb_to_grayscale = F.rgb_to_grayscale
sys.modules["torchvision.transforms.functional_tensor"] = m
PY
```

流程：`读取源帧 → Real-ESRGAN FP16 增强 → rawvideo 管道直喂 ffmpeg（保留原音频）`。脚本见 `scripts/colab/realesrgan_upscale.py`。

## Practical-RIFE 60fps 补帧

在 L4 上将 24fps/30fps 航拍补帧至 60fps（提升平移/推进丝滑度），并保留原环境音与片长；若 Practical-RIFE 未安装，自动回退 FFmpeg `minterpolate`：

```bash
python scripts/colab/rife_interpolate.py \
  --input master_4k_24fps.mp4 --output master_4k_60fps.mp4 \
  --target-fps 60 --deliver-1080p deliver_1080p_60fps.mp4
```

- 注意：瀑布飞沫、高速喷溅水花等高频随机纹理经 60fps 补帧后偶发局部果冻/重影，出片后务必抽帧目检瀑布与水面区域（见 `references/aerial-fpv-craft.md`）。

## ComfyUI + MiniMax H3

### 版本与节点

- ComfyUI 0.38/0.39 已内置 `comfy_extras/nodes_minimax_h3.py`。
- 也可用社区工作流（如 `JGRFW/comfyui-AICG3D` 的 `13.AICG3D_MiniMax H3 无限长视频短剧工作流.json`）。
- L4 上 480p/544p；768p 需要 A100 80GB。
- **L4 标准是 24GB（Colab 显示 22.5GB 可用）**；如果 `nvidia-smi` 只显示 16GB，那不是标准 L4，按 16GB 卡处理：H3 用 int8 + 低显存 offload/流式可以尝试 480p/544p，速度慢且需 probe；768p 不要想。
- **但按当前项目规则，L4 16GB 不算可用机器**：`acquire_gpu.py` 会 `colab stop` 并重抢；H3 只在 A100 80GB（768p）或 L4 24GB（544p）上跑。
- 16GB 卡跑 H3 有先例（openjutsu 在 RTX 4060 Ti 16GB 上跑 int8 流式），但不保证每台 Colab 都稳。
- 显存实测：768p 10 秒峰值约 45.2GB；111 秒 2K 长片 11 段峰值 80.78GB（98.6%）。
- Pro 不保证 24GB：有创作者只分到 16GB，开工前 `nvidia-smi` 看实际显存。

### 模型与权重

- H3 主模型、文本编码器（Qwen3-VL 50 层）、VAE、音频 VAE 按官方工作流要求放置。
- 权重总量约 55 GB；用 `aria2c -x 16 -s 16` 并行下载，实测冷启动可从 80 分钟降到 5 分钟。
- 权重目录以工作流 JSON 的 loader 节点为准；不要猜路径。

### 运行

1. 启动 ComfyUI：`python main.py --listen 127.0.0.1 --port 8188`（或后台）。
2. 打开官方/社区 H3 图生视频工作流，确认节点无缺失。
3. 用 `scripts/colab/comfyui_h3.py --workflow flow.json --prompt "..." --image start.png --output out.mp4` 提交。
4. 轮询 `/history`，完成后下载。

脚本不做“猜工作流”的事：工作流 JSON 必须由用户提供，脚本只负责注入图片/提示词、提交和取回。

## CosyVoice2 配音

```bash
git clone --recursive https://github.com/FunAudioLLM/CosyVoice.git
cd CosyVoice
# 按 README 建 conda/venv，安装 requirements
python -c "from modelscope import snapshot_download; snapshot_download('iic/CosyVoice2-0.5B', local_dir='pretrained_models/CosyVoice2-0.5B')"
```

调用：

```python
import sys
sys.path.append('third_party/Matcha-TTS')
from cosyvoice.cli.cosyvoice import AutoModel
import torchaudio

cosyvoice = AutoModel(model_dir='pretrained_models/CosyVoice2-0.5B')
for i, j in enumerate(cosyvoice.inference_zero_shot(text, prompt_text, prompt_wav)):
    torchaudio.save(f'out_{i}.wav', j['tts_speech'], cosyvoice.sample_rate)

# instruct：方言/情感/语速
for i, j in enumerate(cosyvoice.inference_instruct2(text, '用四川话说这句话<|endofprompt|>', prompt_wav)):
    torchaudio.save(f'instruct_{i}.wav', j['tts_speech'], cosyvoice.sample_rate)
```

- 参考音 3–10 秒，干净人声。
- 长文按句切分，逐段生成后拼接，避免一次过长。
- 样音 5 秒先给用户确认。

## ACE-Step 配乐

```bash
git clone https://github.com/ace-step/ACE-Step.git
cd ACE-Step
pip install -r requirements.txt
# 按 README 下载模型；8GB 显存可用 --cpu_offload
```

- 纯器乐：用 `Instrumental Styles` 标签，不填歌词。
- 时长：`Audio Duration` 指定秒数；Extend 左右扩展；Repainting 局部重绘。
- A100 1 分钟约 2–5 秒；L4 也能跑。
- 输出 WAV/FLAC，混音前统一采样率和响度。

## 文件传输

- 小文件（≤15 MB）：`colab upload/download`。
- 大文件（>15 MB）：用 `scripts/colab_transfer.py` 自动分片（1.5 MB 上传 / 4 MB 回传 + SHA-256 校验），先启动远端装模型再流式传，避免代理超时与空闲回收：

```bash
python scripts/colab_transfer.py upload --session video --local big_input.mp4 --remote /content/input.mp4
python scripts/colab_transfer.py download --session video --remote /content/output.mp4 --local ./output.mp4
```

- 能在云端 `git clone` 的仓库不要本地上传。
- 结果下载后做 `ffprobe` 或 SHA-256 校验。

## 关机

1. 正常结束：terminate watchdog → `colab stop -s NAME` → `colab sessions` 确认空 → `colab usage` 记账。
2. 异常结束：`finally` 里同样 stop；watchdog 在最大时长/心跳过期时兜底。
3. 明确保留：`--keep`；结果里写“会话仍在运行、继续计费”，并给出预计再关的时间。
4. 每天收工前跑一次 `colab sessions`，有残留就 stop。
