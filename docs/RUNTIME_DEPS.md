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

`bootcompiler/runtime.bs` 共 **226** 个 `extern fn`，基线清单在
`tests/data/runtime_externs.txt`，由 `tests/runtime_deps.sh` 对表：

- **新增 extern 判红**（要求先给「为什么不能 BS 实现」，且名字必须出现在本文件里）；
- 移除 extern 只 INFO（可更新基线）。

> 220 → 221 的唯一新增是 D-68 的 `hub_trust_system_ca_path`（OS 边界：
> Windows 没有 CA 文件，必须由 C 从 ROOT 店导出临时 PEM；Linux/macOS 给 bundle 路径）。
> 它不是「可 BS 化」对象，见下表「OS 边界」一节。
>
> 221 → 222 的新增是 `hub_recv_timeout`（OS 边界：socket 收包超时；`hub_dns` 用它把 2 秒超时收进 C，避免 UDP 黑洞把调用方拖死）。
>
> 222 → 223 的新增是 `hub_is_windows`（OS 边界：平台判定；把 `proc_is_windows` / `tool_is_windows` 的 BS 侧字符串比较收进 C，D-68 同一口径）。
>
> 223 → 226 的新增是 `hub_stdin_poll`、`hub_progress_set`、`hub_progress_call`（OS 边界 + 编译器缺陷绕行）：
> `hub_stdin_poll` 在长任务执行期间非阻塞轮询 stdin，抢先读走 MCP `notifications/cancelled`，
> BS 侧无句柄级 poll 原语；`hub_progress_set` / `hub_progress_call` 为 SDF 渲染循环提供
> 进度/取消回调槽 —— 本仓内置 TCC 对「struct 成员是函数指针」的 `f.call(...)` 调用会生成
> 触发 `0xC0000005` 的代码（最小复现 `.temp/tcc_fnptr.c`），而纯 `typedef` 函数指针调用正常，
> 所以回调经 `bscc_runtime.h` 的纯函数指针槽注册，不用 BS `view` 承载函数指针。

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
| 其余 | 134 | 内存/字符串/文件/socket/时间/数学/进程 | 多数否；少数纯算法可 BS 化 |

## 一、已评估：OS 边界，保留（2026-12-29）

这两个函数在 `runtime_audit.py` 里归入「文件」类（不是下面的 22 个纯算法候选），
单独列在这里是因为它们**看起来**最容易用 `hub_stat` 替掉，结论是**不能**：

| 函数 | 调用面（现算） | 为什么保留 |
|---|---|---|
| `hub_file_exists` | 38 文件 / 72 处 | Windows 分支优先 `_waccess(bscc_w_wpath(path))`，即 UTF-8→wide 后按宽字符判存在；`hub_stat` 走 `bscc_w_path` 窄路径 + `_stat`。换成 BS 判 `hub_stat == 0` 会让**非 ASCII 路径在 Windows 上判错**（误报不存在）。修法是先把 `hub_stat` 升级成 wide（受 tcc/msvcrt 的 `_wstat` 链接限制，见 `bscc_runtime.h` 的 `hub_file_size` 注释），否则不迁。 |
| `hub_file_size` | 79 文件 / 88 处 | 同上：Windows 分支是 `_wfopen` + `fseek/ftell`（因为 `_wstat` 在 tcc+msvcrt 下链接失败）。`hub_stat` 的 `_stat` 窄路径同样丢宽字符。调用面最大，迁移收益为负。 |

## 二、纯算法/文本候选（22 个，逐条处置）

> 处置口径：**「保留」必须有理由**。调用面用
> `git grep -l '<名>' -- '*.bs' | grep -v bootcompiler/runtime.bs` 现算，不是估的。
> 这份表是 `runtime_deps.sh` 那句话「新增 extern 前先回答为什么 BS 做不到」的**存量半边**：
> 新门口管增量，这张表管存量，两张合起来才是「运行时最小化」。
> 分类来源：`tests/tools/runtime_audit.py`（可复算）。

