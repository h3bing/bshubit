# ================================================================
# ByteStream — 从零构建
#
#   make            # 引导编译器 bin/bscc + 自举产物 bin/bshost / bin/bslsp
#   make deps       # 依赖预检（libtcc 头/库/符号/tcc sysinclude，见 tests/deps_preflight.sh）
#   make test       # 静态扫描 + 金标回归 + 引导器健壮性（本机实测约 11 分钟）
#   make gates      # 全部门禁（约 13 分钟，见 tests/all_gates.sh）
#   make ci         # CI 入口（默认快档 ≈1 分钟；CI_MODE=--full/--gates 切全量，见 tests/ci.sh）
#   make hooks      # 启用 .githooks/pre-push（推送前自动跑 scan + 健壮性）
#   make clean
#
# 依赖（Debian/Ubuntu）：
#   sudo apt-get install -y build-essential libtcc-dev tcc zlib1g-dev
#   ★libtcc-dev 只给 libtcc.a 与 libtcc.h；<stddef.h> 等 TCC 自带头文件在
#     tcc 包里 —— 两个都要装，否则 libtcc 编译任何程序都报
#     "include file 'stddef.h' not found"。
#   ★非标准安装前缀（自建 tcc / 容器）用 LIBTCC_DIR=<prefix> 指定，布局按
#     include/libtcc.h、lib/libtcc.a、lib/tcc/include/。判据不是「文件在不在」
#     而是「API 代次在不在」：libtcc.h 必须含 TCC_RELOCATE_AUTO（本仓适配
#     tinycc 0.9.27；master 已改单参签名，见 tests/deps_preflight.sh）。
# 测试侧另需（缺了对应门禁会红，不会静默跳过）：
#   sudo apt-get install -y python3-cryptography python3-lz4
#   （tls_net_con 生成 PKI 夹具、lz4_bzip2_roundtrip 解压中间产物）
#   ★PATH 里若有别的 python3（venv/conda/uv）遮住 /usr/bin/python3，
#     apt 装的这两个包（C 扩展，ABI 绑定系统 3.12）会 import 失败，
#     lz4_bzip2_roundtrip 会红。判据：python3 -c 'import lz4.frame' 必须通。
#     venv 场景用 uv pip install lz4 cryptography 装进当前解释器。
#
#   make asan       # 另建 bin/bscc-asan（ASan/LSan），用于复查内存安全
#
# 产物（.gitignore 忽略，不入库）：
#   bin/bscc   C 引导编译器（唯一需要 C 工具链的一步）
#   bin/bshost 自举编译器（L6-app/compiler/bs_host.bs）
#   bin/bslsp  语言服务器（L6-app/compiler/bs_lsp.bs）
# ================================================================
CC       = gcc
CFLAGS   = -O2
# libtcc 头文件位置随发行版而异：Debian/Ubuntu 装在 /usr/include，
# 部分 tcc 安装放在 /usr/include/tcc。两个都试，缺失的 -I 目录 gcc 会忽略。
TCC_INC  ?= $(shell test -f /usr/include/tcc/libtcc.h && echo -I/usr/include/tcc)
TCC_LIBS ?= -ltcc -ldl -lm -lz -lpthread

BSCC   := bin/bscc
BSHOST := bin/bshost
BSLSP  := bin/bslsp
# tests/bshost_only_rebuild.sh 把这两个也算「交付物」（[2b] 段）；
# 它们和 bshost 一样是 .bs 产物、同样被 .gitignore 忽略 ⇒ 必须由 make 生成，
# 否则干净克隆跑那道门会拿「文件不存在」当「字节不一致」报红。
BSAGENT     := bin/bsagent
BSCLIENTGUI := bin/bsclientgui

COMPILER_SRC := bootcompiler/compiler.c
BS_SOURCES   := $(shell find core.bs L1-base L2-structure L3-interaction L4-domain L5-pipe L6-app -name '*.bs' 2>/dev/null)

.PHONY: all deps bootstrap bshost bslsp bsagent bsclientgui asan test gates ci hooks clean

all: deps $(BSCC) bootstrap

# 依赖预检：把「缺什么、装哪个包、API 代次对不对」在构建前说清（bug.md §348）。
# 它判的正是本仓独有的那一层依赖（libtcc），失败形态与「实现写错」同形。
deps:
	@bash tests/deps_preflight.sh

# 第一级：C 引导编译器。之后所有 .bs 产物都可由它构建。
$(BSCC): $(COMPILER_SRC) bootcompiler/compiler.h bootcompiler/bscc_runtime.h
	@mkdir -p bin
	$(CC) $(CFLAGS) $(TCC_INC) -o $@ $(COMPILER_SRC) $(TCC_LIBS)

