# 依赖清单

> 目的：把「构建/测试需要什么」从口头约定变成可核对的表。
> 此前这些信息散在 `Makefile` 注释、`bug.md` 各行与若干脚本头部，
> 新用户只能靠试错撞出来（`plans/release_readiness.md` S3.3）。

---

## 1. 构建依赖（必须）

| 依赖 | 版本 | 用途 | 缺失时的症状 |
|---|---|---|---|
| C 编译器 | **tcc**（默认）/ GCC ≥ 9 / MinGW-w64 GCC ≥ 12 | 编译 `bootcompiler/compiler.c`（`make` 默认用 tcc；`make CC=gcc` 换回 GCC） | `make` 直接失败 |
| GNU Make | 3.81+（Windows 用 `mingw32-make`） | 构建驱动 | — |
| **libtcc** | **0.9.27**（行为锚定此版本） | 内嵌 C 后端（JIT / EXE 输出） | `fatal error: libtcc.h: No such file` |
| bash | 4.x+ | **仅测试**需要（`tests/*.sh`） | `make test` 失败 |

### Linux

```bash
sudo apt install tcc libtcc-dev   # 默认构建链（tcc）
sudo apt install build-essential            # 仅当 make CC=gcc 时需要
```

`Makefile` 默认 `TCC_INC=/usr/include/tcc`、`TCC_LIBS=-ltcc -ldl -lm -lpthread`。
若发行版路径不同，用环境变量覆盖：`BSCC_TCC_LIB` / `BSCC_TCC` / `BSCC_GCC`。

### Windows

| 依赖 | 说明 |
|---|---|
| MinGW-w64 | `gcc` 与 `mingw32-make` 需在 PATH（实测 Qt 自带 `mingw1310_64` 可用） |
| Git Bash / MSYS2 | 跑 `tests/*.sh` 需要 `bash` / `timeout` / `mktemp` / `cmp` / `diff` |

TCC 运行时**随仓库提供**（`tcc/`），不需要单独安装：
`tcc/include/`（系统头）、`tcc/lib/`（`libtcc1-64.a` + `kernel32/msvcrt/user32/gdi32/ws2_32.def`）、
`tcc/libtcc/libtcc.def`（BS 侧 JIT 的导入表）、`tcc/libtcc.dll`（`bin/` 下会复制一份）。

> ⚠️ `tcc/libtcc/libtcc.a` 是 **GNU 导入库**，TCC 自己**不认**（`invalid object file`）。
> 因此 Windows 下链接 libtcc 走 `.def` 而不是 `.a`，详见 `tcc/THIRD_PARTY_LICENSES.md`。

---

## 2. 测试依赖（按门禁分档）

`make test`（卫生扫描 / 工具数 / 零引用台账 + `scan.sh` + 全量金标 `run.sh` + 健壮性）
**只需要 bash + 上面那套构建依赖**；`make gates` 才是 `tests/all_gates.sh`（42 道，道数以 GATES 数组现算；2026-12-14 复核为 41 道，2026-12-20 D-37 起 42 道）。

下列依赖只在跑**特定门禁**时才需要，缺失时应**明确跳过**而不是静默假绿：

