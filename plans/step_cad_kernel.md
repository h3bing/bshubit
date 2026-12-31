# STEP 文件格式 CAD 内核实施计划（bshubit）

> 状态：**Phase 0/1/2 完成；Phase 3 进行中（mesh 级 BSP CSG boolean + 偏移/薄壁 `offset`/`shell`/`repair`/轴对齐盒 chamfer/section（含 SVG），stepmcp 17 工具；圆角/倒角待后续）** · 2026-12-31
> 目标：在 bshubit 内实现一个**无第三方运行时依赖**的 STEP（ISO 10303）读取 / 几何求值 / 三角化 / 预览工具，并分阶段演进到 B-rep CAD 内核。
> 本计划不承诺“一步到位的完整 CAD 内核”；每一阶段有独立验收和 go/no-go。

---

## 一、目标、范围与非目标

### 1.1 最终愿景

把 STEP（优先 AP203 / AP214，后续 AP242 子集）变成 bshubit 可消费、可展示、可转换、可（逐步）编辑的几何能力：

1. 读 STEP → 内部 CAD 模型（产品/装配 + 形状 + 单位 + 颜色）
2. 几何求值 → 三角化 → `HubMesh` → 现有 3D 渲染 / 导出 STL / GLB / OBJ
3. 暴露成 `stepmcp`（工作台可调用）与可选 agent 工具
4. 后续再演进到 B-rep 拓扑、缝合/校验、基本特征、布尔/圆角

### 1.2 阶段性目标（建议）

| 阶段 | 产物 | 验收 |
|---|---|---|
| **Phase 0** Spike（2 周） | STEP Part 21 解析器 → 实体 IR；小型 AP203/214 样本 | 能解析样本文件，统计实体数/包围盒；坏输入优雅报错 |
| **Phase 1** 只读查看器 + `stepmcp`（3–5 人月） | AP203/214 核心几何/拓扑子集；曲线/曲面求值；三角化到 `HubMesh`；PNG 渲染；STL/GLB 导出；`stepmcp` | 10–20 个样本可解析、三角化、渲染、导出；MCP 工具门禁通过 |
| **Phase 2** B-rep + 写回（3–5 人月） | 完整拓扑、缝合/有效性检查、测量、基本变换/挤出/旋转、STEP 写回 roundtrip | roundtrip 关键读数一致；50+ 样本回归；错误路径覆盖 |
| **Phase 3** 实体建模运算（6–12+ 人月，独立立项） | 布尔（并/差/交）、圆角/倒角、抽壳/偏移 | 曲面-曲面求交 + 修剪 + 拓扑重建稳定；语料/模糊测试门禁 |
| **Phase 4（可选）** AP242 增强 / 装配 / 颜色 / 单位 / PMI / GUI 3D 交互 | 按需要排期 | 按交付目标定义 |

### 1.3 非目标（Phase 1–3 不做）

- 与 OpenCASCADE / Parasolid / ACIS 功能对等（那是 5–10+ 人年、数十年级目标）
- 参数化历史树 / 特征树回滚 / 约束求解器
- 有限元仿真、CAM/加工、渲染器光追/GPU 管线
- STEP XML（ISO 10303-28）、IGES/JT 等其它 3D 交换格式（除非另立需求）
- AP242 PMI/几何公差全量语义、LONG_TERM_ARCHIVING
- 把外部 CAD 内核链接进运行时（违反本仓“不引黑盒依赖”的约束；测试裁判除外）

---

## 二、现有地基与缺口

### 2.1 可复用

