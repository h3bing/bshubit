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
  ★**2026-12-14 首次真模型实测**（LongCat-2.5，api.longcat.chat，1M 上下文）：
  `tier=write conv=1`（11 轮 / 12 工具 / 34,400 tok）· `tier=change conv=1`（18 轮 / 16 工具 / 59,932 tok）·
  `tier=review conv=0`（4 轮 / 4 工具 / 9,580 tok，`plan=0 left=1`）⇒ **三档收敛了两档**，
  读数因此没有落盘，本条**未消**；但它第一次有了真读数，不再是「从未量过」。
- 消账: 跑一次 `BENCH_LLM_HOST=<端点> BENCH_LLM_MODEL=<模型名> bash tests/bench.sh --live`，读数落到 `tests/bench/last_live.txt` 后 `bash tests/bench_live_owed.sh` 转绿；届时把本条改为「已量，读数见该文件」。

## D-02 `bench_live_owed.sh` 装了但不在任何门禁集里

- 登记: 2026-11-16
- 严重度: P1
- 现状: 这道门**存在、能跑、且当前是红的**（`rc=1`，0.01 秒），`README.md` 与 `ARCH_REVIEW.md` 都把它写成「门禁」。但它**不在 `tests/all_gates.sh` 的 `GATES` 数组里，也不在 `tests/ci.sh` 里** —— 正是本仓 §278 那一族「装了但没人跑的门」。它红着，而没有任何自动化会看见。**2026-11-16 复核：本条仍未消** —— 本轮把 `memory_wired.sh`（同族、已转绿）并进了默认集，但 `bench_live_owed.sh` 仍红（它等 D-01 的 live 读数），按「红着的门不进必跑集」（§291）继续留在集外。**它现在至少被这份账本记住了**，这是本轮唯一的变化。
- 消账: 二选一 —— ① 先还 D-01，它转绿后并入 `tests/all_gates.sh` 的 `GATES` 数组（与 `memory_wired.sh` 同一路径）；② 若长期不打算量，就把它从 README/ARCH_REVIEW 的「门禁」措辞里降级为「待办脚本」，并删掉本条。**不许保持「文档说是门禁、实际没人跑」这个状态。**

## D-03 两份编译器实现只靠差分耦合

- 登记: 2026-11-16
- 严重度: P1
- 现状: **短期档已消（2026-11-19）**。C 引导器（`bootcompiler/compiler.c`）
  已在 `bootcompiler/README.md` 明文冻结为「参考实现」：只修安全类缺陷
  （崩/越界/泄漏），不加功能、不扩诊断、不改代码生成策略；功能演进只在
  `.bs` 自举侧发生。
- 消账: 冻结声明见 `bootcompiler/README.md`（含改动前三自查：安全缺陷？
  差分门绿？定点绿？）。**长期档仍未消**：`.bs` 单实现 + 极小 C 启动器，
  把「两份实现」降为「一份实现 + 一份引导」——独立大工程，另立账本条目。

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
- 记录: 实测读数已录入 `tests/all_gates.sh` 头部表与三道内部注释；上限按「3 × 实测最大值」推导，现表为 **3060 / 6300 / 2700 秒**（codegen / bshost / pipe；旧写「3600 秒」是单次取整，与现行表不符，2026-11-26 同步）。首次 --full 即证明其价值：抓到了 CROSS_SHARD 小分片永远遇不到的运行段 SIGSEGV。
- 消账: 复核命令 `bash tests/all_gates.sh --full`；读数已录入 `tests/all_gates.sh` 头部表。本条已清。

## D-06 `bug.md` 单文件 3.7 MB / 38,219 行，新读者无法使用（数字 2026-12-14 现算）

- 登记: 2026-11-16
- 严重度: P2
- 现状: `bug.md` / `README.md` 的字节·行数·节数**一律现算**（`wc -c`/`wc -l`/`grep -c '^## §' bug.md`）—— 写死读数本身就在腐烂（2026-12-14 实测 `wc -c -l bug.md` = **3,687,615 字节 / 38,219 行**、`grep -c '^## §' bug.md` = **383** 个条目 / **227** 个唯一节号（`tests/doc_index_sync.sh` 同一读数），`bug-index.md` 也是 227 个唯一节号；2026-11-26 的读数是 3,647,192 字节 / 37,423 行 / 359 个条目 / 212 个唯一节号，更早旧写「2.0 MB / 21,828 行 / 184 节 / 157 个唯一节号」是当时的读数，留作历史）。内容质量不低，但**单文件数 MB 的缺陷账本**既无法被新读者通读，也无法被 diff 审阅。信息密度高 ≠ 可读。
- 消账: 已有 `bug-index.md`（生成器 `tests/tools/bug_index_hyphen_gen.py`，由 `tests/doc_index_sync.sh` 判它与 `bug.md` 的 `^## §` 集合逐条一致；§385 前该索引无生成器且停在 §300，门禁必然真红，现已闭合）。**本条要等 `bug.md` 真正按主题或按季度拆成多文件 + 一个索引**才算消账；索引只是让「现在能用」，不是拆分本身。

## D-07 33 个跳过件长期无主

- 登记: 2026-11-16
- 严重度: P3
- 现状: **已消（2026-11-19）**。`tests/run.sh` 收尾现在按「缺什么」分组打印
  跳过件成分（驱动件/复现件/非确定/外部依赖/探针活服务/欠金标，各组计数），
  分母不再只是一个黑盒总数。分组依据即各案在 SKIPPED 里登记的原因短语。
- 消账: 分组输出由 `bash tests/run.sh` 收尾的「按缺因分组」段给出；2026-11-19 实测：
  28 探针/活服务 + 2 驱动件 + 1 非确定 + 1 外部依赖(openssl s_server) + 1 复现件 = 33；
  同日复核：外部依赖那件（tls_ossl）真病是非确定（见 bug.md §345），归组改判后
  外部依赖格清零、非确定 2 件。
  谁能补：
  各组的「谁能补」（实测成分 28+2+1+1+1=33）：驱动件 2/复现件 1/非确定 1 = 有意分类无需补；外部依赖 =
  装/起 openssl s_server 即可转绿；欠金标 = 补 `tests/expected/*.out` 后
  自然进门禁。本条改为「已分组，见该输出」。

---

## D-08 L4–L6 有 350 个「全仓零引用」的顶层函数，尚未分类处置

- 登记: 2026-11-23
- 严重度: P2
- 现状: `tests/tools/l46_idle.py` 首量：定义 4127 个、零引用 329 个（8.0%）；
  2026-11-26 复跑 `python3 tests/tools/l46_idle.py --report` 现读 **定义 4433 个、
  零引用 335 个、基线 335 个、新增 0**（标题数字随现数走，首量留在这一行当历史）。
  本轮只建了台账与基线（`tests/tools/l46_idle.baseline`，
  基线外新增即红），**没有逐条判定它们该接线、该删、还是该保留** —— 与 l123 那
  17 个模块同一形状：数字有了，处置没有（§152：读数不是结论）。
- 消账: 按 `bash tests/l46_consumers.sh --report` 的输出逐类处置（接线 / 删除 /
  登记理由），每处置一批就把对应行从基线摘除并在本条更新剩余数；剩余归零时本条
  按 DEBT.md 的口径改为「已消」。
- 2026-12-14 复跑：`定义=5642 零引用=350 基线=350 新增=0`，`bash tests/l46_consumers.sh`
  ⇒ `RESULT: PASS`。本轮登记 26 条：10 条生产 API/辅助（ODF/DOCX/XLSX/OOXML、
  折行、旋转矩阵、场景 setter）+ 16 条 `*_codec()` 注册入口与 `gui_backend_init`
  （后 16 条此前只被 `.scratch` 里的探针调用而「假活」；引用侧现已排除
  `.scratch/.temp/tmp`）。**逐条分类仍未做，本条不销。**
- 2026-12-12 决定（用户）：零引用函数**暂不处理**，以后可能还要用。分诊表
  `plans/dead_code_triage.md` 只作盘点，不作删除依据；基线维持现状。
- 2026-12-10 复核：基线已重新同步到 **328 项**（摘除 14 条已不再零引用的旧登记；
  `gui_app_basis_clear` 改为由换树路径调用，单点清覆盖位；`gui_svg_paint_size`
  登记为对外便利包装并写明理由）。`bash tests/l46_consumers.sh` ⇒
  `零引用=328 基线=328 新增=0 已消=0 / RESULT: PASS`。**逐条分类仍未做**，本条不销。

---

## 怎么加一条欠账

1. 在「当前欠账」末尾追加 `## D-NN`（NN 接着上一个编号，**不许跳号**）。
2. 写全那四行。`消账` 必须含一个可执行标记（反引号命令 / `tests/` 路径 / `make` 目标）。
3. 跑 `bash tests/debt_ledger.sh` 确认绿。

## 怎么消一条欠账

**不许直接删小节。** 把 `现状` 改成「已消：<证据>」，`严重度` 改成 `P3`，并在小节标题后加 `（已消 YYYY-MM-DD）`。
`tests/debt_ledger.sh` 认这个形状，编号连续性也仍然成立 —— 账本因此保留「这笔曾经欠过」的历史，
而不是让下一个人以为它从来没欠过。

## D-09 `gatebite_gate` 全量顶穿 `all_gates.sh` 给它定的 600 秒上限 —— **已消账 2026-11-23（bug.md §403）**

