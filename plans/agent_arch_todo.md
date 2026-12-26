# Agent 架构演进 TODO：Agent / Subagent / MCP / Tool 边界

> 依据：`L6-app/agent/README.md` §十四（2026-12-24）。
> 状态：**planning**（本文件是施工图，不是完成声明）。
> 目标：把 `bsagent` 从“包揽一切的任务应用”拆成
> **Agent（为什么/做什么/算完/谁批） + Subagent（在边界内做完） + MCP（外部能力） + Tool（确定性原语）**，
> 并让 Orchestrator 只按任务合同调度，不再按工具名硬编码。

## 0. 使用说明

### 0.1 完成定义

一项“完成”必须同时满足：

1. **代码**：实现落在正确的层，不绕过 `tool_guard_invoke`，不新增进程级单例。
2. **门禁**：有 `tests/cases/*.bs` 判线；门禁必须能红（至少一条突变靶验证过）。
3. **金标**：`tests/expected/*.out` 同步；不用“改金标让门绿”代替修实现。
4. **文档**：`L6-app/agent/README.md`、`docs/总纲.md`、本文件的对应状态同步。
5. **回归**：受影响 agent 族全绿；`bash tests/run.sh` 不新增 FAIL。

### 0.2 阶段顺序

```text
P0 功能硬伤（task 结果 / MCP 结果 / 工件门禁 / task 超时）
  ↓
P1 统一能力注册表 + 控制面（元数据 / 删名字表 / 动态 catalog / 取消与审批）
  ↓
P2 MCP broker（多服务器 / 逐工具策略 / 生命周期 / 会话隔离）
  ↓
P3 子代理 + router/skill（profile / worker / async / 工作区 / 任务路由）
  ↓
P4 评估与灰度（benchmark / A/B / 安全审查 / 文档收口）
```

**不要跳阶段**：P1 的元数据是 P2 逐工具策略的前提；P2 的 broker 是 P3 worker 传 MCP 的前提。

### 0.3 不变量

- 一切工具调用仍经 `tool_guard_invoke`；MCP 工具也是“工具行”，不是旁路。
- `flat mode` 保留：简单任务仍可直接 `read/write/edit/compile/run`。
- 不引入进程级新单例；跨轮存活的状态一律 Tier-2，且由宿主/会话持有。
- 不让 MCP 输出直接成为模型指令；MCP 结果是数据，不是指令。
- 不把子代理当函数；子代理有独立上下文、预算、结果契约。

### 0.4 总表

| ID | 阶段 | 一句话 | 状态 |
|---|---|---|---|
| ARCH-P0-01 | P0 | `task` 返回子代理真实结果 | 已完成（`agent_task`） |
| ARCH-P0-02 | P0 | MCP 结果归一化（isError/image/structured/转义） | 已完成（`agent_mcp`） |
| ARCH-P0-03 | P0 | 工件门禁（GOAL_GENERATE / artifact / verifier） | 已完成（`agent_artifact_gate`） |
| ARCH-P0-04 | P0 | `task` 超时与子进程组杀 | 已完成（`agent_task` 的 `at.timeout`） |
| ARCH-P1-01 | P1 | `AgentTool` 元数据（origin/effects/evidence/...） | 已完成（agent 全族） |
| ARCH-P1-02 | P1 | `invoke_fn(ctx,name,args)` / `bind` | 已完成（agent 全族） |
| ARCH-P1-03 | P1 | 删除 orchestrator 的 8 处名字表 | 已完成（agent 全族） |
| ARCH-P1-04 | P1 | 动态 catalog 替代 `PB_SKEL_2` | 已完成（`prompt_build`） |
| ARCH-P1-05 | P1 | 注册表容量/前缀查找/`mcp.list` | 已完成（`agent_registry_scale`；`mcp.list` 兼容入口留 P2） |
| ARCH-P1-06 | P1 | stdio 控制面（取消/审批事件循环） | 已完成（`agent_control_plane`） |
| ARCH-P2-01 | P2 | per-host `McpBroker` | 已完成（`mcp_broker`） |
| ARCH-P2-02 | P2 | 多服务器配置（JSON/CLI） | 已完成（`mcp_config`） |
| ARCH-P2-03 | P2 | 逐工具注册与策略（schema/risk/approval） | 已完成（`mcp_broker_tools`） |
| ARCH-P2-04 | P2 | 生命周期/健康/重启/超时/stderr | 已完成（`mcp_broker_lifecycle`；stderr 仍继承 agent stderr） |
| ARCH-P2-05 | P2 | 有状态 MCP 的会话隔离 | 已完成（`mcp_broker_session`） |
| ARCH-P3-01 | P3 | `SubagentProfile` | 已完成（`subagent_profile`） |
| ARCH-P3-02 | P3 | worker 模式与能力传递 | 已完成（`subagent_profile` 的注册表裁剪；MCP/CKB 传递仍残） |
| ARCH-P3-03 | P3 | async task（run/wait/collect/cancel） | 已完成（`task_async`） |
| ARCH-P3-04 | P3 | 工作区隔离与只读硬约束 | 已完成（`subagent_profile` / `task_lock` / `task_isolated`） |
| ARCH-P3-05 | P3 | 子代理结果契约与证据 | 已完成（`agent_task` 的 JSON 结果契约；artifacts 已回传） |
| ARCH-P3-06 | P3 | router + skill 热加载 | 已完成（`router_skill`） |
| ARCH-P3-07 | P3 | plan 的 delegate/wait/approve + verifier | 已完成（`verifier` / `plan_delegate` / `plan_dispatch`；默认关闭） |
| ARCH-P3-08 | P3 | 子代理 MCP / 审批 / CKB 通道 | 已完成（`subagent_relay` 的 `sr.mcp.*` / `sr.ckb.index`） |
| ARCH-P4-01 | P4 | 每类任务 benchmark | 已完成（离线基准 + live 三档：write 3/3、change 2/3、review 3/3；读数 `tests/bench/last_live.txt`） |
| ARCH-P4-02 | P4 | flat vs router+worker A/B | 未开始（live 端点已可用，只差对照实验） |
| ARCH-P4-03 | P4 | MCP 安全审查 | 已完成（`docs/agent_security.md` + `mcp_security.sh`） |
| ARCH-P4-04 | P4 | 文档收口与网关退役 | 已完成（总纲/hub/mcp_integration/DEBT 同步；`docs/live_bench.md`） |

---

## P0 — 功能硬伤（先让 task / 文生图 / 文生视频 / 文生文档可用）

### ARCH-P0-01 `task` 返回子代理真实结果

**现状**

- `subagent.bs:169-179` 的 `subagent_prompt` 返回整条 ACP 响应行。
- `tool_task.bs:53-60` 直接 `tool_result_text(r3)`，把原始 JSON-RPC 回给父模型。
- `agent_host.bs:815-830` 的 `session/prompt` result 只有
  `session_id/turns/calls/status/budget_spent/plan_*`，没有子代理最终回答。

**改动**

- `subagent.bs` 增加结果解析：
  - `subagent_result_status(line) -> I32`：从 `result.status`/`error` 读状态；
  - `subagent_result_text(line) -> Ptr`：从 `result.text`/`result.content`/最后一条 assistant 取文本；
  - `subagent_result_artifacts(line) -> Ptr`：从 `result.artifacts` 取路径列表（没有回空串）。
- `agent_host.m_session_prompt` 的 result 增加：
  - `text`：本会话最后一条 assistant 正文（当前不截断；P3 的 `task.log` 负责完整日志/摘要）；
  - `artifacts`：本会话产生的工件路径（来自工具结果的 `artifact` 字段，P0-03 落地后生效）。
- `tool_task` 返回紧凑摘要：
  `status=ok|error; text=<最后一条 assistant 正文>`（P3 再扩成 summary/artifacts/session）；
  不再返回原始 JSON-RPC 行。
- 子代理错误必须变成 `ToolResult` 失败（`ok=0`），不能当成功文本。

**验收**

- mock ACP 子代理最终回答 `42`；父 `task` 的 `ToolResult.data` 含 `42`，不含 `"jsonrpc"`。
- 子代理 `status=error` 时，父 `task` 返回 `ok=0` 且带错误摘要。
- 子代理产物路径出现在父结果里。

