#!/usr/bin/env bash
# ================================================================
# 第 38 道门：bsclient `--user` 档案填充回归（自判红绿，无金标）
#
# 钉的是 2026-12-20 修的那个 P0 缺陷：bc_user_fill 按**页下标**分派到
# lg.*/ss.*/md.*/mm.* 这些只存在于 pages/archive/*.json 的 id，而客户端实际
# 只加载 pages/app.json（page=app.main，id 全是 sb.*/work.*）⇒ 带 --user 时
# 档案、会话、记忆三块**完全不上屏**，面板上永远是页面自带的示例文案。
# 修法是按帧里的 `page` 键分派 + 给没有 v 键的输入件补键。
#
# 判据不看 PNG（填充是文本层的事），只看 `--dump` 打出来的**帧 JSON**：
#   正臂 A（demo）    五个字段必须出现 demo 自己的数据；
#   正臂 B（default） 五个字段必须出现 default 自己的数据，且**不足的行必须为空**
#                     —— 页面示例文案（「第二轮 · SVG 平滑」）留在真实用户面板上
#                     就是真假混排，比不上屏更糟；
#   对照臂（不带 --user）必须仍是页面原文案 —— 证明填充只在 --user 时发生；
#   灵敏度臂 两份 dump 必须不同，且互不含对方的模型名 —— 证明不是把一份写死的文本
#             刷到每个用户头上；
#   负臂（不存在的用户）必须仍能渲染成功，且不得泄漏任何真实用户的数据。
# 裁判用 python3 解析 JSON（dump 行是 `dump[app] len=N {json}`）；裁判不在场就红，
# 不设 SKIP 档 —— 没有裁判的「绿」什么也没说。
# ================================================================
set -u
cd "$(dirname "$0")/.." || exit 1

# ★Windows 适配：原生 python 的 stdout 默认按 locale（GBK）编码，下面 v() 打印的
#   中文会被 GBK 编码后与脚本里的 UTF-8 字面量比较，全成乱码假红；钉成 UTF-8。
export PYTHONIOENCODING="utf-8"

EXE="${GUI_CLIENT:-bin/bsclient}"
[ -x "$EXE" ] || { echo "FAIL: 交付件缺席（$EXE）—— 先 make bin/bsclient"; echo "RESULT: FAIL"; exit 1; }
command -v python3 >/dev/null 2>&1 || { echo "FAIL: 裁判 python3 不在场（解析 dump JSON 要它）"; echo "RESULT: FAIL"; exit 1; }

D=".temp/bsclient_user_fill_gate"
rm -rf "$D"; mkdir -p "$D"
fail=0

# dump <tag> <extra args...> → 落 $D/<tag>.json，失败记红
dump() {
    local tag=$1; shift
    "$EXE" --pages L6-app/gui/pages --size 1000x700 --out "$D/$tag" --dump-full "$@" >"$D/$tag.out" 2>"$D/$tag.err"
    local rc=$?
    [ "$rc" -eq 0 ] || { echo "FAIL [$tag]: 退出码 $rc"; head -3 "$D/$tag.err"; fail=1; return; }
    python3 - "$D/$tag.out" "$D/$tag.err" "$D/$tag.json" <<'PY'
import json, sys
dst = sys.argv[3]
for src in sys.argv[1:3]:
    try:
        lines = open(src, encoding="utf-8", errors="replace")
    except OSError:
        continue
    for line in lines:
        p = line.find("{")
        if p < 0:
            continue
        try:
            obj = json.loads(line[p:])
        except Exception:
            continue
        if "tree" not in obj:
            continue          # 汇总行 {"pages":..} 不是帧
        open(dst, "w", encoding="utf-8").write(line[p:])
        sys.exit(0)
sys.exit(1)
PY
    [ -f "$D/$tag.json" ] || { echo "FAIL [$tag]: 没有可解析的 dump JSON"; fail=1; }
}

# v <tag> <节点id> → 打印该节点的 v（缺 v 键印 <NOV>）
v() {
    python3 - "$D/$1.json" "$2" <<'PY'
import json, sys
tree = json.load(open(sys.argv[1], encoding="utf-8"))["tree"]
want = sys.argv[2]
hit = []
def walk(n):
    if isinstance(n, dict):
        if n.get("i") == want:
            hit.append(n)
        for c in n.get("k", []) or []:
            walk(c)
walk(tree)
if not hit:
    print("<MISSING>")
elif "v" not in hit[0]:
    print("<NOV>")
else:
    print(hit[0]["v"])
PY
}

# eq <tag> <id> <期望> <说明>
eq() {
    local got; got=$(v "$1" "$2")
    if [ "$got" = "$3" ]; then
        echo "  ok  $4"
    else
        echo "FAIL [$1] $4：$2 期望「$3」实得「$got」"; fail=1
    fi
}