| 模块 | 现状 | 用途 |
|---|---|---|
| `L4-domain/media/hub_mesh.bs` | 166 行，F32 顶点 + U32 三角形 + AABB | 三角化结果的统一承载；导出 STL/GLB/OBJ |
| `L4-domain/media/hub_scene3d.bs` / `hub_camera.bs` / `hub_mat4.bs` | 场景节点树、TRS/四元数、4×4 矩阵 | 装配变换、相机、渲染入口 |
| `L4-domain/media/hub_scene_render.bs` | 214 行，画家算法平面着色 | Phase 1 预览够用；后续补裁剪/Z-buffer/线框 |
| `L4-domain/media/hub_sdf.bs` | 8,608 行，SDF CSG + marching tetrahedra/dual contouring + STL/PLY/GLB | 隐式建模互补；**不是** STEP B-rep |
| `L4-domain/codec/data/mesh_formats.bs` / `gltf.bs` | OBJ/STL、GLB 读写 | STEP 三角化后导出 |
| `L4-domain/codec/document/svg.bs` / `dxf.bs` / `L4-domain/document/doc_vector.bs` | 2D 矢量/文档 | 2D 预览、截面、与文档管道衔接 |
| `L6-app/agent/mcp/*` + `mcp_common.bs` | 9 个现成 MCP 服务（含 `stepmcp`） | `stepmcp` 直接套用 stdio JSON-RPC / 工具 schema / 测试骨架 |
| `docs/`、`tests/cases/`、`tests/*.sh`、`all_gates.sh` | 头注/@score/审计/门禁体系 | 新模块需同步注册和基线 |

### 2.2 缺口（必须新写）

- STEP Part 21（ISO 10303-21）解析：物理文件、HEADER、DATA 段、`#id = TYPE(...)`、参数/字符串转义、引用
- EXPRESS schema 实体模型：AP203/214/242 的实体/属性/继承/SELECT 类型（核心子集先做）
- 3D 数学：Vec3/四元数/曲线/曲面（NURBS、有理 B-spline、节点向量、基函数、导数）
- B-rep 拓扑：Vertex/Edge/Wire/Face/Shell/Solid、朝向、容差、pcurve
- 曲线/曲面求交、修剪、离散化、缝合/修复
- 布尔、圆角/倒角、抽壳/偏移、拓扑重建
- 装配/颜色/材质/单位/PMI、STEP 写回与校验
- STEP 样本语料与外部裁判（仓内目前没有任何 `.step`/`.stp`/`.iges` 样本）

---

## 三、模块落点（建议）

新增 L4 子域（满足“至少两个 L5/L6 消费者”准入：`stepmcp` + 后续 agent 工具/预览/导出）：

```
L4-domain/cad/
  hub_step21.bs       # Part 21 词法/语法 → 实体 IR（arena + 引用表 + 参数值）
  hub_step_schema.bs  # EXPRESS 核心实体注册表 + 类型化参数访问（子集，可脚本生成）
  hub_step_doc.bs     # STEP 文档模型：实体表、引用校验、HEADER/单位/产品骨架
  hub_cad_geom.bs     # Vec3/Quat、NURBS 基函数/节点、曲线求值（线/圆/椭圆/B-spline/trim）
  hub_cad_surf.bs     # 曲面求值（平面/圆柱/圆锥/球/环面/回转/拉伸/NURBS）、UV/法线/投影/求交
  hub_cad_brep.bs     # B-rep 拓扑（索引式 Vertex/Edge/Wire/Face/Shell/Solid）+ 朝向/容差
  hub_cad_tess.bs     # 面/边离散 → HubMesh（含顶点焊接、法线/颜色）
  hub_cad_io.bs       # STEP 读/写适配、单位换算、产品/装配、颜色/材质映射
  hub_cad_measure.bs  # 包围盒/面积/体积/距离等测量
  hub_cad_ops.bs      # Phase 2：变换/挤出/旋转；Phase 3：布尔/圆角/抽壳
```

上层：

- `L6-app/agent/mcp/stepmcp_lib.bs` + `stepmcp.bs`（stdio MCP，复用 `mcp_common.bs`）
- 可选：`L6-app/agent/tools/tool_cad.bs`（把 STEP 能力挂进内置工具注册表）
- 可选：`L6-app/gui/` 3D 预览/选择（Phase 4）
- `tests/cases/step21.bs`、`step_geom.bs`、`step_tess.bs`、`stepmcp.bs`、`step_feature.bs`、`cadmcp.bs`
- `tests/data/step/`：小型手工 STEP 夹具（AP203 盒体、AP214 颜色、装配变换、NURBS 曲面）
- `docs/step_cad.md`（设计/边界）、`docs/stepmcp.md`（stepmcp 手册）

