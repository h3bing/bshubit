# 真模型 live 基准（LongCat-2.6）

> 对象：`tests/bench.sh --live`（mock / socket / live 三档里的第三档）。
> 目的：回答「换一个真模型，这条 agent 链还收不收敛」。**不是**离线门禁，读数不进 `tests/expected/`。

## 一、怎么跑

```bash
. ~/.bsagent_live.env                     # 提供 BSAGENT_AUTH（不落盘、不回显）
BENCH_LLM_HOST=api.longcat.chat \
BENCH_LLM_PORT=443 \
BENCH_LLM_PATH=/openai/v1/chat/completions \
BENCH_LLM_MODEL=LongCat-2.6-Flash-Preview \
BENCH_LLM_AUTH="$BSAGENT_AUTH" \
BENCH_LLM_TLS=1 \
BENCH_CKB_ROOT=/root/bshubit \
bash tests/bench.sh --live
```

- `BENCH_LLM_AUTH` 直接进 `Authorization:` 头，**值必须是完整的头值**（含 `Bearer ` 前缀）。
- 三档判据同一张表：`conv = 收尾门放行 且 plan_passed==1 且 plan_left==0 且 编译/写入达标`。
- 三档全 `conv=1` 时读数才落 `tests/bench/last_live.txt`（凭据从不落盘），
  `tests/bench_live_owed.sh` 才会转绿。

## 二、读数（2026-12-25，LongCat-2.6-Flash-Preview）

### 6.1 前 5 次（每次整档跑一遍，逐档判）

| 次 | write | change | review |
|---|---|---|---|
| 1 | conv=0 `rc=-21`（64K token 顶） | conv=1 | conv=0 `plan=0 left=1` |
| 2 | conv=0 `rc=-53` | conv=0 `rc=-72` | conv=0 `plan=0 left=1` |
| 3 | conv=0 `rc=-53` | conv=0 `rc=-72` | conv=0 `plan=0 left=1` |
| 4 | **conv=1**（12 轮 / 13 工具 / 65,317 tok） | conv=0 `rc=-72`（`plan=0 left=3`，34 工具未写盘） | conv=0（`plan=-1`：1 轮 0 工具，模型根本没申报计划） |
| 5 | conv=1（10 轮 / 10 工具 / 47,779 tok） | conv=1（15 轮 / 13 工具 / 63,867 tok） | conv=0 `plan=0 left=1` |

第 5 次已经出现 write/change 双绿，但 review 仍 `plan=0`；查到根因是 live 档
**没有系统提示**（见 §3.6）与 plan 行字段（见 §3.7）。

### 6.2 第 6 次（修完后，每档 3 次重复、多数判定）

```
live 档 write:  3/3 次收敛
live 档 change: 2/3 次收敛
live 档 review: 3/3 次收敛
```

| rep | write | change | review |
|---|---|---|---|
| 1 | conv=1 11 轮/13 工具/74,130 tok | conv=0 `rc=-53`（传输层，2 轮终止） | conv=1 4 轮/3 工具/21,285 tok |
| 2 | conv=1 7/6/39,794 | conv=1 8/7/46,161 | conv=1 4/3/21,693 |
| 3 | conv=1 7/6/39,544 | conv=1 8/8/47,020 | conv=1 4/3/21,386 |

⇒ `tests/bench/last_live.txt` 生成（`reps=3`），`tests/bench_live_owed.sh` 转绿并进了
`tests/all_gates.sh`。**范式核心指标第一次被真模型量过且三档收敛**（D-01 消账）。

注：change 档第 1 次是 `rc=-53`（`LLM_ERR_EXCHANGE`）在第 2 轮终止，靠另两次补足 2/3；
传输层重试仍是 D-45 的残。

## 三、真模型跑出来的七处摩擦（已修 6 处）

