#!/usr/bin/env bash
# ================================================================
# 依赖预检门 —— 把「干净机器构建不起来」在第一步说清原因
# ================================================================
# 为什么要有这一道（bug.md §348）：
#   本仓的构建依赖比其他 C 工程多一层 **libtcc**，而它的失败形态很难查：
#     · 只有 `libtcc-dev` 没有 `tcc` 包 ⇒ 生成的 C 报 `include file 'stddef.h' not found`；
#     · 只有 tcc 包没有 `libtcc-dev` ⇒ `gcc: libtcc.h: No such file`；
#     · libtcc 头来自 **tinycc master**（`tcc_relocate(s)` 单参）⇒
#       `‘TCC_RELOCATE_AUTO’ undeclared`、`too many arguments to function`；
#     · 发行版修订不一的 glibc 下，内建 libtcc 链接还会缺 `__dso_handle` / `__va_start`，
#       报错停在 `tcc: error: undefined symbol`，与「实现写错了」长得一模一样。
#   这些**每一条都能在构建前 100 毫秒判出来**，而现在的报错要等到链 C 产物时才出现。
#
# 判据（逐条都能单独成立）：
#   1) 基础工具在 PATH 里：gcc / make / python3 / nm / ar；
#   2) 找到 libtcc.h，且它是**本仓适配的那一代 API**（含 `TCC_RELOCATE_AUTO`）；
#   3) 找到 libtcc.a，且归档里**真的有** `tcc_new`（空归档 / 名字截断都能被抓到）；
#   4) 找到 tcc 的 sysinclude（`stddef.h`）与 `libtcc1.a` —— 缺了只 WARN：
#      它们只影响「产物能不能真正链接成 exe」，不影响 `--check` 与扫描。
#
# 失败档（判据 1–3 缺任一条）默认**当场红**：那是构建的硬前提。
# `--advisory` 只打印不判红，给「环境暂时不标准但想先看清单」的人用 ——
# 但 CI 与前推钩子一律走默认档（`tests/ci.sh`）。
#
# 怎么指定非标准安装位置：`LIBTCC_DIR=/path/to/prefix`（该前缀下按
# include/libtcc.h、lib/libtcc.a、lib/tcc/include/stddef.h 布局）；
# 也可由 `bin/<可执行名>.json` 的 `libtcc_static` 提供归档路径。
#
# 用法: bash tests/deps_preflight.sh [--advisory]
# ================================================================
set -u
cd "$(dirname "$0")/.." || exit 1

# ----------------------------------------------------------------
# 平台判定（2026-12-20 加）：Windows 走仓内 tcc/ 树（Makefile 的 Windows 分支），
# 依赖位置与 Linux 发行版包完全不同；此前本脚本只认 Linux 布局，导致
# `mingw32-make` 的默认目标 `all: deps …` 在 Windows 第一步就恒红（D-35）。
#   IS_WIN=1：工具集 = gcc / mingw32-make（或 GNU make）/ python3(或 python) / nm / ar；
#             libtcc.h = tcc/libtcc/libtcc.h；libtcc.a = tcc/libtcc/libtcc.a（导入库）；
#             sysinclude = tcc/include/stddef.h；运行时 = tcc/libtcc.dll（随 bin 分发）。
# ----------------------------------------------------------------
IS_WIN=0
case "$(uname -s 2>/dev/null || echo unknown)" in
    MINGW*|MSYS*|CYGWIN*) IS_WIN=1 ;;
