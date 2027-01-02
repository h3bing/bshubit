# stepmcp — STEP (ISO 10303-21) 底层内核（gbcadmcp 的 step_* 工具）

> 仓库：<https://gitee.com/h3bing/bshubit> · 落点：`L6-app/agent/mcp/stepmcp_lib.bs`（共享库，由 `gbcadmcp` 经 `caduni_lib.bs` 统一路由）
> 内核：`L4-domain/cad/hub_step21.bs` + `hub_step_query.bs`
> 门禁：`tests/cases/stepmcp.bs` → `tests/expected/stepmcp.out`（`bash tests/run.sh =stepmcp`）

## 定位

STEP 底层内核（解析/查看/测量/渲染/网格运算）：解析 ISO 10303-21 物理文件，报告实体计数、HEADER/颜色/产品名/
单位提示、原始 `CARTESIAN_POINT` 包围盒；把平面/解析曲面/B-spline 曲面（含孔洞、圆/椭圆/样条边）
及装配关系变换后的 `ADVANCED_FACE` 三角化为 `HubMesh`，支持质量属性、逐分量统计、预览渲染、
STL/OBJ/GLB/STEP 导出，以及开放平面轮廓的挤出/旋转基础特征。Phase 3 已提供网格级 BSP CSG `boolean`、`offset`/`shell`、`repair` 与轴对齐盒 `chamfer` 工具；通用圆角等仍属后续。

> 合并入口：独立 `stepmcp` 服务端已退役，不再产出 `bin/stepmcp`。本库的 17 个工具全部以 `step_` 前缀
> 并入 `bin/gbcadmcp`（例如 `step_inspect`、`step_measure`、`step_boolean`），与 gbcadmcp
> 主工具、`sdf_*` 工具共用同一个 stdio 进程；共享库 `stepmcp_lib.bs` 继续由 `gbcadmcp`
> 复用，库级测试直接调用 `stepmcp_handle`。

## 怎么跑

```bash
make gbcadmcp           # → bin/gbcadmcp（含 step_* 工具）
bin/bshost L6-app/agent/mcp/gbcadmcp.bs --run < requests.jsonl
```

MCP 配置：

```json
{ "mcpServers": { "gbcadmcp": { "command": "bin/gbcadmcp" } } }
```

`bin/gbcadmcp --config config/mcp.json` 读取项目内配置（默认 `./config/mcp.json` →
`<exe>/../config/mcp.json` → `<exe>/config/mcp.json`）；**不使用环境变量、
不使用硬编码绝对路径**，路径一律项目相对，输出默认落 `.temp/mcp`。
`log_gbcadmcp` 控制请求日志；`stepmcp_lib` 的库级日志读取同一配置键。

## 工具

在 `bin/gbcadmcp` 中以下工具统一加 `step_` 前缀（如 `step_inspect`）；库级直调时使用原名。

