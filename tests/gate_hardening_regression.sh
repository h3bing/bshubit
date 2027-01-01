#!/usr/bin/env bash
# 隔离回归：验证 all_gates 预检、fixed_point 调度、scan NUL 接线及 sfx 无 Python 判红。
# 仅复制入口与 paths.sh；所有编译器/调度器均以日志桩件替代，不执行真实仓内门禁。
set -u

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BASH_BIN="$(command -v bash)"
F="$(mktemp -d)"
trap 'rm -rf "$F"' EXIT

mkdir -p "$F/config" "$F/tests" "$F/bin" "$F/L4-domain/compiler" "$F/tests/cases" "$F/tests/errors"
printf 'TEMP_DIR=.temp\nBIN_DIR=bin\n' > "$F/config/paths.conf"
cp "$ROOT/tests/paths.sh" "$F/tests/paths.sh"
cp "$ROOT/tests/all_gates.sh" "$ROOT/tests/fixed_point.sh" \
   "$ROOT/tests/scan.sh" "$ROOT/tests/sfx_gate.sh" "$F/tests/"
cp "$ROOT/L4-domain/compiler/codegen.bs" "$F/L4-domain/compiler/codegen.bs"
cp "$ROOT/tests/cases/pipe_exe_tool.bs" "$F/tests/cases/pipe_exe_tool.bs"
cp "$ROOT/tests/errors/mutability.bs" "$F/tests/errors/mutability.bs"

