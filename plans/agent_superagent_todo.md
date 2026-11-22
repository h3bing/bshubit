# Agent Super-agent 改进 Todo

参照 DeepSeek Super-agent（Router–Worker、长驻调度、隔离上下文、事件驱动、韧性恢复、评测闭环）与 bshubit 现状/实测问题，逐项完善。

## P0 - 可靠性与错误可观测性（优先）
- [x] **T1 LLM 传输瞬时失败重试/退避**：`llm_provider.llm_chat` 对可重试错误（连接失败 `LLM_ERR_OPEN`、部分收发/超时/5xx 等 `LLM_ERR_EXCHANGE` 瞬时形态）做有限次数重试+退避，避免 503/抖动直接终止整轮。
  - 已在 `L6-app/agent/llm/llm_provider.bs` 增加最多 3 次尝试；`LLM_ERR_OPEN` 退避 300/900ms；`LLM_ERR_EXCHANGE` 且诊断命中 429/5xx/超时/连接中断等瞬时形态时退避 500/1500ms；非瞬时错误不重试。
- [x] **T2 错误诊断透传**：`agent_host` 在 `session/prompt` 失败时尽可能携带可读诊断（不只 `-53/method failed`），便于定位是限流/超时/断连/协议问题。
  - `L6-app/agent/agent_host.bs` 的 `session/prompt` 失败路径改为返回可读 `error.message` 与 `data.message`，并附带 `code/turns/calls/budget_spent`；`L6-app/agent/orchestrator.bs` 保存/传播轮末可读诊断。
  - 已同步更新受影响门禁：`tests/cases/agent_host.bs`、`tests/expected/agent_host.out`。
- [x] **T3 预算/超时可操作提示**：对 token/轮次耗尽与截断/空响应场景，确保收尾信息明确给出处置建议（已部分具备，补齐遗漏路径）。
  - `orchestrator` 为预算耗尽、无可用回答（含截断/空响应/LLM 断连）、收尾门未通过、取消及部分内部错误补充/保存可操作诊断，供宿主透传；`session/prompt` 错误响应携带遥测字段辅助定位。

## P1 - 目标控制与探索收敛
- [x] **T4 goal 语义与非代码任务友好**：完善 `goal` 处理（read/edit 语义、默认策略提示），避免纯文本/分析任务被改动收尾门误驱动。
  - `agent_host` 已支持 `goal=read`；`prompt_build` 注入按目标区分提示（只读/分析 vs 改动/实现）；骨架提示明确“改动类需编译验证，只读类交付结论与依据”，降低对非代码任务的误导。
- [x] **T5 探索节流与防重复**：编排/提示层约束低产出重复探索（重复读/搜、无进展循环），降低 token 爆炸与 `-21` 风险。
  - `prompt_build` 骨架（SKEL_3/7/8/9）与目标提示强化“避免重复读取/搜索、先定位后修改后验证、信息足够时收敛”。
  - `orchestrator` 增加同批次与跨轮重复工具调用检测（`read/bash/api_lookup/api_detail` 等读查类，按工具名+关键参数跟踪 streak），第 3 次起在工具结果追加告警并首次注入用户级收敛提醒。
  - `orchestrator` 增加“连续无实质进展轮次”跟踪：成功 `write/edit/compile`、任务树证据推进/`plan_left` 下降、计划通过等计为进展；`GOAL_READ` 下成功工具执行、`GOAL_EDIT` 下成功 `grep`/验证类 `bash` 计为进展；首次提醒阈值 2（`stalled` 仍为 `>=3`，宿主另暴露 `soft_stalled >=2`）。
  - 被取消的一轮是作废轮：不累计无进展、不推收敛提醒（与收尾门“作废轮次不推提醒”同口径），避免下一轮开头多读一句没人说的话。
- [x] **T6 任务阶段化执行**：引导“先定位后执行后验证”的阶段纪律，限制侦察预算并要求阶段性结论。
  - 系统提示固定“先定位后修改后验证”与改动后 compile/验证纪律；`orchestrator` 在轮次预算剩余 3 回合（且 `max_turns>4`）时注入一次收敛提醒，收尾门对“只叙述不落地”最多提醒两次后判负。
  - 计划证据与 `plan_left` 变化纳入轮内进展判定，阶段推进不再只靠模型自述。

