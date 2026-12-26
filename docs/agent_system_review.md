# Agent 系统完备性与重合审查（2026-12-25）

> 方法：73 个 `.bs` 逐个查**谁 import 它**（含相对路径 import），再对照 README 的层职责与门禁。
> 结论分三档：**完备**（接线 + 有门禁）/ **半接线**（代码在、产线没走）/ **死代码**（零产线引用）。
> 判据不是「有没有文件」，是「有没有人调用 + 有没有门禁」。

## 一、结论先行

- **主干完备**：Tool / Subagent / MCP / LLM 传输 / 会话 / 提示 / 编排 / 宿主 / UI 投影，九层都有实现、有门禁、且在产线上真被调用。
- **三处半接线**：计划自动调度（默认关）、并行工具调用（只有元数据与路由扫描，执行仍串行）、流式（传输层已支持 SSE，宿主仍报 `stream:false` 且不逐 token 推）。
- **一处死代码簇**：`acp.bs` + `hub_agent.bs` + `agent_verbs.bs`（约 529 行）—— 进程内 ACP + 五动词抽象，产线已被 `rpc_frame` + `ui_page`/`ui_stream` 取代，只有测试在用。
- **一处死模块**：`llm/model_profile.bs`（1047 行）—— 模型画像/教训闭环，产线零引用。
- **重合共 8 处**，其中 4 处是有意兼容（保留但标清），2 处值得收敛，2 处是命名误导。

## 二、完备性矩阵

| 层 | 代表模块 | 状态 | 门禁 | 缺口 |
|---|---|---|---|---|
| 工具注册 | `tools/registry.bs`、`agent_tool.bs` | 完备（19 内置 + MCP 逐工具行） | `agent_tools`、`agent_registry_scale` | — |
| 唯一调用路径 | `tool_guard.bs` | 完备（查表→enabled→预算→红线→审批→执行→截断） | `agent_tools`、`tool_symlink` | `bash` 不是沙箱（D-46） |
| 路径围栏 | `tool_path.bs` | 完备（词法 + realpath + 红线） | `agent_tools`、`tool_symlink` | — |
| 预算 | `tool_ctx.bs` | 完备（六格） | `agent_budget` | — |
| 编排 | `orchestrator.bs` | 完备（外循环 + 收尾门 + 失败归因） | `agent_plan`、`agent_pure_text.sh` | 并行执行未做 |
| 计划 | `task_tree.bs`、`tools/tool_plan.bs` | 完备（校验 + 证据推进 + 失败传播） | `task_tree`、`plan_delegate` | `plan_auto` 默认关 |
| 子代理 | `subagent.bs`、`tools/tool_task.bs` | 完备（profile/异步/锁/隔离/中继/MCP/CKB） | `subagent*`、`task_*` | 真模型调 task 未量（S15） |
| MCP | `mcp/broker.bs`、`mcp/client.bs` | 完备（多服务器/逐工具/session/重启/stderr） | `mcp_*`、`mcp_config.sh` | 真服务器未测（M13） |
| 传输 | `llm/transport_http.bs`、`transport_https.bs`、`llm_wire.bs` | 完备（含 SSE 解析） | `agent_http_roundtrip`、`agent_https_roundtrip`、`agent_llm_min` | 宿主不暴露流式 |
| 会话 | `session.bs`、`msg_log.bs` | 完备（确定性落盘、裁剪、tool_calls 回填） | `agent_session`、`agent_plan` | — |
| 提示 | `prompt_build.bs`、`catalog.bs`、`router.bs`、`skill.bs` | 完备（骨架/目录/路由/技能/白名单） | `prompt_build`、`router_skill` | 画像未接线 |
| 知识 | `ckb/index.bs` | 完备（索引/检索/预取） | `agent_llm_min`（live 档带 CKB） | — |
| 宿主 | `agent_host.bs` | 完备（stdio 派发/审批/UI 下发/多会话） | `agent_host`、`agent_control_plane.sh` | WS 控制面（D-42） |
| UI 投影 | `ui_page.bs`、`ui_chat.bs`、`ui_stream.bs`、`ui_template.bs` | 完备（页栈/对话/进度/模板） | `agent_ui_*`、`agent_four_verbs` | — |
| 交付 | `bs_agent.bs` | 完备（CLI/配置/stdio/WS 监听） | `mcp_config.sh`、`agent_control_plane.sh` | — |

