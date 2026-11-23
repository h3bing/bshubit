#!/usr/bin/env bash
# ================================================================
# 工具数断言单一来源门（bug.md §348）
# ================================================================
# 判的是什么：**注册表真实工具数** vs **用例里写死的字面量**。
#
# 为什么需要它（§346 真实发生过一次）：
#   §346 给注册表挂上 mail_send / mail_read / notify 三件（8→11），联动更新了
#   agent_bench / agent_cancel / agent_plan / agent_sched / loop_min 五处，
#   **漏了 ckb_tools** —— 用例里写 `tool_registry_init(), 8`、金标写 `got=8 want=8`，
#   实得 11。它一直红到下一轮有人跑**全量** run.sh 才被发现。
#   这类漂移的共同形状是：**同一个数在 N 处各写一遍，改一处不会提醒其余 N-1 处**。
#   金标回归能抓到它，但要 5 分钟且要有人跑；这道门 0.3 秒，且提交前就抓。
#
# 判据（两条都要）：
#   1) 探针能跑出真实工具数（跑不出 = 这道门什么也没说，判红，不许当跳过）；
#   2) `tests/cases/*.bs` 里每一处 `tool_registry_init(), <数>` 的那个数
#      与真实值相等。
# 不判：`tool_registry_init()` 不带数的调用（那是「初始化」不是「断言」）。
# 也不判 tests/expected 里的 `want=` —— 金标由 run.sh 负责，这里只管源码里的
# 硬编码断言（漂移的源头）。
#
# 用法: bash tests/tool_count_sync.sh
# ================================================================
set -u
cd "$(dirname "$0")/.." || exit 1

BSHOST=${BSHOST:-bin/bshost}
PROBE=tests/tools/tool_count_probe.bs

if [ ! -x "$BSHOST" ]; then
    echo "FAIL: $BSHOST 不存在或不可执行（先 make）" >&2
    echo "RESULT: FAIL"
    exit 1
fi
if [ ! -f "$PROBE" ]; then
    echo "FAIL: 探针不存在: $PROBE" >&2
    echo "RESULT: FAIL"
    exit 1
fi

out=$("$BSHOST" --run "$PROBE" 2>&1)
rc=$?
actual=$(printf '%s\n' "$out" | tail -1 | tr -cd '0-9')
if [ "$rc" -ne 0 ] || [ -z "$actual" ]; then
    echo "FAIL: 探针跑不出工具数（rc=$rc）" >&2
    printf '%s\n' "$out" | tail -5 | sed 's/^/    /' >&2
    echo "RESULT: FAIL"
    exit 1
fi

checked=0; bad=0
while IFS= read -r hit; do
    [ -n "$hit" ] || continue
    file=${hit%%:*}
    rest=${hit#*:}
    line=${rest%%:*}
    want=$(printf '%s\n' "$hit" | sed -n 's/.*tool_registry_init()[[:space:]]*,[[:space:]]*\([0-9][0-9]*\).*/\1/p')
    [ -n "$want" ] || continue
    checked=$((checked + 1))
    if [ "$want" != "$actual" ]; then
        echo "FAIL $file:$line 断言=$want 实际=$actual（注册表改了，这里的字面量没跟着改）"
        bad=$((bad + 1))
    fi
done <<EOF
$(grep -rn "tool_registry_init()[[:space:]]*,[[:space:]]*[0-9]" tests/cases/*.bs)
EOF

echo "------------------------------"
echo "工具数同步: 实际=$actual 断言点=$checked 不符=$bad"
if [ "$bad" -ne 0 ]; then
    echo "RESULT: FAIL"
    exit 1
fi
if [ "$checked" -eq 0 ]; then
    echo "RESULT: FAIL（一个断言点都没有 —— 门在空转，不许读成绿）"
    exit 1
fi
echo "RESULT: PASS"
exit 0