#!/bin/bash
# 失败路径差分门禁: 编译器的"坏输入"处理必须与 bscc 逐字节一致, 且绝不能把
# 长驻宿主打死（曾经 import 一个目录 → ftell 返回 LONG_MAX → arena OOM abort）。
# 这些用例都在临时目录里造, 不进仓库语料（不污染 scan 基线）。
cd "$(dirname "$0")/.." || exit 1
# ★WSL→Windows 互操作（2026-11-08 定，§291）：产物落**仓库内相对路径** +
#   `--root` 走 `wslpath -w`。与 `bshost_fixed_point.sh` 同一处方。
W=$(# ★2026-11-23（bug.md §412）：临时目录建在**仓库树内**是刻意的 ——
# bash 侧与 PE 侧必须看到同一个目录（`-o /tmp/...` 会落到 E:\tmp）。
# 但 `timeout` 杀进程时 EXIT trap 未必跑得成 ⇒ 被杀的那一遍会留下残壳，
# 而 `find . -name '*.bs'` 会把它当语料扫（实测 bshost_cross 语料里出现
# `tests/.gates_tmp.JdWB46/bsema.bs`）。⇒ 启动时先清旧残壳。
rm -rf tests/.gates_tmp.* 2>/dev/null || true
mktemp -d tests/.gates_tmp.XXXXXX); trap 'rm -rf "$W"' EXIT
R="$(pwd)"
if command -v wslpath >/dev/null 2>&1; then R="$(wslpath -w "$(pwd)")"; fi
# CP_* 要传给 PE 驱动件（compile_pipe_drv.bs），同样需登记 WSLENV 才可见。
export WSLENV=CP_IN:u:CP_ROOT:u:CP_OUT:u

if [ ! -x bin/bshost ] || [ ! -x bin/bscc ]; then echo "FAIL: bin/bshost 或 bin/bscc 不存在"; exit 1; fi

printf 'import "core.bs"\nfn main() -> I32:\n    return 0\n' > "$W/ok.bs"
printf 'import "no_such_module_xyz.bs"\nfn main() -> I32:\n    return 0\n' > "$W/imp_missing.bs"
printf 'import "tests"\nfn main() -> I32:\n    return 0\n' > "$W/imp_dir.bs"
printf 'import "/dev/tty"\nfn main() -> I32:\n    return 0\n' > "$W/imp_dev.bs"
printf 'fn main() -> I32:\n    let p: Ptr = 7 as Ptr\n    return 0\n' > "$W/sema_bad.bs"

pass=0; fail=0
diffcase() {   # 标签 文件
    local name="$1" f="$2"
    bin/bscc "$f" --check --quiet > "$W/c1" 2>&1; local r1=$?
    bin/bshost --root "$R" --check "$f" > "$W/c2" 2>&1; local r2=$?
    if [ "$r2" -ge 128 ]; then
        echo "FAIL $name: bshost 被信号杀死 (rc=$r2)"; fail=$((fail+1)); return
    fi
    if [ "$r1" != "$r2" ]; then
        echo "FAIL $name: 退出码 $r1 vs $r2"; fail=$((fail+1)); return
    fi
    if ! cmp -s "$W/c1" "$W/c2"; then
        echo "FAIL $name: stderr 不一致"; diff "$W/c1" "$W/c2" | head -6; fail=$((fail+1)); return
    fi
    echo "OK   $name （诊断逐字节同 bscc, rc=$r1）"; pass=$((pass+1))
}

echo "[1] 坏输入诊断差分"
diffcase "主文件不存在"     "$W/no_such_file.bs"
diffcase "主文件是目录"     "$W"
diffcase "导入模块不存在"   "$W/imp_missing.bs"
diffcase "导入目录"         "$W/imp_dir.bs"
diffcase "导入设备文件"     "$W/imp_dev.bs"
diffcase "普通语义错误"     "$W/sema_bad.bs"

