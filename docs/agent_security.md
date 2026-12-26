# Agent 安全边界（2026-12-25）

> 对象：`bsagent` 的 Agent / Subagent / MCP / Tool 四层。
> 判据：每条控制都要有代码落点或门禁；没有落点的写「残」，不写「应该安全」。

## 一、威胁模型

| 来源 | 能做什么 | 主要风险 |
|---|---|---|
| 模型输出 | 生成工具名/参数/文本 | 工具注入、路径越界、凭据泄露 |
| MCP 服务器 | 外部进程，任意代码 | 越权读写、协议注入、长时间挂起、凭据窃取 |
| 子代理 | 进程外 worker | 继承父权限、共享工作区竞写、递归 |
| 用户/客户端 | JSON-RPC 帧 | 伪造审批、取消、越权会话 |
| 提示词 | 用户/MCP 返回文本 | 提示注入，把数据当指令 |

## 二、已落地的控制

### 2.1 唯一调用路径

- 一切工具调用经 `tool_guard_invoke`：查表 → enabled → 预算 → 红线 → 审批 → 执行 → 截断。
- `AgentTool` 带 `risk/approval/origin/effects/evidence/progress/parallel` 元数据；编排器不再按名字猜。
- 三条保护红线：`tests/expected/**`、`bootcompiler/**`、`.agent/gates/**`；`resource/**` 为第四条（§13.7）。
- 工作区围栏：`tool_path_resolve_into` + `tool_path_real_ok`（软链越界）；`bash` 重定向目标扫描。

### 2.2 MCP

- 默认 `RISK_EXEC + APPROVE_ALWAYS`；`--allow-tool mcp.<server>.<tool>` 逐工具放行。
- per-host `McpBroker`；多服务器；逐工具 schema/risk/approval。
- 超时/健康/重启：`McpClient.deadline_ms` + `mcp_call_ex_timeout`；失败清健康位，下一次调用重启。
- 有状态服务器按 `(account, session)` 隔离：`McpServerEntry.sessions` + `broker_call_session`。
- 结果归一化：`isError` → 失败；image 落盘；structured 文本；tool 名 JSON 转义。
- per-server stderr 落 `<store>/<account>/mcp/<server>.log`（`subproc_spawn_log` 在子进程里 dup2 fd 2；目录由 `broker_set_log_dir` 给）。
- **残**：MCP 服务器是任意外部进程，本层不做沙箱；生产建议在容器/受限用户下跑。

### 2.3 子代理

- `SubagentProfile`：read-only / code-worker / image-worker / doc-worker / research-worker / isolated-worker。
- read-only：注册表裁剪，`write/edit/bash` 停用。
- shared：`.agent/locks/workspace.lock` 全局锁。
- isolated：`.agent/worktrees/<tag>` 副本 + 合并。
- 异步 task：`run/wait/collect/cancel`；取消杀子进程组。
- 子代理能力传递：`broker_launch_flags` 按 `allowed_mcp` 传 `--mcp name=command`（空白名单 = 一个都不给）；`subagent_set_approver` 把父侧 `approve_fn` 挂给子代理，`subagent_call` 读到 `session/request_permission` 时按 `approval_policy` 问一次并回 `session/permission`（policy 0 = 不问直接拒）。
- 异步 task 的 worker 线程不挂审批中继（父 `ToolCtx` 会在本轮结束时被释放，借用指针不能跨轮）；异步子任务的审批按「无通道即拒」。
- **残**：CKB 未传给子代理（要先加 `--ckb-index` 档）；任务表已按 `(owner,id)` 隔离。

### 2.4 控制面

- stdio 读线程 + ctrl 队列；`session/cancel` / `session/permission` 在 `orch_run` 期间可读。
- 审批：`host_approve` 发反向帧，`ag_ask` 轮询控制面；超时/无通道即拒。
- WS 控制面：读线程 + ctrl 队列 + `host_poll_control`；握手支持标准 `WebSocket-Key`；取消下沉到 SSE 读环帧边界（`llm_set_stream_abort`）。门禁 `ws_control_gate.sh`（真流式端点下 0.60 秒看到 `-76`）。

### 2.5 提示注入

- MCP 结果以 `ToolResult` 文本回灌；模型应把它当数据，不是指令。
- 当前没有额外的 sanitizer/provenance 标记；这是已知的弱项。
- **残**：MCP 返回的恶意文本仍可能影响模型；需要 provenance 包装或二次确认（未做）。

## 三、凭据与审计

- 凭据只经环境变量/配置文件；`--auth` 会进 `/proc/<pid>/cmdline`，CLI 帮助已警告。
- MCP 配置只存命令/env 名；不存密钥值。
- 审批/取消/工具结果进会话日志；MCP 调用没有独立审计表（残）。

## 四、门禁

- `mcp_broker_tools`：逐工具 allowlist、isError、image、structured、嵌套参数。
- `mcp_broker_session`：有状态服务器 session 隔离。
- `mcp_config`：多服务器配置。
- `agent_control_plane`：cancel/审批端到端。
- `mcp_security.sh`：跑上述安全相关案并汇总。

## 五、已知欠账

- D-38 已消：子代理传 MCP（`--mcp`）/ 审批（反向中继）/ CKB（`--ckb-index` 复用父索引）。
- D-39 artifacts 空数组（已消 2026-12-25：`OrchCfg.artifacts_txt` → `artifacts` 数组 → `task` 回传）。
- D-40 任务表未按 session 隔离（已消 2026-12-25：`TaskHandle.owner` + `(owner,id)` 查表）。
- D-41 skill allowed_tools 未硬绑定（已消 2026-12-25：`.agent/skills/*.md` 首行白名单由 `tool_guard` 硬执行）。
- D-42 已消：MCP stderr 落盘 + WS 握手（标准客户端）+ 控制面（读线程/ctrl 队列/`host_poll_control`），门禁 `mcp_stderr_log`、`ws_control_gate.sh`。
- D-43 已消：`session/prompt` 的 `plan_auto` 接进 `orch_cfg_set_plan_auto`（默认关）。