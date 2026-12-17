# 子智能体（subagent）设计

> 目标：主 agent 能把独立子任务交给子会话（隔离上下文、独立预算），拿回结果，
> 而不是把所有探索都堆进一条越来越长的消息链。
> 现状：一个进程可以有多个宿主（P7-5c），会话链存在，但**没有 spawn 工具**，
> 也没有子会话的预算/工作区/审批编排。

## 一、两种实现路径

| | A 进程内（递归 orch_run） | B 进程外（spawn 一个 bsagent） |
|---|---|---|
| 隔离 | 只隔离消息链与预算；**共享 arena 与模块全局** | 完整进程隔离 |
| 重入 | `orchestrator` 有模块级状态（`ORCH_RAN_AFTER_WRITE` / `ORCH_REQUIRE_RUN`），**当前不可重入**，要保存/恢复 | 天然无重入 |
| 并行 | 无（同一线程） | 可以（HubSubproc） |
| 代价 | 低 | 要转发 LLM 配置、管理子进程、工作区冲突 |

**建议：先做 B 的只读档**。写类子任务会争工作区，等有了锁或每子任务独立目录再说。

## 二、B 的最小形状

```
主 agent ── task 工具 ──▶ HubSubproc
                           └─ bin/bsagent --store <子存储> --account <子账户>
                              --ws <同一或子目录> --config <同一端点>
                           ◀── initialize / session/new / session/prompt
                           ──▶ 最终 result 文本
```

- **配置转发**：父的 `bsagent.json` 与 `BSAGENT_AUTH` 环境变量原样传给子进程
  （凭据仍不落盘）。
- **存储**：子会话用独立 store/account，避免与父的会话文件互踩。
- **预算**：子预算从父预算里切一块（父先扣、子再花），子耗尽不影响父的剩余。
- **工作区**：只读子任务共享父工作区；写类子任务必须独立目录。
- **审批**：子继承父的审批策略（默认无通道即拒；`--allow-net` 同理）。
- **回收**：子进程退出必须 `waitpid`；父被取消时杀子进程组。

## 三、工具形状

```json
{"type":"object","properties":{
  "task":{"type":"string","description":"交给子智能体的一句话目标"},
  "max_tokens":{"type":"integer","description":"子预算，缺省从父预算切 1/4"},
  "goal":{"type":"string","description":"read（缺省，只读）| edit"}
},"required":["task"]}
```

风险：`RISK_EXEC + APPROVE_ALWAYS`（子进程会执行工具），默认走最严。

## 四、判据（先只读档）

1. `task` 起一个子会话，返回它的最终文本；父日志里能看到子会话 id 与花费。
2. 子预算耗尽只让子失败，父仍可继续。
3. 子进程退出后没有残留进程（`waitpid` + 组级杀）。
4. 取消父任务时子进程一起停。
5. 门禁用 mock LLM 端点（不真打外网）。

## 五、不做什么

- 不做多路并行调度（先一条子链）。
- 不做子改父、共享内存、跨子会话通信。
- 不让子继承父的审批通道而不加说明（那等于把审批绕过去）。

## 六、进展

- **2026-12-16 第一层落地**：`L6-app/agent/subagent.bs` 的进程外驱动器
  （`subagent_open` / `subagent_call` / `subagent_init` / `subagent_new` /
  `subagent_prompt` / `subagent_close`），一行一条 ACP JSON-RPC、半行缓冲、按 id 匹配、
  通知跳过；客户端与缓冲、`HubSubproc` 壳都在 Tier-2。
- **门禁**：`tests/cases/subagent.bs`（4 判线 + 平台跳过），对面是
  `tests/tools/mock_acp_server.py`（每个响应前先发通知，专门验按 id 匹配）。
  `bshost` / `bscc` 两侧输出一致；Windows 据实跳过（`execvp` 未实现）。
- **预算切分已落**（`subagent_budget_cut`）：按父剩余额度切 pct，先记父账再给子独立 `LoopBudget`；墙钟取剩余的一半。门禁加四格（24/96/65536 的 25% ⇒ 6/24/16384，父已扣 16384）。
- **2026-12-16 第二层落地**：`task` 工具（第 17 件）经 `ToolCtx.subcfg @112`（SIZE 112→120）
  拿宿主拼好的 `SubCfg{exe,argv}`，内部 `subagent_open → init → new → prompt → close`，
  结果行交回父模型。门禁 `agent_task`（4 判线：默认拒 / 允许后成功 / 结果含 status /
  无 SubCfg 明确失败），agent 全族 **29/0/1**。凭据不进 argv，子进程继承 `BSAGENT_AUTH`。
- **2026-12-16 取消级联落地**：`HubSubproc` 子进程 `setsid` 自成组，`subproc_close` 有界回收
  （WNOHANG 2 秒 → 整组杀 → 再收）；门禁 `subproc` 增 `sp.kill.bounded`（`sleep 30` 不理 EOF，
  关停实测 2.27 秒）。`hub_setsid` 重新在 runtime 面登记（C 实现本就在）。
- **2026-12-16 预算真正流到子进程**：`task` 调 `subagent_budget_cut` 切 25%（父先记账），
  再把 `--max-turns/--max-compiles/--max-tools/--max-tokens/--max-wall` 追加进子进程 argv；
  `agent_task` 6 判线（父账被扣、子调用成功），agent 全族 29/0/1。
- **尚未做**：工作区隔离（只读档的硬保证）、
  父被取消时的子进程组级杀、子会话 id 与花费回传父日志。
