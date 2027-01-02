# STEP + SDF 统一双内核（Unified Dual Kernel）

> 目标：**规则几何交给 STEP 内核，拓扑复杂/有机几何交给 SDF 内核**；两者在
> **同一棵特征树、同一套材质、同一个场景、同一个相机、同一套渲染与导出**里协作。
> 状态：**Phase 1 已落地**（`hub_sdf.bs` 已移入 `L4-domain/cad/`，SDF 成为特征树
> 的 `typ=9` 节点；统一场景 `hub_scene.bs`；统一导出含 DXF）；**Phase 3 的 MCP 合并已落地**
> （`caduni_lib.bs` 把三个 CAD 内核合成单进程 40 工具：主工具 16 个 +
> `step_*` 17 个 + `sdf_*` 7 个；独立 `stepmcp`/`sdfmcp` 服务端已退役，共享库继续复用）。按 `kernel` 标记的自动调度仍待接入。
> 对应代码：`L4-domain/cad/hub_step_feature.bs`、`hub_scene.bs`、`hub_cad_dxf.bs`、
> `hub_sdf.bs`、`hub_step_pbr.bs`、`L6-app/agent/mcp/caduni_lib.bs`。
> 测试：`tests/cases/unified_scene.bs`、`tests/cases/caduni.bs`。

## 1. 为什么双内核，而不是二选一

| | STEP 内核（`hub_step_*`） | SDF 内核（`hub_sdf`） |
|---|---|---|
| 表示 | 参数特征树 + 三角网格 + B-rep 子集 | 有符号距离场（节点树） |
| 强项 | 规则件、精确尺寸、可编辑 STEP | 平滑并/差/交、offset/shell、repeat、复杂拓扑/有机形 |
| 弱项 | 曲面相贯/共面布尔有数值边界 | 分辨率相关、非精确 CAD |
| 适合 | 板/法兰/轴/齿轮/螺母/支架 | 流道、晶格、软过渡、异形罩壳 |

统一不是把两者强行互转，而是**明确分工 + 明确边界**：规则件留在 STEP 保精度；
复杂形走 SDF；需要组合时在**同一棵树**里按节点类型求值。

## 2. 统一特征树 / 构造树

### 2.1 一个树对象

`hub_step_feature.bs` 的 `HubFt` 现在同时持有：

```
view HubFt:
    nodes, n_nodes, cap_nodes
    pts, n_pts, cap_pts
    sdf: Ptr      # SDF 构造树（一个 world），可为 0
    sdf_res: I32  # SDF 网格化默认分辨率
```

- 规则特征：`typ=1` 拉伸、`2` 旋转、`4` 抽壳、`5` 扫掠、`6` 倒角、`7` 圆角、`8` 布尔；
- **SDF 特征：`typ=9`**，作为当前实体的一个特征节点：
  - `prev`：作用前的实体；
  - `i0`（+152）：网格化分辨率；
  - `i1`（+156）：创建时捕获的 SDF root，支持同一棵树多个独立 SDF 特征；
  - `i2`（+160）：布尔模式，0=union、1=difference、2=intersection；
  - 节点名 `SDF`。
- `hub_ft_add_sdf(ft, body, op, res)` 创建；`hub_ft_set_sdf(...)` 修改；
- `hub_ft_sdf_world(ft)` 取得 SDF world，按 `hub_sdf` 原语/布尔/变换 API 构造；
- `hub_ft_eval_feature` 遇到 `typ=9` 时：SDF world → `sdf_to_mesh_dual`（非流形回退
  `weld`）→ 与 `prev` 网格做 `hub_step_boolean`。

这样「特征树」和「SDF 构造树」是**同一棵树**：模型可以按任意顺序混合规则特征与
SDF 特征，没必要再维护第二个并行的树。

### 2.2 统一材质

`hub_ft_set_material(ft, idx, color, metal, rough, emit)` 对**任意节点**设置 PBR；
未设置的节点沿 parent 继承。`hub_ft_eval_items` 把实体网格（无论最后特征是
STEP 还是 `typ=9`）连同有效材质交给 `hub_step_render_pbr_items`。
因此 STEP 件与 SDF 网格使用同一套材质、同一套 PBR 光照，不再有「SDF 只能
灰模、STEP 才有材质」的分裂。

