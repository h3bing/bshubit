#!/usr/bin/env bash
# ================================================================
# CI 入口 —— 与平台无关的那一份。
#
# 为什么要有这个文件（而不是把命令直接写进 .workflow/*.yml）：
#   本仓此前**没有任何 CI**（见历史评估报告 P0）。补 CI 时最容易犯的错，
#   是把「跑什么」写死在某个平台的 yml 里 —— 于是换平台要重写、本地复现不了、
#   平台一改语法就静默不跑。这里把**判定逻辑**收在一处，yml 只负责「调它」。
#
# 分层（与 tests/all_gates.sh 的分层理由一致：慢的别塞进每次提交）：
#   --fast   构建 + 静态扫描 + 引导器健壮性        ≈ 1 分钟   ← 每次 push / PR
#   --full   上面 + 金标回归（tests/run.sh）        ≈ 15 分钟  ← 合并到主干 / 定时
#   --gates  上面 + 全部门禁（tests/all_gates.sh，道数以 GATES 数组现算）≈ 15 分钟 ← 发布前
#
# 退出码：0 = 全绿，1 = 至少一道红。**任何一道红都当场退出**，不继续往下跑
#   —— 后面的门禁在编译器已经坏掉时给出的读数没有意义，只会把日志刷长。
#
# 用法：
#   bash tests/ci.sh            # 默认 --fast
#   bash tests/ci.sh --full
#   bash tests/ci.sh --gates
# ================================================================
set -u

cd "$(dirname "$0")/.." || exit 1

MODE=fast
case "${1:---fast}" in
  --fast)  MODE=fast ;;
  --full)  MODE=full ;;
  --gates) MODE=gates ;;
  -h|--help)
    sed -n '2,25p' "$0" | sed 's/^# \{0,1\}//'
    exit 0 ;;
  *)
    echo "未知参数: '$1' —— 只认 --fast / --full / --gates" >&2
    exit 1 ;;
esac

# 每道门自己印 RESULT: PASS/FAIL；这里只做「红就停」的串联。
# ★ 不吞输出：CI 日志是唯一现场，管道里加 tail 会把红的原因截掉。
step() {
  local label="$1"; shift
  echo ""
  echo "================================================================"
  echo "== $label"
  echo "================================================================"
  if ! "$@"; then
    echo ""
    echo "!! CI 在「$label」这一步红了 —— 后续步骤不再执行（前面的读数已不可信）" >&2
    echo "RESULT: FAIL"
    exit 1
  fi
}

echo "=== ByteStream CI（模式：$MODE）==="
echo "工作目录: $(pwd)"
echo "编译器:   $(gcc --version 2>/dev/null | head -1 || echo 'gcc 缺失')"

# ---- 0. 依赖自检 -------------------------------------------------
# 缺依赖时**当场红**，不静默跳过：本仓的教训是「静默跳过比报错更危险」
# （tests/all_gates.sh 头注里那几道恒红的门就是这么来的）。
missing=""
for t in gcc make python3; do
  command -v "$t" >/dev/null 2>&1 || missing="$missing $t"
done
if [ -n "$missing" ]; then
  echo "!! 缺少必需工具:$missing" >&2
  echo "RESULT: FAIL"
  exit 1
fi
# libtcc 不只是「头文件在不在」：API 代次（master 已改 tcc_relocate 签名）、
# 归档里的 tcc_new、tcc 包的 sysinclude 都会让干净构建**在链 C 产物那一步**
# 才炸，而那时的报错（tcc: undefined symbol / include file not found）与
# 「实现写错了」长得一模一样。这一段交给预检门一次判完（bug.md §348）。
step "依赖预检（tests/deps_preflight.sh）" bash tests/deps_preflight.sh

# 入仓卫生：可执行件与凭据样式（0.3 秒）。它判的两类东西「推上去就抹不掉」，
# 所以既在 pre-push 拦，也在 CI 里留一道（有人 --no-verify 时就靠这里兜底）。
step "入仓卫生（tests/hygiene_scan.sh）" bash tests/hygiene_scan.sh
# 测试侧依赖：缺了对应门禁会红，这里提前说清楚是缺依赖而不是实现坏了
python3 -c 'import lz4' 2>/dev/null || echo "   ⚠ python3 缺 lz4 —— 仅夹具再生成需要；跑 lz4_bzip2_roundtrip 不需要（已换纯 Python lz4_ref.py）"
python3 -c 'import cryptography' 2>/dev/null || echo "   ⚠ python3 缺 cryptography —— tls_net_con 会红（apt: python3-cryptography）"

# ---- 0.5 入口不漂移 -------------------------------------------------
# ci.yml 里的 job 若各自重写一套命令，这份文件就白写了（它头注自己就是这么说的）。
# 这道 0.2 秒的自检钉住「yml 真的调 ci.sh、ci.sh 不写死道数与产物清单」。
step "CI 入口不漂移（tests/ci_entry_sync.sh）" bash tests/ci_entry_sync.sh

# 封闭系统/运行时最小化：新增 C 运行时 extern 判红，优先用 BS 实现。
step "运行时依赖台账（tests/runtime_deps.sh）" bash tests/runtime_deps.sh

