# 跨平台桩清单（Windows 侧，2026-12-29）

> 依据：`DEPENDENCIES.md` §3 + `docs/runtime_audit.md` §5.2 + `bootcompiler/bscc_runtime.h` 实读。
> 目的：把「统一名字在、Windows 实现是桩」列成**可复算的表**，并区分
> 「不可实现」「已实现」「不可达」「待接线」——旧表把这四类混成了「桩」。
> 判据：`grep -c 'return -1;' bootcompiler/bscc_runtime.h`（134，含正常错误路径，是代理指标）。
>
> **2026-12-29 复核结论**：旧表列的 9 类里，只有 `fork/execvp/setsid` 是真正的
> Windows 缺口；其中 `execvp` 已用 `CreateProcess + 继承 std 句柄 + 等待` 模拟
> （`bs serve` 因此可用）。`cond/mutex/waitpid` 是**真实现**，`epoll/mmap/shm/termios`
> **根本没进 `runtime.bs`**（BS 侧不可达），`sem` 是**无创建入口的保留 API**。

---

## 一、平台矩阵

| 平台 | 构建 | 门禁 | 状态 |
|---|---|---|---|
| Linux x86-64 | ✅ | ✅ | 主开发环境 |
| Windows x86-64 (MinGW-w64) | ✅（`mingw32-make`） | ⚠️ 需 Git Bash，未在 CI 验证 | 构建链已闭合；`run.ps1` 有读数 |
| macOS | ⚠️ 有 `__APPLE__` 分支 | ❌ | 未验证 |
| Android / 鸿蒙 | ❌ | ❌ | 仅设计上可扩展 |

---

## 二、从 BS 可达的 Windows 缺口（2 个）

| 函数 | Linux | Windows | 状态 | 替代路径 |
|---|---|---|---|---|
| `hub_fork` | 真 `fork` | 返回 `-1` | **不可实现**（Windows 无 fork） | `hub_spawn_io` / `hub_spawn_io_err`（CreateProcess + 管道）；`subproc_spawn_log` 已在 `proc_is_windows()` 分支走这条路 |
| `hub_setsid` | 真 `setsid` | 返回 `-1` | **无对应能力**（Windows 无会话/进程组） | 无；调用方 `hub_process.bs` 不检查返回值，daemonize 在 Windows 不适用 |

> `hub_fork` 在 `hub_process.bs:443` 的 fork 路径**没有 BS 调用者**；Windows 侧
> 由 `subproc_spawn_log` 的 `proc_is_windows()` 分支直接走 `hub_spawn_io_err`。

---

## 三、已实现 / 已修（不是桩）

| 函数 | Windows 实现 | 证据 |
|---|---|---|
| `hub_cond_new/wait/signal/broadcast/free` | `CONDITION_VARIABLE`（`SleepConditionVariableCS` / `WakeConditionVariable` / `WakeAllConditionVariable`，按 kernel32 取址） | `bscc_runtime.h` 的 `_WIN32` 分支；被 `agent_host.bs` / `subagent.bs` 实际使用 |
| `hub_mutex_new/lock/unlock/free` | `CRITICAL_SECTION` | 同上 |
| `hub_waitpid` | spawn 槽表 + `WaitForSingleObject` + `GetExitCodeProcess` | 认领式出槽；`hub_kill` 同 pid 可并发 |
| `hub_execvp` | **`CreateProcess` + 继承 std 句柄 + 等待**（模拟 exec） | 2026-12-29 新增 `hub_spawn_wait_inherit`；`bs serve` 在 Windows 上不再是死路 |
| `hub_dir_is_dir` | `FindFirstFileA` 的 `FILE_ATTRIBUTE_DIRECTORY` → `isdir` | 旧读数「恒 0」已过期；`hub_readdir` 把名字与 `isdir` 一起存进迭代器 |

---

## 四、不可达（不在 `runtime.bs`，C 内部；无跨平台债务）

这些函数在 `bscc_runtime.h` 里有 `#ifdef _WIN32` 的 `-1`/`NULL` 分支，但**没有
`extern fn` 声明**，BS 侧调不到，也不参与 `runtime_deps.sh` 的对表：

| 函数 | Windows | BS 调用者 |
|---|---|---|
| `hub_sys_epoll_create1/ctl/wait` | `-1` | **0** |
| `hub_sys_mmap` / `hub_sys_munmap` | `NULL` / `-1` | **0** |
| `hub_sys_shm_open` / `hub_sys_shm_unlink` / `hub_sys_ftruncate` | `-1` | **0** |
| `hub_termios_raw_mode` / `hub_termios_restore` | `-1` | **0** |

> 它们不是「跨平台欠账」，是**尚未接线**的 C 内部面。将来若要从 BS 用，
> 先加 `extern fn` + Windows 真实现，再进 `runtime_deps.sh` 的账。

---

## 五、信号量：保留但无创建入口（不是 Windows 桩）

- `hub_sem_wait` / `hub_sem_post` 是 extern，但**没有 `hub_sem_new` / `sem_init`**；
- 唯一调用者是 `hub_thread.bs` 的 `thread_sem_wait` / `thread_sem_post`；
- 这两个包装函数 **0 调用者**，已登记在 `tests/tools/l46_idle.baseline`（"待接线"）。

结论：它不是「Windows 桩」，是**保留的待接线 API**。接线前先补 `hub_sem_new/free`
（Windows 用 `CreateSemaphore`），否则调用方拿不到合法句柄。

---

## 六、为什么保留（而不是删）

- 这些函数是**统一名字**：BS 侧只调 `hub_*`，不写平台条件；
- Windows 没有对应能力时，返回 `-1` 让调用方走**另一条路**（如 `hub_spawn_io`），
  而不是让链接失败；
- 删除会让「统一 API」退化成「每个平台一套名字」，违反 `cross-platform` 技能。

---

## 七、待办（按影响排序）

1. ~~`hub_dir_is_dir`~~：**已修**（`FindFirstFileA` 的 `FILE_ATTRIBUTE_DIRECTORY`）。
2. ~~`cond/sem` 的 Windows 真实现~~：`cond/mutex` **已是真实现**；`sem` 是待接线 API，不是桩。
3. ~~`fork/exec/waitpid`~~：`waitpid` 已实现；`execvp` 已用 spawn+wait 模拟；只剩 `fork/setsid`
   是 Windows 无此能力的原语，均有替代路径。
4. **`sem` 接线**：先补 `hub_sem_new/free`，再让 `thread_sem_*` 有真实调用者。
5. **`epoll`/`mmap`/`shm`/`termios`**：无 BS 调用者，保留 C 内部面；接线时再补 Windows 实现。

---

## 八、复算

```bash
grep -c 'return -1;' bootcompiler/bscc_runtime.h
grep -nE 'hub_fork|hub_execvp|hub_waitpid|hub_cond_|hub_sem_|hub_dir_is_dir' bootcompiler/bscc_runtime.h
grep -n 'hub_sys_epoll\|hub_sys_mmap\|hub_sys_shm_\|hub_termios_' bootcompiler/runtime.bs   # 应为空
grep -n '平台差异的已知桩' -A 4 DEPENDENCIES.md
```

> 本文件是 `docs/runtime_audit.md` §5.2 的展开；C 面当前 **5/7**，两个欠账是
> `RUNTIME_DEPS` 的 22 个候选（已逐条处置，结论是 0 个可安全迁移）与本文的 2 个
> 不可实现原语（`fork`/`setsid`，均有替代路径）。
