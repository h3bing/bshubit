#!/usr/bin/env bash
# ================================================================
# 第 38 道门：真实 X11 按键 → VK 归一化与修饰位（2026-12-08 加）
#
# 被测的是 C 桥那一段（bootcompiler/bscc_runtime.h 的 KeyPress 分支）：
#   · 方向键/编辑键必须归一化成 VK 码（XK_Left 的低 8 位是 'Q'，不归一会与字母同值）；
#   · Shift/Ctrl/Alt 进 btn 位（bit0/1/2）；
#   · Ctrl+字母抬成大写字，且不再另发 CHAR。
# 事件是真的从 X 服务器投递的：tests/probe/x11_key_probe.bs 开真窗口走
# backend 表轮询，tests/tools/x11_send_key.py 用 XSendEvent 注入 KeyPress。
# 没有 DISPLAY 时借 xvfb-run（与第 34 道同一前提：真 X 服务，只是不上物理屏）。
#
# 正臂：12 行事件与金标逐行对表。
# 负臂一：发给不存在的窗口必须让注入器出声失败（证明注入不是静默 no-op）。
# 负臂二：金标删一行后 diff 必须红（证明比较器有灵敏度）。
set -u
cd "$(dirname "$0")/.."

# 平台边界（D-36）：本门是 X11 专属。非 Linux 且既无 DISPLAY 也无 xvfb-run 时
# **显式 SKIP** —— 不静默照跑（无 X 服务必然红在连接处，读起来像实现坏了），
# 也不假装支持。聚合器把 SKIP 单记一档「今天没看这一格」，不算绿也不算红。
case "$(uname -s 2>/dev/null || echo unknown)" in
Linux) ;;
MINGW*|MSYS*|CYGWIN*)
    # Windows 没有 X11 后端（X11 段只在 POSIX 编）；即便环境里带着 DISPLAY 占位值
    # （本机实测 `DISPLAY=needs-to-be-defined`）也不该去连。标记 platform 让
    # all_gates 在 Windows 上把它记成「平台不适用」而不是判红。
    echo "SKIP: gui_x11_key_gate 需要 X11；当前 uname=$(uname -s) 是 Windows，无 X11 服务能力 ⇒ 平台不适用。"
    echo "SKIP_REASON: platform"
    echo "RESULT: SKIP"
    exit 0
    ;;
*)
    if [ -z "${DISPLAY:-}" ] && ! command -v xvfb-run >/dev/null 2>&1; then
        echo "SKIP: gui_x11_key_gate 需要 X11（DISPLAY 或 xvfb-run）；当前 uname=$(uname -s) 无 X 服务能力 ⇒ 显式跳过。"
        echo "SKIP_REASON: platform"
        echo "RESULT: SKIP"
        exit 0
    fi
    ;;
esac

if [ -z "${DISPLAY:-}" ] && command -v xvfb-run >/dev/null 2>&1; then
    exec xvfb-run -a bash "$0" "$@"
fi

BSHOST=bin/bshost
SEND=tests/tools/x11_send_key.py
GOLD=tests/expected/gui_x11_key.out
[ -x "$BSHOST" ] || { echo "FAIL: bshost 缺席（先 make bootstrap）"; echo "RESULT: FAIL"; exit 1; }
[ -f "$GOLD" ] || { echo "FAIL: 金标缺席 $GOLD"; echo "RESULT: FAIL"; exit 1; }

D=.temp/x11_key_gate
rm -rf "$D"; mkdir -p "$D"
fail=0

timeout 40 "$BSHOST" tests/probe/x11_key_probe.bs --run > "$D/raw" 2> "$D/err" &
PID=$!
# 给探针半秒把窗口/事件环立起来：注入器按标题找到窗时建窗已完成，但首拍事件
# 曾经在极早期丢掉过一次（0.5 秒之后 5/5 稳定）。
sleep 0.5
send() {
    python3 "$SEND" bs-key-probe "$@" || fail=1
    sleep 0.05
}
send Left
send Right Shift
send a
send a Ctrl
send Home
send Left Alt
send End
send Delete
send BackSpace
send Return
send Up Ctrl Shift
wait "$PID"; rc=$?

grep -E '^[KC] ' "$D/raw" > "$D/got" || true
if diff -u "$GOLD" "$D/got" > "$D/diff"; then
    echo "读数: $(tr '\n' ';' < "$D/got")"
else
    echo "FAIL: 事件表与金标不符"
    cat "$D/diff"
    fail=1
fi
[ "$rc" -eq 0 ] || { echo "FAIL: 探针退出码 $rc"; tail -5 "$D/err"; fail=1; }

# 负臂一：不存在的窗口必须失败
if python3 "$SEND" no-such-window Left > /dev/null 2>&1; then
    echo "FAIL: 注入器对不存在的窗口回了 0 —— 注入路径可能是静默 no-op"
    fail=1
fi
# 负臂二：比较器灵敏度（删掉金标首行必须 diff 红）
if sed '1d' "$GOLD" | diff -q - "$D/got" > /dev/null 2>&1; then
    echo "FAIL: 少一行金标却 diff 绿 —— 比较器没有灵敏度"
    fail=1
fi

if [ "$fail" -eq 0 ]; then echo "RESULT: PASS"; else echo "RESULT: FAIL"; fi
exit "$fail"