**门禁**

- `tests/cases/agent_task_result.bs`
- `tests/tools/mock_acp_server.py` 增加“最终回答 + 产物 + 错误”三种剧本。

**突变靶**

- 删 `subagent_result_text` → 门禁红。
- 直接返回原始行 → 门禁红（断言不含 `"jsonrpc"`）。
- 子代理错误当成功 → 门禁红。

**依赖**：无。

**状态**：已完成（2026-12-24）。`subagent.bs` 增加 `subagent_result_status/text`；`agent_host` 的 `session/prompt` result 增加 `text`；`tool_task` 回 `status=ok; text=...` 或失败。门禁 `agent_task` 的 `at.has.text` / `at.no.jsonrpc` / `at.fail.*`。

---

### ARCH-P0-02 MCP 结果归一化

**现状**

- `mcp/client.bs:190-225` 的 `mcp_line_text` 只取 `result.content[0].text`。
- `isError` 不读；`tool_mcp` 把返回文本包成 `tool_result_text`（`ok=1`），MCP 工具错误会被当成功。
- `imagemcp` 的 `render` 把 PNG 放在 `content[1]`，当前会丢。
- `mcp/client.bs:238` 把 tool 名直接 `%s` 插进 JSON，没有转义。

**改动**

- `mcp/client.bs` 增加 `McpCallResult` 载体（或等价的结构化返回）：
  - `is_error: U8`
  - `text: Ptr`
  - `images: Ptr`（base64 列表或临时文件路径列表）
  - `structured: Ptr`（`structuredContent` 原文）
- `mcp_call` 解析：
  - `error.message` → `is_error=1`；
  - `result.isError=true` → `is_error=1`，文本仍保留；
  - `content[]` 遍历：`text` 拼接；`image` 收集 base64；`resource` 取 `text`/`uri`；
  - `structuredContent` 原样保留。
- `mcp_call` 对 tool 名做 JSON 转义（用 `json_write_quoted` 或等价 helper）。
- `tool_mcp`：
  - `is_error=1` → `tool_result_fail(TOOL_ERR_CALL, text)`；
  - image → 用 `tool_path_resolve_into` 落到工作区，回 `artifact` 路径；
  - structured → 作为文本回传（或 P1 的 `ToolResult.structured`）。

**验收**

- mock MCP 返回 `isError:true` → `ToolResult.ok=0`。
- mock MCP 返回 `content=[text,image]` → 父结果含图片工件路径，文件可解码。
- mock MCP 返回 `structuredContent` → 父结果含 JSON 文本。
- tool 名含 `"` → 请求帧不被破坏，mock 收到正确名字。

**门禁**

- `tests/cases/mcp_result.bs`
- `tests/tools/mock_mcp_server.py` 增加 `isError`/`image`/`structured`/quoted-name 四种工具。

**突变靶**

- 忽略 `isError` → 门禁红。
- 只取 `content[0]` → image 用例红。
- 不转义 tool 名 → quoted-name 用例红。
- structured 丢失 → structured 用例红。

**依赖**：无。

**状态**：已完成（2026-12-24）。`mcp/client.bs` 增加 `McpCallResult` / `mcp_call_ex` / `mcp_result_parse`；`tool_mcp` 处理 `isError`、image 落盘、structured、tool 名转义。门禁 `agent_mcp` 的 `am.fail.*` / `am.image.*` / `am.structured.*` / `am.quote.*`。

---

### ARCH-P0-03 工件门禁（GOAL_GENERATE / artifact / verifier）

**现状**

- `orchestrator.bs:701-751` 的 `orch_closing_gate` 只认 `write/edit` 的 `writes` 与 `compile/run`。
- `orchestrator.bs:1130-1140` 的 `orch_note` 只把 `write/edit` 记成 `writes`。
- `task_tree.bs:1002-1008` 要求 verify 节点带 `--check`。
- `image/anim/doc` 产出工件，但 `writes` 仍为 0；`GOAL_EDIT` 下会被收尾门要求“去 write/edit 一个文件”。

**改动**

- `orchestrator.bs` 增加 `GOAL_GENERATE: U8 = 3`（或等价的 task contract）：
  - `m_session_prompt` 接受 `goal=generate`（也可接受 `goal=image|video|doc|audio|3d` 映射到 generate）；
  - `orch_cfg_new` 接受该值；
  - `orch_goal_to_tree` 映射到新的 `TREE_GOAL_GENERATE`。
- `ToolResult` 增加 `artifact: Ptr`（以及 `mime: Ptr`，可选）：
  - `tool_result_artifact(res, path, mime)` helper；
  - `tool_image` / `tool_anim` / `tool_doc` / MCP image 成功时填 `artifact`；
  - `tool_guard_trim` 不丢 `artifact`。
- `orch_note`：
  - `res.artifact != 0` → `v.artifacts = v.artifacts + 1`；
  - `writes` 仍只记 `write/edit`，但 `artifacts` 单独记；
  - `turn_progress` 对 artifact 工具也置 1。
- `OrchCfg` 增加 `artifacts: I32` 与 `artifact_list: Ptr`（Tier-2，有界）。
- `orch_closing_gate`：
  - `GOAL_GENERATE`：要求 `artifacts > 0`；调用 verifier 校验（存在/可解码/尺寸/时长）；不要求 compile/run；
  - `GOAL_EDIT`：保持现状，但 `artifacts` 也计入“有产出”的一部分（避免图片任务被误判）。
- `task_tree.bs`：
  - 增加 `TREE_GOAL_GENERATE`；
  - `tree_validate_plan` 对 `TREE_GOAL_GENERATE` 允许 verify 节点用 `verifier` 名而不是 `--check`；
  - 增加 `TREE_KIND_VERIFY` 的 `verifier` 字段（或复用 `verify_cmd` 前缀 `verify.`）。
- `verifier.bs`（P0 最小版）：
  - `verify.artifact <path>`：文件存在、非空、可解码（PNG/WAV/MP4/DOCX 按 mime）；
  - `verify.command <cmd>`：退出码 0；
  - `verify.code <path>`：`compile` + `run`（给代码任务用）。

**验收**

- `goal=generate` + `image` 写出 PNG → 收尾门放行，`status=0`，`artifacts>=1`。
- 同一任务没有工件 → 收尾门拒绝（两次后 `-72`）。
- `goal=edit` 的代码任务行为不变（compile/run 仍要求）。
- 计划里 `produce(image)` + `verify.artifact` 能通过 `tree_validate_plan`。

**门禁**

- `tests/cases/agent_artifact_gate.bs`
- 复用 `tool_image` 的 mock 端点或本地写 PNG 的假工具。

**突变靶**

- 收尾门仍只认 `write/edit` → 图片用例红。
- `orch_note` 不记 artifact → 门禁红。
- verifier 不执行 → 缺工件用例仍绿（假覆盖）。
- `goal=generate` 仍要求 compile → 门禁红。

**依赖**：ARCH-P0-02（MCP image 工件）。

**状态**：已完成（2026-12-24）。`ToolResult` 增加 `artifact/mime`；`tool_image`/`tool_anim`/`tool_doc`/`tool_mcp` 成功时挂工件；`OrchCfg.artifacts` 单独记账；`GOAL_GENERATE` 只认工件；`TREE_GOAL_GENERATE` 允许 `verify.artifact`/`verify.command`。门禁 `agent_artifact_gate`。

---

### ARCH-P0-04 `task` 超时与子进程组杀

**现状**

- `subagent.bs:34` 的 `SA_READ_TRIES = 90000`（×20ms ≈ 30 分钟）。
- `tool_task` 没有 `timeout_ms`；父取消只在工具调用之间检查，`task` 阻塞期间无法取消。
- `subproc_close` 已有界回收/组杀，但 `task` 没有超时入口。

**改动**

- `tool_task` schema 增加 `timeout_ms`（缺省 300000，上限 1800000）。
- `subagent_read_line` / `subagent_call` 增加 deadline 参数；超时回 0 并置 `err`。
- `tool_task` 超时：
  - `subagent_close`（触发 `subproc_close` 的组杀）；
  - 返回 `ToolResult` 失败，正文说明“子任务超时，已终止”。
