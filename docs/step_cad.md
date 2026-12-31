# STEP CAD 内核（Phase 1：只读查看 + 平面三角化起步）

> 计划：[`plans/step_cad_kernel.md`](../plans/step_cad_kernel.md) · 状态：**Phase 1 / Phase 2 完成（按本文档边界：解析/三角化/测量/导出/写回/装配变换/挤出/旋转/B-rep 索引模型/缝合/自交与面质量检查/解析质量属性/颜色产品单位写回/55 个 STEP 语料回归已落地；Phase 3 布尔/圆角/抽壳未启动）**

本文件记录当前已落地的 STEP 能力与边界。完整路线图见计划文档。

## 当前进度

- `L4-domain/cad/hub_step21.bs`：ISO 10303-21（STEP Part 21）物理文件解析器
  - 接受 `ISO-10303-21;` 魔数、可选 `HEADER`、一个或多个 `DATA` 段、`END-ISO-10303-21;`
  - 实体 `#id = TYPE(...)` 落 `HubIrModel`：根 MAP `{header: SEQ, data: SEQ}`；
    实体 MAP `{#name: 类型名, id: INT, args: SEQ}`
  - 参数：字符串（`''` 转义）、整数/实数、`.ENUM.`/`.T.`/`.F.`、`#ref`、`$`、`*`、
    列表 `( ... )`/`[ ... ]`、类型化参数 `TYPE(value)`、复杂实体 `(TYPE(...) ...)`
  - 跳过空白与 `/* ... */` 注释（支持嵌套）
  - 错误码与统计：`hub_step21_error()` / `hub_step21_entity_count` /
    `hub_step21_header_count` / `hub_step21_bbox`（扫 DATA 里的 `CARTESIAN_POINT` 2D/3D 坐标）
- `L4-domain/cad/hub_step_query.bs`：只读查询层与 B-rep 拓扑统计
  - 取实体类型/ID/参数、按类型计数与取第 n 个实体
  - 递归探测单位提示（`SI_UNIT` / `CONVERSION_BASED_UNIT`）
  - B-rep 拓扑统计/有效性 `hub_step_brep_stats`：顶点/边/环/面/壳/体计数、`EDGE_LOOP` 闭合、壳内边流形/翻向检查
  - HEADER 字段首串读取 `hub_step_header_text`（`FILE_NAME` / `FILE_SCHEMA` / `FILE_DESCRIPTION`）
  - `COLOUR_RGB` 颜色统计 `hub_step_color_rgb`（最多输出 32 个 RGB 三元组）