## P2 - 工具与环境摩擦
- [x] **T7 compile/import 体验**：`tool_compile`/提示词增强 import 与路径诊断提示，减少因工作区/导入根不清导致的反复试错。
  - `L6-app/agent/tools/tool_compile.bs` 在诊断疑似 import/路径问题时追加可操作提示；`prompt_build` 强调围绕工作区核对路径/模块前缀与先查后写。
- [x] **T8 只读参考可达性**：在围栏约束下改善对仓库示例/签名信息的可获取性（优先通过 CKB/提示/工具说明，避免破坏安全边界）。
  - 提示词强化 `api_lookup/api_detail` 与定向检索优先；`prompt_build` 在索引/L2 预取缺失时给出可操作回退说明（以 `api_lookup/compile/read` 校正）；CKB/围栏机制未放宽。
  - 骨架 SKEL_9 明确高频参考坑位（view 字段不能用数组、import 前缀、截断再读），减少盲猜签名/路径。
- [x] **T9 工具输出压缩**：对大体量工具结果做摘要/截断策略优化，保留关键信息并提示按需再读。
  - 现有 `out_cap` 截断与 `truncated` 标记保留；`orchestrator.orch_note` 对超长正文（>6KB）在**入日志前**压成“头 4.2KB + 省略字节数 + 尾 1.5KB”，UTF-8 边界安全，并写明“缩小范围/分段读取/针对性检索”；`ToolResult` 本体不变。
  - 被截断的结果仍额外追加按需再读提示；两条路径都不改变工具契约。

## P3 - 上下文与记忆闭环
- [x] **T10 历史与上下文管理**：在保留 tool-call 配对正确性的前提下加强历史压缩/摘要与关键信息保留。
  - `session_trim_blocks` 只从 user 行切、切到下一条 user 行为止，整轮丢弃，保证 assistant/tool 配对完整；裁剪后置 `trimmed` 标记，落盘守卫与宿主响应（`trimmed` 字段）可观测。
  - `agent_host` 在 `MSG_LOG_MAX` 之前按 3/4 上限预裁，避免链满后新用户消息进不来；`prompt_build` 具备预算与 dropped 提示。
- [x] **T11 记忆与画像沉淀**：将高频失败修复套路（import、BS 语法/ABI 约束等）更稳定地注入提示/记忆。
  - `prompt_build` 注入 bug/fact/pref 记忆段；`agent_host` 通过 `mem_wire_note_user` 记录用户偏好；`tool_compile` 失败时按 `bug:E...` 查询 `mem_fix_of` 并回灌记下的修法。
  - 骨架 SKEL_9 固定注入高频坑位（view 数组字段 E0004、import 前缀、截断再读），不依赖记忆库是否命中。

## P4 - 架构演进（增量）
- [x] **T12 任务对象化与可恢复性**：增强任务状态持久化/恢复与看门狗式卡住检测。
  - `session` 持久化消息/轮次/状态/取消位，`session_trim_blocks` 保证裁剪后仍可安全回放；`task_tree` 提供计划与证据推进，`orch_run` 轮末保留计划快照（`plan_passed/plan_left/plan_rejects/plan_degraded`）。
  - `orchestrator` 提供重复探查与连续无进展的软停滞检测；`agent_host` 成功/失败响应均暴露 `turns_no_progress/stalled/soft_stalled` 与计划归因字段，并保留 `host_*` 读取口。任务树按轮管理（轮末回收，避免把过期计划当完成凭证）；跨进程断点续跑需要常驻守护进程，不在本清单的交付边界内。
- [x] **T13 只读并行子任务/Router 雏形**：在安全前提下探索并行只读探查与分诊调度。
  - `orchestrator.orch_route_readonly` 用白名单分类（仅 `read/grep` 为只读；`bash/write/edit/compile/plan` 一律非只读，宁可错漏不可误判）。
  - `orch_route_scan(cfg,calls)` 按“连续只读批 + 变更调用”计数并累计到 `OrchCfg.route_reads/route_writes/route_batches`；读取口 `orch_route_stats(cfg,out)`（out ≥12 字节）。执行仍按序等结果（无线程原语），路由计数为将来并行调度留入口。
  - `prompt_build` SKEL_8 明确“只读可成批发出、变更类等只读结果回来再落”，把路由纪律前置到提示层。
  - 门禁：`tests/cases/t13_router.bs`（分类红线/批组计数/累计/空值守卫 + T9 压缩）。