- 登记: 2026-11-22
- 严重度: P2
- 现状: **已消**。当时全量 11 条 bite 三档实测 **932 秒**（`.temp/bite_full.out`，
  2026-11-23 01:25），而 `tests/all_gates.sh` 给这道门的上限是 **600**
  ⇒ 在聚合器里必然以「超时被杀」收场。
  ★2026-11-23 复测的补充事实：在还是 600 的那段时间里，**另外两处**（`scan.sh` 的
  §393 反引号把夹具喂给 `view`=vim 挂死、§402 的裸名 `bash` 是 WSL）让工具
  **从来没跑满过 28 档** ⇒ 600 这个数**从未被触发**，也就从未有人发现它小。
  两处修好后它第一次真跑，实测 **998 秒**（08:44:59→09:01:37，28 档）。
  成本大头：`scan.sh` 基线/还原两档（各 ~190–200 秒，§401 的超线性）+ `sema_cross` 三档（各 ~110 秒）。
- 消账: 选 **③**（改上限，并同时记下读数）—— ① 分片与 ② `base_env` 都是把「跑不完」
  换成「跑得完但病因还在」，与 §298 同一条理由（那正是 D-10 的教训）。
  已改 `tests/all_gates.sh` 的 `GATES`：`gatebite_gate.sh:…:1500`（实测 ×1.5），
  并在该门头部注释写明实测来源与「scan/sema 提速后这个数应跟着降 —— 上限是实测的推论，不是常量」。
  判据：`bash tests/gatebite_gate.sh` 在 1500 秒内 `RESULT: PASS`（28/28 落位）。

## D-10 `sema_cross` 1470 秒跑不完 778 份 —— 病因在 `bscc --check` 的超线性（bug.md §401）—— **已消 2026-11-23**

- 登记: 2026-11-22
- 严重度: P3
  （★2026-11-23：定级理由原先写在 `严重度:` 后面成 `P1（…）`，而 `debt_ledger.sh` 的判据要求该字段**恰为** `P0|P1|P2|P3` ⇒ 账本红。理由改记在这里，字段只留级别。★2026-11-26 改为 P3 是因为本条已消，按「怎么消一条欠账」的口径降级；历史原因留在这里。）
- 现状: **已消（2026-11-23）**。证据：D-12 的收口读数 `bash tests/sema_cross.sh` **files=788 pass=788 fail=0 / 707s**（`.temp/sema3.out`），已在 1470s 上限内整轮跑完；该门现为 `tests/all_gates.sh` 默认集的一道，2026-11-26 复核 GATES 清单仍含 `sema_cross.sh:语义交叉:1470`。以下是**旧读数，留档**：1470s 上限里只跑到 400/778；单片插桩量出 **73 份 231.8s**（`bscc` 193.5s /
  `bsema` 38.4s），**长尾**：`agent_ui_event.bs` 42.7s / `agent_loop_min.bs` 21.3s /
  `gui_frame.bs` 19.1s … 而纯循环 778 项只要 52ms ⇒ 慢的是 `bscc --check`。
  依赖单独看都「不慢」，合起来 ≈2 倍 —— 热点函数**未定位**（本机无 `gprof`/`perf`）。
- 消账: 已完成（见上）；原方案留档：① 先给 `semantic_check` 加**每函数耗时自报**（`PROGRESS` 已有先例），
  把热点从「猜」变成「读数」；② 定位后修掉超线性（`bscc` 是本仓 C 引导器，
  改它要重跑定点，代价高）；③ 修好之前**不要**用「并行分片」绕过 ——
  `CROSS_SHARD` 已有分片机制，缺的是并行调度，但那是把「跑不完」换成
  「跑得完但病因还在」，§298 同一条理由。

## D-11 HEAPGUARD 探针：命中即 AV、命中不成门禁、且命中与否取决于布局（bug.md §404）

- 登记: 2026-11-23
- 严重度: P1
- 现状: ①②**已消 2026-11-23**（bug.md §409）；③**未消**。
  ① 探针去掉「故意 AV」：`_bs_hg_report` 末尾 `*(volatile int *)0 = 0` 删除，改 `_bs_hg_hits++`；
     且**一块只计一次**（原循环里每个坏字节各报一次 ⇒ 一块被抹平 8B 记 8 次，
     计数把「一块被写坏」放大成「八次越界」）。命中总数由 `_bs_hg_summary()` 印出，
     挂在 `hub_arena_reset` 末尾 —— ★**不挂在 atexit**：JIT 变体 `hub_arena_init_nx`
     不注册 atexit（宿主 `tcc_delete` 后处理器地址即悬垂），只在 `compile_pipe_close`
     显式 reset，挂 reset 里两条路径才都覆盖。armed 时**无条件**印（hits=0 也印）——
     不印就等于判据缺席（§297）。
  ② 新门 `tests/heapguard_gate.sh`（已进 `all_gates.sh`；序号以 GATES 数组现算，不写死）：
     灵敏度档（确定性越界写 `hub_heap_alloc(8)`+`hub_set_byte(p,8,…)` 必须命中
     **且程序跑完** rc=0）+ 干净档（hits=0）+ 抽检 hub_path/vtt。
     实测 **PASS=4 FAIL=0**（2.315s，聚合器单跑 RESULT: PASS）；
     **负对照**（把 off 改成 7 = 不越界）⇒ 灵敏度档 FAIL、RESULT: FAIL。
  ③ **未消**：逐案修越界写（已知 `free-non-heap` 跨层释放、arena 尾哨兵被覆写
     vtt / orc / tls13_keys / render_media …）。★**当前布局下抽检 hits=0**，
     而 §404 已证「0 命中 ≠ 无越界写」（vtt 实证：写出去一个 `:`，判线全 `ok=1`）。
     ⇒ ③ 的前提是**确定性探针**（guard page，或每次分配后即验上一块），
     否则「修完了」无法与「布局没把越界写送到哨兵上」区分 —— 那正是 §404 那一格。
- 消账: ①② 判据 `bash tests/all_gates.sh --gate=heapguard_gate.sh` ⇒ PASS=4 FAIL=0（负对照已实测）；
  ③ 判据 = 确定性探针下 `bash tests/run.sh` 全量 FAIL=0、逐案命中数 0，且每处越界写有源码级归因。
  ★③ 未完成前，抽检档的绿**不构成**内存安全证据（这一句已写进门头注）。
- 2026-12-11 进展：③ 的 **Tier-2 侧确定性档已落地**（`BS_HEAPGUARD_GUARD=1`）—— 每块单独
  `mmap`、末页 `PROT_NONE`、载荷贴着 guard 收尾（16B 对齐余量在 free 时逐字节验）；越过余量
  即当场 SIGSEGV，不再取决于布局。门禁 `heapguard_gate.sh` 新增 D 档：越界写必须
  `rc=139`、干净程序必须 `hits=0`，实测 `PASS=6 FAIL=0`。四个历史命中案
  （vtt / orc / tls13_keys / render_media）在 guard 档下 `hits=0` —— 它们记的是 **arena 侧**
  尾哨兵被覆写，Tier-2 guard 不覆盖那一侧。**arena 侧的确定性仍欠**（按块分 guard 页
  等于每块一页，代价大），③ 继续挂着。
  ★2026-12-11 用 guard 档扫 agent/memory/session 27 案：其余 25 案 rc=0、hits=0；
  `agent_host` 与 `agent_multi` 在 guard 下 SIGSEGV，**逐案归因结果是「案体故意的释放后读取」**，
  不是生产 UAF：`agent_host.bs:704` 连调两次 `host_free(h2)`、`agent_multi.bs:355` 在
  `host_free(hB)` 之后调 `host_is_host(hB)`（现场 gdb：`cmp $0x4d2` = `HUB_AGENT_HOST`，
  指针落在已解除映射的 guard 页里）。这类探针依赖「释放后内存仍可读」这条 UB；
  guard 档把它变成必崩。**要真正安全，调用方该在释放后把指针置 0**，而不是读旧头判类型。
  25 案干净 ⇒ Tier-2 侧这批案子没有抓到别的越界写。
  ★2026-12-14：上面那两个 guard 档 SIGSEGV 的案（`agent_host` / `agent_multi`）根因是
  `host_is_host` 读已释放指针的头部。已在 `agent_host.bs` 加活宿主登记表（`host_new` 登记 /
  `host_free` 摘除 / **命中前只比指针**），两案 guard 档复跑 **rc=0**（`agent_host` 失败 0 项、
  `agent_multi` `P=85 F=0`）；另删掉 `agent_host.bs` 里一处 `host_free(h2)` 连调两次。
  **guard 档 agent 全族扫尾**：25 件 `PASS=24 FAIL=0 SKIPPED=1`（6 分 11.8 秒，与普通档同读数）。
  ③ 仍未消：arena 侧确定性探针与其余越界写。

## D-12 BS 侧语义器漏报**实参类型不匹配**与 **`&T` 非法** ⇒ 与 `bscc` 同构破（bug.md §406）—— **已消账 2026-11-23（bug.md §406）**

- 登记: 2026-11-23
- 严重度: P3
  （原 P1，2026-11-26 按「已消即降 P3」的账本口径同步；理由另起一行，字段本身只留级别）
- 现状: **已消**。`sema_cross` 本轮第一次跑完 788 份（此前 1470s 只到 300/782，见 D-10），
  实测 **pass=784 fail=4**，4 条同一个方向：`bscc` 报 E1002、`bsema` 回 0。
  ★根因**不是**「BS 侧没有检查」：通用实参比对是有的，缺的是**入口条件** ——
  它挂在 `sm_ug(SYM_PT, s3) != 0` 上，而 **`extern fn` 的符号项从不写
  `SYM_PC`/`SYM_PT`**（`K_EXTERN` 分支只写 `SYM_RT`）⇒ `runtime.bs` 的**全部内建**
  在 BS 侧**整块不做**参数个数与类型检查（最小复现：`hub_print_int("abc" as Ptr)`）。
  ★同轮由 `hub_format` 暴露**下半截也漏**：`SYM_VA`（变参标记）同样只有 `fn` 定义处写。