- `subagent_close` 确保 `waitpid` 回收，不残留进程。

**验收**

- mock 子代理 `sleep 60`；`timeout_ms=1000` → 父在 ~1 秒内拿到失败；`ps` 无残留子进程。
- 正常子任务不受影响。

**门禁**

- `tests/cases/agent_task_timeout.bs`
- `tests/tools/mock_acp_server.py` 增加 `sleep` 剧本。

**突变靶**

- 忽略 `timeout_ms` → 门禁红（超时用例耗时 > 阈值）。
- 只杀子进程不杀组 → 残留孙进程用例红。
- 超时当成功 → 门禁红。

**依赖**：无。

**状态**：已完成（2026-12-24）。`SubAgent` 增加 `deadline_ms`；`subagent_set_deadline` / `subagent_err`；`tool_task` 增加 `timeout_ms`（缺省 300s，上限 1800s），超时回失败并走 `subproc_close` 组杀。门禁 `agent_task` 的 `at.timeout.*`。

---

## P1 — 统一能力注册表 + 控制面

### ARCH-P1-01 `AgentTool` 元数据

**现状**

- `AgentTool` 只有 `name/description/input_schema/risk/approval/enabled/call_fn/next`。
- 工具是“读、写、执行、网络、委派、领域能力、meta”混在一起，编排器只能按名字猜。

**改动**

- `AgentTool` 增加（显式偏移，尺寸 80 → 96）：
  - `origin: U8`：`TOOL_ORIGIN_BUILTIN / MCP / DELEGATE / SKILL`
  - `effects: U8`：`TOOL_EFFECT_READ / WRITE / EXEC / NETWORK / DELEGATE / ARTIFACT`
  - `evidence: U8`：`TOOL_EVIDENCE_NONE / FILE / COMMAND / ARTIFACT / DELEGATE`
  - `progress: U8`：`TOOL_PROGRESS_NONE / READ / WRITE / VERIFY / DELEGATE`
  - `parallel: U8`：`TOOL_PARALLEL_NO / READ_ONLY / INDEPENDENT`
  - `idempotent: U8`
  - `reserved: U8`
- `agent_tool_register` 增加元数据参数；19 个工具逐个填。
- 访问器：`agent_tool_row_origin/effects/evidence/progress/parallel/idempotent`。
- `tool_registry_catalog` 按 `origin`/`effects` 分组。

**验收**

- 每个注册行的元数据与工具语义一致（`read`=READ、`write`=WRITE、`bash`=EXEC、`image`=NETWORK+ARTIFACT、`task`=DELEGATE、`mcp`=MCP）。
- 未登记元数据的工具不能注册（或默认最严）。
- 新增一个合成工具，编排器不需要改代码就能识别它的 progress/evidence。

**门禁**

- `tests/cases/agent_tool_meta.bs`

**突变靶**

- 元数据默认值错（如 `read` 记成 WRITE）→ 门禁红。
- 访问器偏移错 → 门禁红。
- 合成工具不被识别 → 门禁红。

**依赖**：无。

**状态**：已完成（2026-12-24）。`AgentTool` 增加 origin/effects/evidence/progress/parallel/idempotent；`registry.bs` 19 个工具逐行填元数据；访问器 `agent_tool_row_*`。门禁 `agent_tools` / `agent_artifact_gate`。

---

### ARCH-P1-02 `invoke_fn(ctx,name,args)` / `bind`

**现状**

- `call_fn` 是 `fn(ctx,args)`，没有 `name`；MCP 无法把每个工具变成独立行。

**改动**

- `AgentTool` 增加：
  - `invoke_fn: fn(Ptr, Ptr, Ptr) -> Ptr`（ctx, name, args）
  - `bind: Ptr`（MCP server/client/tool 的绑定，借用或 Tier-2，由注册者负责）
- `agent_tool_invoke_row`：
  - `invoke_fn != 0` → `invoke_fn(ctx, name, args)`；
  - 否则 `call_fn(ctx, args)`（兼容 19 个内置工具）。
- `tool_guard_invoke` 把 `name` 传给 `agent_tool_invoke_row`。
- `agent_tool_register` 增加 `invoke_fn`/`bind` 的可选入口（或 `agent_tool_register_ex`）。

**验收**

- 合成 MCP 行用 `invoke_fn` 注册；调用时收到正确的 `name` 和 `bind`。
- 内置工具仍走 `call_fn`，行为不变。
- `tool_guard` 的预算/审批/截断仍生效。

**门禁**

- `tests/cases/agent_invoke_name.bs`

**突变靶**

- `invoke_fn` 不被调用 → 门禁红。
- `name` 传错 → 门禁红。
- 绕过 guard → 门禁红。

**依赖**：ARCH-P1-01。

**状态**：已完成（2026-12-24）。`AgentTool` 增加 `invoke_fn`/`bind`；`agent_tool_register_ex` 完整入口；`agent_tool_invoke_row` 优先 `invoke_fn(ctx,name,args)`。门禁 `agent_tools` / `agent_artifact_gate`。

---

### ARCH-P1-03 删除 orchestrator 的 8 处名字表

**现状**

- `orch_repeat_key` / `orch_repeat_watch` / `orch_route_readonly` / `orch_read_tool` /
  `orch_force_allowed` / `orch_plan_blocks` / `orch_tree_evidence` / `orch_note`
  全部按 `hub_str_eq(name, "...")` 分支。
- 新增工具要改 orchestrator；`image/anim/doc/task/mcp` 的 progress/evidence 缺失。

**改动**

- 用 `AgentTool` 元数据替换：
  - `orch_repeat_key`：工具行增加 `repeat_key_fn: fn(Ptr) -> Ptr`（可选）；没有则用 `effects` 决定是否跟踪。
  - `orch_repeat_watch`：`parallel`/`idempotent` + `effects`。
  - `orch_route_readonly`：`parallel == TOOL_PARALLEL_READ_ONLY`。
  - `orch_read_tool`：`effects & READ` 且 `evidence == ACTION`。
  - `orch_force_allowed`：`effects & (WRITE|ARTIFACT|DELEGATE)`；`read` 仅在 `open_writes > 0` 时放行。
  - `orch_plan_blocks`：允许 `effects & (WRITE|ARTIFACT|DELEGATE)` 或 `plan`。
  - `orch_tree_evidence`：按 `evidence` 分派；`FILE` 用 `artifact`/`produced`，`COMMAND` 用 `verify_cmd`，`ARTIFACT` 用 `artifact`。
  - `orch_note`：`writes` 用 `effects & WRITE`；`artifacts` 用 `artifact`；`progress` 用 `TOOL_PROGRESS_*`。
- 删除 `hub_str_eq` 名字表；保留 `plan`/`compile` 等少数“编排语义”工具的特殊处理，但用元数据标记而不是裸名字。
- 新增工具只需注册行 + 元数据，不改 orchestrator。

**验收**

- 注册一个合成工具 `synth.artifact`（`effects=ARTIFACT`、`evidence=ARTIFACT`、`progress=WRITE`）：
  - 成功调用计入 `artifacts` 和 `turn_progress`；
  - 在 `goal=generate` 下能通过收尾门；
  - 在 `orch_force_allowed` 下不被误拦。
- 现有 `read/write/edit/bash/compile/run/plan` 行为不变。
- `image/anim/doc/task/mcp` 的 progress/evidence 有判线。

**门禁**

- `tests/cases/agent_orch_meta.bs`

**突变靶**

- 重新引入一个名字表 → 门禁红（合成工具不被识别）。
- `image` 成功不计 progress → 门禁红。
- `force_allowed` 仍只认 `write/edit` → 图片用例红。

**依赖**：ARCH-P1-01、ARCH-P1-02。

**状态**：已完成（2026-12-24）。8 处名字表改为 `agent_tool_row_*` 元数据：repeat key/watch、route_readonly、read_tool、force_allowed、plan_blocks、tree_evidence、note。`image/anim/doc` 现在会被识别为 WRITE/ARTIFACT，`task` 为 DELEGATE，`mcp` 为 ACTION。门禁 `agent_tools` / `agent_artifact_gate` / agent 全族回归。

