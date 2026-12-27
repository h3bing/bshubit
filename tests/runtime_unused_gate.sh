#!/usr/bin/env bash
# ================================================================
# runtime.bs 反向前置门禁：新出现的“无使用证据 extern fn”必须显式登记
# ================================================================
# 背景：
#   tests/runtime_sync.sh 只验 A 方向（runtime.bs 声明 ⇒ bscc_runtime.h 有定义），
#   不验“声明是否还有人用”。runtime 瘦身的量具是
#   tests/tools/runtime_usage_report.py；本门把它接到判据上：
#
#     raw_hits == 0 且不在 tests/runtime_whitelist.txt ⇒ FAIL
#
# 为什么现在只判 raw_hits == 0，而不判 direct_calls == 0：
#   直接调用数为 0 但有字符串/注释/模板命中的那一类（如 hub_arena_init、
#   hub_string_u32）里有生成器模板引用，静态调用点无法证明它们没用。
#   先卡住“连文本出现都没有”的强候选，避免假红；后续把生成器模板扫描做进
#   量具后，再升级 direct_calls 判据。
#
# 用法: bash tests/runtime_unused_gate.sh
# 退出码: 0 = 无未登记的强候选；1 = 发现未登记强候选；2 = 量具/环境缺失
# ================================================================
source "$(dirname "$0")/paths.sh"
set -u
cd "$(dirname "$0")/.." || exit 1

REPORT=tests/tools/runtime_usage_report.py
WL=tests/runtime_whitelist.txt
BASE=tests/runtime_unused_baseline.txt
[ -f "$REPORT" ] || { echo "!! 缺少量具 $REPORT"; echo "RESULT: FAIL"; exit 2; }
[ -f "$WL" ] || { echo "!! 缺少白名单 $WL"; echo "RESULT: FAIL"; exit 2; }
[ -f "$BASE" ] || { echo "!! 缺少技术债基线 $BASE"; echo "RESULT: FAIL"; exit 2; }

OUT=$(mktemp "$BSH_TEMP/runtime_unused_gate.XXXXXX.json") || {
  echo "!! mktemp 失败"; echo "RESULT: FAIL"; exit 2;
}
trap 'rm -f "$OUT"' EXIT

if ! python3 "$REPORT" --json "$OUT" --whitelist "$WL" --baseline "$BASE" >/dev/null; then
  echo "!! 量具运行失败"; echo "RESULT: FAIL"; exit 2
fi

python3 - "$OUT" "$WL" "$BASE" <<'PY'
import json, sys
report, wlpath, basepath = sys.argv[1], sys.argv[2], sys.argv[3]
data = json.load(open(report, encoding='utf-8'))
novel = data.get('novel', [])
rows = data['rows']
wl = data['whitelist']
base = data['baseline']
# 同时检查基线里是否还留着“已经不算强候选”的旧条目：它说明瘦身状态变了，
# 要么该条目被重新使用，要么已删除；两种情况都必须更新基线，不许账本自己漂移。
unused = {r['name'] for r in rows if r['raw_files'] == 0}
stale = [n for n in base if n not in unused and n not in wl]
print('runtime extern fn = %d' % len(rows))
print('白名单 = %d' % len(wl))
print('技术债基线 = %d' % len(base))
print('raw_hits==0 且未登记 = %d' % len(novel))
print('基线中已不再是强候选 = %d' % len(stale))
bad = bool(novel or stale)
if novel:
    print('\n★ 未登记的新增强候选（确认后删除/下沉，或写入 %s 并写明理由）：' % basepath)
    for n in sorted(novel):
        print('   %s' % n)
if stale:
    print('\n★ 基线中已不再是强候选（请从 %s 删除，避免账本漂移）：' % basepath)
    for n in sorted(stale):
        print('   %s' % n)
if bad:
    print('RESULT: FAIL')
    sys.exit(1)
print('RESULT: PASS')
PY
exit $?
