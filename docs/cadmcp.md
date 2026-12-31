# cadmcp — STEP (ISO 10303-21) 查看 MCP

> 仓库：<https://gitee.com/h3bing/bshubit> · 落点：`L6-app/agent/mcp/cadmcp.bs` + `cadmcp_lib.bs`
> 内核：`L4-domain/cad/hub_step21.bs` + `hub_step_query.bs`
> 门禁：`tests/cases/cadmcp.bs` → `tests/expected/cadmcp.out`（`bash tests/run.sh =cadmcp`）

## 定位

STEP 查看/基础特征 MCP（Phase 1/2）：解析 ISO 10303-21 物理文件，报告实体计数、HEADER/颜色/产品名/
单位提示、原始 `CARTESIAN_POINT` 包围盒；把平面/解析曲面/B-spline 曲面（含孔洞、圆/椭圆/样条边）
及装配关系变换后的 `ADVANCED_FACE` 三角化为 `HubMesh`，支持质量属性、逐分量统计、预览渲染、
STL/OBJ/GLB/STEP 导出，以及开放平面轮廓的挤出/旋转基础特征。**不做**布尔、圆角/抽壳等实体建模运算（Phase 3）。

## 怎么跑

```bash
make cadmcp            # → bin/cadmcp
bin/bshost L6-app/agent/mcp/cadmcp.bs --run < requests.jsonl
```

MCP 配置：

```json
{ "mcpServers": { "cadmcp": { "command": "<repo>/bin/cadmcp" } } }
```

`CADMCP_LOG=1` 把请求方法/工具/耗时打到 stderr。

## 工具

| 工具 | 参数 | 作用 |
|---|---|---|
| `help` | 无 | 手册 |
| `inspect` | `path` | 返回 `entities` / `header` 计数 / `file_name` / `schema` / `description` HEADER 字段 / `color_count` 与最多 32 个 `colors` RGB 三元组 / 常见实体计数（含 `breps`/`shape_reps`/`occurrences`/`transforms`/`mapped_items`）/ `surfaces` 曲面类型计数（`plane`/`cylindrical`/`conical`/`spherical`/`toroidal`/`revolution`/`bspline`/`linear_extrusion`）/ `curves` 曲线计数（`line`/`circle`/`ellipse`/`bspline`）/ `products` 名 / `unit` / `unit_scale_mm` / `bbox`（原始点，含 `size`/`center`） |
| `tessellate` | `path` | 表面感知三角化 `ADVANCED_FACE`/`FACE` → `HubMesh`，返回 `faces_seen/faces_ok/faces_skipped/vertices/triangles` 与网格 `bbox`（含 `size`/`center`） |
| `measure` | `path`, `parts?` | `exact` 标明是否使用解析质量属性；`surface_area`/`volume_approx`（mm）、`components`/`watertight`/`degenerate_triangles`/`flipped_edges`、`centroid`、`inertia`（质心 3x3，单位体积密度）与 `principal_inertia`（升序主惯性矩）、面数/三角形数与 mm 网格 `bbox`（含 `size`/`center`）。圆柱/中空圆柱/圆锥/球/半球用 STEP 曲面参数解析求值（`exact:true`），其余回退三角网格近似（`exact:false`）；`parts:true` 附加最多 32 个连通分量的 `parts`（三角/顶点/面积/体积/边界/非流形/翻向/水密/包围盒含 `center`） |
| `render` | `path`, `w?`, `h?`, `yaw?`, `pitch?`, `zoom?` | 归一化居中后用 `hub_scene_render` 渲染成 PNG（默认 320×240，上限 1024；`yaw`/`pitch` 弧度默认 0.6/0.35，`zoom` 距离系数默认 1.25） |
| `transform` | `path`, `dx/dy/dz?`, `scale/sx/sy/sz?`, `rx/ry/rz?`, `weld?`, `out?`, `format?` | 平移/缩放/X→Y→Z 旋转网格（`weld:true` 先按 1e-6 焊接顶点），返回测量值（含 `centroid`/`inertia`/`principal_inertia` 与 `bbox.size`/`center`）；给出 `out` 时同时导出 |
| `export` | `path`, `out`, `format?`, `weld?` | 写盘 `stl`（默认二进制）/ `stl_ascii` / `obj` / `glb` / `step`（坐标按 `unit_scale_mm` 换算为毫米）；`step` 写回保留首个产品名、毫米单位与首个 `COLOUR_RGB`（STYLED_ITEM 链）；`weld:true` 按 1e-6 合并重复顶点并丢弃退化三角形 |
| `tree` | `path` | 返回 `products`（id/name）与 `NEXT_ASSEMBLY_USAGE_OCCURRENCE` 父子装配边 |
| `extrude` | `path`, `dx?`, `dy?`, `dz?`, `out?`, `format?` | 把开放平面轮廓面按向量挤出成封闭实体（含上下盖/侧壁与朝向校正），返回 `operation/triangles/surface_area/volume_approx/watertight/bbox`；给出 `out` 时按 mm 导出 |
| `revolve` | `path`, `axis?`(`x`/`y`/`z` 默认 z), `angle?`(弧度默认 2π), `segments?`(默认 32), `out?`, `format?` | 把开放平面轮廓面绕过原点的轴旋转成实体（整周无端盖、部分角带端盖），返回同上字段；给出 `out` 时按 mm 导出 |
| `validate` | `path`, `mesh?` | 扫描实体与 REF 引用，返回 `entities/refs/dangling/valid` 与 B-rep 拓扑统计 `brep`（顶点/边/环/面/壳/体、`open_loops`、`boundary_edges`、`nonmanifold_edges`、`flipped_edges`、`closed_shells`、`open_shells`、`valid`）；`mesh:true` 时额外三角化并返回 `faces_ok/faces_skipped/triangles/welded_vertices/mesh_edges/boundary_edges/nonmanifold_edges/degenerate_triangles/flipped_edges/components/watertight/self_intersections`；顶层 `face_issues` 给出 B-rep 空面/退化面计数 |

