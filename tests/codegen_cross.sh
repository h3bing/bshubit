#!/bin/bash
# 代码生成交叉验证门禁: bscc --emit-c (C 后端) vs L4-domain/compiler/codegen.bs (BS 后端)
# 两侧对同一文件产出的 .c 逐字节比对, 并核对退出码/stdout/stderr
cd "$(dirname "$0")/.." || exit 1

BSCG="$(mktemp /tmp/bscg.XXXXXX)"
CA="$(mktemp /tmp/bscg.a.XXXXXX)"; CB="$(mktemp /tmp/bscg.b.XXXXXX)"
OA="$(mktemp /tmp/bscg.o1.XXXXXX)"; OB="$(mktemp /tmp/bscg.o2.XXXXXX)"
EA="$(mktemp /tmp/bscg.e1.XXXXXX)"; EB="$(mktemp /tmp/bscg.e2.XXXXXX)"
trap 'rm -f "$BSCG" "$CA" "$CB" "$OA" "$OB" "$EA" "$EB"' EXIT

if ! bin/bshost L4-domain/compiler/codegen.bs -o "$BSCG" >/dev/null 2>&1; then
    echo "代码生成交叉: 构建 codegen.bs 失败"
    exit 1
fi

# 语料: 全仓 .bs（排除 bootcompiler 自举层与 tests/fixtures 语法错误恢复用例）
# + tests/errors 负例（rc 路径覆盖）
FILES=$(find . -name '*.bs' \
    -not -path './bootcompiler/*' \
    -not -path './tests/fixtures/*' \
    -not -path './.git/*' | sed 's|^\./||' | sort)
FILES="$FILES tests/errors/countof_not_table.bs tests/errors/dangling_view_ret.bs tests/errors/mutability.bs tests/errors/null_view_arg.bs tests/errors/numeric_to_ptr.bs"

pass=0; fail=0; total=0; lexdiff=0
for f in $FILES; do
    [ -f "$f" ] || continue
    total=$((total + 1))
    bin/bscc "$f" --emit-c "$CA" --quiet >"$OA" 2>"$EA"; rc1=$?
    BSCODEGEN_IN="$f" BSCODEGEN_ROOT="$(pwd)" BSCODEGEN_OUT="$CB" "$BSCG" >"$OB" 2>"$EB"; rc2=$?
    bad=""
    [ "$rc1" != "$rc2" ] && bad="FAIL $f (rc $rc1 vs $rc2)"
    [ -z "$bad" ] && ! cmp -s "$OA" "$OB" && bad="FAIL $f (stdout 不一致)"
    if [ -z "$bad" ] && ! cmp -s "$EA" "$EB"; then
        # **语法/词法级诊断文本不在本门禁的逐字节契约里**（bug.md §78.14 同一条）。
        #
        # 本门禁的命题是「C 后端与 BS 后端**生成同一份 C**」—— 判据是那份 `.c`
        # 加两侧的**退出码**。对一个**解析就失败**的文件，没有 `.c` 可比，
        # 剩下的只有诊断文字，而两侧的**词法/语法级**诊断形状本来就不同
        # （C 侧给「码 + 消息 + 上下文行」，BS 侧给「文件:行:列」；
        # 语义级两侧逐字节相同，缺的是语法级那一族，见 §78.14）。
        # 处置与 sema_cross 同一处：退出码**严格判**，文本差异**印出来并单独计数**，
        # 不计入 fail。那个数是可盯的：补齐词法/语法级诊断之后它归零。
        if grep -q '\[E000[0-9]\]' "$EA" 2>/dev/null; then
            lexdiff=$((lexdiff+1))
            echo "NOTE $f (退出码一致，但**语法级**诊断文本不同 —— 已知缺口，不计入 fail)"
            diff "$EA" "$EB" | head -4 | sed 's/^/    /'
        else
            bad="FAIL $f (stderr 不一致)"
        fi
    fi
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

echo "代码生成交叉: pass=$pass fail=$fail total=$total 语法级诊断文本差异=$lexdiff（已知缺口，不计入 fail）"
[ "$fail" -eq 0 ] || exit 1
exit 0