fail=0
check() { # check <description> <grep-options-and-pattern...>
    local what="$1"; shift
    if ! grep "$@" "$OUT" >/dev/null; then
        echo "REGRESSION FAIL: $what"
        echo "---- output ----"; cat "$OUT"; echo "------------------"
        fail=1
    fi
}
check_rc() { # check_rc <description> <expected-zero|nonzero>
    if [ "$2" = "zero" ] && [ "$RC" -ne 0 ]; then
        echo "REGRESSION FAIL: $1 (rc=$RC)"; cat "$OUT"; fail=1
    elif [ "$2" = "nonzero" ] && [ "$RC" -eq 0 ]; then
        echo "REGRESSION FAIL: $1 unexpectedly passed"; cat "$OUT"; fail=1
    fi
}
check_absent() { # check_absent <description> <fixed-string>
    if grep -F "$2" "$OUT" >/dev/null; then
        echo "REGRESSION FAIL: $1 (unexpected: $2)"; cat "$OUT"; fail=1
    fi
}
check_in() { # check_in <description> <file> <grep-options-and-pattern...>
    local what="$1"; shift
    local file="$1"; shift
    if ! grep "$@" "$file" >/dev/null; then
        echo "REGRESSION FAIL: $what"
        echo "---- $file ----"; cat "$file"; echo "------------------"
        fail=1
    fi
}
# ---- 1. all_gates：正数预算、选择集隔离、整表预检 ----
AG="$F/all_gates"
mkdir -p "$AG/tests" "$AG/config" "$AG/bin"
cp "$ROOT/tests/all_gates.sh" "$ROOT/tests/paths.sh" "$AG/tests/"
printf 'TEMP_DIR=.temp\nBIN_DIR=bin\n' > "$AG/config/paths.conf"
: > "$AG/gate.log"; : > "$AG/timeout.log"
default_entries="$(sed -n 's/^  "\([^"]*\)"$/\1/p' "$ROOT/tests/all_gates.sh")"
if [ -z "$default_entries" ]; then
    echo "REGRESSION FAIL: all_gates 默认清单解析为空"; fail=1
fi
default_count=$(printf '%s\n' "$default_entries" | grep -c '^')
header_count=$(grep -c '^#   [A-Za-z0-9_]*\.sh ' "$ROOT/tests/all_gates.sh")
if [ "$default_count" -eq 0 ] || [ "$default_count" -ne "$header_count" ]; then
    echo "REGRESSION FAIL: all_gates 表头与数组条目数不一致（header=$header_count array=$default_count）"
    fail=1
fi
while IFS= read -r entry; do
    [ -n "$entry" ] || continue
    gate="${entry%%:*}"
    budget="${entry##*:}"
    header_budget="$(sed -n "s|^#   $gate .*〔上限 \([0-9]*\) 秒〕.*\$|\1|p" "$ROOT/tests/all_gates.sh")"
    if [ "$header_budget" != "$budget" ]; then
        echo "REGRESSION FAIL: all_gates 预算不一致: $gate header=$header_budget array=$budget"
        fail=1
    fi
    {
        printf '#!/bin/bash\nprintf "GATE %s\\n" %q >> %q\n' "$gate" "$gate" "$AG/gate.log"
        printf "echo 'RESULT: PASS'\n"
    } > "$AG/tests/$gate"
    chmod +x "$AG/tests/$gate"
done <<< "$default_entries"
# 全量选择测试只取门名，不取脚本正文；三个仅全量门也必须有可用桩件。
for gate in codegen_cross.sh bshost_cross.sh compile_pipe_cross.sh; do
    {
        printf '#!/bin/bash\nprintf "GATE %s\\n" %q >> %q\n' "$gate" "$gate" "$AG/gate.log"
        printf "echo 'RESULT: PASS'\n"
    } > "$AG/tests/$gate"
    chmod +x "$AG/tests/$gate"
done

cat > "$AG/bin/timeout" <<'EOF'
#!/bin/bash
printf '%s\n' "$*" >> "$TIMEOUT_LOG"
while [ "${1-}" = "-k" ] || [ "${1-}" = "-n" ]; do shift 2; done
if [ "${1-}" = "--" ]; then shift; fi
if printf '%s' "${1-}" | grep -Eq '^[0-9]+$'; then shift; fi
exec "$@"
EOF
chmod +x "$AG/bin/timeout"

(
    cd "$AG"
    PATH="$AG/bin:$PATH" GATE_LOG="$AG/gate.log" TIMEOUT_LOG="$AG/timeout.log" \
        bash tests/all_gates.sh --full --gate=scan.sh
) > "$F/run.ag_scan" 2>&1
RC=$?; OUT="$F/run.ag_scan"
check_rc "all_gates 选中的 scan.sh 正常通过" zero
# all_gates 只把门禁 stdout 在失败时回显，门是否真的被执行要看桩件日志；
# 预算也只出现在 TIMEOUT_LOG 里。
check_in "只执行选中门" "$AG/gate.log" -F 'GATE scan.sh'
check_in "scan 预算=720" "$AG/timeout.log" -F -e '-k 10 720 bash tests/scan.sh'
if [ "$(wc -l < "$AG/gate.log")" -ne 1 ]; then
    echo "REGRESSION FAIL: 选择集外仍有门被执行"; cat "$AG/gate.log"; fail=1
fi

for gate in codegen_cross.sh bshost_cross.sh compile_pipe_cross.sh; do
    : > "$AG/gate.log"; : > "$AG/timeout.log"
    (
        cd "$AG"
        PATH="$AG/bin:$PATH" GATE_LOG="$AG/gate.log" TIMEOUT_LOG="$AG/timeout.log" \
            bash tests/all_gates.sh --full --gate="$gate"
    ) > "$F/run.ag_$gate" 2>&1
    RC=$?; OUT="$F/run.ag_$gate"
    check_rc "$gate 有正数预算" zero
    check_in "$gate 只运行自身" "$AG/gate.log" -F "GATE $gate"
    if [ "$(wc -l < "$AG/gate.log")" -ne 1 ]; then
        echo "REGRESSION FAIL: $gate 选择集外仍有门被执行"; cat "$AG/gate.log"; fail=1
    fi
    case "$gate" in
        codegen_cross.sh) check_in "codegen 预算" "$AG/timeout.log" -F -e '-k 10 3060 bash tests/codegen_cross.sh' ;;
        bshost_cross.sh)  check_in "bshost 预算" "$AG/timeout.log" -F -e '-k 10 6300 bash tests/bshost_cross.sh' ;;
        compile_pipe_cross.sh) check_in "compile_pipe 预算" "$AG/timeout.log" -F -e '-k 10 2700 bash tests/compile_pipe_cross.sh' ;;
    esac