- 消账: 判据 `bash tests/sema_cross.sh` 收尾 `fail=0`（修前 `fail=4`）——
  实测 `files=788 pass=788 fail=0`（707s，`.temp/sema3.out`）。
  ① `L4-domain/compiler/semacore.bs` 新增 `sm_reg_params(s, fd)`，把「数 K_PARAM
  ＋ 建 PT 表 ＋ 写 `SYM_VA`」抽成**一份**，接进 `extern fn` 与 `fn` 声明两条登记路径（§62）；
  ★`fn` **定义**处那份**未**并入（它还兼着 `const` 形参登记与「无标注形参默认
  `unknown`」，并过去是**改语义**不是抽重复），已在原处留注释记债。
  ② 重建 `bin/bshost` 与三件交付件（`codegencore.bs` import `semacore.bs` ⇒ bshost 闭包含它）：
  `bash tests/bor_gate.sh` ⇒ PASS 7/7；`bash tests/bshost_fixed_point.sh` ⇒ ok=5 fail=0。
  ★不许用「把 `tests/spec/cases/` 从 `sema_cross` 语料里排掉」来消账 ——
  那是把判据改成看不出来（§298 / §297）。

## D-13 `timeout` 只管直接子进程 ⇒ 挂死案把整道差分门带走（bug.md §413）

- 登记: 2026-11-23
- 严重度: P2
- 现状: **部分（2026-11-26）**：组级杀已实现 —— `tests/lib/cross_timeouts.sh` 的
  `cross_pg_timeout()` 用 `setsid` 起独立进程组、超时后对整组 TERM→KILL、退出码归一成
  124；三道差分门（`bshost_cross` / `codegen_cross` / `compile_pipe_cross`）的所有
  `timeout` 调用已换成它。**2026-12-14 进展**：`tests/run.sh` 的单案执行也换成它（此前仍用裸
  `timeout`；实测见到 `bshost tests/cases/redis_tls.bs` 的孙进程被 PID 1 收养后继续存活）。
  同轮修 helper 两处：① 正常退出后对同组残留做 TERM→KILL 收尸（超时路径之外也会留孤儿）；
  ② 进程已退出时不再空等 50×20ms（快路径实测 1.3 秒 → **0.01 秒**）。
  合成挂死 `cross_pg_timeout 2 sh -c 'sleep 31 & wait'` 实测 **rc=124 / 3 秒 / 无残留**；
  `redis_tls`、`sse_tls` 与 `CROSS_SHARD=0/500 bshost_cross` 复跑 PASS（18.2 秒）。
  以下旧读数留档，整门 254 案尚未复跑，故本条**未消**：`bshost_cross` 运行段跑到 `tests/cases/memory_store.bs`（150/254）
  **20 分钟无推进**：`CASE_TIMEOUT=240`（单侧）× 2 = 480s 上限早已超过，
  而 `ps` 里 `bshost` 进程在**反复更换**（说明它在循环编译）⇒ **天花板杀不动这条链**。
  `bshost --run` 会 fork 出编译/运行**孙进程**（`.temp/bscc_run_*.exe` 实测在跑），
  `timeout` 只杀直接子进程 ⇒ 孙进程继续跑。
  ★**同轮改动的连带**：§409 把 HEAPGUARD 探针从「命中即 AV」改成「计数 + 跑完」，
  **越界写不再让进程死** ⇒ 原本会崩的案现在可能**活着跑进死循环**。
  ⇒ ① 降低了「崩」这种显式失败，同时提高了「挂」这种隐性失败的概率。
- 消账: 判据 = `bshost_cross` 运行段**跑完 254 案**且每条超时案都**真的停下来**
  （读「该案耗时 ≤ 预算」而不是「常量写的是多少」）；复核命令
  `bash tests/bshost_cross.sh`（完整跑需 `--full`，见 `tests/all_gates.sh --full`）。
  修法方向：**进程组级杀**（`setsid` + 杀组，或 Windows `taskkill /T`），
  或让被测案自己在预算内退出。★**不许**用「把 `CASE_TIMEOUT` 调大」交差（§298）——
  那只会让挂死更晚被看见；也**不许**把 `memory_store` 从语料里排掉（§297）。


## D-14 `bs_agent.bs` 的 CKB 索引容量与真实仓库规模不匹配 —— **已消 2026-11-26**

- 登记: 2026-11-22
- 严重度: P3
  （原 P2，2026-11-26 已消后降级；理由另起一行，字段本身只留级别）
- 现状: **已消（2026-11-26）**。`bs_agent.bs` 现用 `ckb_index_new(65536)`；判线落在
  `tests/cases/ckb_index.bs` 的 `t7.repo_units`（现读 **15699** 单元）与
  `t7.repo_gt4096`，金标 `tests/expected/ckb_index.out` 同步。`bash tests/run.sh ckb_index`
  与 `bash tests/run.sh ckb_tools` 均 **PASS=1 FAIL=0**。以下为旧读数，留档：
  `L6-app/agent/bs_agent.bs:219` 建索引时 `ckb_index_new(4096)`，而宿主扫的是
  全仓（`AG_CKB_SCAN`）。真实仓库约 1.5 万单元 ⇒ `count >= cap` 后**静默停在 4096**
  （bug.md §392 实测：全仓 31723 单元，真实树 15183）。扫描序靠前的是 `L1-base`…，
  于是模型查 L5/L6 的 API 会落空 —— **不是报错，是查不到**。
- 消账: 已完成：把 `cap` 改成按真实规模给（`ckb_index_new(65536)`），然后
  ① `bash tests/run.sh ckb_index` / `bash tests/run.sh ckb_tools` 复跑（2026-11-26 双 PASS）；
  ② 在 `ckb_index` 金标里加了 `t7.repo_units`（实测 15699）与 `t7.repo_gt4096` 判线，
  容量回退到 4096 时读数和断言一起红。


## D-15 本机跑不了 `subtitle_aref_gate`：外部独立裁判依赖 `pysrt` / `webvtt-py`，而本机 **pip 出网超时** —— **已消 2026-11-26**

- 登记: 2026-11-23
- 严重度: P3
- 现状: **已消（2026-11-26）**。判据与金标一字未改：门改为优先选**装了 pysrt/webvtt-py 的系统
  python**（`SUB_REF_PY` 仍可覆盖），`tests/tools/ref_subtitle.py` 用 `sys.executable`
  当裁判而不是写死的 `/tmp/vv/bin/python3`。`bash tests/subtitle_aref_gate.sh` 实跑
  **PASS / RESULT: PASS**（15 夹具逐行对表）；当时门禁集 **33 道**（2026-12-14 已是 41 道），这一道不再默认红。
- 消账: 已完成：`bash tests/subtitle_aref_gate.sh` 绿即销；复核命令同上，可用
  `SUB_REF_PY=/usr/bin/python3` 显式指定裁判。★全程没有改判据、没有删金标 ——
  那正是「恒红的门等于没有门」的反面（把门改到不再检查），此条与 §107 同族。
- 历史读数（留档）：2026-11-23 合并收口时 all_gates 32 道里**唯一**的红门就是它
  （**31 PASS + 1 FAIL**）。它判的是 `.srt` / `.vtt` / ASS 归一化与字幕块解析，
  金标 `tests/expected/subtitle_aref.out` 共 7 行、由第三方库复核。
- 成因（**不是实现问题**）：旧门内 `ref_subtitle.py` 用 `PY = $SUB_REF_PY`（默认
  `/tmp/vv/bin/python3`）起子进程做复核，需要 `pysrt` 与 `webvtt`。当时本机装不上：
  用仓库自带解释器建 venv 后 `pip install pysrt webvtt-py` **10 分钟超时无果**
  （出网不可用）⇒ 子进程 `ModuleNotFoundError: No module named 'pysrt'`，
  该异常被门 `2>&1` 并入实际输出 ⇒ `RESULT: FAIL`。系统 python 后来已装齐两包，
  但写死的 venv 路径让「裁判在别的解释器里装好了」也照样 FileNotFoundError。
- 负面对照（说明判据本身没坏）：同一份金标 7 行 `OK` 全在，
  `srt.ok n=2` / `srt.overlap-split n=3` / `srt.strip-cue n=3` 三条主口径逐条比对通过；
  红的只是**外部复核那一段**。

## D-16 GUI 外观「阴影/层次」一格：已用主题级投影消账（历史标题保留）

- 登记: 2026-11-23
- 严重度: P3
- 现状: **已消**（当前口径：主题级一格 + 唯一绘制腿 + 像素金标）
- 消账: 走的是第二条路但不碰 `GuiStyle` —— 阴影作为 `GuiTheme.shadow`（主题文档顶层
  整数 0..8，占 `GuiTheme` 原来的 `reserved` 空格），`gui_face_paint` 一处画两圈错位
  圆角矩形；`GuiStyle` 44 字节、帧 `s` 词表、现存三篇主题与像素金标一字未动。
  `webadmin.json` 当时用 `shadow:3` 落现代 Web 后台的卡片抬升感（2026-12-08 按用户
  「暂时不要控件阴影」归 0；能力仍在，改回一个数即可）；`gui_theme_shadow`
  门禁用盒外一点的实测 RGB 证伪（有档必暗、无档必纯白），不是目视判定
- 现状：§416 把外观基线切到 `resource/themes/modern.json`（8/10/14 三档圆角、
  浅边 `#E4E8EE`、accent `#2E6BFF`），页面底色也从字面量收回主题基线 bg；
  ** hover/disabled 不算缺口**（`gui_state_tint` 一条统一规则覆盖）。
  当时剩下的一格是「卡片浮起」的投影：`GuiStyle` 44 字节视图里**没有**阴影字段；
  现改由 `GuiTheme.shadow` 承载，样式视图仍无阴影格（这是刻意选择，不是遗漏）。
- 当时为什么没立刻做（历史理由，三件事现已逐条回答）：阴影要同时回答三件事 —— ① 结构格（扩视图 = 每件交付件重建 +
  §117 的 `bor_gate` 对表）；② 绘制口径（一份几何多处上色，还是每控件一份？
  后者正是「一条规则写三处」）；③ 裁判（出图目视不算读数，得有金标）。
  三件都没答就动手，大概率产出「看起来有阴影、读数上无法证伪」的一格。
