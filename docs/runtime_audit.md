# 运行时全量审计（2026-12-29）

> 依据：`docs/audit_target.md` 的 **C 面**（运行时最小化 + 跨平台）与 `docs/RUNTIME_DEPS.md`。
> 口径：`tests/tools/runtime_audit.py` 按前缀/名字模式分类；`runtime_usage_report.py` 给使用证据；
> `runtime_deps.sh` / `runtime_sync.sh` / `runtime_unused_gate.sh` 是判据。
> 范围：`bootcompiler/runtime.bs`（默认 extern 面）+ `bootcompiler/bscc_runtime.h`（C 实现）。

---

## 一、总量

| 项 | 读数 | 命令 |
|---|---:|---|
| `runtime.bs` extern | **223** | `grep -c '^extern fn' bootcompiler/runtime.bs` |
| `bscc_runtime.h` 行数 | **5634** | `wc -l bootcompiler/bscc_runtime.h` |
| 平台分支（`#ifdef _WIN32` 等） | **96** | `grep -cE '#ifdef _WIN32\|#if defined\(_WIN32\)'` |
| `return -1` 桩 | **135** | `grep -c 'return -1;'` |
| 直接调用 > 0 | **205** | `runtime_usage_report.py` |
| 只在字符串/注释出现 | 2（`hub_run_wait`/`hub_tcc_call_main`） | 同上 |
| 完全无出现（白名单） | **14** | 同上 |
| 未登记新增强候选 | **0** | 同上 |

---

## 二、分类（223）

| 类 | 数量 | 判定 | 代表 |
|---|---:|---|---|
| **libtcc 绑定** | 15 | 必须 C | `hub_tcc_new/compile_string/output_file/...` |
| **平台专用 GUI** | 29 | 必须 C | `hub_win_*` 13 · `hub_x11_*` 9 · `hub_gdi_*` 3 · `hub_clip_*` 2 · `hub_cursor_set` · `hub_deploy_libtcc_dll` |
| **指针/内存原语** | 50 | 必须 C | `hub_ptr_*` 34 · `hub_alloc/free/calloc/realloc` · `hub_heap_*` · `hub_arena_*` · `hub_mem*` · `hub_set_byte` · `hub_from_cstr` |
| **文件/目录** | 39 | 必须 C（OS） | `hub_f*` · `hub_dir*` · `hub_stat*` · `hub_fd*` · `hub_close_fd/dup2` |
| **进程/线程/同步** | 25 | 必须 C（OS） | `hub_fork/execvp/waitpid` · `hub_thread_*` · `hub_mutex/cond/sem_*` · `hub_spawn_*` |
| **网络** | 15 | 必须 C（OS） | `hub_socket/bind/accept/connect/send/recv` · `hub_htons/inet_addr` |
| **时间/环境/ABI** | 17 | 必须 C（OS/ABI） | `hub_time_*` · `hub_getenv` · `hub_argc/argv` · `hub_args_*` · `hub_trust_system_ca_path` |
| **标准 I/O** | 9 | 必须 C（OS） | `hub_print*` · `hub_stdin/stdout/stderr` |
| **字符串/文本** | 15 | **BS 可化** | `hub_str*` · `hub_string*` · `hub_format` · `hub_bytes` |
| **数学/随机** | 7 | **BS 可化** | `hub_sin/cos/sqrt/exp/log` · `hub_rand/srand` |

**结论**：**199 个是 OS/libtcc/ABI/平台边界**（必须留 C）；**22 个是纯算法/文本**（可 BS 化）。

---

## 三、BS 可化候选（22）

`docs/RUNTIME_DEPS.md` 已列 **12 个**（逐条处置见该文件）：

| 组 | 函数 | 现状 |
|---|---|---|
| 文件元数据 | `hub_file_exists` · `hub_file_size` | 待排期（首选；`hub_stat` + BS 判据） |
| 网络字节序/解析 | `hub_htons` · `hub_inet_addr` | 保留（热路径） |
| 字符串比较 | `hub_str_eq` · `hub_strcmp` | 保留（生成模板 + 全仓调用点） |
| 数字转字符串 | `hub_string` · `hub_string64` · `hub_string_u32` · `hub_string_u64` · `hub_string_bool` · `hub_stringf` | 保留（`hub_fmt` 已有等价实现，未迁移） |

