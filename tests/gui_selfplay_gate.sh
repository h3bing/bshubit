#!/usr/bin/env bash
# ================================================================
# 门：GUI 控件功能自交互（bug.md §417；账本未单列缺口名 —— 与 `gui_hot_reload_gate` 同型，
# 是「已实现能力的回归网」，不是「欠账的名字」）
#
# 被测的是**交付件本身**（bin/gui_demo_tabs.exe 在 Windows 真窗口下的 --selfplay），
# 不是重述一遍它的逻辑 —— 「真消息进 Win32 队列、命中件收到、状态翻对」这三件事
# 只有在真实窗口句柄上才算数。43 项断言覆盖：
#   · 页签/单选/折叠/列表滚轮/全量页 12 类控件同屏（结构性）
#   · 输入框聚焦键入 / Home 归位 / Delete / Tab 焦点环 / Enter 触发（键盘路径）
#   · slider / switch / checkbox / datetime / video toggle（状态翻转）
#   · 滚动条 DOWN+MOVE+UP 拖拽与轨道点击跳页（连续手势）
#   · modal 开合、resize 表面重建（窗口级）
#   · 第 35 项「绘制零负码」+ 第 36/37/39 项**像素级墨迹**：前 34 项全是状态/盒/命中，
#     它们全过也可能一帧都没画出去（❤ 缺字形那次 -251×8，状态全绿）。
#     sp_ink 数盒内与底色绝对差 >90 的像素，按钮/单行/多行都要有字。
#   · 页 8「陈列」：19 件控件在场（38）+ 落墨（39）+ video 素材挂上可播（40）
#   · 第 41 项 resize **控件盒随动**：同一 tv_a 盒宽在 960→440 前后必须变化 ——
#     只判表面重建（第 11 项）看不出「盒子跟着窗口重排」，这一条直接读控件盒。
#   · 折叠区点开（42）：收起态只看得见标题行，展开后正文（cc0）拿非零盒才算「展示过」。
#
# 读数与金标 tests/expected/gui_selfplay.out 逐行对表；另加三条语义闸（不进金标）：
#   ① 退出码必须 == fail 计数（demo 用 hub_win_quit(SP_FAILS)，这条钉住两者绑定）；
#   ② 独立计数器（帧/present/事件/路由）必须 >0 —— 断言恒真不会影响它们；
#   ③ 墨迹下界 >60 像素（防「阈值贴在噪声上」的恒真；当前基线 198~896，余量充足）。
# ★恒真防护（§423/§424）：门内对照臂跑第二遍 `--expect-fail 43`，断言 rc==1 且
#   stderr 出现 `selfplay 43 ok=0` ⇒ 断言有灵敏度；同一负档另经 **env 旋钮**
#   `GUI_SP_EXPECT_FAIL` 接进 gatebite 的「注入—落档—还原」登记表（设 43 ⇒ 正常臂
#   自己变红 ⇒ 门必须 FAIL）。默认不设 = 与接线前逐字节同一条命令。
source "$(dirname "$0")/paths.sh"
set -u
cd "$(dirname "$0")/.."

# Linux 无头机器上没有 DISPLAY，但门验的是「真窗口 + 真事件队列」，不能退回内存注入。
# xvfb-run 起的是真 X 服务（真实窗口句柄/事件泵），只是显示不落到物理屏幕。
# 有它就重 exec 一次；没有仍诚实红，不假装支持。
if [ -z "${DISPLAY:-}" ] && command -v xvfb-run >/dev/null 2>&1; then
    exec xvfb-run -a bash "$0" "$@"
fi

EXE="${GUI_DEMO:-bin/gui_demo_tabs.exe}"
[ -x "$EXE" ] || EXE="${EXE%.exe}"
if [ ! -x "$EXE" ]; then
    echo "FAIL: 交付件缺席（$EXE）—— 先重建 bin/gui_demo_tabs 再跑这道门"
    echo "RESULT: FAIL"
    exit 1
fi

GOT=$(mktemp "$BSH_TEMP/guisp.XXXXXX")
trap 'rm -f "$GOT"' EXIT
D=".temp/gui_self_gate"
rm -rf "$D"; mkdir -p "$D"