1. **`ToolCtx.cc` 没配 ⇒ compile 恒 127（已修）**
   未给 `--cc` 时 compile 退回**工作区相对**的 `./bin/bscc`，而工作区是账户目录，那里没有 `bin/`。
   实测模型为此烧 4～8 轮：先 compile 127，再去工作区找 `bin/`、建软链，甚至怀疑自己语法写错。
   修法：`bsagent` 缺省把 `<exe_dir>/bscc`（存在才用）下发给宿主。修后同一条 `compile` 一次通过。

2. **64K token 额度对真模型偏小（已修，bench 侧）**
   mock 档每轮 5 token，64K 够用；真模型一轮 system + 工具 schema + reasoning 就是几千 token。
   write 档实测 15 轮 72,203 token 撞顶（`rc=-21`）。live 档抬到 1M。

3. **剧本没有 `run` 步（已修，bench 侧）**
   `BS_ORCH_REQUIRE_RUN` **缺省为 1**（D-30：编译过还要真跑一次）。剧本只到 `bash` 校验就收口，
   收尾门必拒。write/change 剧本各补一条 `run`。

4. **逐字节证据 vs 模型的自然写法（已缓解：写进系统提示）**
   树证据要求 bash 命令与声明**逐字节相同**。模型会自然写成 `cmd; echo exit=$?`，
   于是 verify 节点永远不落地。这条是设计（判断 8），没有放宽成前缀匹配；
   改为在系统提示里写明口径（`pb_evidence_rule()`），并在 live 题面里重复一次。

5. **bench.sh 固定端口导致假红（已修）**
   固定 18791 时，上一次跑留下的剧本服务会占住端口；新服务 bind 不上、就绪探测却打到旧服务
   （旧剧本 → 收尾门循环 → 180 秒超时，且 stdout 是块缓冲，SIGTERM 时缓冲全丢 ⇒ 一行输出都没有）。
   改为每次随机端口。

6. **live 档的「系统提示」是空的（已修）**
   `agent_bench_live.bs` 只往日志里塞一句「你是 bshubit 的编程智能体」，没有 `prompt_build`
   的骨架/工具目录/L0 地图/任务树段。于是它测的是一个**没有系统提示**的 agent：
   模型连 plan 的字段格式都要靠工具 schema 现猜，review 档 0/3 的 `plan=0` 就出在这。
   修法：live 档也走 `pb_new` + `orch_cfg_set_fill(cfg, pb_fill, pb)`，与 bsagent 生产形态一致。

7. **plan 行少一个尾部空字段就被整行拒（已修）**
   `t1|action|读 r.bs|` 只有 4 段，解析器要求 5 段 → 整行被拒，模型重报一次才成。
   现在容忍「恰好少一个尾部空字段」（tail 当空串）；produce/verify 仍要求 tail 非空，
   校验门不会放松。

8. **单次读数方差大（未修，D-45）**
   `rc=-53`（`LLM_ERR_EXCHANGE`）会直接终止该档；`plan=0`（模型申报的树没通过校验）与
   `plan=-1`（干脆不申报）反复出现。需要「每档 3 次取多数 + 传输层重试」才谈得上基线。

## 四、复核命令

```bash
bash tests/bench.sh            # mock + socket 两档（离线，进 all_gates）
bash tests/bench_live_owed.sh  # 判 last_live.txt 在不在（live 档是否量过且三档收敛）
```

## 五、CLI ↔ agent 对齐的 live 实测（2026-12-29）

用真 LongCat 端点（`api.longcat.chat/openai/v1/chat/completions`，模型
`LongCat-2.6-Flash-Preview`）逐条打 CLI，量的是「CLI 这层会不会把 agent 的能力
挡在门外」，读数如下。

### 5.1 实测结果

