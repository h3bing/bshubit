#!/usr/bin/env bash
# ================================================================
# 门 `gui_x11_clip_gate.sh`：跨进程系统剪贴板（X11 CLIPBOARD，2026-12-08 加）
#
# 被测的是 bscc_runtime.h 剪贴板一节的 X11 侧：独立 X 连接 + 隐藏窗口，
# 持有者服务 SelectionRequest，请求者同步等 SelectionNotify。
# 两个**真进程**：clip_owner_probe 写并持有 6 秒，clip_reader_probe 在另一个
# 进程里读回 —— 同进程的快路径证明不了「跨进程」。
# 没有 DISPLAY 时借 xvfb-run（与第 34/38 道同一前提）。
#
# 正臂：reader 输出与金标逐行对表；owner 必须 set=1 且 self 读回同文本。
# 负臂一：owner 退出后（无人持有）reader 必须有界回空，不许挂死。
# 负臂二：金标改一个数后 diff 必须红（比较器有灵敏度）。
set -u
cd "$(dirname "$0")/.."

# 平台边界（D-36）：本门是 X11 专属。非 Linux 且既无 DISPLAY 也无 xvfb-run 时
# **显式 SKIP** —— 不静默照跑（无 X 服务必然红在连接处，读起来像实现坏了），
# 也不假装支持。聚合器把 SKIP 单记一档「今天没看这一格」，不算绿也不算红。
case "$(uname -s 2>/dev/null || echo unknown)" in
Linux) ;;
MINGW*|MSYS*|CYGWIN*)
    # Windows 没有 X11 后端（X11 段只在 POSIX 编）；DISPLAY 占位值也不该去连。
    echo "SKIP: gui_x11_clip_gate 需要 X11；当前 uname=$(uname -s) 是 Windows，无 X11 服务能力 ⇒ 平台不适用。"
    echo "SKIP_REASON: platform"
    echo "RESULT: SKIP"
    exit 0
    ;;
*)
    if [ -z "${DISPLAY:-}" ] && ! command -v xvfb-run >/dev/null 2>&1; then
        echo "SKIP: gui_x11_clip_gate 需要 X11（DISPLAY 或 xvfb-run）；当前 uname=$(uname -s) 无 X 服务能力 ⇒ 显式跳过。"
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
GOLD=tests/expected/gui_x11_clip.out
[ -x "$BSHOST" ] || { echo "FAIL: bshost 缺席（先 make bootstrap）"; echo "RESULT: FAIL"; exit 1; }
[ -f "$GOLD" ] || { echo "FAIL: 金标缺席 $GOLD"; echo "RESULT: FAIL"; exit 1; }

D=.temp/x11_clip_gate
rm -rf "$D"; mkdir -p "$D"
fail=0

# ---- 正臂：owner 活着时另一个进程读 ----
timeout 20 "$BSHOST" tests/probe/clip_owner_probe.bs --run > "$D/owner.out" 2> "$D/owner.err" &
OPID=$!
sleep 0.8
if timeout 10 "$BSHOST" tests/probe/clip_reader_probe.bs --run > "$D/reader.out" 2> "$D/reader.err"; then
    :
else
    echo "FAIL: reader 进程失败/超时"
    tail -5 "$D/reader.err"
    fail=1
fi
wait "$OPID"; orc=$?
[ "$orc" -eq 0 ] || { echo "FAIL: owner 退出码 $orc"; tail -5 "$D/owner.err"; fail=1; }
grep -q '^owner set=1$' "$D/owner.out" || { echo "FAIL: owner 没拿到所有权（$(cat "$D/owner.out")）"; fail=1; }
grep -q '^owner self=16 hello-from-owner$' "$D/owner.out" || { echo "FAIL: owner 同进程读回不对（$(cat "$D/owner.out")）"; fail=1; }
if diff -u "$GOLD" "$D/reader.out" > "$D/diff"; then
    echo "读数: $(tr '\n' ';' < "$D/reader.out")"
else
    echo "FAIL: 跨进程读数与金标不符"
    cat "$D/diff"
    fail=1
fi

# ---- 负臂一：无人持有必须有界回空（挂死 = 同步等待没有上限）----
if timeout 10 "$BSHOST" tests/probe/clip_reader_probe.bs --run > "$D/empty.out" 2>&1; then
    grep -q '^got=0 text=$' "$D/empty.out" || { echo "FAIL: 无主时不是空读数（$(cat "$D/empty.out")）"; fail=1; }
else
    echo "FAIL: 无主读取挂死/超时"
    fail=1
fi

# ---- 负臂二：比较器灵敏度（金标改一个数必须 diff 红）----
if sed 's/got=16/got=15/' "$GOLD" | diff -q - "$D/reader.out" > /dev/null 2>&1; then
    echo "FAIL: 改过的金标仍然 diff 绿 —— 比较器没有灵敏度"
    fail=1
fi

if [ "$fail" -eq 0 ]; then echo "RESULT: PASS"; else echo "RESULT: FAIL"; fi
exit "$fail"
