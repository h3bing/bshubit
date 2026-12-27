#!/bin/bash
# 诊断编码门禁（bug.md §294，缺口格 `T-TOOL-LEXDIAG`）：**编译器自己的诊断输出必须能
# 按 UTF-8 严格解码**。
#
# 为什么值得单独一道：把多字节字符的**原始字节**打进诊断，会让诊断文本本身不是合法
# UTF-8 ⇒ 任何按文本消费它的下游（金标比对、日志、`utf8_out` 那一族）都得先替它兜着。
# ★误诊成本比缺陷本身高：§290 记过一次 —— 同一形状先被当成「agent 写坏了会话文件」，
#   按字节增量解码数出 **4854 处假位点**，而真相是编译器打印源码片段时切开了一个
#   UTF-8 序列。
#
# 两侧都判（`bscc` 与 `bshost`）：修复必须**同时**落在 C 引导器与 BS 侧，只改一侧
# 会让 `bshost_cross` 红 —— 那一半由 `tests/diag_bytesync.sh` 单独把关。
# ★静默通过保护：夹具数必须 > 0，且每份夹具必须**真的出错**（`rc != 0` 且诊断非空）；
#   一份不再产诊断的夹具等于没有覆盖，那要报出来，不算绿（§292 同一族）。
source "$(dirname "$0")/paths.sh"
cd "$(dirname "$0")/.." || exit 1
R="$(pwd)"
W=$(mktemp -d "$BSH_TEMP/diagutf8.XXXXXX"); trap 'rm -rf "$W"' EXIT

if [ ! -x bin/bshost ] || [ ! -x bin/bscc ]; then echo "FAIL: bin/bshost 或 bin/bscc 不存在"; exit 1; fi
if ! command -v python3 >/dev/null 2>&1; then echo "FAIL: 需要 python3 做严格 UTF-8 解码"; exit 1; fi
. tests/diag_utf8_cases.sh || exit 1
diag_make_fixtures "$W" || { echo "FAIL: 造夹具失败"; exit 1; }

N=$(ls "$W"/*.bs 2>/dev/null | wc -l)
if [ "$N" -eq 0 ]; then
    echo "diag_utf8: **未处理任何文件**（夹具 0 份）—— 这不是通过" >&2
    exit 1
fi

pass=0; fail=0
decok() {   # 严格 UTF-8 解码；不可解码回 1，并把位点写到 stderr
    python3 - "$1" <<'PY'
import sys
try:
    open(sys.argv[1], 'rb').read().decode('utf-8')
except UnicodeDecodeError as e:
    sys.stderr.write('字节 %d（%s）\n' % (e.start, e.reason))
    sys.exit(1)
PY
}

for f in "$W"/*.bs; do
    name=$(basename "$f")
    bin/bscc "$f" --check --quiet > "$W/c.out" 2>&1; rc1=$?
    bin/bshost --root "$R" --check "$f" > "$W/b.out" 2>&1; rc2=$?

    if [ "$rc2" -ge 128 ]; then
        echo "FAIL $name: bshost 被信号杀死 (rc=$rc2)"; fail=$((fail+1)); continue
    fi
    if [ "$rc1" -eq 0 ] || [ ! -s "$W/c.out" ]; then
        echo "FAIL $name: 夹具不再出错（rc=$rc1、诊断为空）—— 覆盖损失，不是通过"
        fail=$((fail+1)); continue
    fi

    one=0
    if ! decok "$W/c.out" 2>"$W/why"; then
        echo "FAIL $name [C 侧] 诊断不是合法 UTF-8: $(cat "$W/why")"; one=1
    fi
    if ! decok "$W/b.out" 2>"$W/why"; then
        echo "FAIL $name [BS 侧] 诊断不是合法 UTF-8: $(cat "$W/why")"; one=1
    fi
    if [ "$one" -eq 0 ]; then
        echo "OK   $name （两侧诊断均可严格 UTF-8 解码，rc=$rc1）"; pass=$((pass+1))
    else
        fail=$((fail+1))
    fi
done

echo "------------------------------"
echo "diag_utf8: $N 份夹具，pass=$pass fail=$fail"
if [ "$fail" -ne 0 ]; then echo "RESULT: FAIL"; exit 1; fi
echo "RESULT: PASS"; exit 0
