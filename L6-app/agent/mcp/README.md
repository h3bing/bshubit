# L6-app/agent/mcp —— 外部 MCP 工具接入

> 本目录是 agent 与外部 MCP（Model Context Protocol）服务器之间的全部代码：
> `client.bs`（协议层 + 服务器登记表）。网关工具在 `../tools/tool_mcp.bs`，
> 启动配置在 `../bs_agent.bs`（`--mcp`）。
> 计划与安全取舍见 `plans/mcp_integration.md`。

---

## 一、形状

```
bsagent
  └─ HubSubproc（L4 hub_process.bs：fork + pipe + dup2 + exec）
       ⇅  一行一条 JSON-RPC（stdio）
     MCP server（外部进程）
       ├─ initialize           握手（协议 2024-11-05）
       ├─ tools/list           工具清单
       └─ tools/call           单次调用

  McpServer 登记表（client.bs，进程级单例）
       └─ 网关工具 `mcp`（第 16 件）：
            action=list  → 服务器 + 工具清单原文
            action=call  → server/tool/arguments 转发
```

- **传输**：逐行 JSON，半行留在缓冲里等下一段（不是 ACP 的 `Content-Length` 帧）。
- **所有权**：客户端、读缓冲、`HubSubproc` 壳都在 Tier-2 真堆上 —— 它们要跨轮存活，
  而 agent 每轮会 `hub_arena_reset`（这条踩过：放 arena 会在退出释放时段错误）。

## 二、挂载

生产入口是启动参数（命令字符串经 `/bin/sh -c`）：

```bash
bin/bsagent --store <存储> --account <账户> --ws <工作区> \
    --config bsagent.json \
    --mcp 'npx -y -p sculta-3d sculta-mcp'
```

- 服务器被登记为 `default`；网关工具用 `server: "default"` 调用它。
- 也可在 BS 代码里直接挂（测试/嵌入就是这样）：

```bs
let argv: Ptr = ptr_calloc(3, 8 as U64)
*(argv as *Ptr) = "python3" as Ptr
*(hub_ptr_add(argv, 8) as *Ptr) = "tests/tools/mock_mcp_server.py" as Ptr
*(hub_ptr_add(argv, 16) as *Ptr) = 0 as Ptr
let c: Ptr = mcp_open("python3" as Ptr, argv, "mock" as Ptr)
mcp_registry_add("mock" as Ptr, c)
```

## 三、管理

| 关注点 | 做法 |
|---|---|
| 生命周期 | 随 agent 起（`--mcp`），退出 `mcp_registry_free_all()`（关 stdin、关读端、`waitpid` 回收） |
| 登记表 | `mcp_registry_add/find/count/free_all`，同名不覆盖 |
| 风险 | 网关整体 `RISK_EXEC + APPROVE_ALWAYS`（最严）。没有审批通道时一律拒；静默场景显式 `--allow-net` |
| 凭据 | 只经环境变量/参数，不落盘、不进 `/proc/<pid>/cmdline`（`--auth` 的警告同款） |
| 确定性 | MCP 依赖外部进程，不进默认门禁；协议层用本地 mock 测 |

## 四、以 Sculta 为例

