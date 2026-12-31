# ================================================================
# ByteStream — 构建入口
# 产物: bin/bscc (C版引导编译器) + 自举产物 bin/bshost / bin/bslsp /
#       bin/bsagent / bin/bsclientgui / bin/bsagentgui / bin/bsclient
#       + MCP 交付件 bin/sdfmcp / bin/imagemcp / bin/audiomcp / bin/videomcp / bin/guimcp / bin/gismcp / bin/binmcp / bin/docmcp / bin/cadmcp / bin/stepmcp（make mcp）
#
# 平台：Linux（原开发环境）与 Windows / MinGW-w64。
# Windows 上用 mingw32-make：   mingw32-make
# Linux 上照旧：                make
#
#   make            # 引导编译器 bin/bscc + 自举产物（bin/bshost / bin/bslsp 等）
#   make deps       # 依赖预检（libtcc 头/库/符号/tcc sysinclude，见 tests/deps_preflight.sh）
#   make test       # 静态扫描 + 金标回归 + 引导器健壮性（2026-12-14 实测：scan 约 4 分 + run 21 分 20 秒）
#   make gates      # 全部门禁（49 道，道数以 all_gates.sh 的 GATES 数组现算；历史读数：2026-12-14 41 道 66 分 59.1 秒、2026-12-20 D-37 起 42 道）
#   make ci         # CI 入口（默认快档 ≈1 分钟；CI_MODE=--full/--gates 切全量，见 tests/ci.sh）
#   make hooks      # 启用 .githooks/pre-push（推送前自动跑 scan + 健壮性）
#   make demo       # 示例件渲染（gui_demo_tabs → out/gui_demo/）
#   make mcp        # MCP 交付件十个服务端（sdfmcp / imagemcp / audiomcp / videomcp / guimcp / gismcp / binmcp / docmcp / cadmcp / stepmcp）
#   make dist       # 产物打 tar.gz（dist/）
#   make clean
#
# 依赖（Debian/Ubuntu）：
#   sudo apt-get install -y build-essential libtcc-dev tcc
#   ★libtcc-dev 只给 libtcc.a 与 libtcc.h；<stddef.h> 等 TCC 自带头文件在
#     tcc 包里 —— 两个都要装，否则 libtcc 编译任何程序都报
#     "include file 'stddef.h' not found"。
#   ★非标准安装前缀（自建 tcc / 容器）用 LIBTCC_DIR=<prefix> 指定，布局按
#     include/libtcc.h、lib/libtcc.a、lib/tcc/include/。判据不是「文件在不在」
#     而是「API 代次在不在」：libtcc.h 必须含 TCC_RELOCATE_AUTO（本仓适配
#     tinycc 0.9.27；master 已改单参签名，见 tests/deps_preflight.sh）。
# 测试侧另需（缺了对应门禁会红，不会静默跳过）：
#   sudo apt-get install -y python3-cryptography
#   （tls_net_con 生成 PKI 夹具；lz4 仅在重生成 LZ4 夹具时需要，
#     跑 lz4_bzip2_roundtrip 已改用纯 Python tests/tools/lz4_ref.py）
#   ★PATH 里若有别的 python3（venv/conda/uv）遮住 /usr/bin/python3，
#     apt 装的 cryptography（C 扩展，ABI 绑定系统 3.12）会 import 失败。
#     venv 场景用 uv pip install cryptography 装进当前解释器。
#
#   make asan       # 另建 bin/bscc-asan（ASan/LSan），用于复查内存安全
#
# 产物（.gitignore 忽略，不入库）：
#   bin/bscc   C 引导编译器（唯一需要 C 工具链的一步）
#   bin/bshost 自举编译器（L6-app/compiler/bs_host.bs）
#   bin/bslsp  语言服务器（L6-app/compiler/bs_lsp.bs）
# ================================================================

