#!/usr/bin/env bash
# ================================================================
# 第 37 道门：bsclient 单页壳的渲染回归（自判红绿，无金标）
#
# 判据全部来自进程自己的读数（stdout 的 JSON 汇总 + stderr 的零行计数），
# 不逐字节比 PNG：版式/主题微调是常态，硬编码像素读数会把正常改动误判成退化。
# 正臂（四套主题各一遍 + 三档窗口尺寸）：
#   ① 汇总必须是 {"pages":1,"rendered":1,"failed":0}  —— app.json 解得出、画得出；
#   ② stderr 必须是 tall=0 short=0 —— 「想排却零行」两种病都为零（盒太矮 / 排版矛盾）；
#   ③ 产物必须是一张非空 PNG —— 汇总说画了，盘上就要真有。
#   尺寸那两档钉的是 `margin` 四边内缩之后的响应式：内容宽高都随窗口变，
#   子件仍是 cross:0 撑满，不许因写死宽度在缩窗时被裁成失败。
# 三条直判探针：
#   margin_probe   两行规格表在 100×100 里求解：四边同值 → `20 20 60 10`，
#                  四元 [5,6,7,8] → `5 6 88 10` —— 四边内缩真的进了盒代数；
#   list_varh_probe 三行 20/40/20 在三档滚动下逐格对表 —— 窗口按真实行高判；
#   input_sel_probe 选区/剪贴板/词编辑/控制字符 36 项全过；
#   accordion_probe 三枚 collapse 一枚收起：收起段只占 20 行高、另两枚平分剩余，
#                  全部展开时 66/67/67 —— 手风琴的空间重分配真的发生在布局里；
#   scroll_probe   通用滚动容器（WIDGET_SCROLL）三档滚动，窗口与 list_rows 同口径；
#   pages_probe    pages 选页键：缺席 -1 全画、v=1 只画/只命中第二块、帧层默认 -1；
#   frame_fuzz     固定种子的 300 轮字节变异：不崩、回码闭集、成功必带根；
#   lay_modes_probe grid/abs 盒读数 + 帧 l 键（dir/cols/gap/x/y）进规格表；
#   table_probe    table_view 的表头带（v = 表头高）与列线读数；
#   split_probe    分隔条拖动 200→260，抬起后悬停不再改，换帧清回 200
#                  —— 侧栏宽度是真的可拖，不是画了一条线；
#   ime_probe      IME 预编辑/提交事件经真路由到焦点输入件（正文只在提交时变）；
#   dirty_probe    输入件键入后 hits=+1 fulls=+0（旧行为 fulls=+1）
#                  —— impl 里的正文/光标真的进了脏签名；
#   clip_probe     完全出父盒的子树不画（out=0），父内照画（in=1600），
#                  部分相交只留交集（part=800 = 20×40）。
# 负臂（证明门不是恒真）：把发送按钮的文案换成一枚 WenKai 没有的字形（☑，README/H 节
# 探针在册），同一命令必须报 failed>0。若哪天字体补了这枚字形，负臂会先红，
# 提醒改用它 —— 恒真的负臂等于没有负臂（§291/§423 同族）。
# ================================================================
set -u
cd "$(dirname "$0")/.." || exit 1

EXE="${GUI_CLIENT:-bin/bsclient}"
[ -x "$EXE" ] || { echo "FAIL: 交付件缺席（$EXE）—— 先 make bin/bsclient"; echo "RESULT: FAIL"; exit 1; }

D=".temp/bsclient_pages_gate"
rm -rf "$D"
mkdir -p "$D"
fail=0

summary() { # 从 stdout 里取最后一条 JSON 汇总
    sed -n 's/.*\({"pages":[0-9]*,"rendered":[0-9]*,"failed":[0-9]*}\).*/\1/p' "$1" | tail -1
}

