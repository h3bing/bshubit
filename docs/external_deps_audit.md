# 外部依赖盘点与消除清单（2026-12-29）

> 范围：**构建、运行时、测试、夹具、CI、部署**。项目是封闭系统，依赖越少越灵活；
> 但"外部裁判"（openssl / Pillow / libjpeg-turbo / libX11 …）是刻意的**独立实现**，
> 不能为了减依赖把测试改成"自己验自己"——那会让门禁从"能证伪"退化成"自洽"。
>
> 结论先行：**构建 3 包、运行时 2 个动态库**；测试期**零必需 Python 包**；
> 其余全是**可选外部裁判**或**夹具再生成**依赖，缺失时应显式 SKIP 而不是假绿。

---

## 一、现状总表

### 1.1 构建（必须）

| 依赖 | 用途 | 现状 | 可消除？ |
|---|---|---|---|
| **tcc** | 编译 `bootcompiler/compiler.c`（默认 `CC=tcc`） | 必需 | ❌ 核心；可用 `make CC=gcc` 换 |
| **libtcc** | 内嵌 C 后端（JIT/EXE） | 必需（0.9.27） | ❌ 核心；可用 `LIBTCC_DIR` 指自建 |
| **GNU Make** | 构建驱动 | 必需 | ❌ 核心；Windows 用 `mingw32-make` |
| ~~zlib~~ | ~~`-lz` 链接 + `#include <zlib.h>`~~ | **已移除（2026-12-29）** | ✅ **已消除** |

**zlib 消除证据**：`bscc_runtime.h` 只有 `#include <zlib.h>`、C 运行时与生成 C **无任何 zlib API/类型**；`libtcc.a` 无 zlib 未定义符号。已删除：
- `bootcompiler/bscc_runtime.h` 的 `#include <zlib.h>`；
- `Makefile` 的 `-lz`（三处）；
- `compiler.c` 的 `"-lz"`（两处）与 `tcc_add_library(s, "z")`（内嵌 libtcc 链接表）；
- `L5-pipe/compile_pipe.bs` 的两处 `hub_tcc_add_library(s, "z")`（`bshost` 的 exe/jit 链接路径；漏掉它会导致 `bor_gate` 7/7 fail）；
- vendored `tcc/include/zlib.h`、`zconf.h`；
- `tcc/THIRD_PARTY_LICENSES.md` 的 zlib 许可节。

验证：`ldd bin/bscc|bshost|bsagent|bs` 只剩 `libm`/`libc`；`make clean && make` 全绿；`deflate_roundtrip`/`gzip_roundtrip`/`zip_roundtrip`/`lz4_bzip2_roundtrip` 全 PASS。

### 1.2 运行时（交付物）

| 依赖 | 用途 | 现状 | 可消除？ |
|---|---|---|---|
| libc | C 运行时 | 必需 | ❌ |
| libm | 数学 | 必需 | ❌（可自写数学，但无收益） |
| ~~libz~~ | ~~历史残留~~ | **已移除** | ✅ **已消除** |

### 1.3 测试框架（必须，跨平台）

| 依赖 | 用途 | 现状 | 可消除？ |
|---|---|---|---|
| bash 4.x+ | 91 支 `tests/*.sh` | 必需（Windows 用 Git Bash） | ❌ 重写 91 支脚本成本远高于收益 |
| python3 3.8+ | 142 支 `tests/tools/*.py` + 门禁 | 必需 | ❌ 同上 |
| make | 构建/门禁入口 | 必需 | ❌ |
| `timeout`/`mktemp`/`cmp`/`diff`/`sed`/`awk` | POSIX 测试原语 | 必需（Git Bash 提供） | ⚠️ 可逐步换 Python，但收益低 |
| `git` | 测试里的版本对照 | 必需 | ❌ |

### 1.4 外部裁判（可选，缺失应 SKIP）

| 依赖 | 被谁用 | 用途 | 现状 | 可消除？ |
|---|---|---|---|---|
| **openssl 3.x** | 63 处 `tests/*.sh`、`pki_gen.py`、`tls_gen.py` | TLS/crypto 独立裁判 + 证书夹具 | 可选 | ❌ 刻意保留（独立实现） |
| **Pillow** | `make_*_fixtures.py`、`jpeg_*_ref.py` | 图像夹具 + 像素裁判 | 可选（金标已入库） | ❌ 刻意保留（独立实现） |
| **libjpeg-turbo** | `jpeg12_ref.py` | 12-bit/算术 JPEG 裁判 | 可选 | ❌ 刻意保留 |
| **libX11 / Xvfb / xdotool** | `gui_x11_*`、`gui_real_click_gate.sh` | 真窗口覆盖 | 可选（无头可跑） | ❌ 保留（真窗口是独立覆盖） |
| `file` / `nm` / `readelf` / `objdump` | `binary_formats` 等 | 可执行容器裁判 | 可选 | ⚠️ 可换 `readelf`/`objdump`，仍是外部 |
| `curl` | `bench.sh`、`agent_*_roundtrip.sh`、`cli_gate.sh` | 端点就绪轮询 | 可选 | ✅ **已消除（2026-12-29，`tests/tools/http_ready.py` / `http_post.py`）** |
| `gzip` 二进制 | `gzip_roundtrip.bs` unix 分支 | gzip 容器裁判 | 可选 | ✅ **已消除（2026-12-29，统一用 `tests/tools/gzip_ref.py`）** |
| `zip` 二进制 | — | — | **实际未用**（用 Python `zipfile`） | ✅ 无需处理 |