ifeq ($(OS),Windows_NT)

  # ---------------- Windows / MinGW-w64 ----------------
  CC      := gcc
  # ★bash 选型（2026-12-20，DEBT D-23）：裸名 `bash` 在 PowerShell/cmd 的 PATH 里
  #   先命中 C:\Windows\System32\bash.exe（WSL 转发器），env/PATH 全被改写成
  #   /mnt/... ⇒ 任何经它跑的门禁假红。Windows 分支优先用 Git Bash 的绝对路径，
  #   找不到才退回裸名（不假装它一定是对的）。
  # ★路径怎么选（2026-12-20 三次实测后定稿）：
  #   ① `BSH := "C:/Program Files/Git/bin/bash.exe"` —— mingw32-make 走 CreateProcess 时
  #      把引号剥掉，路径在空格处截断（实测 `C:/Program tests/...`）⇒ 不行；
  #   ② 把 Git/bin 前置进 PATH —— 该目录里有 sh.exe，mingw32-make 探测到 sh 就把
  #      recipe 交给 sh 跑，而本 Makefile 的 Windows 配方是 cmd 语法（`if not exist` /
  #      `copy /Y`），实测 `bin/bscc.exe` 构建立刻报 `/usr/bin/bash: syntax error` ⇒ 不行；
  #   ③ 用 8.3 短路径 `C:/PROGRA~1/Git/bin/bash.exe`（无空格）—— cmd 可直接执行，
  #      recipe 仍留在 cmd 里。短名被系统关掉时退回裸名 `bash`（不假装它一定对）。
  GIT_BASH := $(wildcard C:/PROGRA~1/Git/bin/bash.exe)
  ifeq ($(strip $(GIT_BASH)),)
    GIT_BASH := $(wildcard C:/PROGRA~1/Git/usr/bin/bash.exe)
  endif
  ifeq ($(strip $(GIT_BASH)),)
    BSH := bash
  else
    BSH := $(GIT_BASH)
  endif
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
    TCC_LIBS := tcc/libtcc/libtcc.a -lm
    NEED_DLL := 1
  else
    TCC_LIBS := $(TCC_STATIC) -lm
    NEED_DLL :=
  endif

else

  # ---------------- Linux ----------------
  # 引导编译器默认用 **tcc** 自举（与仓库内嵌的 libtcc 同源，整条构建链只需
  # tcc + python，不再依赖 build-essential）。要换回 gcc：make CC=gcc 或 export CC=gcc。
  # ★必须用 origin 判断：make 内置变量 CC 的默认值是 `cc`，直接写 `CC ?= tcc`
  #   永远不会生效（`?=` 只在变量「未定义」时才赋值，而 CC 早已有默认值）。
  ifeq ($(origin CC),default)
  CC      := tcc
  endif
  CFLAGS  := -O2
  STACK   :=
  NEED_DLL :=
  BSH     := bash

  # libtcc 头/库定位。**不写死任何主机绝对路径**：
  #   LIBTCC_DIR=<prefix>  自建 tcc 装在非标准前缀（~/.local、/opt、conda、nix）时用它，
  #                        约定布局 include/libtcc.h、lib/libtcc.a；
  #   否则按发行版默认位置探测（Debian/Ubuntu 的 /usr/include/tcc）。
  # recipes 里不再写死 -I$(TCC_INC)：空值会退化成裸 -I，tcc/gcc 把紧跟的 -o
  # 当成它的参数，输出名反被当成输入文件。
  ifneq ($(LIBTCC_DIR),)
    TCC_CPPFLAGS := -I$(LIBTCC_DIR)/include
    TCC_LDFLAGS  := -L$(LIBTCC_DIR)/lib
    # 导出给 recipe：bin/bscc 是**运行时**才用 libtcc 编译生成的 C，它要自己定位
    # 自建 tcc 的 libtcc.h（compiler.c Linux 段的 include 路径）与 libtcc.a
    # （find_libtcc_archive）。不导出的话 `make LIBTCC_DIR=...` 只设了 make 变量，
    # 子进程看不到 —— 症状就是 `include file 'libtcc.h' not found`。
    export LIBTCC_DIR
  else
    TCC_INC      ?= $(shell test -f /usr/include/tcc/libtcc.h && echo /usr/include/tcc)
    TCC_CPPFLAGS := $(if $(TCC_INC),-I$(TCC_INC))
    TCC_LDFLAGS  :=
  endif
  TCC_LIBS := -ltcc -ldl -lm -lpthread