- `L4-domain/cad/hub_step_mesh.bs`：按 `ADVANCED_FACE.surface` 类型分派的表面三角化；
  `FACE` + `POLY_LOOP` 直接多边形面支持（用于 STEP 写回 roundtrip）
  - `PLANE`：直边/圆弧/B-spline/复合理性 B-spline 边面 + 多环孔洞桥接；
  - `CYLINDRICAL_SURFACE` / `CONICAL_SURFACE` / `SPHERICAL_SURFACE` / `TOROIDAL_SURFACE`：
    边界点映射到 UV 空间三角化后回写 3D 点（圆柱/圆锥 (θ,z)、球面 (θ,φ)、环面 (θ,v)）；
    解析曲面用曲面求值 + 一级曲率细分（偏差 > 5% 最大边时按 4 分），并做面内 UV 顶点缓存；
    多边界解析曲面在 UV 域桥接孔洞后统一三角化
    （用最长 UV 边最小化的耳切策略保持条带细长三角形）；
  - `B_SPLINE_SURFACE_WITH_KNOTS` / 复合理性 B-spline 曲面：读 pcurve（2D B-spline / LINE / 整圆 CIRCLE / 整椭圆 ELLIPSE）得 UV 边界；
    无 pcurve 时 3D 边界最近点投影到 UV 并取（粗网格 + 局部细化）；两闭环条带按曲面曲率自适应 v 向分层（NURBS 圆柱/U 型截面环），
    单闭合边界球冠走纬度分层；多边界按 UV 面积识别外环、孔洞反向桥接后统一耳切，
    张量 De Boor 求值回写 3D（>2048 边界点的高复杂度修剪面跳过）
  - `SURFACE_OF_REVOLUTION`：3D 边界投影到母线 B-spline 参数 + 绕轴角 (u,v)，UV 域三角化回写原边界点
  - `SURFACE_OF_LINEAR_EXTRUSION`：支持 LINE / B-spline 母线，点投影到（母线参数, 拉伸距离）UV 后三角化
  - 取 `ADVANCED_FACE` → `FACE_OUTER_BOUND`/`FACE_BOUND` → `EDGE_LOOP` → `ORIENTED_EDGE` →
    `EDGE_CURVE`（自动剥 `SURFACE_CURVE`/`SEAM_CURVE` 包装）→ `VERTEX_POINT` → `CARTESIAN_POINT`
  - `CIRCLE` / `ELLIPSE` 边按 `AXIS2_PLACEMENT_3D` 局部基 + 椭圆参数区间采样（整周 32 段，支持半轴 a/b 与裁剪弧段）
  - `B_SPLINE_CURVE_WITH_KNOTS` 与复合理性 `(B_SPLINE_CURVE + RATIONAL_B_SPLINE_CURVE)`：
    knot 重数展开 + 齐次 De Boor 求值，按控制点数采样（8–64 段）
  - 装配关系变换：解析 `REPRESENTATION_RELATIONSHIP_WITH_TRANSFORMATION` /
    `ITEM_DEFINED_TRANSFORMATION` / `AXIS2_PLACEMENT_3D`，按 shape representation 关系图
    递归计算累计 3×4 变换并应用于各 solid 的面（支持嵌套装配；无关系文件保持原坐标）；
    另支持 `MAPPED_ITEM` + `REPRESENTATION_MAP` 实例化（同一源表示可按多个映射重复输出）
  - `VERTEX_LOOP` 退化点环境界（圆锥/球面顶点）识别并归并为单有效边界，走顶点扇形/球冠回退
  - Newell 法线 + 主轴 2D 投影 + 耳切三角化，输出 `HubMesh`；多环面按最大环作外环、其余为孔洞（外环法线重算避免被末环覆盖），
    孔按投影最右 x 降序 + 水平射线找最近可见桥（100 孔板这类大孔洞面稳定且快），统一负向耳切后按目标法线落三角形；
    统计 `faces_seen/ok/skipped/verts/tris`
  - `hub_step_mesh_area` / `hub_step_mesh_volume`（网格近似）
  - `hub_step_mesh_check`：1e-3 容差顶点焊接后统计边使用与并查集连通分量，报 `boundary` / `nonmanifold` / `watertight` / `components` / `degenerate` / `flipped`（有向边同向重复识别翻向面）
  - `hub_step_mesh_transform`：平移/缩放/X→Y→Z 旋转，重算包围盒
  - `hub_step_mesh_centroid`：三角形 tetra 体积质心（退化时回退面积面心）
  - `hub_step_mesh_inertia` / `hub_step_mesh_principal_inertia`：关于质心的 3x3 惯性张量与 Jacobi 对角化主惯性矩（单位体积密度）
  - `hub_step_mesh_component_stats`：按连通分量输出三角数/焊点顶点/面积/体积/包围盒/边界/非流形/翻向边/水密
  - `hub_step_mesh_weld`：按容差量化合并重复顶点、丢弃焊接后退化的三角形
  - `hub_step_mesh_sew`：缝合/修复（按容差合并重复顶点、丢弃退化三角形，返回合并顶点数）
  - `hub_step_mesh_self_intersections`：最长轴 AABB sweep + 共享坐标过滤 + 边-三角形/共面检测的非相邻三角形自交粗略计数
  - `hub_step_mesh_extrude` / `hub_step_mesh_revolve`：开放平面轮廓挤出（含盖/侧壁/法线方向校正）与绕 X/Y/Z 轴旋转（整周/部分角带端盖，退化轴点焊接）
- `L4-domain/cad/hub_step_view.bs`：网格预览与导出
  - `hub_step_render_png` / `hub_step_render_png_view`：归一化居中 → `HubScene3d` + `hub_scene_render` → PNG 字节；后者支持 `yaw`/`pitch` 轨道角与 `zoom` 距离系数
  - `hub_step_export_stl`（二进制/ASCII）、`hub_step_export_obj`、`hub_step_export_glb`（glTF 2.0 GLB）、
    `hub_step_write_step` / `hub_step_write_step_ex`（AP203/214 子集：FACE + POLY_LOOP + 共享 CARTESIAN_POINT；
    写回产品名、SI_UNIT 毫米单位、可选 COLOUR_RGB + STYLED_ITEM 样式链）