- [x] **T14 评测与追踪**：补充执行指标与失败归因记录，支撑策略迭代。
  - `OrchCfg.fail_kinds`（6 档：TRUNC/EMPTY/LLM/GATE/CANCEL/TOOL，Tier-2 堆块）由 `orch_fail_add` 单点累计，读取口 `orch_fail_stats(cfg,out)`（out ≥24 字节）与 `orch_fail_total(cfg)`；落点覆盖 `orch_ask`（LLM/TRUNC/EMPTY）、`orch_do_calls`（TOOL）、`orch_loop`（CANCEL）、`orch_closing_gate`（GATE）。
  - 累计失败 ≥2 时 `orch_fail_hint` 注入一次“换词/换目录/换文件”提示（`fail_hinted` 门制），不改统计本体；`orch_cfg_new/free` 管理堆块生命周期。
  - 路由计数与失败统计一起构成执行追踪面；`agent_host` 继续暴露 turns/calls/budget_spent/stalled/plan_* 遥测。
  - 门禁：`tests/cases/t14_fail_stats.bs`（六档累计/读取口/注入门制/默认结构）。

## 进度记录
- 2026-11-20: 完成 T5/T6/T8/T9/T10/T11/T12/T13/T14 收口。`orchestrator` 新增 T13 路由计数（`route_reads/route_writes/route_batches` + `orch_route_stats`）与 T9 超长工具结果头尾压缩（`orch_compact_body`，UTF-8 边界安全）；作废轮（CANCEL）不再累计无进展/推提醒。`prompt_build` 新增 SKEL_8（只读成批/变更等结果）与 SKEL_9（view 数组字段/import 前缀/截断再读），骨架下限 1516→1947。
  - 新增门禁：`tests/cases/t13_router.bs`、`tests/cases/t14_fail_stats.bs`；同步金标 `tests/expected/t13_router.out`、`tests/expected/t14_fail_stats.out`。
  - 修复既有回归：`agent_cancel`（取消轮多出的无进展提醒）、`agent_budget`（遥测字段插入后 `status`/`budget_spent` 不再相邻）、`agent_loop_min`/`agent_host` 金标（T5/T14 提醒与骨架长度变化）。
  - 验证通过：`./bin/bscc L6-app/agent/orchestrator.bs --check --quiet`、`./bin/bscc L6-app/agent/prompt_build.bs --check --quiet`；`bash tests/run.sh` 逐案：agent_host agent_llm_error agent_trunc agent_plan agent_cancel agent_sched agent_budget agent_session agent_llm_min agent_loop_min agent_wire agent_rpc agent_tools agent_mem_hint agent_multi agent_four_verbs agent_tree_prompt agent_ui_event agent_ui_show agent_ui_stream agent_ui_tpl prompt_build t13_router t14_fail_stats（全部 PASS=1）。
- 2026-xx: 创建清单并开始逐项实施。
- 2026-xx: 完成 T1-T4、T7；推进 T3/T5/T6/T8-T11（提示与诊断增强、编译路径提示）。关键验证：`bscc --check` 通过（`llm_provider.bs`/`agent_host.bs`/`orchestrator.bs`/`prompt_build.bs`/`tool_compile.bs`），`bash tests/run.sh agent_host` 通过。
- 2026-xx: 继续完善并回归修复：`llm_provider` 重试逻辑保持瞬时错误退避；`orchestrator` 保留行层原始诊断同时补充可操作收尾文案；`agent_host` 在 `session/prompt` 失败时透传可读诊断与 `turns/calls/budget_spent`，并为 `ORCH_ERR_TRUNC/EMPTY` 提供兜底可读提示；`prompt_build` 增强执行纪律与 goal 条件提示（未设 goal 时不注入额外行，兼容既有渲染）；`tool_compile` 增加 import/路径类失败提示。
  - 受影响测试更新：`tests/cases/agent_host.bs`、`tests/expected/agent_host.out`（适配错误透传与提示变化），`tests/cases/agent_tree_prompt.bs`（轮末校验前清理 ctx goal，保持“树段不残留”断言意图）。
  - 验证通过：`bash tests/run.sh agent_host agent_llm_error agent_trunc agent_plan agent_cancel agent_sched agent_budget agent_session agent_llm_min agent_loop_min agent_wire agent_rpc agent_tools agent_mem_hint agent_multi agent_four_verbs agent_tree_prompt agent_ui_event agent_ui_show agent_ui_stream agent_ui_tpl`、`tests/agent_llm_wired_stdio.sh`。