endif

BSCC         := bin/bscc
BSCC_EXE     := $(BSCC).exe
COMPILER_SRC := bootcompiler/compiler.c
COMPILER_HDR := bootcompiler/compiler.h bootcompiler/bscc_runtime.h

# 版本号：与 bootcompiler/compiler.h 的 BSCC_VERSION 保持一致
# （plans/release_readiness.md S2.3 要求「单一真相」，这里不重复解析，只镜像）
VER := 0.1.0

ifeq ($(OS),Windows_NT)
  PLATFORM := windows-x64
else
  PLATFORM := linux-$(shell uname -m 2>/dev/null || echo unknown)
endif
.PHONY: all deps bootstrap bshost bslsp bsagent bsclientgui asan test gates ci hooks clean test-win quick impact mcp sdfmcp imagemcp audiomcp videomcp guimcp gismcp binmcp docmcp cadmcp stepmcp sfx sfxstub sfxpack install

all: deps $(BSCC) bootstrap

# 依赖预检：把「缺什么、装哪个包、API 代次对不对」在构建前说清（bug.md §348）。
# 它判的正是本仓独有的那一层依赖（libtcc），失败形态与「实现写错」同形。
deps:
	@$(BSH) tests/deps_preflight.sh


# ---- Windows：先链接成 .exe，再复制出**无后缀**的 bin/bscc ----
# 为什么非要无后缀那份：tests/ 下 19 个门禁脚本与 tests/tools/ 下 48 个
# Python 工具全部写死 `bin/bscc` / `./bin/bshost`（无 .exe）。让产物名字跟
# 平台走，等于要改 67 处调用点、并让 Windows 与 Linux 两套脚本从此分叉。
# 复制一份无后缀 PE 是代价最小的做法（Windows 加载器看 PE 头，不看扩展名）。
ifeq ($(OS),Windows_NT)
$(BSCC_EXE): $(COMPILER_SRC) $(COMPILER_HDR)
	@if not exist bin mkdir bin
	$(CC) $(CFLAGS) $(if $(TCC_INC),-I$(TCC_INC)) $(STACK) -o $@ $(COMPILER_SRC) $(TCC_LIBS)
ifdef NEED_DLL
	@echo [make] libtcc.a 是导入库，随产物分发 libtcc.dll
	@copy /Y tcc\libtcc.dll bin\libtcc.dll >NUL
endif

$(BSCC): $(BSCC_EXE)
	@copy /Y $(subst /,\,$(BSCC_EXE)) $(subst /,\,$(BSCC)) >NUL
else
$(BSCC): $(COMPILER_SRC) $(COMPILER_HDR)
	$(CC) $(CFLAGS) $(TCC_CPPFLAGS) $(STACK) $(TCC_LDFLAGS) -o $@ $(COMPILER_SRC) $(TCC_LIBS)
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
#
# ★依赖挂**主源 + 全树库源**（2026-12-14 改）：此前只挂主源，库模块改动后
#   make 认为产物是新的 ⇒ bin/ 与源码静默漂移，而默认门禁集里没有一道会红
#   （实测 `tests/bshost_only_rebuild.sh` → ok=3 fail=4）。六个交付件整批重编
#   实测约 6 秒，不值得为省这几秒留一个会骗人的时间戳。
#   wildcard 在解析时展开：新增库文件后重新调用 make 即纳入。
# ================================================================
BS_LIB_SRCS := core.bs bootcompiler/runtime.bs \
  $(wildcard L1-base/*.bs L2-structure/*.bs L3-interaction/*.bs \
             L4-domain/*/*.bs L4-domain/*/*/*.bs \
             L5-pipe/*.bs L6-app/*/*.bs L6-app/*/*/*.bs)
