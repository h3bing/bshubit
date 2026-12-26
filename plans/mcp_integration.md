# MCP 工具来源接入（计划）

> ★2026-12-25：网关工具 `mcp` 已降为兼容入口；正式形状是 `mcp/broker.bs` 的
> per-host 多服务器 + 逐工具 `mcp.<server>.<tool>` 注册（schema/risk/approval、
> 超时/健康/重启、有状态服务器按 session 隔离）。本文保留历史设计，新增实现以
> `L6-app/agent/README.md` §十四 与 `plans/agent_arch_todo.md` 为准。
>
> 背景：agent 的工具是编译期注册进 `G_TOOL_HEAD` 的（现 15 件）。MCP 让外部工具
> 进程按同一入口挂进来，不改 BS 源码、不重编交付件。
> 相关约束：`tool_guard` 是唯一入口；`ToolCtx` 的围栏/审批口径；JSON-RPC 与 stdio
> 已有实现（ACP、`hub_jsonrpc`/`hub_rpc`）。

## 零、前置：双向 stdio 子进程（已具备）

MCP stdio 客户端要「起一个子进程，同时写 stdin、读 stdout，跑整个会话」。
运行时已有全部零件：`hub_fork` / `hub_sys_pipe` / `hub_dup2` / `hub_execvp` /
`hub_fdopen` / `hub_fd_read`，GUI 的 `agent_channel.bs` 就是它的既有用户。

2026-12-16 把它抽成可复用的 `L4-domain/system/hub_process.bs:HubSubproc`
（`subproc_spawn` / `subproc_send` / `subproc_read` / `subproc_close` / `subproc_free`；
读端非阻塞、stderr 不并入协议通道），门禁 `tests/cases/subproc.bs`。
边界：Windows 侧 `hub_execvp` 是明确的 `-1`，该用例在 Windows 上据实跳过。

## 一、形状

- 新模块 `L6-app/agent/mcp/client.bs`：起服务器子进程（`proc_run`/`proc_capture` 家族），
  走 stdio JSON-RPC：
  - `initialize` → `tools/list` → 为每个工具建一行 `AgentTool`；
  - `tools/call` 转发参数，结果包成 `ToolResult`。
- 服务器生命周期归宿主：`mcp_start` 在 `host_serve_*` 之前，`host_free` 时关停。
- 配置只存服务器命令与环境变量名，**凭据不落盘**（同 `config/providers.json` 的纪律）。

## 二、安全（先于功能）

1. **风险不可自报**：MCP 服务器声明的只读/危险提示只作参考。默认按
   `RISK_EXEC + APPROVE_ALWAYS` 处理；宿主可以按「服务器 + 工具名」显式放宽。
2. **围栏不适用**：`tool_guard` 的路径判定针对带 `path` 参数的内置工具。MCP 工具的参数
   是任意 JSON ⇒ 每个工具必须登记「它能碰什么」，否则整体放在审批之后。
3. **确定性**：MCP 依赖外部进程，不进默认门禁；测试用本地 mock 服务器只判协议层。

## 三、落地顺序

1. ~~`client.bs`：JSON-RPC 帧 + `initialize` / `tools/list`~~ ✅ 2026-12-16 已落：`L6-app/agent/mcp/client.bs`（`mcp_open` / `mcp_tools` / `mcp_call` / `mcp_close`，逐行 JSON + 半行缓冲 + 按 id 匹配），门禁 `mcp_client`（`tests/tools/mock_mcp_server.py`，两侧逐字节一致）。
2. ~~把 `tools/list` 的每一项映射成 `AgentTool` 行~~ 2026-12-16 改为**网关工具** `mcp`（list/call 两个动作）：动态行需要 call_fn 认识自己的名字，而 `AgentTool.call_fn(ctx,args)` 没有名字入参；网关把工具名放进参数，避免扩 ToolCtx。
3. ✅ `bsagent --mcp "<command>"` 启动即拉起并登记，退出 `mcp_registry_free_all()` 关停（实测 rc=0）。
4. 风险策略：网关整体 `RISK_EXEC + APPROVE_ALWAYS`（最严）。**按工具名放宽已具备**：`bsagent --allow-tool mcp`（或更细的 `mcp.<server>.<tool>` 名字）走 `tool_guard` 的精确放行名单；`--allow-net` 仍是整档放行。
5. 门禁 `mcp_client`：本地 Python mock MCP 服务器（echo 一个工具），判
   「注册 → 调用 → 结果回到模型」「未授权工具被拒」「服务器退出后不挂死」。

## 四、判据

- 工具数动态：`agent_tool_count()` 在 MCP 注册后增长，测试区分「内置数」与「来源数」。
- 一处失败不影响内置工具：MCP 服务器起不来只记日志并继续（检索是加速，不是生死）。
- 凭据不进 `/proc/<pid>/cmdline`，也不进任何落盘文件。

## 五、边界

- 不做插件树 / 生命周期框架（dsh 的 Cordis 那一层对当前规模过重）。
- MCP 的 resources/prompts 两类能力一期不做，只收 tools。

## 六、模板：Sculta（已实测）

Sculta 是一个面向 AI agent 的开源 3D 建模引擎（GPL-3.0，外部进程，不链接进本仓），
自带 4 工具 MCP server：`eval` / `inspect` / `tx` / `export`。

**服务器配置（MCP 客户端通用形状）**：

```json
{ "mcpServers": { "sculta": { "command": "npx", "args": ["-y", "-p", "sculta-3d", "sculta-mcp"] } } }
```

**本机实测（2026-12-16）**：

```bash
python3 tests/tools/mcp_stdio_probe.py --cmd 'npx -y -p sculta-3d sculta-mcp' \
    --tool eval --arg 'code=part = box(1, 1, 1)'
```

```
INIT:  protocolVersion=2024-11-05  serverInfo={sculta-mcp, 0.4.7}  capabilities={tools:{}}
TOOLS: ['eval', 'inspect', 'tx', 'export']
CALL:  eval → OK parts=1  V=8 F=6 WT=ok  vol=1.000  bbox 1×1×1
RESULT: PASS
```

**接入本仓时的用法**：`client.bs` 起来之后，Sculta 的四个工具会以
`mcp.sculta.eval` 等名字进注册表；默认 `RISK_EXEC + APPROVE_ALWAYS`（它执行的是外部代码），
只在显式 `--allow-net` 或审批通道存在时才真正调用。产出（GLB/STL/STEP）落工作区，
再由 `doc_pipe`/媒体 codec 接进统一表示。

**凭据与网络**：Sculta 不需要凭据；`npx` 首次要出网下载包（之后走缓存）。