# run_pos <tag> <theme> <size>：一遍正臂
run_pos() {
    local tag=$1 th=$2 sz=$3
    local out="$D/$tag.out" err="$D/$tag.err"
    "$EXE" --pages L6-app/gui/pages --theme "resource/themes/$th.json" --size "$sz" --out "$D/$tag" >"$out" 2>"$err"
    local rc=$?
    local sum n
    sum=$(summary "$out")
    n=$(ls "$D/$tag"/*.png 2>/dev/null | wc -l)
    echo "读数 [$tag/$sz]: rc=$rc sum=${sum:-<无>} png=$n"
    [ "$rc" -eq 0 ] || { echo "FAIL [$tag]: 退出码 $rc"; fail=1; }
    [ "$sum" = '{"pages":1,"rendered":1,"failed":0}' ] || { echo "FAIL [$tag]: 汇总不是单页全渲染"; fail=1; }
    grep -q 'tall=0 short=0' "$err" || { echo "FAIL [$tag]: 零行计数不为零"; fail=1; }
    [ "$n" -eq 1 ] || { echo "FAIL [$tag]: 产物不是一张 PNG（$n）"; fail=1; }
}

for th in webadmin modern classic light; do
    run_pos "$th" "$th" 960x680
done
# 响应式：同一套页面在更小/更大的窗口里也必须单页全成（margin + cross:0 的判据）
run_pos "small" webadmin 800x600
run_pos "large" webadmin 1280x800

# ---- margin 直判：布局真的把四边内缩算进盒里 ----
BSHOST="${BSHOST:-bin/bshost}"
if [ -x "$BSHOST" ]; then
    if "$BSHOST" tests/probe/margin_probe.bs --run --quiet >"$D/margin.out" 2>&1; then
        got=$(tr -d '\r' <"$D/margin.out")
        want=$(printf '%s\n' '20 20 60 10' '5 6 88 10')
        echo "读数 [margin]: $(echo "$got" | tr '\n' ';')"
        [ "$got" = "$want" ] || { echo "FAIL [margin]: 期望 20 20 60 10 / 5 6 88 10，实得 $got"; fail=1; }
    else
        echo "FAIL [margin]: 探针跑不起来"
        tail -3 "$D/margin.out"
        fail=1
    fi
else
    echo "FAIL [margin]: 缺 bin/bshost（探针的裁判不在场）"
    fail=1
fi

# ---- 可变行高列表窗口：三行 20/40/20，三档滚动逐格对表 ----
if [ -x "$BSHOST" ]; then
    if "$BSHOST" tests/probe/list_varh_probe.bs --run --quiet >"$D/varh.out" 2>&1; then
        got=$(tr -d '\r' <"$D/varh.out")
        want=$(printf '%s\n' \
            '0 0 100 20;0 20 100 40;0 60 100 20;' \
            '0 0 100 0;0 0 100 40;0 40 100 20;' \
            '0 0 100 0;0 0 100 0;0 35 100 20;')
        [ "$got" = "$want" ] || { echo "FAIL [varh]: 窗口与真实行高不符"; echo "$got"; fail=1; }
        echo "读数 [varh]: $(echo "$got" | tail -1)"
    else
        echo "FAIL [varh]: 探针跑不起来"
        tail -3 "$D/varh.out"
        fail=1
    fi
else
    echo "FAIL [varh]: 缺 bin/bshost（探针的裁判不在场）"
    fail=1
fi

# ---- table_view 表头带：v 整数 = 表头高，带内铺满、带外零、列线在 ----
if [ -x "$BSHOST" ]; then
    if "$BSHOST" tests/probe/table_probe.bs --run --quiet >"$D/table.out" 2>&1; then
        got=$(tr -d '\r' <"$D/table.out" | tail -1)
        echo "读数 [table]: $got"
        [ "$got" = "hdr=1 out=1 cl=1" ] || { echo "FAIL [table]: 表头/列线读数不符：$got"; fail=1; }
    else
        echo "FAIL [table]: 探针跑不起来"
        tail -3 "$D/table.out"
        fail=1
    fi
fi

# ---- grid / abs 两种排法 + 帧里的 l 键 ----
if [ -x "$BSHOST" ]; then
    if "$BSHOST" tests/probe/lay_modes_probe.bs --run --quiet >"$D/laymodes.out" 2>&1; then
        got=$(tr -d '\r' <"$D/laymodes.out")
        want=$(printf '%s\n' \
            'grid=0 0 100 100;100 0 100 100;0 100 100 100;' \
            'abs=10 20 50 30;100 50 200 200;' \
            'pct=0 0 50 100;' \
            'rtl=170 0 30 60;120 0 50 60;' \
            'weight=0 0 50 60;50 0 100 60;150 0 50 60;' \
            'minmax=0 0 200 60;0 60 200 100;0 160 80 100;' \
            'frame2=5/9/3' \
            'ratio=0 0 100 50;' \
            'frame=2/2/4;3/7/9')
        [ "$got" = "$want" ] || { echo "FAIL [laymodes]: grid/abs 盒或 l 键不符"; echo "$got"; fail=1; }
        echo "读数 [laymodes]: $(echo "$got" | head -1)"
    else
        echo "FAIL [laymodes]: 探针跑不起来"
        tail -3 "$D/laymodes.out"
        fail=1
    fi
fi

# ---- 帧解析模糊测试：不许崩、回码在闭集、成功必带根 ----
if [ -x "$BSHOST" ]; then
    if "$BSHOST" tests/probe/frame_fuzz_probe.bs --run --quiet >"$D/fuzz.out" 2>&1; then
        got=$(tr -d '\r' <"$D/fuzz.out" | tail -1)
        echo "读数 [fuzz]: $got"
        [ "$got" = "fuzz runs=300 ok=37 neg=263 bad=0" ] || { echo "FAIL [fuzz]: 解析器行为漂移或出现坏回码：$got"; fail=1; }
    else
        echo "FAIL [fuzz]: 探针跑不起来（崩了就是证据）"
        tail -3 "$D/fuzz.out"
        fail=1
    fi
fi

# ---- pages 选页键：v 整数只画/只命中第几个孩子，缺席 = -1 全画 ----
if [ -x "$BSHOST" ]; then
    if "$BSHOST" tests/probe/pages_probe.bs --run --quiet >"$D/pages.out" 2>&1; then
        got=$(tr -d '\r' <"$D/pages.out" | tail -1)
        echo "读数 [pages]: $got"
        [ "$got" = "all=1600/1600/1600 sel=0/1600/0 hit0=r hit1=b1 frame=-1/1/-1" ] || { echo "FAIL [pages]: 选页/命中/默认不符：$got"; fail=1; }
    else
        echo "FAIL [pages]: 探针跑不起来"
        tail -3 "$D/pages.out"
        fail=1
    fi
fi

# ---- 通用滚动容器：与 list_rows 同一套窗口口径（行高不齐按真实累计高判窗） ----
if [ -x "$BSHOST" ]; then
    if "$BSHOST" tests/probe/scroll_probe.bs --run --quiet >"$D/scroll.out" 2>&1; then
        got=$(tr -d '\r' <"$D/scroll.out")
        want=$(printf '%s\n' \
            '0 0 100 20;0 20 100 40;0 60 100 20;' \
            '0 0 100 0;0 0 100 40;0 40 100 20;' \
            '0 0 100 0;0 0 100 0;0 35 100 20;')
        [ "$got" = "$want" ] || { echo "FAIL [scroll]: 通用滚动容器窗口不符"; echo "$got"; fail=1; }
        echo "读数 [scroll]: $(echo "$got" | tail -1)"
    else
        echo "FAIL [scroll]: 探针跑不起来"
        tail -3 "$D/scroll.out"
        fail=1
    fi
fi

# ---- 手风琴：收起的 collapse 只占标题行，其余段分走空间 ----
if [ -x "$BSHOST" ]; then
    if "$BSHOST" tests/probe/accordion_probe.bs --run --quiet >"$D/accord.out" 2>&1; then
        got=$(tr -d '\r' <"$D/accord.out")
        want=$(printf '%s\n' \
            '0 0 100 90;0 90 100 20;0 110 100 90;' \
            '0 0 100 66;0 66 100 67;0 133 100 67;')
        [ "$got" = "$want" ] || { echo "FAIL [accordion]: 收起段不缩或 FILL 分配错"; echo "$got"; fail=1; }
        echo "读数 [accordion]: $(echo "$got" | head -1)"
    else
        echo "FAIL [accordion]: 探针跑不起来"
        tail -3 "$D/accord.out"
        fail=1
    fi
fi

# ---- 盒级剔除：完全出父盒的子树不画（覆盖层例外） ----
if [ -x "$BSHOST" ]; then
    if "$BSHOST" tests/probe/clip_probe.bs --run --quiet >"$D/clip.out" 2>&1; then
        got=$(tr -d '\r' <"$D/clip.out" | tail -1)
        echo "读数 [clip]: $got"
        [ "$got" = "in=1600 out=0 part=800" ] || { echo "FAIL [clip]: 剔除读数不符：$got"; fail=1; }
    else
        echo "FAIL [clip]: 探针跑不起来"
        tail -3 "$D/clip.out"
        fail=1
    fi
fi

# ---- IME 事件走到焦点输入件（预编辑 / 提交） ----
if [ -x "$BSHOST" ]; then
    if "$BSHOST" tests/probe/ime_probe.bs --run --quiet >"$D/ime.out" 2>&1; then
        got=$(tr -d '\r' <"$D/ime.out" | tail -1)
        echo "读数 [ime]: $got"
        [ "$got" = "pre=2/1 clamp=2 buflen=3 after=6 pafter=0" ] || { echo "FAIL [ime]: 预编辑/提交读数不符：$got"; fail=1; }
    else
        echo "FAIL [ime]: 探针跑不起来"
        tail -3 "$D/ime.out"
        fail=1
    fi
fi

# ---- 输入件键入走脏矩形（不是整帧） ----
if [ -x "$BSHOST" ]; then
    if "$BSHOST" tests/probe/dirty_probe.bs --run --quiet >"$D/dirty.out" 2>&1; then
        got=$(tr -d '\r' <"$D/dirty.out" | tail -1)
        echo "读数 [dirty]: $got"
        [ "$got" = "text=abcX hits=+1 fulls=+0" ] || { echo "FAIL [dirty]: 键入没走脏矩形：$got"; fail=1; }
    else
        echo "FAIL [dirty]: 探针跑不起来"
        tail -3 "$D/dirty.out"
        fail=1
    fi
fi

# ---- 分隔条拖动：运行期布局覆盖（200 → 拖到 260 → 换帧清回 200） ----
if [ -x "$BSHOST" ]; then
    if "$BSHOST" tests/probe/split_probe.bs --run --quiet >"$D/split.out" 2>&1; then
        got=$(tr -d '\r' <"$D/split.out" | tail -1)
        echo "读数 [split]: $got"
        [ "$got" = "w0=200 w1=260 w2=260 w3=200 hits=+1 missHits=+0 " ] || { echo "FAIL [split]: 拖动/清覆盖读数不符：$got"; fail=1; }
    else
        echo "FAIL [split]: 探针跑不起来"
        tail -3 "$D/split.out"
        fail=1
    fi
fi

# ---- 输入件选区/剪贴板：探针自己断言并以 fail 计数作退出码 ----
if [ -x "$BSHOST" ]; then
    if "$BSHOST" tests/probe/input_sel_probe.bs --run --quiet >"$D/sel.out" 2>&1; then
        echo "读数 [input]: $(tail -1 "$D/sel.out")"
    else
        echo "FAIL [input]: 选区/剪贴板探针红"
        tail -5 "$D/sel.out"
        fail=1
    fi
fi

# ---- 负臂：缺字必须让这一页出声失败（不然上面那些只是「跑了」） ----
NEG="$D/neg"
mkdir -p "$NEG"
cp L6-app/gui/pages/*.json "$NEG/"
sed -i 's/发送/☑发送/' "$NEG/app.json"
"$EXE" --pages "$NEG" --theme resource/themes/webadmin.json --out "$D/negout" >"$D/neg.out" 2>"$D/neg.err"
sum=$(summary "$D/neg.out")
echo "读数 [负臂]: sum=${sum:-<无>}"
case "$sum" in
    *'"failed":0'*) echo "FAIL [负臂]: 缺字页照样全渲染成功 —— 负臂恒真，门没有灵敏度"; fail=1 ;;
    '') echo "FAIL [负臂]: 没有汇总行"; fail=1 ;;
    *) : ;;
esac

if [ "$fail" -ne 0 ]; then
    echo "RESULT: FAIL"
    exit 1
fi
echo "PASS: 四主题 + 三尺寸单页全渲染、零行计数为零、缺字负臂可弄红"
echo "RESULT: PASS"
