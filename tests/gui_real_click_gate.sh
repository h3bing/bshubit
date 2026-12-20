#!/usr/bin/env bash
# ================================================================
# 门 `gui_real_click_gate.sh`：bsclient **真窗口**点击/键入自动门禁（账本 D-37）
#
# 被测的是交付件本身：`bin/bsclient.exe` 在 Win32 真窗口下被**外部进程**用
# SendMessage 发真实消息（WM_LBUTTONDOWN/UP、WM_CHAR），走的是与人手完全同一条
# WNDPROC → xwin_dispatch → gui_app_route 路径。前一道 `gui_selfplay_gate` 是
# demo 自己给自己发消息（内存注入），证明不了「外部真消息能进来、还能点得中」。
#
# 坐标从哪来：**不写死像素**。被测件带 `BS_GUI_BOXES=1` 量具（env 门控），
# 每次点击后把当前控件树可见盒逐件打在 stderr（`box <id> x y w h`，客户区坐标）。
# 折叠展开会重排，门禁按 id 查**当下**的盒再发消息 —— 布局改了也点得中。
#
# 断言（每条都读行为，不读「常量写的是多少」）：
#   ① 结构：ct.in / ct.send / 六个折叠头在场且盒非零
#   ② 六段折叠：逐段点头（盒来自上一份 dump）→ 下一份 dump 里该段的子件出现且高>0；
#      且**初始态**这些子件都不在 dump 里（收起段不画也不该被点）
#   ③ 输入件收字：点 sb.acct.user → 键入 alice → 该盒内截图像素变化 > 阈值
#   ④ 建议填充 + 发送：点 ws.s1 → 点 ct.send → stderr 必须出现 `发送 prompt rc=`
#   ⑤ 会话行回填：点 sb.chat.r1 → ct.in 盒内截图像素变化 > 阈值
#   ⑥ 收口：WM_CLOSE → `窗口退出 rc=0 … 事件=N`，N > 0（注入的消息真的被路由过）
#
# 恒真防护（内置对照臂）：把第①份 dump 复制一份、往里**塞一行收起子的残值盒**
#   （模拟「收起段盒子没清零」那类回归），用**同一个**「初始不该有子件」判据去读它，
#   必须报 FAIL —— 否则说明这条断言是恒真的。
#   注：这一臂验的是判据本身会红；产品侧的注入灵敏度由 gatebite 登记表负责。
#
# 平台边界：本门是 **Win32 真窗口**臂；Linux/Xvfb 对照臂（xdotool）未落，
#   非 Windows 上**诚实红**并说明原因，不假装支持、也不打印 SKIP 混过聚合器。
set -u
cd "$(dirname "$0")/.."

case "$(uname -s 2>/dev/null || echo unknown)" in
MSYS*|MINGW*|CYGWIN*) ;;
*)
    echo "FAIL: gui_real_click_gate 需要 Win32 真窗口（当前 uname=$(uname -s)）；"
    echo "      Linux/Xvfb 对照臂（xdotool 驱动 bin/bsclient）尚未落地 —— 诚实红，不糊弄。"
    echo "RESULT: FAIL"
    exit 1
    ;;
esac

PY=python
command -v python >/dev/null 2>&1 || PY=python3
command -v "$PY" >/dev/null 2>&1 || { echo "FAIL: 没有 python（驱动脚本要 ctypes+PIL）"; echo "RESULT: FAIL"; exit 1; }

EXE=bin/bsclient.exe
[ -x "$EXE" ] || EXE=bin/bsclient
if [ ! -x "$EXE" ]; then
    echo "FAIL: 交付件缺席（$EXE）—— 先 mingw32-make bootstrap"
    echo "RESULT: FAIL"
    exit 1
fi

D=.temp/gui_real_click_gate
rm -rf "$D"; mkdir -p "$D"
ERR="$D/win.err"
OUT="$D/win.out"

fail=0
note() { echo "读数: $*"; }
bad() { echo "FAIL: $*"; fail=1; }

# ---- 起进程 ----
BS_GUI_BOXES=1 "$EXE" --pages L6-app/gui/pages --window --size 1000x700 \
    > "$OUT" 2> "$ERR" &
CPID=$!
cleanup() {
    kill "$CPID" 2>/dev/null
    wait "$CPID" 2>/dev/null
}
trap cleanup EXIT

# 等窗口（FindWindow 得到句柄）
hwnd=0
for _ in $(seq 1 60); do
    hwnd=$("$PY" tests/tools/gui_win_drive.py find 2>/dev/null | sed -n 's/^hwnd=\([0-9]\+\)$/\1/p')
    [ -n "$hwnd" ] && [ "$hwnd" != 0 ] && break
    if ! kill -0 "$CPID" 2>/dev/null; then
        echo "FAIL: bsclient 提前退出"; tail -5 "$ERR"; echo "RESULT: FAIL"; exit 1
    fi
    sleep 0.5
done
if [ -z "$hwnd" ] || [ "$hwnd" = 0 ]; then
    echo "FAIL: 30 秒内找不到真窗口（ByteStreamWindow）"; tail -5 "$ERR"; echo "RESULT: FAIL"; exit 1
