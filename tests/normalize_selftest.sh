#!/usr/bin/env bash
# ================================================================
# 规范化器自检门禁：tests/llm_eval/normalize_bs.py 的保守规则必须还成立。
#
# 为什么单独成门：规范化会在编译前改模型输出（补末行 return、展开制表符），
# 它改错一次就可能把「本来就对」的程序改坏。自检案的期望值是手写的，
# 不是从实现里回读的。
# ================================================================
set -u
cd "$(dirname "$0")/.." || exit 1
out="$(python3 tests/llm_eval/normalize_bs.py --selftest 2>&1)"
rc=$?
printf '%s\n' "$out"
out2="$(python3 tests/llm_eval/api_hints.py --selftest 2>&1)"
rc2=$?
printf '%s\n' "$out2"
[ "$rc2" -ne 0 ] && rc="$rc2"
if [ "$rc" -eq 0 ]; then
    echo "RESULT: PASS"
else
    echo "RESULT: FAIL"
fi
exit "$rc"