- 2026-xx: 继续推进 T5/T6：`orchestrator` 增加同批次连续重复读查类工具调用告警（`read/bash/api_lookup/api_detail`，第 3 次起追加提示），并在轮次预算接近上限时注入一次收敛提醒（剩余 3 回合且 `max_turns>4`），降低无效探索与预算耗尽风险。
  - 验证通过：`./bin/bscc L6-app/agent/orchestrator.bs --check --quiet`；`bash tests/run.sh agent_host agent_llm_error agent_trunc agent_plan agent_cancel agent_sched agent_budget agent_session agent_llm_min agent_loop_min agent_wire agent_rpc agent_tools agent_mem_hint agent_multi agent_four_verbs agent_tree_prompt agent_ui_event agent_ui_show agent_ui_stream agent_ui_tpl`。
- 2026-xx: 深化 T5/T9：`orchestrator` 将重复探查检测扩展为跨轮跟踪（`OrchCfg` 持久化最近可比较工具名/关键参数与 streak，`orch_cfg_new/free` 同步管理），连续重复时除工具结果告警外首次注入用户级收敛提醒；工具结果被截断时在日志中追加按需再读提示（不改 `ToolResult` 契约）。
  - 验证通过：`./bin/bscc L6-app/agent/orchestrator.bs --check --quiet`；`bash tests/run.sh agent_host agent_llm_error agent_trunc agent_plan agent_cancel agent_sched agent_budget agent_session agent_llm_min agent_loop_min agent_wire agent_rpc agent_tools agent_mem_hint agent_multi agent_four_verbs agent_tree_prompt agent_ui_event agent_ui_show agent_ui_stream agent_ui_tpl`。
- 2026-xx: 继续推进 T5/T6/T12：`orchestrator` 增加连续无实质进展轮次跟踪与提醒（`turn_progress` 结合成功写入/编译及任务树证据推进/`plan_left` 下降判定），并将成功应用的计划证据视为轮内进展；梳理 `session/msg_log/memory/prompt_build/task_tree` 现状后更新 T8-T14 进度与后续方向（`session_trim_blocks` 配对安全裁剪、记忆注入与 compile bug 命中、会话持久化/bench 基础等已存在）。
  - 验证通过：`./bin/bscc L6-app/agent/orchestrator.bs --check --quiet`；`bash tests/run.sh agent_budget agent_loop_min agent_sched agent_plan agent_trunc agent_host agent_llm_error agent_tools agent_tree_prompt agent_session agent_cancel agent_mem_hint agent_multi`。
- 2026-xx: 继续推进 T5/T6/T14：`orchestrator` 对 `GOAL_READ` 将成功工具执行计为轮内进展（降低只读分析场景的无进展误报），新增 `orch_turns_no_progress` 读取口；同步修复因既有 `prompt_build` 骨架增强导致的 `tests/cases/prompt_build.bs` 与 `tests/expected/prompt_build.out` 不一致（更新骨架断言/`pb_skel_floor` 钉值与金标）。
  - 验证通过：`./bin/bscc L6-app/agent/orchestrator.bs --check --quiet`；`bash tests/run.sh prompt_build agent_tree_prompt agent_sched agent_plan agent_budget agent_loop_min agent_trunc agent_host agent_llm_error`。
- 2026-xx: 继续推进 T5/T14：`agent_host` 在 `session/prompt` 成功/失败响应中补充 `turns_no_progress` 字段（失败时进入 `error.data`），增强失败归因与停滞信号可观测性；同步更新受影响的 `tests/cases/agent_host.bs` 与 `tests/expected/agent_host.out`。
  - 验证通过：`./bin/bscc L6-app/agent/agent_host.bs --check --quiet`；`bash tests/run.sh agent_host agent_session agent_llm_error agent_trunc agent_rpc agent_wire agent_plan agent_sched`。