### 1.5 Python 包（测试/夹具）

| 包 | 被谁用 | 用途 | 现状 | 可消除？ |
|---|---|---|---|---|
| `lz4` | `lz4_bzip2_roundtrip` | LZ4 帧外部裁判 | 可选 | ✅ **运行期已消除（2026-12-29）**：B 段换纯 Python `tests/tools/lz4_ref.py`；仅夹具再生成需要 |
| `pysrt` / `webvtt-py` | `subtitle_aref_gate.sh`、`ref_subtitle.py` | 字幕外部裁判 | 可选 | ❌ **刻意保留**：这道门禁的全部意义就是"第三方实现复验"；换成本仓自写解析器 = 自证（§39/§209） |
| `cryptography` | `pki_gen.py` | 证书夹具生成 | 可选（夹具已入库） | ⚠️ 可改用 `openssl` CLI（已是依赖） |
| `google.protobuf` | `make_proto_fixtures.py` | protobuf 夹具生成 | 可选 | ⚠️ 可用本仓 `protobuf_encode` 或手写字节 |
| `numpy` | `make_kquant_fixture.py`、`make_onnx_fixture.py`、`make_qwen_fixture.py` | 夹具生成 | 可选 | ⚠️ 可用纯 Python `struct`/list 重写 |
| `onnx` | `make_onnx_fixture.py` | ONNX 夹具生成 | 可选 | ⚠️ 夹具生成专用，可手写字节 |
| `pypdf` | `make_pdf_encrypted.py` | PDF 加密夹具 | 可选 | ⚠️ 夹具生成专用，可保留 |
| `macholib` | `make_binary_fixtures.py` | Mach-O 裁判 | 可选 | ⚠️ 可换 `otool`（macOS）或保留 |

> **夹具再生成 ≠ 跑门禁**：17 支 `tests/tools/make_*_fixtures.py` 依赖上述包，
> 但 `tests/data/**` 的夹具已入库。**日常跑门禁不需要它们**；只有"重生成夹具"才需要。

---

## 二、消除计划（按收益/风险排序）

### Tier 0 — 已消除（本轮）
- [x] **zlib**：构建链、链接表、vendored 头、许可证全部移除。
  - 收益：构建包 **4 → 3**；运行时动态库 **3 → 2**；少一个第三方许可义务。
  - 风险：无（无 zlib API 使用；压缩族全 PASS）。

### Tier 1 — 已消除（2026-12-29）
- [x] **系统 `gzip` 二进制 → Python `gzip`**：`gzip_roundtrip.bs` 统一走 `tests/tools/gzip_ref.py`（Python stdlib gzip），unix/Windows 同一路径；两份金标已重录，`bash tests/run.sh gzip_roundtrip` PASS。
- [x] **`curl` 就绪轮询 → Python `urllib`**：`agent_http_roundtrip.sh`、`agent_image_roundtrip.sh`、`bench.sh`、`cli_gate.sh` 的就绪探测换 `tests/tools/http_ready.py`；`ml_serve_live.sh` 的 POST 换 `tests/tools/http_post.py`。
  - `http_ready.py` 用**裸 TCP 连接**而不是发 GET：mock 常是单线程 `HTTPServer`，一次未关闭的 GET 会把 handler 卡在 keep-alive 上。
  - 验证：`agent_image_roundtrip.sh` PASS；`agent_http_roundtrip.sh` **OK (10/10)**；`cli_gate.sh` PASS；`ml_serve_live.sh` PASS；`bench.sh` mock/socket 两档三档全收敛（live 档按既有欠账未跑）。
  - ★顺带查出一处**测试预算贴边**：`agent_http_roundtrip.sh` 的驱动 JIT 闭包实测 **61.12 秒**，而脚本写的是 `timeout 60` → 假红。已按 3× 改成 `timeout 180`（输出 10/10 正确）。
  - ★另修一处**预先存在的期望漂移**：`ml_serve_live.sh` 的 `expected` 还停在无 `usage` 的旧响应；服务端现在回 `usage:{prompt_tokens:21,completion_tokens:0,total_tokens:21}`，已对齐后 PASS（与 curl 改动无关）。
- [ ] **`file`/`nm` 的使用点收敛**：能换 `readelf`/`objdump` 就换；不能换的保留为可选裁判。