esac
if [ "${OS:-}" = "Windows_NT" ] && [ "$IS_WIN" -eq 0 ]; then
    # 从 cmd / PowerShell 直接调 bash（非 Git Bash）时 uname 可能缺失：用路径形态兜底
    case "$PWD" in
        [A-Za-z]:*|/[a-z]/*) [ -f tcc/libtcc/libtcc.h ] && IS_WIN=1 ;;
    esac
fi

STRICT=1
case "${1:-}" in
    --advisory) STRICT=0 ;;
    --strict|"") STRICT=1 ;;
    -h|--help) sed -n '2,40p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "未知参数: '$1' —— 只认 --strict / --advisory" >&2; exit 2 ;;
esac

err=0; warn=0
ok() { printf 'OK   %s\n' "$*"; }
ng() { printf 'ERR  %s\n' "$*"; err=$((err + 1)); }
wn() { printf 'WARN %s\n' "$*"; warn=$((warn + 1)); }

# ----------------------------------------------------------------
# 1. 基础工具
# ----------------------------------------------------------------
if [ "$IS_WIN" -eq 1 ]; then
    for t in gcc nm ar; do
        if command -v "$t" >/dev/null 2>&1; then
            ok "工具 $t → $(command -v "$t")"
        else
            ng "缺少工具 $t（Windows: 安装 MinGW-w64，并把其 bin 加入 PATH）"
        fi
    done
    # 构建入口：Windows 上 `make` 可能是别家 make（本机实测 Embarcadero make 抢先），
    # 只认 mingw32-make 或版本号里带 GNU 的 make。
    MK=""
    if command -v mingw32-make >/dev/null 2>&1; then
        MK="mingw32-make"
    elif command -v make >/dev/null 2>&1 && make --version 2>/dev/null | grep -q "GNU Make"; then
        MK="make"
    fi
    if [ -n "$MK" ]; then
        ok "工具 $MK → $(command -v "$MK")"
    else
        ng "缺少 GNU make（Windows: 用 mingw32-make；MSYS2 包 mingw-w64-x86_64-make）"
    fi
    PY=""
    for t in python3 python; do
        if command -v "$t" >/dev/null 2>&1; then PY="$t"; break; fi
    done
    if [ -n "$PY" ]; then
        ok "工具 $PY → $(command -v "$PY")"
    else
        ng "缺少 python3/python（Windows: 安装 Python 3 并加入 PATH）"
    fi
else
    for t in gcc make python3 nm ar; do
        if command -v "$t" >/dev/null 2>&1; then
            ok "工具 $t → $(command -v "$t")"
        else
            ng "缺少工具 $t（apt: build-essential / binutils）"
        fi
    done
fi

# ----------------------------------------------------------------
# 2. libtcc.h
#   候选顺序 = 显式前缀 → 头文件常见位置；头文件必须带 TCC_RELOCATE_AUTO，
#   否则那是 tinycc master 的新 API（本仓适配 0.9.27）。
# ----------------------------------------------------------------
HDR=""
cand=""
[ -n "${LIBTCC_DIR:-}" ] && cand="$cand ${LIBTCC_DIR}/include/libtcc.h"
cfg_archive=""
if [ -f bin/bscc.json ]; then
    cfg_archive=$(sed -n 's/.*"libtcc_static"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' bin/bscc.json | head -1)
    [ -n "$cfg_archive" ] && cand="$cand $(dirname "$cfg_archive")/include/libtcc.h"
    cand="$cand $(dirname "$cfg_archive")/../include/libtcc.h"
fi
cand="$cand tcc/libtcc/libtcc.h"
cand="$cand /usr/include/libtcc.h /usr/include/tcc/libtcc.h /usr/local/include/libtcc.h"
for f in $cand; do
    [ -f "$f" ] || continue
    HDR="$f"; break
done
if [ -z "$HDR" ]; then
    ng "找不到 libtcc.h（apt: libtcc-dev；非标准前缀用 LIBTCC_DIR=...；Windows 用仓内 tcc/libtcc/libtcc.h）"
elif grep -q "TCC_RELOCATE_AUTO" "$HDR"; then
    ok "libtcc.h → $HDR（0.9.27 API，含 TCC_RELOCATE_AUTO）"
else
    ng "libtcc.h 是 tinycc master 的新 API（无 TCC_RELOCATE_AUTO）→ $HDR；本仓适配 0.9.27"
fi

# ----------------------------------------------------------------
# 3. libtcc.a + 归档里真有 tcc_new
# ----------------------------------------------------------------
ARCHIVE=""
cand=""
[ -n "${LIBTCC_DIR:-}" ] && cand="$cand ${LIBTCC_DIR}/lib/libtcc.a"
[ -n "$cfg_archive" ] && cand="$cand $cfg_archive"
[ -n "$HDR" ] && cand="$cand $(dirname "$(dirname "$HDR")")/lib/libtcc.a"
cand="$cand tcc/libtcc/libtcc.a /usr/lib/x86_64-linux-gnu/libtcc.a /usr/lib/aarch64-linux-gnu/libtcc.a \
/usr/lib/arm-linux-gnueabihf/libtcc.a /usr/lib/libtcc.a /usr/lib64/libtcc.a \
/usr/local/lib/libtcc.a /usr/local/lib64/libtcc.a"
for f in $cand; do
    [ -f "$f" ] || continue
    ARCHIVE="$f"; break
done
if [ -z "$ARCHIVE" ]; then
    ng "找不到 libtcc.a（apt: libtcc-dev；非标准前缀用 LIBTCC_DIR=...；Windows 用仓内 tcc/libtcc/libtcc.a）"
elif ! command -v nm >/dev/null 2>&1; then
    wn "有 libtcc.a 但没有 nm，跳过符号核验 → $ARCHIVE"
elif nm -g "$ARCHIVE" 2>/dev/null | grep -Eq "( T | I __imp_)tcc_new$"; then
    # Windows 导入库形态是 `I __imp_tcc_new`（真实现不在归档里），Linux 静态库是 `T tcc_new`。
    if [ "$IS_WIN" -eq 1 ]; then
        ok "libtcc.a → $ARCHIVE（tcc_new 符号在，导入库形态）"
        if [ -f tcc/libtcc.dll ]; then
            ok "libtcc.dll → tcc/libtcc.dll（构建时复制到 bin/）"
        else
            wn "缺 tcc/libtcc.dll —— 产物 exe 运行时会报找不到 libtcc.dll"
        fi
    else
        ok "libtcc.a → $ARCHIVE（tcc_new 已定义）"
    fi
else
    ng "libtcc.a 里没有 tcc_new（归档是空的/错的，或 nm 读不了）→ $ARCHIVE"
fi

# ----------------------------------------------------------------
# 4. tcc sysinclude 与 libtcc1.a（只 WARN：影响 exe 链接与 JIT 的部分形态）
# ----------------------------------------------------------------
SYSINC=""
cand=""
[ -n "${LIBTCC_DIR:-}" ] && cand="$cand ${LIBTCC_DIR}/lib/tcc/include/stddef.h"
cand="$cand tcc/include/stddef.h /usr/lib/tcc/include/stddef.h /usr/local/lib/tcc/include/stddef.h \
/usr/lib64/tcc/include/stddef.h"
[ -n "$ARCHIVE" ] && cand="$cand $(dirname "$ARCHIVE")/tcc/include/stddef.h"
for f in $cand; do
    [ -f "$f" ] || continue
    SYSINC="$f"; break
done
if [ -z "$SYSINC" ]; then
    wn "找不到 tcc sysinclude（stddef.h）—— 生成的 C 会报 include file 'stddef.h' not found；apt: tcc"
else
    ok "tcc sysinclude → $SYSINC"
    if [ "$IS_WIN" -eq 1 ]; then
        LIBTCC1="tcc/lib/libtcc1-64.a"
        if [ "$(uname -m 2>/dev/null)" = "i686" ]; then LIBTCC1="tcc/lib/libtcc1-32.a"; fi
    else
        LIBTCC1="$(dirname "$(dirname "$SYSINC")")/libtcc1.a"
    fi
    if [ -f "$LIBTCC1" ]; then
        ok "libtcc1 → $LIBTCC1"
        if command -v nm >/dev/null 2>&1; then
            if [ "$IS_WIN" -eq 1 ]; then
                # Windows 的 libtcc1-64.a 是 COFF 归档；符号核验在交叉/本机工具链下不一定总能读，读不到只告警。
                if nm "$LIBTCC1" 2>/dev/null | grep -q "__va_start"; then
                    ok "libtcc1 含 __va_start（变参可链接）"
                else
                    wn "libtcc1 未验到 __va_start（或 nm 读不了 COFF 归档）—— 带 hub_format 的产物若链接失败先查这里"
                fi
            elif nm "$LIBTCC1" 2>/dev/null | grep -q " T __va_start"; then
                ok "libtcc1.a 含 __va_start（变参可链接）"
            else
                wn "libtcc1.a 缺 __va_start —— 带 hub_format 的产物链接会报 undefined symbol"
            fi
        fi
    else
        wn "同目录下没有 libtcc1.a —— 内建 libtcc 出 exe 会报 libtcc1.a not found"
    fi
fi

# ----------------------------------------------------------------
echo "------------------------------"
echo "ERROR=$err WARN=$warn（严格档：判据 1–3 缺一即红）"
if [ "$err" -gt 0 ] && [ "$STRICT" -eq 1 ]; then
    echo "RESULT: FAIL"
    exit 1
fi
if [ "$err" -gt 0 ]; then
    echo "RESULT: PASS（--advisory：$err 条错误仅告警）"
    exit 0
fi
echo "RESULT: PASS"
exit 0