- 负面对照：图标矢量腿（`gui_icon_svg_geom` + `gui_svg_paint`）与字形符号
  （`GUI_SYM_*` 经 `hub_font_draw_cp`）已经把「少自绘」铺好路 ——
  阴影应当**复用同一条**「样式给参数、绘制腿只画一次」的纪律，而不是新开自绘。

## D-17 `gui_selfplay_gate` 缺**注入式对照臂**：四样替代不等于「证明断言会红」（已消 2026-12-14）

- 登记: 2026-11-24
- 严重度: P3
- 现状: 已消（2026-12-14 复核）：§423 负档开关 + 门内对照臂；§424 接进 gatebite 登记表。
- 消账: ①（**已落**，§423）`--expect-fail N` 分离式参数 + `SP_EXPECT_FAIL`；
  `sp_check` 命中第 N 项只翻期望（不碰状态机），门跑第二遍 `--expect-fail 43`
  断言 rc==1 且 `selfplay 43 ok=0`（实测 rc=1、ok=0 ×1）；②（**已落**，§424）
  门加 env 旋钮 `GUI_SP_EXPECT_FAIL`（默认不设 ⇒ 正常臂命令逐字节不变），
  gatebite 新增 `gui-selfplay-negfail` 一条：设 43 ⇒ 自交互 ok_count 43→42、
  退出码 0→1 ⇒ 金标对表不符 ⇒ 聚合器必须读成 FAIL；三档实测
  基线 PASS / 注入 FAIL / 还原 PASS 全落位。
  ★不要走另一条路：把断言删到只剩恒真式来「求稳」——那是把门改到不再检查。
- 历史记录（消账前）：§417 的门 `gui_selfplay_gate` 判的是真窗口 selfplay 的 37 项断言 + 画败计数 + 像素墨迹。
  它能证明「现在全绿」，**不能证明「断言坏了自己会红」** —— 恒真防护靠四样替代：
  退出码 == fail 计数、四个独立计数器非零、六处墨迹下界 60、金标逐行。
  这四样都是**读数层**的，不覆盖「某条 sp_check 的条件被写死成 true」。
- 为什么不当场做掉：负档开关要动 demo 的状态机（37 项按 phase 递进，
  中途强制失败会让后续 phase 的读数一起变形），代价高于本轮收益；
  且 gatebite 已有成熟的「注入—落档—还原」机制，重复造一套不如接进去。
- ★与 D-15 同族的诚实边界：本门在**本机是绿的**，缺的是「量具的量具」那一格；
  这与 §332/§334 把「天花板」「gatebite 登记表」立成正式欠账是同一种处理。

## D-18 帧解析把「括号未闭合」回成 `-204`（形状不符），把语法错误指到语义层

- 登记: 2026-11-25
- 严重度: P3
- 现状: 已消（2026-12-07）。括号错配 / 多余闭括号由结构预检当场拒；
  缺冒号 / 缺逗号 / 尾逗号 / 尾随垃圾由解析器判死。帧层统一回 `-221` 且带
  **字节位置**（`json_error_offset` → `gui_frame_err_offset`，`bsclient` 印
  `off=N`；坏页实测 `rc=-221 off=936`）。截断文档按分层语义交回半棵模型
  （缺 `tree` → `-211`），这是明写的取舍，不是漏判。
- 现象: 第八页帧文本方括号 12 开 11 闭（body 的 kids 数组未闭合），
  `gui_frame_parse` 回 `-204`（头注：形状不符）。于是排查方向先去查各节点的
  `v`/`k`/`s` 键型 —— 全都没问题；真正原因是**整份 JSON 根本不合法**。
  头注另列 `-221 PARSE`，但实测括号不平衡并不走它。
- 消账: IR 解析在「结构收束失败」（引号/括号/逗号错位、EOF 落在 token 中）时
  统一回 `-221`，`-204` 只留给「语法合法但键型/形状不符」；并让负码带一行
  **字节位置**（`off=N`）——现在只知道「这帧不行」，不知道「从哪开始不行」。
  ★同族校验：`tests/cases/gui_frame_tree.bs` 已有 8 个坏帧用例，先看它们
  是否覆盖了「括号不平衡」这一格；没有就先补用例再改码。

## D-19 「文本件最小可绘高」是个没人守的魔数：阈值随主题参数走（34/40/44 三易）

- 登记: 2026-11-25
- 严重度: P3
- 现状: 基本落地（§422：双格计数 + 第 43 项断言 tall==0 + sp_thresh 阈值读数；
  剩「事前公式预检」已否定不做——见下「现象」补记）
- 现象: 文本件盒高 < `pad_v×2 + line_px` 时**静默无字**——`gui_text_layout` 排不
  出行就返回零行，不报错。§417② 是基线样式常量 34；§418 换主题后阈值走；
  §421 合并带入 webadmin.json（font 16 / line 24 / button pad [18,10]）后阈值
  变成 **44**，而三个按钮仍是 basis 40 ⇒ 排版零行。读数特征：sp_ink 数到的
  「盒内异色像素」恰是圆角外露底色量级（48），不是字。
  §422 补记：**事前公式预检**试过并否定——按「盒高 < pad_t+pad_b+line_px
  即违例」在装配层遍历全树告警，实测误报 21 处：各件型可绘区算法不同
  （label/progress/collapse 各有自己的取法），且全树遍历会读到**非当前页的
  残留盒**（那些盒本就不该有字）。结论：只有排版自己知道 full>0 而
  line_count==0，量具必须做在 gui_text_layout 里面（§422 的双格计数）。
- 消账: ①（**已否**，§422）装配层事前公式告警误报 21 处（件型可绘区算法各异 +
  全树遍历读到非当前页残留盒），不做；②（**已落**，§422）`gui_text_layout` 加双格
  计数 `G_TEXT_ZERO_ROWS_TALL/SHORT`（tall=`box_h>=line_px` 却零行=纯排版层矛盾；
  short=容器太矮/滚出窗行），`gui_app` 转发、selfplay 第 43 项断言 tall==0
  （实测 tall=0 short=112）；③（**已落**，§422 同日）demo 加 `sp_thresh(id)` 读数：印出当前主题解出的
  `need=pad_t+pad_b+line_px` 三分量与实测 `box_h`。实测（webadmin）按钮
  box_h=48 need=44 余量 4；单行 box_h=38 need=40 —— **38<40 却墨迹 1582**，
  这条读数同时是「事前公式预检必误报」的活证据（input_line 可绘区不是整盒减
  双 pad）。读数只读不判（件型算法差异决定它不能当判据），留在 selfplay stderr。

## D-20 bscc 在 libtcc 编译失败后 segfault：真实错误被崩溃掩盖

- 登记: 2026-11-25
- 严重度: P2
- 现状: **已消（2026-12-20，本机 Windows 实测复现并修）**：
  - 复现：本机 MSYS/MinGW gcc 13.1 构建 `bin/bscc.exe`，`tests/compiler_robustness.sh` 第 7 条（必然被 tcc 拒绝的坏档）修复前 **rc=139** —— Linux 上不崩、Windows 必崩，坐实了此前「Windows 触发路径未复验」的挂账。
  - 定位：最小探针 + gdb 回溯定死在 `tcc/libtcc.dll` 内：`tcc_error → _setjmpex → RtlRaiseStatus`；即**libtcc 0.9.27 自己在编译报错路径上崩溃**，`tcc_compile_string`（内存串）与 `tcc_add_file`（文件）两种模式同崩，静态归档 `tcc/libtcc/libtcc.a` 同样崩 ⇒ 与 bscc 怎么收尾无关，进程内任何写法都拦不住。
  - 为何不能 SEH 兜：MinGW GCC 13 不支持 `__try/__except`，无法在同一进程里捕住 DLL 内的异常 ⇒ 只能**子进程隔离**。
  - 修法：`bootcompiler/compiler.c` 新增 `compile_via_tcc_child()` + 隐藏档 `--tcc-child-c <c文件> <out>`；Windows 下 `compile_c_to_exe` 一律改走子进程，父进程只读退出码 —— 崩溃码（≥128 或高位）额外印「libtcc 在编译失败路径上崩溃（已知缺陷 D-20）；上面 tcc 的原文才是真错误」，普通非零则印「libtcc 编译失败」。顺带把临时 C 从 `%TEMP%` 挪到**输出文件所在目录**（`create_temp_at()`），绕开本机杀软对**原生进程**写 `%TEMP%` 的 EACCES=13（§320）。
  - 读数：坏档 `--run` 现在 **rc=1**、stderr 有 `<string>:8: error: identifier expected` 与崩溃码 `3221225477` 说明；好档 `-o`/`--run` 正常；`bash tests/compiler_robustness.sh` ⇒ **PASS=7 FAIL=0 SKIP=1**（含 TEMP 绕行 `.temp/rob.XXXXXX` + `cygpath -w`）。反向注入证判线承重：把隔离关掉重跑同一坏档，当场 **rc=139**。
  - 2026-12-10 的 Linux 半消保留：`compile_with_tcc` 失败路径「印 tcc 错误 + `tcc_delete` + 返回 -1」仍在，Linux 上七个探针 rc=1、无 139。
- 现象: `tcc_compile_string` 返回负值后 bscc 不是干净报错而是 SIGSEGV（rc=139）。
  四个探针一致：v1（全局名撞 Windows 宏）、v3、p_g、p_i。后果：tcc 那行真错误
  （如 `<string>:151: error: identifier expected`）一闪而过，使用者先看到的是
  「编译器崩了」—— 排查方向直接被带偏。
