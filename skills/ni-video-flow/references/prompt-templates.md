# 提示词模板

## 规则

1. 推文里已给出的提示词，**逐字复用，不改写**。
2. 模板只填占位符；不改结构。
3. 不写“电影感”“高级感”这类空词；写相机、光线、材质、声音。
4. 每条都带 `no text, no watermark` 和 `Ambient sound:`。
5. 生成前把最终提示词原文给用户看一遍，和 G0 一起确认。

## 穿越机/FPV 重绘（博文原文，逐字复用）

```text
Transform this 3D FPV drone previsualization into hyper-realistic cinema FPV racing drone footage blasting low at car-roof height down Central Hong Kong's skyscraper canyon at night, banking sharply around a turn and rocketing straight up the illuminated glass facade of Two IFC. Keep the exact fast FPV banked-roll camera motion, speed ramp, and building silhouettes — only replace the look with ultra-real glowing skyscrapers, dense neon Hong Kong signage, bright street traffic headlights, shimmering glass reflections, crisp night haze. Shot on DJI Avata cinema FPV drone, 24fps, no text, no watermark. Ambient sound: thrilling FPV aerodynamic wind whoosh, rapid speed rush past skyscrapers, distant urban traffic.
```

换城市/地标时，只替换 `Central Hong Kong`、`Two IFC` 和霓虹描述；`Keep the exact ...` 与 `only replace the look with ...` 结构不动。

## 城市航拍（参数化模板）

```text
Transform this 3D city previsualization into photoreal aerial drone footage of {city} at {time_of_day}. Keep the exact building layout, river, road network, and camera position. Replace only the look with realistic {lighting}, atmospheric haze, realistic materials and reflections. Shot on a cinema drone, 24fps, no text, no watermark. Ambient sound: {wind / distant traffic / city ambience}.
```

镜头语法：

| 镜头 | 描述 |
|---|---|
| 环绕 | slow orbit around {landmark}, keeping the skyline centered |
| 升起 | rising from street level past {gate/tower} into open sky |
| 俯视 | high-altitude top-down glide over {district}, slight forward tilt |
| 穿拱门 | pass through {arch/bridge}, camera stays level |
| 穿框揭示 | fly cleanly through {stone arch / overpass / iron bridge} to reveal {avenue / landmark} beyond |
| 穿树冠拉升 | glide between {autumn trees / forest canopy} and pull upward to reveal {red bridge / valley} |
| 高空下切贴街 | descend smoothly from wide rooftop corridor down to street level beneath {railway overpass} |
| 逆光特写 | close-up push-in around {golden statue / landmark spire} against warm sunset backlight with soft bokeh background |
| 前景视差掠过 | blurred {autumn ginkgo leaves / water spray droplets / tree branches} sweeping past the foreground lens edge |
| 贴地 | low glide at car-roof height along {road} |

## 自然峡谷 / 瀑布航拍（参数化模板）

```text
Smooth aerial drone glide {camera motion: low over emerald river / ascending past waterfall / pulling out through forest canopy} in {location} at {morning / golden hour}. Volumetric god rays piercing through mist and foliage, fine water spray catching subtle rainbow refraction, clear rippling river reflections, realistic wet basalt rock and moss textures. Shot on cinema drone, 24fps, no text, no watermark. Ambient sound: {rushing waterfall spray, gentle river current, wind through canyon leaves}.
```

## 高密度实景街区航拍（活体交通 + 防招牌乱码模板）

```text
Transform this 3D city previsualization into photoreal aerial drone footage of {district} in {season/time_of_day}. Keep the exact building layout, rooftop details, and camera motion. Populate the street with {moving elevated train / red double-decker buses / traffic headlights} and blurred {autumn leaves / street lamps} passing in the foreground. Keep center subject razor sharp with subtle tilt-shift shallow depth of field softly blurring peripheral signage, realistic wet asphalt reflections, warm low-angle sunlight and atmospheric haze. Shot on cinema drone, 24fps, no text, no watermark. Ambient sound: {passing train rumble, city traffic hum, light street wind}.
```

## 具体质感词库（替换空词用）

| 维度 | 具体可拍英文表达（严禁写 cinematic / high-end 等空词） |
|---|---|
| 光照与大气 | `low-angle golden hour backlight`, `volumetric god rays through mist`, `dusk-to-blue-hour lighting transition`, `crisp night haze` |
| 表面反射与细节 | `wet asphalt specular reflections`, `shimmering glass curtain wall`, `rooftop HVAC units and water tanks`, `waterfall mist rainbow refraction` |
| 前景视差与交通 | `blurred foreground ginkgo leaves sweeping past lens`, `moving commuter train crossing steel bridge`, `red double-decker buses and glowing tail-lights` |
| 光学与景深 | `center sharp focus with subtle tilt-shift bokeh on peripheral signs`, `shallow depth of field rim-lit close-up`, `smooth constant-velocity gimbal glide` |

## 名画动起来

```text
Animate this classical painting with a subtle cinematic {push-in / pan / pull-back} on {subject}. Keep the original brushstrokes, colors and composition unchanged. No new objects, no text, no watermark. Ambient sound: {museum room tone / wind / birds}.
```

- 4 段分别对应：全景、局部 A、局部 B、回到全景。
- 运动幅度小；名画的魅力在笔触，不要让 AI 重绘主体。

## 多镜头一致性

```text
{shot description}. Keep character identity, costume, hairstyle and lighting consistent with the reference images. Same color grade and film grain as previous shots. No text, no watermark. Ambient sound: { ... }.
```

## 负面约束

统一追加：

```text
no text, no watermark, no logo, no subtitles, no extra fingers, no warped faces, no flicker.
```

中文项目也保留英文负面约束，模型对英文约束更敏感。
