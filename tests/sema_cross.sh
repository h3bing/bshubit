#!/bin/bash
# 语义交叉验证门禁: bscc --check (C 语义器) vs L4-domain/compiler/sema.bs (BS 语义器)
# 两侧对同一文件逐字节比对 stderr/stdout 并核对退出码
cd "$(dirname "$0")/.." || exit 1

BSEMA="$(mktemp /tmp/bsema.XXXXXX)"
OUT1="$(mktemp /tmp/bsema.c.XXXXXX)"; OUT2="$(mktemp /tmp/bsema.bs.XXXXXX)"
ERR1="$(mktemp /tmp/bsema.cerr.XXXXXX)"; ERR2="$(mktemp /tmp/bsema.bserr.XXXXXX)"
trap 'rm -f "$BSEMA" "$OUT1" "$OUT2" "$ERR1" "$ERR2"' EXIT

if ! bin/bshost L4-domain/compiler/sema.bs -o "$BSEMA" >/dev/null 2>&1; then
    echo "语义交叉: 构建 sema.bs 失败"
    exit 1
fi

# 语料: 全仓 .bs（排除 bootcompiler 自举层与 tests/fixtures 语法错误恢复用例）
# + tests/errors 负例目录（错误恢复属语法器差异, 由 parser_cross 覆盖）
FILES=$(find . -name '*.bs' \
    -not -path './bootcompiler/*' \
    -not -path './tests/fixtures/*' \
    -not -path './.git/*' | sed 's|^\./||' | sort)
FILES="$FILES tests/errors/countof_not_table.bs tests/errors/dangling_view_ret.bs tests/errors/mutability.bs tests/errors/null_view_arg.bs tests/errors/numeric_to_ptr.bs"

pass=0; fail=0; total=0
for f in $FILES; do
    [ -f "$f" ] || continue
    total=$((total + 1))
    bin/bscc "$f" --check --quiet >"$OUT1" 2>"$ERR1"; rc1=$?
    BSSEMA_IN="$f" BSSEMA_ROOT="$(pwd)" "$BSEMA" >"$OUT2" 2>"$ERR2"; rc2=$?
    if [ "$rc1" -ne "$rc2" ]; then
        echo "FAIL $f (退出码 $rc1 vs $rc2)"
        fail=$((fail + 1))
    elif ! cmp -s "$ERR1" "$ERR2"; then
        echo "FAIL $f (stderr 不一致)"
        diff "$ERR1" "$ERR2" | head -6
        fail=$((fail + 1))
    elif ! cmp -s "$OUT1" "$OUT2"; then
        echo "FAIL $f (stdout 不一致)"
        diff "$OUT1" "$OUT2" | head -6
        fail=$((fail + 1))
    else
        pass=$((pass + 1))
    fi
done

echo "语义交叉: files=$total pass=$pass fail=$fail"
[ "$fail" -eq 0 ] || exit 1
exit 0
