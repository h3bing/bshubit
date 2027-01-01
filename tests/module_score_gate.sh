#!/usr/bin/env bash
# ================================================================
# @title: 模块评分门禁 — @score 格式/范围/证据一致性 + 试点覆盖
# @description:
#   模块四维评分（doc/fn/perf/test，见 docs/module_score.md）是给 agent 判断
#   "这个模块能不能信任、要不要修/进化"的依据。本门禁做两件事：
#     ① python3 tests/tools/module_score.py --check —— 校验 @score：
#        维度 0..4、avg/grade/trust 自洽、doc=4 必须有 8 个字段、
#        test>=3 必须有专属引用、perf>=3 必须有基准、fn>=3 不许有 TODO/stub；
#        **未评分模块数为 0（100% 覆盖基线）**。
#     ② 试点名单 tests/data/module_score_pilot.txt 里的模块必须已写 @score
#        （全量覆盖的子集，保留作回归样本）。
#   新模块在首次提交前必须补 @score；未评分即门禁红。
# @usage: bash tests/module_score_gate.sh
# @complexity: small
# ================================================================
set -u
cd "$(dirname "$0")/.." || exit 1

TOOL=tests/tools/module_score.py
PILOT=tests/data/module_score_pilot.txt

[ -f "$TOOL" ]  || { echo "!! 缺少 $TOOL"; echo "RESULT: FAIL"; exit 2; }
[ -f "$PILOT" ] || { echo "!! 缺少 $PILOT"; echo "RESULT: FAIL"; exit 2; }

echo "---- ① @score 格式/范围/证据一致性 ----"
if ! python3 "$TOOL" --check; then
  echo "RESULT: FAIL"
  exit 1
fi

echo "---- ② 试点名单（全量覆盖子集） ----"
fail=0
n=0
while IFS= read -r m; do
  m="${m%$'\r'}"
  case "$m" in ''|\#*) continue;; esac
  n=$((n + 1))
  if [ ! -f "$m" ]; then
    echo "!! 试点模块不存在: $m"
    fail=1
    continue
  fi
  if ! grep -q '^# @score:' "$m"; then
    echo "!! 试点模块未评分（缺 '# @score:'）: $m"
    fail=1
  fi
done < "$PILOT"
echo "试点模块：$n 份"

if [ "$fail" -ne 0 ]; then
  echo "RESULT: FAIL"
  exit 1
fi
echo "RESULT: PASS"
exit 0
