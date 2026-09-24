#!/bin/bash
# 失败路径差分门禁: 编译器的"坏输入"处理必须与 bscc 逐字节一致, 且绝不能把
# 长驻宿主打死（曾经 import 一个目录 → ftell 返回 LONG_MAX → arena OOM abort）。
# 这些用例都在临时目录里造, 不进仓库语料（不污染 scan 基线）。
cd "$(dirname "$0")/.." || exit 1
R="$(pwd)"
W=$(mktemp -d /tmp/bsfail.XXXXXX); trap 'rm -rf "$W"' EXIT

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
out=$(bin/bshost --root "$R" --run tests/cases/compile_pipe_drv.bs 2>&1); rc=$?
if [ "$rc" -eq 0 ]; then
    echo "FAIL 该用例应当失败（jit 镜像不能解析 exe 才链接的 tcc_* 符号）"; fail=$((fail+1))
elif printf '%s' "$out" | grep -q '编译错误 (0)'; then
    echo "FAIL 阶段失败仍报\"编译错误 (0)\""; fail=$((fail+1))
elif ! printf '%s' "$out" | grep -q 'jit 失败 (rc='; then
    echo "FAIL 缺少具名阶段错误: $(printf '%s' "$out" | tail -1)"; fail=$((fail+1))
else
    echo "OK   jit 失败具名: $(printf '%s' "$out" | tail -1)"; pass=$((pass+1))
fi

echo "[3] 坏输入后宿主仍可用（jit 与 exe 双路径不被单个坏文件打死）"
bin/bshost --root "$R" --run /tmp/no_such_file_xyz.bs >/dev/null 2>&1
r1=$?
bin/bshost --root "$R" --jit --string 'fn main() -> I32:
    return 9' >/dev/null 2>&1; r2=$?
if [ "$r1" -ge 128 ] || [ "$r2" != 9 ]; then
    echo "FAIL 坏输入后宿主状态异常 (rc=$r1, 后续 jit rc=$r2)"; fail=$((fail+1))
else
    echo "OK   坏输入返回 $r1, 同进程后续 jit 退出码 $r2"; pass=$((pass+1))
fi

echo "============================="
echo "失败路径门禁: pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