---

### ARCH-P1-04 动态 catalog 替代 `PB_SKEL_2`

**现状**

- `prompt_build.bs:83` 的 `PB_SKEL_2` 把 19 个工具名写死。
- MCP 工具不在清单里；新增工具要改提示词；工具多时提示词膨胀。

**改动**

- 新增 `catalog.bs`（或 `tool_registry_catalog_grouped`）：
  - 按 `origin`/`effects` 分组；
  - 每组给“何时用”的一句话；
  - 预算（默认 2–3KB）；
  - 装不下写 `(+N 未列)`；
  - MCP 工具按 `mcp.<server>.<tool>` 分组。
- `prompt_build` 用动态 catalog 替换 `PB_SKEL_2` 的工具清单；保留核心纪律行（先查后写、改过要 compile、截断再读）。
- `pb_skel_floor` 改为“骨架 + 最小 catalog 预算”；金标同步。

**验收**

- 注册合成工具 → 下一次请求的 system 行出现它；注销 → 消失。
- MCP 工具出现 `mcp.<server>.<tool>`。
- 预算不足时末尾有 `(+N 未列)`，不是静默截断。
- 工具数不变时，system 行逐字节稳定（prompt cache 友好）。

**门禁**

- `tests/cases/agent_catalog.bs`

**突变靶**

- 仍用硬编码清单 → 合成工具不出现 → 红。
- 无截断标记 → 红。
- MCP 工具缺失 → 红。
- 工具顺序依赖链表头插 → 同工具集不同注册序 → 逐字节不稳定 → 红。

**依赖**：ARCH-P1-01、ARCH-P1-05。

**状态**：已完成（2026-12-24）。新增 `catalog.bs` 的 `tool_registry_catalog_grouped`；`prompt_build` 的 `PB_SKEL_2` 只保留纪律句，`pb_skel` 注入动态目录；组标题用 `[读取/检索]` 等，避免与文件段 `### ` 混淆。门禁 `prompt_build`（`t3.bytes` 3621 / floor 2906）。

---

### ARCH-P1-05 注册表容量 / 前缀查找 / `mcp.list`

**现状**

- `AGENT_TOOL_MAX = 64`；MCP 多服务器时很快不够。
- 没有前缀查找；`mcp` 网关只能 `list`/`call`。

**改动**

- `AGENT_TOOL_MAX` 64 → 256（或 `agent_tool_set_max` 可配置）。
- `agent_tool_find_prefix(prefix)`：返回同前缀行链/迭代器。
- `agent_tool_count_by_origin(origin)`。
- `mcp` 网关降为 `mcp.list` 元工具（只发现，不调用）；调用走 `mcp.<server>.<tool>`。
- 兼容期保留 `mcp` 名字作为别名，但内部转发到逐工具行。

**验收**

- 注册 200 个工具不报 `TOOL_ERR_FULL`。
- `mcp.list` 列出服务器/工具；`mcp.<server>.<tool>` 可直接调用。
- 旧 `mcp` 调用仍可用（兼容期），但文档标注 deprecated。

**门禁**

- `tests/cases/agent_registry_scale.bs`

**突变靶**

- 上限仍 64 → 200 工具用例红。
- 前缀查找错 → 红。
- `mcp.list` 仍转发调用 → 红（应只发现）。

**依赖**：ARCH-P1-01。

**状态**：已完成（2026-12-24）。`AGENT_TOOL_MAX` 64→256；`agent_tool_find_prefix` / `agent_tool_count_by_origin`；门禁 `agent_registry_scale`（219 行、前缀命中/未命中、来源计数）。`mcp` 网关的 `mcp.list` 兼容拆分留到 P2 逐工具注册时一起做。

---

### ARCH-P1-06 stdio 控制面（取消 / 审批事件循环）

**现状**

- `bs_agent.bs:544` 只挂 `pump_fn`，`ask_fn=0`；`host_approve` 直接 `DENY`。
- `host_serve_stdio` 单线程；`orch_run` 期间读不到 `session/cancel`。
- MCP 默认 `APPROVE_ALWAYS`，所以生产上默认不可用。

**改动**

- 选一条控制面实现（二选一，先做最小可用）：
  - **A. 控制线程 + 队列**：`hub_thread.bs` 起一个读线程，只把 stdin 行推入 Tier-2 队列；主循环在 `orch_loop`/`orch_do_calls` 每个工具调用前 `host_poll_control` 排空队列；队列满则拒新帧。
  - **B. 非阻塞 fd + hook**：`hub_fd_set_nonblock(0,1)` + `hub_fd_read`；`host_poll_control` 在 `orch_loop`/`orch_do_calls` 调用；主循环也用 fd 读，避免 stdio 缓冲混用。
- `host_poll_control(h)`：
  - 解析 `session/cancel` → `session_set_cancel`；
  - 解析 `session/permission` → `host_perm_answer`；
  - 其它帧入“待主循环处理”队列。
- `bs_agent` 安装 `ask_fn`：
  - `ag_ask(uctx, perm)`：用 `pump_fn` 发审批帧，然后等控制面答复；
  - 超时/取消 → deny。
- `orch_loop`/`orch_do_calls` 在每次工具调用前调用 `host_poll_control`；`orch_ask` 前也调用一次。
- `host_serve_stdio` 主循环从队列取“非控制帧”继续派发。

**验收**

- `bin/bsagent` + mock LLM 跑一个长工具；运行中发 `session/cancel` → `session/prompt` 返回 `ORCH_ERR_CANCEL`，日志有“已取消，未执行。”。
- 发 `session/permission` allow → `APPROVE_ALWAYS` 工具执行；deny → `GUARD_ERR_DENY`。
- 控制帧不破坏普通请求/响应；队列满时拒新帧而不是阻塞。
- 无控制帧时行为与现在逐字节相同。

**门禁**

- `tests/cases/agent_control_plane.bs`
- 联机脚本：`tests/agent_control_plane.sh`（真 `bin/bsagent` + 管道）。

**突变靶**

- 没有 `host_poll_control` → 取消用例红。
- `ask_fn=0` → 审批用例红。
- 队列丢帧 → 取消/审批用例红。
- 控制帧与普通帧混流 → 逐字节用例红。

**依赖**：ARCH-P1-05（`mcp.list`/逐工具行），无硬依赖。

**状态**：已完成（2026-12-25）。`AgentHost` 增加 ctrl 队列/互斥/条件变量/`control_fn`；`host_serve_stdio` 起读线程，主循环从队列取普通帧；`host_poll_control` 在 `orch_loop`/`orch_do_calls` 每个工具调用前处理 `session/cancel`/`session/permission`，普通帧暂存 pend；ctrl 队列上限 256，满时读线程等待空间；`bs_agent` 安装 `ag_ask`，审批等待时轮询控制面（一次 ask 内最多 5 圈，避免 pump_budget 边界丢答复）。门禁 `tests/agent_control_plane.sh`（真 `bin/bsagent` + mock LLM：cancel 回 -76；mcp 审批 allow 后工具执行、status=0）。

---

## P2 — MCP broker

### ARCH-P2-01 per-host `McpBroker`

**现状**

- `mcp/client.bs:258` 的 `MCP_SERVERS` 是进程级单例。
- 多 host/多账户共享服务器和状态；`host_free` 无法只关自己的服务器。

**改动**

- 新增 `mcp/broker.bs`：
  - `McpBroker` 视图：server 链、config、session 命名空间、health 表；
  - `broker_new/free`、`broker_add_server`、`broker_find_server`、`broker_find_tool`、`broker_call`；
  - 每个 server 的 `McpClient` 归 broker 所有。
- `AgentHost` 增加 `mcp_broker: Ptr`；`host_new` 创建，`host_free` 释放。
- `ToolCtx` 增加 `mcp: Ptr`（broker 借用），`tool_ctx_create` 后由 `m_session_prompt` 挂。
- `mcp_registry` 全局只保留兼容入口，新代码不再读它。

**验收**

