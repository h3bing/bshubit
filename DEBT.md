# 已知欠账账本（DEBT）

> 这份文件回答一个问题：**「这个仓库里有哪些事我们知道没做完，而且现在没有任何东西会替我们记住它？」**
>
> 它由 `tests/debt_ledger.sh` 判（已进 `tests/all_gates.sh` 默认集与 `tests/ci.sh --fast`）。
> 判据不是「欠账有没有还完」—— 那不可能全绿；判据是**每一笔欠账都还在账上、有登记日期、有消账路径、且没被悄悄删掉**。

---

## 为什么需要这份账本

本仓自己反复记过同一族事故（`bug.md` §278「修好了但没人看」、§291「恒红的门等于没有门」、§297「静默通过比报错更危险」）。
这一族有一个共同形状：**某件事被写进了注释、写进了 README、写进了评估报告，但没有任何一道门在它变坏时说话。**

`REVIEW_bshubit.md` 与 `EVALUATION.md` 里列出的 P1/P2/P3 项，此前正是这个形状 ——
它们被写下来了，但**没有任何机制阻止它们被遗忘**。这份账本就是那个机制。

**账本不承诺「都会还」。它承诺「不会悄悄消失」。**

---

## 账本格式（机器可读，`tests/debt_ledger.sh` 逐条校验）

每条欠账是一个 `## D-NN` 小节，小节内必须有这四行（键名固定，顺序不限）：

```
- 登记: 2026-11-16
- 严重度: P1
- 现状: 一句话说清现在是什么状态
- 消账: 一句话说清怎么才能把这条划掉（必须可执行，不能是「以后注意」）
```

`tests/debt_ledger.sh` 判四件事：

1. **每条 `## D-NN` 都有那四行**，且 `登记` 是合法日期、`严重度` 是 `P0/P1/P2/P3` 之一。
2. **`消账` 不能是空话** —— 必须含一个可执行标记（反引号里的命令、`tests/` 路径、或 `make` 目标）。
3. **编号连续无洞**（`D-01`…`D-NN`），防止有人删掉中间一条来「消账」。
4. **`登记` 日期不晚于今天**，且**没有一条欠账的 `登记` 比 `DEBT.md` 的 git 首次提交还早**（防止伪造历史）。

> ★ 第 3 条是这份账本的关键：**删掉一条欠账，比还掉它容易得多。**
> 编号连续性让「悄悄删掉」变成一道会红的门。

---

## 当前欠账

## D-01 范式核心指标从未被真模型量过

- 登记: 2026-11-16
- 严重度: P1
- 现状: `tests/bench.sh` 三档里，进离线门禁的两档（mock / socket）**都没有真模型** —— mock 档是 `tests/cases/agent_bench.bs:83` 一段写死的 JSON，socket 档是 `BENCH_LLM_MODEL=scripted` 的剧本服务。唯一有真模型的 live 档需要 `BENCH_LLM_HOST` / `BENCH_LLM_MODEL`，缺了就跳过。于是「BS 语言为提高生成成功率服务」这句主张**目前不可证伪**。
- 消账: 跑一次 `BENCH_LLM_HOST=<端点> BENCH_LLM_MODEL=<模型名> bash tests/bench.sh --live`，读数落到 `tests/bench/last_live.txt` 后 `bash tests/bench_live_owed.sh` 转绿；届时把本条改为「已量，读数见该文件」。

## D-02 `bench_live_owed.sh` 装了但不在任何门禁集里

- 登记: 2026-11-16
- 严重度: P1
- 现状: 这道门**存在、能跑、且当前是红的**（`rc=1`，0.01 秒），`README.md` 与 `ARCH_REVIEW.md` 都把它写成「门禁」。但它**不在 `tests/all_gates.sh` 的 `GATES` 数组里，也不在 `tests/ci.sh` 里** —— 正是本仓 §278 那一族「装了但没人跑的门」。它红着，而没有任何自动化会看见。**2026-11-16 复核：本条仍未消** —— 本轮把 `memory_wired.sh`（同族、已转绿）并进了默认集，但 `bench_live_owed.sh` 仍红（它等 D-01 的 live 读数），按「红着的门不进必跑集」（§291）继续留在集外。**它现在至少被这份账本记住了**，这是本轮唯一的变化。
- 消账: 二选一 —— ① 先还 D-01，它转绿后并入 `tests/all_gates.sh` 的 `GATES` 数组（与 `memory_wired.sh` 同一路径）；② 若长期不打算量，就把它从 README/ARCH_REVIEW 的「门禁」措辞里降级为「待办脚本」，并删掉本条。**不许保持「文档说是门禁、实际没人跑」这个状态。**

## D-03 两份编译器实现只靠差分耦合

- 登记: 2026-11-16
- 严重度: P1
- 现状: C 引导器（`bootcompiler/compiler.c`，约 1 万行）与 `.bs` 自举编译器（`bshost`）共享语言规范、不共享实现，耦合它们的只有 `lexer_cross` / `parser_cross` / `sema_cross` / `diag_bytesync` 四道差分门。差分能抓「两边不一致」，**抓不到「两边一起错」**。`ARCH_REVIEW.md` 自己把这条列为「缺口 B」，至今未闭合。
- 消账: 短期把 C 侧冻结为「参考实现」、只修安全（写进 `bootcompiler/README` 或 `Makefile` 头注即可算消账）；长期用 `.bs` 单实现 + 极小 C 启动器，把「两份实现」降为「一份实现 + 一份引导」。

