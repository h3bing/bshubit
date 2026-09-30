# P7-5c 收尾：门禁咬合力 + 突变证据 + 文档同真

## 状态（已完成，无需重做）

- `tests/cases/agent_multi.bs` 第四节已改序：**A 重新申报 a2 → B 跑一轮 → A 跑一轮**。
  于是 56/57（`lacks(LAST_B, NODE_A)` / `lacks(LAST_B, "a2 ")`）从「A 当时没树可漏」的空判，
  变成在漏与不漏之间真做判决；新增 37（B 的轮次不许清掉这家的树）与 38（A 自己轮末清）。
  删掉「88 那格」那句失效指涉，注释改写明咬合点。
- 实测：`P=85 F=0`（原 83）；`tests/expected/agent_multi.out` 重订为 `P=85 F=0`；
  agent 组 **14/14 在 bshost 与 bscc 两副编译器下都绿**（差分刚跑完）。
- `L6-app/agent/README.md` P4-2b 段：审批拒出口 8→**9 条（1..9）**，并把
  「`host_free` 之后 `G_HOST` 复位、换个账户还能再建」换成非单例口径（两宿主本可并存，
  真判点挪到 `t19`：uctx 空 → 拒且零遥测；ctx/账户不认得 → -12 且不打扰对端）。

## 还欠的四件（本次要做）

### 1. README 同真的剩下两处

- 同段 line 939：`agent_host` 的「**173 条断言 / 174 行**逐字节线上文本」→ 实测
  `tests/expected/agent_host.out` 共 200 行 = **199 条断言 / 200 行**（末行是
  `== 宿主门禁完成，失败 0 项 ==`）。改数。
- 同段 line 954 的「12 条突变（… `G_HOST` 不复位 …）」：那条突变对象已随单例退役而**不存在**。
  处置：把该项从列表里换成现在真能做的等价突变（跨账户判点去掉 → `t19.cross-account-deny` 红），
  并把计数说清（P4-2b 当年的 12 条属 bug.md §22.5，不追改；本轮新增的突变挂到 §三十五 的表上）。
- line 662 的「实测把 `BUDGET_TOKEN` 多记 1，`P=57 F=0` 而门禁红」：基准计数现为 56
  （§35.6 已自报）。在这句后面补一句「（P7-5c 后为 `P=56 F=0`，同一判点）」，
  不改写当年那次实验的事实。

### 2. 重跑突变（`/tmp/mut_p7_5c.sh`，仓库已有 git 作恢复网）

六条突变，逐条只改源码、跑相关门禁、字节比对 `tests/expected/*.out`：

| id | 突变 | 预期变红的格 |
| --- | --- | --- |
| M1 | `tool_guard.bs:138` 传 `0 as Ptr` 而非 `cx.approve_uctx` | agent_multi 72/74、agent_host t19 |
| M2 | `host_approve` 账户判改成恒不成立（`> 999999`） | agent_multi 79/80/81、agent_host t19.cross-account |
| M3 | `orch_run` 给 `fill` 第三参传 `0 as Ptr` | agent_multi 54/55（A 的请求里没有树） |
| M4 | `pb_install(uctx, log, 0 as Ptr)`（本轮 ctx 丢） | agent_multi 46..53 串味 |
| M5 | `tool_guard_is_protected` 的归一化退回 `tool_heap_dup_text(ws)` | agent_tools t6b-gates |
| M6 | `tool_guard_approve` 的归一化退回原串 | agent_tools t6c-asks=0 |

跑法沿用 `run_gates()`；**不与任何其它套件并发**。跑完 `git diff` 必须为空
（上一轮就在这里留过残留：停后台时 `tool_guard.bs:51` 还是突变态）。
残留检查用 `git status --porcelain` + 逐文件 `git diff --stat`，不用肉眼。

### 3. bug.md §三十五 补突变表 + 修计数

- 新增 **### 35.7 突变：每格都问过「它红不红」**（把现在的「还欠的」顺次挪成 **35.8**），
  内容 = 上表 + 每条实际红的断言标签 + 「哪几条突变第一次跑没红、为什么」（若有，如实写）。
- 35.5 标题与正文的 `83 项 / P=83 F=0` → `85 项 / P=85 F=0`，并补一句第四节改序的理由
  （漏检的 56/57 原本是空判）。
- 35.6 自报表里 `agent_multi` 那行同步改 `P=83`→`P=85`（这一格是**本轮自己加的**，
  不算二次重订；如实写明两次计数）。

### 4. 全量回归 + 第二次提交

- `bash tests/run.sh` 全量：期望 **PASS=75 FAIL=0**（无新门禁，只是 agent_multi 内部计数变了）。
- 单独再确认 agent 组 14/14（两副编译器各一次，串行）。
- **新提交**（不 amend `9c2891e`），作者沿用 `root <root@localhost.localdomain>`
  （仅 per-invocation `-c`，绝不写 config）。信息要点：门禁咬合力（56/57 由空判变实判、
  新增 37/38）、README/bug.md 三处文档同真、突变证据、回归数。
  提交范围只含本轮改动的 4 个文件（agent_multi.bs / agent_multi.out / README.md / bug.md），
  不用 `git add -A`。

## 不在本次范围

§35.7（挪号后 §35.8）里那六条欠账、以及未跟踪的散件（`-o`、`sd`、`t_path`、
`.ckb_gate.out`、`log.png`、`tests/out.png`、`tests/tmp_t3.log`、约 30 个 `*.bak*`）
**都不动** —— 删除需先问过你。
