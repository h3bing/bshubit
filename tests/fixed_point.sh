#!/bin/bash
# 二阶段定点检验: C-bscc 编译出 bscc1 → bscc1 编译出 bscc2 → 两者输出逐字节相等
# 语料级复验: bscc2 对全部可通过 --check 的 .bs 复现 C-bscc 的 --emit-c 输出
source "$(dirname "$0")/paths.sh"
cd "$(dirname "$0")/.." || exit 1

SRC=L4-domain/compiler/codegen.bs
B1="$(mktemp "$BSH_TEMP/fp.b1.XXXXXX")"; B2="$(mktemp "$BSH_TEMP/fp.b2.XXXXXX")"
T1="$(mktemp "$BSH_TEMP/fp.t1.XXXXXX")"
C1="$(mktemp "$BSH_TEMP/fp.c1.XXXXXX").c"; C2="$(mktemp "$BSH_TEMP/fp.c2.XXXXXX").c"
GA="$(mktemp "$BSH_TEMP/fp.ga.XXXXXX").c"; GB="$(mktemp "$BSH_TEMP/fp.gb.XXXXXX").c"
trap 'rm -f "$B1" "$B2" "$T1" "$C1" "$C2" "$GA" "$GB"' EXIT

echo "[1/4] C-bscc → bscc1"
bin/bshost "$SRC" -o "$B1" >/dev/null 2>&1 || { echo "FAIL: bscc1 构建失败"; exit 1; }

echo "[2/4] bscc1 自举编译 → codegen1.c; 管道内部 libtcc (check→c→exe) → bscc2"
BSCODEGEN_IN="$SRC" BSCODEGEN_ROOT="$(pwd)" BSCODEGEN_OUT="$C1" "$B1" >/dev/null 2>&1 \
    || { echo "FAIL: bscc1 自举编译失败"; exit 1; }
bin/bshost tests/cases/pipe_exe_tool.bs -o "$T1" >/dev/null 2>&1 \
    || { echo "FAIL: pipe_exe_tool 构建失败"; exit 1; }
CP_IN="$SRC" CP_ROOT="$(pwd)" CP_EXE="$B2" "$T1" >/dev/null 2>&1 \
    || { echo "FAIL: bscc2 内部 libtcc 编译失败"; exit 1; }

echo "[3/4] bscc2 自举编译 → codegen2.c, 定点比对"
BSCODEGEN_IN="$SRC" BSCODEGEN_ROOT="$(pwd)" BSCODEGEN_OUT="$C2" "$B2" >/dev/null 2>&1 \
    || { echo "FAIL: bscc2 自举编译失败"; exit 1; }
if ! cmp -s "$C1" "$C2"; then
    echo "FAIL: codegen1.c 与 codegen2.c 不一致"
    diff "$C1" "$C2" | head -8
    exit 1
fi

echo "[4/4] 语料复验: bscc2 ≡ C-bscc (--emit-c)"
pass=0; fail=0
for f in $(find . -name '*.bs' -not -path './attic/*' -not -path './bootcompiler/*' \
        -not -path './tests/fixtures/*' -not -path './.git/*' | sed 's|^\./||' | sort); do
    bin/bscc "$f" --emit-c "$GA" --quiet >/dev/null 2>&1 || continue
    BSCODEGEN_IN="$f" BSCODEGEN_ROOT="$(pwd)" BSCODEGEN_OUT="$GB" "$B2" >/dev/null 2>&1
    if cmp -s "$GA" "$GB"; then pass=$((pass+1)); else fail=$((fail+1)); echo "FAIL $f"; fi
done
echo "定点检验: fixed-point=OK corpus_pass=$pass corpus_fail=$fail"
[ "$fail" -eq 0 ] || exit 1
exit 0