## D-04 AST / token 没有 teardown，`make asan` 只能在 `detect_leaks=0` 下绿

- 登记: 2026-11-16
- 严重度: P2
- 现状: **已消（2026-11-19）**。teardown 就位（bug.md §342）：登记式回收——
  `atexit` 统一放 AST arena（ast_arena_free_all）、children 数组与全部语义
  标注（sem_strdup 登记表，孤儿节点靠它兜底）、view_table、LSP 符号表、
  Token.str_val；覆盖泄漏点（fs->return_type/param_types 重定义）改先放后赋。
  `detect_leaks=1` 实测：hub_text.bs / hub_ssh_auth.bs 均 0 泄漏（原 2035 次
  分配 / 566 KB）。libtcc 静态链需 `LD_PRELOAD=libasan.so`。
- 消账记录: Makefile 注释已从「已知债务」改为「历史」；`detect_leaks=1` 可
  作为日常检查档。
- 残留: 编译器错误早退路径（读不到文件等）不 teardown——进程即退、诊断已
  印，属预期。
- 消账: 已执行完毕——`make asan` 后 `LD_PRELOAD=$(gcc -print-file-name=libasan.so) ASAN_OPTIONS=detect_leaks=1 bin/bscc-asan L1-base/hub_text.bs --check` 实测 0 泄漏；本条改为历史记录。

## D-05 `--full` 三道全语料门禁从未完整跑完过一次

- 登记: 2026-11-16
- 严重度: P2
- 现状: **已消（2026-11-19）**。三道已各自以 `--full`（无分片、整道一轮全语料）完整跑完且全绿：`codegen_cross` 728/728（约 17 分钟，§337 CODEGENSLOW 修复后）、`bshost_cross` 728 check + 242 运行（约 35 分钟，首跑抓获 ml_dense_sparse 真段错误，见 bug.md §338）、`compile_pipe_cross` 728/728（约 15 分钟）。
- 记录: 实测读数已录入 `tests/all_gates.sh` 头部表与三道内部注释；上限按「3 × 实测最大值」推导（3600 秒，取 bx_full 35 分钟向上取整的裕度）。首次 --full 即证明其价值：抓到了 CROSS_SHARD 小分片永远遇不到的运行段 SIGSEGV。
- 消账: 复核命令 `bash tests/all_gates.sh --full`；读数已录入 `tests/all_gates.sh` 头部表。本条已清。

## D-06 `bug.md` 单文件 2.0 MB / 21,828 行，新读者无法使用

- 登记: 2026-11-16
- 严重度: P2
- 现状: `bug.md` 2,044,087 B / 21,828 行 / 117 个 `## §` 节；`README.md` 231,802 B / 1,316 行。内容质量不低，但**单文件 2 MB 的缺陷账本**既无法被新读者通读，也无法被 diff 审阅。信息密度高 ≠ 可读。
- 消账: 已补 `bug-index.md`（117 节的可导航索引，由 `tests/doc_index_sync.sh` 判它与 `bug.md` 的 `^## §` 集合逐条一致）。**本条要等 `bug.md` 真正按主题或按季度拆成多文件 + 一个索引**才算消账；索引只是让「现在能用」，不是拆分本身。

## D-07 33 个跳过件长期无主

- 登记: 2026-11-16
- 严重度: P3
- 现状: **已消（2026-11-19）**。`tests/run.sh` 收尾现在按「缺什么」分组打印
  跳过件成分（驱动件/复现件/非确定/外部依赖/探针活服务/欠金标，各组计数），
  分母不再只是一个黑盒总数。分组依据即各案在 SKIPPED 里登记的原因短语。
- 消账: 分组输出由 `bash tests/run.sh` 收尾的「按缺因分组」段给出；
  各组的「谁能补」：驱动件/复现件/非确定 = 有意分类无需补；外部依赖 =
  装/起 openssl s_server 即可转绿；欠金标 = 补 `tests/expected/*.out` 后
  自然进门禁。本条改为「已分组，见该输出」。

---

## 怎么加一条欠账

1. 在「当前欠账」末尾追加 `## D-NN`（NN 接着上一个编号，**不许跳号**）。
2. 写全那四行。`消账` 必须含一个可执行标记（反引号命令 / `tests/` 路径 / `make` 目标）。
3. 跑 `bash tests/debt_ledger.sh` 确认绿。

## 怎么消一条欠账

**不许直接删小节。** 把 `现状` 改成「已消：<证据>」，`严重度` 改成 `P3`，并在小节标题后加 `（已消 YYYY-MM-DD）`。
`tests/debt_ledger.sh` 认这个形状，编号连续性也仍然成立 —— 账本因此保留「这笔曾经欠过」的历史，
而不是让下一个人以为它从来没欠过。
