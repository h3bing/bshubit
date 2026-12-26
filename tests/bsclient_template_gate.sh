#!/bin/bash
# ================================================================
# 门：统一客户端的页面库 + 模板槽填充（--template / --fill）
# ================================================================
# 需求：客户端提供 agent 常用模板页面（登录、项目/会话、输入、工作展示、
# 确认、产物），agent 用 --fill id=value 给槽值；客户端仍只解树/画树。
# 判据：
#   ① 每个模板都能无头渲染出一张 PNG（kind/布局/样式都在册）
#   ② --fill 改的是帧文本里的 v/placeholder；数字槽落成 int 而不是 "42"
#   ③ 模板不存在 / --template 与 --src 同给 → 明确报错，不静默回退
set -u
cd "$(dirname "$0")/.." || exit 1
EXE=bin/bsclient
[ -x "$EXE" ] || { echo "FAIL: 交付件缺席（$EXE）"; echo "RESULT: FAIL"; exit 1; }

D=.temp/bsclient_tpl_gate
rm -rf "$D"; mkdir -p "$D"
fail=0
bad() { echo "FAIL: $*"; fail=1; }
say() { echo "读数: $*"; }

png_ok() {
    [ -f "$1" ] || return 1
    [ "$(od -An -tx1 -N4 "$1" | tr -d ' \n')" = "89504e47" ]
}

for t in login project work confirm artifact input sessions; do
    rm -rf "$D/$t"
    timeout 60 "$EXE" --template "$t" --out "$D/$t" --size 480x360 >"$D/$t.out" 2>"$D/$t.err"
    rc=$?
    [ "$rc" -eq 0 ] || bad "模板 $t rc=$rc"
    png_ok "$D/$t/tpl.$t-r1.png" || bad "模板 $t 没出 PNG"
    say "模板 $t: rc=$rc $(ls "$D/$t" 2>/dev/null | tr '\n' ',')"
done

# ② 文本槽 + 数字槽
timeout 60 "$EXE" --template login --fill login.title=欢迎 --fill login.name=alice \
    --dump-full --out "$D/fill" --size 480x360 >/dev/null 2>"$D/fill.err"
grep -q '"v":"欢迎"' "$D/fill.err" || bad "文本槽没进帧"
grep -q '"v":"alice"' "$D/fill.err" || bad "输入值没进帧"
grep -q '"placeholder":"alice"' "$D/fill.err" || bad "placeholder 没跟着填"
timeout 60 "$EXE" --template work --fill work.progress=42 \
    --dump-full --out "$D/fill2" --size 480x360 >/dev/null 2>"$D/fill2.err"
grep -q '"v":42' "$D/fill2.err" || bad "数字槽没落成 int"
say "填充: 文本/placeholder/int 三格"

# ③ 负路
timeout 20 "$EXE" --template nosuch --out "$D/nosuch" >/dev/null 2>"$D/nosuch.err"
rc=$?
[ "$rc" -eq 1 ] || bad "模板不存在 rc=$rc（期望 1）"
grep -q '模板不存在' "$D/nosuch.err" || bad "模板不存在没说明原因"
timeout 20 "$EXE" --template login --src L6-app/gui/pages/app.json --out "$D/both" >/dev/null 2>"$D/both.err"
rc=$?
[ "$rc" -eq 1 ] || bad "--template/--src 同给 rc=$rc（期望 1）"
grep -q '二选一' "$D/both.err" || bad "--template/--src 同给没说明原因"
say "负路: 模板不存在 rc=$rc / 双源报错"

if [ "$fail" -ne 0 ]; then
    echo "RESULT: FAIL"
    exit 1
fi
echo "RESULT: PASS"
exit 0