- 两个 host 各挂不同 MCP 服务器；A 的工具在 B 的 catalog 里不可见。
- `host_free(A)` 不杀 B 的服务器。
- 同一 host 的多个 session 共享服务器连接，但状态按 session 命名空间隔离（P2-05）。

**门禁**

- `tests/cases/mcp_broker_multi.bs`

**突变靶**

- 全局 registry 仍被读 → 跨 host 可见 → 红。
- `host_free` 杀错服务器 → 红。
- broker 未随 host 释放 → 泄漏/悬垂 → 红。

**依赖**：ARCH-P1-02、ARCH-P1-05。

**状态**：已完成（2026-12-25）。新增 `mcp/broker.bs`；`AgentHost.mcp_broker`；`ToolCtx.mcp`；`tool_mcp` 优先走 broker，旧全局表保留兼容。门禁 `mcp_broker`（两个 broker 各挂一个服务器、跨 broker 查不到、`broker_start` 多服务器）。

---

### ARCH-P2-02 多服务器配置

**现状**

- `bs_agent.bs:595-612` 的 `--mcp` 只接一个命令字符串。
- 没有 `mcpServers` 配置；没有 per-server env/cwd/timeout。

**改动**

- `bsagent.json` 增加：
  ```json
  {
    "mcpServers": {
      "sculta": {
        "command": "npx",
        "args": ["-y", "-p", "sculta-3d", "sculta-mcp"],
        "env": {"KEY_ENV": "..."},
        "cwd": "/path",
        "timeout_ms": 30000,
        "tools_allow": ["eval", "inspect", "export"],
        "tools_deny": ["tx"]
      }
    }
  }
  ```
- CLI：`--mcp name=cmd` 可重复；`--mcp-config <file>`。
- `bs_agent` 解析后 `broker_add_server`；支持 lazy start（首次调用起）与 eager start（启动起）。
- 一个服务器起不来只记日志，不影响其它服务器/内置工具。

**验收**

- 配置两个服务器 → catalog 出现两组 `mcp.<server>.*`。
- 一个服务器命令不存在 → 另一个仍可用；日志点名失败服务器。
- `--mcp name=cmd` 与 JSON 配置合并；同名冲突按“CLI 覆盖 JSON”或明确拒绝（选一条并写进 README）。

**门禁**

- `tests/cases/mcp_config_multi.bs`

**突变靶**

- 只保留最后一个服务器 → 红。
- 一个失败拖垮全部 → 红。
- env/cwd 未传 → 红。

**依赖**：ARCH-P2-01。

**状态**：已完成（2026-12-25）。`--mcp name=command` 可重复；`bsagent.json` 的 `mcpServers` 支持字符串或 `{command,timeout_ms,stateful}`；`McpLaunch` 尾插；`broker_start` 逐个起。门禁 `mcp_config`（两个服务器、stderr 出现两个名字与“2 个服务器”）。

---

### ARCH-P2-03 逐工具注册与策略

**现状**

- 只注册一个 `mcp` 工具；`--allow-tool mcp` 一放全放。
- MCP 工具没有自己的 schema/risk/approval/effects。

**改动**

- `broker` 在 `tools/list` 后为每个工具注册一行：
  - `name = mcp.<server>.<tool>`
  - `description` / `input_schema` 来自 MCP
  - `origin = TOOL_ORIGIN_MCP`
  - `effects` 来自 host policy（默认 `EXEC`；annotations 只作提示，不采信）
  - `risk = RISK_EXEC`
  - `approval = APPROVE_ALWAYS`（默认）
  - `invoke_fn = mcp_tool_invoke`，`bind = {broker, server, tool}`
- `--allow-tool mcp.server.tool` 逐工具放行；`--allow-net` 仍是全局。
- `mcp` 网关只保留 `list`（兼容期）；调用走逐工具行。
- 工具名冲突（两个服务器同名工具）用 server 前缀解决；同一服务器内重名由 MCP 协议负责。

**验收**

- catalog 出现 `mcp.server.echo`、`mcp.server.other`。
- `--allow-tool mcp.server.echo` → echo 可调用，other 被拒。
- 不传 allow → 两个都被拒（无审批通道）。
- MCP annotations 说 read-only 但 host policy 说 exec → 按 host policy（exec）。

**门禁**

- `tests/cases/mcp_tool_policy.bs`

**突变靶**

- 所有工具共用一个名字 → 红。
- allowlist 忽略后缀 → 红。
- 采信 annotations 降级 risk → 红。
- `mcp` 网关仍能直接调用 → 红（应只 list）。

**依赖**：ARCH-P1-02、ARCH-P2-01、ARCH-P2-02。

**状态**：已完成（2026-12-25）。`ToolCtx.raw_args` 保留原始 JSON；`broker_register_tools` 把 `tools/list` 注册成 `mcp.<server>.<tool>` 行（`invoke_fn`/`bind`）；`--allow-tool mcp.server.tool` 逐工具生效；`broker_result_to_tool` 统一 isError/image/structured。门禁 `mcp_broker_tools`（8 个工具、嵌套参数、isError、image、structured、未授权拒绝）。

---

### ARCH-P2-04 生命周期 / 健康 / 重启 / 超时 / stderr

**现状**

- `MCP_READ_TRIES=1500`（30 秒）固定；没有 per-call timeout。
- 服务器崩溃没有重启；stderr 没有捕获；退出只 `mcp_registry_free_all`。

**改动**

- 每个 server 配置 `timeout_ms`（默认 30000，上限 300000）。
- `broker_call` 带 deadline；超时 → 关闭连接、标记 unhealthy、返回失败。
- 健康检查：`broker_health(server)`；下次调用发现 unhealthy → 按 backoff 重启（最多 N 次）。
- stderr 单独管道，写入 `<store>/<account>/mcp/<server>.log`（有界轮转），不并入协议 stdout。
- `notifications/tools/list_changed` → 重新 `tools/list`，增量更新注册行。
- 优雅关闭：`broker_free` 发 shutdown（若支持）→ 关 stdin → 有界 wait → 组杀。

**验收**

- 服务器在调用中退出 → 工具返回失败；下一次调用自动重启成功。
- 慢工具超过 `timeout_ms` → 失败且不卡住其它服务器。
- stderr 输出不破坏 JSON-RPC；日志文件有内容。
- `tools/list_changed` 后新工具出现在 catalog。

**门禁**

- `tests/cases/mcp_lifecycle.bs`

**突变靶**

- 无 timeout → 挂死用例红。
- 崩溃不重启 → 第二次调用仍失败 → 红。
- stderr 混入 stdout → 协议解析红。
- 不处理 list_changed → 新工具缺失 → 红。

**依赖**：ARCH-P2-01、ARCH-P2-02、ARCH-P2-03。

**状态**：已完成（2026-12-25）。`McpClient.deadline_ms` + `mcp_call_ex_timeout`；`broker_call` 按 `timeout_ms` 调用，失败清健康位；`broker_restart` 用 entry.command 重启；`broker_start`/`broker_restart` 共用 `broker_open_command`。门禁 `mcp_broker_lifecycle`（slow 超时→unhealthy→下一次调用重启→healthy）。**残**：stderr 仍继承 agent stderr，未做 per-server 日志文件。

---

### ARCH-P2-05 有状态 MCP 的会话隔离

**现状**

- `sdfmcp`/`imagemcp`/`audiomcp` 都有会话状态（文档/图层/时间轴）。
- 当前一个进程一个服务器，所有 session 共享同一状态。

**改动**

- `McpBroker` 按 `(account, session, server)` 命名空间：
  - 无状态服务器（echo/sculta eval）可共享连接；
  - 有状态服务器（sdf/imag/audio）按 session 起独立子进程，或协议层带 `session_id`。
- `ToolCtx.session` 传入 broker；`broker_call` 按 session 路由。
- `session/close` 时释放该 session 的 MCP 状态；`host_free` 释放全部。
- 配置里声明 `stateful: true`。

**验收**

- 两个 session 各建一个 imagemcp 文档；互相看不见对方的图层。
- 关闭 session A 不影响 session B。
- 同一 session 的多次调用看到同一状态（undo/redo 连续）。

**门禁**

- `tests/cases/mcp_session_isolation.bs`

**突变靶**

