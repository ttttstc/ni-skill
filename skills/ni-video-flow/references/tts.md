# 本地配音

## 默认：CosyVoice2-0.5B

- 许可证：Apache-2.0（代码与模型卡），可商用。
- 能力：9 种语言（中英日韩德西法意俄）+ 18 种以上中文方言；零样本克隆；instruct 控制情感/语速/音量。
- 体量：0.5B；L4 轻松跑，本地 CPU 慢但可用。
- 部署：见 `references/colab-recipes.md`。

## 备选

| 模型 | 许可证 | 适用 |
|---|---|---|
| GPT-SoVITS | MIT | 1 分钟样本克隆个人音色，中英日韩粤 |
| IndexTTS2 | Bilibili 模型许可，商用需联系官方 | 情感/时长控制强；商用慎用 |
| Fish Speech | 需查具体版本 | 多语言音色克隆 |
| F5-TTS | MIT | 多语言零样本，稳定 |

## 调用模式

### 零样本克隆

```python
cosyvoice.inference_zero_shot(text, prompt_text, prompt_wav)
```

- `prompt_text` 是参考音的文字；必须与音频一致。
- 参考音 3–10 秒，干净人声，无背景音乐。

### Instruct（方言/情感/语速）

```python
cosyvoice.inference_instruct2(text, '用四川话说这句话<|endofprompt|>', prompt_wav)
cosyvoice.inference_instruct2(text, '用温柔、克制的语气说<|endofprompt|>', prompt_wav)
```

### 跨语种

```python
cosyvoice.inference_cross_lingual('<|en|>English text ...', prompt_wav)
```

语言标签：`<|zh|>`、`<|en|>`、`<|ja|>`、`<|yue|>`、`<|ko|>`。

## 流程

1. 文案按句切分（中文 20–40 字/句；英文 15–30 词/句）。
2. 生成 5 秒样音，G0 给用户确认。
3. 全片逐段生成；每段命名 `voice_001.wav`…
4. 拼接；统一采样率 24/48 kHz、单声道/立体声。
5. 与人声/BGM 混音，见 `bgm.md`。

## 时长控制

- 先按文案生成，再用 ffmpeg `atempo` 微调 ±5–10%；大幅变速会失真。
- 与镜头对齐时，优先改文案长度，不改语速。
- 多语言版本分别生成，不跨语种克隆同一句。

## 质量检查

- [ ] 没有吞字/重复；
- [ ] 参考音色一致；
- [ ] 情感与画面匹配；
- [ ] 响度统一（约 -16 LUFS 旁白）；
- [ ] 无爆音/齿音；必要时用 ffmpeg `highpass=f=80` 和 `deesser`。

## 许可

- CosyVoice2：Apache-2.0，商用保留署名。
- GPT-SoVITS：MIT。
- IndexTTS2：Bilibili 许可，商用联系官方。
- 声音克隆需取得被克隆人授权；不模仿在世公众人物。