summary() { sed -n 's/.*\({"pages":[0-9]*,"rendered":[0-9]*,"failed":[0-9]*}\).*/\1/p' "$1" | tail -1; }

echo "---- 正臂 A：--user demo ----"
dump demo --user demo
if [ -f "$D/demo.json" ]; then
    eq demo sb.acct.user  "demo"                                       "用户名进输入框（补 v 键）"
    eq demo sb.acct.hint  "用户 演示用户 已就绪 · 目录 user/demo"       "提示行换成真实档案"
    eq demo sb.model.sel  "LongCat-2.5"                                "模型选择框"
    eq demo sb.model.ep   "https://api.example.com/v1/chat/completions" "端点输入框（补 v 键）"
    eq demo sb.chat.r1    "模型调参 · 温度与流式"                       "会话第一行来自 sessions/index.json"
    eq demo sb.mem.r1     "演示账号：温度固定 60，关闭流式输出"          "记忆第一行来自 memory/notes.json"
    [ "$(summary "$D/demo.out")" = '{"pages":1,"rendered":1,"failed":0}' ] \
        || { echo "FAIL [demo]: 汇总不是单页全渲染：$(summary "$D/demo.out")"; fail=1; }
fi

echo "---- 正臂 B：--user default（不足的行必须为空，不留页面示例文案）----"
dump deflt --user default
if [ -f "$D/deflt.json" ]; then
    eq deflt sb.acct.user  "default"                                    "用户名"
    eq deflt sb.acct.hint  "用户 默认用户 已就绪 · 目录 user/default"    "提示行"
    eq deflt sb.model.sel  "DeepSeek-V4-Pro"                            "模型选择框"
    eq deflt sb.chat.r1    "需求梳理 · bsclient 用户体系"                "会话第一行"
    eq deflt sb.mem.r1     "偏好中文回复，表达简洁专业"                   "记忆第一行"
    eq deflt sb.chat.r2    ""                                           "只有 1 条会话 ⇒ 第 2 行必须清空"
    eq deflt sb.chat.r4    ""                                           "第 4 行必须清空"
fi

echo "---- 对照臂：不带 --user 必须是页面原文案 ----"
dump nouser
if [ -f "$D/nouser.json" ]; then
    eq nouser sb.acct.hint "本地账户，凭据不落盘" "无用户时提示行保持页面文案"
    eq nouser sb.chat.r1   "第一轮 · 布局评审"   "无用户时会话行保持页面文案"
fi

echo "---- 灵敏度臂：两个用户的填充必须不同且互不串味 ----"
if [ -f "$D/demo.json" ] && [ -f "$D/deflt.json" ]; then
    if cmp -s "$D/demo.json" "$D/deflt.json"; then
        echo "FAIL [灵敏度]: demo 与 default 的帧完全相同 —— 填充是写死的"; fail=1
    else
        echo "  ok  两份帧不同"
    fi
    grep -q 'DeepSeek-V4-Pro' "$D/demo.json" && { echo "FAIL [灵敏度]: demo 帧里出现了 default 的模型名"; fail=1; }
    grep -q 'LongCat-2.5'    "$D/deflt.json" && { echo "FAIL [灵敏度]: default 帧里出现了 demo 的模型名"; fail=1; }
fi

echo "---- 负臂：不存在的用户必须照常渲染，且不泄漏任何真实用户数据 ----"
dump ghost --user nosuchuser_zzz
if [ -f "$D/ghost.json" ]; then
    [ "$(summary "$D/ghost.out")" = '{"pages":1,"rendered":1,"failed":0}' ] \
        || { echo "FAIL [负臂]: 未知用户下渲染失败：$(summary "$D/ghost.out")"; fail=1; }
    eq ghost sb.chat.r1 "（该用户还没有会话）"   "未知用户会话行必须是占位"
    eq ghost sb.mem.r1  "（该用户还没有记忆条目）" "未知用户记忆行必须是占位"
    for leak in 'DeepSeek-V4-Pro' 'LongCat-2.5' '需求梳理' '模型调参' '偏好中文回复' '演示账号'; do
        grep -q "$leak" "$D/ghost.json" && { echo "FAIL [负臂]: 未知用户帧里泄漏了「$leak」"; fail=1; }
    done
    echo "  ok  无数据泄漏"
fi

if [ "$fail" -ne 0 ]; then
    echo "RESULT: FAIL"
    exit 1
fi
echo "PASS: --user 填充上屏、余行清空、无用户不填、两用户互不串味、未知用户不泄漏"
echo "RESULT: PASS"
