#!/usr/bin/env bash
# 引导器健壮性回归（C 侧）。
#
# 这六条不是功能测试，是**「畸形输入不许让编译器崩溃」的契约**：
# 2026-11-16 那轮修的 4 个内存缺陷里，3 个是任意输入可触发的
# （栈越界 / use-after-scope / NULL strdup），修完必须有东西看着它们。
# 判据只看两件事：**退出码不是信号**、**诊断里有关键字**。
# 不比对全文 —— 那是金标该干的活，这里防的是「又崩了」。
#
#   bash tests/compiler_robustness.sh
#   BSCC=bin/bscc-asan bash tests/compiler_robustness.sh   # ASan 档（可选，见下）
set -u
# ASan 档默认关泄漏检测：本仓 token/AST 不回收是**已知债务**（见 Makefile「make asan」），
# 这里要看的是越界/悬垂。想查泄漏自己覆盖 ASAN_OPTIONS。
export ASAN_OPTIONS="${ASAN_OPTIONS:-detect_leaks=0}"
BSCC=${BSCC:-bin/bscc}
cd "$(dirname "$0")/.." || exit 1
# 路径唯一真相：config/paths.conf（2026-12-27 裁定，见 tests/paths.sh 头部）
source "$(dirname "$0")/paths.sh"
[ -x "$BSCC" ] || { echo "!! 被测件不存在: $BSCC"; echo "RESULT: FAIL"; exit 1; }
ABS_BSCC="$PWD/$BSCC"

# ★§320 的环境绕行（与 tests/run.ps1 -TempRedirect 同一口径）：本机安全软件
# （QQPCRTP）按进程哈希信誉拦**原生进程**写 %TEMP% —— 实测 MinGW 程序
# `fopen(%TEMP%/x)` 回 EACCES=13，而 bash 自己的重定向照样能写。本文件第 7 条
# 要跑 `bscc <坏 C> --run`，bscc 得往 %TEMP% 落临时 exe / 临时 C，不绕行就是
# 「假红得莫名」（报的是权限，不是我们要钉的崩溃）。故整档把临时夹落在
# **仓库内** `.temp/`（已 gitignore，run.ps1 的绕行也是这儿），再把它作为
# TEMP/TMP/TMPDIR 导出给原生子进程 —— 必须转成 Windows 路径，否则原生 CRT
# 拿到 `/tmp/...` 直接 fopen 失败。真崩溃照样红，这只是不让杀软替它红。
# ★2026-12-27：临时夹改用 bsh_mktemp_d / bsh_pw（config/paths.conf 驱动），
#   不再 pwd 拼接 + 手写 cygpath。
TMP=$(bsh_mktemp_d "rob.XXXXXX") || { echo "!! 无法创建临时目录"; echo "RESULT: FAIL"; exit 1; }
trap 'rm -rf "$TMP"' EXIT
BSHUB_ROB_TMP=$(bsh_pw "$TMP")
export TEMP="$BSHUB_ROB_TMP" TMP="$BSHUB_ROB_TMP" TMPDIR="$BSHUB_ROB_TMP"

PASS=0; FAIL=0; SKIP=0
ok()   { PASS=$((PASS+1)); printf 'OK   %s\n' "$1"; }
bad()  { FAIL=$((FAIL+1)); printf 'FAIL %s: %s\n' "$1" "$2"; }
skip() { SKIP=$((SKIP+1)); printf 'SKIP %s: %s\n' "$1" "$2"; }

# 期望：非 0、非信号/超时、stdout+stderr 里出现关键字
expect_diag() {  # 名称 关键字 文件
    local name="$1" key="$2" file="$3" out rc
    out=$(timeout 60 "$BSCC" "$file" --check --quiet 2>&1); rc=$?
    if [ "$rc" -eq 124 ]; then bad "$name" "60 秒超时"; return; fi
    if [ "$rc" -ge 128 ]; then bad "$name" "被信号终止（rc=$rc）—— 这正是要防的崩溃"; return; fi
    if [ "$rc" -eq 0 ]; then bad "$name" "rc=0，应报诊断"; return; fi
    case "$out" in
        *"$key"*) ok "$name" ;;
        *) bad "$name" "缺少诊断关键字「$key」"; printf '%s\n' "$out" | head -3 | sed 's/^/     /' ;;
    esac
}