`inspect` 返回示例（`tests/data/step/cyl_ap214.step`）：

```json
{"ok":true,"path":"tests/data/step/cyl_ap214.step","entities":16,"header":3,
 "types":{"points":3,"vertices":0,"edges":0,"faces":0,"shells":0,"solids":0,"products":1},
 "products":["Cylinder"],"unit":"MM",
 "bbox":{"points":3,"min":[0,0,0],"max":[5,0,10]}}
```

## 边界

- 三角化子集：平面/圆柱/圆锥/球面/环面/旋转面/B-spline/线性拉伸曲面（含 B-spline/整圆/整椭圆/LINE pcurve、多孔曲面、
  解析曲面一级曲率细分、B-spline 无 pcurve 投影/自适应条带/球冠、VERTEX_LOOP 顶点、关系变换与 MAPPED_ITEM 实例化）
  + 面积/体积/质心/惯性/主惯性矩（曲面实体解析优先）+ 逐分量统计 + 网格水密/退化/翻向/粗略自交检查 + B-rep 空/退化面检查；
  不做 EXPRESS 语义校验、布尔、圆角/抽壳。
- `inspect.bbox` 是所有 `CARTESIAN_POINT` 的原始坐标包围盒，**不含装配变换/单位换算**；
  `measure`/`tessellate` 的网格已应用装配关系变换，`measure` 按 `scale_mm` 输出到 mm。
- 高密度 B-spline 修剪环按 UV 形状抽稀；STEP 写回保留产品名/颜色/毫米单位，但装配层级展平为单产品 FACETED_BREP 网格。
- 文件上限 256 MiB；解析失败/找不到文件返回 `isError:true` 与 `{"ok":false,"error":"..."}`。
- 除 `export`/`transform`/`extrude`/`revolve` 的 `out` 路径外不写盘、不执行外部程序。

## 门禁

```bash
bash tests/run.sh =cadmcp
```

76 条判线覆盖：initialize、tools/list、help、box/cyl 的实体计数/曲面与曲线类型计数/HEADER 字段/颜色与 bbox、产品名称、单位提示与英寸换算、椭圆面/椭圆孔 measure、线性拉伸曲面计数、装配关系变换 measure 与结构计数、MAPPED_ITEM 实例化 measure 与结构计数、B-rep 拓扑统计、主惯性矩、transform 焊接导出、
tessellate cube/空圆柱、measure 面积/体积/水密/连通分量/退化/翻向/质心/惯性/尺寸/逐分量统计、render PNG 与相机视角参数、export STL/GLB/STEP/焊接 OBJ 与英寸文件转 mm 写回、transform 平移缩放旋转、extrude 圆盘/带孔面、revolve 整周/部分角、tree 装配边、validate 引用完整性/mesh 水密/自交/空退化面检查、解析质量属性（cylinder/dome）、STEP 写回产品名/颜色 roundtrip、缺 path / 坏 STEP / 未知工具 / 非法 JSON / 通知不回。
