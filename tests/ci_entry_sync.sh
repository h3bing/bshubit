#!/usr/bin/env bash
# ================================================================
# CI 入口不漂移自检（0.2 秒，平台无关）
#
# 钉的是 2026-12-20 查出的三处漂移：
#   ① .github/workflows/ci.yml **从不调用 tests/ci.sh** —— ci.sh 头注写着
#      「判定逻辑收在一处，yml 只负责调它」，而三个 job 各自重写了一套命令。
#      于是 ci.sh 里那几道（依赖预检 / 入仓卫生 / 工具数 / 欠账账本 / 引导器
#      健壮性）在 CI 上**从来没跑过**，本地也没人跑它 —— 一份没人调用的入口
#      与不存在等价，而且它看起来还在。
#   ② ci.sh 的产物自检写死「五个二进制」，而 Makefile 的 bootstrap 交付六件：
#      bsagentgui 与 bsclient 没人验（bsclient 正是本轮修了 --user 填充的那个）。
#   ③ ci.sh 头注写死「全部 42 道门禁」，门禁加了第 43 道（bsclient_user_fill_gate）
#      之后这句话就是错的 —— 给人看的那份覆盖面白纸黑字地讲错了。
#
# 判据（全部是静态的，不构建、不跑门禁）：
#   A. ci.yml 里必须真的出现 `tests/ci.sh`；
#   B. ci.sh 的产物清单必须取自 Makefile（出现 `bootstrap:` 解析），且**不得**
#      再出现写死的产物名字面量列表；
#   C. ci.sh 里不得出现写死的门禁道数（`N 道门禁`）。
# 反向臂：把 ci.yml 里的调用删掉 / 把 ci.sh 改回写死清单，本门必须红 ——
# 这三条各自都做过一次「两侧同时匹配不上」的错（见 all_gates.sh 头注 §118），
# 所以下面每条都先确认「量具自己看得见目标」，看不见就红而不是绿。
# ================================================================
set -u
cd "$(dirname "$0")/.." || exit 1

YML=".github/workflows/ci.yml"
CI="tests/ci.sh"
MK="Makefile"
fail=0
bad() { echo "FAIL $1"; fail=1; }

for f in "$YML" "$CI" "$MK"; do
  [ -f "$f" ] || { echo "FAIL 被检文件缺席: $f"; echo "RESULT: FAIL"; exit 1; }
done

# ---- 量具自检：三个目标文件都得有非空内容（否则下面全是「匹配不上」= 假绿）----
for f in "$YML" "$CI" "$MK"; do
  [ -s "$f" ] || { echo "FAIL $f 是空文件 —— 量具失明"; echo "RESULT: FAIL"; exit 1; }
done

# ---- A. yml 必须真的调 ci.sh ----
# ★判据是「有一条 run 行真的执行 tests/ci.sh」，不是「文件里出现过这个字符串」——
# 注释、step 标题里写着「tests/ci.sh」也算命中的话，把调用删掉这门照样绿
# （反向注入实测过：只删 run 行时旧判据仍 ok）。
if grep -Eq '^[[:space:]]*(run:[[:space:]]*)?(bash|sh)[[:space:]]+tests/ci\.sh' "$YML"; then
  echo "  ok  ci.yml 有一条 run 行真的执行 tests/ci.sh"
else
  bad "ci.yml 里没有真正执行 tests/ci.sh 的 run 行 —— 「判定逻辑收在一处」是假的"
fi

# ---- B. 产物清单取自 Makefile，且不再写死 ----
if grep -q 'bootstrap:' "$CI"; then
  echo "  ok  ci.sh 从 Makefile 的 bootstrap 行现算产物清单"
else
  bad "ci.sh 没有解析 Makefile 的 bootstrap: 行 —— 产物清单又写死了"
fi
if grep -q 'for b in bscc bshost' "$CI"; then
  bad "ci.sh 里仍有写死的产物清单（bscc bshost …）"
fi
# Makefile 那条 bootstrap 行本身要能解析出至少 5 件，否则上面那条是空转
_n=$(sed -n 's/^bootstrap:[[:space:]]*//p' "$MK" | tr ' ' '\n' | grep -c '^bin/')
if [ "$_n" -ge 5 ]; then
  echo "  ok  Makefile bootstrap 行解析出 $_n 件交付物"
else
  bad "Makefile 的 bootstrap: 行只解析出 $_n 件 bin/ 交付物 —— 量具可能失明"
fi

# ---- C. 不得写死门禁道数 ----
if grep -n '[0-9]\+ 道门禁' "$CI" | grep -v '现算' >/dev/null 2>&1; then
  bad "ci.sh 里写死了门禁道数：$(grep -n '[0-9]\+ 道门禁' "$CI" | grep -v '现算' | head -2 | tr '\n' ' ')"
else
  echo "  ok  ci.sh 没有写死门禁道数"
fi

if [ "$fail" -ne 0 ]; then
  echo "RESULT: FAIL"
  exit 1
fi
echo "PASS: yml 调 ci.sh、产物清单现算、道数不写死"
echo "RESULT: PASS"
