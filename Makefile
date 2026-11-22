# ================================================================
# ByteStream — C版引导编译器构建
# 产物: bin/bscc (C版引导编译器)
#
# 平台：Linux（原开发环境）与 Windows / MinGW-w64。
# Windows 上用 mingw32-make：   mingw32-make
# Linux 上照旧：                make
# ================================================================

ifeq ($(OS),Windows_NT)

  # ---------------- Windows / MinGW-w64 ----------------
  CC      := gcc
  CFLAGS  := -O2
  # 仓库自带 libtcc 的头与库都在这两处（不是 config 里写的 /usr/include/tcc）
  TCC_INC := tcc/libtcc

  # ★栈大小：`gcc -fstack-usage` 实测 bscc_compile 的栈帧曾达 **2.06 MB**
  #   （根因是 CompilerContext 内嵌 ViewTable ≈ 2.1 MB，却在两处被按值放到
  #   栈上；见 compiler.c 里 merge_imports / bscc_compile 的注释）。Windows
  #   默认栈 **1 MB**，Linux **8 MB** —— 这就是"Linux 上一直好好的，搬到
  #   Windows 第一个函数就 0xC00000FD"的全部原因。
  #   源码已把那两处改为堆分配、把 gen_forward_declarations 的 1 MB 名字表
  #   改成指针数组（单帧降到 30 KB）。这里仍显式给 8 MB：递归下降解析器在
  #   深嵌套表达式上是 ~8 KB/层，给一个与 Linux 默认栈对齐的上限，
  #   不让平台差异重新变成隐形天花板。
  STACK   := -Wl,--stack,8388608

  # ★关于 libtcc 的链接形态（重要）：
  #   仓库里的 tcc/libtcc/libtcc.a **不是静态库，是导入库** ——
  #   反汇编里 tcc_new 是 `jmp *0x0(%rip)` 跳板，符号表里是 `I __imp_tcc_*`，
  #   真正的实现在 tcc/libtcc.dll（156 KB）。
  #   要做到"静态链接、不依赖 dll"，必须有一份**从 TCC 源码编译出来的**
  #   libtcc 静态库；本仓不含 TCC 源码（只有 include/ lib/ 与两个 exe/dll），
  #   因此无法在本机构建。
  #   下面的规则支持你把这样的库放进来即可切换，无需改 Makefile：
  #       tcc/libtcc/libtcc_static.a
  #   存在则静态链接（不再需要 dll），不存在则用导入库 + 随产物分发 dll。
  TCC_STATIC := tcc/libtcc/libtcc_static.a
  ifeq ($(wildcard $(TCC_STATIC)),)
    TCC_LIBS := tcc/libtcc/libtcc.a -lz -lm
    NEED_DLL := 1
  else
    TCC_LIBS := $(TCC_STATIC) -lz -lm
    NEED_DLL :=
  endif

else

  # ---------------- Linux ----------------
  CC      := gcc
  CFLAGS  := -O2
  TCC_INC := /usr/include/tcc
  TCC_LIBS := -ltcc -ldl -lm -lz
  STACK   :=
  NEED_DLL :=

endif

BSCC         := bin/bscc
BSCC_EXE     := $(BSCC).exe
COMPILER_SRC := bootcompiler/compiler.c
COMPILER_HDR := bootcompiler/compiler.h bootcompiler/bscc_runtime.h

# 版本号：与 bootcompiler/compiler.h 的 BSCC_VERSION 保持一致
# （plans/release_readiness.md S2.3 要求「单一真相」，这里不重复解析，只镜像）
VER := 0.5.0

ifeq ($(OS),Windows_NT)
  PLATFORM := windows-x64
else
  PLATFORM := linux-$(shell uname -m 2>/dev/null || echo unknown)
endif

.PHONY: all clean bootstrap test dist demo
all: $(BSCC)

# ---- Windows：先链接成 .exe，再复制出**无后缀**的 bin/bscc ----
# 为什么非要无后缀那份：tests/ 下 19 个门禁脚本与 tests/tools/ 下 48 个
# Python 工具全部写死 `bin/bscc` / `./bin/bshost`（无 .exe）。让产物名字跟
# 平台走，等于要改 67 处调用点、并让 Windows 与 Linux 两套脚本从此分叉。
# 复制一份无后缀 PE 是代价最小的做法（Windows 加载器看 PE 头，不看扩展名）。
ifeq ($(OS),Windows_NT)
$(BSCC_EXE): $(COMPILER_SRC) $(COMPILER_HDR)
	@if not exist bin mkdir bin
	$(CC) $(CFLAGS) -I$(TCC_INC) $(STACK) -o $@ $(COMPILER_SRC) $(TCC_LIBS)