# timeout 是外天赋终：门禁自己绝不能挂死（§298 的天花板纪律）
# GUI_SP_EXPECT_FAIL（env 旋钮，§424）：透传给 demo 的 --expect-fail N，让**这一档**
# 能把自己按红 —— gatebite 的负档注入走的就是它。默认不设 ⇒ 数组空 ⇒ 命令不变。
NEG_ARGS=()
if [ -n "${GUI_SP_EXPECT_FAIL:-}" ]; then
    NEG_ARGS=(--expect-fail "$GUI_SP_EXPECT_FAIL")
fi
timeout 150 "$EXE" --window --selfplay --size 960x680 ${NEG_ARGS[@]+"${NEG_ARGS[@]}"} \
    > "$D/sp.out" 2> "$D/sp.err"
rc=$?

OK_LINES=$(grep -c '^selfplay [0-9][0-9]* ok=1 ' "$D/sp.err" || true)
ZERO_LINES=$(grep -c '^selfplay [0-9][0-9]* ok=0 ' "$D/sp.err" || true)
FAIL_CNT=$(sed -n 's/^selfplay: 完成 fail=\([0-9]*\) .*/\1/p' "$D/sp.err" | head -1)
WIN_LINE=$(sed -n 's/^gui_demo: 窗口退出 rc=\([0-9]*\) 帧=\([0-9]*\) present=\([0-9]*\) 事件=\([0-9]*\) 路由=\([0-9]*\) 丢=\([0-9]*\) 画败=\([0-9]*\).*/\1 \2 \3 \4 \5 \6 \7/p' "$D/sp.err" | head -1)

# 墨迹读数（demo 打印，门只做下界判定并原样回显，不做逐字对表 ——
# 字号/文案一变数值就变，硬编码成金标会把「主题微调」误判成功能退化；
# 而「有没有字」这个功能事实由 >60 的下界 + 断言 36/37 承担）
INK_ALL=$(sed -n 's/^selfplay ink all: bt=\([0-9]*\) in=\([0-9]*\) im=\([0-9]*\).*/\1 \2 \3/p' "$D/sp.err" | head -1)
INK_MUL=$(sed -n 's/^selfplay ink multi: a=\([0-9]*\) b=\([0-9]*\) bt=\([0-9]*\).*/\1 \2 \3/p' "$D/sp.err" | head -1)
echo "读数: exit=$rc ok=$OK_LINES ok0=$ZERO_LINES fail=$FAIL_CNT win=[$WIN_LINE]"
INK_GAL=$(sed -n 's/^selfplay ink gallery: bt=\([0-9]*\) in=\([0-9]*\) im=\([0-9]*\).*/\1 \2 \3/p' "$D/sp.err" | head -1)
echo "读数: ink_all=[$INK_ALL] ink_multi=[$INK_MUL] ink_gallery=[$INK_GAL]"

# ---- 语义闸：读不到判线即红（量具缺席不是通过，§207 那一族）----
[ -n "$FAIL_CNT" ] || { echo "FAIL: 没有 selfplay 完成行 —— 自交互没跑到收尾（窗口装配失败？）"; echo "RESULT: FAIL"; exit 1; }
[ -n "$WIN_LINE" ] || { echo "FAIL: 没有窗口退出行 —— 进程没走到 gui_app_run 的收口"; echo "RESULT: FAIL"; exit 1; }
[ -n "$INK_ALL" ] && [ -n "$INK_MUL" ] && [ -n "$INK_GAL" ] || { echo "FAIL: 缺墨迹读数行 —— 第 36/37/39 项的像素探针没出声"; echo "RESULT: FAIL"; exit 1; }

set -- $WIN_LINE
W_RC=$1; W_FRAMES=$2; W_PRES=$3; W_EVENTS=$4; W_ROUTED=$5; W_DROP=$6; W_DRAWFAIL=$7