> 说明：几何/拓扑对象不进 `HubIrModel`（参考 `hub_mesh.bs` 的既有裁决：几十万节点 × 64B 会拖慢序列化）；STEP 实体用 arena/切片，几何用类型化缓冲区，文档 IR 只放引用/摘要。

---

## 四、Phase 0：Spike（2 周）

> 状态：**解析 + 只读查看已落地**（`hub_step21.bs` / `hub_step_query.bs` / `stepmcp`）；几何求值/三角化归 Phase 1。

目标：**用最小成本验证 STEP 解析与真实语料陷阱**，不写几何内核。

交付：
1. `hub_step21.bs`：Part 21 词法/语法 → `HubStepDoc`（实体 id/type/args；支持嵌套、字符串转义、注释、多 DATA 段、HEADER）
2. 一个最小 AP203/214 样本（盒体/圆柱）+ 一个畸形样本
3. `tests/cases/step21.bs`：
   - 解析实体数、类型名、引用完整
   - 坏输入（截断/未闭合/悬空 `#id`）拒绝且不崩
4. 输出：实体统计 + 坐标包围盒（仅对 cartesian_point 做简单扫描）

验收：
- 样本解析成功；畸形输入稳定拒绝
- 1 MB 级 STEP 解析在 1 秒内（目标；本机实测后写死到文档）
- 产出实体数/包围盒读数进金标

Go/no-go：能在一个真实/手工 AP203 文件上得到正确实体表和包围盒，才进入 Phase 1。

---

## 五、Phase 1：只读 STEP 查看器 + `stepmcp`（3–5 人月）

> **当前落地（2026-12-31 实测）**：`L4-domain/cad/` 已含 `hub_step21` / `hub_step_query` /
> `hub_step_mesh` / `hub_step_view`；`stepmcp` 已提供 help/inspect/tessellate/measure/render/
> export/transform/extrude/revolve/boolean/offset/shell/repair/chamfer/section/tree/validate 17 工具；特征树初版 hub_step_feature；门禁 `tests/cad_gate.sh` 已接入 `all_gates.sh`（69 道）。
> 曲面覆盖：平面/圆柱/圆锥/球面/环面/旋转面/B-spline（含复合理性）/装配关系变换；真实样本
> `B2HH6-14-A-84-CW.step` 1,707/1,707 面、`H2HH6-14-B-8478A.step` 1,950/1,954 面可三角化；
> 解析 10 万实体级文件约 1–3 s，整文件三角化约 22–23 s（含曲率细分）。
> 性能预算（本机 4 核）：解析 10 万实体级 ≤ 5 s（实测约 2–3 s）；导出/渲染/校验小件 < 1 s；
> 大文件三角化 ≤ 60 s（实测 22–23 s）。B-spline 曲面多边界孔洞、装配关系变换、STEP 写回、
> 逐分量统计/质心/惯性/主惯性矩/顶点焊接/SURFACE_OF_LINEAR_EXTRUSION 已支持；>2048 边界点高复杂度修剪面与零面积 seam 面仍跳过；
> 完整 AP242/NURBS 截断留后续。

### 5.1 范围

- **Schema 子集**（先覆盖最常见的实体，约 30–60 类）：
  - 几何/拓扑：`cartesian_point`、`direction`、`vector`、`axis2_placement_3d`、`axis2_placement_2d`、`plane`、`cylindrical_surface`、`conical_surface`、`spherical_surface`、`toroidal_surface`、`b_spline_curve`、`b_spline_curve_with_knots`、`rational_b_spline_curve`、`b_spline_surface`、`b_spline_surface_with_knots`、`rational_b_spline_surface`、`line`、`circle`、`ellipse`、`trim_curve`、`composite_curve`、`surface_curve`、`pc_curve`、`vertex_point`、`edge_curve`、`oriented_edge`、`edge_loop`、`face_outer_bound`、`face_bound`、`face`、`advanced_face`、`closed_shell`、`open_shell`、`manifold_solid_brep`、`shell_based_surface_model`
  - 组织/单位/颜色：`product`、`product_definition`、`shape_representation`、`advanced_brep_shape_representation`、`(length)unit`、`si_unit`、`conversion_based_unit`、`colour_rgb`、`styled_item` 等