done

sed -i 's/"codegen_cross.sh:代码生成交叉:3060"/"codegen_cross.sh:代码生成交叉:bad"/' "$AG/tests/all_gates.sh"
: > "$AG/gate.log"; : > "$AG/timeout.log"
(
    cd "$AG"
    PATH="$AG/bin:$PATH" GATE_LOG="$AG/gate.log" TIMEOUT_LOG="$AG/timeout.log" \
        bash tests/all_gates.sh --full --gate=scan.sh
) > "$F/run.ag_invalid" 2>&1
RC=$?; OUT="$F/run.ag_invalid"
check_rc "非法 full-only 上限必须整表拒绝" nonzero
check "预检报告预算非法" -F '上限不是非负整数'
if [ -s "$AG/gate.log" ] || [ -s "$AG/timeout.log" ]; then
    echo "REGRESSION FAIL: 预检失败前仍有门或 timeout 被执行"; fail=1
fi

# ---- 2. fixed_point：xargs 非零退出与空结果不得判绿 ----
FP="$F/fixed_point"
mkdir -p "$FP/tests" "$FP/config" "$FP/bin" "$FP/L4-domain/compiler" "$FP/tests/cases"
cp "$ROOT/tests/fixed_point.sh" "$ROOT/tests/paths.sh" "$FP/tests/"
cp "$ROOT/L4-domain/compiler/codegen.bs" "$FP/L4-domain/compiler/codegen.bs"
cp "$ROOT/tests/cases/pipe_exe_tool.bs" "$FP/tests/cases/pipe_exe_tool.bs"
printf 'TEMP_DIR=.temp\nBIN_DIR=bin\n' > "$FP/config/paths.conf"
cat > "$FP/bin/bshost" <<'EOF'
#!/bin/bash
if [ "${1-}" = "-o" ]; then exit 1; fi
# -o 形式：把自身复制为目标可执行文件，形成隔离自举链。
if [ "${2-}" = "-o" ]; then cp "$0" "$3"; exit 0; fi
# bscc1/bscc2 自举档：把 `codegen` 写进 BSCODEGEN_OUT，让定点比对两档读
# 到内容相同的两份 C 文件（否则 C1/C2 根本不存在，cmp 直接判「不一致」）。
if [ -n "${BSCODEGEN_OUT:-}" ]; then echo codegen > "$BSCODEGEN_OUT"; exit 0; fi
# pipe_exe_tool 档（内部 libtcc）：把自身复制成 CP_EXE，充当 bscc2。
if [ -n "${CP_EXE:-}" ]; then cp "$0" "$CP_EXE"; chmod +x "$CP_EXE"; exit 0; fi
exit 0
EOF
cat > "$FP/bin/bscc" <<'EOF'
#!/bin/bash
exit 0
EOF
cat > "$FP/bin/xargs" <<'EOF'
#!/bin/bash
printf 'xargs %s\n' "$*" >> "$XARGS_LOG"
if [ "${XARGS_MODE:-}" = "fail" ]; then exit 123; fi
exit 0
EOF
chmod +x "$FP/bin/bshost" "$FP/bin/bscc" "$FP/bin/xargs"

: > "$FP/xargs_fail.log"
(
    cd "$FP"
    PATH="$FP/bin:$PATH" XARGS_MODE=fail XARGS_LOG="$FP/xargs_fail.log" \
        bash tests/fixed_point.sh
) > "$F/run.fp_fail" 2>&1
RC=$?; OUT="$F/run.fp_fail"
check_rc "fixed_point 调度器非零退出即失败" nonzero
check "fixed_point 报告调度失败" -F 'FAIL: fixed-point 语料调度失败'
check_absent "调度失败不得输出成功摘要" 'fixed-point=OK'