# ① 退出码与 fail 计数绑定（demo 传的就是 SP_FAILS）
[ "$rc" = "$FAIL_CNT" ] || { echo "FAIL: 退出码 $rc != 自交互失败计数 $FAIL_CNT —— 两者绑定断了"; echo "RESULT: FAIL"; exit 1; }
# ② 独立计数器非零
[ "$W_FRAMES" -gt 0 ] && [ "$W_PRES" -gt 0 ] && [ "$W_EVENTS" -gt 0 ] && [ "$W_ROUTED" -gt 0 ] || {
    echo "FAIL: 帧/present/事件/路由 有零 —— 真消息链没在走（$WIN_LINE）"; echo "RESULT: FAIL"; exit 1; }
# ③ 墨迹下界：九个读数都要有字（当前基线最小 146，阈值 60 留 2 倍余量）
INK_MIN=60
set -- $INK_ALL; IA_BT=$1; IA_IN=$2; IA_IM=$3
set -- $INK_MUL; IM_A=$1; IM_B=$2; IM_BT=$3
set -- $INK_GAL; IG_BT=$1; IG_IN=$2; IG_IM=$3
if [ -z "${IG_BT:-}" ]; then echo "FAIL: gallery 墨迹读数解析为空"; echo "RESULT: FAIL"; exit 1; fi
if [ -z "${IA_BT:-}" ] || [ -z "${IM_BT:-}" ]; then
    echo "FAIL: 墨迹读数解析为空"; echo "RESULT: FAIL"; exit 1
fi
for v in "$IA_BT" "$IA_IN" "$IA_IM" "$IM_A" "$IM_B" "$IM_BT" "$IG_BT" "$IG_IN" "$IG_IM"; do
    if [ "$v" -le "$INK_MIN" ]; then
        echo "FAIL: 墨迹 $v <= 下界 $INK_MIN —— 该控件盒内无字（排版塌了或字形缺失）"
        echo "RESULT: FAIL"; exit 1
    fi
done

cat > "$GOT" <<EOF
exit_code=$rc
ok_count=$OK_LINES
zero_ok_count=$ZERO_LINES
win_rc=$W_RC
win_frames_gt0=$([ "$W_FRAMES" -gt 0 ] && echo 1 || echo 0)
win_presents_gt0=$([ "$W_PRES" -gt 0 ] && echo 1 || echo 0)
win_events_gt0=$([ "$W_EVENTS" -gt 0 ] && echo 1 || echo 0)
win_routed_gt0=$([ "$W_ROUTED" -gt 0 ] && echo 1 || echo 0)
win_dropped=$W_DROP
win_draw_fails=$W_DRAWFAIL
EOF

EXPECTED=tests/expected/gui_selfplay.out
if ! diff -u "$EXPECTED" "$GOT" > /dev/null; then
    echo "FAIL: 自交互读数与金标不一致"
    diff "$EXPECTED" "$GOT" | head -20
    echo "RESULT: FAIL"
    exit 1
fi
# ---- 对照臂（D-17）：故意弄红第 43 项，门必须判红 ----
# 「门全绿」只证明现在没坏；断言若被写死成恒真，正常臂照样绿（§291 恒红的门
# 等于没有门）。--expect-fail 43 把第 43 项的期望取反（收尾项，后续无 phase
# 读数变形），于是退出码应为 1、stderr 应出现 `selfplay 43 ok=0`。
timeout 150 "$EXE" --window --selfplay --size 960x680 --expect-fail 43 \
    > "$D/neg.out" 2> "$D/neg.err"
nrc=$?
NEG_RED=$(grep -c '^selfplay 43 ok=0 ' "$D/neg.err" || true)
if [ "$nrc" = "0" ] || [ "${NEG_RED:-0}" -eq 0 ]; then
    echo "FAIL: 对照臂没红（rc=$nrc，第 43 项 ok=0 行数=${NEG_RED:-0}）——"
    echo "      断言可能被写死成恒真，或 --expect-fail 没生效；门必须先能判红"
    echo "RESULT: FAIL"
    exit 1
fi
echo "对照臂: rc=$nrc，第 43 项已弄红（ok=0 × ${NEG_RED}）⇒ 断言有灵敏度"
echo "PASS: GUI 自交互 43 项全过（含第 43 项零行·tall 格）、退出码与失败计数绑定、真窗口计数非零、九处字面落墨均过下界，且对照臂可弄红"
echo "RESULT: PASS"
exit 0
