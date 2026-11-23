#!/usr/bin/env bash
# ================================================================
# 第 33 道门：GUI 热加载/动态展示（bug.md §416；账本未单列缺口名——本门是「已实现能力的
# 回归网」，不是「欠账的名字」；与之同型的是 heapguard_gate 引 DEBT 而不引 T- 名）
#
# 被测的是**交付件本身**（bin/bsclientgui），不是重述一遍它的逻辑 ——
# 「--src 换帧源、--follow 尾随追加」这两条语义只有在真实进程上才算数：
#   ① 单次回放：一帧文件 → 恰好渲染 r1，EOF 即止（证明换源不换语义，
#      与 stdin 管道同一条读行腿）；
#   ② 尾随追加：进程停在 EOF 后，往同一文件追加 rev+1 的一帧 →
#      必须出现 r2 的产物（证明「等到了新字节」而不是「重放旧行」——
#      重放的读数是 r1 再次被画或 rev 顶回，产物表里看得出来）；
#   ③ 不跟随时追加无效：同一场景去掉 --follow，追加后**不得**出现 r2
#      （证明②不是恒真）。
# 读数（统计行 + 产物文件名）与金标 tests/expected/gui_hot_reload.out 逐行对表。
#
# 为什么用 shell 而不是金标 case：本案要「在子进程运行中改它正在读的文件」，
# 还要掐进程 —— 这是进程级夹具，塞进 run.sh 的单进程 case 里反而更绕。
# 裁判是外部可见物（PPM 产物名 + rev 计数），不引用实现内部状态。
set -u
cd "$(dirname "$0")/.."

GUI_EXE="${GUI_EXE:-bin/bsclientgui.exe}"
[ -x "$GUI_EXE" ] || GUI_EXE="${GUI_EXE%.exe}"
if [ ! -x "$GUI_EXE" ]; then
    echo "FAIL: 交付件缺席（$GUI_EXE）—— 先重建 bin/bsclientgui 再跑这道门"
    echo "RESULT: FAIL"
    exit 1
fi

GOT=$(mktemp "${TEMP:-/tmp}/guihot.XXXXXX")
trap 'rm -f "$GOT"' EXIT
D=".temp/gui_hot_gate"
rm -rf "$D"; mkdir -p "$D"
F="$D/frames.txt"

FR1='{"page":"p1","rev":1,"tpl":"gate@1","tree":{"t":"label","i":"L1","v":"gate-f1"}}'
FR2='{"page":"p1","rev":2,"tpl":"gate@1","tree":{"t":"label","i":"L1","v":"gate-f2"}}'

# 起子进程 → 等它把首帧读完 → 追加第二帧 → 再等 → 收统计与产物
run_follow() {
    local extra="$1" tag="$2"
    printf '%s\n' "$FR1" > "$F"
    rm -f "$D"/p*.ppm
    # timeout 是外天赋终：门禁自己绝不能挂死（§298 的天花板纪律）
    timeout 60 "$GUI_EXE" --src "$F" $extra --poll 200 --out "$D" --size 64x48 \
        > "$D/$tag.out" 2> "$D/$tag.err" &
    local cpid=$!
    sleep 1.5
    printf '%s\n' "$FR2" >> "$F"
    sleep 2.5
    kill "$cpid" 2>/dev/null
    wait "$cpid" 2>/dev/null
    # follow 是长驻态，终局是「被杀」而不是「自己收口」——被杀时 stdio 缓冲里的
    # 统计行会丢，这是杀法的必然后果，不是实现缺陷。所以这一档的读数**只认产物**：
    # rev 必须递增才会落 r2，重放旧行的读数是 r1 再画一次，两者分得开。
    local prods
    prods=$(ls "$D" | grep '\.ppm$' | sort | tr '\n' ',' )
    echo "products=${prods%,}"
    grep -o '帧=[0-9]* 渲染=[0-9]*' "$D/$tag.err" || true
}

echo "== follow =="
OUT2=$(run_follow "--follow" hot)
printf '%s\n' "$OUT2"

echo "== no-follow =="
OUT1=$(run_follow "" once)
printf '%s\n' "$OUT1"

# 判据落字：② 有 r2 且 ③ 无 r2 —— 两条一起说才排除「恒真」
FOLLOW_PRODS=$(printf '%s\n' "$OUT2" | sed -n 's/^products=//p')
ONCE_FRAMES=$(printf '%s\n' "$OUT1" | sed -n 's/^\(帧=[0-9]* 渲染=[0-9]*\).*/\1/p' | head -1)
ONCE_PRODS=$(printf '%s\n' "$OUT1" | sed -n 's/^products=//p')

cat > "$GOT" <<EOF
follow_products=$FOLLOW_PRODS
once_frames=$ONCE_FRAMES
once_products=$ONCE_PRODS
once_has_r2=$(printf '%s\n' "$ONCE_PRODS" | grep -c 'r2\.ppm')
follow_has_r2=$(printf '%s\n' "$FOLLOW_PRODS" | grep -c 'r2\.ppm')
EOF

# 语义闸：不跟随却出 r2 = 「尾随」是恒真，判据当场作废（连同金标一起红）
if [ "$(printf '%s\n' "$ONCE_PRODS" | grep -c 'r2\.ppm')" != "0" ]; then
    echo "FAIL: 不带 --follow 也出了 r2 —— ②的读数不能证明尾随语义"
    echo "RESULT: FAIL"
    exit 1
fi

EXPECTED=tests/expected/gui_hot_reload.out
if ! diff -u "$EXPECTED" "$GOT" > /dev/null; then
    echo "FAIL: 热加载读数与金标不一致"
    diff "$EXPECTED" "$GOT" | head -20
    echo "RESULT: FAIL"
    exit 1
fi
echo "PASS: GUI 热加载两档读数与金标一致（follow 出 r2、不跟随不出 r2）"
echo "RESULT: PASS"
exit 0
