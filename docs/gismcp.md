# gismcp — 给大模型用的 GIS MCP

> 仓库：<https://gitee.com/h3bing/bshubit>
> 落点：`L6-app/agent/mcp/gismcp.bs`（stdio 入口）+ `gismcp_lib.bs`（协议与全部工具）
> 内核：`L4-domain/gis/hub_geo.bs`（球面量算 / 投影 / 瓦片 / GCJ-02 / BD-09）+ `L4-domain/codec/document/geojson.bs`（RFC 7946）
> 门禁：`tests/cases/gismcp.bs` → `tests/expected/gismcp.out`（`bash tests/run.sh =gismcp`，54 条判线）

一句话：**大模型负责地理判断，gismcp 只做可复算的量算与格式校验**。
`calc` 收一张扁平 op 表，逐条回执距离/方位角/包围盒/面积/包含/投影/瓦片；`geojson`
校验并统计 RFC 7946 文档；`render` 把 GeoJSON 画成 PNG 地图预览。

---

## 一、怎么跑

```bash
# ① 构建交付件（make mcp 一次建九个 MCP）
make gismcp            # → bin/gismcp

# ② 直接起服务（stdio，一行一条 JSON-RPC）
bin/gismcp

# ③ 用请求文件喂一遍
bin/gismcp < requests.jsonl

# ④ 任意 MCP 客户端里挂
# { "mcpServers": { "gismcp": { "command": "<repo>/bin/gismcp" } } }

# ⑤ 装到 PATH
make install           # → $(PREFIX)/bin/gismcp
```

开发期也可以不建二进制：

```bash
bin/bshost L6-app/agent/mcp/gismcp.bs --run
```

`bin/gismcp` 用 `--no-arena` 构建：它是长驻进程，逐行请求的行缓冲与响应缓冲
不能进 bump arena。环境变量 `GISMCP_LOG=1` 把每条请求的方法/工具/耗时打到 stderr。

协议：MCP `2024-11-05`，提供 tools / resources / prompts；一行一条 JSON-RPC，
`id` 支持整数与字符串，通知（没有 `id` 键）不回包。

---

## 二、交互设计：无状态 op 表

地理量算通常是一次性的：给几个点/线，算距离、面积、包含关系。因此 `calc`
**不保存跨调用的世界**，每次请求自带 point/path，批次内用 `id` 互引：

```json
{"ops":[
  {"op":"point","id":"bj","lon":116.397428,"lat":39.90923},
  {"op":"point","id":"sh","lon":121.473701,"lat":31.230416},
  {"op":"distance","id":"d","a":"bj","b":"sh"},
  {"op":"bearing","id":"brg","a":"bj","b":"sh"}
]}
```

规则：

- `point` / `path` 定义 id；后续 op 用 `a` / `b` 引用（文本 id 或整数下标）。
- 不写 `id` 时自动命名 `p<index>` / `l<index>`，回执里逐条列出。
- id 在**单次调用内**写一次；跨调用不保留。要算新东西就把点/线重新带来。
- 结果按 op 顺序返回，每条带 `index` / `op` / `id` / `value`。
- 任一 op 失败，整批中止；回执给 `index` / `op` / `code` / `field` / `message` / `hint`。
- `destination` / `midpoint` / `transform` 的结果也是点：给了 `id` 就能被后续 op 引用。

---

## 三、五个工具

| 工具 | 作用 | 关键参数 |
|---|---|---|
| `help` | 手册：流程、op 目录、约定、示例 | `topic=all\|quick\|ops\|schema\|example`、`op=<名字>` |
| `calc` | 一批地理量算；结果逐条回执 | `ops`（必填，1..256 条） |
| `geojson` | 校验 / 统计 / 规范化 GeoJSON | `action=stats\|validate\|normalize`（缺省 stats）、`content` |
| `render` | GeoJSON → PNG/SVG 地图（PNG 回 MCP image content） | `content`、`w`、`h`、`projection=mercator\|equirect`、`padding`、`bg/stroke/fill/point=[r,g,b]`、`path`、`format=png\|svg` |
| `route` | 小图上的最短路（节点 + 边） | `nodes`、`edges`、`from`、`to`、`directed` |

`calc` 的 op 目录：

```
point{id?,lon,lat,alt?}
path{id?,points=[[lon,lat],...]}

distance{a,b}          -> {meters,km}
bearing{a,b}           -> {deg}
destination{a,bearing,distance_m} -> point
midpoint{a,b}          -> point
bbox{a}                -> [[min_lon,min_lat],[max_lon,max_lat]]
length{a}              -> meters
area{a}                -> m²（球面近似；a 是闭合环/路径）
contains{a,lon,lat}    -> {inside:-1|0|1,where:"boundary"|"outside"|"inside"}
contains{a,point}      -> 同上，point 是点 id
transform{a,from,to}   -> point（wgs84|gcj02|bd09）
mercator{a}            -> {x,y}（归一化 [0,1]）
tile{a,z}              -> {x,y,z,bbox}（XYZ，z=0..30）
```