# ---- 1/2：嵌套深度必须「报诊断」，不能把 C 栈打穿 ----
# 5000 层括号在修复前是 SIGSEGV（无护栏）；400 层缩进块同理。
python3 - "$TMP/paren.bs" "$TMP/block.bs" <<'PY'
import sys
n = 5000
open(sys.argv[1], "w").write("fn f() -> I32:\n    return " + "(" * n + "1" + ")" * n + "\n")
lines = ["fn f() -> I32:"]
for i in range(1, 401):
    lines.append("    " * i + "when 1 == 1:")
lines.append("    " * 401 + "return 1")
open(sys.argv[2], "w").write("\n".join(lines) + "\n")
PY
expect_diag "深括号 5000 层" "嵌套" "$TMP/paren.bs"
expect_diag "深块 400 层"   "嵌套" "$TMP/block.bs"

# ---- 3：漏写源文件必须给用法，不能 strdup(NULL) ----
out=$(timeout 30 "$BSCC" --emit-c "$TMP/x.c" 2>&1); rc=$?
if [ "$rc" -eq 1 ] && printf '%s' "$out" | grep -q '缺少输入源文件'; then
    ok "漏写源文件 → 用法（rc=1）"
else
    bad "漏写源文件" "rc=$rc，输出：$(printf '%s' "$out" | head -2 | tr '\n' '|')"
fi

# ---- 4：120 字段 view 的错误提示不能打穿固定缓冲 ----
# 修复前 avail_hint[1024] 用 strcat 无条件追加，120 个字段名直接越界。
python3 - "$TMP/bigview.bs" <<'PY'
import sys
lines = ["view Big:"]
for i in range(120):
    lines.append("    field%03dlongname: I32 @ %d" % (i, i * 4))
lines += ["fn main() -> I32:", "    let v: Big = Big {}", "    return v.nope"]
open(sys.argv[1], "w").write("\n".join(lines) + "\n")
PY
expect_diag "120 字段诊断" "没有字段" "$TMP/bigview.bs"

# 有 ASan 档就再跑一遍：这一条真正抓的是「越界」，普通二进制可能只是悄悄踩坏内存。
if [ -x bin/bscc-asan ]; then
    out=$(ASAN_OPTIONS=detect_leaks=0 timeout 120 bin/bscc-asan "$TMP/bigview.bs" --check --quiet 2>&1); rc=$?
    if printf '%s' "$out" | grep -q 'ERROR: AddressSanitizer'; then
        bad "120 字段诊断（ASan）" "ASan 报错：$(printf '%s' "$out" | grep -m1 'ERROR: AddressSanitizer')"
    elif [ "$rc" -eq 1 ]; then
        ok "120 字段诊断（ASan 无越界）"
    else
        bad "120 字段诊断（ASan）" "rc=$rc"
    fi
else
    skip "120 字段诊断（ASan）" "bin/bscc-asan 不存在（make asan 可建）"
fi

# ---- 5：小栈下带 import 的编译不能崩 ----
# 修复前 CompilerContext（≈2.1 MB）是栈上局部量，2 MB 栈必崩；
# rc=126 是本机连动态加载都起不来（与编译器无关），按环境不具备跳过。
if ( ulimit -s 2048 ) 2>/dev/null; then
    out=$(bash -c 'ulimit -s 2048; exec "$0" "$1" --check --quiet' "$ABS_BSCC" "L4-domain/binary/hub_binary.bs" 2>&1); rc=$?
    case "$rc" in
        0)   ok "2 MB 栈 + import 文件" ;;
        126) skip "2 MB 栈 + import 文件" "本机 2 MB 栈连进程都起不来（rc=126）" ;;
        *)   bad "2 MB 栈 + import 文件" "rc=$rc，$(printf '%s' "$out" | head -2 | tr '\n' '|')" ;;
    esac
else
    skip "2 MB 栈 + import 文件" "本机不支持 ulimit -s"
fi

# ---- 6：正常文件仍要能过（防「护栏过紧」）----
out=$(timeout 60 "$BSCC" L1-base/hub_ptr.bs --check --quiet 2>&1); rc=$?
if [ "$rc" -eq 0 ]; then ok "正常文件通过"; else bad "正常文件通过" "rc=$rc $(printf '%s' "$out" | head -2 | tr '\n' '|')"; fi