### 2.3 统一场景与相机

`hub_scene.bs`：

```
view HubScene:
    ft: Ptr      # 唯一的特征树
    yaw, pitch, zoom   # 统一轨道相机
    res          # 统一 SDF 网格化分辨率
```

- `hub_scene_new/free`、`hub_scene_tree`、`hub_scene_set_tree`；
- `hub_scene_set_camera` / `hub_scene_camera`；
- `hub_scene_eval` / `hub_scene_eval_items` / `hub_scene_stats` / `hub_scene_check`；
- `hub_scene_render`（消费场景相机）/ `hub_scene_render_view`（临时覆盖）；
- `hub_scene_export(s, path, fmt)` 与 `hub_scene_export_dxf(s, path, axis)`。

## 3. 统一导出

`hub_scene_export` 的 `fmt`：

| fmt | 行为 |
|---|---|
| `stl` / `stl_ascii` | 统一网格写 STL（二进制/ASCII） |
| `obj` | 统一网格写 OBJ（含顶点色） |
| `glb` | 统一网格写 GLB（PBR 材质） |
| `step` / `stp` | STEP：纯 STEP 树保留可编辑 `BSH_FT_*`；含 SDF 子树时几何按网格写入（SDF 的合法出口），元数据仍保留节点结构 |
| `dxf` | 统一网格剪影投影按内置 GB/T 模板写 R12 DXF（图层/线型/字体/图框/标题栏），见下 |

DXF 由 `hub_cad_dxf.bs` 实现：

- `axis=0` 侧视（YZ）、`1` 正视（XZ）、`2` 俯视（XY）；
- 顶点按 1e-3 mm 量化去重，逐边统计相邻面在投影方向上的正/反面；
- 只输出**剪影边**（一正一反）与**边界边**，平面内部边不输出；
- 输出 GB/T 模板：`HEADER($ACADVER=AC1009/$INSUNITS=4/$MEASUREMENT=1/$LTSCALE/$TEXTSTYLE=GB)`、
  `TABLES(LTYPE/LAYER/STYLE)`（GB/T 18229 图层 01–16、GB/T 17450 线型、GB/T 14691 字体）、
  `ENTITIES`（GB/T 14689 A3–A0 图框 + GB/T 10609.1 180×56 标题栏 + 剪影 `LINE` 落 `01` 层）；
  模板 `resource/gb_dxf_template.json` 可覆盖，`hub_cad_dxf.bs` 内嵌同内容回退；
  详细标准依据见 [`docs/gb_dxf_template.md`](gb_dxf_template.md)；
- STEP 规则件与 SDF 网格共用同一出口（gbcadmcp/场景）；`sdf_dxf` 的 ray-march 投影
  DXF 暂留，待其迁移到统一场景后删除。

## 4. 内核关键字（第 3 问）

**要加，而且已经加了。** 统一树节点 `p15`（偏移 144）保存内核标记：

| 值 | 常量 | 含义 |
|---|---|---|
| 0 | `HUB_FT_KERNEL_AUTO` | 自动（默认） |
| 1 | `HUB_FT_KERNEL_STEP` | 强制 STEP 内核 |
| 2 | `HUB_FT_KERNEL_SDF` | 强制 SDF 内核 |

API：`hub_ft_set_kernel(ft, idx, kernel)` / `hub_ft_kernel(ft, idx)`（沿 parent 继承）。
`gbcadmcp` 的 `build` / `add_feature` / `update_feature` 已接受可选 `kernel` 字段，
会写入节点并在 `tree_json` 回显；拼错返回明确错误（不静默忽略）。

```json
{ "op": "extrude", "kernel": "step" }
{ "op": "smooth_union", "kernel": "sdf", "k": 3.0 }
```

`kernel` 目前是**提示/标记**而不是硬开关：它决定调度器优先考虑哪个内核，并让
模型能显式表达意图；真正按标记切换内核的自动调度在 Phase 3 接入。无法满足时
（例如对 SDF 节点要求精确 STEP 导出）回执应说明「按网格写入」。

## 5. 谁来选内核（第 4 问）