路径规划是独立工具（不是 calc op）：

```json
{"nodes":[[0,0],[1,0],[1,1],[0,1]],
 "edges":[[0,1],[1,2],[2,3],[3,0],[0,2]],
 "from":0,"to":2}
```

`from` / `to` 可以是节点下标，也可以是 `[lon,lat]`（自动吸附到最近节点）。
返回 `path`（节点下标序列）、`coords`、`meters`、`km`，以及可直接交给 `render` 的
`geojson` 字符串。边权缺省取两点球面距离；`[a,b,weight_m]` 可显式给。

`bbox` 的 `a` 既可以是点也可以是路径；路径走包围盒展开。

---

## 四、闭环反馈：每次调用都有读数

`calc` 成功回执：

```json
{"ok":true,"ops":4,"results":[
  {"index":0,"op":"point","id":"bj","value":{"lon":116.397428,"lat":39.909230,"alt":0.000000}},
  {"index":1,"op":"point","id":"sh","value":{"lon":121.473701,"lat":31.230416,"alt":0.000000}},
  {"index":2,"op":"distance","id":"d","value":{"meters":1068194.069329,"km":1068.194069}},
  {"index":3,"op":"bearing","id":"brg","value":{"deg":153.039400}}
],"hint":"next: geojson action=stats for shape counts; render for a PNG map; every calc call is stateless"}
```

`geojson action=stats`：

```json
{"ok":true,"root_type":"FeatureCollection","features":2,"geometries":3,
 "positions":12,"max_depth":4,
 "bounds":[[116.300000,39.800000],[121.500000,40.100000]]}
```

`render` 回执是 MCP `image` content（PNG 的 base64）+ 一条元数据 text：

```json
{"ok":true,"w":960,"h":640,"projection":"mercator","features":2,
 "geometries":3,"positions":12,"bytes":3125,"bounds":[[0,0],[2,2]]}
```

`render` 画的是几何预览：点、线、多边形环（洞用 even-odd 填充），**不接底图瓦片**。
它是给模型看形状/相对位置的，不是 Web 地图产品；瓦片号与瓦片 bbox 请用
`calc` 的 `tile` op 自己取。

---

## 五、约定与边界

- 坐标一律 WGS84 度，经度在前；距离/面积用平均半径 6371008.8 m 的球面模型。
- `contains` 的 `inside`：`-1` 边界、`0` 外部、`1` 内部。
- GeoJSON 按 RFC 7946 校验：九种形状、坐标范围、环闭合；坏文档回 isError 并给字段级理由。
- `render` 的 `projection=mercator` 用 Web Mercator 的 y；`equirect` 用等经纬度。
- 不做：UTM/高斯投影、椭球测地线、WKT/Shapefile/GeoPackage、底图瓦片下载、空间索引。
  这些不是「忘了」：先有消费者再开模块。

---

## 六、测试

```bash
bash tests/run.sh =gismcp
```

54 条判线覆盖协议握手、工具 schema、`calc` 的距离/方位角/路径长度/面积/边界 -1/
包围盒/CRS/瓦片/自动 id/链式点结果、无状态、GeoJSON stats/normalize/负例、
`render` 的 PNG/SVG 尺寸与落盘、`route` 的最短路/吸附/有向不可达/自身路线、
resources/prompts。反向注入（缺坐标、环不闭合、坏 ref、重复 id、未知 op、
越界坐标、有向不可达）逐条红在 expected 的字段上。

---

## 七、真 API 实测（LongCat-2.6-Flash-Preview）

2026-12-30 用真实端点跑了两轮端到端：模型收到 `tools/list` 后自己决定调用
`help` → `calc` / `route` → `render`（PNG + SVG），共 4 步；不是 mock。

- `help`：先读手册，再按 `topic=ops` 取 op 目录。
- `calc`：一次 4 条 op，距离 `1068194.069329 m`、方位角 `153.039400°`。
- `route`：北京 → 天津 → 上海，`path=[0,1,2]`，总长 `1070230.638445 m`；
  同一次回执给出可直接渲染的 GeoJSON（LineString + start/end Point）。
- `render`：同一条 route GeoJSON 出 `w=640,h=400` PNG，`bytes=2872`；
  再 `format="svg"` + `path=/tmp/opencode/gismcp_live_route.svg`，`written=true`、
  `bytes=380`（未传 w/h，SVG 走默认 960×640）。
- 模型最终用中文给出结论：直线 1068.19 km、方位角 153.04°、路线 1070.23 km、
  PNG 2872 字节、SVG 380 字节。

这次只验证「真实模型会读 schema、会选工具、会按回执报数」；凭据只经
`BSAGENT_AUTH` 进入进程，未落盘、未进仓库。复跑需要自备 `BSAGENT_AUTH`
（`Bearer …`）与网络；探针脚本放在本地临时目录，不作为门禁。
