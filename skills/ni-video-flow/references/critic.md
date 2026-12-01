# 独立 critic：样片与成片评审

## 规则

1. **写的人不审自己**：critic 必须是干净上下文的 subagent，只读产物和契约，不参与生成。
2. **先看契约再看片**：读 `storyboard.md`、`shot-plan.json`、`asset-manifest.csv`、`edit-map.csv`，知道「应该是什么」。
3. **最多 2 轮打回**：每轮只改一个变量；第 3 轮仍不过，停止并报告，不硬发。
4. **覆盖率分开报告**：抽帧、连续播放、听审、技术检查各覆盖了什么；没看/没听就明说。
5. **硬失败一票否决**：出现硬失败直接 `reject`，不靠平均分救。

## 8 项评分（每项 0–10）

| 项 | 看什么 |
|---|---|
| 1 叙事/信息 | 每镜是否推进；观众是否看懂；有没有为炫技而炫技 |
| 2 构图/主体 | 主体是否清晰；建筑/角色是否漂移；景别是否有变化 |
| 3 运动/物理 | 运镜是否连贯；有无跳变、闪烁、穿模、速度突变；航拍是否过快发飘（偏快优先单变量 `0.75x minterpolate` 修正）；60fps 补帧在瀑布/水面处有无果冻重影 |
| 4 一致性 | 人物/服装/光线/色调是否跨镜一致 |
| 5 文字/UI | 字幕/标题/图表是否可读；无错字、遮挡、抖动 |
| 6 音频 | 旁白清晰；BGM 不抢；响度合理；无爆音、静音、不同步 |
| 7 技术 | 分辨率/帧率/时长/黑帧/冻结/帧数/编码 |
| 8 交付 | 比例/平台规范/水印/版权/credit |

## 硬失败

- 文字错、乱码、字幕遮挡主体；
- 主角/建筑/产品身份漂移，或与参考不一致；
- 明显穿模、闪烁、肢体畸变；
- 黑帧/冻结 > 1 秒；
- 音频削波、爆音、整段静音、明显不同步；
- 水印、未授权素材、错误 logo；
- 事实错误或误导性表述。

## 负向清单

出现以下词或做法，直接扣分或打回：

- 「电影感」「高级感」「氛围感」等空词，没有具体镜头/光线/材质支撑；
- 假 dashboard、假 UI、无意义 HUD；
- 霓虹堆砌、无因果动效；
- 文字压在脸上/关键动作上；
- 镜头为了动而动，没有信息或情绪推进；
- 城市低空街景无任何车流/电车/行人（死城），或地面呈干瘪无反射塑料质感；
- 高密度商业街全幅面强锐化导致边缘招牌大片乱码（未用边缘浅景深或 Blender 硬渲）；
- 用 AI 味明显的 morph 过渡；
- 未标注的模拟数据/虚构数字。

## 输出 JSON

```json
{
  "verdict": "pass",
  "scores": {"narrative": 8, "composition": 8, "motion": 7, "consistency": 8, "text": 9, "audio": 8, "technical": 9, "delivery": 9},
  "hard_fails": [],
  "top_issues": [
    {"shot": "s2", "issue": "转角处建筑轮廓漂移", "fix": "缩短 s2 段长到 4 秒，重渲首尾帧"}
  ],
  "single_change": "只把 s2 段长从 5 秒改到 4 秒，其他不动",
  "coverage": {"frames": true, "playback": true, "listen": true, "technical": true}
}
```

`verdict`：

- `pass`：无硬失败，8 项均 ≥ 7；
- `revise`：无硬失败，但有 1–2 项 < 7；进入下一轮，只改 `single_change`；
- `reject`：任一硬失败，或 2 轮后仍不过。

## 评审流程

```
读契约 → 抽帧看静态 → 连续播放看运动 → 听音频 → 跑 qa_check.py
→ 打分 + 硬失败 → 输出 JSON
→ 若 revise：只改 single_change → 重跑样片 → 第二轮
→ 若 pass：进入批量/交付
→ 若 reject：停止，报告问题和建议
```

## 工具

- `python scripts/keyframe_sheet.py --video sample.mp4 --count 8 --out sheet.png`
- `python scripts/qa_check.py --video sample.mp4 --expected-duration ... --expected-fps ... --require-audio`
- 连续播放必须人工/视觉模型看，不只看抽帧。
- 听审必须实际听，不只看波形。