echo "[2] 阶段失败必须具名（不再输出误导性的\"编译错误 (0)\"）"
# 本案原先断言「jit 阶段失败并输出 `jit 失败 (rc=`」—— 那是 bug.md §78.1 的
# **症状**（被编译的程序自己也调 `hub_tcc_*`，而宿主产物被 strip 后动态符号表
# 里一个 `tcc_*` 都没有），而那一格**已经被修好**：compile_pipe 的
# `cp_libtcc_link_jit` 补了符号登记，其回归门禁是 tests/cases/tcc_selfref.bs。
# 于是本案改为断言**今天真实存在的两类失败都具名**（判据不变：不许是 "(0)"）：
#   ① check 阶段失败 → `编译错误 (N):` 且 N > 0，附具名诊断
#   ② 写出阶段失败  → `写出失败: <路径>`
b2=0
o1=$(CP_IN="$W/sema_bad.bs" CP_ROOT="$R" CP_OUT="$W/o1.c" \
     bin/bshost --root "$R" --run tests/cases/compile_pipe_drv.bs 2>&1); r1=$?
if [ "$r1" -eq 0 ]; then
    echo "FAIL 语义错误输入应当失败 (rc=0)"; b2=$((b2+1))
elif printf '%s' "$o1" | grep -q '编译错误 (0)'; then
    echo "FAIL check 阶段失败仍报\"编译错误 (0)\""; b2=$((b2+1))
elif printf '%s' "$o1" | grep -qE '编译错误 \([1-9][0-9]*\):'; then
    echo "OK   check 阶段失败具名: $(printf '%s' "$o1" | head -1)"; pass=$((pass+1))
else
    echo "FAIL check 阶段失败缺少具名错误: $(printf '%s' "$o1" | head -1)"; b2=$((b2+1))
fi
o2=$(CP_IN="$W/ok.bs" CP_ROOT="$R" CP_OUT="/nonexistent_dir_xyz/o.c" \
     bin/bshost --root "$R" --run tests/cases/compile_pipe_drv.bs 2>&1); r2=$?
if [ "$r2" -eq 0 ]; then
    echo "FAIL 不可写的 CP_OUT 应当失败 (rc=0)"; b2=$((b2+1))
elif printf '%s' "$o2" | grep -q '写出失败:'; then
    echo "OK   写出阶段失败具名: $(printf '%s' "$o2" | head -1)"; pass=$((pass+1))
else
    echo "FAIL 写出阶段失败缺少具名错误: $(printf '%s' "$o2" | head -1)"; b2=$((b2+1))
fi
[ "$b2" -eq 0 ] || fail=$((fail+1))

echo "[3] 坏输入后宿主仍可用（jit 与 exe 双路径不被单个坏文件打死）"
bin/bshost --root "$R" --run "$W/no_such_file_xyz.bs" >/dev/null 2>&1
r1=$?
bin/bshost --root "$R" --jit --string 'fn main() -> I32:
    return 9' >/dev/null 2>&1; r2=$?
if [ "$r1" -ge 128 ] || [ "$r2" != 9 ]; then
    echo "FAIL 坏输入后宿主状态异常 (rc=$r1, 后续 jit rc=$r2)"; fail=$((fail+1))
else
    echo "OK   坏输入返回 $r1, 同进程后续 jit 退出码 $r2"; pass=$((pass+1))
fi

echo "[4] 没有 main 的 --run：专属诊断，不是递归进宿主 CLI"
# D-28：jsrc 里的 main(0,0) 曾解析到宿主自己的 main ⇒ 递归打印用法 rc=2。
printf 'fn helper() -> I32:\n    return 1\n' > "$W/nomain.bs"
o4=$(bin/bshost --root "$R" --run "$W/nomain.bs" 2>&1); r4=$?
if [ "$r4" -eq 0 ]; then
    echo "FAIL no-main 应当失败 (rc=0)"; fail=$((fail+1))
elif printf '%s' "$o4" | grep -q '用法: bshost'; then
    echo "FAIL no-main 递归进了宿主 CLI（打印用法）"; fail=$((fail+1))
elif printf '%s' "$o4" | grep -q '缺少入口 fn main'; then
    echo "OK   no-main 专属诊断: $(printf '%s' "$o4" | head -1)"; pass=$((pass+1))
else
    echo "FAIL no-main 诊断不可读: $(printf '%s' "$o4" | head -1)"; fail=$((fail+1))
fi

echo "============================="
echo "失败路径门禁: pass=$pass fail=$fail"
if [ "$fail" -eq 0 ]; then echo "RESULT: PASS"; else echo "RESULT: FAIL"; fi
[ "$fail" -eq 0 ]
