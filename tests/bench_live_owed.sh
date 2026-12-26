#!/usr/bin/env bash
# ================================================================
# live 档欠账门禁：判「范式核心指标**被量过**没有」
# ================================================================
# 这一格判的不是「基准跑没跑」，是**「真模型那一档的读数在不在」**。
#
# 为什么要单立一格（bug.md §80.1 / ARCH_REVIEW.md §4.1）：
#   `tests/bench.sh` 三档里，**进门禁的两档全是 mock**
#     · mock   —— tests/cases/agent_bench.bs:83 一段**写死的 JSON 字符串**
#     · socket —— BENCH_LLM_MODEL=scripted（剧本服务）
#   **唯一有真模型的 live 档**，原文是「没给就跳过这一档并说明原因，**不判失败**」。
#   于是「核心指标没在量」这件事**没有任何一处会报出来** ——
#   mock 与 socket 都进离线门禁并全绿，读数上看起来基准是在跑的。
#
# 而范式里那句「BS 语言只有一个设计目标：提高大模型生成代码的成功率」，
# 以及由它推出的全部语言设计（无 if/while/for、显式偏移、单一风格、诊断带改法），
# **目前没有一条有 A/B 证据**。它们是断言，不是量出来的结论。
# **指标没在量，方向就不可证伪。**
#
# 判据（三条，都要）：
#   1) tests/bench/last_live.txt 存在          —— 「从来没量过」
#   2) 里面有 date= / host= / model= 三行       —— 是一次**真跑**留下的，不是手写的
#   3) 三档（write/change/review）各一行且 conv=1 —— 量到了，而且**收敛了**
#
# **刻意不判「读数有多旧」**：按日期判会让这一格**周期性假红**，
# 而假红的代价大于慢的代价（§78.11 同一族）。
# 「从来没量过」是一次性、永久、写清楚了怎么消掉的账 ——
# 那才是这一格要说的。**过期**这件事该由 CI 的调度频率管，不该由门禁管。
#
# 怎么消掉这一条（唯一路径）：
#   BENCH_LLM_HOST=<端点> BENCH_LLM_MODEL=<模型名> bash tests/bench.sh --live
# 凭据**从不落盘**（只写 host 名与 model 名）—— 这一格的存在恰好是为了让
# 「需要凭据」不再成为「可以不量」的理由。
#
# 用法: bash tests/bench_live_owed.sh
# ================================================================
set -u
cd "$(dirname "$0")/.." || exit 1

LEDGER="tests/bench/last_live.txt"

if [ ! -f "$LEDGER" ]; then
cat <<'EOF'
FAIL: **范式核心指标从来没被量过。**

  tests/bench/last_live.txt 不存在 —— 也就是说 tests/bench.sh 的 live 档
  （唯一有真模型的一档）**一次也没跑成过**。

  进门禁的 mock 档用的是 tests/cases/agent_bench.bs:83 一段**写死的 JSON**，
  socket 档用的是 BENCH_LLM_MODEL=scripted（剧本服务）——
  **两档里没有一档有真模型**。它们量的是「管道有没有正确驱动工具、要几步」，
  不是「模型的成功率」。

  所以「BS 语言为提高生成成功率服务」这句话**目前不可证伪**。

  怎么消掉这一条（一次即可，凭据从不落盘）：
      BENCH_LLM_HOST=<端点> BENCH_LLM_MODEL=<模型名> bash tests/bench.sh --live

  跑成后读数会落到 tests/bench/last_live.txt，这一格转绿。
  **跑不成也是一条真信息** —— 那说明「拿不到真端点」本身是当前的约束，
  该被写进账而不是被 `--quiet` 掉。
EOF
exit 1
fi

bad=0
for k in date host model; do
  if ! grep -q "^$k=" "$LEDGER"; then
    echo "FAIL: $LEDGER 缺 '$k=' 一行（那不是一次真跑留下的读数）"
    bad=1
  fi
done

# 多数判定（2026-12-25 起）：live 档每档跑 3 次，`last_live.txt` 里每档有 3 行。
# 判据改成「这一档至少 2 行 conv=1」—— 单次读数方差太大（同一档一次 plan=0 left=1、
# 重跑 plan=1 left=0；传输层还会偶发 rc=-53 直接终止一档）。旧口径取第一行，
# 于是「3 次里 2 次收敛」的正确读数会被一次抖动判成红，那是门禁在量噪声。
reps=$(grep -E "^reps=" "$LEDGER" | head -1 | cut -d= -f2)
[ -n "$reps" ] || reps=1
need=1
if [ "$reps" -ge 2 ]; then need=$((reps / 2 + 1)); fi
for t in write change review; do
  n=$(grep -E "^tier=$t " "$LEDGER" | grep -c 'conv=1')
  if [ "$n" -lt "$need" ]; then
    echo "FAIL: tier=$t 只有 $n/$reps 次 conv=1（需要 ≥$need）—— 量到了但**没收敛**，这份读数不该消掉这笔账"
    bad=1
  fi
done

if [ $bad -eq 0 ]; then
  d=$(grep '^date=' "$LEDGER" | head -1 | cut -d= -f2)
  m=$(grep '^model=' "$LEDGER" | head -1 | cut -d= -f2)
  echo "OK: 核心指标量过了（date=$d model=$m，三档全收敛）"
  echo "    —— 注意：这一格判的是「**量过**」，不是「量出的数好不好」。"
  echo "    要看那三档的 turns/tools/writes/compiles/tok 读 tests/bench/last_live.txt。"
  # 聚合器（all_gates.sh）要三样一起点头：rc==0、有 `RESULT: PASS` 行、无 `RESULT: SKIP`。
  # 这道门原先只打 OK 行就 exit 0 ⇒ 进集后被判「没有 RESULT 行」而红（§297 那一族）。
  echo "RESULT: PASS"
  exit 0
fi
echo "RESULT: FAIL"
exit 1
