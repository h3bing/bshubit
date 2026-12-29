allowed_tools: read,write,edit,compile,run,bash,api_lookup,api_detail
# hub 挂载规范

## 六层与铁律
`L6 → L5 → L4 → L3 → L2 → L1`，只允许上层 import 下层；同层不成环；L1 不依赖任何层。`tests/scan.sh` 机器检查，新增 import 前先看 `hub.md` §2.2。

## 选挂载点（先判定，再写代码）
| 想加什么 | 挂哪里 | 唯一查找点 |
|---|---|---|
| 文档 / 数据格式 | L4 `codec/` + **L5 `DocFormatOps`** | `doc_find_ops` |
| 渲染目标 | L5 `RenderTargetOps` | `render_find_ops` |
| 网络协议 | L5 `NetProtocolOps` | `net_find_ops` |
| 新领域 | **L4 仅当 ≥2 个 L5/L6 消费者**；否则 L6 | — |
| GUI 控件 | L4 `gui/` `WidgetOps` + `WIDGET_N` | `widget_ops_row_for` |
| 平台后端 | `BackendOps` | — |
| 新工具 | `tools/registry.bs`（静态）/ `mcp/broker.bs`（动态，同一张表） | `agent_tool_find_ops` |
| 模板 / 技能 / 工具包 / 插件 | 各自的登记/查找点（见 `L6-app/agent/README.md` §四） | `ui_tpl_find` / `skill_find` / `tpr_find` / `hpr_find` |

## 通用化（能不用裸指针就不用）
- 数据一律用 hub 规范结构：`HubSlice` / `HubIrModel` / `HubMap` / `HubArray` / `HubText` / `HubTable`。
- 跨层传模型用 `HubIrModel` 信封（`header.type = 24`），不要传裸 `Ptr`。
- 新增类型在 `core.bs` 对应段位登记，并同步 `hub_type_is_valid` / `hub_type_name`。
- 分派收敛到**一张表 + 一个查找函数**；未命中回专属错误码，不落 `default`。

## 反例
- 只登记 `codec_registry` 不挂 `DocFormatOps` → `doc_pipe` 看不到。
- 在多个函数里复制同一串 `when` 级联 → 新增变体漏改 N 处。
- 注册了段位但没有承载者（`HUB_GUI_EVENTQ=1303` / `HUB_SSH_CRYPTO=412` 是**占位**，不是挂载点）。
- 把只服务一个 agent/gui 用例的模块塞进 L4（违反新域准入规则）。
- 扩展登记（`tool_package_registry` / `hub_plugin_registry`）当成挂载：它们只写 manifest，不加载/执行。

## 验证
- `bash tests/scan.sh`（依赖铁律）。
- `bash tests/run.sh <case>`（域回归）。
- `bash tests/doc_full_flow` / `bash tests/render_pipe_flow`（若动管道）。
- `bash tests/syntax_surface.sh` / `bash tests/xref_ledger.sh`（若动规范/文档）。
