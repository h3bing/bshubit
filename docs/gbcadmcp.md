# gbcadmcp — JSON 特征树驱动的 CAD 建模 MCP

> 仓库：<https://gitee.com/h3bing/bshubit> · 落点：`L6-app/agent/mcp/gbcadmcp.bs` + `gbcadmcp_lib.bs` + `caduni_lib.bs`
> 内核：`L4-domain/cad/hub_step_feature.bs` + `hub_scene.bs` + `hub_cad_dxf.bs` + `hub_sdf.bs` + `hub_step_view.bs` + `hub_step_mesh.bs` + `hub_step_boolean.bs`
> 门禁：`tests/cases/gbcadmcp.bs` → `tests/expected/gbcadmcp.out`（`bash tests/run.sh =gbcadmcp`）+
>   `tests/cases/caduni.bs` → `tests/expected/caduni.out`（统一路由，`bash tests/run.sh =caduni`）

## 定位

上层 CAD 建模 MCP，与 SDF 内核一样采用「大模型负责建模决策，MCP 只做几何内核」的工作方式：

**大模型生成 JSON 特征树 → `gbcadmcp` 建模/渲染/统计回执 → 回馈给大模型修改 → 再提交 → 导出模型文件**

`gbcadmcp` 不直接接受网格写 STEP；`export format=step` 只能通过特征树求值写出，并在标准几何之外内嵌
`BSH_FT_NODE` / `BSH_FT_POINT` 自定义实体，供 `tree_import` 恢复为可编辑特征树。

底层任意 STEP 的解析、查看、测量、校验与网格级运算以 `step_*` 工具提供，见 [`docs/stepmcp.md`](stepmcp.md)。

**`bin/gbcadmcp` 是统一 CAD MCP 入口**（`caduni_lib.bs`）：同一个进程合并了特征树建模与两套底层内核，
共 40 个工具 —— 本页的 16 个主工具保持原名，STEP 底层内核的 17 个工具加 `step_` 前缀，
SDF 内核的 7 个工具加 `sdf_` 前缀（见本页末「统一 CAD MCP 路由」）。独立 `stepmcp`/`sdfmcp`
服务端已退役，共享库 `stepmcp_lib.bs`/`sdfmcp_lib.bs` 继续由本服务复用。

## 怎么跑

```bash
make gbcadmcp                    # → bin/gbcadmcp
bin/gbcadmcp                     # stdio MCP，一行一条 JSON-RPC
bin/bshost L6-app/agent/mcp/gbcadmcp.bs --run < requests.jsonl
```

MCP 配置（示例以项目根为工作目录；`--config` 可指定其它配置）：

```json
{ "mcpServers": { "gbcadmcp": { "command": "bin/gbcadmcp" } } }
```

`bin/gbcadmcp --config config/mcp.json` 读取项目内配置；默认按
`./config/mcp.json` → `<exe>/../config/mcp.json` → `<exe>/config/mcp.json` 查找。
**不使用环境变量、不使用硬编码绝对路径**：路径一律项目相对，输出默认落
`out_dir`（`.temp/mcp`，项目内）。配置键：

| 键 | 含义 |
|---|---|
| `resource_root` | 资源目录（默认 `resource`） |
| `font` | 字体文件（默认 `resource/LXGWWenKai-Regular.ttf`） |
| `out_dir` | 默认输出目录（默认 `.temp/mcp`） |
| `log` / `log_<server>` | 请求日志开关 |
| `autosave_<server>` | 自动落盘路径（空=关闭） |
| `gui_root` / `ckb_root` | guimcp 资源根 / 代码索引根 |

`make gbcadmcp` 构建交付件；`--help` 会打印 `--config` 用法。

## JSON 特征树

```json
{
  "name": "LiveAsm",
  "parts": [
    {
      "name": "Base",
      "transform": {"translate": [0, 0, 0], "scale": [1, 1, 1], "rotate": [0, 0, 0]},
      "bodies": [
        {
          "name": "Body1",
          "features": [
            {"type": "extrude", "profile": [[0,0,0],[40,0,0],[40,30,0],[0,30,0]], "dx": 0, "dy": 0, "dz": 10},
            {"type": "fillet", "size": 2}
          ]
        }
      ]
    }
  ],
  "assemblies": []
}
```

规则：