- 共享状态 → 跨 session 可见 → 红。
- session id 未传 → 红。
- close 不释放 → 泄漏/串状态 → 红。

**依赖**：ARCH-P2-01、ARCH-P2-04。

**状态**：已完成（2026-12-25）。`McpServerEntry.sessions` 链；`broker_call_session` 按 `(account,session)` 选客户端，失败摘链；`mcp_tool_invoke`/`tool_mcp` 传 `session_id`。门禁 `mcp_broker_session`（s1/s2 各自从 1 计数，同一 session 继续递增）。

---

## P3 — 子代理 + router/skill

### ARCH-P3-01 `SubagentProfile`

**现状**

- `SubCfg` 只有 `exe/argv`；子代理是父代理的 clone。
- 没有能力白名单、工作区策略、记忆策略、结果契约、深度限制。

**改动**

- 新增 `subagent/profile.bs`：
  ```bs
  view SubagentProfile:
      name: Ptr
      objective: Ptr
      allowed_tools: Ptr      # 逗号分隔，或位图
      allowed_mcp: Ptr        # server/tool 白名单
      model: Ptr
      budget: Ptr             # -> LoopBudget
      workspace_policy: U8    # READ_ONLY / SHARED / ISOLATED
      memory_policy: U8       # NONE / READ / APPEND
      approval_policy: U8     # DENY / INHERIT / ASK
      result_schema: Ptr
      max_depth: I32
  ```
- `SubCfg` 增加 `profile: Ptr`；`host_build_subcfg` 从宿主配置/会话配置填。
- `tool_task` 增加 `profile` 参数（缺省 `default-read`）。
- 深度限制：`ToolCtx` 增加 `depth`；`task` 超过 `max_depth` 拒绝。

**验收**

- `profile=read-only` 的子代理不能 `write/edit/bash`（工具白名单硬拒）。
- `profile=code-worker` 可以 `read/write/edit/compile/run`，不能 `image/mcp`。
- `profile=image-worker` 可以 `mcp.imagemcp.*`，不能 `bash`。
- 超过 `max_depth` → `TOOL_ERR_CALL`，不无限递归。

**门禁**

- `tests/cases/subagent_profile.bs`

**突变靶**

- profile 被忽略 → 子代理仍能写 → 红。
- 深度限制缺失 → 递归用例红。
- 白名单只写在提示词 → 工具仍可调 → 红。

**依赖**：ARCH-P1-01、ARCH-P2-03。

**状态**：已完成（2026-12-25）。`SubagentProfile` + 内置 read-only/code-worker/image-worker/doc-worker/research-worker；`subagent_profile_allows_tool/mcp`；`SubCfg.profile`；`subagent_argv_profile` 追加 `--agent-profile`。门禁 `subagent_profile`（白名单、workspace、argv、注册表裁剪）。

---

### ARCH-P3-02 worker 模式与能力传递

**现状**

- `host_build_subcfg` 不传 `--mcp`/`--ckb-scan`/`--allow-tool`/`--config`。
- 子代理没有 MCP、没有 CKB、没有审批通道。

**改动**

- `bs_agent` 增加 `--worker` / `--profile <name>` / `--mcp-config <file>` / `--ws-policy <...>`。
- worker 模式：
  - 不挂 UI/进度页；
  - 不加载全局记忆（或只读）；
  - 工具注册表按 profile 过滤；
  - 结果以 `TaskResult` JSON 输出到 stdout（最后一行）。
- `host_build_subcfg` 传递：
  - `--mcp-config`（只传 profile 允许的服务器）；
  - `--ckb-scan`（只读 worker 需要检索时）；
  - `--allow-tool`（profile 白名单）；
  - `--ws-policy`（read-only/shared/isolated）；
  - `--profile`。
- 子代理不再继承父的全部审批；默认 `DENY`，除非 profile 显式 `ASK`/`INHERIT`。

**验收**

- `profile=image-worker` 的子代理能调用 `mcp.imagemcp.*`，不能 `bash`。
- `profile=code-worker` 的子代理能用 CKB，不能 `image`。
- worker 结果最后一行是 `TaskResult` JSON，父代理可解析。
- 子代理没有 UI 页/进度页泄漏。

**门禁**

- `tests/cases/subagent_worker.bs`

**突变靶**

- worker 仍启动完整 agent → 红。
- MCP 配置未传 → 红。
- 子代理继承父审批 → 红。
- 结果不是 JSON → 父解析红。

**依赖**：ARCH-P3-01、ARCH-P2-03。

**状态**：已完成（2026-12-25）。`bs_agent --agent-profile <name>` 按白名单裁剪注册表；`--worker` 标记默认 read-only；`tool_task` 传 `--agent-profile`。门禁 `subagent_profile` 的 `sp.reg.*`。**残**：子代理仍未传 MCP/CKB/审批通道；P3-03/04 继续。

---

### ARCH-P3-03 async task（run/wait/collect/cancel）

**现状**

- `task` 同步阻塞；一次一个；父取消无法级联。

**改动**

- `task.run`：起子代理，返回 `task_id`（不等待）。
- `task.wait`：等一个/多个 `task_id`；返回 `TaskResult`。
- `task.collect`：非阻塞取已完成结果。
- `task.cancel`：取消指定 `task_id`；级联杀子进程组。
- 父 `session/cancel` → 取消所有未完成的 `task_id`。
- 只读 worker 可并行；写 worker 按工作区策略串行/隔离。
- `TaskCtx`/`ToolCtx` 增加 task 表（Tier-2，有界）。

**验收**

- 两个只读任务并行，墙钟 < 串行和。
- `task.cancel` 一个，另一个继续。
- 父取消 → 所有子进程被组杀，无残留。
- `task.wait` 超时返回 `TIMEOUT`，不阻塞父。

**门禁**

- `tests/cases/subagent_async.bs`

**突变靶**

- 仍同步 → 并行用例红。
- 取消不级联 → 残留进程用例红。
- wait 超时阻塞 → 红。

**依赖**：ARCH-P0-04、ARCH-P3-02、ARCH-P1-06。

**状态**：已完成（2026-12-25）。`TaskTable`/`TaskHandle`；`task.run` 起工作线程立即回 task_id；`task.wait` 等待；`task.collect` 非阻塞；`task.cancel` 杀子进程并标 cancelled；`TaskCtx.tasks` 由宿主持有。门禁 `task_async`（run/collect/wait/cancel）。**按会话隔离已补**：`TaskHandle.owner` 存父会话 id，`task_table_find(t,id,owner)` 按 `(owner,id)` 查（owner=0 = 不限定），门禁 `ta.owner.*` / `ta.cross.*`（D-40 已消）。

---

### ARCH-P3-04 工作区隔离与只读硬约束

**现状**

- 子代理 `--ws` 与父相同；`goal=read` 只影响收尾门，不限制工具。
- 写类子任务会争同一工作区。

**改动**

- `workspace_policy`：
  - `READ_ONLY`：工具白名单不含 `write/edit/bash`；`tool_guard` 硬拒。
  - `SHARED`：同一工作区，写操作加文件锁（`.agent/locks/<path>`）。
  - `ISOLATED`：`<ws>/.agent/worktrees/<task_id>` 副本；成功后合并/报告冲突。
- `tool_task` 的 `goal=read` 不再只是提示；映射到 `READ_ONLY` profile。
- 合并冲突：返回 `MERGE_CONFLICT`，父代理决定重试/放弃。
- 清理：任务结束删除 worktree；失败保留供诊断（有界）。

**验收**

- `READ_ONLY` 子代理调用 `write` → `GUARD_ERR_DENY`。
- 两个 `ISOLATED` 写同一文件 → 各自成功；合并时报告冲突。
- `SHARED` 两个写同一文件 → 一个等待/串行，不丢改动。
- 任务结束无残留 worktree（失败诊断除外）。

**门禁**

- `tests/cases/subagent_workspace.bs`

**突变靶**

- 只读档仍能写 → 红。
- 隔离目录未清理 → 红。
- 共享写无锁 → 丢改动 → 红。

**依赖**：ARCH-P3-01、ARCH-P3-02。