ifeq ($(OS),Windows_NT)
define BS_PROG_RULE
$(1): $(2) $(BSCC) $(BS_LIB_SRCS)
	$(BSCC) "$(2)" -o "$(1).exe"
	@copy /Y $(subst /,\,$(1).exe) $(subst /,\,$(1)) >NUL
endef
# MCP 服务端是**长驻进程**：arena 模式下 hub_free 是 no-op，每行请求的行缓冲
# （hub_file_read_line 初容量）与响应缓冲都进 bump arena、永不归还。实测
# 3000 条 tools/list 让 bin/sdfmcp 涨到 2.48 GB；同一份源码 --no-arena 只 4.9 MB。
# 所以 MCP 交付件单独用 --no-arena 构建（短命的 CLI 交付件仍用 arena）。
define BS_MCP_RULE
$(1): $(2) $(BSCC) $(BS_LIB_SRCS)
	$(BSCC) "$(2)" -o "$(1).exe" --no-arena
	@copy /Y $(subst /,\,$(1).exe) $(subst /,\,$(1)) >NUL
endef
else
define BS_PROG_RULE
$(1): $(2) $(BSCC) $(BS_LIB_SRCS)
	$(BSCC) "$(2)" -o "$(1)"
endef
define BS_MCP_RULE
$(1): $(2) $(BSCC) $(BS_LIB_SRCS)
	$(BSCC) "$(2)" -o "$(1)" --no-arena
endef
endif