**默认 CAD 自动选，大模型只需在必要时覆盖。** 自动规则（按优先级）：

1. **拓扑/过渡**：平滑并/差/交、圆角过渡、offset/shell、repeat、晶格 → SDF；
2. **规则特征**：拉伸/旋转/扫掠/孔/槽/台阶/螺纹/齿轮/标准件 → STEP；
3. **精确交换**：要求 STEP 可编辑、精确尺寸、工程图 → STEP；
4. **导入网格**：STL/OBJ/GLB 等无参数面片 → 转 SDF 或走 STEP 网格节点；
5. **混合组合**：两侧都是规则件 → STEP BSP；一侧需要平滑 → 先把 STEP 件体素化/
   解析 SDF 化，再在 SDF 树里做平滑（Phase 2）。

大模型覆盖的场景：
- 明知要网格化后做布尔/平滑，先把它转成 SDF（`kernel:"sdf"`）；
- 需要保留某个中间特征做后续编辑（`kernel:"step"`）；
- 自动选择在共面/相切等数值边界上失败时，换内核重试。

理由：自动选择能覆盖 90% 的常规建模，避免让大模型记住内核细节；显式 `kernel`
保留少数需要精确控制的场景。调度器在自动选择后应在回执里说明用了哪个内核
（`kernel_used: "step"|"sdf"`），让模型可观测、可纠正。

## 6. 操作调度矩阵

| 左 | 右 | 操作 | 内核 |
|---|---|---|---|
| STEP | STEP | 任意布尔 | STEP BSP |
| SDF | SDF | 任意布尔/平滑 | SDF 节点树 |
| STEP | SDF | union/diff/intersection | SDF→Mesh，再 STEP BSP |
| STEP | SDF | 平滑过渡 | 需 Mesh→SDF（Phase 2） |
| 任意 | 任意 | 孔/槽/台阶 | STEP 特征树（extrude+`holes`/revolve） |
| 任意 | 任意 | 晶格/异形/repeat | SDF |

原则：能用规则特征就不用布尔；能用 SDF 平滑就不用网格布尔；两个都是规则件→
STEP；混合且要平滑→Phase 2。

## 7. 转换算法

### 7.1 SDF → Mesh（已有）

`sdf_to_mesh`（marching tetrahedra）、`sdf_to_mesh_weld`（焊接）、
`sdf_to_mesh_dual`（dual contouring，三角更少）、`sdf_to_mesh_dc`（自适应）。
`hub_ft_sdf_mesh` 优先 dual，出现开边/非流形则回退 weld。

### 7.2 Mesh → SDF（Phase 2）

- 均匀网格或 BVH 最近三角形查询；
- 射线奇偶 / 广义绕数判定内外；
- 窄带 + 三线性插值，作为 `SDF_GRID` 节点接入 `sdf_eval`；
- 规则件也可直接用解析 SDF（box/cylinder/cone），避免体素化误差。

## 8. Phase 1 实测

`tests/cases/unified_scene.bs`（已进 `tests/cad_gate.sh`）：

- STEP 40×30×10 板（12 三角，体积 12000）+ SDF 球心 (40,15,5) r12，`res=16`；
- SDF dual contouring：**2220 三角**；
- 树内 `union`：**5118 三角，体积 17071.5**（12000 + 7238 − 2166）；
- 树内 `difference`：**3566 三角，体积 9878.9**；
- 统一材质 + 统一相机渲染 PNG；统一导出 STL/OBJ/GLB/STEP/DXF 全部成功；
- DXF 含 `ENTITIES`/`LINE` 与 GB 模板标记（图层/线型/字体）；17 个断言全过；
- 精确 Python 诊断（`tests/tools/cad_mesh_diag.py`）对 union/diff 给出
  `boundary=0 / nonmanifold=0 / flipped=0`。

注意：`hub_step_mesh_check` 用 1e-3 量化，会把 dual contouring 的近重合顶点合并后
报 6 条非流形边（保守误报）；双内核基准以**精确诊断 + 体积/bbox/三角数**为准。

### 8.1 统一 MCP 路由（caduni）

`L6-app/agent/mcp/caduni_lib.bs` 把三个 CAD MCP 合进同一个 `bin/gbcadmcp` 进程：