## 三、重合清单（逐条给判定）

| # | 重合 | 证据 | 判定 | 建议 |
|---|---|---|---|---|
| O1 | MCP 两条调用路径：网关 `mcp` vs 逐工具 `mcp.<server>.<tool>` | `tools/tool_mcp.bs`（89 行）vs `mcp/broker.bs:broker_register_tools` | **有意兼容** | 保留；`plans/mcp_integration.md` 已标「网关降为兼容入口」，文档补「新代码用逐工具行」 |
| O2 | 两份「子进程 + 逐行 JSON-RPC」客户端 | `mcp/client.bs:150 mcp_read_line` vs `subagent.bs:285 subagent_read_line`（各自缓冲/超时/按 id 匹配） | **可收敛** | 抽一个 `L4-domain/system/jsonrpc_line.bs`（读行+按 id 匹配+总时限），两边改为调用；`subagent.bs` 头注自己写了「暂各留一份」 |
| O3 | 三件执行工具：`bash` / `compile` / `run` | `tools/tool_bash.bs` vs `tools/tool_compile.bs`（`tool_run_call` 在 compile 里） | **部分重合** | `run` 的实现搬进 `tools/tool_run.bs`（现在藏在 compile 里，命名误导）；`compile` 只留编译 |
| O4 | 四层「上下文瘦身」 | `tool_guard` 输出截断（`out_cap`）/ `context` 工具（模型主动 drop）/ `orch_compact_log`（自动）/ `session_trim`（落盘上限） | **有意分层** | 保留，但写进 README：四层的触发点与优先级，避免叠加后误判「没截断」 |
| O5 | `tool_ctx.bs` vs `tools/tool_context.bs` | 前者是上下文载体，后者是 `context` 工具（看用量/丢旧结果） | **命名误导** | 把工具改名 `tool_ctxstat.bs`（或 `context.bs` 放 `tools/`），文档加一句区分 |
| O6 | 「五动词」分散 | `agent_verbs.bs` 有 `agent_read/edit/render/send/show`；但产线用 `ui_page`/`ui_stream`，`agent_progress` 在 `ui_stream` | **已收敛** | `agent_verbs.bs` 移入 `attic/`；`agent_show` 并入 `ui_page.bs` |
| O7 | 两套「宿主」抽象 | `hub_agent.bs`（HubAgent 生命周期）vs `agent_host.bs`（ACP 宿主） | **不同层，不是重合** | `hub_agent` 是 Agent 注册表（ACP 总线的对端）；`agent_host` 是 ACP 服务端。两者职责不同 |
| O8 | 两套协议 | `acp.bs`（进程内 HubMessage，7 子类型）vs `rpc_frame.bs`（JSON-RPC 行协议） | **不同层，不是重合** | ACP 是 agent↔agent 的会话语义，JSON-RPC 是宿主↔客户端的请求/响应。2026-12-26 起 ACP 补上线格式（`acp_wire`/`acp_peer`）并进产线 |

## 四、死代码与半接线（可直接处理）

| 模块 | 行数 | 状态 | 证据 | 建议 |
|---|---|---|---|---|
| `acp.bs` | 223 | 死 | 头注自陈「设计存档 · 未接线」，全仓零 import | 删或移 `attic/`；`acp` 协议故事改由 `rpc_frame` + `agent_host` 承担 |
| `hub_agent.bs` | 176 | 死（仅被 `acp`/`agent_verbs` import） | 无产线引用 | 同上 |
| `agent_verbs.bs` | 130 | 仅测试 | 10 个测试/probe import，产线 0 | 把 `agent_show` 的语义并进 `ui_page` 的既有入口，或整体移 `attic/` |
| `llm/model_profile.bs` | 1047 | 死 | `prf_*` 在 `L6-app` 零引用 | 接线到 `prompt_build`（把 `prf_rules` 作为画像段注入），或删 |
| 计划自动调度 | — | 半 | `orch_cfg.plan_auto` 默认 0；`session/prompt` 可开 | 客户端默认可开；`plan_dispatch` 已有门禁 |
| 并行工具调用 | — | 半 | `TOOL_PARALLEL_*` 元数据 + `orch_route_scan` 有，`orch_do_calls` 仍顺序执行（注释自陈「为将来并行化留入口」） | 只读批次并行 + 预算/顺序语义不变；需新门禁 |
| 流式 | — | 半 | `llm_wire` 有 `llm_resp_parse_sse`；宿主 `initialize` 恒 `stream:false`，无逐 token 回调 | 逐 token 回调通道 + UI 增量；否则保持「定长响应」口径 |