$(eval $(call BS_PROG_RULE,bin/bshost,L6-app/compiler/bs_host.bs))
$(eval $(call BS_PROG_RULE,bin/bslsp,L6-app/compiler/bs_lsp.bs))
$(eval $(call BS_PROG_RULE,bin/bsagent,L6-app/agent/bs_agent.bs))
$(eval $(call BS_PROG_RULE,bin/bs,L6-app/agent/bs_cli.bs))
$(eval $(call BS_PROG_RULE,bin/bsclientgui,L6-app/gui/bs_client.bs))
$(eval $(call BS_PROG_RULE,bin/bsagentgui,L6-app/gui/bsagent_client.bs))
# bsclient：统一客户端交付件（2026-12-01）——一个二进制两种落点：
#   缺省无头：按 --pages 目录加载 A2UI 帧 JSON（login/sessions/models/memory/chat），
#             控件全部由 JSON 生成，逐页 apply→layout→paint→PNG；客户端不含业务布局代码。
#   --window/--agent：gui_app 开真窗口，事件走 ui/event 回传 bsagent，下行 ui/show 换树。
# 旧的 bsclientgui（bs_client.bs，stdin 帧渲染）与 bsagentgui（bsagent_client.bs，ACP 真窗口）
# 职责在此合并；旧入口保留不动（既有门禁仍指向它们）。
$(eval $(call BS_PROG_RULE,bin/bsclient,L6-app/gui/bsclient.bs))
# 自解压可执行文件工具链：stub（原生外壳，运行时解包+exec）+ pack（目录→ZIP→追加尾部）。
#   make sfx（或 make sfxstub / make sfxpack）→ bin/sfxstub + bin/sfxpack
#   格式见 docs/sfx.md；门禁 tests/sfx_gate.sh。
$(eval $(call BS_PROG_RULE,bin/sfxstub,L6-app/sfx/sfx_stub.bs))
$(eval $(call BS_PROG_RULE,bin/sfxpack,L6-app/sfx/sfx_pack.bs))
# MCP 服务端交付件（独立产品，不并进 bootstrap）：把 hub_sdf 暴露给任意 MCP 客户端。
#   make mcp / make sdfmcp  → bin/sdfmcp
#   bin/sdfmcp              → stdio，一行一条 JSON-RPC（initialize / tools/list / tools/call）
# 协议与工具在 L6-app/agent/mcp/sdfmcp_lib.bs；交互设计见 docs/sdfmcp.md。
$(eval $(call BS_MCP_RULE,bin/sdfmcp,L6-app/agent/mcp/sdfmcp.bs))
# MCP 交付件（图像侧）：分层 SVG 图像文档暴露给任意 MCP 客户端。
#   make imagemcp（或 make mcp，两件 MCP 一起）→ bin/imagemcp
# 协议与工具在 L6-app/agent/mcp/imagemcp_lib.bs；交互设计见 docs/imagemcp.md。
$(eval $(call BS_MCP_RULE,bin/imagemcp,L6-app/agent/mcp/imagemcp.bs))
# MCP 交付件（音频侧）：按时间轴拼接/混音/变声/音效，回频谱图与读数。
#   make audiomcp（或 make mcp）→ bin/audiomcp
# 协议与工具在 L6-app/agent/mcp/audiomcp_lib.bs；交互设计见 docs/audiomcp.md。
$(eval $(call BS_MCP_RULE,bin/audiomcp,L6-app/agent/mcp/audiomcp.bs))
# MCP 交付件（视频侧）：大模型写剧本（canvas/scenes/shots/captions/audio），服务端分帧渲染、
#   裁切运镜、字幕烧录、多音轨混音、编码出片，并把读数回执给大模型。
#   make videomcp（或 make mcp）→ bin/videomcp
#   协议与工具在 L6-app/agent/mcp/videomcp_lib.bs；剧本格式见 docs/videomcp.md。
$(eval $(call BS_MCP_RULE,bin/videomcp,L6-app/agent/mcp/videomcp.bs))
# MCP 交付件（GUI 侧）：大模型写 A2UI 帧 JSON，服务端渲染成 PNG 回给它，形成「写 → 看 → 改」闭环。
#   make guimcp（或 make mcp）→ bin/guimcp
#   协议与工具在 L6-app/agent/mcp/guimcp_lib.bs；交互设计见 docs/guimcp.md。
$(eval $(call BS_MCP_RULE,bin/guimcp,L6-app/agent/mcp/guimcp.bs))
# MCP 交付件（GIS 侧）：WGS84 量算 + GeoJSON 校验/统计 + 地图 PNG 预览。
#   make gismcp（或 make mcp）→ bin/gismcp
#   协议与工具在 L6-app/agent/mcp/gismcp_lib.bs；交互设计见 docs/gismcp.md。
$(eval $(call BS_MCP_RULE,bin/gismcp,L6-app/agent/mcp/gismcp.bs))
# MCP 交付件（二进制分析侧）：ELF/PE/Mach-O 结构、符号、依赖的只读查询。
#   make binmcp（或 make mcp）→ bin/binmcp
#   协议与工具在 L6-app/agent/mcp/binmcp_lib.bs；交互设计见 docs/binmcp.md。
$(eval $(call BS_MCP_RULE,bin/binmcp,L6-app/agent/mcp/binmcp.bs))
# MCP 交付件（文档侧）：doc_pipe 58 格式转换 / 提取 / 渲染（PNG image content）。
#   make docmcp（或 make mcp）→ bin/docmcp
#   协议与工具在 L6-app/agent/mcp/docmcp_lib.bs；交互设计见 docs/docmcp.md。
$(eval $(call BS_MCP_RULE,bin/docmcp,L6-app/agent/mcp/docmcp.bs))
# MCP 交付件（CAD 建模侧）：CadMcp JSON 特征树建模/渲染/可编辑 STEP 导出。
#   make cadmcp（或 make mcp）→ bin/cadmcp
#   协议与工具在 L6-app/agent/mcp/cadmcp_lib.bs；交互设计见 docs/cadmcp.md。
$(eval $(call BS_MCP_RULE,bin/cadmcp,L6-app/agent/mcp/cadmcp.bs))
# MCP 交付件（STEP 底层内核侧）：StepMcp 解析/查看/测量/渲染/网格运算。
#   make stepmcp（或 make mcp）→ bin/stepmcp
#   协议与工具在 L6-app/agent/mcp/stepmcp_lib.bs；交互设计见 docs/stepmcp.md。
$(eval $(call BS_MCP_RULE,bin/stepmcp,L6-app/agent/mcp/stepmcp.bs))