**审计额外发现的 10 个**（同样可 BS 化，但未被 `RUNTIME_DEPS` 列）：

- `hub_strlen` · `hub_str_dup` · `hub_str_adopt` · `hub_strdup`（文本）
- `hub_format` · `hub_fprintf`（格式化；`hub_fmt.bs` 已有 `fmt_*`）
- `hub_bytes`（字节数）
- `hub_sin` · `hub_cos` · `hub_sqrt` · `hub_exp` · `hub_log`（libm 包装）
- `hub_rand` · `hub_srand`（LCG）

> 说明：`hub_format`/`hub_fprintf` 是变参（`...`），BS 侧变参 `Args` 已有；`hub_format` 可考虑保留为 ABI（格式化是运行时契约），其余可按同一口径逐条处置。

---

## 四、未使用 / 白名单（14）

`runtime_usage_report.py` 显示 **14 个完全无出现**，全部在白名单、**0 个未登记**：

- `hub_args_count` / `hub_args_get`：`lang_spec.md` 变参契约。
- `hub_ptr_call*`（8 个）：回调桥接辅机制（存量兼容）。
- `hub_ptr_diff` / `hub_ptr_sub`：Ptr 算术规范 API。
- `hub_realloc`：arena realloc 契约。

另有 2 个只在字符串/注释出现：`hub_run_wait`（测试夹具）、`hub_tcc_call_main`（libtcc 兼容）。

**结论**：白名单是**有理由的保留**，不是漏删；`runtime_unused_gate.sh` 能管住新增未使用 extern。

---

## 五、跨平台

### 5.1 统一名字 + C 分支

- 96 处 `#ifdef _WIN32` 分支把平台差异收在 C 运行时；
- BS 侧只调统一名字（`hub_*`），不出现平台条件；
- `gui_backend.bs` 集中声明 `hub_x11_*` FFI，`gui_window.bs` 走 Win32 行。

### 5.2 Windows 缺口（2026-12-29 复核后只剩 2 个）

`DEPENDENCIES.md` §3 旧表把 `fork/exec/waitpid`、`cond/sem`、`epoll`、`mmap`、`shm`、
`termios raw` 一律写成「返回 `-1` 的桩」。逐条实读后：

- `hub_cond_*` / `hub_mutex_*` / `hub_waitpid` **已是真实现**（`CONDITION_VARIABLE`、
  `CRITICAL_SECTION`、spawn 槽表 + `WaitForSingleObject`）；
- `hub_execvp` 2026-12-29 起用 `CreateProcess` + 继承 std 句柄 + 等待模拟，`bs serve`
  在 Windows 上可用；
- `epoll` / `mmap` / `shm` / `termios` **不在 `runtime.bs`**，BS 侧不可达，不是跨平台欠账；
- `hub_sem_wait/post` 没有创建入口，唯一调用者是 0 引用的 `thread_sem_*`，是**待接线 API**；
- 只剩 `hub_fork` / `hub_setsid` 返回 `-1`，两者都是 **Windows 无此能力**（不是忘了实现），
  且 `fork` 有 `hub_spawn_io` 替代路径。

> 135 个 `return -1` 里也包含正常错误路径；**135 是代理指标，不是"135 个桩"**。
> 逐条见 `docs/platform_stubs.md`。

### 5.3 BS 侧平台分支（D-68，已修）

`hub_trust.bs` 原先在 BS 里写 `when hub_platform() != "windows"` + `TEMP`/`/tmp`。已改为调用 C 的统一 API `hub_trust_system_ca_path(out, cap)`：

- Linux/macOS：返回 0，`out` 是 `/etc/ssl/certs/ca-certificates.crt`；
- Windows：返回 1，`out` 是 ROOT 店导出的临时 PEM（调用方用完删）。

BS 侧不再出现 `hub_platform()` / `TEMP` / `/tmp`；`crypto_trust` PASS。这是**新增 1 个 OS 边界 extern**（220→221）换来的跨平台收敛；2026-12-29 又加 `hub_recv_timeout`（221→222，socket 收包超时，给 `hub_dns` 用）与 `hub_is_windows`（222→223，平台判定，把 `proc_is_windows`/`tool_is_windows` 的 BS 侧比较收进 C）。