## 四之二、本轮已执行的处置（2026-12-25）

| 项 | 动作 | 结果 |
|---|---|---|
| ACP 接线 | `acp.bs` / `hub_agent.bs` **恢复为产线模块**；修好三处 `as HubACPData` 的 codegen 错误；新增 `acp_wire.bs`（线格式）+ `acp_peer.bs`（行通道） | 门禁 `acp_bus`（9 判线）/ `acp_peer`（11 判线）全绿 |
| 死代码簇 | `agent_verbs.bs` → `attic/agent/`；`agent_show` 并入 `ui_page.bs`；`agent_four_verbs` / `probe_av3` → `attic/tests/` | 产线零歧义；`agent_ui_show` / `agent_ui_page_roundtrip` / `agent_ui_event` / `agent_gui_roundtrip` 仍绿 |
| `model_profile.bs` | 连测试一起 → `attic/` | `prf_*` 本已零产线引用；`pb_set_rules` 保留（通道仍在，暂无生产者） |
| 行客户端重复 | 新增 `L4-domain/system/hub_linebuf.bs`（半行缓冲唯一实现）；`mcp/client.bs` 与 `subagent.bs` 改为调用 | `subagent`(3) / `subagent_relay` / `task_async` / `agent_task` / `mcp_client` / `mcp_broker_*` / `mcp_stderr_log` 全绿 |
| `run` 归位 | `tool_run_call` + `tool_run_script` 从 `tool_compile.bs` 搬到 `tools/tool_run.bs`；registry 显式 import | `agent_run` / `agent_tools` / `agent_task` / `agent_budget` 全绿 |
| 并行执行 | **未实现**，原因见 D-48：`orch_do_calls` 的顺序状态机（重复跟踪/收敛守卫/计划块/证据）与 `tool_guard` 的预算/门禁计数都是共享可变状态；并行需要先把「计费 + 证据」从执行里拆出来，或给 `LoopBudget` 加锁并限定只读工具。这不是交付前能安全做完的改动 | 保留 `TOOL_PARALLEL_*` 元数据与 `orch_route_scan`（读数仍记录只读批次） |

## 五、建议的收敛顺序（每步带门禁）

1. **删死代码**（`acp`/`hub_agent`/`agent_verbs`/`model_profile` 四选一处置）：先建 `attic/` 或删，同步删/改测试；门禁 `agent_four_verbs`、`agent_ui_*`、`model_profile` 一并调整。**收益：约 1.6k 行不再让人误读为「已接线」。**
2. **抽 JSON-RPC 行客户端**（O2）：新增 `jsonrpc_line.bs`，`mcp/client` 与 `subagent` 改为调用；门禁 `mcp_client`、`subagent`、`subagent_relay` 必须逐字节不变。
3. **`run` 归位**（O3）：`tool_run_call` 从 `tool_compile.bs` 搬到 `tools/tool_run.bs`，`compile` 只留编译；门禁 `agent_run`、`agent_tools`。
4. **画像接线**（若保留）：`prompt_build` 增加画像段（`prf_rules`），门禁 `prompt_build` 加一条「有画像 ⇒ 系统行多出该段」。
5. **并行只读批次**（若要性能）：`orch_do_calls` 对 `TOOL_PARALLEL_READ_ONLY` 连续批次用线程池；门禁新增「并行批次的预算/顺序/证据语义不变」。

## 六、明确不算缺口的

- 多模态输出靠 MCP（`audiomcp`/`videomcp`/`imagemcp`）：这是设计（确定性原语进程内，媒体能力进程外）。
- 网关 `mcp` 与逐工具行并存：兼容期需要。
- 四个上下文瘦身层并存：触发点不同（单次输出 / 模型主动 / 轮内自动 / 落盘上限）。
- 无 `bash` 沙箱：已单独立 D-46 与设计稿，不是「重合」问题。