# `make bootstrap`：一次造齐全部 .bs 侧交付物（等价于原 README 里没有的那一步）
bootstrap: bin/bshost bin/bslsp bin/bsagent bin/bs bin/bsclientgui bin/bsagentgui bin/bsclient
	@echo "[bootstrap] 完成：bshost / bslsp / bsagent / bs / bsclientgui / bsagentgui / bsclient"

# ---- 单独重建的别名（对应 tests/bshost_only_rebuild.sh 的「交付物」口径）----
mcp: bin/sdfmcp bin/imagemcp bin/audiomcp bin/videomcp bin/guimcp bin/gismcp bin/binmcp bin/docmcp bin/cadmcp bin/stepmcp
sdfmcp: bin/sdfmcp
imagemcp: bin/imagemcp
audiomcp: bin/audiomcp
videomcp: bin/videomcp
guimcp: bin/guimcp
gismcp: bin/gismcp
binmcp: bin/binmcp
docmcp: bin/docmcp
cadmcp: bin/cadmcp
stepmcp: bin/stepmcp
sfx: bin/sfxstub bin/sfxpack
sfxstub: bin/sfxstub
sfxpack: bin/sfxpack
bshost: bin/bshost
bslsp:  bin/bslsp
bsagent: bin/bsagent
bs: bin/bs
bsclientgui: bin/bsclientgui
bsagentgui: bin/bsagentgui
bsclient: bin/bsclient

# ---- 示例件（**不**进 bootstrap）：它们不是交付物，只是「怎么用」的活样本 ----
# gui_demo_tabs：主窗口 tab 条 + 四页十二件控件，直出 PNG 到 out/gui_demo/。
# 产物目录 out/ 已进 .gitignore —— 它们是可随时重跑的渲染结果，不是要入库的素材。
$(eval $(call BS_PROG_RULE,bin/gui_demo_tabs,L6-app/gui/gui_demo_tabs.bs))

demo: bin/gui_demo_tabs
	bin/gui_demo_tabs --out out/gui_demo

# ---- 影响分析与日常快档（VER-07）----
# impact：改了什么 → 该跑哪些测试案 / 门禁（tests/impact.sh）。
#   不带参数取 git 工作区改动；只打印，不跑。加 --run 才逐案执行：
#     bash tests/impact.sh --run
# quick：改一行也要几十秒的那几道；**不是**全量回归的替代品。
quick: bin/bshost
	@$(BSH) tests/diff_fuzz.sh
	@$(BSH) tests/trust_boundaries.sh
	@echo "[quick] diff_fuzz + trust_boundaries 通过（全量仍用 make test / make gates）"

impact:
	@$(BSH) tests/impact.sh

# ================================================================
# 内存安全检查档：本轮审计里 4 个内存/健壮性缺陷（栈越界、use-after-scope、
# 双重 fclose、NULL strdup）都是先被这一档抓到的。独立产物，不覆盖 bin/bscc。
#   ASAN_OPTIONS=detect_leaks=0 bin/bscc-asan <file>.bs --check
#   ★detect_leaks=0 是**历史**（D-04 已消，2026-11-19）：teardown 就位后
#     `detect_leaks=1` 干净（hub_text.bs / ssh_auth 等实测 0 泄漏），
#     日常可直接用 `detect_leaks=1`。libtcc 静态链先于 ASan runtime 时
#     加 `LD_PRELOAD=$(gcc -print-file-name=libasan.so)`。
#     残留：编译器中途 `return 1` 的少数错误路径（无法读取文件等）仍直退，
#     那些路径泄漏属预期（进程即退、诊断已印）。
# ================================================================
ASAN_FLAGS = -O1 -g -fsanitize=address -fsanitize-address-use-after-scope -fno-omit-frame-pointer

asan:
	@mkdir -p bin
	$(CC) $(ASAN_FLAGS) $(if $(TCC_INC),-I$(TCC_INC)) -o bin/bscc-asan $(COMPILER_SRC) $(TCC_LIBS)