- 主工具（`gbcadmcp` 16 个）保持原名：`help` / `build` / `tree_*` / `assembly_add` /
  `part_add` / `body_add` / `add_feature` / `update_feature` / `set_part_transform` /
  `set_material` / `evaluate` / `render` / `export`（含 `format=dxf` 与 `axis`）；
- `stepmcp_lib` 17 个工具统一加 `step_` 前缀（`step_help`、`step_inspect`、`step_tessellate`、
  `step_measure`、`step_export`、`step_transform`、`step_tree`、`step_validate`、
  `step_extrude`、`step_revolve`、`step_boolean`、`step_offset`、`step_shell`、
  `step_repair`、`step_chamfer`、`step_section`、`step_render`）；
- `sdfmcp_lib` 7 个工具统一加 `sdf_` 前缀（`sdf_help`、`sdf_build`、`sdf_inspect`、`sdf_tx`、
  `sdf_export`、`sdf_render`、`sdf_dxf`）。

实现：`caduni_handle(line)` 只解析一次 JSON-RPC；`tools/list` 首次调用时把三份工具表
按 `"name":"` 模式插入前缀合并成合法 JSON 并缓存（40 个唯一工具）；`tools/call` 剥去前缀
并就地改写 `params.name` 后路由到 `stepmcp_call_tool` / `sdfm_call_tool` /
`gbcadmcp_call_tool`；`initialize` 返回统一说明（含联系邮箱与三类工具提示）；
`resources/*` 与 `prompts/*` 委托 `gbcadmcp_handle`；通知不回包但副作用仍执行。
`gbcadmcp.bs` 启动时调用 `sdfm_init()`，退出时 `caduni_free()` + `sdfm_free()`。
独立 `stepmcp` / `sdfmcp` 服务端已退役，工具行为由 `step_*` / `sdf_*` 路由保持不变。

## 9. 路线图与已知边界

| 阶段 | 内容 | 状态 |
|---|---|---|
| Phase 1 | 树内 `typ=9`、统一场景/材质/相机/渲染、STL/OBJ/GLB/STEP/DXF 导出 | **已完成** |
| Phase 2 | Mesh→SDF（体素/BVH + `SDF_GRID`），STEP 件参与 SDF 平滑 | 待做 |
| Phase 3 | MCP 统一路由（`step_*`/`sdf_*` 并进 gbcadmcp）+ 按 `kernel` 自动调度（回执含 `kernel_used`）；`cad_suite` 增双内核组 | 部分完成（统一路由与 `kernel` 字段已落地；自动调度待做） |
| Phase 4 | SDF 子树序列化（`BSH_FT_SDF` / `.hubsdf` 伴生）与 roundtrip | 待做 |

已知边界：

- SDF 子树目前**不落 STEP 参数**，只把网格写入；导入时 `typ=9` 节点没有 SDF world，
  该特征为空操作（几何已随网格写入，但不能再编辑），完整 roundtrip 需 Phase 4；
- 一个特征树共用**一个 SDF world**（多个 typ=9 节点各自记住 root，可独立布尔），
  暂不支持每个节点挂不同 world；
- DXF 是剪影线框，不做隐藏线消除/剖切/标注；图层/线型/字体/图框/标题栏按
  `docs/gb_dxf_template.md` 的 GB/T 模板输出；
- 混合布尔的精度受 `res` 限制；规则件不要为了统一而体素化；
- `sdf_dxf` 仍是 ray-march 投影（多视图/分层），
  暂未迁到统一 `hub_cad_dxf`；统一出口见 `gbcadmcp` 的 `export format=dxf` 与 `sdf_dxf` 后续迁移；
- 坐标统一 **Z-up + mm**；SDF 内核侧工具的 Y-up 在边界转换。

## 10. 结论

- SDF 已并入 `L4-domain/cad/`，STEP/SDF 共用一棵特征树、一套材质、一个场景、
  一个相机、一套 PBR 渲染与导出；
- 新增 `kernel` 关键字（auto/step/sdf），默认 CAD 自动选、模型可覆盖；
- 规则件继续走 STEP 保精度，复杂形走 SDF；组合边界清晰，基准可复跑。

> AI生成