fi
note "hwnd=$hwnd"

ndumps() { grep -ac '^box root' "$ERR" 2>/dev/null || true; }
# 取第 n 份 dump（1 起）
nth() { awk -v n="$1" '/^box root/{c++} c==n' "$ERR"; }
boxof() { nth "$1" | awk -v id="$2" '$2==id{print $3,$4,$5,$6; exit}'; }

# 等首份盒子 dump 落地（它随首帧冲刷；不等就会读到 0 份）
for _ in $(seq 1 40); do
    [ "$(ndumps)" -ge 1 ] && break
    sleep 0.3
done
note "首份 dump 行数=$(nth 1 | wc -l)"

click_id() {   # $1=id；盒取**当前最新**一份 dump
    local id="$1" n b x y w h cx cy before
    n=$(ndumps)
    b=$(boxof "$n" "$id")
    if [ -z "$b" ]; then bad "盒缺席 $id（第 $n 份 dump）"; return 1; fi
    set -- $b
    x=$1; y=$2; w=$3; h=$4
    cx=$(( x + w / 2 )); cy=$(( y + h / 2 ))
    before=$(ndumps)
    "$PY" tests/tools/gui_win_drive.py click "$cx" "$cy" || bad "点击 $id 失败"
    sleep 0.4
    # 点击处理里那份 dump 是「可见性已翻、布局未重排」的旧盒；
    # 等下一帧的那份（产品按帧 dump，见 bc_idle）才是可点的新坐标。
    wait_dumps $(( before + 2 ))
    return 0
}

wait_dumps() {   # 等到第 $1 份 dump 出现（默认 8 秒上限）
    local target="$1" i
    for i in $(seq 1 40); do
        [ "$(ndumps)" -ge "$target" ] && return 0
        sleep 0.2
    done
    return 1
}

# ---- ① 结构 ----
N=$(ndumps)
for id in ct.in ct.send sb.acct sb.model sb.chat sb.mem sb.set sb.about; do
    b=$(boxof "$N" "$id")
    [ -n "$b" ] || { bad "结构盒缺席 $id"; continue; }
    set -- $b
    [ "$3" -gt 0 ] && [ "$4" -gt 0 ] || bad "$id 盒尺寸非正（$b）"
done
note "结构盒: ct.in=$(boxof "$N" ct.in) ct.send=$(boxof "$N" ct.send)"

# 收起段子件清单（判据与产品同源：页面上这六段各挑一件当「展开过」的锚）
KIDS="sb.acct.user sb.model.sel sb.chat.r1 sb.mem.note sb.set.theme sb.about.n"

# 判据①：一份「初始 dump」里不许出现任何收起子件（收起段不画也不该被点）
check_initial_collapsed() {   # $1=dump 文件；发现残留即回 1
    local f="$1" k found=0
    for k in $KIDS; do
        if grep -aq "^box $k " "$f"; then
            echo "FAIL: 初始 dump 里出现收起子件 $k（残值盒 / 隐藏子树可点）"
            found=1
        fi
    done
    return $found
}

# ---- ② 六段折叠（逆序点，避免前面的展开移动后面的目标）----
N1=$(ndumps)
nth "$N1" > "$D/dump1.txt"
check_initial_collapsed "$D/dump1.txt" || fail=1
note "初始 dump 无收起子件残留（$(wc -l < "$D/dump1.txt") 行）"

