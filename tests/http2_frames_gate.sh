#!/usr/bin/env bash
# http2_frames_gate.sh — HTTP/2 帧层门禁（账本 T-NET-05）
# 跑 tests/cases/http2_frames.bs：44 条判线 + 「ALL OK」；判线缺席/多出/
# 红格均红。§327：GOAWAY Last-Stream-ID 从载荷读（此前读帧头流号=语义错位）、
# PRIORITY 帧忽略（RFC 9113 弃用优先级）、CONTINUATION 换流号 -2、
# 声明长度越实拒 —— 各格均有反向注入（tests/tools/inject_http2.py 3/3 承重）。
source "$(dirname "$0")/paths.sh"
set -u
cd "$(dirname "$0")/.."
EXPECT=tests/expected/http2_frames.out
TMP=$(mktemp "$BSH_TEMP/http2f_gate.XXXXXX")
trap 'rm -f "$TMP"' EXIT

timeout 60 bin/bshost tests/cases/http2_frames.bs --run --quiet > "$TMP" 2>&1
rc=$?
if [ $rc -ne 0 ]; then
  echo "!! http2_frames 运行失败 rc=$rc"
  tail -5 "$TMP"
  echo "RESULT: FAIL"
  exit 1
fi

fails=0
while IFS= read -r want; do
  [ -z "$want" ] && continue
  if ! grep -qxF "$want" "$TMP"; then
    echo "!! 判线缺席/不符: $want"
    fails=$((fails + 1))
  fi
done < "$EXPECT"
extra=$(grep -c 'ok=0' "$TMP" || true)
if [ "$extra" -ne 0 ]; then
  echo "!! 实测红 $extra 条:"
  grep 'ok=0' "$TMP"
  fails=$((fails + 1))
fi
if ! grep -q '^ALL OK$' "$TMP"; then
  echo "!! 缺 ALL OK"
  fails=$((fails + 1))
fi
if [ $fails -ne 0 ]; then
  echo "http2_frames_gate: FAIL ($fails)"
  echo "RESULT: FAIL"
  exit 1
fi
echo "http2_frames_gate: PASS ($(grep -c 'ok=1' "$TMP") 判线)"
echo "RESULT: PASS"
