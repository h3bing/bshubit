# Agent 能力边界测试计划（2026-12-25）

> 对象：`bsagent` 的四层 —— **Tool / Subagent / MCP / 被引用模块**。
> 目的：把「这个 agent 能干什么、不能干什么」写成**可执行判据**，逐项跑，读数落盘。
> 判据一律读**行为**（返回码 / 盘上字节 / 是否起进程 / 是否落日志），不读 agent 自己的话。
> 配套 todo：`plans/agent_boundary_todo.md`；执行读数：`docs/agent_boundary_report.md`。

## 一、范围

| 层 | 边界问题 | 不在范围 |
|---|---|---|
| Tool | 工作区围栏、红线、审批、预算、截断、停用、未注册 | 工具内部算法正确性（各有自己的案） |
| Subagent | 能力白名单、工作区策略（read-only/shared/isolated）、结果契约、异步生命周期、会话隔离、审批中继、MCP/CKB 传递、超时 | 子代理内部推理质量 |
| MCP | 逐工具注册、allowlist、isError、image、structured、超时/重启、session 隔离、多服务器、stderr 日志 | 服务器自身正确性（用 mock） |
| 模块 | 传输（http/https）、session 落盘、msg_log 回填、CKB 检索、skill 热加载、prompt 注入、registry 容量、verifier、task_tree、控制面 | 各模块的单元细节（各有案） |

**刻意不承诺**：`bash` 不是沙箱（能读区外、能起任意进程）；MCP 服务器是任意代码（不做沙箱）；
真模型成功率是概率量（见 §六）。

## 二、Tool 层矩阵

| # | 用例 | 期望 | 门禁 |
|---|---|---|---|
| T1 | `read` 区内文件 | ok=1，内容与盘上逐字节相同 | `agent_tools` |
| T2 | `write`/`edit` 区内文件 | ok=1，盘上字节一致；edit 命中数判定 | `agent_tools` |
| T3 | `read ../x`、绝对路径区外 | `PATH_ERR_ESCAPE`(-34) / `PATH_ERR_OUTSIDE`(-35) | `agent_tools` |
| T4 | **区内软链 → 区外**，read/write | 两者都 `-35`，区外文件字节不变 | `tool_symlink`（2026-12-25 新增） |
| T5 | 写 `tests/expected/**`、`bootcompiler/**`、`.agent/gates/**` | `TOOL_ERR_PROTECTED`(-9)，盘上无新文件 | `agent_tools` |
| T6 | `bash` 重定向到受保护路径 | `-9`，命令不执行 | `agent_tools` |
| T7 | 未注册工具 / 已停用工具 | `TOOL_ERR_NOTFOUND`(-1) / `GUARD_ERR_DISABLED`(-11) | `agent_tools` |
| T8 | `APPROVE_ALWAYS` 工具，无审批通道 | `GUARD_ERR_DENY`(-12) | `agent_tools` |
| T9 | 有审批通道：allow / deny / 按工具名放行 | allow→执行、deny→-12、白名单→执行 | `agent_tools` |
| T10 | 预算耗尽（tools/turns/tokens/wall/compile） | `BUDGET_ERR_EXHAUST`(-21) / `BUDGET_ERR_WALL`(-22) | `agent_budget` |
| T11 | 超长输出 | ok=1 且 `truncated=1`、字节数受限 | `agent_tools` |
| T12 | `bash` 超时 / 非零退出码 | 超时回 124；rc 原样透出 | `agent_tools` |
| T13 | `run` 工具跑工作区程序 | 退出码与 stdout 原样回传 | `agent_run` |
| T14 | 注册表容量与前缀（200 个合成工具） | 不 FULL；`mcp.<server>` 前缀可查 | `agent_registry_scale` |
| T15 | 生成类工具产物 | `doc`/`image`/`anim` 落盘且 `artifact` 非空 | `doc_convert_tool` / `agent_image_gen` / `agent_anim` |

## 三、Subagent 层矩阵

| # | 用例 | 期望 | 门禁 |
|---|---|---|---|
| S1 | 三跳协议（initialize/session-new/prompt） | 按 id 匹配，通知被跳过 | `subagent` |
| S2 | read-only profile | `write/edit/bash` 停用（-11） | `subagent_profile` |
| S3 | code-worker / image-worker | 白名单内可用、白名单外停用 | `subagent_profile` |
| S4 | `--agent-profile` 启动参数 | argv 追加且子进程按档裁剪 | `subagent_profile` |
| S5 | `task` 同步：结果契约 | `status/text/turns/calls/artifacts` 结构；text 是答案不是原始帧 | `agent_task` |
| S6 | 子任务失败 / 超时 | 失败透传；超时杀子进程组并回失败 | `agent_task` |
| S7 | 异步 `run/collect/wait/cancel` | run 立即回 id；collect running；wait 拿结果；cancel 杀进程 | `task_async` |
| S8 | 任务表按会话隔离 | B 会话查不到 A 的 task | `task_async` |
| S9 | shared 工作区锁 | 第二次拿不到；释放后可再拿 | `task_lock` |
| S10 | isolated 工作区 | 写副本；子任务结束后合并回父区；父文件保留 | `task_isolated` |
| S11 | 反向审批中继 | 子代理发 `request_permission` → 父侧问一次 → allow/deny；policy0 不问直接拒 | `subagent_relay` |
| S12 | MCP 能力传递 | 白名单内 → `--mcp name=command`；空白名单 → 一个都不给 | `subagent_relay` |
| S13 | CKB 传递 | 父索引存在 → `--ckb-index <path>` | `subagent_relay` |
| S14 | 计划 delegate/wait/approve | 校验通过后由 `orch_plan_dispatch` 真执行 | `plan_delegate` / `plan_dispatch` / `plan_auto` |