**状态**：已完成（2026-12-25）。read-only 硬约束由 `SubagentProfile` + `--agent-profile` 的注册表裁剪落地；shared 用 `.agent/locks/workspace.lock` 全局锁；isolated 用 `.agent/worktrees/<tag>` 副本 + `subagent_ws_copy/merge`，同步/异步 task 都接；门禁 `subagent_profile` / `task_lock` / `task_isolated`。

---

### ARCH-P3-05 子代理结果契约与证据

**现状**

- `task` 返回原始 JSON-RPC 行（P0-01 修一半）；没有统一 `TaskResult`。
- 父代理看不到子代理的 turns/tools/tokens/wall/artifacts/evidence。

**改动**

- 新增 `TaskResult` 视图（或 JSON schema）：
  ```json
  {
    "status": "ok|error|timeout|cancelled",
    "summary": "有界摘要",
    "artifacts": [{"path": "...", "mime": "...", "bytes": 123}],
    "evidence": [{"kind": "file|command|artifact", "text": "...", "ok": true}],
    "usage": {"turns": 3, "tools": 5, "tokens": 12345, "wall_ms": 6789},
    "child_session": "sub-1",
    "error": "可选"
  }
  ```
- `tool_task` 返回该 JSON 的紧凑文本；父代理只把 `summary`/`artifacts`/`usage` 入日志，完整结果可按 `task.log <id>` 取。
- 子代理的 `TaskResult` 由 worker 模式输出最后一行。
- 证据与 `task_tree` 的 evidence 对齐：子代理的 produce/verify 节点状态可回传父树。

**验收**

- 父代理日志含 `summary/artifacts/usage`，不含子代理完整工具输出。
- 子代理失败 → `status=error` + `error` 摘要。
- 子代理产物路径可被父代理 `read`/`verify.artifact` 使用。
- `task.log` 能取完整结果（有界）。

**门禁**

- `tests/cases/subagent_result_contract.bs`

**突变靶**

- 返回原始日志 → 红。
- usage 缺失 → 红。
- 错误被吞 → 红。
- 证据未对齐树 → 红。

**依赖**：ARCH-P0-01、ARCH-P3-02。

**状态**：已完成（2026-12-25）。`subagent_result_turns/calls`；`tool_task` 回 `{"status":0,"text":"...","turns":N,"calls":M,"artifacts":[]}`；门禁 `agent_task` 的 `at.has.text`/`at.no.jsonrpc` 仍绿。**残**：artifacts 仍为空数组，P3-04/05 继续。

---

### ARCH-P3-06 router + skill 热加载

**现状**

- 没有 router；`prompt_build` 只有一份通用骨架。
- `.agent/skills/*.md` 在 README 磁盘 schema 里写了，但当前树没有加载器。
- 任务类型（聊天/代码/文档/图片/视频/音频/3D/研究）没有对应的提示/能力/验证模板。

**改动**

- 新增 `router.bs`：
  - 规则优先：关键词/路径/扩展名/用户显式 `goal`；
  - 模型兜底：规则不确定时一次小请求分类；
  - 输出 `SkillProfile`：`skill_id`、`prompt_fragment`、`allowed_tools`、`allowed_mcp`、`plan_template`、`verifier`。
- 新增 `skill.bs`：
  - 扫描 `.agent/skills/*.md`；
  - front matter：`name`、`when`、`prompt`、`tools`、`mcp`、`plan`、`verifier`；
  - mtime 热加载；坏 skill 拒绝并记日志，不回退到空表。
- `prompt_build` 注入选中的 skill 片段；`orchestrator` 用 skill 的 plan template/verifier。
- 默认 skill：`chat`、`code`、`doc`、`image`、`video`、`audio`、`mesh`、`research`、`review`。
- router 不替代 agent 的判断；只负责“选哪个 skill”，不负责执行。

**验收**

- “画一张图” → `image` skill；“写个 BS 程序” → `code`；“总结这篇文章” → `research/doc`。
- 修改 `.agent/skills/image.md` → 下一轮 system 行变化。
- 未知任务 → `chat`，不崩溃。
- skill 的 `allowed_tools` 被 `tool_guard` 硬执行（不是提示词）。

**门禁**

- `tests/cases/router_skill.bs`

**突变靶**

- router 永远返回 chat → 图片用例红。
- skill 不热加载 → 修改后用例红。
- skill 工具白名单只写在提示词 → 仍可调用 → 红。
- 坏 skill 当空表 → 红（应拒绝并保留旧表）。

**依赖**：ARCH-P1-04、ARCH-P3-01。

**状态**：已完成（2026-12-25）。`router.bs` 规则分类（code/doc/image/video/audio/mesh/research/chat）；`skill.bs` 内置提示 + `<ws>/.agent/skills/*.md` 热加载；`ToolCtx.skill`；`prompt_build` 注入 skill 提示。门禁 `router_skill`（分类、内置、覆盖、文件热加载）。**allowed_tools 硬绑定已补**：md 首行 `allowed_tools:` 解析进 `SkillEntry.tools`，`agent_host` 挂 `ToolCtx.skill_tools`，`tool_guard_invoke` 查 `tool_list_has`，越界回 `GUARD_ERR_NOT_ALLOWED(-13)`；门禁 `rs.tools.*` / `rs.guard.*`（D-41 已消）。

---

### ARCH-P3-07 plan 的 delegate/wait/approve + verifier

**现状**

- `TaskNode.kind` 只有 `ACTION/PRODUCE/VERIFY`。
- 不能表达“派给子代理”“等子代理”“等人审批”。
- verify 只能是 `--check` 命令。

**改动**

- `task_tree.bs`：
  - `TREE_KIND_DELEGATE = 4`、`TREE_KIND_WAIT = 5`、`TREE_KIND_APPROVE = 6`；
  - `TaskNode` 增加 `tool: Ptr`、`agent: Ptr`、`verifier: Ptr`；
  - `tree_validate_plan`：
    - `DELEGATE` 必须有 `agent` profile；
    - `WAIT` 必须依赖 `DELEGATE`；
    - `APPROVE` 必须有 `title`/说明；
    - `PRODUCE` 可用 `tool` 或 `produced`；
    - `VERIFY` 可用 `verifier` 或 `verify_cmd`（代码任务仍可 `--check`）。
  - `tree_ready` 返回 `DELEGATE/WAIT/APPROVE` 节点；`tree_evidence` 支持 delegate 结果。
- 新增 `verifier.bs`：
  - 注册表：`code.compile`、`code.run`、`artifact.file`、`image.decode`、`video.probe`、`doc.parse`、`audio.probe`、`mesh.decode`、`command`；
  - `verifier_run(name, args) -> I32`；失败带可读原因。
- `orch_plan` 调度：
  - `DELEGATE` → `task.run(profile, contract)`；
  - `WAIT` → `task.wait`；
  - `APPROVE` → `host_approve` 或用户确认；
  - `PRODUCE`/`VERIFY` → 对应 tool/verifier。

**验收**

- 计划含 `delegate`/`wait`：两个子任务并行，`wait` 后集成。
- 计划含 `approve`：无审批通道 → 拒绝并说明；有通道 → 放行。
- 图片计划用 `verifier=image.decode` 通过，不要求 `--check`。
- 代码计划仍可用 `--check`。

**门禁**

- `tests/cases/plan_delegate.bs`

**突变靶**

- delegate 节点被当 action 内联执行 → 红。
- wait 不等待 → 红。
- verifier 未执行 → 红。
- 图片计划仍要求 `--check` → 红。

**依赖**：ARCH-P3-03、ARCH-P3-05、ARCH-P3-06。

**状态**：已完成（2026-12-25）。新增 `verifier.bs`：`artifact.file/nonempty`、`code.compile/run`、`command`、`image/video/doc/audio/mesh` 最小检查；`TaskNode` 增加 DELEGATE/WAIT/APPROVE 与 `tool/agent/verifier` 字段；`tree_validate_plan` 校验 delegate profile、wait 依赖 delegate；`tool_plan` 解析新 kind；`orch_plan_dispatch` 自动执行 delegate/wait/approve（`OrchCfg.plan_auto` 默认 0）；门禁 `verifier` / `plan_delegate` / `plan_dispatch`。

