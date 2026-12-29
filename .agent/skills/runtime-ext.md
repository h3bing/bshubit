allowed_tools: read,write,edit,compile,run,bash,api_lookup,api_detail
# 运行时扩展规范（BS vs C）

## 判据（先回答，再动手）
1. **纯算法 / 纯数据结构 / 纯字节操作** → **BS**，落 `L1-base/`、`L2-structure/`、`L4-domain/`。
2. **OS / 硬件边界**（进程 / 线程 / socket / 文件 / 终端 / 窗口 / 剪贴板 / TLS / 熵源 / libtcc）→ **C runtime**。
3. **BS 实现困难**（性能 / UB / ABI / 无法安全表达）→ **C runtime**。
4. 其余 → **先 BS**；确需 C 时写清「为什么 BS 做不到」。
5. **跨平台**：同一份 BS 源码在所有平台编译；平台差异只在 C `#ifdef`；新增平台能力用**统一名字**，不要 `hub_linux_*` / `hub_mac_*`。详见 `cross-platform`。

## 新增 extern 的流程
1. **先搜**：`grep -rn 'fn <name>' L1-base L2-structure L4-domain core.bs`；已有实现就复用。
2. **能 BS 就 BS**：新模块放对应层，`import` 使用；不要进 `runtime.bs`。
3. **确需 C**：
   - `bootcompiler/runtime.bs` 加 `extern fn ...`；
   - `bootcompiler/bscc_runtime.h` 加实现；
   - `tests/data/runtime_externs.txt` 加基线；
   - 在 `docs/RUNTIME_DEPS.md` 的候选表/理由里登记「为什么 BS 做不到」。
4. **跑门禁**：`runtime_sync.sh`（声明必须有 C 定义）、`runtime_unused_gate.sh`（未使用判红）、`runtime_deps.sh`（新增判红）、`runtime_usage_report.py`（量具）。
5. **回归**：`bash tests/all_gates.sh --gate=runtime_sync.sh --gate=runtime_unused_gate.sh --gate=runtime_deps.sh`；`make bootstrap`；`bash tests/run.sh <case>`。

## 当前读数（2026-12-29）
- `bootcompiler/runtime.bs` **220** 个 extern；基线 `tests/data/runtime_externs.txt` **220** 行。
- 按前缀：`hub_ptr_*` 34 · `hub_tcc_*` 15 · `hub_win_*` 13 · `hub_x11_*` 9 · `hub_gdi_*` 3 · `hub_clip_*` 2 · 线程同步 13 · 其余 131。
- 可 BS 化候选（逐条处置）见 `docs/RUNTIME_DEPS.md`：`hub_file_exists` / `hub_file_size` 优先，`str_*` / `string*` 最后。

## 反例
- 为纯算法加 C extern（`hub_htons` 这类已存在，新增前先搜）。
- 加了 extern 没有调用点（`runtime_unused_gate` 会红）。
- 用裸指针做本可用 `HubSlice` / `HubMap` / `HubText` 表达的事。
- 把平台长尾塞进默认 `runtime.bs`（应显式平台模块，见 `docs/runtime_slimming.md`）。

## 验证
- 新增/删除 extern：`bash tests/runtime_deps.sh`（新增必须改基线并写理由）。
- 声明与定义：`bash tests/runtime_sync.sh`。
- 未使用：`bash tests/runtime_unused_gate.sh`。
- 只读报告：`python3 tests/tools/runtime_usage_report.py`。