- 消账: `compile_with_tcc` 失败路径改成「印出 tcc 错误 + `tcc_delete` + 返回 -1」，
  并保证 main 的错误收尾不碰已失效资源；补一条回归用例：用必然被 tcc 拒绝的
  输入（如全局名撞 Windows 宏）驱动 bscc，断言 **rc != 139 且 stderr 含 tcc 原文**。
  ★不要顺手把 tcc 错误改写成友好提示 —— 原文要留住，要改的只是「别崩」。
  ★2026-12-20 补记：进程内收尾在 Windows 上**不够**（libtcc 报错即崩），故实际落地的
  消账是**子进程隔离**；回归第 7 条现判「rc 不是信号/0，且输出含 error」，并在
  Windows 上要求父进程印出崩溃码说明。原文保留义务不变。

## D-21 BS 顶层名会撞 Windows 头的宏/typedef，症状离真因很远（已消 2026-12-10）

- 登记: 2026-11-25
- 严重度: P3
- 现状: 已消（2026-12-10）：判据接进 `tests/name_uniq.sh` 第二腿 —— 从 `tcc/include/winapi/*.h` 收宏与 typedef（跨行 typedef 按花括号深度收，struct tag 与成员名不算），扫生产源（core + L1..L6）顶层 `fn`/`let`/`const` 名。实测 `macros=10508 typedefs=1993 bs_top_names=9315 collisions=0`；负对照 `ABC` / `DM_OUT_DEFAULT` 均能抽出（抽不出即判「量具坏了」）；注入 `let ABC` 后当场 `collisions=1` / `RESULT: FAIL`，删除后恢复 PASS。
- 现象: `windef.h`/`wingdi.h` 把 `DM_OUT_BUFFER` / `DM_OUT_DEFAULT` 定义成宏，
  另有 GDI 的 `typedef struct _ABC {...} ABC;`。BS 顶层同名会分别得到
  「宏替换后形状全变」与「redefinition」两种报错；而 `--emit-c` 出的文本在 gcc
  下完全合法 —— 肉眼比对 C 代码永远看不出症结。
- 消账: 给名字量具加一条腿（扩 `tests/name_uniq.sh` 或新闸）：把 winapi 头导出的
  宏/typedef 收成一张表，扫 `.bs` 顶层 `fn`/`let`/`const` 名，撞名即**指名**报出，
  而不是等 tcc 在别的行报错。★口径写清「Windows 后端特有」，别写成全平台避让。

## D-22 `tests/tools/inject_*.py` 写盘无 `newline=''`：Windows 下换行被翻双倍（已消 2026-12-10）

- 登记: 2026-11-27
- 严重度: P3
- 现状: 已消（2026-12-10）：`tests/tools/inject_*.py` 里全部 68 处写模式 `open(...)` 补上 `newline=''`（29 个文件，每个文件首个写盘点留一行 §421 注释）；`python3 -m py_compile tests/tools/inject_*.py` 全过；`bash tests/inject_base_sync.sh` ⇒ `pairs=150 diff=0`；`python3 tests/tools/inject_gap_todo.py` ⇒ 55/55 注入落位、还原后基线绿。
- 现象: `open(p,'w')` 默认 newline=None ⇒ Windows 文本模式把 body 里的 `
`
  写成 `

`。同族已真炸两处并修复：`ref_subtitle.py` 夹具写入与 stdout
  （bug.md §421）。inject_* 写的是注入用 .bs 源码，一旦某门开始做行尾敏感对照
  就会假红或悄悄改变被注入文本。
- 消账: 与 §421 的两处同样加 `newline=''`（写）/`reconfigure(newline='
')`（stdout）；
  顺手在 inject_* 的写盘点留一行注释指向 §421，防第四处再犯。

## D-23 本机裸名 `bash` = WSL 转发器：人工/分离复跑的门禁读数不作数

- 登记: 2026-11-27
- 严重度: P3
- 现状: 未消（§402 的工具侧已防住 subprocess，人工侧无防线）
- 现象: PowerShell/cmd 的 PATH 里 `bash` 解析到 `C:\Windows\System32ash.exe`
  （WSL 转发器）⇒ env 只剩 14 个变量、PATH 成 `/mnt/...`，凡经它的门禁必红
  （bscc_ident / agent_llm_wired_stdio / inject_base_sync 三道基线一起假红，
  读起来像「树被注入污染」，实际是没进树）。`inject_gate_bite.py` §402 已用
  「从 Windows 形态 PATH 找 bash.exe 并排除 WSL」绕开，但那只是工具内部。
- 消账: ①CI/说明里写明「本机跑门一律经 tests/all_gates.sh（它自己兜 TEMP/PATH）」；
  ②给 Start-Process/计划任务类调用一个统一入口脚本（export TEMP/TMP + 绝对路径
  Git Bash），别再让调用方各自拼环境；③gatebite 这类长门若要分离跑，用
  `nohup ... &`（继承当次 Git Bash 环境），不用 PowerShell 起进程。

## D-24 `font_render` 金标在 HEAD 上红：3 格 AA 覆盖率不符（P=49 F=3）（已消 2026-12-10）

- 登记: 2026-12-10
- 严重度: P3
- 现状: 已消（2026-12-10）。根因是**二次抗锯齿**：`G_GFX_AA` 自 2026-12-10 起默认 1，而字体光栅化本来就以 aa× 超采样分辨率画掩膜、再 box 降采样，掩膜必须是**二值覆盖**（`hub_font_render.bs` 头注原话）。修法：`hub_font_render_bake` 在 `gfx_fill_path` 前后 `gfx_set_aa(0)` / 恢复旧值。实测 `bash tests/run.sh font_render` ⇒ **PASS=1 FAIL=0**（修前 `P=49 F=3`，三格 67/40/223 vs 期望 112/64/191）；同一修复让 `font_bake` / `av_sync` / `gui_render_headless` / `gui_render_theme` 回到单次 AA，四份金标按 `bin/bscc --run --quiet` 实测重 bless，`bash tests/run.sh font` **9/9**、`av_sync` **1/1**、`gui_` **18/18**。
- 消账: 已完成：`bash tests/run.sh font_render` ⇒ PASS=1 FAIL=0；连带金标复核 `bash tests/run.sh font` / `av_sync` / `gui_`。
- 历史读数（留档）：在 HEAD 的独立 worktree 里复跑同一案，读数与工作区相同 ⇒ 不是本地改动引入；几何注释推的 7/16、4/16、12/16 仍然成立，是 AA 覆盖率对不上。

## D-25 agent 的 LLM 通道 `transport_https` 绕过 `hub_tls_con`，TLS 1.3 默认不覆盖它（已消 2026-12-12）

- 登记: 2026-12-11
- 严重度: P3
- 现状: 已消（2026-12-12）：`transport_https` 在**显式** `BS_TLS13` 时改用 `hub_tls_adopt` / `hub_tls_send_all` / `hub_tls_read`；`BS_TLS13=1 bash tests/agent_https_roundtrip.sh` **16/16 路径全绿**（默认档同样全绿，`run.sh tls` 27/27、`agent` 24/24）。最后一格 s12 的真因是「流断开」被当成优雅收尾：读失败要按 1.2 的 EOF 同处置走 `llm_wire_read_break`，而 alert 才是普通 break。以下为历史记录：`L6-app/agent/llm/transport_https.bs` 自己 import `tls_handshake.bs` / `tls_record.bs` 并维护 `hub_hs_*` 会话（22 处调用），而 `hub_tls_con` 才是本会话升到 TLS 1.3 默认的那条统一通道。后果：`BS_TLS13` 的默认 auto 只覆盖 `net_pipe` 等 `hub_tls_con` 用户，**智能体的主 LLM 通道仍是 TLS 1.2**。
- 消账: 把 `LlmHttpsConn` 的 hs/ring 迁到 `hub_tls_adopt` / `hub_tls_send_all` / `hub_tls_read`（或给 `transport_https` 加同形状的版本分派），然后 `bash tests/agent_https_roundtrip.sh` 默认档全绿、且 `BS_TLS13=1 bash tests/agent_https_roundtrip.sh` 也全绿；失败分档从 `hub_hs_why` 映射到 `hub_tls_err` / `hub_tls13_last_err`，不许丢掉「超时/断开」与「记录层坏了」的区分。
- 2026-12-11 首次尝试（已撤回）：加 `t13` 分支后默认档仍绿，但 `BS_TLS13=1` 跑同一门禁时 s1–s4 等大面积 `-162`（握手失败，证书链/验签未过）。没有当场定位，按「不带半成品安全路径」撤回。★2026-12-11 同日查到根因：ClientHello 报了 1301/1302/1303 而客户端只会 1301，Python 的 TLS 栈按自己的偏好选了 1302 ⇒ 当场拒。现在 CH 只报 1301（tls13_clienthello），用 Python ssl 写的同形 mock 已能互通（`pos ok n=21`）。重开迁移时先跑 `BS_TLS13=1 bash tests/agent_https_roundtrip.sh`。
  ★同日第二次尝试（迁移后、mock 放开 1.3）：16 条里 12 条一致，剩 4 条差异要逐条调 ——
  `s8` 大响应正文不符（`got_equals=0`，读环跨记录丢字节的嫌疑）、`s4` 链失败的原因文本没带上
  （1.2 有 `chain_said=1`，1.3 只有通用握手错误）、`s12` 错误分档 `-53 vs -54`、
  `s14` 握手截断的 `hs_break` 标志没置。迁移已再次撤回，默认路径全绿。
  ★2026-12-12 第三次尝试（有进展）：修掉 `hub_tls13_send_all` 的分片上限（16384→16383，
  记录明文还要放 1 字节 inner type）后 **15/16 一致**；s4/s14 靠失败原因分档补齐；
  只剩 `s12`：`err=-54 headless=0 record_blamed=0` vs 期望 `-53 headless=1`，
  且该 -54 **不带「记录层」字样** ⇒ 不是读环那条分支，需从 llm_wire/发送侧再查。