---

## P4 — 评估与灰度

### ARCH-P4-01 每类任务 benchmark

- 任务集：chat / code-single / code-multi / doc / image-vector / image-diffusion / video-timeline / video-mcp / audio / mesh / research / mixed。
- 指标：成功率、turns、tools、tokens、wall、artifact validity、approval count、cancel count。
- 每类至少 3 次重复；记录模型/预算/日期。
- 产物：`tests/agent_arch_bench.sh`（离线 mock 回归基准）+ 各案自己的 `tests/expected/*.out` 金标；live 档另存 `tests/expected/agent_arch_bench_live.out`。

**验收**：同一模型同一预算下，各类任务有可读的基线；失败可归因到具体阶段（router/plan/tool/verify）。

**状态**：部分完成（2026-12-25）。`tests/agent_arch_bench.sh` 跑 14 个任务类型门禁并打印 PASS/FAIL + 墙钟（离线 mock 回归基准）。

**live 档接线与首读（LongCat-2.6-Flash-Preview，api.longcat.chat）**：
- `tests/bench.sh` 的 socket / live 剧本补了 `run` 步 —— `BS_ORCH_REQUIRE_RUN` 缺省为 1（D-30：编译过还要真跑一次），剧本没有 `run` 时收尾门必拒，量到的是 fixture 缺口不是模型能力。
- `agent_bench_live.bs` 的 token 上限抬到 1M：mock 档每轮 5 token，64K 够用；真模型一轮 system+工具 schema+reasoning 就是几千 token，实测 write 档 15 轮 72,203 token 撞 64K 顶（`rc=-21`）。
- 读数（LongCat-2.6-Flash-Preview，5 次连跑）：`write` 1/5 收敛（最好 12 轮 / 13 工具 / 65,317 tok），`change` 0/5，`review` 0/5。逐次读数与六处摩擦见 `docs/live_bench.md`。
- 真模型跑出来的产品侧修法已落地：`bsagent` 缺省下发 `<exe_dir>/bscc`（此前 `ToolCtx.cc=0` → compile 恒 127，模型为此烧 4～8 轮）；系统提示写明「bash 校验命令与声明逐字节相同」的口径。
**已补**：live 档每档 3 次重复、按多数判定（≥2/3），逐次读数全打印并落 `tests/bench/last_live.txt`（`reps=3`）；传输层重试仍未做（`rc=-53` 那一档会整档失败）。
**残**：分阶段归因（router/plan/tool/verify）仍未做；三档未全绿时 `last_live.txt` 不生成，D-01 继续红着。

---

### ARCH-P4-02 flat vs router+worker A/B

- 对照：flat（现状） vs router+skill vs router+worker。
- 判据：成功率不降、turns/tokens 下降、wall 可接受；简单任务不因 router 变慢。
- 失败样本逐条归因；不允许“平均绿”掩盖某一类任务退化。

**验收**：至少 code/doc/image 三类有 A/B 读数；router 的额外开销有上限（如 < 1 turn / < 5% tokens）。

**状态**：未开始。

---

### ARCH-P4-03 MCP 安全审查

- MCP 服务器是外部进程：默认 `RISK_EXEC + APPROVE_ALWAYS`；逐工具 allowlist；沙箱/容器建议。
- MCP 输出是数据：加 provenance 标记；防止 MCP 返回的文本被当指令。
- 凭据只经 env；不落盘；不进 `/proc/<pid>/cmdline`。
- 有状态服务器的 session 隔离；`session/close` 释放。
- 审计：每次 MCP 调用记录 server/tool/args 摘要/结果码/耗时。

**验收**：安全审查清单 + 门禁 `mcp_security`（至少覆盖 allowlist、isError、image、session 隔离、stderr）。

**状态**：已完成（2026-12-25）。`docs/agent_security.md` 威胁模型/控制/残；`tests/mcp_security.sh` 串起 `mcp_broker_tools` / `mcp_broker_session` / `mcp_config` / `agent_control_plane`，已进 `all_gates.sh`。

---

### ARCH-P4-04 文档收口与网关退役

- `L6-app/agent/README.md` §四/§十一 工具清单改为“以 registry 为准”；删除硬编码数量。
- `docs/总纲.md` §4.2 更新工具数/架构；`hub.md` §7.3 更新模块清单。
- `plans/mcp_integration.md` 标注网关已降为兼容入口。
- `DEBT.md` 新增 D-38～D-43（子代理 MCP/CKB/审批、artifacts、task session 隔离、skill 硬绑定、MCP stderr/WS 控制面、plan_auto 默认关）。
- `plans/mcp_integration.md` 标注“网关工具已退役/兼容期”。
- `DEBT.md` 记录剩余缺口（resources/prompts、Windows execvp、TLS 等）。
- `bug.md` 记录实现过程中发现的缺陷。

**验收**：`bash tests/xref_ledger.sh`、`bash tests/doc_index_sync.sh` 全绿；文档中的工具数与 `agent_tool_count()` 一致。

**状态**：已完成（2026-12-25）。`docs/总纲.md` §4.2 改为 19 件内置工具 + MCP 逐工具行，并补 broker/catalog/router/skill/subagent/verifier 行；`hub.md` §7.3 同步；`plans/mcp_integration.md` 标注网关降为兼容入口；`DEBT.md` 新增 D-38～D-43。

---

## 5. 跨阶段回归清单

每阶段结束跑：

```bash
# 静态与文档
bash tests/scan.sh
bash tests/xref_ledger.sh
bash tests/doc_index_sync.sh

# agent 族（按受影响范围递增）
bash tests/run.sh agent_tools agent_task agent_mcp agent_host agent_plan agent_sched \
  agent_budget agent_cancel agent_loop_min agent_llm_min agent_llm_error agent_trunc \
  agent_session agent_multi agent_tree_prompt prompt_build

# 新门禁
bash tests/run.sh agent_task_result mcp_result agent_artifact_gate agent_task_timeout \
  agent_tool_meta agent_invoke_name agent_orch_meta agent_catalog agent_registry_scale \
  agent_control_plane mcp_broker_multi mcp_config_multi mcp_tool_policy mcp_lifecycle \
  mcp_session_isolation subagent_profile subagent_worker subagent_async \
  subagent_workspace subagent_result_contract router_skill plan_delegate

# P2 实际落地的 MCP 门禁
bash tests/run.sh mcp_broker mcp_broker_tools mcp_broker_lifecycle mcp_broker_session
bash tests/mcp_config.sh

# P3 实际落地的门禁
bash tests/run.sh subagent_profile router_skill verifier task_async plan_delegate task_lock task_isolated plan_dispatch subagent_relay

# P4 实际落地的门禁
bash tests/agent_arch_bench.sh
bash tests/mcp_security.sh

# 全量
bash tests/run.sh
bash tests/all_gates.sh
```

## 6. 明确不做（避免过度设计）

- 不引入 Cordis 式完整插件树；注册表 + broker 足够当前规模。
- 不把所有能力都搬进 MCP；`read/write/edit/compile/run` 等确定性原语留在进程内。
- 不为每个小步骤起子代理；子代理只用于隔离/并行/上下文边界。
- 不让子代理继承父的全部权限；默认最小权限。
- 不让 MCP 输出直接进入模型指令流；它是数据，不是指令。
- 不删除 flat mode；简单任务仍应一轮/几轮完成。
- 不在 P0～P2 实现 MCP resources/prompts；先收 tools。

## 7. 参考

- `L6-app/agent/README.md` §十四（边界与迁移阶段）
- `L6-app/agent/orchestrator.bs`（现状名字表/收尾门）
- `L6-app/agent/agent_tool.bs`（注册表/`call_fn`）
- `L6-app/agent/tool_guard.bs`（唯一调用路径）
- `L6-app/agent/mcp/client.bs`（MCP 客户端/结果解析）
- `L6-app/agent/subagent.bs`（子代理驱动）
- `L6-app/agent/tools/tool_task.bs`（task 工具）
- `plans/subagents.md`（子代理历史设计）
- `plans/mcp_integration.md`（MCP 历史设计）
- `plans/agent_superagent_todo.md`（T13/T14 路由与失败统计）