| 场景 | 命令形状 | 读数 | 结论 |
|---|---|---|---|
| 纯文本问答 | `bs ask "只回答两个字：可用" --goal read` | `status:0 turns:1 text:"可用"` | 通 |
| 工具调用（read） | `bs ask "读取工作区 note.txt，只回复数字"` | 相对 `--ws` 时工具报「工作区未配置（需绝对路径）」，模型 3 轮后放弃；改绝对路径后 `turns:2 calls:1 text:"42"` | **发现 bug 并修**（见 5.2） |
| 写码→编译→运行 | `bs ask "写 hello.bs…编译…运行…只回复运行输出" --goal edit --approve all` | `rc=0 turns:7 calls:9 text:"hello"`；write/compile/run 全 `ok=1` | 通（修前 15 轮 29 工具撞 `-21`，见 5.3） |
| 会话续接 | 上一条之后 `bs ask --session s1 "刚才写的文件名？"` | `rc=0 turns:1 calls:0 text:"hello.bs"` | 通（CLI 的 `--session` 与 agent 落盘一致） |
| 交互审批 | `printf 'a\n' \| bs ask "写 one.bs…编译…运行" --goal edit --ask` | 首次打「审批请求…允许？[y/N/a]」→ 本次全放；`rc=0 turns:11 calls:17 text:"1"` | 通（真 ACP 链路） |
| 额度耗尽 | 同一端点、`--max-tokens 2000` | `rc=3`，`code=-21`，stderr 说「额度已尽（tokens）」 | 通（错误帧不再误报「连不上」） |
| 任意 agent 方法 | `bs rpc system/health` | `{"result":{"status":"ok",...}}` | 通（新增命令） |
| 带 params 的方法 | `bs rpc idle/pick '{"budget":100}'` | `{"result":{"status":"ok","item":null}}` | 通 |
| 方法不存在 | `bs rpc no/such/method` | `error.code=-32601`，`rc=3` | 通（错误帧不再当成功） |
| 新 agent flag | `bs serve ... -- --autonomy 2 --kill-switch` | argv 里原样出现 | 通（新增 `--` 转交） |

### 5.2 真模型测出的三处不对齐（已修）

1. **`--ws` / `--store` 给相对路径，工具链直接失效（已修）**
   CLI 允许 `--ws .temp/live/ws`，但 `read`/`write` 的工作区围栏要求绝对路径，
   于是模型拿到「工作区未配置（需绝对路径）」，烧 3 轮后放弃。修法：`bsagent`
   启动时对 `AG_WS` / `AG_STORE` 做一次 `hub_path_abs` 归一化；CLI 与 agent 两侧
   从此看同一个物理目录。门禁：`tests/cli_gate.sh` 的 `--store` 用例继续绿。

2. **agent 的方法表 CLI 打不到（已修）**
   `idle/pick`、`fix/lookup`、`audit/search`、`repair/start`、`session/resume` 这些
   JSON-RPC 方法只能手写 stdio 帧。新增 `bs rpc <method> [params_json]`：走同一条
   ACP 通道、真起 `bsagent`、真发方法、原样打印响应；缺方法回 `2`。
   门禁：`cli_gate.sh` ③之八（health / idle/pick / session/resume / 缺方法 rc）。

3. **新 flag 必须同时改 CLI（已缓解）**
   每加一个 agent flag 都要在 `bs_cli.bs` 抄一遍，漏一个是静默的。新增
   `bs <cmd> ... -- <bsagent 参数>`：`--` 之后的参数原样进 argv，不再逐个抄。
   门禁：`cli_gate.sh` ③之九（`--autonomy` / `--kill-switch` / `--idle-max` / 带值参数）。

4. **`run`/`bash` 是 `APPROVE_ALWAYS`，CLI 没有审批回调（已修）**
   `run` 注册为「执行模型写的代码，每次都要审批」。CLI 以前不挂回调 ⇒ 一律拒：
   实测模型 `write` 成功、`compile` 通过，`run` 连失 3 次，最后 15 轮撞 `-21`。
   新增 `bs ask --approve all|run,bash`（静态白名单）与 `bs ask --ask`（本机 stdin
   一问一答 y/N/a=本次会话全部）：挂 `subagent_set_approver`，判定逻辑在
   纯函数模块 `approve_list.bs`（`al_decide`：`all` 全放；否则按 demand 里的
   `tool=` 查逗号白名单；空/无 tool= 一律拒），每次问都在 stderr 打一行
   「批准/拒绝 + demand」。门禁：`cli_gate.sh` ③之十 五例 + `approve_list` 18 条。

