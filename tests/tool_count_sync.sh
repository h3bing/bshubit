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
#   2) `tests/cases/*.bs` 里每一处**写死工具数**的断言与真实值相等 —— 两类写法都算：
#      `tool_registry_init(), <数>` 与 `agent_tool_count() == <数>`。
#      ★第二类是 2026-12-20 补的：18→19 那次它**完全没被这道门拦住**（见下面那段注释）。
# 不判：`tool_registry_init()` 不带数的调用（那是「初始化」不是「断言」）、
#      `agent_tool_count()` 不带比较的调用（那是读数不是断言）。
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

# ★2026-12-20 补第二类断言点（`agent_tool_count() == <数>`）。
#   上一版**只认 `tool_registry_init(), <数>` 一种写法**，而本仓五个用例里
#   （agent_bench / agent_cancel / agent_plan / agent_sched）断言工具数用的是
#   `agent_tool_count() == 18` —— 于是 18→19 那次改动**一道都没被这道门拦住**，
#   漂移一路活到全量回归才红（正是 §346 那一族的原样复发）。
#   「量具对它自己要抓的那个形状失明」在本仓已不是第一次（§207 的 `[a-z_]` 漏数字）。
#   现在两类写法都算断言点，且**任一类为零都判红**（不许靠另一类凑数读成绿）。
checked=0; bad=0; nA=0; nB=0
while IFS= read -r hit; do
    [ -n "$hit" ] || continue
    file=${hit%%:*}
    rest=${hit#*:}
    line=${rest%%:*}
    want=$(printf '%s\n' "$hit" | sed -n 's/.*tool_registry_init()[[:space:]]*,[[:space:]]*\([0-9][0-9]*\).*/\1/p')
    kind=A
    if [ -z "$want" ]; then
        want=$(printf '%s\n' "$hit" | sed -n 's/.*agent_tool_count()[[:space:]]*==[[:space:]]*\([0-9][0-9]*\).*/\1/p')
        kind=B
    fi
    [ -n "$want" ] || continue
    if [ "$kind" = A ]; then nA=$((nA + 1)); else nB=$((nB + 1)); fi
    checked=$((checked + 1))
    if [ "$want" != "$actual" ]; then
        echo "FAIL $file:$line 断言=$want 实际=$actual（注册表改了，这里的字面量没跟着改）"
        bad=$((bad + 1))
    fi
done <<EOF
$(grep -rn "tool_registry_init()[[:space:]]*,[[:space:]]*[0-9]" tests/cases/*.bs)
$(grep -rn "agent_tool_count()[[:space:]]*==[[:space:]]*[0-9]" tests/cases/*.bs)
EOF

if [ "$nA" -eq 0 ] || [ "$nB" -eq 0 ]; then
    echo "FAIL 断言点分类有一类为空（tool_registry_init 写法=$nA，agent_tool_count 写法=$nB）"
    echo "     —— 一类写法整体消失，要么是写法换了（门要跟着改），要么是这道门又瞎了一类"
    echo "RESULT: FAIL"
    exit 1
fi

# ★第三类：先把 `tool_registry_init()` 的返回值存进变量，再拿变量比
#   （`let n: I32 = tool_registry_init()` … `chk(n == 18, 1)`，tc_tool_mail 就是这个写法）。
#   18→19 那次它同样没被拦住 —— 前两类是逐行的字面量形状，这一类跨了两行，
#   只能先找出「哪个变量接了 init 的返回值」，再去找那个变量的比较行。
nC=0
for f in tests/cases/*.bs; do
    [ -f "$f" ] || continue
    vars=$(sed -n 's/.*let[[:space:]]\+\([A-Za-z_][A-Za-z0-9_]*\)[^=]*=[[:space:]]*tool_registry_init().*/\1/p' "$f")
    [ -n "$vars" ] || continue
    for v in $vars; do
        while IFS= read -r hit; do
            [ -n "$hit" ] || continue
            line=${hit%%:*}
            want=$(printf '%s\n' "$hit" | sed -n "s/.*$v[[:space:]]*==[[:space:]]*\([0-9][0-9]*\).*/\1/p")
            [ -n "$want" ] || continue
            nC=$((nC + 1))
            checked=$((checked + 1))
            if [ "$want" != "$actual" ]; then
                echo "FAIL $f:$line 断言=$want 实际=$actual（变量 $v 接的是 tool_registry_init 的返回值）"
                bad=$((bad + 1))
            fi
        done <<EOF
$(grep -n "$v[[:space:]]*==[[:space:]]*[0-9]" "$f")
EOF
    done
done
if [ "$nC" -eq 0 ]; then
    echo "FAIL 第三类断言点（变量接 tool_registry_init 返回值）为 0"
    echo "     —— 写法整体消失要么是换了写法（门要跟着改），要么是这道门又瞎了一类"
    echo "RESULT: FAIL"
    exit 1
fi

echo "------------------------------"
echo "工具数同步: 实际=$actual 断言点=$checked（init $nA + count $nB + 变量 $nC）不符=$bad"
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