- `L4-domain/cad/hub_step_query.bs`：新增 id 索引、引用完整性校验 `hub_step_validate`、装配产品名解析、索引式 B-rep 拓扑模型 `hub_step_brep_model_build/free` 与顶点/边/环/面/壳/体访问器（含朝向/容差/环边/面环/壳面/体壳索引表）、面质量 `hub_step_brep_face_quality`（空/退化面）、解析质量属性 `hub_step_analytic_measure`（圆柱/中空圆柱/圆锥/球/半球，面积/体积/质心/惯性/主惯性矩）
- `L6-app/agent/mcp/cadmcp.bs` + `cadmcp_lib.bs`：STEP 查看 MCP（`help` / `inspect` / `tessellate` / `measure` / `render` / `export` / `transform` / `extrude` / `revolve` / `tree` / `validate`，共 11 工具）
- 样本：`tests/data/step/box_ap203.step`、`cyl_ap214.step`、`multi_data.step`、
  `trailing_marker.step`、`cube_ap203.step`、`disk_ap203.step`、`bspline_face_ap203.step`、`hole_face_ap203.step`、
  `rational_arc_ap203.step`、`cylinder_side_ap203.step`、`cone_side_ap203.step`、
  `bspline_surface_ap203.step`、`bspline_surface_line_ap203.step`、`bspline_surface_hole_ap203.step`、
  `bspline_surface_circle_hole_ap203.step`、`bspline_surface_ellipse_hole_ap203.step`、`ellipse_disk_ap203.step`、`string_escape_ap203.step`、`linext_strip_ap203.step`、`linext_bspline_strip_ap203.step`、
  `assembly_transformed_ap203.step`、`mapped_assembly_ap203.step`、`mapped_nested_ap203.step`、
  `sphere_octant_ap203.step`、`torus_patch_ap203.step`、
  `revolution_side_ap203.step`、`cube_inch_ap203.step`、`assembly_ap203.step`、`rect_xz_ap203.step`、
  `dangling_ref.step` 及坏输入
  `samples/`（来自 solidcraft step-conformance CC0 的 17 个样本：圆柱单位/放置/重复/接缝/NURBS、圆锥顶点扇形/`VERTEX_LOOP` 顶点、球冠/半球/NURBS、有槽轴、大圆盘、100 孔板、垫圈、薄销、NURBS 环、远距离圆柱）
  - 仓内 STEP 语料合计 55 个 `*.step`（38 个手写/真实导出夹具 + 17 个 CC0 外部样本，含坏输入/非流形/超大坐标/颜色产品夹具与 2 个大型 OCCT 导出件）；17 个外部样本进 `step_mesh` 回归，全部 55 个进 `step_corpus` 回归
- 大文件实测（本地 2 个真实 OCCT 导出件，9.7 MB / 11.8 MB）：
  - `B2HH6-14-A-84-CW.step`：149,605 实体、51,637 点、14 实体壳、17 产品、单位 MM；`cadmcp inspect` 约 4.6 s
  - `H2HH6-14-B-8478A.step`：177,376 实体、67,594 点、13 实体壳、18 产品、单位 MM；约 5.4 s
  - 表面感知三角化子集：B2HH6 1,707 / 1,707 面 / 102,587 三角形；H2HH6 1,954 / 1,954 面（无跳过；高密度修剪环抽稀 + 双缝线 pcurve 选择 + 零 UV 面积投影回退，约 11 s）
  - 依赖 `hub_ir` 尾指针追加 + `ir_child_first/next` 顺序遍历，避免 10 万+ 实体下 O(N²)
- 容错：`END-ISO-10303-21;` 之后的尾字节（厂商水印/附加元数据）不再判语法错；
  字符串/二进制按实测长度两遍分配，避免按剩余文件长度开缓冲。
- 门禁：`tests/cases/step21.bs`（38 条判线，`bash tests/run.sh =step21`）、
  `tests/cases/cadmcp.bs`（76 条判线，`bash tests/run.sh =cadmcp`）、
  `tests/cases/step_mesh.bs`（168 条判线，`bash tests/run.sh =step_mesh`）、
  `tests/cases/step_view.bs`（23 条判线，`bash tests/run.sh =step_view`）、
  `tests/cases/step_brep.bs`（18 条判线，`bash tests/run.sh =step_brep`）、
  `tests/cases/step_corpus.bs`（55 条判线，`bash tests/run.sh =step_corpus`）
- 统一门禁：`bash tests/cad_gate.sh`（串 step21 / step_mesh / step_view / cadmcp），已接入 `tests/all_gates.sh`

## 当前边界

- 不做 EXPRESS schema 语义校验 / 实体属性合法性检查
- 三角化子集：高密度 B-spline 修剪环（如 >512 点）按 UV 形状抽稀后三角化；H2 3 个闭曲面退化/双缝线面通过
  双缝线 pcurve 连续选择与零 UV 面积 3D 投影回退已覆盖
- 挤出/旋转以开放平面轮廓网格（如单面/带孔平面）为输入；不支持对封闭实体做布尔/特征历史重建
- 解析质量属性覆盖单实体圆柱/中空圆柱/圆锥/球/半球，其余实体回退网格近似；自交检测为粗略非相邻三角对检测
- STEP 写回保留产品名/颜色/毫米单位，但装配层级在导出时展平为单产品网格
- 不覆盖裁剪/非整椭圆 pcurve 情形
- 写回为最小 AP203 `FACETED_BREP` 网格（不保留颜色、产品层级与装配关系）
- Part 21 字符串转义（`\X2\...\X0\` / `\X4\...\X0\` / `\S\c` / `\X\hh` / `\N\` / `\\`）已解码为 UTF-8
