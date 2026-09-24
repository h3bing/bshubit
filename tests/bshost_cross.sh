#!/bin/bash
# bshost 主力化交叉门禁: bshost 封装（L6）与 bscc（C 引导器）对同一语料:
#   1) --check: 退出码 + stderr（诊断全文）逐字节一致
#   2) --emit-c: 产出 C 逐字节一致（含 import 闭包 + 预lude）
#   3) 运行时: bscc --run（落盘 exe）与 bshost --run（进程内 jit）stdout +
#      退出码一致 —— 直接盯住"同一 AST 过两次 codegen"这类折叠失稳缺陷
# 语料与 sema_cross 相同（全仓 .bs, 排除 bootcompiler 与 fixtures, 附 errors 负例）
cd "$(dirname "$0")/.." || exit 1

if [ ! -x bin/bshost ]; then
    echo "bshost 交叉: bin/bshost 不存在, 先构建"
    exit 1
fi

FILES=$(find . -name '*.bs' \
    -not -path './bootcompiler/*' \
    -not -path './tests/fixtures/*' \
    -not -path './.git/*' | sed 's|^\./||' | sort)
FILES="$FILES tests/errors/countof_not_table.bs tests/errors/dangling_view_ret.bs tests/errors/mutability.bs tests/errors/null_view_arg.bs tests/errors/numeric_to_ptr.bs"

pass=0; fail=0; total=0; cpass=0; cfail=0; ctotal=0
E1=$(mktemp); E2=$(mktemp); C1=$(mktemp); C2=$(mktemp)
R1=$(mktemp); R2=$(mktemp)
trap 'rm -f "$E1" "$E2" "$C1" "$C2" "$R1" "$R2"' EXIT
for f in $FILES; do
    [ -f "$f" ] || continue
    # 1) check
    total=$((total + 1))
    bin/bscc "$f" --check --quiet >/dev/null 2>"$E1"; r1=$?
    bin/bshost --check "$f" >/dev/null 2>"$E2"; r2=$?
    if [ "$r1" -ne "$r2" ]; then
        echo "FAIL $f (check 退出码 $r1 vs $r2)"; fail=$((fail+1))
    elif ! cmp -s "$E1" "$E2"; then
        echo "FAIL $f (check stderr 不一致)"; diff "$E1" "$E2" | head -6; fail=$((fail+1))
    else
        pass=$((pass+1))
    fi
    # 2) emit-c
    bin/bscc "$f" --emit-c "$C1" >/dev/null 2>&1; r1=$?
    bin/bshost --emit-c -o "$C2" "$f" >/dev/null 2>&1; r2=$?
    if [ "$r1" -ne 0 ] || [ "$r2" -ne 0 ]; then
        if [ "$r1" -ne "$r2" ]; then
            echo "FAIL $f (emit-c 失败码不一致 $r1 vs $r2)"; cfail=$((cfail+1))
        else
            cpass=$((cpass+1))   # 双侧同败 = 一致
        fi
    else
        ctotal=$((ctotal + 1))
        if ! cmp -s "$C1" "$C2"; then
            echo "FAIL $f (emit-c 字节不一致)"; diff "$C1" "$C2" | head -4; cfail=$((cfail+1))
        else
            cpass=$((cpass+1))
        fi
    fi
done
# 3) 运行时交叉: 基线 = 有期望输出的门禁语料（离线、确定性）
#    其余 tests/cases/*.bs 是开发探针, 输出含指针地址(ASLR)/实时网络,
#    两次运行自身都不一致, 不构成差分基准; 另有 pipe 驱动在 jit 下
#    需 tcc_* 外部符号（exe 才链接 -ltcc）, 亦不适用。
npass=0; nfail=0; ntotal=0
for f in tests/cases/*.bs; do
    [ -f "$f" ] || continue
    [ -f "tests/expected/$(basename "$f" .bs).out" ] || continue
    ntotal=$((ntotal + 1))
    timeout 60 bin/bscc "$f" --run --quiet >"$R1" 2>/dev/null; r1=$?
    timeout 60 bin/bshost --run "$f"       >"$R2" 2>/dev/null; r2=$?
    if [ "$r1" -ne "$r2" ]; then
        echo "FAIL $f (运行退出码 $r1 vs $r2)"; nfail=$((nfail+1))
    elif ! cmp -s "$R1" "$R2"; then
        echo "FAIL $f (运行输出不一致)"; diff "$R1" "$R2" | head -4; nfail=$((nfail+1))
    else
        npass=$((npass+1))
    fi
done
echo "============================="
echo "bshost 交叉: check pass=$pass fail=$fail total=$total | emit-c pass=$cpass fail=$cfail | 运行 pass=$npass fail=$nfail total=$ntotal"
[ "$fail" -eq 0 ] && [ "$cfail" -eq 0 ] && [ "$nfail" -eq 0 ]