| 依赖 | 版本 | 被谁需要 | 缺失后果 |
|---|---|---|---|
| python3 | 3.8+ | `inject_base_sync` / `utf8_out` / `runtime_sync` / `name_uniq` / `l123_consumers` / `bshost_fixed_point` | 这些门禁直接失败 |
| **openssl** | **3.x**（1.1.1 不兼容 `req -addext`） | `tls_*` / `pki_gen.py` / `tests/tls_gen.py` | TLS 族假红 |
| **Pillow** | 9.x+ | `make_*_fixtures.py`、`jpeg_*_ref.py`（夹具与外部裁判） | 图像族夹具无法重生成（**金标已入库，跑门禁本身不需要**） |
| **google.protobuf** | 4.x+ | `make_proto_fixtures.py` | 同上 |
| **cryptography** | 3.x+ | `tests/pki_gen.py` | TLS 证书链夹具 |
| **python 包 lz4** | 任意（提供 `lz4.frame`） | **仅** `make_lz4_bzip2_fixtures.py` 重生成夹具时需要；跑 `lz4_bzip2_roundtrip` **不需要**（B 段已换纯 Python `tests/tools/lz4_ref.py`，2026-12-29） | 夹具无法重生成（金标已入库，跑门禁不受影响） |
| gzip 二进制 | — | **已消除**：`gzip_roundtrip` 统一用 `tests/tools/gzip_ref.py`（Python stdlib gzip），2026-12-29 | — |
| libjpeg-turbo | **3.2**，且需 `-DWITH_12BIT=1` 另编一份 | 12-bit / 算术 / 无损 JPEG 的**独立裁判** | 那些档位无法与外部裁判对拍 |
| curl | — | **已消除**：测试的就绪轮询/ POST 改用 `tests/tools/http_ready.py` / `http_post.py`（Python stdlib urllib），2026-12-29 | — |
| **libX11**（`.so.6`） | 任意 | GUI 真窗口门禁（`gui_selfplay` / `gui_x11_key` / `gui_x11_clip` / `bsclient_pages` 的窗口路径）——运行期 `dlopen`，构建不需要 | 这些门禁无法开窗（无头出图仍可跑） |
| xvfb-run / Xvfb | 任意 | 同上：没有 `DISPLAY` 时 GUI 门禁自己借 `xvfb-run -a` 起真 X 服务 | 同上（有真显示时可不用） |

> ★**金标（`tests/expected/*.out`、`tests/data/*.ref`）已入库**，
> 因此日常跑门禁**不需要** Pillow / protobuf / libjpeg-turbo ——
> 它们只在「重新生成夹具」时需要。这是本仓刻意的设计（金标必须可离线复现）。

---

## 3. 平台矩阵

| 平台 | 构建 | 门禁 | 状态 |
|---|---|---|---|
| Linux x86-64 | ✅ | ✅ | **主开发环境** |
| Windows x86-64 (MinGW-w64) | ✅（`mingw32-make`） | ⚠️ 需 Git Bash，**未在 CI 验证** | 构建链已闭合（2026-10-31），`tests/L2` 13/13 |
| macOS | ⚠️ 源码有 `__APPLE__` 分支（`_NSGetExecutablePath`） | ❌ | **未验证** |
| Android / 鸿蒙 | ❌ | ❌ | 仅「设计上可扩展」，无任何实测 |

平台差异（`bscc_runtime.h`）：Windows 侧 `fork`/`setsid` 返回 `-1`（Windows 无
fork/会话，`fork` 有 `hub_spawn_io` 替代路径）；`execvp` 已用 `CreateProcess` +
继承 std 句柄 + 等待模拟（2026-12-29，`bs serve` 可用）；`cond/mutex/waitpid`/
`dir_is_dir` 均为真实现。`epoll`/`mmap`/`shm`/`termios` **不在 `runtime.bs`**
（BS 侧不可达），`sem` 是无创建入口的待接线 API。逐条见 `docs/platform_stubs.md`。

---

## 4. 版本口径

| 对象 | 版本 | 真相源 |
|---|---|---|
| 项目 / 编译器 | **0.1.0** | `bootcompiler/compiler.h` 的 `BSCC_VERSION` |
| 语言规范 | **0.1.0** | `bootcompiler/lang_spec.md:3` |
| 规范精简版 | 0.1.0（同版） | `bootcompiler/lang_spec.clean.md:3` |
| 文档修订号 | 2.0（`hub.md`，**不是产品版本**） | `hub.md:3` |
| TCC | 0.9.27（LGPL-2.1） | `tcc/THIRD_PARTY_LICENSES.md` |

改版本号时必须**同时**改：`compiler.h`、`L4-domain/compiler/codegencore.bs`（生成 C 的头部注释）、
`L6-app/compiler/bs_host.bs`（`--version`）、`Makefile`（`VER`）、本文件。
漏掉 `codegencore.bs` 会让两个编译器产出的 C **头部不一致**，`bshost_fixed_point` 直接红。

> AI生成
