# Agent 能力边界测试 TODO（2026-12-25）

> 计划：`plans/agent_boundary_test.md`；读数：`docs/agent_boundary_report.md`。
> 状态口径：`[x]` 跑过且绿 · `[!]` 跑过但红（写明原因）· `[~]` 需要外部条件（真端点/真窗口）· `[ ]` 未跑。

## 一、Tool 层

- [x] T1 只读工具正例 —— `agent_tools`
- [x] T2 写/改工具正例与命中数 —— `agent_tools`
- [x] T3 路径越界（`..`、绝对路径）—— `agent_tools`
- [x] T4 区内软链指向区外的读/写 —— `tool_symlink`（**本轮新增**：修了 read 漏过 realpath 的洞）
- [x] T5 受保护路径红线（expected/bootcompiler/gates）—— `agent_tools`
- [x] T6 bash 重定向到受保护路径 —— `agent_tools`
- [x] T7 未注册 / 已停用工具 —— `agent_tools`
- [x] T8 无审批通道即拒 —— `agent_tools`
- [x] T9 审批 allow/deny/按名放行 —— `agent_tools`
- [x] T10 预算耗尽（turns/tokens/wall/compile）—— `agent_budget`
- [x] T11 超长输出截断 —— `agent_tools`
- [x] T12 bash 超时与非零退出码 —— `agent_tools`
- [x] T13 `run` 工具端到端 —— `agent_run`
- [x] T14 注册表容量与前缀 —— `agent_registry_scale`
- [x] T15 生成类工具产物 —— `doc_convert_tool` / `agent_image_gen` / `agent_anim`

## 二、Subagent 层

- [x] S1 三跳协议与按 id 匹配 —— `subagent`
- [x] S2 read-only 裁剪 —— `subagent_profile`
- [x] S3 code-worker / image-worker 白名单 —— `subagent_profile`
- [x] S4 `--agent-profile` 启动参数 —— `subagent_profile`
- [x] S5 同步结果契约（含 artifacts）—— `agent_task`
- [x] S6 失败与超时 —— `agent_task`
- [x] S7 异步 run/collect/wait/cancel —— `task_async`
- [x] S8 任务表按会话隔离 —— `task_async`
- [x] S9 shared 工作区锁 —— `task_lock`
- [x] S10 isolated 副本与合并 —— `task_isolated`
- [x] S11 反向审批中继（allow/deny/policy0）—— `subagent_relay`
- [x] S12 MCP 能力传递（空白名单 = 一个都不给）—— `subagent_relay`
- [x] S13 CKB 传递（`--ckb-index`）—— `subagent_relay`
- [x] S14 plan delegate/wait/approve 调度 —— `plan_delegate` / `plan_dispatch` / `plan_auto`
- [~] S15 真模型调 `task` 拿结构化结果 —— 需 live 端点；`task` 路径已有 mock 全绿，真模型档待补（见 §六 L3）

## 三、MCP 层

- [x] M1 逐工具注册 `mcp.<server>.<tool>` —— `mcp_broker_tools`
- [x] M2 逐工具 allowlist —— `mcp_broker_tools`
- [x] M3 isError → 失败 —— `mcp_broker_tools`
- [x] M4 image content → 落盘 + artifact —— `mcp_broker_tools`
- [x] M5 structured / 嵌套参数 —— `mcp_broker_tools`
- [x] M6 超时 / 健康位 / 重启 —— `mcp_broker_lifecycle`
- [x] M7 有状态服务器 session 隔离 —— `mcp_broker_session`
- [x] M8 多服务器配置 —— `mcp_config.sh`
- [x] M9 per-server stderr 日志 —— `mcp_stderr_log`
- [x] M10 网关兼容入口 —— `agent_mcp`
- [x] M11 客户端协议细节 —— `mcp_client` / `mcp_server` / `mcp_broker`
- [x] M12 安全基线汇总 —— `mcp_security.sh`
- [~] M13 真 MCP 服务器（Sculta/imagemcp 等）端到端 —— 需外部二进制与凭据，本轮只做 mock；真模型 3D 档在 2026-12-17 报告里过（`part.glb` 152 顶点）

