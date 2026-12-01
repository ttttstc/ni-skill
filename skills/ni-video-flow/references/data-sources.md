# 数据源清单

## 日本：PLATEAU

- 官方 3D 城市模型（CityGML），覆盖日本主要城市。
- PLATEAU MCP Server：按区域查询/下载，官方文档在 `Project-PLATEAU/plateau-streaming-tutorial` 的 `mcp/plateau-mcp.md`；也有社区实现。
- PLATEAU GIS Converter：`MIERUNE/plateau-gis-converter`，CityGML → glTF / OBJ / 3D Tiles。
- LOD3 建筑有窗户、檐口细节；地面可贴日本地理院航拍。
- 数据很重，只下载 bbox 内区域。

## 中国：OSM 为主

- Geofabrik 中国 extract：`https://download.geofabrik.de/asia/china-latest.osm.pbf`
- Overpass API：按 bbox 拉建筑/道路/水系。
- 建筑高度：`height`、`building:levels`；缺失时推断。
- 微软建筑轮廓、Google Open Buildings 不覆盖中国。

## 卫星影像

| 来源 | 分辨率 | 坐标系 | 许可 |
|---|---|---|---|
| Esri World Imagery | 高 | WGS-84/Web Mercator | Esri 条款，商用需确认 |
| 天地图 | 高 | CGCS2000 | 官方服务条款，需 key |
| Sentinel-2 | 10 m | WGS-84 | 免费开放 |
| Landsat | 30 m | WGS-84 | 免费开放 |

## 地形

| 来源 | 分辨率 | 说明 |
|---|---|---|
| Copernicus DEM GLO-30 | 30 m | 全球，AWS Open Data |
| AWS Terrarium | 瓦片编码 | 易导入 Blender，Web Mercator |
| SRTM | 30 m | 全球 |
| ALOS World 3D | 30 m | 全球 |

## 香港

- 香港 CSDI / data.gov.hk 公开 3D 空间数据；具体数据集以官网为准。
- 坐标系通常为 WGS-84 或 HK1980；导入前核对。

## 许可检查清单

- [ ] 数据是否允许商用？
- [ ] 是否要求署名？署名写在哪里？
- [ ] 是否允许衍生作品/公开发布？
- [ ] 是否允许用于 AI 训练/生成？
- [ ] 坐标系是否与 OSM 一致？
- [ ] 是否涉及敏感区域？
