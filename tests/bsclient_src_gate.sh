#!/bin/bash
# ================================================================
# 门：统一客户端 bsclient 的 --src/--follow（热加载单帧）
# ================================================================
# 背景：`bsclientgui`/`gui_demo_tabs` 早就有 `--src/--follow`，但统一交付件
# `bsclient` 只会 `--pages` 目录。guimcp 的 `hot` 工具却把帧文件交给客户端跟随，
# 两条腿在交付件上对不上。本门钉死统一客户端的这条腿：
#   ① 单次：--src 一帧 → 恰好出 p1-r1.png（换源不换语义）
#   ② 跟随：--follow 时把文件改成 rev=2 → 必须出 p1-r2.png
#   ③ 对照：不带 --follow 改文件 → 不得出 r2（证明②不是恒真）
#   ④ --follow 不带 --src 必须报错（stdin 不可 seek 的同一条口径）
# 判据是外部可见物（PNG 文件名），不引用实现内部状态。
set -u
cd "$(dirname "$0")/.." || exit 1
EXE=bin/bsclient
[ -x "$EXE" ] || { echo "FAIL: 交付件缺席（$EXE）—— 先 make bin/bsclient"; echo "RESULT: FAIL"; exit 1; }

D=.temp/bsclient_src_gate
rm -rf "$D"; mkdir -p "$D"
F="$D/frame.json"
fail=0
say() { echo "读数: $*"; }
bad() { echo "FAIL: $*"; fail=1; }

FR1='{"page":"p1","rev":1,"tpl":"hot@1","tree":{"t":"label","i":"L1","v":"hot-f1"}}'
FR2='{"page":"p1","rev":2,"tpl":"hot@1","tree":{"t":"label","i":"L1","v":"hot-f2"}}'

png_ok() {
    [ -f "$1" ] || return 1
    # PNG 魔数 89 50 4E 47
    [ "$(od -An -tx1 -N4 "$1" | tr -d ' \n')" = "89504e47" ]
}

# ① 单次回放
rm -rf "$D/once"; mkdir -p "$D/once"
printf '%s\n' "$FR1" > "$F"
timeout 60 "$EXE" --src "$F" --out "$D/once" --size 320x200 >"$D/once.out" 2>"$D/once.err"
rc=$?
[ "$rc" -eq 0 ] || bad "单次回放 rc=$rc"
png_ok "$D/once/p1-r1.png" || bad "单次回放没出 p1-r1.png"
[ -f "$D/once/p1-r2.png" ] && bad "单次回放不该出 r2"
say "单次: rc=$rc products=$(ls "$D/once" 2>/dev/null | tr '\n' ',')"

# ② 跟随：首帧后追加 rev=2
rm -rf "$D/follow"; mkdir -p "$D/follow"
printf '%s\n' "$FR1" > "$F"
timeout 30 "$EXE" --src "$F" --follow --poll 100 --out "$D/follow" --size 320x200 >"$D/follow.out" 2>"$D/follow.err" &
CP=$!
sleep 1
printf '%s\n' "$FR2" > "$F"
sleep 2
kill "$CP" 2>/dev/null
wait "$CP" 2>/dev/null
png_ok "$D/follow/p1-r2.png" || bad "跟随没出 p1-r2.png"
say "跟随: products=$(ls "$D/follow" 2>/dev/null | tr '\n' ',')"

# ③ 对照：不带 --follow 时改文件无效
rm -rf "$D/once2"; mkdir -p "$D/once2"
printf '%s\n' "$FR1" > "$F"
timeout 30 "$EXE" --src "$F" --out "$D/once2" --size 320x200 >"$D/once2.out" 2>"$D/once2.err" &
CP=$!
sleep 1
printf '%s\n' "$FR2" > "$F"
sleep 1
kill "$CP" 2>/dev/null
wait "$CP" 2>/dev/null
[ -f "$D/once2/p1-r2.png" ] && bad "不带 --follow 也出了 r2（对照恒真）"
say "对照: products=$(ls "$D/once2" 2>/dev/null | tr '\n' ',')"

# ④ --follow 无 --src 必须报错
timeout 20 "$EXE" --follow --out "$D/nosrc" >"$D/nosrc.out" 2>"$D/nosrc.err"
rc=$?
[ "$rc" -eq 1 ] || bad "--follow 无 --src rc=$rc（期望 1）"
grep -q -- '--follow 需要 --src' "$D/nosrc.err" || bad "--follow 无 --src 没说明原因"
say "无源: rc=$rc"

if [ "$fail" -ne 0 ]; then
    echo "RESULT: FAIL"
    exit 1
fi
echo "RESULT: PASS"
exit 0