---

## 六、结论（对照审查标准）

| 审查标准 | 结论 | 证据 |
|---|---|---|
| **运行时最小化** | ⚠️ 223，未再缩小 | 22 个 BS 可化候选已**逐条处置**，0 个可安全迁移（codegen 生成 / 需全局可变态 / Windows 编码语义）；D-68、`hub_recv_timeout`、`hub_is_windows` 各加 1 个 OS 边界（220→223） |
| **只有 OS/硬件边界留 C** | ✅ 达标 | 201/223 是 OS/libtcc/ABI/平台；22 个纯算法已识别 |
| **新增 extern 先回答"为什么 BS 做不到"** | ✅ 达标 | `runtime_deps.sh` 判红；基线 223；0 未登记 |
| **未使用 extern 不滞留** | ✅ 达标 | 14 个全在白名单（有理由）；0 个未登记 |
| **平台差异进运行时** | ✅ 达标 | 93 分支、统一名字；`hub_trust.bs` 的 BS 侧分支已收进 C（D-68） |
| **跨平台真实可用** | ⚠️ 仅剩不可实现原语 | 只剩 `fork`/`setsid`（Windows 无此能力，`fork` 有 `hub_spawn_io` 替代）；`execvp` 已用 spawn+wait 模拟；`cond/mutex/waitpid`/`dir_is_dir` 是真实现；`epoll`/`mmap`/`shm`/`termios` BS 侧不可达 |
| **运行时声明与 C 定义同步** | ✅ 达标 | `runtime_sync.sh` PASS |
| **运行时依赖台账** | ✅ 达标 | `runtime_deps.sh` PASS（223/223） |

---

## 七、建议（按收益/风险排序）

1. ~~减 12 个（首选）~~：**已逐条处置，结论是 0 个可安全迁移**（详见 `docs/RUNTIME_DEPS.md` 的两节）。
   `hub_file_exists`/`hub_file_size` 不是「可 BS 化」而是 OS 编码边界（Windows `_waccess`/`_wfopen` 宽路径；
   `hub_stat` 是窄路径）；其余 22 个受 codegen 生成、全局可变态（`rand`）、热路径三类约束。
   若要再减，先解决这三条（改 codegen 并重 bootstrap / 给 BS 加受控状态原语 / 升级 `hub_stat` 为 wide）。
2. ~~修 D-68~~：**已修**（`hub_trust_system_ca_path`，220→221）。
3. ~~跨平台桩清单化~~：**已做并复核**（`docs/platform_stubs.md`）：旧表 9 类里只有 `fork/execvp/setsid` 是缺口；`execvp` 已补，`cond/mutex/waitpid`/`dir_is_dir` 是真实现，`epoll`/`mmap`/`shm`/`termios` BS 侧不可达，`sem` 是待接线 API。
4. ~~新增 extern 的增量门禁~~：**已做**（`runtime_deps.sh` 要求新增 extern 名字出现在 `RUNTIME_DEPS.md`）。
5. **不建议**把 `hub_ptr_*`/`hub_tcc_*`/平台 GUI 迁 BS：它们是 ABI/OS 边界，迁了会把 C 运行时变成"BS 模拟 C"，违反最小化。

---

## 八、复算

```bash
python3 tests/tools/runtime_audit.py
python3 tests/tools/runtime_audit.py --names   # 只列 22 个 BS 可化候选（给台账对表）
python3 tests/tools/runtime_usage_report.py
bash tests/runtime_deps.sh
bash tests/runtime_sync.sh
bash tests/runtime_unused_gate.sh
grep -c '^extern fn' bootcompiler/runtime.bs
grep -cE '#ifdef _WIN32|#if defined\(_WIN32\)' bootcompiler/bscc_runtime.h
grep -c 'return -1;' bootcompiler/bscc_runtime.h
```

> 本文件是 `docs/audit_target.md` C 面的展开；C 面当前 **5/7**，两个欠账是
> `RUNTIME_DEPS` 的 22 个候选已逐条处置（结论：0 个可安全迁移）与 Windows 桩（`hub_trust` 的 BS 侧分支已修，D-68）。
