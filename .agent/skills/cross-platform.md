allowed_tools: read,write,edit,compile,run,bash,api_lookup,api_detail
# 跨平台一致性规范（BS 侧一致，平台差异进运行时）

## 一句话
同一份 BS 源码在所有平台编译、行为一致；平台差异只在 `bootcompiler/bscc_runtime.h` 的 `#ifdef` 分支里。

## 三条铁律
1. **BS 侧不出现平台分支**：没有 `#ifdef`、没有 OS 头、没有 `C:\` / `/tmp` 硬编码、没有 `pthread` / `windows.h`。
2. **平台差异进 C 运行时**：新增平台能力时，对外是**统一名字**的 `hub_*` extern，C 里用 `#ifdef _WIN32` / `__linux__` 分支实现。
3. **平台专用 extern 只许平台适配层调用**：`hub_win_*` / `hub_x11_*` / `hub_gdi_*` 只允许 `L4-domain/gui/gui_backend.bs` 这类适配层直接调用；一般 BS 代码走统一 API / `BackendOps`。

## 判据
| 场景 | BS 侧写法 | 平台差异落点 |
|---|---|---|
| 睡眠 / 时钟 | `hub_sleep_ms` / `hub_time_millis` | C `#ifdef`（`nanosleep` / `Sleep`） |
| 文件 / 目录 | `hub_fopen` / `hub_readfile` / `hub_path_*` | C `#ifdef` + `hub_path_to_win/unix` |
| 换行 | `hub_text_detect_eol` / `hub_text_to_lf` | 统一 API，C 无分支 |
| 字节序 | `hub_htons`；需要 `bswap` 时显式声明 C 函数 | C `#ifdef` / 编译器内建 |
| 进程 / 线程 / socket | `hub_spawn_io` / `hub_thread_*` / `hub_socket` | C `#ifdef`（POSIX / Win32） |
| GUI 窗口 / 绘制 | `BackendOps` 行（`win32` / `x11` / `headless`） | `gui_backend.bs` + C 平台层 |
| 路径分隔符 | 内部一律 `/`；`hub_path_to_win/unix` 转原生 | C `#ifdef` |
| 临时目录 | `hub_path_tmpdir()`（TEMP→TMP→/tmp） | C `#ifdef` |

## 反例
- 一般 BS 里直接写 `hub_win_create(...)` / `hub_x11_create_window(...)`（应走平台适配层）。
- 硬编码 `/tmp/...` 或 `C:\...`；用 `hub_path_tmpdir()` / `hub_path_join`。
- 假设换行是 `\n` 或 `\r\n`；用 `hub_text_detect_eol`。
- 假设小端；用 `hub_htons` / 显式字节序。
- 在 BS 里写平台条件编译（BS 没有 `#ifdef`）。
- 新增 `hub_linux_*` / `hub_mac_*` 这类平台专用名；应加统一 `hub_*` + C 分支。

## 验证
- Linux：`bash tests/run.sh` / `bash tests/all_gates.sh`。
- Windows：`powershell -File tests/run.ps1 -TempRedirect`；`mingw32-make bootstrap`；`make test-win`。
- 跨平台守卫：`tests/hygiene_scan.sh`、`tests/deps_preflight.sh`、`tests/scan.sh`（依赖 / 路径）。
- 新增平台能力：`runtime_sync.sh`（声明有 C 定义）、`runtime_deps.sh`（新增 extern 判红）。
- 两套编译器（C 引导器 + BS 自举）行为一致：`lexer_cross` / `parser_cross` / `sema_cross` / `bshost_fixed_point`。

## 与 `lang_spec.md` §15 的关系
§15 给的是**真实 API 名**（`hub_path_*` / `hub_text_*` / `hub_htons`）；本技能给的是**判据与反例**。两者冲突时以 §15 的签名 + 源码为准。