## D-26 net_pipe 的 ws 行把 16 字节 fd 持有者当 `HubWsConn` 用（越界读）（已消 2026-12-14）

- 登记: 2026-12-14
- 严重度: P3
- 现状: 已消（2026-12-14）：ws 行的 connect 改用客户端 `hub_ws_connect`（TCP + Upgrade 一次完成），
  handshake 改为校验，send/recv 接 `hub_ws_send_binary` / `hub_ws_recv`。同轮修了帧层三处：
  `hub_ws_recv` 返回**载荷长度**（原返回 opcode）、遵守 `out_cap`、用 `net_recv_all` 读满整帧；
  `hub_ws_send_frame` 的扩展长度改**大端**（200 原被对端读成 51200）、补 64 位长度档、部分写判失败。
  门禁 `net_ws_pipe`（`tests/tools/ws_echo_server.py` 本地回显 + 126 扩展长度档）**PASS=1 FAIL=0**。
  以下为历史记录：`net_ws_connect_impl` 只 `ptr_alloc(16)` 并把 sockfd 写在 @0，而
  `net_ws_handshake_impl` 调的是**服务端** `hub_wsserver_handshake`，它按 `HubWsConn`
  读 `sock @32` / `state @40` / `buf @48` … ⇒ 对 16 字节块越界读；语义上也是拿服务端
  握手去等一个客户端根本不会收到的 HTTP 请求。`send` / `recv` 在 `NetProtocolOps`
  表里是 0（不可用）。
- 消账: 已完成：`bash tests/run.sh net_ws_pipe` 绿即销；复核 `bin/bshost tests/cases/net_ws_realtime.bs --run`
  在本地回显服务下输出 `1 1 <n> 1`。

## D-27 LLM 接口落后于已实测的模型能力：图像/视频输入、流式、JSON 模式、reasoning

- 登记: 2026-12-14
- 严重度: P1
- 现状: LongCat-2.5（官方文档 + 本机实测）支持：**图像输入**（base64 或公网 URL；PNG/JPG/WebP/GIF，≤10MB/张、≤100 张）、**视频输入**（仅公网 URL，≤100MB/个、≤10 个、<3600 秒）、**SSE 流式**、`response_format`、1M 上下文 / 256K 输出、工具调用；`reasoning_content` 会返回且计入 token。bshubit 的 `LlmRequest` / `LlmResponse` 只有文本与 tool_calls：消息内容是纯文本、`stream` 恒 0、请求不设 `response_format`、`reasoning_content` 被丢弃。实测：本地生成的红色圆形 PNG 经 `image_url` data URL 传入，模型正确答「红色的圆形」；音频被端点明确拒绝（Unsupported audio）、base64 视频也不支持（视频只收 URL）⇒ 这两项不算缺口。图像输出不支持（`/v1/images/generations` 404，`modalities` 被忽略）。
- 消账: 分四步，各自可判：① 消息内容段支持 `image_url`（`MsgLog` / `LlmRequest` / wire / transport 四处 + 金标）；② 打开 `stream` 并实现 SSE 增量读环；③ 请求可选 `response_format`；④ 解析并记账 `reasoning_content`。判据：对着 LongCat-2.5 跑一条带图请求、一条 stream 请求、一条 `json_object` 请求，读数落 `tests/bench/last_live.txt` 或新金标。
- 2026-12-20 进度（读码复核）：① 与 ④ **代码已落**（`LlmRequest`/MsgLog RAW 用户行按原样嵌入多模态 `content` 数组、`image_url` 原样透传；`llm_provider.bs` 解析并记账 `reasoning_content`，`agent_llm_min` t4b/响应解析有判线，Windows 全量通过）；③ 请求仍不设 `response_format`、② `stream` 仍恒 false 且传输只接定长响应 ⇒ 本条**未消**（余 ②③ 两格，需配 live 端点或剧本 mock 金标）。
- 2026-12-20 第二轮（实测）：② 与 ③ **代码已落**。③ `LlmRequest` 新增 `fmt_raw`（RAW 对象文本，SIZE 80→88）与 `llm_request_set_response_format`，仅在调用方给了时才发 `'"response_format":{...}'`；② `stream` 不再恒 false（`llm_request_set_stream`），`llm_chat` 按 `req.stream` 分流到新的 `llm_resp_parse_sse`：逐 `data:` 帧解码，content 分片累加、tool_calls 按 `index` 归位（id/name 取首现、arguments 逐段拼接）、finish/usage 取末帧，**合成一条等价 chat.completion 后仍走同一个 `llm_resp_parse`**（读侧判决保持一处，不复制第二套语义）。门禁：`agent_llm_min` t7/t8（默认请求体逐字节不变 / `stream:true` / response_format 原样嵌入且不被再转义 / SSE 合成出 content+tool_calls+usage / 端点无视 stream 时回落定长解析）；联机 `tests/agent_http_roundtrip.sh` 新增 h9（mock 回 `text/event-stream`+chunked，读数 `h9 stream err=0 finish=1 content=[流式] tok=5`，门 9/9→10/10）。**边界（未做）**：EOF 型 SSE（无 Content-Length 且连接不断）仍会等满一次交换总时限才收手，故流式要求上游用 chunked 或发完即关；逐 token 推给界面需另立回调通道，本层没有，故不做半截。

## D-28 `bshost --run` 对没有 `main` 的程序回 CLI 用法（rc=2），而不是代码诊断

- 登记: 2026-12-14
- 严重度: P2
- 现状: 由「最简单代码生产」探针撞出：模型某一轮只吐了空行，`bshost <空文件> --check` rc=0，`--run` 却打印整段用法并 rc=2。根因是 codegen 的 JIT 包装 `int bs_jit_entry(void){ int __rc = main(0, 0); … }`（`L4-domain/compiler/codegencore.bs`）在没有 BS `main` 时把符号解析到宿主自己的 `main`，递归进 bshost 的 CLI 解析 ⇒ 用法 + 2。`bscc` 同输入给的是 `tcc: error: undefined symbol 'main'` rc=1（诚实）。对模型来说这是最坏的反馈形状：它看到的是「你命令行用错了」，而不是「你的程序没有入口」。
- 消账: 让「可执行程序必须有 main」在语言层成立（两侧 sema 同判 + 诊断带改法 + 交叉金标），或在 JIT 前显式判 main 存在并回专属诊断；判据 `bash tests/run.sh nomain`（新案：空程序与只有函数的程序都必须得到「缺少 fn main」而不是用法），并保持 `bscc` / `bshost` 诊断一致。
- 2026-12-20 复核（实测）：**已消**。空程序与只含函数的程序在 `bin/bshost --run` 下均回 `bshost: 缺少入口 fn main：--run/--jit 只能执行可执行程序；库文件请用 --check`、rc=1（不再递归进宿主 CLI 打印用法）；`bin/bscc --run` 给 `tcc: error: undefined symbol 'main'`、rc=1（诚实失败而非用法）。门禁 `bash tests/bshost_failmodes.sh` ⇒ `pass=10 fail=0 / RESULT: PASS`（其第 4 节「没有 main 的 --run」钉住该读数）。

## D-29 真实 agent 在简单任务上烧尽预算：无轮内上下文压缩、检索不收敛

- 登记: 2026-12-14
- 严重度: P1
- 现状: 用 LongCat-2.5 真端点跑 `bin/bsagent`（任务：写 `work.bs` 读 `data.txt` 并打印字节数，`compile` 通过）：
  - 65k 预算（有 CKB）：11 轮 / 20 工具 / **0 写 / 0 编译**，烧尽；
  - 65k（无 CKB）：12 轮 / 12 工具 / 0 写 / 0 编译，烧尽；
  - 65k（有 CKB + 明确「别读仓库、先写再编译」）：11 轮 / 16 工具 / 0 写，烧尽；
  - 200k（有 CKB）：17 轮 / 29 工具 / 1 写 / 1 编译，仍烧尽。
  共同形状：模型把大量轮次花在 `api_lookup` / `bash` / `read` 上（单次工具输出上限 4096 字节、日志正文 6000 字节压缩），而每轮都重发整段历史 ⇒ 累计 token 随轮数超线性增长；现有「无进展」提醒把成功的检索也算作进展，因此从不催收敛。
  另：`tests/cases/agent_bench_live.bs` **不挂 CKB**（没有 `ckb_default_set`），所以 live 基准里的 `api_lookup` 恒回「索引未装载」—— 基准测的是**没有检索腿**的 agent，这一格要与下面的 ① 一起修。
- 消账: 两条独立可判的改法（各自要门禁）：① **轮内上下文压缩**（保留最近 N 条工具结果全文，更早的压成一行摘要），判据 = 同一任务在 65k 内完成且不丢关键证据；② **检索收敛策略**（连续 N 次检索而零写入时注入「立即落最小版本」提示，或把成功检索从「实质进展」里拆出来），判据 = live 任务 turns 下降且 write 提前。复核命令：`tests/bench.sh --live` 与 `tests/bench_live_owed.sh`。
- 2026-12-14 进展：① 的第一半已落 —— `orch_compact_log`（预算过半才触发、只压较早的 TOOL 行、保留最近 6 条全文、非 TOOL 行不动、幂等），门禁 `agent_compact` 通过，agent 族 **25 PASS / 0 FAIL / 1 SKIP**。65k live 复跑仍烧尽（**9 轮 / 21 工具 / 0 写 / 67,411 token**）⇒ 压缩是必要条件但不是充分条件，② 仍未做。
  ★2026-12-14 import 根提示后复测（1M）：**完成且行为正确**（12 轮 / 14 调用 / 2 写 / 1 编译，`status=0`，产物 `bytes=24`），实际 103,333 token ⇒ 正确策略下 128k 档足够；65k 只差一点。
  ★2026-12-14 收尾门 opt-in 复测（65k，`BS_ORCH_REQUIRE_RUN=1`）：9 轮 / 14 工具 / 0 写 / 0 编译 / 67,370 token 用尽 ⇒ 收尾门管不到「从未走到收尾」的轨迹，预算与探索效率才是主约束。
  ★同日又落：② 的收敛守卫（预算过半 + 零写入时只放行 write/edit/compile/plan）与「write 自建父目录 + 路径围栏逐层上退」；128k 预算下同一任务**完成**（15 轮 / 16 调用 / 2 写 / 1 编译，`status=0`）。⇒ 默认 64k 对这类模型偏小；产物行为正确性另见 D-30。

