#!/bin/bash
# L5 编译管道交叉验证门禁: bscc --emit-c (基准) vs L5-pipe/compile_pipe.bs 注册表管道
# 语料级比对 .c 逐字节 + rc; 管道驱动自身附带同进程重编译稳定性校验 (rc=3 即失败)
cd "$(dirname "$0")/.." || exit 1

CPD="$(mktemp /tmp/cpd.XXXXXX)"
CA="$(mktemp /tmp/cpd.a.XXXXXX).c"
CB="$(mktemp /tmp/cpd.b.XXXXXX).c"
OA="$(mktemp /tmp/cpd.o1.XXXXXX)"; OB="$(mktemp /tmp/cpd.o2.XXXXXX)"
EA="$(mktemp /tmp/cpd.e1.XXXXXX)"; EB="$(mktemp /tmp/cpd.e2.XXXXXX)"
trap 'rm -f "$CPD" "$CA" "$CB" "$OA" "$OB" "$EA" "$EB"' EXIT

if ! bin/bshost tests/cases/compile_pipe_drv.bs -o "$CPD" >/dev/null 2>&1; then
    echo "编译管道交叉: 构建驱动失败"
    bin/bshost tests/cases/compile_pipe_drv.bs -o "$CPD" 2>&1 | head -8
    exit 1
fi

pass=0; fail=0; total=0
for f in $(find . -name '*.bs' -not -path './bootcompiler/*' \
        -not -path './tests/fixtures/*' -not -path './.git/*' | sed 's|^\./||' | sort); do
    total=$((total + 1))
    bin/bscc "$f" --emit-c "$CA" --quiet >"$OA" 2>"$EA"; rc1=$?
    CP_IN="$f" CP_ROOT="$(pwd)" CP_OUT="$CB" "$CPD" >"$OB" 2>"$EB"; rc2=$?
    bad=""
    [ "$rc1" != "$rc2" ] && bad="FAIL $f (rc $rc1 vs $rc2)"
    if [ -z "$bad" ] && [ "$rc1" = "0" ] && ! cmp -s "$CA" "$CB"; then
        bad="FAIL $f (.c 不一致)"
    fi
    if [ -n "$bad" ]; then
        echo "$bad"
        [ "$rc1" = "0" ] && [ "$rc2" = "0" ] && diff "$CA" "$CB" | head -8
        fail=$((fail + 1))
    else
        pass=$((pass + 1))
    fi
done

echo "编译管道交叉: pass=$pass fail=$fail total=$total"
[ "$fail" -eq 0 ] || exit 1
exit 0