| 工具 | 参数 | 作用 |
|---|---|---|
| `help` | 无 | 手册 |
| `inspect` | `path` | 返回 `entities` / `header` 计数 / `file_name` / `schema` / `description` HEADER 字段 / `color_count` 与最多 32 个 `colors` RGB 三元组 / 常见实体计数（含 `breps`/`shape_reps`/`occurrences`/`transforms`/`mapped_items`）/ `surfaces` 曲面类型计数（`plane`/`cylindrical`/`conical`/`spherical`/`toroidal`/`revolution`/`bspline`/`linear_extrusion`）/ `curves` 曲线计数（`line`/`circle`/`ellipse`/`bspline`）/ `products` 名 / `unit` / `unit_scale_mm` / `bbox`（原始点，含 `size`/`center`） |
| `tessellate` | `path` | 表面感知三角化 `ADVANCED_FACE`/`FACE` → `HubMesh`，返回 `faces_seen/faces_ok/faces_skipped/vertices/triangles` 与网格 `bbox`（含 `size`/`center`） |
| `measure` | `path`, `parts?` | `exact` 标明是否使用解析质量属性；`surface_area`/`volume_approx`（mm）、`components`/`watertight`/`degenerate_triangles`/`flipped_edges`、`centroid`、`inertia`（质心 3x3，单位体积密度）与 `principal_inertia`（升序主惯性矩）、面数/三角形数与 mm 网格 `bbox`（含 `size`/`center`）。圆柱/中空圆柱/圆锥/球/半球/完整圆环用 STEP 曲面参数解析求值（`exact:true`），其余回退三角网格近似（`exact:false`）；`parts:true` 附加最多 32 个连通分量的 `parts`（三角/顶点/面积/体积/边界/非流形/翻向/水密/包围盒含 `center`） |
| `render` | `path`, `w?`, `h?`, `yaw?`, `pitch?`, `zoom?` | 归一化居中后用 `hub_scene_render` 渲染成 PNG（默认 320×240，上限 1024；`yaw`/`pitch` 弧度默认 0.6/0.35，`zoom` 距离系数默认 1.25） |
| `transform` | `path`, `dx/dy/dz?`, `scale/sx/sy/sz?`, `rx/ry/rz?`, `weld?`, `out?`, `format?` | 平移/缩放/X→Y→Z 旋转网格（`weld:true` 先按 1e-6 焊接顶点），返回测量值（含 `centroid`/`inertia`/`principal_inertia` 与 `bbox.size`/`center`）；给出 `out` 时同时导出 |
| `export` | `path`, `out`, `format?`, `weld?` | 写盘 `stl`（默认二进制）/ `stl_ascii` / `obj` / `glb` / `step`（坐标按 `unit_scale_mm` 换算为毫米）；`step` 写回保留首个产品名、毫米单位与首个 `COLOUR_RGB`（STYLED_ITEM 链）；`weld:true` 按 1e-6 合并重复顶点并丢弃退化三角形 |
| `tree` | `path` | 返回 `products`（id/name）与 `NEXT_ASSEMBLY_USAGE_OCCURRENCE` 父子装配边 |
| `extrude` | `path`, `dx?`, `dy?`, `dz?`, `out?`, `format?` | 把开放平面轮廓面按向量挤出成封闭实体（含上下盖/侧壁与朝向校正），返回 `operation/triangles/surface_area/volume_approx/watertight/bbox`；给出 `out` 时按 mm 导出 |
| `revolve` | `path`, `axis?`(`x`/`y`/`z` 默认 z), `angle?`(弧度默认 2π), `segments?`(默认 32), `out?`, `format?` | 把开放平面轮廓面绕过原点的轴旋转成实体（整周无端盖、部分角带端盖），返回同上字段；给出 `out` 时按 mm 导出 |
| `boolean` | `path_a`, `path_b`, `path_c?`, `op?`(`union`/`difference`/`intersection` 默认 union), `bdx?`/`bdy?`/`bdz?`, `cdx?`/`cdy?`/`cdz?`, `out?`, `format?` | 对两个或三个封闭 STEP 网格按左到右做 BSP CSG 布尔（可选先把 B/C 平移到 mm 坐标），返回 `operation/triangles/surface_area/volume_approx/watertight/bbox`；给出 `out` 时按 mm 导出 |
| `offset` | `path`, `distance?`(mm 默认 1), `out?`, `format?` | 沿顶点面积加权法线偏移封闭网格，返回 `operation/distance_mm/triangles/surface_area/volume_approx/watertight/components/bbox`；`out` 按 mm 导出 |
| `shell` | `path`, `thickness?`(mm 默认 1), `out?`, `format?` | 生成薄壁壳：外表面 + 内缩并翻转的背面（双封闭分量），返回同 offset 字段；`out` 按 mm 导出 |
| `repair` | `path`, `tolerance?`(mm 默认 1e-5), `out?`, `format?` | 焊接/缝合近重合顶点并丢弃退化三角形，返回 `operation/merged_vertices/triangles/surface_area/volume_approx/watertight/components/boundary_edges/nonmanifold_edges/self_intersections/bbox`；`out` 按 mm 导出 |
| `chamfer` | `path`, `size?`(mm 默认 1), `out?`, `format?` | 轴对齐盒倒角（6 方形 + 12 棱倒角 + 8 三角角面），返回 `operation/size_mm/triangles/surface_area/volume_approx/watertight/components/bbox`；`out` 按 mm 导出 |
| `section` | `path`, `axis?`(`x`/`y`/`z` 默认 z), `value?`(mm), `max_segments?`(默认 200), `out?` | 三角网格平面截面；返回 `operation/axis/value_mm/segment_count/segments`，`segments` 为每项 `[x1,y1,z1,x2,y2,z2]`；`out` 写出 SVG 线框 |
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
  Phase 3 已有 mesh 级 BSP CSG 布尔（union/difference/intersection）与 offset/shell/repair/chamfer；不做 EXPRESS 语义校验、通用圆角与精确曲面抽壳。
- `inspect.bbox` 是所有 `CARTESIAN_POINT` 的原始坐标包围盒，**不含装配变换/单位换算**；
  `measure`/`tessellate` 的网格已应用装配关系变换，`measure` 按 `scale_mm` 输出到 mm。
- 高密度 B-spline 修剪环按 UV 形状抽稀；STEP 写回保留产品名/颜色/毫米单位，但装配层级展平为单产品 FACETED_BREP 网格。
- 文件上限 256 MiB；解析失败/找不到文件返回 `isError:true` 与 `{"ok":false,"error":"..."}`。
- 除 `export`/`transform`/`extrude`/`revolve` 的 `out` 路径外不写盘、不执行外部程序。

## 门禁

```bash
bash tests/run.sh =stepmcp   # 86 条库级判线
bash tests/run.sh =caduni    # 统一路由门禁（step_* 前缀）
```

86 条判线覆盖：initialize、tools/list、help、box/cyl 的实体计数/曲面与曲线类型计数/HEADER 字段/颜色与 bbox、产品名称、单位提示与英寸换算、椭圆面/椭圆孔 measure、线性拉伸曲面计数、装配关系变换 measure 与结构计数、MAPPED_ITEM 实例化 measure 与结构计数、B-rep 拓扑统计、主惯性矩、transform 焊接导出、
tessellate cube/空圆柱、measure 面积/体积/水密/连通分量/退化/翻向/质心/惯性/尺寸/逐分量统计、render PNG 与相机视角参数、export STL/GLB/STEP/焊接 OBJ 与英寸文件转 mm 写回、transform 平移缩放旋转、extrude 圆盘/带孔面、revolve 整周/部分角、tree 装配边、validate 引用完整性/mesh 水密/自交/空退化面检查、解析质量属性（cylinder/dome）、STEP 写回产品名/颜色 roundtrip、boolean union/difference/intersection、offset/shell、repair、chamfer、section（含 SVG）、缺 path / 坏 STEP / 未知工具 / 非法 JSON / 通知不回。

## 扩展基准

`tests/tools/cad_suite.py --fast` 会把 `tests/data/step/*.step`（50+ 语料）逐个
经 `gbcadmcp` 的 `step_measure` 跑，与 `tests/data/cad_suite_baseline.json` 比对三角数/面积/体积/分量/
水密/翻向/包围盒；坏文件（`bad_*`/`dangling_*`）按「必须优雅拒绝」记 reject。
门禁入口 `tests/cad_suite_gate.sh`，已接入 `tests/cad_gate.sh` 的 `cad.suite`。