## 四、被引用模块

- [x] R1 http 传输 —— `agent_http_roundtrip` / `agent_llm_min` / `agent_llm_error`
- [x] R2 https 传输 —— `agent_https_roundtrip`
- [x] R3 线层/鉴权/失败帧带原因 —— `agent_wire` / `agent_reason_frame`
- [x] R4 session 落盘/裁剪/重开 —— `agent_session`
- [x] R5 msg_log tool_calls 回填 —— `agent_plan` / `agent_multi`
- [x] R6 CKB 索引与缺索引行为 —— `agent_llm_min`（live 档带 CKB 已量）
- [x] R7 skill 热加载与白名单硬执行 —— `router_skill`
- [x] R8 prompt 注入边界 —— `prompt_build` / `agent_tree_prompt`
- [x] R9 registry 容量/前缀 —— `agent_registry_scale`
- [x] R10 verifier —— `verifier`
- [x] R11 task_tree —— `task_tree`
- [x] R12 控制面 cancel/approval —— `agent_control_plane.sh`
- [x] R13 宿主/多会话/审批超时即拒 —— `agent_host` / `agent_multi`
- [x] R14 收尾门（写过没编译不放行 / 纯文本放行）—— `agent_plan` / `agent_pure_text.sh`
- [x] R15 取消级联与预算收尾 —— `agent_cancel` / `agent_budget`
- [x] R16 UI 投影 —— `agent_ui_page_roundtrip` / `agent_ui_show` / `agent_ui_event` / `agent_four_verbs`
- [~] R17 LSP/编译器侧模块（bslsp）—— 不在 agent 能力边界内，由 `bslsp_features` 与编译器族门禁覆盖

## 五、真模型档

- [x] L1 三档收敛（write 3/3、change 2/3、review 3/3）—— `tests/bench/last_live.txt`
- [x] L2 真实工具链（read/write/edit/compile/run/bash）—— 同上（turns/tools/compiles 列）
- [~] L3 真模型调子代理拿结构化结果 —— 需把 live 档加一条 `task` 题面（端点已可用，见 plans/agent_arch_todo P4-02）

## 六、本轮新发现（已修）

| 发现 | 影响 | 修法 | 门禁 |
|---|---|---|---|
| `read` 可顺着区内软链读走区外文件（`tool_path_real_ok` 只对非 READ 做） | 工作区围栏对读失效 | `tool_guard` 对**所有**风险级都过 realpath；`NOPARENT` 的写专属话术按风险级分叉 | `tool_symlink` |
| 全量抓出 `tests/cases/agent_ui_stream.bs` 里 `artifacts: 0 as Ptr`（字段是 `I32`） | `bscc` 与 `bshost` 判定不一致（sema_cross 红） | 改 `artifacts: 0` | `sema_cross` |
| live 档没有系统提示 | 真模型 review 档 0/3 | 改走 `prompt_build` | `bench.sh --live` |
| plan 行少一个尾部空字段被整行拒 | 真模型 change/review 档卡住 | 容忍 4 段（tail 空） | `plan_delegate` / live |

## 七、收口判据

1. 上表所有 `[x]` 项对应 case 单跑 `PASS=1 FAIL=0`（脚本门 `RESULT: PASS`）。
2. `tests/bench.sh` 的 mock / socket 两档三档全收敛。
3. `tests/bench_live_owed.sh` 绿（`last_live.txt` 在且三档多数收敛）。
4. `tests/scan.sh` 361/361、`xref_ledger` / `doc_index_sync` / `debt_ledger` 全绿。
5. 全量 `tests/all_gates.sh` 只跑一次，唯一已知红为 `gui_real_click_gate.sh`（Linux 无真窗口，D-37）。