ifdef NEED_DLL
	@echo [make] libtcc.a 是导入库，随产物分发 libtcc.dll
	@copy /Y tcc\libtcc.dll bin\libtcc.dll >NUL
endif

$(BSCC): $(BSCC_EXE)
	@copy /Y $(subst /,\,$(BSCC_EXE)) $(subst /,\,$(BSCC)) >NUL
else
$(BSCC): $(COMPILER_SRC) $(COMPILER_HDR)
	$(CC) $(CFLAGS) -I$(TCC_INC) $(STACK) -o $@ $(COMPILER_SRC) $(TCC_LIBS)
endif

# ================================================================
# 引导链：bscc → 四个 .bs 交付物
#
# 这四条此前**只活在 tests/bshost_only_rebuild.sh 里**，没有任何文档说明
# 「怎么第一次把 bshost 造出来」—— 而 tests/run.sh 默认就用 bin/bshost。
# 于是干净 clone 根本跑不了门禁（仓里自己实测并留证过）。
#
# ★Windows 下必须先产出 .exe 再复制成无后缀名：TCC 的 tcc_output_file
#   **按输出文件的扩展名选格式**，给无后缀名会当成目标文件而不是 PE 可执行。
#   症状极具误导性：编译成功、文件落盘、执行即 0xC0000005。
#   （同一条约束的完整记账见 compiler.c 里 --run 临时文件后缀那段注释。）
# ================================================================
ifeq ($(OS),Windows_NT)
define BS_PROG_RULE
$(1): $(2) $(BSCC)
	$(BSCC) "$(2)" -o "$(1).exe"
	@copy /Y $(subst /,\,$(1).exe) $(subst /,\,$(1)) >NUL
endef
else
define BS_PROG_RULE
$(1): $(2) $(BSCC)
	$(BSCC) "$(2)" -o "$(1)"
endef
endif

$(eval $(call BS_PROG_RULE,bin/bshost,L6-app/compiler/bs_host.bs))
$(eval $(call BS_PROG_RULE,bin/bslsp,L6-app/compiler/bs_lsp.bs))
$(eval $(call BS_PROG_RULE,bin/bsagent,L6-app/agent/bs_agent.bs))
$(eval $(call BS_PROG_RULE,bin/bsclientgui,L6-app/gui/bs_client.bs))

# `make bootstrap`：一次造齐全部 .bs 侧交付物（等价于原 README 里没有的那一步）
bootstrap: bin/bshost bin/bslsp bin/bsagent bin/bsclientgui
	@echo "[bootstrap] 完成：bshost / bslsp / bsagent / bsclientgui"

# ---- 示例件（**不**进 bootstrap）：它们不是交付物，只是「怎么用」的活样本 ----
# gui_demo_tabs：主窗口 tab 条 + 四页十二件控件，直出 PNG 到 out/gui_demo/。
# 产物目录 out/ 已进 .gitignore —— 它们是可随时重跑的渲染结果，不是要入库的素材。
$(eval $(call BS_PROG_RULE,bin/gui_demo_tabs,L6-app/gui/gui_demo_tabs.bs))

demo: bin/gui_demo_tabs
	bin/gui_demo_tabs --out out/gui_demo

# `make test`：跑一键门禁（12 道）。需要 bash（Windows 走 Git Bash / MSYS2）。
test: $(BSCC) bin/bshost
	bash tests/all_gates.sh

# `make dist`：把产物打成可分发压缩包。
# 只打 bin/ —— Windows 的 libtcc.dll 已在 make 阶段复制进去（见 NEED_DLL）。
dist: bootstrap
	@mkdir -p dist
	tar -czf dist/bshubit-$(VER)-$(PLATFORM).tar.gz bin/
	@echo "[dist] dist/bshubit-$(VER)-$(PLATFORM).tar.gz"

clean:
ifeq ($(OS),Windows_NT)
	-@del /Q $(subst /,\,$(BSCC)) $(subst /,\,$(BSCC_EXE)) 2>NUL
else
	rm -f $(BSCC)
endif
