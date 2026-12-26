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