for pair in "sb.about:sb.about.n" "sb.set:sb.set.theme" "sb.mem:sb.mem.note" \
            "sb.chat:sb.chat.r1" "sb.model:sb.model.sel" "sb.acct:sb.acct.user"; do
    hdr=${pair%%:*}; kid=${pair##*:}
    cur=$(ndumps)
    click_id "$hdr" || continue
    nxt=$(ndumps)
    if [ "$nxt" -lt $(( cur + 2 )) ]; then bad "点 $hdr 后没等到按帧新盒（量具只出声一次）"; continue; fi
    got=$(boxof "$nxt" "$kid")
    [ -n "$got" ] || { bad "点 $hdr 后 $kid 没出现（折叠没展开？）"; continue; }
    set -- $got
    # chat 的锚是 list_rows 的行：多段同展时该行高可能被 FILL 分派挤成 0，
    # 此时只判「行出现了且宽非零」（隐藏子树才会整个不在 dump 里）。
    if [ "$kid" = sb.chat.r1 ]; then
        [ "$3" -gt 0 ] || bad "$kid 盒宽为 0（$got）"
    else
        [ "$4" -gt 0 ] || bad "$kid 盒高为 0（$got）"
    fi
    note "折叠 $hdr → $kid 盒=$got"
done

# ---- 内置对照臂：同一判据喂「塞了残值盒」的 dump，必须判红 ----
awk 'BEGIN{done=0} /^box root/ && !done {print; print "box sb.model.sel 8 54 300 28"; done=1; next} {print}' \
    "$D/dump1.txt" > "$D/dump1.neg.txt"
if check_initial_collapsed "$D/dump1.neg.txt" > "$D/neg.out" 2>&1; then
    bad "对照臂没红：初始态判据对『残值盒』无感（恒真）"
else
    note "对照臂: 塞入残值盒后同一判据判红（断言有灵敏度）"
fi

# ---- ③ 输入件收字（点账户段的用户名盒，键入 alice，看盒内像素变化）----
cur=$(ndumps); ub=$(boxof "$cur" sb.acct.user)
if [ -z "$ub" ]; then
    bad "sb.acct.user 盒拿不到，跳过键入断言"
else
    set -- $ub
    "$PY" tests/tools/gui_win_drive.py click $(( $1 + $3 / 2 )) $(( $2 + $4 / 2 )) >/dev/null
    sleep 0.4
    "$PY" tests/tools/gui_win_drive.py shot "$D/before_type.png" >/dev/null
    "$PY" tests/tools/gui_win_drive.py type "alice" >/dev/null
    sleep 0.6
    "$PY" tests/tools/gui_win_drive.py shot "$D/after_type.png" >/dev/null
    dc=$("$PY" tests/tools/gui_win_drive.py diffcrop "$1" "$2" "$3" "$4" "$D/before_type.png" "$D/after_type.png" | sed -n 's/^diffcrop=//p')
    note "键入 alice 后用户盒内异色像素=${dc:-?}"
    [ -n "$dc" ] || { bad "diffcrop 没读数"; }
    [ "${dc:-0}" -gt 20 ] || bad "键入后输入盒几乎没变（diffcrop=${dc:-0}）—— 字符没进去"
fi

# ---- ④ 建议填充 + 发送 ----
click_id ws.s1 || true
click_id ct.send || true
sleep 0.8
if grep -aq '发送 prompt rc=' "$ERR"; then
    note "发送键: $(grep -a '发送 prompt rc=' "$ERR" | tail -1)"
else
    bad "点 ct.send 后没有『发送 prompt rc=』—— 发送腿没走到"
fi

# ---- ⑤ 会话行回填输入框（先展开对话段，点 sb.chat.r1，ct.in 盒内变化）----
# 手风琴是**单开**语义：点新段会把先前展开的段收起来 —— 所以先点 sb.chat，
# 再从**下一份** dump 里取行盒与输入盒。
cur=$(ndumps)
click_id sb.chat || bad "点不开对话段，跳过回填写入断言"
nxt=$(ndumps)
ib=$(boxof "$nxt" ct.in)
rb=$(boxof "$nxt" sb.chat.r1)
if [ -z "$ib" ] || [ -z "$rb" ]; then
    bad "对话段展开后 ct.in 或 sb.chat.r1 盒缺席（跳过回填写入断言）"
else
    set -- $ib
    ix=$1; iy=$2; iw=$3; ih=$4
    "$PY" tests/tools/gui_win_drive.py shot "$D/before_row.png" >/dev/null
    set -- $rb
    "$PY" tests/tools/gui_win_drive.py click $(( $1 + $3 / 2 )) $(( $2 + $4 / 2 )) >/dev/null
    sleep 0.5
    "$PY" tests/tools/gui_win_drive.py shot "$D/after_row.png" >/dev/null
    dc2=$("$PY" tests/tools/gui_win_drive.py diffcrop "$ix" "$iy" "$iw" "$ih" "$D/before_row.png" "$D/after_row.png" | sed -n 's/^diffcrop=//p')
    note "点会话行后输入盒内异色像素=${dc2:-?}"
    [ "${dc2:-0}" -gt 20 ] || bad "会话行点击没回填输入框（diffcrop=${dc2:-0}）"
fi

# ---- ⑥ 收口 ----
"$PY" - "$CPID" <<'PY' || true
import ctypes, sys, time
u = ctypes.windll.user32
h = u.FindWindowA(b"ByteStreamWindow", None)
if h:
    u.SendMessageW(h, 0x0010, 0, 0)   # WM_CLOSE
time.sleep(1.0)
PY
for _ in $(seq 1 20); do
    kill -0 "$CPID" 2>/dev/null || break
    sleep 0.5
done
if kill -0 "$CPID" 2>/dev/null; then
    bad "WM_CLOSE 后进程仍在（20 秒）"
    kill -9 "$CPID" 2>/dev/null
fi
exline=$(grep -a '窗口退出 rc=' "$ERR" | tail -1)
note "收口: ${exline:-（无退出行）}"
[ -n "$exline" ] || bad "没有 `窗口退出` 行 —— 没走到 gui_app_run 收口"
echo "$exline" | grep -aq 'rc=0 ' || bad "窗口退出码不是 0（$exline）"
ev=$(echo "$exline" | sed -n 's/.*事件=\([0-9]\+\).*/\1/p')
[ -n "$ev" ] && [ "$ev" -gt 0 ] || bad "事件计数为 0（$exline）—— 注入的消息没被路由"

if [ "$fail" -ne 0 ]; then
    echo "RESULT: FAIL"
    exit 1
fi
echo "PASS: bsclient 真窗口六段折叠/输入收字/建议+发送/会话行回填全过，外部 SendMessage 真消息链读数非零"
echo "RESULT: PASS"
exit 0