- 根对象是一个装配；`assemblies` 可递归嵌套子装配。
- 装配下有 `parts`，零件有 `transform` 和 `bodies`；零件也可直接写 `features`（隐式 `Body`）。
- 零件的 `body`（单数对象）等价于只含一个实体的 `bodies`；`bodies` 与 `body` 同时给出、`bodies` 不是数组、或 `bodies` 为空数组都直接报错，不会静默回退。
- 每个 body 的 `features` 按顺序应用，后面的特征以前面的结果为基础（如 `extrude` 后跟 `shell`/`chamfer`/`fillet`）。
- 简单特征：`extrude`、`revolve`、`sweep`、`shell`、`chamfer`、`fillet`。
- 布尔特征：`{"type":"boolean","op":"union|difference|intersection","a":<feature>,"b":<feature>}`，支持任意嵌套；
  也可用 `operands:[<feature>,...]` 做 n 元链式组合（union/difference/intersection 按左到右）。
- `profile` / `path` 为 `[[x,y,z], ...]`；`extrude` 用 `dx/dy/dz`；`revolve` 用 `axis/angle/segments`；
  `sweep` 用 `profile+path`；`shell` 用 `thickness`；`chamfer`/`fillet` 用 `size`。
- `extrude`/`sweep` 额外支持 `"holes": [[[x,y,z],...], ...]`：孔轮廓在 build 时按最右 x 降序
  桥接进外轮廓（与 STEP 带孔面同口径），再直接挤出/扫掠，得到**精确带孔实体**（平板、法兰、
  齿轮、螺母等），避免“平面×柱面”布尔在相贯处的残差。多个孔、圆孔/长圆孔/矩形槽均可；
  孔必须位于 XY 平面外轮廓内部。
- 口径：`shell` 为面等距薄壁（盒：壁厚均匀 t，体积=外盒−(w−2t)(h−2t)(d−2t)；非盒网格走**通用面等距 miter**：
  逐面法向偏移、顶点取相邻偏移平面最小二乘交点，圆柱壳壁厚均匀且不自交，体积=外圆柱−内圆柱）；
  `chamfer`/`fillet` 是「12 条棱全倒角/圆角 + 8 个角」（**仅轴对齐盒**；chamfer size=s 切除 2s²(a+b+c)−16s³/3）；
  对非盒实体（如圆柱）会明确报错 `chamfer/fillet support axis-aligned box solids only`，不静默产出坏网格；
  `sweep` 把 profile 居中到路径起点（bbox 平移、体积不变）；**2 点直线路径**为直棱柱，
  **>2 点折线路径**按逐段棱柱布尔并集求值（弯头为正确并集，体积=两段并集而非两段之和）；
  `revolve` 整周旋转若轮廓沿轴无跨度（零体积扁环）会明确拒绝。
- `profile` 也可写成便捷形状：`{type:rect,w,h}`、`{type:circle,r,segments?}`、`{type:polygon,points:[[x,y,z],...]}`；`extrude` 可用 `depth` 代替 `dz`。
  校验：`w/h/r` 必须是正有限数，`polygon` 与裸点数组至少 3 点，`extrude/revolve` 必须有合法 `profile`，`sweep` 的 `path` 至少 2 点。
- 复杂零件 = 简单特征通过布尔运算组合；`tree_json` 会以嵌套 `a`/`b` 形式返回布尔树，便于修改后再次 `build`。
- 装配最多嵌套 32 层、布尔/特征嵌套最多 64 层；`tree_import` 导入的特征树若含环或超深，`tree_json` 会返回明确错误而不是崩溃。

## 主工具（16 个）

| 工具 | 作用 | 关键参数 |
|---|---|---|
| `help` | 手册：流程、JSON schema、工具形状 | `topic?` |
| `build` | 原子应用整棵 JSON 特征树：求值出非空网格后才替换当前树，失败时旧树保留，返回节点/网格统计/提示 | `tree`（对象或 JSON 字符串）、或直接传 `parts`/`assembly` |
| `tree_json` | 把当前特征树导出为规范化 JSON（可修改后喂回 `build`） | 无 |
| `tree_create` | 新建空特征树（装配根） | `name?` |
| `tree_import` | 导入含 `BSH_FT_*` 元数据的可编辑 STEP 并恢复特征树 | `path` |
| `tree` | 列出特征树节点（id/kind/type/parent/prev/name） | 无 |
| `assembly_add` | 增加装配节点 | `name?`, `parent?` |
| `part_add` | 增加零件节点 | `name?`, `parent?` |
| `body_add` | 增加实体节点 | `name?`, `part?` |
| `add_feature` | 增量向 body 添加特征 | `body`, `kind`, `profile?`, `path?`, `holes?`（extrude/sweep）, `dx/dy/dz`, `axis/angle/segments`, `thickness`, `size`, `op/a/b`（boolean）, `kernel=auto|step|sdf`（可选内核提示） |
| `update_feature` | 按 id 修改已有特征参数 | `id` + 同 `add_feature`（`holes` 仅 extrude/sweep；revolve 会明确拒绝） |
| `set_part_transform` | 设置零件平移/缩放/旋转 | `part`, `dx/dy/dz`, `sx/sy/sz`, `rx/ry/rz` |
| `evaluate` | 求值并返回统计 | `triangles/surface_area/volume_approx/watertight/components/bbox` |
| `render` | 求值并渲染 PNG（MCP image content），可同时落盘 | `w/h/yaw/pitch/zoom/path` |
| `export` | 求值并导出模型文件 | `out`, `format=step|stl|stl_ascii|obj|glb|dxf`, `axis=0|1|2`（dxf 视图，默认 2；GB/T 模板见 [`docs/gb_dxf_template.md`](gb_dxf_template.md)） |