| 候选 | 处置 | 调用面（现算） | 理由（为什么不是「忘了做」） |
|---|---|---|---|
| `hub_strlen` | 保留 | 450 文件 / 2655 处 | 全仓最底层原语；编译器生成模板也直接用。替换面 = 重写生成模板。 |
| `hub_format` | 保留 | 506 文件 / 4202 处 | 同上，且是错误消息/日志的统一入口；`fmt_*` 只覆盖一部分语义。 |
| `hub_str_eq` | 保留 | 257 文件 / 2061 处 | 编译器生成模板直接产出 `hub_str_eq(...)`；改模板要重 bootstrap 全部产物。 |
| `hub_strcmp` | 保留 | 73 文件 / 208 处 | 同上（生成模板 + 排序/比较热路径）。 |
| `hub_string` | 保留 | 17 文件 / 48 处 | `codegencore.bs` 会**生成** `hub_string(...)` 调用；它是语言输出的一部分，不是可自由替换的库函数。 |
| `hub_stringf` | 保留 | 7 文件 / 7 处 | 同上（浮点串化，codegen 生成）。 |
| `hub_string64` | 保留 | 见 `json/toml/xml/yaml` 等 | 同上；且被文档 codec 用来写整数。 |
| `hub_string_u32` / `hub_string_u64` / `hub_string_bool` | 保留 | 生成模板/全仓 | 同上，codegen 的整型/布尔串化路径。 |
| `hub_fprintf` | 保留 | 25 文件 / 262 处 | 直接收 `FILE*`（`FileHandle`）；BS 侧没有 `FILE*` 抽象，`fmt_*` 只产字符串、不落流。 |
| `hub_bytes` | 保留 | 33 文件 / 175 处 | `Ptr + len` 的裸字节视图，语义在 `hub_slice` 之下；BS 化要引入新的切片层，收益为负。 |
| `hub_str_dup` | 保留 | 2 文件 / 22 处 | arena/所有权原语（`ptr_alloc` + 拷贝），与 `hub_str_adopt` 成对；单独换掉会破坏所有权口径。 |
| `hub_strdup` | 保留 | 33 文件 / 124 处 | 同上（宽字符/窄字符两套拷贝入口）。 |
| `hub_str_adopt` | 保留 | 3 文件 / 9 处 | 所有权**转移**：把已分配缓冲交给字符串层，BS 侧无法表达 free 语义。 |
| `hub_htons` | 保留 | 5 文件 / 22 处 | 网络热路径；一次调用换一次字节交换，BS 位运算版本无性能/正确性收益。 |
| `hub_inet_addr` | 保留 | 2 文件 / 3 处 | 点分十进制解析的边界（前导零/短路/溢出）已有对拍；BS 重写容易在边界上分叉。 |
| `hub_sin` / `hub_cos` / `hub_sqrt` / `hub_exp` / `hub_log` | 保留 | 8–17 文件 | C `libm` 的 NaN/±inf/亚正规/舍入行为是平台一致的；BS 自写会在边界上与 C 数学库分叉。`ldd` 已只剩 `libm`/`libc`，没有额外依赖。 |
| `hub_rand` / `hub_srand` | 保留 | 1 文件 / 2 处 | 需要**模块级可变态**；BS 没有全局可变变量（`mut` 也在 v0.2.0 移除计划里）。且随机序列被夹具生成器用于逐字节复现，换算法会破坏可复现性。 |

**结论**：22/22 已逐条处置，**当前 0 个可安全迁移**。这不是「遗漏」，是三条硬约束的交集：
① codegen 会生成其中一部分调用（`string*`/`str_eq`）；② 需要全局可变态（`rand`）；
③ Windows 编码语义（`file_*`，见上一节）。因此 **C5 的「递减」目标本轮不成立**，
运行时维持 226；后续若要再减，先解决这三条（改 codegen → 重新 bootstrap，或给 BS 加受控状态原语）。

## 怎么用

```bash
bash tests/runtime_deps.sh
```

- 新增 extern：脚本会列出新增名字并 `RESULT: FAIL`；先尝试 BS 实现，确需 C 时
  必须同时做两件事 —— ① 更新 `tests/data/runtime_externs.txt`；② 在本文件里
  写一行（名字加反引号）说明「为什么 BS 做不到」。只更新基线不写理由，脚本仍判红。
- 删除 extern：脚本只 INFO，更新基线即可。
- 存量候选（22 个）的处置见上面第二节；新增候选请追加到那张表，别新开一份清单。
- 脚本会额外把 `runtime_audit.py --names` 的 22 个候选与本文件对表：任何一个候选
  在本文里找不到（反引号）名字，就判红 —— 防止分类器与台账任一侧漂移。