# 第二级：自举。用 bscc 编译四个交付物；默认后端 libtcc，
# 与 tests/bshost_only_rebuild.sh 的定点比对同一形状（不要加 --backend）。
bootstrap: $(BSHOST) $(BSLSP) $(BSAGENT) $(BSCLIENTGUI)

$(BSHOST): $(BSCC) $(BS_SOURCES)
	$(BSCC) L6-app/compiler/bs_host.bs -o $@

$(BSLSP): $(BSCC) $(BS_SOURCES)
	$(BSCC) L6-app/compiler/bs_lsp.bs -o $@

$(BSAGENT): $(BSCC) $(BS_SOURCES)
	$(BSCC) L6-app/agent/bs_agent.bs -o $@

$(BSCLIENTGUI): $(BSCC) $(BS_SOURCES)
	$(BSCC) L6-app/gui/bs_client.bs -o $@

# 内存安全检查档：本轮审计里 4 个内存/健壮性缺陷（栈越界、use-after-scope、
# 双重 fclose、NULL strdup）都是先被这一档抓到的。独立产物，不覆盖 bin/bscc。
#   ASAN_OPTIONS=detect_leaks=0 bin/bscc-asan <file>.bs --check
#   ★detect_leaks=0 是**历史**（D-04 已消，2026-11-19）：teardown 就位后
#     `detect_leaks=1` 干净（hub_text.bs / ssh_auth 等实测 0 泄漏），
#     日常可直接用 `detect_leaks=1`。libtcc 静态链先于 ASan runtime 时
#     加 `LD_PRELOAD=$(gcc -print-file-name=libasan.so)`。
#     残留：编译器中途 `return 1` 的少数错误路径（无法读取文件等）仍直退，
#     那些路径泄漏属预期（进程即退、诊断已印）。
ASAN_FLAGS = -O1 -g -fsanitize=address -fsanitize-address-use-after-scope -fno-omit-frame-pointer

asan: $(COMPILER_SRC) bootcompiler/compiler.h bootcompiler/bscc_runtime.h
	@mkdir -p bin
	$(CC) $(ASAN_FLAGS) $(TCC_INC) -o bin/bscc-asan $(COMPILER_SRC) $(TCC_LIBS)

bshost: $(BSHOST)
bslsp:  $(BSLSP)
bsagent: $(BSAGENT)
bsclientgui: $(BSCLIENTGUI)

# 健壮性回归放在最后：它只花几秒，但前面的 scan/run 挂了就没必要再跑；
# 反过来它抓的是「编译器崩了」——那类问题 scan 与金标都可能报成普通 FAIL。
# 前面三道（卫生 / 工具数 / 零引用台账）合计 ~10 秒，判的是「改一处漏 K 处」
# 的漂移类，放在金标之前先拦一道（§348）。
test: $(BSHOST)
	bash tests/hygiene_scan.sh
	bash tests/tool_count_sync.sh
	bash tests/l46_consumers.sh
	bash tests/scan.sh
	bash tests/run.sh
	bash tests/compiler_robustness.sh
	BSCC=bin/bscc-asan bash tests/compiler_robustness.sh

gates: $(BSHOST)
	bash tests/all_gates.sh

# CI 入口。与 test/gates 的区别：它**红就停**（后面的门禁在编译器已坏时读数无意义），
# 且把「跑什么」收在 tests/ci.sh 一处 —— .workflow/*.yml 只负责调它。
# 默认快档（构建 + 扫描 + 健壮性，≈1 分钟）；CI_MODE=--full / --gates 切全量。
# ★ 不挂 $(BSHOST) 依赖：ci.sh 自己先 `make clean && make`，再挂一次是白建一遍。
ci:
	bash tests/ci.sh $(CI_MODE)

# 本机兜底（CI 之外的那一层）：把最便宜的两道门禁挂到推送前。它拦不住所有回归，
# 但能拦住「推上去的编译器连 5000 层括号都扛不住」这种。
# 跳过一次用 `git push --no-verify`；跳过全部用 `git config --unset core.hooksPath`。
hooks:
	git config core.hooksPath .githooks
	@echo "已启用 .githooks：push 前跑 scan + compiler_robustness（约 45 秒）"
	@echo "完整回归用 BSHUBIT_HOOK_FULL=1 git push；临时跳过用 git push --no-verify"

clean:
	rm -f $(BSCC) $(BSHOST) $(BSLSP) $(BSAGENT) $(BSCLIENTGUI) bin/bscc-asan