[Sculta](https://github.com/wrong-nebula/sculta) 是面向 AI agent 的开源 3D 建模引擎
（GPL-3.0，外部进程，不链接进本仓）。它的 MCP server 提供四件工具：

| 工具 | 用途 |
|---|---|
| `eval` | 执行 Sculta-Pipe 脚本；`out=[...]` 按扩展名导出（`.png` 内联） |
| `inspect` | 指定主题的几何事实（deform/curves/uv/normals/remesh/scene） |
| `tx` | 事务：`checkpoint` / `rollback` / `undo` / `reset` |
| `export` | 导出已构建场景（`path`/`paths`/`part`/`scene`/`size`/`view`） |

服务器配置（任何 MCP 客户端的通用形状）：

```json
{ "mcpServers": { "sculta": { "command": "npx", "args": ["-y", "-p", "sculta-3d", "sculta-mcp"] } } }
```

一次真实会话（本机实测）：

```
initialize → {protocolVersion: 2024-11-05, serverInfo: {sculta-mcp, 0.4.7}, capabilities: {tools:{}}}
tools/list → ['eval', 'inspect', 'tx', 'export']

tools/call eval {
  code: "flange = box(40,20,4) | cut(cyl(5,8)) | cut(cyl(2,8, at=(12,0,0)))",
  out: ["/tmp/sculta_out/flange.glb", "/tmp/sculta_out/flange.stl", "/tmp/sculta_out/flange.obj"]
}
→ OK parts=1  V=140 F=284 WT=ok vol=2837.912 bbox 40×20×4
→ exported flange.glb 9,340 B · flange.stl 14,284 B · flange.obj 7,630 B
```

---

## 五、产物导入 hub

**关键纪律**：3D 文件是二进制，必须用 `hub_file_read_all`（带长度）读，
不要用 `hub_readfile` + `hub_strlen`（遇 NUL 就截断）。

```bs
import "L4-domain/system/hub_file.bs"
import "L4-domain/media/hub_mesh.bs"
import "L4-domain/codec/data/gltf.bs"
import "L4-domain/codec/data/mesh_formats.bs"

let np: Ptr = ptr_calloc(1, 4 as U64)
let data: Ptr = hub_file_read_all("/tmp/sculta_out/flange.glb" as Ptr, 1048576 as I32, np)
let n: I32 = ptr_read_i32(np)
let mesh: Ptr = gltf_decode(data, n)          # -> HubMesh
hub_println(hub_format("v=%d t=%d" as Ptr,
            hub_mesh_vert_count(mesh), hub_mesh_tri_count(mesh)) as Ptr)
```

| Sculta 产物 | hub 解码器 | 实测 | 说明 |
|---|---|---|---|
| `.glb` / `.gltf` | `gltf_decode` | 284 三角形（源 F=284） | 走 `L4-domain/codec/data/gltf.bs`；GLB = 头 + JSON 块 + BIN 块 |
| `.stl` | `stl_decode` | 284 三角形 / 852 顶点 | 三角形汤，顶点 = 3×三角形 |
| `.obj` | `obj_decode` | 284 三角形 / 140 顶点 | 索引式，顶点 = 源 V |
| `.svg` 工程图 | `doc_pipe` 的 `svg` 行 | 同文档管线 | 落 `HubIrModel` 的矢量节点 |
| `.png` 预览 | `png_decode` | 同图像域 | 走媒体 IR，不进文档树 |

- 解码结果是 **`HubMesh`**（媒体 IR，不是文档 IR）。要进文档就落
  `DOC_BLOCK_EMBED`（`model/gltf-binary\tname\tpath`），需要像素时用
  `gui_view3d` / `mesh_render_wire` 渲染。
- 模型生成的 Sculta 脚本可能留下中间部件（导出的是多部件场景）：
  `gltf_decode` 会把它们合成一颗 `HubMesh`（实测 664 顶点 / 672 三角形），
  这是脚本语义问题，不是导入问题。

---

## 六、边界（如实）

- **Windows**：`hub_execvp` 在该侧明确回 `-1`，MCP 子进程不可用；相关用例在 Windows 上跳过。
- `--mcp` 目前只接一个服务器（命令行最后一个生效）；多服务器用 BS 侧 `mcp_registry_add`。
- 风险策略只有最严一档；按服务器/工具放宽未做。
- MCP 的 resources / prompts 两类能力未接，只收 tools。
- 服务器命令是任意外部进程：只在受信环境/容器里挂，或确保有审批。

## 七、怎么测

```bash
# 协议层（本地 mock 服务器）
bash tests/run.sh mcp_client

# 网关工具（list / call / 错误码 / 审批策略）
bash tests/run.sh agent_mcp

# 手工探任意 MCP server
python3 tests/tools/mcp_stdio_probe.py --cmd 'npx -y -p sculta-3d sculta-mcp' \
    --tool eval --arg 'code=part = box(1, 1, 1)'
```

---

## 八、自研 MCP 服务端模板（hub-mcp）

上面几节是「agent 用外面的 MCP」。这一节反过来：**用 BS 写一个 MCP 服务端**，
把 hub 自己的能力暴露给别的 agent（Claude Code / Cursor / Codex 等）。

| 文件 | 职责 |
|---|---|
| `server_lib.bs` | 协议核心（无 `main`）：`hmcp_handle(line) -> response`、工具分派、响应装配 |
| `server_main.bs` | stdio 主循环：逐行读 → 处理 → 逐行写；`HMCP_CKB_ROOT` 可选建索引 |
| `tests/cases/mcp_server.bs` | 金标门禁：8 条判线 + 自校验 |

内置四个 hub 原生工具（格式转换中心）：

- `formats {}` → 列出 `doc_pipe` 注册表里的全部格式名（`doc_format_count` / `doc_format_name`）；
- `doc_convert {from,to,content,encoding?}` → `doc_pipe_convert_n`（同一枚 IR）；`encoding=base64`
  时输入先解、输出再编 —— 二进制格式（docx/pdf）必须这样过 JSON；
- `render {from,content,w?,h?}` → 文档渲染成 PNG（SVG 走 `svg_render_ir`；DXF、表格、
  图形、Mermaid 走 `renderdocpipe` 的语义排版；其余按文档排版），返回
  `data:image/png;base64,…`；
- `hub_api {query,top_k?}` → `ckb_search` + `ckb_render`（先 `hmcp_init(root)` 或设
  `HMCP_CKB_ROOT`；没索引时如实回「索引未装载」）。

跑起来：

```bash
bin/bshost L6-app/agent/mcp/server_main.bs --run < requests.jsonl
# 或复用探针：
python3 tests/tools/mcp_stdio_probe.py \
    --cmd 'bin/bshost L6-app/agent/mcp/server_main.bs --run' \
    --tool doc_convert --arg from=json --arg to=yaml --arg 'content={"a":1}'
# 实测: INIT hub-mcp / TOOLS ['doc_convert','hub_api'] / CALL → "a: 1\n"
```

**风格**：只用 hub 现有模块与视图（`HubIrModel`、`HubSlice`、`doc_pipe`、`ckb`），
字符串 `Ptr` 是语言的基本类型；不使用 `hub_ptr_*` 之类的运行时裸函数。
唯一要绕的 codegen 限制是 `(p as *View).field`（bug §12.1.1）—— 先拷进局部视图再读。

**边界**：只实现 tools；resources / prompts 未接；id 支持整数与字符串。

---

## 九、sdfmcp_lib：SDF 几何内核（gbcadmcp 的 sdf_* 工具）

共享库 `sdfmcp_lib.bs` 是 `gbcadmcp` 的 SDF 内核实现（原独立 `sdfmcp` 服务端已退役）：

| 文件 | 职责 |
|---|---|
| `sdfmcp_lib.bs` | 协议 + 七个工具（help / build / inspect / tx / export / render / dxf）+ SDF 会话；由 `caduni_lib.bs` 以 `sdf_*` 前缀路由 |
| `../../../docs/sdfmcp.md` | 交互设计、操作目录、回执格式、三层回退与边界 |
| `../../../tests/cases/sdfmcp.bs` | 库级金标门禁（93 条判线） |
| `../../../tests/cases/sdfmcp_fuzz.bs` | 坏输入门禁 |

大模型写一张扁平 JSON 操作表，`hub_sdf` 负责求值；`sdf_build` 整批原子，
失败零改动，成功可 `sdf_tx undo`，旧 id 在 undo 之后明确报 `stale_ref`。

```bash
bin/bshost L6-app/agent/mcp/gbcadmcp.bs --run < requests.jsonl
bash tests/run.sh =sdfmcp
bash tests/run.sh =caduni
```

---

## 十、audiomcp：音频创作内核的 MCP

同一套协议骨架，内核换成音频：

| 文件 | 职责 |
|---|---|
| `audiomcp.bs` | stdio 入口：逐行读 → `aumcp_handle` → 逐行写 |
| `audiomcp_lib.bs` | 协议 + 六个工具（help / build / inspect / tx / export / render）+ 整个 DSP 会话 |
| `../../../docs/audiomcp.md` | 交互设计、操作目录、反馈闭环（频谱图/读数）、回退与边界 |
| `../../../tests/cases/audiomcp.bs` | 金标门禁（102 条判线） |
| `../../../tests/cases/audiomcp_fuzz.bs` | 坏输入门禁（180 个畸形操作表 + 13 条畸形协议行） |

大模型写一张扁平 JSON 操作表（52 个操作）：源（tone/noise/silence/load）、编辑
（trim/pad/reverse/repeat/gain/normalize/fade/pan/speed/pitch）、音效（回声/混响/
合唱/镶边/颤音/失真/比特压碎/滤波/EQ/压缩/限幅/噪声门）、变声族（环形调制/移相/
自动哇音/声码器）、立体声与动态（自动声像/宽度/交换/单声道/侧链闪避）、创意
（结巴/磁带/包络/循环/偏移）、时间轴（concat/mix/timeline/crossfade/master）。
**模型听不见声音**：回执给数字读数，`render` 回频谱图/波形图 PNG（MCP image
content），`export` 落 WAV/AIFF。

```bash
bin/bshost L6-app/agent/mcp/audiomcp.bs --run < requests.jsonl
bash tests/run.sh =audiomcp
make audiomcp        # → bin/audiomcp
```

---

## 十一、gismcp：GIS 量算与 GeoJSON 的 MCP

同一套 stdio / JSON-RPC 骨架，内核换成 `hub_geo` 与 GeoJSON 编解码器：

| 文件 | 职责 |
|---|---|
| `gismcp.bs` | stdio 入口：逐行读 → `gismcp_handle` → 逐行写 |
| `gismcp_lib.bs` | 协议 + 五个工具（help / calc / geojson / render / route） |
| `../../../docs/gismcp.md` | 交互设计、op 目录、回执格式与边界 |
| `../../../tests/cases/gismcp.bs` | 金标门禁（46 条判线） |

`calc` 收一张扁平 op 表：`point` / `path` 定义 id，后续 `distance` / `bearing` /
`bbox` / `length` / `area` / `contains` / `transform` / `tile` 引用这些 id；
`route` 在节点 + 边的小图上做 Dijkstra，返回路径/距离/可直接渲染的 GeoJSON；
结果逐条回执，坏 op 给 `index/op/code/field/message`。`calc` 是**无状态**的，
每次请求自带点线。`geojson` 校验/统计/规范化 RFC 7946 文档；`render` 把 GeoJSON
画成 PNG/SVG 地图（PNG 回 image content），不接底图瓦片。

```bash
bin/bshost L6-app/agent/mcp/gismcp.bs --run < requests.jsonl
bash tests/run.sh =gismcp
bash tests/run.sh =route
```

---

## 十二、binmcp：二进制结构查询 MCP

只读的 ELF / PE / Mach-O 结构查询服务，给任意工作台（Claude Code / Cursor / Codex 等）
一个“看二进制”的能力：

| 工具 | 作用 |
|---|---|
| `help` | 手册 |
| `info` | 格式/位宽/端序/入口/映像基址/依赖与符号计数/build-id/comment/PDB |
| `sections` | 节表：name/type/flags/addr/offset/size/mem_size/align |
| `symbols` | 符号 / 导入 / 导出 / ELF 动态依赖，可按 kind 与名字过滤 |
| `deps` | ELF `DT_NEEDED`/`SONAME`/`RPATH`/`RUNPATH` + PE 导入模块 |

```bash
make binmcp
bin/bshost L6-app/agent/mcp/binmcp.bs --run < requests.jsonl
bash tests/run.sh =binmcp
```

边界：不反汇编、不反编译、不加载执行、不验签；PE 资源只计数，Mach-O 动态依赖
（`LC_LOAD_DYLIB`）尚未接。文件上限 256 MiB。

---

## 十三、docmcp：文档处理 MCP

把 `L5-pipe/doc_pipe.bs` 的 58 种文档格式统一 IR 暴露给任意工作台：互转、抽纯文本、
渲染成 PNG。输入文本用 `content`，二进制（docx/xlsx/pptx/pdf/epub…）用 `content_b64`。

| 工具 | 作用 |
|---|---|
| `help` | 手册 |
| `formats` | doc_pipe 格式清单（count=58）+ prose/tree/list/table/graphic 核心计数 |
| `convert` | from→to；文本回 `JSON.text`、二进制回 `JSON.base64`（≤8 MiB）或写 `out` |
| `extract` | 任意格式 → 纯文本（默认 Markdown），直接回文本 |
| `render` | 文档 → PNG image content（SVG 走 `svg_render_ir`，其余走 `renderdocpipe`） |

```bash
make docmcp
bin/bshost L6-app/agent/mcp/docmcp.bs --run < requests.jsonl
bash tests/run.sh =docmcp
```

边界：不执行宏/不联网；入参解码后 32 MiB、二进制直回 8 MiB；解析失败回 `isError:true`。

---

## 十四、gbcadmcp：JSON 特征树驱动的 CAD 建模 MCP

上层 CAD 建模 MCP：大模型生成 JSON 特征树（装配/零件/实体/特征），`build` 原子建树，
`render` 返回 PNG 与体积/面积/水密统计，`tree_json` / `update_feature` 回读修改，
`export format=step` 通过特征树求值写出内嵌 `BSH_FT_*` 元数据的可编辑 STEP；
`export format=dxf` 套用内置 GB/T 制图模板（GB/T 18229 01–16 图层、GB/T 17450 线型、
GB/T 14691 长仿宋字体、GB/T 14689 图框与 GB/T 10609.1 标题栏，模板
`resource/gb_dxf_template.json`）。支持简单特征（extrude/revolve/sweep/shell/chamfer/fillet）与
嵌套/n 元布尔（union/difference/intersection）组合复杂零件，共 16 工具。

```bash
make gbcadmcp
bin/bshost L6-app/agent/mcp/gbcadmcp.bs --run < requests.jsonl
bash tests/run.sh =gbcadmcp
```

手册见 [`docs/gbcadmcp.md`](../../../docs/gbcadmcp.md)。

## 十五、stepmcp_lib：STEP（ISO 10303-21）底层内核（gbcadmcp 的 step_* 工具）

共享库 `stepmcp_lib.bs`：解析任意 STEP 并做 `step_inspect` / `step_tessellate` / `step_measure` /
`step_validate` / `step_render` / `step_export`，以及网格级 `step_transform` / `step_extrude` /
`step_revolve` / `step_boolean` / `step_offset` / `step_shell` / `step_repair` / `step_chamfer` /
`step_section` 等运算；原独立 `stepmcp` 服务端已退役，由 `gbcadmcp` 经 `caduni_lib.bs` 统一路由。
不承载特征树建模闭环，建模入口是 `gbcadmcp` 主工具。

```bash
bin/bshost L6-app/agent/mcp/gbcadmcp.bs --run < requests.jsonl
bash tests/run.sh =stepmcp
bash tests/run.sh =caduni
```

手册见 [`docs/stepmcp.md`](../../../docs/stepmcp.md)。