bshost: bin/bshost
bslsp:  bin/bslsp
bsagent: bin/bsagent
bs: bin/bs
bsclientgui: bin/bsclientgui
# `make test`：健壮性回归放在最后：它只花几秒，但前面的 scan/run 挂了就没必要
# 再跑；反过来它抓的是「编译器崩了」——那类问题 scan 与金标都可能报成普通 FAIL。
# 需 bash（Windows 走 Git Bash / MSYS2）；Windows 原生全量用 tests/run.ps1。
# 前面三道（卫生 / 工具数 / 零引用台账）合计 ~10 秒，判的是「改一处漏 K 处」
# 的漂移类，放在金标之前先拦一道（§348）。
test: bin/bshost
	@$(BSH) tests/hygiene_scan.sh
	@$(BSH) tests/tool_count_sync.sh
	@$(BSH) tests/l46_consumers.sh
	@$(BSH) tests/scan.sh
	@$(BSH) tests/run.sh
	@$(BSH) tests/compiler_robustness.sh
ifeq ($(OS),Windows_NT)
	@$(if $(wildcard bin/bscc-asan.exe),set "BSCC=bin/bscc-asan.exe" && $(BSH) tests/compiler_robustness.sh,echo [test] 跳过 ASan 档：缺 bin/bscc-asan.exe)
else
	BSCC=bin/bscc-asan $(BSH) tests/compiler_robustness.sh
endif

# Windows 原生全量回归入口（2026-12-20 加）：走 tests/run.ps1 + -TempRedirect
# （本机 TEMP 被安全软件拦，/tmp 映射落不进 %TEMP% 时靠它把临时目录收进 .temp\）。
test-win: bin/bshost
	powershell -NoProfile -ExecutionPolicy Bypass -File tests\run.ps1 -TempRedirect

# `make gates`：跑一键门禁（tests/all_gates.sh；道数以 GATES 数组现算为准，不在这里写死）。
# bin/gui_demo_tabs 是 gui_selfplay_gate 的被测交付件（`make bootstrap` 不含它，
# 它在 demo 段）—— 不把它挂进来，干净树上 `make gates` 会红在「交付件缺席」，
# 而不是门想判的那件事。
gates: bin/bshost bin/bslsp bin/gui_demo_tabs bin/sfxstub bin/sfxpack
	@$(BSH) tests/all_gates.sh

# CI 入口。与 test/gates 的区别：它**红就停**（后面的门禁在编译器已坏时读数无意义），
# 且把「跑什么」收在 tests/ci.sh 一处 —— .workflow/*.yml 只负责调它。
# 默认快档（构建 + 扫描 + 健壮性，≈1 分钟）；CI_MODE=--full / --gates 切全量。
# ★ 不挂 bin/bshost 依赖：ci.sh 自己先 `make clean && make`，再挂一次是白建一遍。
ci:
	@$(BSH) tests/ci.sh $(CI_MODE)

# 本机兜底（CI 之外的那一层）：把最便宜的两道门禁挂到推送前。它拦不住所有回归，
# 但能拦住「推上去的编译器连 5000 层括号都扛不住」这种。
# 跳过一次用 `git push --no-verify`；跳过全部用 `git config --unset core.hooksPath`。
hooks:
	git config core.hooksPath .githooks
	@echo "已启用 .githooks：push 前跑 scan + compiler_robustness（约 45 秒）"
	@echo "完整回归用 BSHUBIT_HOOK_FULL=1 git push；临时跳过用 git push --no-verify"

# `make dist`：把产物打成可分发压缩包。
# 只打 bin/ —— Windows 的 libtcc.dll 已在 make 阶段复制进去（见 NEED_DLL）。
# dist 要打的是**全部**交付件：九个 MCP 服务端也是独立产品，不能只带 sdfmcp
# 而让 tarball 里的其余三件是上一次构建的残留（或根本没建）。
dist: bootstrap bin/sdfmcp bin/imagemcp bin/audiomcp bin/videomcp bin/guimcp bin/gismcp bin/binmcp bin/docmcp bin/cadmcp bin/stepmcp
	@mkdir -p dist
	tar -czf dist/bshubit-$(VER)-$(PLATFORM).tar.gz bin/
	@echo "[dist] dist/bshubit-$(VER)-$(PLATFORM).tar.gz"