`build` 回执示例：

```json
{"ok":true,"nodes":8,"parts":1,"bodies":1,"features":5,"points":12,
 "triangles":138,"surface_area":6200,"volume_approx":13800,
 "watertight":true,"components":1,"bbox":{"min":[0,0,0],"max":[60,40,12]},
 "hint":"render for PNG or export format=step|stl|stl_ascii|obj|glb|dxf; tree_json returns editable JSON"}
```

`kernel` 会记到节点的内核标记位并在 `tree_json` 回显；拼错返回明确错误。
`export format=dxf` 走统一剪影投影（`axis=0` 侧视 / `1` 正视 / `2` 俯视，默认 2），
按内置 **GB/T 制图模板**写 R12 DXF：GB/T 18229 的 01–16 图层（颜色/线型/线宽）、
GB/T 17450 线型、GB/T 14691 长仿宋字体样式（`gbenor.shx`/`gbeitc.shx` + `gbcbig.shx`，宽高比 0.7）、
GB/T 14689 A3–A0 图框（装订边 a=25、c=5/10，自动升幅）和 GB/T 10609.1 的 180×56 标题栏；
模型剪影默认落 `01` 粗实线层，规则件与 SDF 网格共用同一出口。模板文件为
`resource/gb_dxf_template.json`（`hub_cad_dxf.bs` 内嵌同内容回退，独立二进制无需外部资源），
标准依据与模板 schema 见 [`docs/gb_dxf_template.md`](gb_dxf_template.md)。

`export format=step` 返回 `editable:true`；该 STEP 可被 `tree_import` 读回并继续修改求值。
`render` 的 `image` content 类型为 `image/png`，文本部分同时返回尺寸、yaw/pitch/zoom、PNG 字节数与网格统计。

## 统一 CAD MCP 路由（step_* / sdf_*）

`caduni_handle(line)` 是整个服务的唯一 JSON-RPC 入口：

- `initialize`：返回统一 `serverInfo.name="gbcadmcp"` 与说明（主工具 + `step_*` + `sdf_*`，
  联系邮箱 `h3bing@163.com`）；
- `tools/list`：首次调用时合并三份工具表并缓存为合法 JSON，共 **40 个唯一工具**：
  主工具 16 个（原名）+ `step_*` 17 个（`step_help`/`step_inspect`/`step_tessellate`/
  `step_measure`/`step_export`/`step_transform`/`step_tree`/`step_validate`/`step_extrude`/
  `step_revolve`/`step_boolean`/`step_offset`/`step_shell`/`step_repair`/`step_chamfer`/
  `step_section`/`step_render`）+ `sdf_*` 7 个（`sdf_help`/`sdf_build`/`sdf_inspect`/
  `sdf_tx`/`sdf_export`/`sdf_render`/`sdf_dxf`）；
- `tools/call`：按前缀剥掉 `step_`/`sdf_` 后路由到 `stepmcp_call_tool` /
  `sdfm_call_tool`；其余交给 `gbcadmcp_call_tool`（未知工具返回 `-32602`）；
- `resources/*`、`prompts/*`：委托 `gbcadmcp_handle`（统一手册、场景资源与 `cad_model` 提示词）；
- 通知（无 `id`）不回包，但副作用照常执行（如 `sdf_build` 落树）；
- 非法 JSON 回 `-32700`，未知方法回 `-32601`。

`gbcadmcp.bs` 启动时先 `sdfm_init()`（SDF 表与日志/自动落盘配置），退出时
`caduni_free()` + `sdfm_free()`。`step_*`/`sdf_*` 工具分别在 `stepmcp_lib.bs`/
`sdfmcp_lib.bs` 中实现，合并只是在 `gbcadmcp` 进程内做前缀路由；日志与自动落盘
统一走配置键 `log_gbcadmcp` / `autosave_gbcadmcp`。

## 支撑能力

