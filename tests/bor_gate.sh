#!/usr/bin/env bash
# T-TOOL-BINTRACE 的判据门（tests/all_gates.sh 第 20 道）：
# 跑 tests/bshost_only_rebuild.sh，抽出**稳定判线** bor.<name> ok|fail，
# 与金标 tests/expected/bshost_only_rebuild.out 按**件名**逐行对表。
# 漂移精确红到件名（不再是 ok=6/7 的件数读数——那个会把「换了一件漂」和
# 「多漂一件」混成同一个数，bug.md §293 那族）。
# 金标 = 期望状态（ok=7 fail=0，四件交付件 + 定点 + 运行链 + jit 全绿）；
# 门红 = 提示哪件要重建。判线缺席也算红（「证据在、证人不在」不许折算成绿）。
cd "$(dirname "$0")/.." || exit 1
EXPECT=tests/expected/bshost_only_rebuild.out

out="$(bash tests/bshost_only_rebuild.sh 2>&1)"
rc=$?

got="$(printf '%s\n' "$out" | grep -E '^bor\.[a-z]+ (ok|fail)$')"
want="$(cat "$EXPECT" 2>/dev/null)"

# 金标自身不许有重复判线：重复行会让同一条判线重复匹配，掩盖「多一件漂移」
#（2026-12-27 合并实测：本地与远端各补了 bor.bsclient / bor.guimcp 两行，
#  金标出现两份同判线，逐行对表仍全绿 —— 正是 §118 那一族）。
dup="$(printf '%s\n' "$want" | grep -v '^[[:space:]]*$' | sort | uniq -d)"
if [ -n "$dup" ]; then
    printf 'FAIL bor: 金标有重复判线：%s\n' "$dup"
    exit 1
fi

if [ ! -f "$EXPECT" ]; then
    echo "FAIL bor_gate: 金标 $EXPECT 不存在（欠账）"
    exit 1
fi

fail=0
# 逐行对表：金标每一行都必须在实测里出现且状态一致；多出的行=判线漂移
while IFS= read -r line; do
    [ -z "$line" ] && continue
    if ! printf '%s\n' "$got" | grep -qxF "$line"; then
        echo "FAIL bor: $line"
        fail=$((fail+1))
    fi
done <<< "$want"

extra="$(printf '%s\n' "$got" | grep -vxF -f <(grep -v '^\s*$' "$EXPECT") || true)"
if [ -n "$extra" ]; then
    printf '%s\n' "$extra" | while IFS= read -r line; do echo "FAIL bor: 多出判线 $line"; done
    fail=$((fail + $(printf '%s\n' "$extra" | grep -c '')))
fi

# 脚本自身退出码非 0（判线全绿之外还有计数 fail）也要报——但计数与判线
# 必须一致：fail>0 而 bor 判线全绿 = 两套读数打架 = 判据自身坏
if [ "$fail" -eq 0 ] && [ "$rc" -ne 0 ]; then
    echo "FAIL bor: 判线全绿但脚本 rc=$rc（计数与判线不一致——判据自身坏）"
    exit 1
fi

if [ "$fail" -gt 0 ]; then
    echo "RESULT: FAIL（$fail 条判线不符；漂移件见上）"
    exit 1
fi
echo "RESULT: PASS（交付件重建按件名对表：$(printf '%s\n' "$got" | grep -c ' ok$')/$(printf '%s\n' "$got" | grep -c '') 全绿）"
