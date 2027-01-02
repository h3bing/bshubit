# bshubit MCP servers（8 个本地服务）

把 bshubit 仓库里 `make mcp` 产出的八个 MCP 服务端（stdio，每行一条 JSON-RPC）挂载到 DSH。插件在启动时从当前 Session 工作区解析 `bin/`，用 `ctx.mcpManager.register` 注册服务，不保存任何机器相关绝对路径。

| serverName | 可执行文件 | 工具命名空间示例 |
|---|---|---|
| `imagemcp` | `bin/imagemcp` | `mcp__imagemcp__build/render/export/...` |
| `audiomcp` | `bin/audiomcp` | `mcp__audiomcp__build/render/export/...` |
| `videomcp` | `bin/videomcp` | `mcp__videomcp__script/render/export/...` |
| `guimcp` | `bin/guimcp` | `mcp__guimcp__render/inspect/simulate/...` |
| `gismcp` | `bin/gismcp` | `mcp__gismcp__calc/route/geojson/render` |
| `binmcp` | `bin/binmcp` | `mcp__binmcp__info/sections/symbols/...` |
| `docmcp` | `bin/docmcp` | `mcp__docmcp__convert/extract/render` |
| `gbcadmcp` | `bin/gbcadmcp` | `mcp__gbcadmcp__build/step_inspect/sdf_build/export/...`（40 工具，含 `step_*`/`sdf_*`） |

## 在 DSH 里怎么用

- 工具名遵循 `mcp__<serverName>__<tool>`。为控制上下文体积，每个服务使用 `toolLoading: on-demand`：
  模型先调用 `mcp__<serverName>__load_tools`（参数 `tools: ["工具名", ...]`），再调用装载后的工具。
- 也可以直接对智能体说自然语言需求，由模型根据工具说明自行选择并装载。

## 查看/管理列表

- 服务由插件注册，加载在插件生命周期内；停用/卸载插件即撤销。
- 二进制查找顺序：`projectRoot` 配置 → 环境变量 `BSHUBIT_ROOT` → 当前 Session 工作区 → 从这些目录向上的祖先目录；要求 `<root>/bin/imagemcp.exe` 存在。
- 换机器时不需要改 bundle：把 Session 工作区指到 bshubit 根目录，或设置 `BSHUBIT_ROOT` / `projectRoot`。
- 若二进制尚未构建：在 bshubit 根目录执行 `make mcp`（Windows 用 `mingw32-make mcp`），或单独
  `make gbcadmcp` 等。重建后 mcp-client 会自动重启子进程。

## 配置

| 字段 | 默认 | 说明 |
|---|---|---|
| `projectRoot` | 当前 Session 工作区 | 可选的 bshubit 根目录覆盖 |
| `startupTimeoutMs` | `30000` | MCP 握手与首次工具发现预算 |
| `toolCallTimeoutMs` | `180000` | 单次工具调用超时 |

所有服务使用 `toolLoading: on-demand`：模型先 `mcp__<serverName>__load_tools` 装载需要的工具，再调用，避免 8 个服务的完整 schema 长期占用上下文。