- 单位换算（mm / inch → 统一 mm，写进模型）
- 装配/实例变换（`mapped_item` / `context_dependent_shape_representation` / `next_assembly_usage_occurrence` 子集）
- 曲线/曲面求值：域、点、一阶导、法线、UV 投影（迭代/细分）
- 修剪边离散、面三角化、顶点焊接、三角形朝向
- 渲染预览：复用 `hub_scene3d` + `hub_scene_render`（先补近平面裁剪与 Z 排序/简单 Z-buffer 或足够可用的深度排序；线框/面片开关）
- 导出：`HubMesh` → STL（已有）/ GLB（已有）/ OBJ（已有）
- `stepmcp` 工具：
  - `help`
  - `inspect`：实体数、产品/装配数、单位、包围盒、三角面数（tessellate 后）
  - `tree`：产品/装配树
  - `tessellate`：体素/面片统计，可选导出路径
  - `render`：PNG image content（宽高、视角/相机）
  - `export`：STL/GLB/OBJ 落盘
  - `measure`：包围盒/表面积/体积（三角网格近似，明确标注）
  - `validate`：实体引用、缺几何、非流形/开放边等基础检查

### 5.2 验收

- 10–20 个真实 STEP（不同 CAD 导出）能解析并三角化，无崩溃
- 导出 STL/GLB 可被外部工具（如 meshlab/python 解析器）读回
- 渲染 PNG 非空；`stepmcp` 单元测试 30–50 判线
- 解析/三角化性能预算写进计划并实测（如 1 MB STEP < 1s / 10 万三角形渲染 < N 秒）

---

## 六、Phase 2：B-rep、缝合/校验、写回、基本特征（3–5 人月）

- 完整 B-rep 拓扑：顶点/边/环/面/壳/体，索引式存储 + 朝向 + 容差
- 缝合（sewing）：按容差合并边/顶点、修复小间隙、识别开放边/非流形边
- 有效性检查：封闭性、流形性、面朝向一致性、自交粗略检测、空/退化面
- 测量：体积/表面积/质心/惯性（解析优先，网格近似兜底并标注）
- 基本特征：平移/旋转/缩放、挤出（extrude）、旋转（revolve）
- STEP 写回：API 模型 → STEP AP203/214 子集；roundtrip 关键读数一致（实体数、包围盒、体积误差）
- 装配/颜色/单位（AP203/214 子集）
- 测试：50+ 样本回归；错误路径（坏引用、缺单位、非流形、超大坐标）

---

## 七、Phase 3：布尔 / 圆角 / 抽壳 / 偏移（6–12+ 人月，独立立项）

必须先完成 Phase 2，并满足以下前置再启动：

- 稳定的曲面-曲面求交框架（解析曲面解析解 + NURBS 细分/Newton 收敛）
- 修剪曲线生成与面分裂
- 拓扑重建与容差策略
- 外部裁判（OCCT / FreeCAD）+ 50+ 样本与模糊测试

范围：union / cut / intersect、fillet / chamfer、shell / offset、split/imprint/merge 子集。
风险：这是 CAD 内核最难、最容易返工的部分；建议单独接受评审与预算，不并进 Phase 1/2 承诺。

---

## 八、测试与外部裁判

- **内置样本**：`tests/data/step/` 手工最小样本（盒、圆柱、带色零件、装配、NURBS 面）+ 真实导出样本（注意许可证）
- **核心单测**：解析（`step21`）、几何求值（`step_geom`）、三角化（`step_tess`）、MCP（`stepmcp`）
- **外部裁判（仅测试/CI 可选）**：用 OCCT / FreeCAD / mesh 工具独立读取，比较实体数、包围盒、体积/面积、三角化结果（不运行时链接，不违反无三方依赖约束）
- **模糊/健壮性**：截断、坏引用、循环引用、超大 id、非法字符串、超大坐标；只许优雅拒绝
- **性能预算**：解析 1 MB、三角化 10 万面、渲染典型零件分别设上限；超出即红
- **门禁接线**：`tests/cad_gate.sh` 或并入 `all_gates.sh`；MCP 单元测试进 `run.sh`；文档/头注/@score/审计基线同步