: > "$FP/xargs_empty.log"
(
    cd "$FP"
    PATH="$FP/bin:$PATH" XARGS_MODE=empty XARGS_LOG="$FP/xargs_empty.log" \
        bash tests/fixed_point.sh
) > "$F/run.fp_empty" 2>&1
RC=$?; OUT="$F/run.fp_empty"
check_rc "fixed_point 空语料必须失败" nonzero
check "fixed_point 报告空语料" -F '语料列表为空'
check_absent "空语料不得输出成功摘要" 'fixed-point=OK'

# ---- 3. scan：显式含空格目录 + 真实换行文件名 + st/out 索引接线 ----
SC="$F/scan"
mkdir -p "$SC/tests" "$SC/config" "$SC/bin" "$SC/tests/errors" "$SC/L1-base/space dir"
cp "$ROOT/tests/scan.sh" "$ROOT/tests/paths.sh" "$SC/tests/"
cp "$ROOT/tests/errors/mutability.bs" "$SC/tests/errors/mutability.bs"
printf 'TEMP_DIR=.temp\nBIN_DIR=bin\n' > "$SC/config/paths.conf"
# 第一个含空格；第二个含真实 LF，两者都必须作为 NUL 清单记录中的完整路径。
: > "$SC/L1-base/space dir/one space.bs"
: > "$SC/L1-base/space dir/$(printf 'two\nline.bs')"
cat > "$SC/bin/bscc" <<'EOF'
#!/bin/bash
if [ "${1-}" = "tests/errors/mutability.bs" ]; then
    # scan.sh 的负对照判据是行首两空格 + path:line:col: 的可数诊断；桩件必须真的给出一条。
    printf '  tests/errors/mutability.bs:1:1: controlled diagnostic\n' >&2
    exit 1
fi
# 只记录被检查文件的路径（NUL 分隔）：负对照与 --check 调用分开，方便按 arg 数核对。
printf '%s\0' "$1" >> "$BSCC_LOG"
exit 0
EOF
chmod +x "$SC/bin/bscc"
(
    cd "$SC"
    BSCC="$SC/bin/bscc" BSCC_LOG="$SC/compiler_args.log" \
        bash tests/scan.sh 'L1-base/space dir'
) > "$F/run.scan" 2>&1
RC=$?; OUT="$F/run.scan"
check_rc "scan 含空格/换行路径用例通过" zero
check "files=2" -F 'files=2'
check "clean=2" -F 'clean=2'
check "total_errors=0" -F 'total_errors=0'
mapfile -d '' -t args < "$SC/compiler_args.log"
found=0
if [ "${#args[@]}" -ne 2 ]; then
    echo "REGRESSION FAIL: scan 清单未保留两个独立文件"; cat "$OUT"; fail=1
fi
for arg in "${args[@]}"; do
    if [ "$arg" = "L1-base/space dir/one space.bs" ] || \
       [ "$arg" = "L1-base/space dir/$(printf 'two\nline.bs')" ]; then found=$((found+1)); fi
done
[ "$found" -eq 2 ] || { echo "REGRESSION FAIL: scan argv 缺路径 (found=$found)"; fail=1; }