- 装配：多装配/多零件/多实体层级 + 零件刚体变换（平移/缩放/X→Y→Z 旋转）；
- 特征：`extrude`、`revolve`、`sweep`、`shell`、`chamfer`（轴对齐盒）、`fillet`（轴对齐盒）；
- 布尔：`union` / `difference` / `intersection`，嵌套或 `operands` 链式组合任意多简单特征；
- 可编辑 STEP roundtrip：`hub_ft_export_step` 写标准几何并内嵌 `BSH_FT_NODE` / `BSH_FT_POINT`，
  `hub_ft_import_step` 读回特征树；
- 反馈闭环：每次 `build`/`evaluate`/`render`/`export` 都返回确定性的节点数、三角数、面积、体积、
  水密、连通分量、包围盒与错误定位信息，供大模型自我修正。

## 边界

- 当前轮廓由平面多边形顶点表示；尚无约束草图、圆/圆弧/样条草图实体。
- 倒角/圆角当前仅支持轴对齐盒；一般实体的任意边圆角/倒角仍待后续。
- 导出 STEP 的标准几何是网格级 `FACETED_BREP`，`BSH_FT_*` 元数据只有本内核能恢复为特征树。
- 底层 STEP 解析/查看/测量/网格运算请使用 `step_*` 工具；
  SDF 复杂拓扑建模/渲染/导出使用 `sdf_*` 工具。

## 常见规则机械零部件（推荐口径）

目标：常见规则件**一次成型、水密、无自交**；复杂自由曲面暂不追求精确（可简化）。
优先用**单轮廓挤出/单旋转轮廓**，其次才是布尔：

| 零件 | 推荐特征 | 说明 |
|---|---|---|
| 平板/安装板（光孔、长圆孔、方槽） | `extrude` + `holes` | 外轮廓 + 孔数组，一次挤出；17/17 个机械件基准全绿 |
| 法兰/垫圈/隔套/衬套/带法兰衬套/滑轮/沉孔盘 | 单条 `revolve` 轮廓 | 台阶、V 槽、沉孔都画进轮廓；轴线方向一次成型 |
| 齿轮/六角螺母 | 多边形外轮廓（或外轮廓 + 中心孔）`extrude` + `holes` | 齿形用多边形近似；中心孔走 `holes` |
| 六角螺栓（简化） | 六棱柱 `extrude` ∪ 圆柱 `revolve` | 头/杆一次并集；螺纹省略 |
| L/U 支架、V 块、T 槽板 | 凹多边形 `extrude`（+ `holes`） | 凹槽/槽口画进截面轮廓，避免布尔 |
| 阶梯轴/锥轴/圆头销 | 单条 `revolve` 轮廓 | 台阶与倒角画进母线 |
| 沉头/沉孔（偏心） | 布尔（圆柱/圆锥 cutter） | 常见但仍有平面×柱面残差，属简化口径；圆盘中心沉孔请用 `revolve` 轮廓 |

基准：`config/cad_suite.json` 的 `mechanical` 组（17 件）纳入 `tests/data/cad_suite_baseline.json`；
`tests/tools/cad_suite.py --fast --only mech.` 可单独复核（体积/水密/自交/共面重叠/多视角）。

## 测试基准（配置驱动）

- `tests/tools/cad_suite.py`：逐特征/退化输入/布尔矩阵/曲面布尔/变换装配/特征序列/
  尺度（mm/m/µm）/输入校验/50+ STEP 语料/可编辑 STEP roundtrip 的基准驱动；
  输出落项目内 `$TEMP_DIR/cad_suite`（默认 `.temp/cad_suite`），含 STL、
  `report.json`、`summary.txt`；`--render` 额外输出 7 视角 PNG。
- `config/cad_suite.json`：服务/语料 glob/开关/视角/诊断上限；`--config` 可覆盖。
- `tests/tools/cad_mesh_diag.py`：纯标准库网格诊断（悬垂边/非流形/翻转/重复/
  退化/连通分量/自交/共面重叠），与内核 `hub_step_mesh_check` 口径对齐并更严。
- `tests/data/cad_suite_baseline.json`：逐用例基线（状态 + 三角数/体积/面积/
  分量/水密/标志）；`--gate` 把「基线 pass → 当前非 pass」判回归，
  「基线非 pass → 当前 pass」报 FIXED，体积漂移超 1% 报 DRIFT。
- `tests/cad_suite_gate.sh`：门禁入口（`source tests/paths.sh`，无 env、无绝对路径），
  已接入 `tests/cad_gate.sh` 的 `cad.suite`。
- 能力边界（基准中可复核）：非盒 `chamfer`/`fillet` 明确拒绝；退化 revolve
  （整周且轮廓垂直于轴）拒绝；空差集/空交集由原子 `build` 保留旧树；
  曲面-平面相贯的布尔在基准里记录自交计数，作为后续改进的量化目标。

> AI生成