# P3-01 守护：kill -9 后 1 秒内重启、--max-restarts 上限、正常退出不重启；
# 另钉住 deploy/bsagent.service 的 Restart=always/RestartSec=1。
step "bsagent 守护（tests/bsagent_watchdog.sh）" bash tests/bsagent_watchdog.sh

# ---- 1. 干净构建 -------------------------------------------------
# ★ 从零构建，不用增量：CI 要验的正是「干净 clone 能不能起来」。
step "干净构建（make clean && make）" bash -c 'make clean >/dev/null 2>&1; make -s all'

# 产物自检：**清单不写死**，直接读 Makefile 的 `bootstrap:` 依赖行。
# 写死过一次「五个产物」（bscc bshost bslsp bsagent bsclientgui），而 bootstrap 实际
# 交付六件 —— bsagentgui 与 bsclient **没人验**。bsclient 正是本轮修了 --user 填充
# 缺陷的那个交付件：它要是没构建出来，CI 照样绿。清单从这里现算，加交付件不用改两处。
want=$(sed -n 's/^bootstrap:[[:space:]]*//p' Makefile | tr ' ' '\n' | grep '^bin/' || true)
if [ -z "$want" ]; then
  echo "!! 从 Makefile 读不到 bootstrap 的交付物清单（格式变了？）—— 不猜、不给默认清单" >&2
  echo "RESULT: FAIL"
  exit 1
fi
n=0
for b in $want; do
  n=$((n + 1))
  if [ ! -x "$b" ]; then
    echo "!! 构建后 $b 不存在或不可执行" >&2
    echo "RESULT: FAIL"
    exit 1
  fi
done
echo "   ✔ $n 件产物齐备（清单取自 Makefile bootstrap）: $(echo "$want" | tr '\n' ' ')"

# gui_selfplay_gate 的被测件不在 bootstrap 里（它在 demo 段）：不建它，--gates 档
# 会在「交付件缺席」上假红。干净构建后补建一次（约 1 秒）。
step "补建 gui_demo_tabs（gui_selfplay_gate 的被测件）" make -s bin/gui_demo_tabs

# MCP 服务端也是发布件（`make install`/`make dist` 都带它们），而 bootstrap
# 只建 CLI。干净构建后不建一次，`make mcp` 的编译回归要等人工打包才发现。
step "构建 MCP 交付件（make mcp）" make -s mcp
for b in bin/imagemcp bin/audiomcp bin/videomcp bin/guimcp bin/gismcp bin/binmcp bin/docmcp bin/gbcadmcp; do
  if [ ! -x "$b" ]; then
    echo "!! 构建后 $b 不存在或不可执行" >&2
    echo "RESULT: FAIL"
    exit 1
  fi
done
echo "   ✔ 8 件 MCP 交付件齐备: bin/imagemcp bin/audiomcp bin/videomcp bin/guimcp bin/gismcp bin/binmcp bin/docmcp bin/gbcadmcp"

# ---- 1.5 工具数断言单一来源（bug.md §348）------------------------
# 「注册表加了工具、用例里的字面量没跟着改」是 §346 真实发生过的一类漂移
# （ckb_tools 期望 8、实得 11，直到全量回归才红）。这道门 0.3 秒，直接问
# 注册表要真实值，再逐条比对用例里的字面量 —— 漂移在提交时就红，而不是
# 等到某天有人跑全量。
step "工具数断言单一来源（tests/tool_count_sync.sh）" bash tests/tool_count_sync.sh

# ---- 2. 静态扫描（221 个 .bs 文件）-------------------------------
step "静态扫描（tests/scan.sh）" bash tests/scan.sh

# ---- 3. 引导器健壮性（崩溃回归）----------------------------------
step "引导器健壮性（tests/compiler_robustness.sh）" bash tests/compiler_robustness.sh

# ---- 3.5 欠账账本可信（DEBT.md）-----------------------------------
# ★ 为什么进**快档**而不是 --gates：它 0.4 秒，判的是「已知欠账有没有被悄悄删掉」。
#   这件事**每次提交都可能发生**（有人顺手删一条「已经不想修了」的账），
#   而它一旦发生，代价是「下一轮的人读不到 = 这笔账重新变成没人记得」。
#   0.4 秒买这个，比任何一道 60 秒的门都划算。
#   它判的不是「欠账还完了没有」—— 那不可能全绿，恒红的门没人看（§291）。
step "欠账账本可信（tests/debt_ledger.sh）" bash tests/debt_ledger.sh

# ---- 4. 金标回归（--full 起）-------------------------------------
if [ "$MODE" = full ] || [ "$MODE" = gates ]; then
  step "金标回归（tests/run.sh）" bash tests/run.sh
fi

# ---- 5. 全部门禁（--gates）---------------------------------------
if [ "$MODE" = gates ]; then
  step "全部门禁（tests/all_gates.sh）" bash tests/all_gates.sh
fi

echo ""
echo "================================================================"
echo "CI 全绿（模式：$MODE）"
echo "RESULT: PASS"
exit 0
