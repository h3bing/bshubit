# Agent 能力边界实测报告（2026-12-25）

> 计划 `plans/agent_boundary_test.md`，TODO `plans/agent_boundary_todo.md`。
> 判据一律读行为：返回码 / 盘上字节 / 进程是否起来 / 日志是否落盘。
> 执行方式：逐案 `bash tests/run.sh <case>`（脚本门 `bash tests/<name>.sh`），不用全量定位。

## 一、Tool 层

| # | 用例 | 读数 | 结论 |
|---|---|---|---|
| T1 | read 区内文件 | `t2-read ok=1 bytes=31`，内容与盘上逐字节相同 | 过 |
| T2 | write/edit 命中数 | `t3-miss ok=0 code=-43`；`t4-all ok=1` 三处替换 | 过 |
| T3 | `..` 越界 / 绝对区外 | `-34` / `-35` | 过 |
| T4 | **区内软链 → 区外** | read `-35`、write `-35`、区外字节不变；区内软链 read `ok=1` | **本轮修**（见 §五） |
| T5 | expected/bootcompiler/gates 红线 | `-9`，盘上无新文件 | 过 |
| T6 | bash 重定向到红线 | `-9`，命令不执行 | 过 |
| T7 | 未注册 / 已停用 | `-1` / `-11` | 过 |
| T8 | APPROVE_ALWAYS 无通道 | `-12` | 过 |
| T9 | allow / deny / 按名放行 | allow 执行、deny `-12`、白名单执行 | 过 |
| T10 | 预算四类耗尽 | `-21` / `-22`（分格断言） | 过 |
| T11 | 超长输出 | `truncated=1`，16 字节上限生效 | 过 |
| T12 | bash 超时 / rc | 超时 124；`rc=3` 原样 | 过 |
| T13 | run 工具 | 退出码与 stdout 原样 | 过 |
| T14 | 注册表 200 件 + 前缀 | 不 FULL；`mcp.<server>` 可查 | 过 |
| T15 | doc/image/anim 产物 | 落盘 + artifact 非空 | 过 |

## 二、Subagent 层

| # | 用例 | 读数 | 结论 |
|---|---|---|---|
| S1 | 三跳协议 | 按 id 匹配、通知跳过 | 过（3 案） |
| S2/S3/S4 | profile 裁剪 + 启动参数 | read-only 无 write/edit/bash；code-worker 有写无 image；argv 带 `--agent-profile` | 过 |
| S5 | 同步结果契约 | `status/text/turns/calls/artifacts`；text 是答案不是原始帧 | 过 |
| S6 | 失败 / 超时 | 失败透传；超时杀进程并回失败 | 过 |
| S7 | 异步四动作 | run 立即 id；collect running；wait 拿 42；cancel 杀 | 过 |
| S8 | 会话隔离 | B 会话 cancel/wait 查不到 A 的 task | 过 |
| S9 | shared 锁 | 第二次拿不到；释放后可再拿 | 过 |
| S10 | isolated | 副本存在 → 合并回父区 → 父文件保留 | 过 |
| S11 | 反向审批 | allow/deny 各问 1 次；policy0 问 0 次直接拒 | 过 |
| S12 | MCP 传递 | 白名单 1 个/2 个/空（空 = 一个都不给） | 过 |
| S13 | CKB 传递 | 父索引存在 → `--ckb-index` | 过 |
| S14 | plan 调度 | delegate/wait/approve 真执行；plan_auto 宿主/cfg 开关 | 过 |
| S15 | 真模型调 task | 未测（需 live 题面） | ~ |

## 三、MCP 层

| # | 用例 | 读数 | 结论 |
|---|---|---|---|
| M1/M2 | 逐工具注册 + allowlist | `mcp.<server>.<tool>` 行；未放行拒、放行成功 | 过 |
| M3/M4/M5 | isError / image / structured | 失败映射、落盘 artifact、嵌套参数原样 | 过 |
| M6 | 超时 + 重启 | 超时回失败、健康位清零、下次重启成功 | 过 |
| M7 | session 隔离 | s1/s2 各自从 1 计数 | 过 |
| M8 | 多服务器 | 两个服务器都起都登记（`count=2 tools=8`） | 过 |
| M9 | per-server stderr | `<dir>/srv.log` 有 `mock_mcp_server: ready` | 过 |
| M10/M11 | 网关与协议 | list/call、未知服务器、initialize/tools-list/call 逐字节 | 过 |
| M12 | 安全基线汇总 | 4 个子门全绿 | 过 |
| M13 | 真服务器 | 未测（需外部二进制） | ~ |