## D-30 「完成」只判编译，不判行为：agent 交付的 `work.bs` 编译通过但运行结果错

- 登记: 2026-12-14
- 严重度: P1
- 现状: 128k live 任务（写 `work.bs` 读 `data.txt` 打印字节数，`compile` 通过）agent 回 `status=0`、`plan_left=0`、编译成功，但产物**没有 import**、用的是 `hub_file_size`，在仓库根运行输出 `bytes=-1`（文件不在那里）；在工作区目录运行则因 import 根不是仓库而整份编译失败。也就是说 finish gate 只认「compile 过了」，不认「程序行为对」。
- 消账: 给 `compile` 工具加 `run` 阶段（或新 `run` 工具）并纳入收尾门：produce 类任务必须在**工作区**跑一次、断言输出；安全上按 RISK_EXEC + 审批。判据：同一 live 任务的产物在工作区 `--run` 输出 `bytes=24`，且 agent 的完成条件包含这一次运行。
- 2026-12-14 进展：**路线 1 已落**（新 `run` 工具 · `RISK_EXEC` + 审批 · `agent_run` 门禁 9 判线 · 工具数 14）；前置 **D-28 已修**（无 `main` 的 `--run` 现在回「缺少入口 fn main」而不是宿主 CLI 用法，`bshost_failmodes` 第 4 节钉住）。**路线 2 未做**：把 `ran_after_write` 加进收尾门会让所有只写+编译的既有 agent 用例变红，需先定策略（默认强制 / 计划申报 run 节点才强制 / 客户端开关）并批量更新金标。

## D-31 自修复实验：agent 在 200k 内找到失败断言却没有做出修复

- 登记: 2026-12-14
- 严重度: P1
- 现状: 在隔离 worktree 里把 `hub_text_eq` 改成「长度相同即回 true」，`tests/run.sh hub_text` 变红（案 111）。真实 agent（200k token / 40 轮 / 120 工具）跑到 26 轮、22 次工具（bash 23 条计数含子调用、read 2、plan 2、write 3）、**0 次编译、0 次改 `L1-base/hub_text.bs`**，token 用尽；它在 bash 回显里已经看到失败 diff（`1110`）。其中两次 write 被工作区围栏拒绝，成功那次写的是 `probe.bs`。收敛守卫在第一次成功写之后即永久解除，此后不再施压。
- 消账: ① 收敛守卫按「写后未编译」重新武装（`open_writes > 0` 且连续只读 N 次 ⇒ 拒绝只读、催 compile）；② 自修复策略显式化：先复现（跑门禁拿失败断言）→ 定位到函数 → `edit` → 复跑，而不是无限读源码；③ 判据：同一注入在 200k 内复绿、`tests/` 零改动、且 `git diff` 只落在被测实现文件上。
- 2026-12-14 A/B：守卫再武装后重跑同一注入（200k）：**22 轮 / 18 工具 / 1 次编译 / 仍 0 改被测文件**；守卫在零写入阶段反复拦 `read`/`bash`，模型只跑了一次 `--check`（该 bug 是逻辑错，编译当然过）就耗尽。⇒ 再武装没有改善修复产出；下一步不是拧守卫，而是修复策略（复现→定位→edit→复跑）与「诊断期该不该允许读取」的取舍。
- 2026-12-14 第三档 A/B：零写入不强制 ⇒ **23 轮 / 30 次工具（全 bash）/ 0 编译 / 0 改文件**。三档都没有产出修复；已恢复「预算过半即施压 + 写后再武装」的口径（agent 全族 26/0/1 复验），下一步收敛到**修复策略**而不是守卫参数。
- 2026-12-14 1M 档：**修复成功**（509,937 token / 34 轮 / 40 调用 / 1 次 `edit`）：先把 `return true` 改回内容比较，`run.sh hub_text` 复绿、`tests/` 零改动、worktree diff 干净（修后与 HEAD 同文）。⇒ 200k 的失败是**预算先耗尽**，不是不能修；下一步是降低完成所需的 token（压缩 / 收敛），而不是怀疑能力。
- 2026-12-14 第四档：修复阶段序进系统提示（复现→定位→最小 edit→复验）后重跑：**25 轮 / 18 工具 / 1 编译 / 仍 0 改文件**。⇒ 提示也不是杠杆；下一步要么把**精确失败点与最小函数直接交给模型**，要么在**计划节点层强制**，或换模型。

## D-32 大闭包下 BS 编译器把浮点字面量判成 F32（C 引导器判 F64）⇒ bs_agent 扫描红（已消 2026-12-16）

- 登记: 2026-12-16
- 严重度: P1
- 现状: `bin/bshost L6-app/agent/bs_agent.bs --check` 报 **66 条** F32/F64 不匹配（首条
  `json.bs:26 JSON_FVAL: F64 = 0.0`），而**同一文件单独** `--check` 干净、`bin/bscc` 对
  `bs_agent.bs` 也干净。两次运行逐字节相同、`BS_HEAPGUARD_GUARD=1` 下同读数且无越界命中
  ⇒ 不是内存破坏，是**整程序语义分析在超大闭包下把浮点字面量类型判错**
  （`sm_exprtype` 只在字面量末字符是 f/F 时回 F32，`0.0` 本应 F64）。
  `tests/scan.sh` 默认用 `bin/bshost`，因此扫描门在 `bs_agent.bs` 上**恒红**。
- 2026-12-16 二分：只含 `bs_agent` 的 13 条 import 的探针即可复现；两个半边各自干净；
  闭包 **160 文件干净、165 文件触发** ⇒ 是**规模阈值**，不是某个模块。
  已试并撤回：`SM_SYMCAP` 65536→262144、词素池初始容量 16384→4M、`SM_SCAP` 2048→65536
  （五者都无效，含 `SM_ANNCAP` 262144→1048576 与词素池初始 64MB）。
  哨兵排查（SC / SYM / BR / MV / FS / VT / VF / ANN / VIS 九张表，满即打印表名）：
  **一条 D32-FULL 都没有** ⇒ 不是这几张定长表满。下一步方向是兄弟链/节点字段被写坏
  （`nd_child` 走 ND_HD/ND_NS），或哈希/排序类算法的规模阈值；需要带符号的调试手段。
- 已消（2026-12-16）：根因是 `sm_exprtype` 用 `hub_strlen(ptr_add(TP, ND_O))` 量浮点字面量长度。
  `TP` 里的词素**首尾相接**，每个词素后写的 NUL 会被下一个词素覆盖 ⇒ `strlen` 只对池里
  最后一个词素成立。闭包越大，池尾末字符越可能撞上 `f/F`，于是早先的字面量被误判 F32。
  修法：改用节点自己的词素长度 `ND_X`（与 C 侧口径一致）。验证：最小探针 rc=0、
  `bin/bshost L6-app/agent/bs_agent.bs --check` rc=0；回归由 `tests/scan.sh`（它默认用
  bshost，本次正是它先红的）持续盯着。
- 消账: 定位触发条件（闭包规模阈值或某个模块组合）并修 `sm_exprtype` 的输入来源
  （`ND_O` 指向的词素 / 类型表）；判据 = `bin/bshost L6-app/agent/bs_agent.bs --check`
  干净，且 `sema_cross` 增加一档**整程序编译**（它现在只逐文件比）。

## D-33 LLM 交换没有总时限：持续滴流的响应可以无限挂起（已消 2026-12-17）

- 登记: 2026-12-17
- 严重度: P1
- 现状: notify 端到端实验两次挂起（30 分钟 / 60 分钟），**零进展帧、零审批帧、webhook 没收到内容、会话档一行没落**。已排除：单轮输出上限（加默认 16384 后仍挂）、审批策略（开了 `--allow-tool notify`）、工具调用（没有 assistant 行）。现有超时是 `SO_RCVTIMEO` 级别的**每次 recv**（https 读 300 秒），只要服务端隔一会儿滴一点，读环就永远不超时；预算的墙钟只在轮顶与工具调用处检查，管不到阻塞中的读。
- 已消（2026-12-17）：读环加**总截止**（`LLM_WIRE_TOTAL_MS` = 10 分钟；http / https 两条传输都接上，
  每圈用纯函数 `llm_wire_deadline_hit` 判定；`agent_llm_min` 判据 `under=0 at=0 over=1`）。
  慢滴流端到端判据已进门禁：`agent_llm_wired_stdio.sh` ⑦（`BS_LLM_TOTAL_MS=3000` + 每 0.2 秒一滴的 mock）实测 **3 秒收手**并报「总时限」，`RESULT: PASS`。
- 消账: 给一次 LLM 交换加**总截止**（请求开始记时间，读环每圈比较；超时回专属错误并带已收字节数），或编排层在 `orch_ask` 外套 watchdog。判据 = 一个慢滴流 mock（每秒 1 字节）在约定总时限后被判超时，而不是一直等；同时 notify 端到端实验能拿到确定性读数。

## D-34 门禁被上限杀掉时会留下注入未还原的脏树