---

## 九、风险与缓解

| 风险 | 影响 | 缓解 |
|---|---|---|
| 布尔/圆角鲁棒性 | 极高，可能耗尽预算 | 只做 Phase 1/2 只读+基础；Phase 3 单独立项，先做曲面求交原型再承诺 |
| STEP schema 庞大 | 映射/遗漏导致真实文件失败 | 用 EXPRESS schema 生成实体表；先核心子集；按真实样本逐步补；坏实体不崩、给明确错误 |
| NURBS/求交精度 | 几何错误难定位 | 先解析曲面（平面/柱/锥/球/环）+ 有理 B-spline 曲线；NURBS 曲面用细分+Newton；外部裁判比对 |
| BS 语言/代码量 | 代码量 8–17 万行级，可读性/编译/审计压力 | 几何不进 IR；用索引/切片；脚本生成 schema 表；每模块独立测试；拆分小模块 |
| 仓库门禁/审计基线 | 新模块影响 header/@score/重复簇/门禁道数 | 按现有 MCP/域模块模板注册；提前跑 `hub_audit` / `module_score`；必要时更新基线并写明理由 |
| 语料不足/许可 | 覆盖盲区 | 手工最小夹具 + 自建 writer + 公开样例筛选许可；外部裁判不入库 |

---

## 十、人力与进度估算

| 角色 | Phase 0 | Phase 1 | Phase 2 | Phase 3（可选） |
|---|---:|---:|---:|---:|
| 1 名工程师 | 2 周 | 3–5 月 | 3–5 月 | 6–12+ 月 |
| 2 名工程师 | 1–2 周 | 2–3 月 | 2–3 月 | 5–7 月 |

合计（1 人）：
- 只读查看器 + stepmcp：**约 3.5–5.5 月**
- 加 Phase 2 可编辑/写回：**约 7–10 月**
- 加 Phase 3 布尔/圆角：**约 15–22+ 月**（不含 Phase 4）

> 2 人并行时，Phase 1 可把 W1/W2/W3 与 W7 分开并行（解析/几何 vs 渲染/MCP），Phase 3 的曲面求交与拓扑重建仍建议同一人主导。

---

## 十一、下一步（先做这些）

1. 把本计划落成 `plans/step_cad_kernel.md`（当前文件）并评审范围。
2. 完成 Phase 0 的 2 周 spike：
   - 建 `L4-domain/cad/hub_step21.bs` + `tests/cases/step21.bs`
   - 手工生成 2–3 个最小 STEP 样本（AP203 盒体/圆柱 + 一个 AP214 简单装配）
   - 跑通“解析 → 实体表 → 包围盒 → 错误路径”
3. Phase 0 验收后，再决定 Phase 1 的人员/时间预算；不要先写曲面数学或布尔。

---

## 十二、参考（本仓现有能力）

- 3D 网格/场景/渲染：`L4-domain/media/hub_mesh.bs`、`hub_scene3d.bs`、`hub_scene_render.bs`、`hub_mat4.bs`、`hub_camera.bs`
- SDF 内核（隐式建模/CSG/网格化）：`L4-domain/media/hub_sdf.bs`
- 网格格式：`L4-domain/codec/data/mesh_formats.bs`（OBJ/STL）、`gltf.bs`（GLB）
- 2D CAD/矢量：`L4-domain/codec/document/dxf.bs`、`svg.bs`、`L4-domain/document/doc_vector.bs`
- MCP 模板：`L6-app/agent/mcp/mcp_common.bs`、`sdfmcp*`、`binmcp*`、`docmcp*`
- 文档/测试/门禁约定：`docs/hub_audit.md`、`docs/module_score.md`、`tests/all_gates.sh`、`tests/run.sh`
