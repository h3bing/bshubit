# L4-domain/gis — 地理空间（GIS）

## 定位

`hub_geo.bs` 是 hub 库的地理空间核心：把经纬度几何、球面量算、投影/瓦片与大陆偏移坐标系收成一组**无状态函数 + 值视图**，供文档管道、渲染器、智能体工具复用。它不联网、不落盘、不引第三方库。

## 文件

| 文件 | 职责 |
|---|---|
| `hub_geo.bs` | `HubGeoPoint` / `HubGeoBBox` / `HubGeoPath` 三个值视图；距离/方位角/目的地/中点；包围盒（含跨 180°）；折线长度/环面积；点在多边形内（含洞）；Web Mercator 与 XYZ 瓦片；GCJ-02/BD-09 与 WGS84 互转 |
| `hub_route.bs` | 点图 + 边权 + Dijkstra 最短路；最近点吸附、有向/无向、自定义边权、节点序列与总距离 |
| `../codec/document/geojson.bs` | RFC 7946 九种 GeoJSON 形状的解码校验与严格 JSON 编码；已挂 `L5-pipe/doc_pipe.bs:G_DOC_OPS` 的 `geojson` 行 |

## 约定

- 经纬度 F64、单位度；经度 `[-180,180]`，纬度 `[-90,90]`，每个入口都判。
- 球面模型半径 `6371008.8 m`；不做椭球测地线、不做 UTM/高斯投影。
- 包围盒 `min_lon > max_lon` 表示跨 180° 经线；并集遇跨经线返回无效盒（并集可能不连通，宁可不给错值）。
- 多边形环 0 为外环、其余为洞；边界点返回 `-1`，外部 `0`、内部 `1`。
- 不做拓扑自交校验、不校验 GeoJSON `properties` 内部结构；这些留给使用方。
- `hub_route` 是「图上的最短路」，不是路网抓取：边由调用方给，不存实时封路/转向限制；
  规模上限 200k 节点 / 1M 边，Dijkstra 线性扫描 O(N^2+E)。
- 浮点输出写 `Ptr` 的函数（`geo_write_point` / `geo_mercator_*` / `geo_tile_*`）把结果写到调用方给的连续内存，不返回视图，避免 codegen 的视图返回值路径。

## 门禁

`tests/cases/geo.bs`（119 格）覆盖：北京—上海距离/方位角、跨 180° 中点、包围盒包含/相交/并集/中心（含跨经线相交/不相交）、多边形内/外/洞/边界、环面积、Mercator 往返、z0/z12 瓦片、瓦片 bbox、分辨率、GCJ/BD 已知偏移与往返、GeoJSON 正例与 6 类负例（缺坐标、环不闭合、缺 geometry、越界、非 JSON、bbox min>max）。

`tests/cases/route.bs`（27 格）覆盖：建图、最近点、Dijkstra、吸附、有向不可达、自定义边权、负例。

```bash
bash tests/run.sh geo
bash tests/run.sh route
```

## 未做（明确边界）

- UTM / 高斯-克吕格、EPSG 参数化投影；
- 椭球测地线（Vincenty/Karney）与大地主题反算；
- WKT/EWKT、Shapefile、GeoPackage、栅格瓦片解码；
- 空间索引（R-tree/四叉树）与网络瓦片下载。

这些不是「忘了」：先有消费者再开模块，避免库先膨胀成无夹具的算法陈列馆。
