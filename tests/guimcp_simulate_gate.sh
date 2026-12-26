#!/bin/bash
# ================================================================
# 门：guimcp 消息模拟（无头事件注入 + 状态回执）
# ================================================================
# 需求：guimcp 不只「渲染一帧」，还要能在无头树里模拟用户操作并回状态，
# 让模型不启动真窗口也能验证交互。simulate 走真控件表（widget_ops_row_for
# 的 on_event），但按 node id 点名，不做像素命中。
# 判据：
#   ① click + type 两个事件都 applied；输入值出现在 receipt 的 boxes/text 里
#   ② toggle 一个 switch 后 value 从 0 变 1
#   ③ 未知 node id 不崩：applied=0，进程仍回合法 JSON-RPC
set -u
cd "$(dirname "$0")/.." || exit 1
EXE=bin/guimcp
[ -x "$EXE" ] || { echo "FAIL: 交付件缺席（$EXE）—— 先 make guimcp"; echo "RESULT: FAIL"; exit 1; }

D=.temp/guimcp_sim_gate
rm -rf "$D"; mkdir -p "$D"
fail=0
bad() { echo "FAIL: $*"; fail=1; }
say() { echo "读数: $*"; }

FRAME='{"page":"sim","rev":1,"tpl":"sim@1","tree":{"t":"pages","i":"root","l":{"dir":"v","gap":8,"grow":"fill","cross":0,"margin":12},"k":[{"t":"input_line","i":"in","v":"","l":{"basis":36,"cross":0}},{"t":"button","i":"b","v":"Go","l":{"basis":36,"cross":0}},{"t":"switch","i":"s","v":0,"l":{"basis":36,"cross":0}}]}}'

cat > "$D/req.jsonl" <<EOF
{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"simulate","arguments":{"frame":$FRAME,"events":[{"click":"b"},{"type":"in","text":"hello"},{"toggle":"s"}],"boxes":true,"text":true}}}
{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"simulate","arguments":{"frame":$FRAME,"events":[{"click":"nope"}],"boxes":true}}}
EOF

timeout 60 "$EXE" < "$D/req.jsonl" > "$D/out.jsonl" 2>"$D/err.log"
rc=$?
[ "$rc" -eq 0 ] || bad "guimcp rc=$rc"
[ "$(wc -l < "$D/out.jsonl")" = "2" ] || bad "应回两行，实际 $(wc -l < "$D/out.jsonl")"

python3 - "$D/out.jsonl" <<'PY'
import json, sys
rows = [json.loads(l) for l in open(sys.argv[1], encoding="utf-8") if l.strip()]
def inner(r):
    return json.loads(r["result"]["content"][0]["text"])
a = inner(rows[0])
assert a["seen"] == 3, a
assert a["applied"] == 3, a
rc = a["receipt"]
boxes = {b["id"]: b for b in rc["boxes"]}
assert boxes["in"]["text"] == "hello", boxes["in"]
assert boxes["s"]["value"] == 1, boxes["s"]
assert boxes["b"]["text"] == "Go", boxes["b"]
b = inner(rows[1])
assert b["seen"] == 1 and b["applied"] == 0, b
print("simulate: seen/applied/text/toggle/unknown 全部符合")
PY
[ $? -eq 0 ] || bad "simulate 读数不符合（applied/text/value）"
say "simulate: 3 事件 / 输入 hello / switch 1 / 未知 id 0"

if [ "$fail" -ne 0 ]; then
    echo "RESULT: FAIL"
    exit 1
fi
echo "RESULT: PASS"
exit 0