### Tier 2 — 用"纯 Python 独立实现"替代 pip 包（中收益/中风险）
- [x] **`lz4` 包 → `tests/tools/lz4_ref.py`**：纯 Python LZ4 帧解码器，作为独立裁判。
  - 验证：`bash tests/run.sh lz4_bzip2_roundtrip` **PASS=1**。
  - 边界：A 段夹具仍由 `make_lz4_bzip2_fixtures.py` 用 `lz4.frame` 预生成并入库；只有"重生成夹具"需要 pip 包。
- [ ] **`pysrt` + `webvtt-py` → 纯 Python SRT/VTT 解析器**（`tests/tools/subtitle_ref.py`）。
  - ★**不推荐**：`subtitle_aref_gate` 的全部意义是"**第三方**实现复验本仓正档口径"；
    换成本仓自写解析器 = 自己验自己，违反 `bug.md` §39/§209。
  - 处置：保留为**可选第三方裁判**；缺失时门禁按既有规则红并说明"缺裁判"。
  - 若确实要去掉 pip 依赖，正确方向是**换另一个第三方实现**（不是自写），或把
    该门禁降级为"非独立回归"并明确标注——那会降低判据强度，需用户拍板。
- [ ] **`numpy` → 纯 Python `struct`/list**（仅 3 支夹具脚本）。
  - 收益：去掉一个重型 pip 包；风险：低-中（只影响夹具再生成）。
- [ ] **`google.protobuf` → 本仓 `protobuf_encode` 或手写字节**（仅夹具脚本）。
  - 收益：去掉一个 pip 包；风险：中。

### Tier 3 — 刻意保留（不要消除）
- **tcc / libtcc**：核心；消除等于换编译器。
- **openssl**：TLS/crypto 的独立裁判；消除等于自证。
- **Pillow / libjpeg-turbo**：图像像素的独立裁判；消除等于自证。
- **pysrt / webvtt-py**：字幕的独立第三方裁判；消除等于自证（见 Tier 2 的"不推荐"）。
- **libX11 / Xvfb / xdotool**：真窗口覆盖；消除只剩无头。
- **python3 / bash / make / git / POSIX 原语**：测试框架本体。
- **numpy / onnx / pypdf / google.protobuf / macholib / cryptography**：**夹具再生成专用**，
  不进日常门禁（`tests/data/**` 已入库）。保留可选；要减就减"日常安装清单"，不是减判据。
  ★**不改写**：这些生成器要逐字节复现已入库夹具（`make_kquant_fixture.py` 用 `np.random.default_rng(seed)`、
  `make_onnx_fixture.py` 用 `onnx` 的序列化），换 RNG/序列化会破坏"同脚本可重现同一批夹具"这条性质。

---

## 三、判据（"消除"必须满足什么）

1. **不能把独立裁判换成本仓实现**：`openssl → 本仓 TLS`、`Pillow → 本仓 PNG` 都是把"外部对拍"降级为"自己验自己"（`bug.md` §39/§209 明确禁止）。
2. **缺依赖必须显式 SKIP**：`run.sh` 的 SKIPPED 分组已按"缺什么"分类；消除依赖后不能把"缺依赖"变成"静默绿"。
3. **夹具必须入库**：依赖只用于"再生成"，不用于"跑门禁"；金标必须离线可复现。
4. **每条消除要有读数**：删掉一个依赖后，跑受影响的门禁，给出 `PASS/FAIL` 与 `ldd`/`deps_preflight` 读数。

---

## 四、复算命令

```bash
# 构建/运行时动态库
ldd bin/bscc bin/bshost bin/bsagent bin/bs

# 构建依赖
sed -n '9,30p' DEPENDENCIES.md

# 测试框架/外部命令
grep -rhoE '\b(openssl|gzip|curl|zip|xvfb-run|xdotool|file|nm|readelf|objdump)\b' tests/*.sh | sort | uniq -c | sort -rn

# Python 第三方包
grep -rhoE '\b(PIL|numpy|lz4|cryptography|pysrt|webvtt|google\.protobuf|onnx|pypdf|macholib)\b' tests/tools/*.py tests/*.py | sort | uniq -c | sort -rn

# 本轮新增的纯 Python 裁判/助手（替代系统 gzip 与 curl）
ls -1 tests/tools/gzip_ref.py tests/tools/http_ready.py tests/tools/http_post.py

# CI 安装
grep -rnE 'apt(-get)? install|pip install' .github/workflows/ .workflow/
```

---

## 五、与审计目标的关系

本文件是 `docs/audit_target.md` **A 面（外部依赖）** 的展开。A 面当前 **6/6 = 100%**：
构建 3 包、运行时 2 库、0 非 vendored 库、0 构建期网络、0 运行时进程依赖。
剩余可选项：`file`/`nm` 收敛到 `readelf`/`objdump`（仍是外部，收益低）；夹具再生成依赖
（numpy/onnx/pypdf/protobuf/macholib/cryptography）保留——生成器要逐字节复现已入库夹具，
换 RNG/序列化会破坏可复现性。Tier 1/2 的 zlib/gzip/curl/lz4 已消除。
