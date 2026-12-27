#!/bin/bash
# 语法交叉验证门禁: bscc --emit-ast (C 递归下降语法器) vs L4-domain/compiler/parser.bs
# 两侧对同一文件逐字节比对 AST 导出树, 并核对退出码 (树在有错误时仍须一致打印)
source "$(dirname "$0")/paths.sh"
cd "$(dirname "$0")/.." || exit 1

BSPARSE="$(mktemp "$BSH_TEMP/bsparse.XXXXXX")"
# ★残壳清单要列**全**（2026-11-22）：下面每轮写出去的是 `$BSPARSE.c` 与 `$BSPARSE.bs`
#   两份（AST 导出文本），而旧 trap 只删 `$BSPARSE` 本身 —— 两份残壳留在 `.temp/`
#   里，被 `sema_cross` 的 `find . -name '*.bs'` 当语料扫，两份编译器的诊断还**不一样**
#   （残壳是 AST dump 文本，根本不是 BS 源）⇒ 假红。同轮实测 `.temp/bsparse.*.bs`
#   两道 FAIL。已存在的残壳由本次清理（见下）。
trap 'rm -f "$BSPARSE" "$BSPARSE.c" "$BSPARSE.bs"' EXIT

if ! bin/bshost L4-domain/compiler/parser.bs -o "$BSPARSE" >/dev/null 2>&1; then
    echo "语法交叉: 构建 parser.bs 失败"
    exit 1
fi

FILES=(
    tests/fixtures/parse_edge.bs
    L1-base/hub_ptr.bs
    L4-domain/compiler/lexcore.bs
    L4-domain/compiler/lexer.bs
    L4-domain/compiler/parser.bs
    L2-structure/hub_buffer.bs
    L2-structure/hub_fmt.bs
    L4-domain/network/hub_sse.bs
    L5-pipe/net_pipe.bs
    L5-pipe/doc_pipe.bs
    tests/cases/static_table.bs
    # 长字面量回归：AST dump 同样必须走完整串（str_val），
    # 否则 C 侧停在 4095、BS 侧全文（bug.md §262）。
    tests/cases/long_string.bs
    plans/gap_todo.bs
)

pass=0; fail=0; total=0
for f in "${FILES[@]}"; do
    # ★与 `lexer_cross.sh` 同一条规则（§297）：手写固定清单里缺一份 = 门禁覆盖面自己缩水 ⇒ 红。
    #   旧写法 `echo SKIP; continue`，实测把三份改名后仍读 `files=9 pass=9 fail=0` + `RESULT: PASS`。
    [ -f "$f" ] || { echo "FAIL 清单里的语料不存在: $f（固定清单少一份 = 门禁覆盖面自己缩水）"; fail=$((fail + 1)); continue; }
    total=$((total + 1))
    bin/bscc "$f" --emit-ast - >"$BSPARSE.c" 2>/dev/null; rc1=$?
    BSPARSE_IN="$f" "$BSPARSE" >"$BSPARSE.bs" 2>/dev/null; rc2=$?
    if [ "$rc1" -ne "$rc2" ]; then
        echo "FAIL $f (退出码 $rc1 vs $rc2)"
        fail=$((fail + 1))
    elif ! cmp -s "$BSPARSE.c" "$BSPARSE.bs"; then
        echo "FAIL $f (AST 不一致)"
        diff "$BSPARSE.c" "$BSPARSE.bs" | head -8
        fail=$((fail + 1))
    else
        pass=$((pass + 1))
    fi
done

echo "语法交叉: files=$total pass=$pass fail=$fail"
[ "$fail" -eq 0 ] || exit 1

# AST→hub_ir 确定性: 同文件两次规范序列化 hex 必须逐字节一致
IRFILES=(tests/fixtures/parse_edge.bs tests/cases/static_table.bs L4-domain/compiler/parser.bs)
irpass=0; irfail=0; irrun=0
for f in "${IRFILES[@]}"; do
    # ★旧写法是**连一句都不印**的 `[ -f "$f" ] || continue`，而收尾那行印的是
    #   `${#IRFILES[@]}` —— **声明数**而不是处理数。实测（§297）：把三份全换成不存在的路径，
    #   读数仍是 `IR 序列化确定性: files=3 pass=0 fail=0` + `RESULT: PASS`、rc=0，
    #   即「一份没跑」被写成了「三份里过了零份但没人说」的形状。⇒ 缺件必红 + `files=` 改印处理数。
    [ -f "$f" ] || { echo "FAIL IR 清单里的夹具不存在: $f"; irfail=$((irfail + 1)); continue; }
    irrun=$((irrun + 1))
    BSPARSE_IR=1 BSPARSE_IN="$f" "$BSPARSE" >"$BSH_TEMP/pzir1.$$" 2>/dev/null; r1=$?
    BSPARSE_IR=1 BSPARSE_IN="$f" "$BSPARSE" >"$BSH_TEMP/pzir2.$$" 2>/dev/null; r2=$?
    if [ "$r1" -ne "$r2" ] || ! cmp -s "$BSH_TEMP/pzir1.$$" "$BSH_TEMP/pzir2.$$" || [ ! -s "$BSH_TEMP/pzir1.$$" ]; then
        echo "FAIL IR $f (序列化不确定)"
        irfail=$((irfail + 1))
    else
        irpass=$((irpass + 1))
    fi
    rm -f "$BSH_TEMP/pzir1.$$" "$BSH_TEMP/pzir2.$$"
done
# ★原先这里先 `[ "$irfail" -eq 0 ] || exit 1` 再打印 —— 红的时候那句「IR 序列化确定性: …」
#   根本不会出现，`all_gates` 只收到一个 rc=1（§277 同族：判据拒绝说出它看见了什么）。
echo "IR 序列化确定性: files=$irrun/${#IRFILES[@]} pass=$irpass fail=$irfail"
# ★两段都必须**真的处理过东西**（§300，同 `lexer_cross`：此前这两道交叉门没有这条护栏，
#   清空清单 ⇒ `fail=0` 而 `files=0/0` ⇒ 绿）。★`total` 是 AST 段、`irrun` 是 IR 段。
if [ "$fail" -eq 0 ] && [ "$irfail" -eq 0 ] && [ "$total" -gt 0 ] && [ "$irrun" -gt 0 ]; then
    echo "RESULT: PASS"
    exit 0
fi
echo "RESULT: FAIL"
exit 1
