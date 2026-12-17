#!/usr/bin/env bash
# ================================================================
# CI 入口 —— 与平台无关的那一份。
#
# 为什么要有这个文件（而不是把命令直接写进 .workflow/*.yml）：
#   本仓此前**没有任何 CI**（见 REVIEW_bshubit.md 的 P0）。补 CI 时最容易犯的错，
#   是把「跑什么」写死在某个平台的 yml 里 —— 于是换平台要重写、本地复现不了、
#   平台一改语法就静默不跑。这里把**判定逻辑**收在一处，yml 只负责「调它」。
#
# 分层（与 tests/all_gates.sh 的分层理由一致：慢的别塞进每次提交）：
#   --fast   构建 + 静态扫描 + 引导器健壮性        ≈ 1 分钟   ← 每次 push / PR
#   --full   上面 + 金标回归（tests/run.sh）        ≈ 15 分钟  ← 合并到主干 / 定时
#   --gates  上面 + 全部 41 道门禁（tests/all_gates.sh，道数以 GATES 数组现算）≈ 15 分钟 ← 发布前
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
python3 -c 'import lz4' 2>/dev/null || echo "   ⚠ python3 缺 lz4 —— lz4_bzip2_roundtrip 会红（apt: python3-lz4）"
python3 -c 'import cryptography' 2>/dev/null || echo "   ⚠ python3 缺 cryptography —— tls_net_con 会红（apt: python3-cryptography）"

# ---- 1. 干净构建 -------------------------------------------------
# ★ 从零构建，不用增量：CI 要验的正是「干净 clone 能不能起来」。
step "干净构建（make clean && make）" bash -c 'make clean >/dev/null 2>&1; make -s all'

# 产物自检：五个二进制都得在（bshost_only_rebuild.sh 也把它们算交付物）
for b in bscc bshost bslsp bsagent bsclientgui; do
  if [ ! -x "bin/$b" ]; then
    echo "!! 构建后 bin/$b 不存在或不可执行" >&2
    echo "RESULT: FAIL"
    exit 1
  fi
done
echo "   ✔ 五个产物齐备: bscc bshost bslsp bsagent bsclientgui"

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