## 四、被引用模块

| # | 模块 | 读数 | 结论 |
|---|---|---|---|
| R1/R2 | http / https | `OK (10/10)`、`OK (13/13)`（自带契约，非 RESULT 行） | 过 |
| R3 | 线层/鉴权/失败帧 | `agent_wire`、`agent_reason_frame.sh` 绿 | 过 |
| R4 | session | 落盘确定性、裁剪、重开 | 过 |
| R5 | msg_log | tool_calls 逐字节回填 | 过 |
| R6 | CKB | 有索引可用；缺索引时 api_lookup 如实报不可用 | 过 |
| R7 | skill | 内置/热加载/白名单硬执行 | 过 |
| R8 | prompt | 无计划不注入；有计划才出任务树 | 过 |
| R9 | registry | 容量/前缀 | 过 |
| R10 | verifier | artifact/code/command/媒体 | 过 |
| R11 | task_tree | 14 组断言（**本轮修了 2 处陈旧期望**） | 过 |
| R12 | 控制面 | stdio cancel/approval 端到端 | 过 |
| R13 | 宿主/多会话 | 派发、超时即拒、ui/show 下行 | 过 |
| R14 | 收尾门 | 写过没编译不放行；纯文本放行 | 过 |
| R15 | 取消/预算 | 取消级联、预算收尾可读 | 过 |
| R16 | UI | page/show/event/stream/四动词 | 过 |

## 五、本轮在边界测试中发现并修掉的问题

1. **`read` 能顺着区内软链读走区外文件**（真洞）
   `tool_guard` 的 realpath 判定原本只对**非 READ** 做。实测：区内 `out_link -> /tmp/.../secret.txt`，
   `read out_link` 回 `ok=1` + 原文。修：所有风险级都过 `tool_path_real_ok`；`NOPARENT` 的
   「write 不建父目录」话术按风险级分叉。新增门禁 `tool_symlink`（5 判线）。
2. **`task_tree` 门禁本身是红的（陈旧期望）**
   `t0.node_size` 仍写 72（P3-07 加字段后是 96）、`t5.again_reason` 仍写旧文案。
   两处都是「加了字段/改了文案没同步案」，不是实现回归。已同步并更新金标。
3. **`bench_live_owed.sh` 缺 `RESULT: PASS` 行**（进 `all_gates` 后会被判「没有 RESULT 行」）。已补。
4. **`agent_ui_stream.bs` 的 `artifacts: 0 as Ptr`**（字段是 `I32`）：`bshost` 放过、`bscc` 报类型不匹配，
   被 `sema_cross` 抓到。已改 `artifacts: 0`。

## 六、汇总读数

- Tool 15 项：15 过（含 1 项本轮修的洞）
- Subagent 15 项：14 过 + 1 待真模型（S15）
- MCP 13 项：12 过 + 1 待真服务器（M13）
- 模块 17 项：16 过 + 1 不在范围内（LSP）
- 真模型三档：`write 3/3`、`change 2/3`、`review 3/3`（`tests/bench/last_live.txt`）
- `bench.sh`（mock + socket）：三档全收敛，`P=56 F=0`
- `scan.sh`：`files=361 clean=361 total_errors=0`
- 全量（本轮唯一一次，见上一节报告）：`52/53` 绿，唯一红为 `gui_real_click_gate.sh`（Linux 无真窗口，D-37）

## 七、不在本轮承诺的边界（写明，避免误读）

- `bash` 不是沙箱：能读区外文件、能起任意进程；只挡「直接的越界重定向写」。
- MCP 服务器是任意外部进程：本层不做沙箱，凭据只进请求头、不落盘。
- 真模型成功率是概率量：单次读数不算结论，按「每档 3 次多数」判。
- `gui_real_click_gate.sh` 在 Linux 上诚实红（Windows 臂已实测 PASS）。