# 安装 MCP 交付件：make install [PREFIX=/usr/local] [DESTDIR=...]
PREFIX ?= /usr/local
install: bin/sdfmcp bin/imagemcp bin/audiomcp bin/videomcp bin/guimcp bin/gismcp bin/binmcp bin/docmcp bin/cadmcp bin/stepmcp
	@mkdir -p $(DESTDIR)$(PREFIX)/bin
	install -m 755 bin/sdfmcp $(DESTDIR)$(PREFIX)/bin/sdfmcp
	install -m 755 bin/imagemcp $(DESTDIR)$(PREFIX)/bin/imagemcp
	install -m 755 bin/audiomcp $(DESTDIR)$(PREFIX)/bin/audiomcp
	install -m 755 bin/videomcp $(DESTDIR)$(PREFIX)/bin/videomcp
	install -m 755 bin/guimcp $(DESTDIR)$(PREFIX)/bin/guimcp
	install -m 755 bin/gismcp $(DESTDIR)$(PREFIX)/bin/gismcp
	install -m 755 bin/binmcp $(DESTDIR)$(PREFIX)/bin/binmcp
	install -m 755 bin/docmcp $(DESTDIR)$(PREFIX)/bin/docmcp
	install -m 755 bin/cadmcp $(DESTDIR)$(PREFIX)/bin/cadmcp
	install -m 755 bin/stepmcp $(DESTDIR)$(PREFIX)/bin/stepmcp
	@echo "[install] $(DESTDIR)$(PREFIX)/bin/sdfmcp $(DESTDIR)$(PREFIX)/bin/imagemcp $(DESTDIR)$(PREFIX)/bin/audiomcp $(DESTDIR)$(PREFIX)/bin/videomcp $(DESTDIR)$(PREFIX)/bin/guimcp $(DESTDIR)$(PREFIX)/bin/gismcp $(DESTDIR)$(PREFIX)/bin/binmcp $(DESTDIR)$(PREFIX)/bin/docmcp $(DESTDIR)$(PREFIX)/bin/cadmcp $(DESTDIR)$(PREFIX)/bin/stepmcp"

clean:
ifeq ($(OS),Windows_NT)
	-@del /Q $(subst /,\,$(BSCC)) $(subst /,\,$(BSCC_EXE)) bin\bscc-asan.exe 2>NUL
	-@del /Q bin\bshost.exe bin\bshost bin\bslsp.exe bin\bslsp bin\bsagent.exe bin\bsagent bin\bsclientgui.exe bin\bsclientgui bin\bsagentgui.exe bin\bsagentgui bin\bsclient.exe bin\bsclient bin\gui_demo_tabs.exe bin\gui_demo_tabs bin\sdfmcp.exe bin\sdfmcp bin\imagemcp.exe bin\imagemcp bin\audiomcp.exe bin\audiomcp bin\videomcp.exe bin\videomcp bin\guimcp.exe bin\guimcp bin\gismcp.exe bin\gismcp bin\binmcp.exe bin\binmcp bin\docmcp.exe bin\docmcp bin\cadmcp.exe bin\cadmcp bin\stepmcp.exe bin\stepmcp bin\sfxstub.exe bin\sfxstub bin\sfxpack.exe bin\sfxpack 2>NUL
else
	rm -f $(BSCC) bin/bscc-asan bin/bshost bin/bslsp bin/bsagent bin/bsclientgui bin/bsagentgui bin/bsclient bin/gui_demo_tabs bin/sdfmcp bin/imagemcp bin/audiomcp bin/videomcp bin/guimcp bin/gismcp bin/binmcp bin/docmcp bin/cadmcp bin/stepmcp bin/sfxstub bin/sfxpack
endif
