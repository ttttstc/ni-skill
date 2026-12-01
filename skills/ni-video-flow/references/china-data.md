# 中国城市/地形数据栈

## 核心结论

- 中国没有 PLATEAU 对应物；开源建筑主要靠 **OpenStreetMap**。
- 微软 GlobalMLBuildingFootprints 和 Google Open Buildings **都不覆盖中国**。
- OSM 在中国的建筑高度经常缺失；必须做数据充足度检查，不能默认完整。
- 整条链路可以只用 **WGS-84**：OSM + Esri World Imagery + Copernicus/SRTM/ALOS + Sentinel-2。
- 天地图是 **CGCS2000**，与 WGS-84 差异在 ±10 cm 内，可直接用；高德/百度/腾讯是 GCJ-02/BD-09，直接贴 OSM 会偏 100–700 m。

## 数据源

| 图层 | 首选 | 坐标系 | 许可/注意 |
|---|---|---|---|
| 建筑/道路/水系 | OSM（Geofabrik 中国 extract / Overpass） | WGS-84 | ODbL；覆盖因城市而异 |
| 卫星影像 | Esri World Imagery | WGS-84 / Web Mercator | 商用前确认 Esri 条款与署名 |
| 卫星影像（官方） | 天地图 | CGCS2000 | 需 API key；遵守天地图服务条款 |
| 中分辨率影像 | Sentinel-2 | WGS-84 | 10 m；适合远景/地表纹理 |
| 地形 DEM | Copernicus DEM 30m / AWS Terrarium / SRTM / ALOS | WGS-84 | 城市平地够用；峡谷/山区需更高精度 |
| 建筑高度 | OSM `height` / `building:levels` | WGS-84 | 缺失时推断并标注 |

## 数据充足度检查

```bash
python scripts/check_osm_coverage.py --bbox "39.88,116.36,39.93,116.42" --out report.json
```

报告包含：

- 建筑数量；
- `height` 覆盖率；
- `building:levels` 覆盖率；
- 道路/水系要素数量；
- 建议：`ok` / `infer_heights` / `illustrative` / `change_area`。

判定规则：

| 情况 | 处理 |
|---|---|
| 建筑数充足、高度覆盖 > 40% | 直接用；缺失高度按层数/面积推断，标 `inferred` |
| 建筑数充足、高度覆盖 < 40% | 推断高度，报告里明确说明 |
| 建筑稀疏 | 卫星底图 + 程序化体块补空缺，标 `illustrative`；或改远景/高空 |
| 严重不足 | 告诉用户换区域/镜头，或使用有授权的商业数据；不伪造 |

## 降级策略

1. **换镜头**：高空俯视/远景对单体建筑精度要求低，适合 OSM 稀疏区域。
2. **程序化体块**：用建筑轮廓 + 推断高度；没有轮廓的区域用规则街区体块，标 `illustrative`。
3. **卫星贴地**：地面用高分辨率卫星图，建筑只做剪影/体块。
4. **商业数据**：高德/百度/天地图有授权时再用；注意坐标转换和条款。
5. **不伪造**：报告里区分 `osm` / `inferred` / `illustrative`，发布时保留说明。

## 坐标系

- OSM、Esri、Sentinel、Copernicus、SRTM、ALOS：WGS-84，可直接对齐。
- 天地图：CGCS2000，与 WGS-84 差异 ±10 cm，可直接用。
- 高德/百度/腾讯：GCJ-02/BD-09，偏移 100–700 m；要用先转换。
- 转换库：`coord-convert`、`eviltransform`、`gcoord`；转换后必须用已知地标校验。

## 合规

- 使用公开、有许可的数据；保留署名与许可声明。
- 不抓取商业地图瓦片违反条款；不发布敏感/军事地点。
- 商业发布前逐项确认 Esri/天地图/Sentinel 的条款。
- 本文不是法律意见。

## Blender 流程

见 `blender-city.md`。核心：BlenderGIS 导入 DEM + 卫星 + OSM，建筑按高度挤出，相机沿 spline，Cycles + OIDN 渲染关键帧。