# 调度器在写完部分产物后失败时，后续汇总可能恰好“全绿”；入口仍必须显式判红。
: > "$SC/xargs_fail.log"
cat > "$SC/bin/xargs" <<'EOF'
#!/bin/bash
printf 'xargs stub\n' >> "$XARGS_LOG"
echo 'xargs stub'
exit 123
EOF
cat > "$SC/bin/timeout" <<'EOF'
#!/bin/bash
# scan.sh 的调用形如 `timeout 120 "$BSCC" ...`；桩件先吃掉数字再 exec 真正的被测件。
if printf '%s' "${1-}" | grep -Eq '^[0-9]+$'; then shift; fi
exec "$@"
EOF
chmod +x "$SC/bin/xargs" "$SC/bin/timeout"
: > "$SC/compiler_fail_args.log"
(
    cd "$SC"
    PATH="$SC/bin:$PATH" SCAN_JOBS=1 BSCC="$SC/bin/bscc" BSCC_LOG="$SC/compiler_fail_args.log" \
        XARGS_LOG="$SC/xargs_fail.log" bash tests/scan.sh 'L1-base/space dir'
) > "$F/run.scan_xargs_fail" 2>&1
RC=$?; OUT="$F/run.scan_xargs_fail"
check_rc "scan 调度器非零退出必须失败" nonzero
check "scan 调度器桩已执行" -F 'xargs stub'
check "scan 调度器失败明确 FAIL" -F 'RESULT: FAIL'
check_absent "scan 调度器失败不得 PASS" 'RESULT: PASS'

# ---- 4. sfx_gate：两个无 Python 分支必须同时计 fail，最终 FAIL 且非零 ----
SX="$F/sfx_no_python"
mkdir -p "$SX/tests" "$SX/config" "$SX/bin" "$SX/no-python-bin"
cp "$ROOT/tests/sfx_gate.sh" "$ROOT/tests/paths.sh" "$SX/tests/"
printf 'TEMP_DIR=.temp\nBIN_DIR=bin\n' > "$SX/config/paths.conf"
cat > "$SX/bin/bshost" <<'EOF'
#!/bin/bash
if [ "${2-}" = "-o" ]; then cp "$0" "$3"; exit 0; fi
exit 1
EOF
cat > "$SX/bin/sfxstub" <<'EOF'
#!/bin/bash
if [ "${1-}" = "--bsfx-info" ]; then
    printf 'entry=hello\ndesc=gate demo\n'; exit 0
fi
if [ "${1-}" = "seven" ]; then exit 7; fi
if [ "${1-}" = "alpha" ]; then
    printf 'SFXHELLO bundle-data\nARGC 3\nalpha\nbeta\n'
    [ -n "${TMPDIR:-}" ] && printf 'bundle-data\n' > "$TMPDIR/data.txt"
    exit 0
fi
exit 1
EOF
cat > "$SX/bin/sfxpack" <<'EOF'
#!/bin/bash
cp "$1" "$3"
printf '0123456789012345678901234567890123456789\n' >> "$3"
EOF
chmod +x "$SX/bin/bshost" "$SX/bin/sfxstub" "$SX/bin/sfxpack"
# PATH 中没有任何 python/python3；核心工具用**薄壳脚本**转发到当前环境的真实路径
# （Windows Git Bash 上 `ln -s` 指向的 msys 路径不能可靠加载共享库，薄壳更稳）。
for c in dirname uname mktemp find grep wc rm mkdir cp cat head cut tr; do
    real="$(command -v "$c")"
    printf '#!/bin/sh\nexec "%s" "$@"\n' "$real" > "$SX/no-python-bin/$c"
    chmod +x "$SX/no-python-bin/$c"
done
(
    cd "$SX"
    # PATH 已收窄成没有 python 的最小集，故用绝对路径调 bash。
    PATH="$SX/no-python-bin" "$BASH_BIN" tests/sfx_gate.sh
) > "$F/run.sfx" 2>&1
RC=$?; OUT="$F/run.sfx"
check_rc "sfx 无 Python 必须非零退出" nonzero
check "forged_info 明确 SKIP" -F 'sfx.forged_info SKIP (no python)'
check "slip 明确 SKIP" -F 'sfx.slip SKIP (no python)'
check "SUMMARY 至少两项失败" -E 'SUMMARY fail=([2-9]|[1-9][0-9]+)'
check "最终判决 FAIL" -F 'RESULT: FAIL'
check_absent "无 Python 不得误报 PASS" 'RESULT: PASS'

if [ "$fail" -ne 0 ]; then
    echo "gate_hardening_regression: FAIL"
    exit 1
fi
echo "gate_hardening_regression: PASS"
exit 0