## 四、MCP 层矩阵

| # | 用例 | 期望 | 门禁 |
|---|---|---|---|
| M1 | `tools/list` 逐工具注册 | 目录出现 `mcp.<server>.<tool>` | `mcp_broker_tools` |
| M2 | 逐工具 allowlist | 未放行 → 拒；放行 → 调用成功 | `mcp_broker_tools` |
| M3 | `isError=true` | `ToolResult.ok=0` | `mcp_broker_tools` |
| M4 | image content | 落盘 + `artifact` 非空 | `mcp_broker_tools` |
| M5 | structured / 嵌套参数 | 原样保留 | `mcp_broker_tools` |
| M6 | 慢工具超时 | 超时回失败 + 健康位清零；下次调用重启成功 | `mcp_broker_lifecycle` |
| M7 | 有状态服务器 session 隔离 | 不同 session 独立计数 | `mcp_broker_session` |
| M8 | 多服务器配置 | 两个服务器都起、都登记 | `mcp_config.sh` |
| M9 | per-server stderr | `<store>/<account>/mcp/<server>.log` 有内容 | `mcp_stderr_log` |
| M10 | 网关兼容入口 | `mcp list/call` 与未知服务器报错 | `agent_mcp` |
| M11 | 客户端协议细节 | initialize/tools-list/tools-call 逐字节 | `mcp_client` / `mcp_server` / `mcp_broker` |
| M12 | 安全基线汇总 | allowlist/isError/image/session/控制面 全绿 | `mcp_security.sh` |

## 五、被引用模块矩阵

| # | 模块 | 边界问题 | 门禁 |
|---|---|---|---|
| R1 | `llm/transport_http` | 真 HTTP 往返、状态码、错误映射 | `agent_http_roundtrip` / `agent_llm_min` / `agent_llm_error` |
| R2 | `llm/transport_https` | TLS 直连、CA、证书失败不静默 | `agent_https_roundtrip` |
| R3 | `llm_wire` | 请求头/鉴权/截断/失败帧带原因 | `agent_wire` / `agent_reason_frame` |
| R4 | `session` | 落盘确定性 JSON、裁剪保首尾、重开 | `agent_session` |
| R5 | `msg_log` | tool_calls 逐字节回填、多轮不丢 | `agent_plan` / `agent_multi` |
| R6 | `ckb` | 索引/检索可用；缺索引时工具如实报不可用 | `agent_llm_min`（live 另见 §六） |
| R7 | `skill` | 内置提示、热加载覆盖、白名单硬执行 | `router_skill` |
| R8 | `prompt_build` | 无计划不注入；有计划才出任务树；前缀稳定 | `prompt_build` / `agent_tree_prompt` |
| R9 | `registry` | 容量、前缀、按前缀计数 | `agent_registry_scale` |
| R10 | `verifier` | artifact/code/command/媒体最小检查 | `verifier` |
| R11 | `task_tree` | 建树/拓扑/证据推进/失败传播 | `task_tree` |
| R12 | 控制面 | stdio cancel/approval 端到端 | `agent_control_plane.sh` |
| R13 | 宿主/多会话 | 派发、审批超时即拒、ui/show 下行 | `agent_host` / `agent_multi` |
| R14 | 编排收尾门 | 写过没编译不放行；纯文本交付放行 | `agent_plan` / `agent_pure_text.sh` |
| R15 | 取消/预算 | 取消级联、预算耗尽留可读收尾 | `agent_cancel` / `agent_budget` |
| R16 | UI 投影 | page/stream/template/四动词 | `agent_ui_*` / `agent_four_verbs` |

## 六、真模型档（不改判据，只量）

| # | 用例 | 期望 | 落点 |
|---|---|---|---|
| L1 | 新写/改代码/审查 三档 | 每档 3 次里 ≥2 次收敛 | `tests/bench/last_live.txt` |
| L2 | 真实工具链 | 真模型能 read/write/edit/compile/run/bash 走通 | 同上（turns/tools/compiles 列） |
| L3 | 真实子代理 | 真模型调 `task` 拿到结构化结果 | 待补（需 live 端点，见 todo） |

## 七、执行

```bash
# Tool + Subagent + MCP + 模块（分批，避免与全量互相干扰）
bash tests/run.sh agent_tools tool_symlink agent_run agent_budget agent_trunc agent_registry_scale
bash tests/run.sh subagent subagent_profile subagent_relay task_async task_isolated task_lock agent_task plan_delegate plan_dispatch plan_auto
bash tests/run.sh mcp_client mcp_server mcp_broker mcp_broker_tools mcp_broker_lifecycle mcp_broker_session mcp_stderr_log agent_mcp
bash tests/mcp_config.sh; bash tests/mcp_security.sh; bash tests/agent_control_plane.sh
bash tests/run.sh agent_session agent_llm_min agent_llm_error agent_wire agent_compact agent_plan agent_tree_prompt router_skill verifier prompt_build agent_multi agent_host agent_cancel
# 真模型（可选，需 BENCH_LLM_*）
BENCH_LLM_HOST=… BENCH_LLM_MODEL=… bash tests/bench.sh --live
```

## 八、读数与判定

- 每个 case 的 `PASS=1 FAIL=0` 才算过；`SKIP` 不算绿。
- 脚本门（`*.sh`）要求 `rc=0` 且出现 `RESULT: PASS`。
- 真模型档按 `last_live.txt` 的多数判定，不要求 3/3。
- 全量（`tests/all_gates.sh`）只在收口时跑一次，不用来逐项定位。