# ---- 7：libtcc 编译失败必须干净报错，不许崩（DEBT D-20 / bug.md §419）----
# 输入故意撞 tcc 自己预定义的宏名：BS 前端合法，生成的 C 里 `let __TINYC__: I32 = 1`
# 变成 `int 1 = 1;` ⇒ tcc 必拒。判据两件事：退出码不是信号、tcc 的原文还在。
printf 'let __TINYC__: I32 = 1\nfn main() -> I32:\n    return __TINYC__\n' > "$TMP/tcc_fail.bs"
out=$(timeout 60 "$BSCC" "$TMP/tcc_fail.bs" --run 2>&1); rc=$?
if [ "$rc" -ge 128 ]; then
    bad "libtcc 编译失败不崩" "被信号终止（rc=$rc）"
elif [ "$rc" -eq 0 ]; then
    bad "libtcc 编译失败不崩" "rc=0，但输入必被 tcc 拒绝"
elif ! printf '%s' "$out" | grep -q 'error'; then
    bad "libtcc 编译失败不崩" "rc=$rc，但没有 tcc 错误原文：$(printf '%s' "$out" | head -3 | tr '\n' '|')"
else
    ok "libtcc 编译失败不崩（rc=$rc，tcc 原文在）"
fi

# ---- 8：TEMP 不可用时 --run / -o 仍须工作（§320 + D-20）----
# 本机杀软拦**原生进程**写 %TEMP%（实测 EACCES=13）。bscc 的 EXE 模式此后一律把
# 临时件落在**输出目录**（create_temp_at/bscc_out_dir），不再碰 %TEMP% ⇒ 把
# TEMP/TMP 指向一个**根本不存在**的目录也必须照跑。旧写法这里会回
# 「无法建临时文件」——用户什么都没做错却用不了 --run，且 --backend gcc 会被
# 静默换成 libtcc。★Linux 侧 --run 仍走 TMP_DIR（编译期常量），本条主要钉 Windows。
BADTMP="$REPO_ROOT/.temp/rob_no_such_tmp"
rm -rf "$BADTMP"
if command -v cygpath >/dev/null 2>&1; then BADTMPW=$(cygpath -w "$BADTMP"); else BADTMPW="$BADTMP"; fi
printf 'fn main() -> I32:\n    return 0\n' > "$TMP/good.bs"

out=$(cd "$TMP" && env TEMP="$BADTMPW" TMP="$BADTMPW" TMPDIR="$BADTMPW" \
      timeout 60 "$ABS_BSCC" good.bs --run 2>&1); rc=$?
if [ "$rc" -eq 0 ]; then
    ok "TEMP 不可用仍 --run 成功"
elif [ "$rc" -ge 128 ]; then
    bad "TEMP 不可用仍 --run 成功" "被信号终止（rc=$rc）"
else
    bad "TEMP 不可用仍 --run 成功" "rc=$rc：$(printf '%s' "$out" | head -3 | tr '\n' '|')"
fi

out=$(cd "$TMP" && env TEMP="$BADTMPW" TMP="$BADTMPW" TMPDIR="$BADTMPW" \
      timeout 60 "$ABS_BSCC" good.bs -o good.exe --quiet 2>&1); rc=$?
if [ "$rc" -eq 0 ] && [ -f "$TMP/good.exe" ]; then
    ok "TEMP 不可用仍 -o 产出可执行"
elif [ "$rc" -ge 128 ]; then
    bad "TEMP 不可用仍 -o 产出可执行" "被信号终止（rc=$rc）"
else
    bad "TEMP 不可用仍 -o 产出可执行" "rc=$rc 或产物缺席：$(printf '%s' "$out" | head -3 | tr '\n' '|')"
fi

echo "============================="
echo "PASS=$PASS FAIL=$FAIL SKIP=$SKIP"
if [ "$FAIL" -ne 0 ]; then echo "RESULT: FAIL"; exit 1; fi
# 空集护栏：一条都没跑成的「全绿」什么也没说
if [ "$PASS" -eq 0 ]; then echo "!! 一条检查都没执行"; echo "RESULT: FAIL"; exit 1; fi
echo "RESULT: PASS"
exit 0