- 2026-xx: 继续推进 T5/T6/T8：`orchestrator` 将改动目标下成功退出（`rc==0`）的 `bash` 执行计为轮内进展，减少验证/构建类命令被误判为无进展；`prompt_build` 强化只读目标提示中的签名/参考定位路径（`api_lookup/api_detail` + 定向 `read`）。
  - 验证通过：`./bin/bscc L6-app/agent/orchestrator.bs --check --quiet`、`./bin/bscc L6-app/agent/prompt_build.bs --check --quiet`；`bash tests/run.sh prompt_build agent_tree_prompt agent_sched agent_plan agent_budget agent_loop_min agent_trunc agent_host agent_llm_error`；`bash tests/run.sh agent_host agent_llm_error agent_trunc agent_plan agent_cancel agent_sched agent_budget agent_session agent_llm_min agent_loop_min agent_wire agent_rpc agent_tools agent_mem_hint agent_multi agent_four_verbs agent_tree_prompt agent_ui_event agent_ui_show agent_ui_stream agent_ui_tpl`。
- 2026-xx: 继续推进 T12/T14：`agent_host` 在 `session/prompt` 响应中补充停滞与计划归因字段——成功 `result` 增加 `stalled`（`turns_no_progress>=3`）与 `soft_stalled`（`>=2`）；失败 `error.data` 增加 `stalled`、`plan_rejects`、`plan_rejected`、`plan_passed`、`plan_left`，便于失败归因与宿主侧处理策略；同步更新 `tests/cases/agent_host.bs` 与 `tests/expected/agent_host.out`。
  - 验证通过：`./bin/bscc L6-app/agent/agent_host.bs --check --quiet`；`bash tests/run.sh agent_host agent_session agent_llm_error agent_trunc agent_rpc agent_wire agent_plan agent_sched`；`bash tests/run.sh agent_host agent_llm_error agent_trunc agent_plan agent_cancel agent_sched agent_budget agent_session agent_llm_min agent_loop_min agent_wire agent_rpc agent_tools agent_mem_hint agent_multi agent_four_verbs agent_tree_prompt agent_ui_event agent_ui_show agent_ui_stream agent_ui_tpl`。
- 2026-xx: 继续推进 T5/T6：`orchestrator` 侧降低连续无实质进展的误报——`GOAL_READ` 下成功工具执行计为进展（合法探索可进行）；`GOAL_EDIT` 下成功 `grep` 与成功退出的验证/构建/检查 `bash` 计为进展；`orch_loop` 的一次性用户级提醒阈值从 3 调为 2（宿主 `stalled` 仍保持 `>=3`，`soft_stalled` 暴露 `>=2`）。
  - 验证通过：`./bin/bscc L6-app/agent/orchestrator.bs --check --quiet`；`bash tests/run.sh agent_host agent_llm_error agent_trunc agent_plan agent_cancel agent_sched agent_budget agent_session agent_llm_min agent_loop_min agent_wire agent_rpc agent_tools agent_mem_hint agent_multi agent_four_verbs agent_tree_prompt agent_ui_event agent_ui_show agent_ui_stream agent_ui_tpl`。
- 2026-xx: 恢复 `agent_host` 编译并完成 T12/T14 遥测落地。`agent_host.bs` 增加 `res_orch_np/res_stalled/res_soft_stalled/res_plan_*` 副本字段（成功 `result` 含 `turns_no_progress/stalled/soft_stalled`，失败 `error.data` 同口径追加遥测），宿丷侧 `host_stalled/host_soft_stalled/host_orch_np/host_plan_*` 读取口；`tests/cases/agent_host.bs` 同步断言 `t29.orch-np==1` 等，`tests/expected/agent_host.out` 重生。
  - 验证通过：`./bin/bscc L6-app/agent/agent_host.bs --check --quiet`；`./bin/bscc L6-app/agent/orchestrator.bs --check --quiet`；`./bin/bscc L6-app/agent/prompt_build.bs --check --quiet`；`bash tests/run.sh agent_host`；`bash tests/run.sh agent_host agent_llm_error agent_trunc agent_plan agent_cancel agent_sched agent_budget agent_session agent_llm_min agent_loop_min agent_wire agent_rpc agent_tools agent_mem_hint agent_multi agent_four_verbs agent_tree_prompt agent_ui_event agent_ui_show agent_ui_stream agent_ui_tpl`；`bash tests/run.sh prompt_build agent_tree_prompt`。
