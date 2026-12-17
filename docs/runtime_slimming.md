# runtime 瘦身记录（2026-11-28）

## 结论

`bootcompiler/runtime.bs` 是编译器自动注入到所有 BS 编译单元的默认符号面。它不该承载所有 C runtime 实现：平台长尾、旧 ABI、无调用封装都应从默认面移出。

本轮把默认 extern 面从 **277 个降到 209 个**（减少 68 个），并新增反向门禁防止新增未使用 extern。

> ★**2026-12-14 复核**：`grep -c '^extern fn' bootcompiler/runtime.bs` 现读 **212**（比本文的 209 多 3，是后续轮次新增的；277 → 212 = 减少 **65**）。`runtime_unused_gate` 仍 PASS。

## 分层

| 层 | 位置 | 用途 |
|---|---|---|
| BS 标准库 / 可移植 API | `bootcompiler/runtime.bs` 中保留的 extern | 所有编译单元自动可见，必须被使用或有明确规范契约 |
| C 平台原语 | `bootcompiler/bscc_runtime.h` 中的实现 | 保留给显式平台模块 / bsrt_* 使用；不默认注入 BS |
| 显式平台模块 | 后续 `bsrt_*` / platform module | 由需要它的模块显式 import，不污染默认符号面 |

## 门禁

- `tests/tools/runtime_usage_report.py`：扫描 `.bs/.c/.h/.sh`，输出每个 extern 的直接调用/原文命中/白名单/基线状态。
- `tests/runtime_unused_gate.sh`：新增未登记 unused extern 判红；基线漂移判红。
- `tests/runtime_whitelist.txt`：长期保留但无调用点的 API 及理由。
- `tests/runtime_unused_baseline.txt`：已知待清理技术债，当前为空。

## 白名单理由

- `hub_args_count` / `hub_args_get`：`lang_spec.md` 规定的变参 `Args` 访问契约。
- `hub_ptr_call*` / `hub_ptr_sub` / `hub_ptr_diff` / `hub_realloc`：规范文档或存量兼容机制的一部分。
- `hub_tcc_call_main`：libtcc 兼容期保留。
- `hub_readline` / `hub_run_wait`：测试夹具字符串引用。

## 平台原语保留清单（C 实现不删）

以下从默认 `runtime.bs` 面移除，但 C 实现保留，将来通过显式模块调用：

- raw syscall / signal：`hub_sys_*`、`hub_bsd_signal`、`hub_bsd_sigprocmask`
- 平台信息 / 文件元数据：`hub_cpu_count`、`hub_mem_rss`、`hub_mem_total`、`hub_page_size`、`hub_isatty`、`hub_chmod`、`hub_chown`、`hub_rename`、`hub_stat_get_*`
- Windows / GUI / 终端：`hub_clip_*`、`hub_gdi_*`、`hub_win_get_dc`、`hub_win_release_dc`、`hub_win_set_title`、`hub_wsa_*`、`hub_termios_*`、`hub_term_set_raw`
- 其他：`hub_sleep_us`、`hub_setsid`、`hub_stdin_poll`、`hub_dlclose`

这些函数的 C 实现有的被 runtime 内部调用（如 `hub_sleep_us`、`hub_wsa_ensure`、`hub_gdi_set_pixel`），有的是跨平台分支实现；直接删 C 实现会破坏平台能力，正确方向是显式模块封装。

## 改动文件

- `bootcompiler/runtime.bs`：删除 68 个未使用/旧 ABI/平台长尾 extern 声明。
- `bootcompiler/bscc_runtime.h`：删除已确认无调用、无平台分支价值的纯逻辑/旧 ABI C 实现。
- `bootcompiler/lang_spec.md`：去掉写死的 extern 数量。
- `tests/all_gates.sh`：接入 `runtime_unused_gate.sh`。

## 验证

```text
runtime_sync.sh               PASS
runtime_unused_gate.sh        PASS
bshost_fixed_point.sh         PASS
scan.sh                       PASS
sema_cross.sh                 PASS
```
