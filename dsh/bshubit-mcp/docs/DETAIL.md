# bshubit MCP servers

把 bshubit 仓库里 `make mcp` 产出的十个 MCP 服务端（stdio，每行一条 JSON-RPC）挂载到 DSH：

| serverName | 可执行文件 | 工具命名空间示例 |
|---|---|---|
| `sdfmcp` | `bin/sdfmcp` | `mcp__sdfmcp__build/render/export/...` |
| `imagemcp` | `bin/imagemcp` | `mcp__imagemcp__build/render/export/...` |
| `audiomcp` | `bin/audiomcp` | `mcp__audiomcp__build/render/export/...` |
| `videomcp` | `bin/videomcp` | `mcp__videomcp__script/render/export/...` |
| `guimcp` | `bin/guimcp` | `mcp__guimcp__render/inspect/simulate/...` |
| `gismcp` | `bin/gismcp` | `mcp__gismcp__calc/route/geojson/render` |
| `binmcp` | `bin/binmcp` | `mcp__binmcp__info/sections/symbols/...` |
| `docmcp` | `bin/docmcp` | `mcp__docmcp__convert/extract/render` |
| `cadmcp` | `bin/cadmcp` | `mcp__cadmcp__build/render/tree_json/export/...` |
| `stepmcp` | `bin/stepmcp` | `mcp__stepmcp__inspect/tessellate/render/...` |

## 在 DSH 里怎么用

- 工具名遵循 `mcp__<serverName>__<tool>`。为控制上下文体积，每个服务使用 `toolLoading: on-demand`：
  模型先调用 `mcp__<serverName>__load_tools`（参数 `tools: ["工具名", ...]`），再调用装载后的工具。
- 也可以直接对智能体说自然语言需求，由模型根据工具说明自行选择并装载。

## 查看/管理列表

- 本 bundle 使用 `@deepseek-ai/dsh-mcp-manager/server` 行（字面配置），在
  **插件 → Connectors**（需启用官方 `Connectors` 实验插件）里会列出这 10 个服务：
  显示服务名、命令、开关，可编辑、测试连接、删除（bundle 层加的不可删除，可改或关）。
- 仓库里的十个命令默认指向 `E:/bshubit/bin/<name>.exe`、`cwd: E:/bshubit`。换机器时可在
  Connectors 页面逐项修改（会写进 profile 的 patch），或改本目录的 `cordis.patch.yml` 后重装。
- 若二进制尚未构建：在 bshubit 根目录执行 `make mcp`（Windows 用 `mingw32-make mcp`），或单独
  `make cadmcp` 等。重建后 mcp-client 会自动重启子进程。
