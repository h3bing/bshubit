#!/bin/bash
# Agent 架构基准（离线 mock 档）：按任务类型跑一组门禁，打印 PASS/FAIL 与墙钟。
# 这不是真模型成功率基准；live 档需要 BENCH_LLM_*，见 tests/bench.sh。
# 用途：P4 的回归基线；每次架构改动后跑一遍，观察哪类任务退化。
#
# 两种案都收：`tests/cases/<name>.bs`（走 run.sh 金标）与 `tests/<name>.sh`
# （脚本门，run.sh 只扫 .bs，所以必须自己直接跑 —— 之前把 agent_control_plane
# 交给 run.sh，它报 SCOPE=0 却 exit 0，基准把它记成 FAIL，读数是假的）。
cd "$(dirname "$0")/.." || exit 1
cases="agent_loop_min agent_task agent_tools doc_convert_tool agent_image_gen agent_anim mcp_broker_tools mcp_broker_session agent_control_plane plan_dispatch plan_delegate subagent_profile subagent_relay task_async task_isolated"
printf '%-24s %-8s %s\n' "case" "result" "seconds"
fail=0
for c in $cases; do
    start=$(date +%s%3N)
    if [ -f "tests/$c.sh" ]; then
        out=$(bash "tests/$c.sh" 2>&1)
        ok=$?
        okstr=$(printf '%s' "$out" | grep -c '^RESULT: PASS$')
        if [ "$ok" -eq 0 ] && [ "$okstr" -ge 1 ]; then result=PASS; else result=FAIL; fi
    else
        out=$(bash tests/run.sh "$c" 2>&1)
        ok=$?
        if [ "$ok" -eq 0 ] && printf '%s' "$out" | grep -q '^PASS=1 FAIL=0'; then result=PASS; else result=FAIL; fi
    fi
    end=$(date +%s%3N)
    ms=$((end - start))
    printf '%-24s %-8s %s\n' "$c" "$result" "$ms"
    if [ "$result" != "PASS" ]; then
        printf '%s\n' "$out" | tail -5
        fail=1
    fi
done
if [ "$fail" -ne 0 ]; then
    echo "RESULT: FAIL"
    exit 1
fi
echo "RESULT: PASS"