# Blender 城市场景

## 目标

用真实地理数据搭一个“底片”场景：地形、卫星贴图、建筑体块、相机路径。它不追求电影级材质，追求布局和运镜准确。

## 步骤

### 1. 准备数据

- bbox：`south,west,north,east`。
- OSM：建筑、道路、水系。
- DEM：Copernicus 30m 或 AWS Terrarium。
- 卫星：Esri World Imagery 或天地图。

### 2. 导入 Blender

- 安装 BlenderGIS（GPL-3.0）。
- `GIS → Import → Georeferenced raster` 导入 DEM，生成地形。
- 同一面板导入卫星图，贴到地形上。
- `GIS → Import → OpenStreetMap` 导入建筑；或用 osmium/ogr2ogr 转 GeoJSON 后自定义脚本挤出。

### 3. 建筑高度

优先级：

1. `height`（米）；
2. `building:levels` × 3 m；
3. 按面积/类型推断：住宅 3–6 层，商业 8–20 层，地标单独处理；
4. 缺失时统一给 10–15 m，标 `inferred`。

在场景里保留一个 `data_quality` 文本块，记录哪些是 `osm`、`inferred`、`illustrative`。

### 4. 灯光与环境

- HDRI：Poly Haven 4K，按白天/黄昏/夜景选。
- 太阳：角度按经纬度和时间；夜景加暖色路灯。
- 雾/空气透视：Mist 或体积散射，增强航拍感。
- 地面：卫星图 + 轻微粗糙度，避免塑料感。

### 5. 相机

- 用 Curve（Bezier/NURBS）做相机路径，Camera 加 Follow Path。
- 每段镜头一个 Curve 段；段长 4–10 秒。
- 相机高度、俯角、速度按镜头语法设置。
- 渲染前把每段的首帧和尾帧记到 `shots.json`。

### 6. 渲染

- Cycles，GPU（OptiX），OIDN 降噪。
- 采样 32–96；2K 探针先看单帧耗时。
- T4 必须 `--denoiser oidn`；L4 可用 OptiX。
- 只渲染关键帧时输出 PNG；需要预演视频时输出低分辨率序列。

### 7. 上云

- 打包资源：`bpy.ops.file.pack_all()`。
-  `.blend` + 贴图打 zip；大仓库直接在 Colab `git clone`。
- 用 `scripts/colab/blender_render.py` 渲染指定帧。

## 常见问题

| 问题 | 原因 | 处理 |
|---|---|---|
| 粉色材质 | 贴图未打包 | 打包资源后重传 |
| 建筑漂浮/下沉 | DEM 与建筑基准面不一致 | 建筑底部对齐地形采样高度 |
| 整体偏移 | 坐标系混用 | 统一 WGS-84；或用已知地标校验 |
| 渲染太慢 | 采样过高/无 GPU | 先 2K 单帧探针；用 L4 + OIDN |
| 画面像模型 | 无 HDRI/雾/材质 | 加 HDRI、空气透视、地面反射 |

## 输出

- `keyframes/s1_start.png`、`keyframes/s1_end.png` …
- `shots.json`：每段 id、start_frame、end_frame、camera 描述。
- `data_quality.md`：数据来源、覆盖率、inferred/illustrative 标注。
