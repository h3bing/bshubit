# cadmcp — JSON 特征树驱动的 CAD 建模 MCP

> 仓库：<https://gitee.com/h3bing/bshubit> · 落点：`L6-app/agent/mcp/cadmcp.bs` + `cadmcp_lib.bs`
> 内核：`L4-domain/cad/hub_step_feature.bs` + `hub_step_view.bs` + `hub_step_mesh.bs` + `hub_step_boolean.bs`
> 门禁：`tests/cases/cadmcp.bs` → `tests/expected/cadmcp.out`（`bash tests/run.sh =cadmcp`）

## 定位

上层 CAD 建模 MCP，与 `sdfmcp` 一样采用「大模型负责建模决策，MCP 只做几何内核」的工作方式：

**大模型生成 JSON 特征树 → `cadmcp` 建模/渲染/统计回执 → 回馈给大模型修改 → 再提交 → 导出模型文件**

`cadmcp` 不直接接受网格写 STEP；`export format=step` 只能通过特征树求值写出，并在标准几何之外内嵌
`BSH_FT_NODE` / `BSH_FT_POINT` 自定义实体，供 `tree_import` 恢复为可编辑特征树。

底层任意 STEP 的解析、查看、测量、校验与网格级运算在配套的 `stepmcp` 中提供，见 [`docs/stepmcp.md`](stepmcp.md)。

## 怎么跑

```bash
make cadmcp                    # → bin/cadmcp
bin/cadmcp                     # stdio MCP，一行一条 JSON-RPC
bin/bshost L6-app/agent/mcp/cadmcp.bs --run < requests.jsonl
```

MCP 配置：

```json
{ "mcpServers": { "cadmcp": { "command": "<repo>/bin/cadmcp" } } }
```

`CADMCP_LOG=1` 把每条请求的工具名/耗时打到 stderr。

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
- 口径：`shell` 为面等距薄壁（盒：壁厚均匀 t，体积=外盒−(w−2t)(h−2t)(d−2t)，非盒网格回退顶点法线偏移）；
  `chamfer`/`fillet` 是「12 条棱全倒角/圆角 + 8 个角」（轴对齐盒；chamfer size=s 切除 2s²(a+b+c)−16s³/3）；
  `sweep` 把 profile 居中到路径起点（bbox 平移、体积不变）。
- `profile` 也可写成便捷形状：`{type:rect,w,h}`、`{type:circle,r,segments?}`、`{type:polygon,points:[[x,y,z],...]}`；`extrude` 可用 `depth` 代替 `dz`。
  校验：`w/h/r` 必须是正有限数，`polygon` 与裸点数组至少 3 点，`extrude/revolve` 必须有合法 `profile`，`sweep` 的 `path` 至少 2 点。
- 复杂零件 = 简单特征通过布尔运算组合；`tree_json` 会以嵌套 `a`/`b` 形式返回布尔树，便于修改后再次 `build`。
- 装配最多嵌套 32 层、布尔/特征嵌套最多 64 层；`tree_import` 导入的特征树若含环或超深，`tree_json` 会返回明确错误而不是崩溃。

## 工具（15 个）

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
| `add_feature` | 增量向 body 添加特征 | `body`, `kind`, `profile?`, `path?`, `dx/dy/dz`, `axis/angle/segments`, `thickness`, `size`, `op/a/b`（boolean） |
| `update_feature` | 按 id 修改已有特征参数 | `id` + 同 `add_feature` |
| `set_part_transform` | 设置零件平移/缩放/旋转 | `part`, `dx/dy/dz`, `sx/sy/sz`, `rx/ry/rz` |
| `evaluate` | 求值并返回统计 | `triangles/surface_area/volume_approx/watertight/components/bbox` |
| `render` | 求值并渲染 PNG（MCP image content），可同时落盘 | `w/h/yaw/pitch/zoom/path` |
| `export` | 求值并导出模型文件 | `out`, `format=step|stl|stl_ascii|obj|glb` |

`build` 回执示例：

```json
{"ok":true,"nodes":8,"parts":1,"bodies":1,"features":5,"points":12,
 "triangles":138,"surface_area":6200,"volume_approx":13800,
 "watertight":true,"components":1,"bbox":{"min":[0,0,0],"max":[60,40,12]},
 "hint":"render for PNG or export format=step|stl|stl_ascii|obj|glb; tree_json returns editable JSON"}
```

`export format=step` 返回 `editable:true`；该 STEP 可被 `tree_import` 读回并继续修改求值。
`render` 的 `image` content 类型为 `image/png`，文本部分同时返回尺寸、yaw/pitch/zoom、PNG 字节数与网格统计。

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
- 底层 STEP 解析/查看/测量/网格运算请使用 `stepmcp`。

> AI生成