5. **模型会写顶层语句，compile 连失（已缓解：系统提示给骨架）**
   实测第一版 `hello.bs` 写成 `hub_println("hello")`（BS 要求语句缩进在 `fn` 内），
   compile 连失 6 次、29 次工具调用、99,637 token。`prompt_build` 新增
   `PB_SKEL_3B` 最小骨架（`fn main() -> I32:` + `return 0` + 显式 `as`），
   复测 compile 一次通过（6 次→2 次，工具 29→13，token 99,637→78,659）。

### 5.3 同一条题面的三次复测（write → compile → run）

题面：`在工作区写一个 hello.bs：用 println 输出 hello；然后编译它、运行它，最后只回复运行输出`
（`--goal edit`，`--max-turns 14`，`--max-tokens 300000`）。

| 版本 | turns | tools | compiles | tokens | 结果 |
|---|---:|---:|---:|---:|---|
| 修前 | 15/14 | 29 | 6 | 99,637 | `rc=3` `-21` 撞轮次上限；`hello.bs` 写成顶层语句 |
| +`PB_SKEL_3B` | 15/14 | 13 | 2 | 78,659 | `rc=3` `-21`；文件已对，但 `run` 连失 3 次（无审批回调） |
| +`--approve all` | **7** | **9** | **1** | — | **`rc=0`，`text="hello"`**；write/compile/run 全部 `ok=1` |

审批日志（stderr）逐条可查：4 次 `bash` + 1 次 `run`，均打印
`bs: 批准 actor=live8 tool=run target=.../hello.bs（--approve all）`。

### 5.4 能力边界（截至本次实测）

- **能做**：单轮问答、带工具的多轮（read/write/bash/compile/run）、错误帧与额度
  归因、任意 JSON-RPC 方法透出、新 flag 透传、`--approve` 显式放行 `run`/`bash`
  并取回行为证据。
- **仍受控**：工具需绝对工作区；审批默认全拒（必须显式 `--approve`，每次问都打
  stderr）；传输层 `rc=-53`（`LLM_ERR_EXCHANGE`）仍会直接终止该轮（D-45 残）。
- **未量**：Windows 客户端路径、并发多会话、插件动态加载（见
  `plans/autonomous_loop_todo.md` 的剩余项表）。

### 5.5 CLI ↔ agent 能力对表

| agent 能力 | CLI 入口 | 状态 |
|---|---|---|
| 一轮问答 | `bs ask` | ✅ |
| 多轮（跨调用） | `bs ask --session ID` | ✅（实测 1 轮答出上一轮文件名） |
| 审批 | `--approve all\|run,bash` / `--ask` | ✅（静态白名单 + 本机一问一答） |
| 任意 JSON-RPC 方法 | `bs rpc <method> [params]` | ✅（health/idle/session.resume 实测） |
| 新 agent flag | `bs ... -- <agent 参数>` | ✅（`--autonomy`/`--kill-switch`/`--idle-max` 实测） |
| 会话列表/详情 | `bs sessions` / `bs show` | ✅ |
| 代码索引 | `--ckb-scan` / `--ckb-index` | ✅（cli_gate 行为级） |
| MCP 服务器 | `--mcp name=cmd`（可重复） | ✅ |
| 预算/工具档 | `--profile` / `--max-*` / `--allow-tool` | ✅ |
| 空闲/续跑 | `bs serve -- --idle-loop` / `--resume-once` | ✅（参数透传） |
| 单进程交互 REPL | — | ❌（P4-03 残：当前每次 `bs ask` 起一个 bsagent） |