- 登记: 2026-12-17
- 严重度: P2
- 现状: 全量 `all_gates` 里 `gatebite_gate` 撞 1500 秒上限被 timeout 杀掉（rc=124）；它正在做的 `sema-missing-negfixture` 注入**没有还原**，`tests/errors/mutability.bs` 被删。下一次跑 gatebite 时基线 `sema_cross` 直接假红（「基线不绿」），真因只有 `git status` 看得出来。gatebite 正常退出时有还原核验，**被信号杀掉这条路径没有**。
- 消账: 给 gatebite 的注入装信号处理（TERM/INT 时走 `finally` 还原），或 `all_gates` 对超时门用组级 TERM→KILL 并留宽限；再加一条「跑前跑后对注入目标做基线核对」。判据 = 人为 SIGTERM gatebite 后 `git status` 无残留、`sema_cross` 基线仍绿。
- 2026-12-20 进展（待 Linux 实跑收口）：两条都已落代码 —— ① `tests/tools/inject_gate_bite.py:main` 装 SIGTERM/SIGINT/SIGHUP 处理转 `SystemExit`，走 finally 逐条 undo（逐字节还原+核验）；② `tests/all_gates.sh` 在 `setsid` 可用时用 `tests/lib/cross_timeouts.sh:cross_pg_timeout` 组级杀，宽限 1→3 秒（给 finally 留还原时间）。本机 Windows Git Bash 无 `setsid`，退回 plain `timeout`；「人为 SIGTERM gatebite 后 `git status` 无残留」尚未在 Linux 实跑，故本条不销。

## D-35 生成 C 的形参名撞 Windows 头宏（`near`/`far`）⇒ Windows 构建 bsagent 失败（已消 2026-12-20）

- 登记: 2026-12-20
- 严重度: P3
- 现状: 已消（2026-12-20）。合并远程 17 提交后 `mingw32-make bootstrap` 在 `bin/bsagent` 失败：tcc 报 `<string>:136509: error: identifier expected`，bscc 随即以 0xC0000005 退出。根因：远程新入库的 `L4-domain/media/hub_mat4.bs:hub_m4_perspective` 形参叫 `near`/`far`，而 `tcc/include/winapi/windef.h:66-67` 把这两个词 `#define` 成空 ⇒ 生成的 `double near` 被预处理成 `double`。D-21 的 `name_uniq.sh` 第二判据只扫顶层名，抓不到形参；`tests/cases/scene3d.bs` 里的测试函数 `near` 同族，一并改 `near_f`。修法：形参改名 `nn`/`ff`、`hub_camera` 字段改 `znear`/`zfar`；`tests/name_uniq.sh` 第二判据扩到形参/局部 `let`/`const`/view 字段（宏分对象式/函数式，typedef 只取声明名，路径归一正斜杠，输出转 UTF-8），负对照加 `near`/`far`，注入实测 `collisions=2` / 还原 `0`。另补齐 `tests/deps_preflight.sh` Windows 分支与 Makefile 的 Git Bash 选型（短路径，见 D-23）。残留：仓内 `tcc/libtcc.dll` 0.9.27 在 `tcc_compile_string` 报错后于 DLL 内崩溃（非 bscc 代码路径），本轮以「门禁前置拦住非法 C 标识符」规避，未修 DLL。
- 消账: `bash tests/deps_preflight.sh` ⇒ `RESULT: PASS`；`mingw32-make bootstrap` 六件全出；`bash tests/name_uniq.sh` ⇒ `collisions=0` / `RESULT: PASS`；`powershell -File tests/run.ps1 scene3d` ⇒ `PASS=1 FAIL=0`。

## D-36 Windows 全量回归仍有 1 条外部依赖红，且平台门未进 CI

- 登记: 2026-12-20
- 严重度: P2
- 现状: Windows 原生全量 `powershell -File tests/run.ps1 -TempRedirect` 实测 **PASS=351 FAIL=1 SKIPPED=44（SCOPE=396 ✓）**；唯一红 `lz4_bzip2_roundtrip` 是本机 python3 缺 `lz4` 包（与 `subtitle_aref_gate` 缺 `pysrt/webvtt-py` 同族，外部依赖而非实现红）。另本机 TEMP 被安全软件拦：不带 `-TempRedirect` 时写 `/tmp`（映射 `%TEMP%`）的案假红（docx 提取/图片/agent 工具等）。2026-12-20 已补 `.github/workflows/ci.yml` 的 `windows-smoke` job（首次上 CI，`continue-on-error: true`，需出现一次 GitHub 全绿日志才转硬性）与 `make test-win`；`sema_cross`/`scan`/`compression_gates` 等重型门与 X11 两道未在本机 Windows 实跑。
- 消账: 在 Windows 装齐测试依赖（`python3 -m pip install lz4 pysrt webvtt-py`）后 `powershell -File tests/run.ps1 -TempRedirect` 收尾 `FAIL=0`；`windows-smoke` job 在 GitHub 上取到一次全绿日志后去掉 `continue-on-error`；X11 两道按平台显式 SKIP 而非留空。
- 2026-12-20 复核（实测）：本机依赖已装齐。`powershell -File tests/run.ps1 =lz4_bzip2_roundtrip` ⇒ `PASS=1 FAIL=0`；`powershell -File tests/run.ps1 subtitle` ⇒ `PASS=2 FAIL=0`。⇒ 「唯一红是缺 lz4 包」这半边**已消**；`windows-smoke` 转硬性仍需 GitHub 上一次全绿日志，余下半边继续挂账。
- 2026-12-20 续（X11 半边已落）：`tests/gui_x11_clip_gate.sh` / `gui_x11_key_gate.sh` 顶部加**平台边界**——非 Linux 且既无 `DISPLAY` 又无 `xvfb-run` 时印明原因 + `RESULT: SKIP` 并 exit 0，不再静默照跑（无 X 服务必然红在连接处，读起来像实现坏了）。本机实测：`uname=MINGW64_NT-10.0-19045` ⇒ 两道均 `RESULT: SKIP` rc=0；经聚合器 `bash tests/all_gates.sh --gate=gui_x11_clip_gate.sh --gate=gui_x11_key_gate.sh` 记成 SKIP 一档（「今天没看这一格」，不算绿也不算红），`2/2 道门禁失败`的口径即聚合器把 SKIP 计入 bad 的既有语义。Linux 侧行为一字未改（仍走 xvfb-run）。★残留：`windows-smoke` 转硬性仍需 GitHub 一次全绿日志。

## D-37 GUI 真窗口路径缺自动门禁（bsclient 实测仅人工）

- 登记: 2026-12-20
- 严重度: P2
- 现状: Linux 无头开发导致真窗口路径未被门禁覆盖；2026-12-20 在 Windows 真窗口手测 `bsclient` 一次抓出 5 个缺陷（`hub_spawn_io` Windows 管道缺失、空输入框隐形、`widget_hit_deep` 递归隐藏子树、`BS_ACCORDION_OPEN` 空串误开账户段、list_rows 行点击不消费）。均已修复并人工复验（见 CHANGELOG 2026-12-20 GUI 真窗口节）；已补回归案 `tests/cases/gui_bsclient_hit.bs`（6 判线：隐藏子树不入命中、`proc_env_get` 未设置回 NULL）；**真窗口点击自动门禁仍缺**（`gui_selfplay_gate` 覆盖 gui_demo_tabs 的脚本化自交互，不跑 bsclient 的真实鼠标/键盘与 agent 管道）；`gui_render_headless` 1622/1623 仍钉「无 placeholder 的空 input 不动现场」旧契约。
- 消账: 加一条真窗口自动门禁：启动 `bin/bsclient --window --agent <mock>`，用 `SendMessage(WM_LBUTTONDOWN/UP + WM_CHAR)` 点测六段折叠/输入/页签/会话行回填/发送，断言 stderr 关键日志与像素快照；并在 Linux Xvfb 下补一路 `bsclient`（`xvfb-run -a`）对照。判据脚本 `tests/gui_real_click_gate.sh`（新）进 `tests/all_gates.sh`。
- 2026-12-20 进展（**Windows 臂已落并实测 PASS；Linux/Xvfb 臂未落，本条不销**）：
  - 产品侧量具 `BS_GUI_BOXES`（env 门控、默认静默）：开启后逐帧 dump `box <node_id> x y w h`；
    两处输出补 `hub_fflush(hub_stderr())`——C 运行库 stderr 重定向到文件是块缓冲，
    进程存活时日志不落盘（探测期「结构盒全缺席」的真因）。逐帧触发用 `gui_app_presents()`
    计数变化（`gui_app_frames()` 实测恒 1，不可用）。
  - `tests/tools/gui_win_drive.py`（ctypes user32）+ `tests/gui_real_click_gate.sh`
    （已进 `all_gates.sh` GATES 数组与头部清单，上限 240 秒；道数 41→42）。
    六条断言：①结构盒 ct.in/ct.send + 六折叠头；②逆序点开六段出子件盒（chat 锚放宽为宽>0）；
    ③键入 `alice` 同盒 diffcrop>20；④建议「发送」出 `发送 prompt rc=`；⑤点会话行输入盒
    diffcrop>20；⑥`WM_CLOSE` 收口。内置对照臂（塞残值盒必须判红）。
  - 实测读数（本机 Windows）：`hwnd=16647136`、首份 dump **45 行**、
    `ct.in=330 516 646 96 ct.send=880 652 96 40`、初始 dump 无收起子件残留、
    六段折叠逐一出盒、对照臂判红、`alice diffcrop=193`、`发送 prompt rc=3`、
    会话行回填 `diffcrop=754`、`窗口退出 rc=0 帧=1 present=21 事件=28` ⇒ `RESULT: PASS`。
    回归 `bsclient_pages_gate` / `run.ps1 =gui_bsclient_hit` 均 PASS。
  - **仍欠**：Linux Xvfb(xdotool) 对照臂未实现（CI 未装 xdotool、本机无 DISPLAY，无法验证），
    非 Windows 上该门直接 FAIL 明说臂未落、不 SKIP；整图金标以「同盒前后裁剪 diffcrop」替代。

> AI生成
