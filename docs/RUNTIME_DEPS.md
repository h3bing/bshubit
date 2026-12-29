# 运行时依赖台账（RUNTIME_DEPS）

## 原则

这个项目是**封闭系统**：交付物只有 `bin/` 下那几个可执行件，运行时依赖越少越好。

1. **能 BS 实现就用 BS 实现**。纯算法、纯数据结构、纯字节操作，优先落在
   `L1-base/`、`L2-structure/`、`L4-domain/` 的 `.bs` 里，不进 C 运行时。
2. **只有 OS/硬件边界才留在 C**：进程、线程、socket、文件、终端、窗口、
   剪贴板、TLS/熵源、libtcc。它们无法用 BS 安全地表达。
3. **新增 extern 必须先回答**：为什么 BS 做不到？如果不能，先在 `.bs` 里实现，
   再考虑 `bootcompiler/runtime.bs`。
4. **运行时扩容**：新增能力优先以 BS 模块/工具的形式挂进 agent，而不是往
   `bscc_runtime.h` 里堆 C 函数；运行时保持小而稳定。

## 当前读数

`bootcompiler/runtime.bs` 共 **220** 个 `extern fn`，基线清单在
`tests/data/runtime_externs.txt`，由 `tests/runtime_deps.sh` 对表：

- **新增 extern 判红**（要求先给「为什么不能 BS 实现」）；
- 移除 extern 只 INFO（可更新基线）。

按前缀的粗分类：

| 前缀 | 数量 | 说明 | 能否 BS 化 |
|---|---:|---|---|
| `hub_ptr_*` | 34 | 指针读写/调用 | 否，底层原语 |
| `hub_tcc_*` | 15 | libtcc 绑定 | 否，外部库 |
| `hub_win_*` | 13 | Windows 窗口 | 否，OS |
| `hub_x11_*` | 9 | X11 窗口 | 否，OS |
| `hub_gdi_*` | 3 | GDI 绘制 | 否，OS |
| `hub_clip_*` | 2 | 剪贴板 | 否，OS |
| `hub_mutex_*` / `hub_cond_*` / `hub_sem_*` / `hub_thread_*` | 13 | 线程同步 | 否，OS |
| 其余 | 131 | 内存/字符串/文件/socket/时间/数学/进程 | 多数否；少数纯算法可 BS 化 |

## 可 BS 化的候选（按收益排序）

- `hub_htons` / `hub_inet_addr`：字节交换与点分十进制解析，纯算法，可 BS。
- `hub_str_eq` / `hub_strcmp`：已有 BS 侧 `hub_str_compare` 等实现，可逐步收敛。
- `hub_string*` 数字转字符串：可用 `L2-structure/hub_fmt.bs` 的 `fmt_*` 替代。
- `hub_file_size` / `hub_file_exists`：可用 `hub_stat` + BS 判据替代（但会多一次
  系统调用，收益有限）。

**不在本轮替换的原因**：这些函数调用点多、性能敏感，替换需要逐点迁移和回归；
先立台账与门禁，后续按「调用点少、纯算法」的顺序逐个收敛。

## 怎么用

```bash
bash tests/runtime_deps.sh
```

- 新增 extern：脚本会列出新增名字并 `RESULT: FAIL`；先尝试 BS 实现，确需 C 时
  更新 `tests/data/runtime_externs.txt` 并在 PR/提交里写明理由。
- 删除 extern：脚本只 INFO，更新基线即可。
