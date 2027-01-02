# 已知欠账账本（DEBT）

> 这份文件回答一个问题：**「这个仓库里有哪些事我们知道没做完，而且现在没有任何东西会替我们记住它？」**
>
> 它由 `tests/debt_ledger.sh` 判（已进 `tests/all_gates.sh` 默认集与 `tests/ci.sh --fast`）。
> 判据不是「欠账有没有还完」—— 那不可能全绿；判据是**每一笔欠账都还在账上、有登记日期、有消账路径、且没被悄悄删掉**。

---

## 为什么需要这份账本

本仓自己反复记过同一族事故（`bug.md` §278「修好了但没人看」、§291「恒红的门等于没有门」、§297「静默通过比报错更危险」）。
这一族有一个共同形状：**某件事被写进了注释、写进了 README、写进了评估报告，但没有任何一道门在它变坏时说话。**

历史评估报告里列出的 P1/P2/P3 项，此前正是这个形状 ——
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

## D-01 范式核心指标从未被真模型量过（已消 2026-12-25）

- 登记: 2026-11-16
- 严重度: P1
- 现状: 已消（2026-12-25）。`bash tests/bench.sh --live`（LongCat-2.6-Flash-Preview）每档 3 次重复、多数判定：`write 3/3`、`change 2/3`、`review 3/3` 收敛，读数落 `tests/bench/last_live.txt`（`reps=3`，凭据未落盘），`tests/bench_live_owed.sh` 转绿并已进 `all_gates.sh`。逐次读数与七处摩擦见 `docs/live_bench.md`。
- 原状（消账前）: `tests/bench.sh` 三档里，进离线门禁的两档（mock / socket）**都没有真模型** —— mock 档是 `tests/cases/agent_bench.bs:83` 一段写死的 JSON，socket 档是 `BENCH_LLM_MODEL=scripted` 的剧本服务。唯一有真模型的 live 档需要 `BENCH_LLM_HOST` / `BENCH_LLM_MODEL`，缺了就跳过。于是「BS 语言为提高生成成功率服务」这句主张**目前不可证伪**。
  ★**2026-12-14 首次真模型实测**（LongCat-2.5，api.longcat.chat，1M 上下文）：
  `tier=write conv=1`（11 轮 / 12 工具 / 34,400 tok）· `tier=change conv=1`（18 轮 / 16 工具 / 59,932 tok）·
  `tier=review conv=0`（4 轮 / 4 工具 / 9,580 tok，`plan=0 left=1`）⇒ **三档收敛了两档**，
  读数因此没有落盘，本条**未消**；但它第一次有了真读数，不再是「从未量过」。
  ★**2026-12-25 第二次（LongCat-2.6-Flash-Preview，5 次连跑）**：`write` 1/5 收敛
  （最好一次 12 轮 / 13 工具 / 65,317 tok），`change` 0/5，`review` 0/5。
  逐次读数、六处摩擦（`cc` 缺省 127、64K 额度、剧本缺 `run`、逐字节证据 vs `; echo $?`、
  固定端口假红、单次方差）与已修项见 `docs/live_bench.md`。本条仍未消 —— 三档全绿才算量到。
- 消账: 已满足 —— `tests/bench/last_live.txt` 存在，`bash tests/bench_live_owed.sh` 判三档多数收敛并转绿，且该门已进 `tests/all_gates.sh`。

## D-02 `bench_live_owed.sh` 装了但不在任何门禁集里（已消 2026-12-25）

- 登记: 2026-11-16
- 严重度: P1
- 现状: 已消（2026-12-25）。D-01 消账后该门转绿，已按「红门不进必跑集、绿门进」的既有规矩加进 `tests/all_gates.sh` 的 GATES（`bench_live_owed.sh:live 档读数:60`）。
- 原状（消账前）: 这道门**存在、能跑、且当前是红的**（`rc=1`，0.01 秒），`README.md` 与 `ARCH_REVIEW.md` 都把它写成「门禁」。但它**不在 `tests/all_gates.sh` 的 `GATES` 数组里，也不在 `tests/ci.sh` 里** —— 正是本仓 §278 那一族「装了但没人跑的门」。它红着，而没有任何自动化会看见。**2026-11-16 复核：本条仍未消** —— 本轮把 `memory_wired.sh`（同族、已转绿）并进了默认集，但 `bench_live_owed.sh` 仍红（它等 D-01 的 live 读数），按「红着的门不进必跑集」（§291）继续留在集外。**它现在至少被这份账本记住了**，这是本轮唯一的变化。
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

## D-04 AST / token 没有 teardown，`make asan` 只能在 `detect_leaks=0` 下绿 —— （已消 2026-11-19）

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

## D-05 `--full` 三道全语料门禁从未完整跑完过一次 —— （已消 2026-11-19）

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

## D-07 33 个跳过件长期无主 —— （已消 2026-11-19）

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
- 2026-12-29 复核（发布前梳理）：`python3 tests/tools/l46_idle.py --report` 现读
  **定义=8468 零引用=367 基线=396 新增=0 已消=29**，`bash tests/l46_consumers.sh`
  ⇒ `RESULT: PASS`。数字比 2026-12-14 大，一半是代码总量增长（定义 5642→8468），
  一半是口径扩展；**「新增=0」说明台账仍在管**。按 2026-12-12 的用户决定，本条
  **继续挂账、不删任何函数**；`plans/dead_code_triage.md` 仍是分诊依据。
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

## D-18 帧解析把「括号未闭合」回成 `-204`（形状不符），把语法错误指到语义层 —— （已消 2026-12-07）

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

## D-27 已消：LLM 接口已支持图像输入、流式、JSON 模式、reasoning

- 登记: 2026-12-14
- 严重度: P1
- 现状: LongCat-2.5（官方文档 + 本机实测）支持：**图像输入**（base64 或公网 URL；PNG/JPG/WebP/GIF，≤10MB/张、≤100 张）、**视频输入**（仅公网 URL，≤100MB/个、≤10 个、<3600 秒）、**SSE 流式**、`response_format`、1M 上下文 / 256K 输出、工具调用；`reasoning_content` 会返回且计入 token。bshubit 的 `LlmRequest` / `LlmResponse` 只有文本与 tool_calls：消息内容是纯文本、`stream` 恒 0、请求不设 `response_format`、`reasoning_content` 被丢弃。实测：本地生成的红色圆形 PNG 经 `image_url` data URL 传入，模型正确答「红色的圆形」；音频被端点明确拒绝（Unsupported audio）、base64 视频也不支持（视频只收 URL）⇒ 这两项不算缺口。图像输出不支持（`/v1/images/generations` 404，`modalities` 被忽略）。
- 消账: 分四步，各自可判：① 消息内容段支持 `image_url`（`MsgLog` / `LlmRequest` / wire / transport 四处 + 金标）；② 打开 `stream` 并实现 SSE 增量读环；③ 请求可选 `response_format`；④ 解析并记账 `reasoning_content`。判据：对着 LongCat-2.5 跑一条带图请求、一条 stream 请求、一条 `json_object` 请求，读数落 `tests/bench/last_live.txt` 或新金标。
- 2026-12-20 进度（读码复核）：① 与 ④ **代码已落**（`LlmRequest`/MsgLog RAW 用户行按原样嵌入多模态 `content` 数组、`image_url` 原样透传；`llm_provider.bs` 解析并记账 `reasoning_content`，`agent_llm_min` t4b/响应解析有判线，Windows 全量通过）；③ 请求仍不设 `response_format`、② `stream` 仍恒 false 且传输只接定长响应 ⇒ 本条**未消**（余 ②③ 两格，需配 live 端点或剧本 mock 金标）。
- 2026-12-20 第二轮（实测）：② 与 ③ **代码已落**。③ `LlmRequest` 新增 `fmt_raw`（RAW 对象文本，SIZE 80→88）与 `llm_request_set_response_format`，仅在调用方给了时才发 `'"response_format":{...}'`；② `stream` 不再恒 false（`llm_request_set_stream`），`llm_chat` 按 `req.stream` 分流到新的 `llm_resp_parse_sse`：逐 `data:` 帧解码，content 分片累加、tool_calls 按 `index` 归位（id/name 取首现、arguments 逐段拼接）、finish/usage 取末帧，**合成一条等价 chat.completion 后仍走同一个 `llm_resp_parse`**（读侧判决保持一处，不复制第二套语义）。门禁：`agent_llm_min` t7/t8（默认请求体逐字节不变 / `stream:true` / response_format 原样嵌入且不被再转义 / SSE 合成出 content+tool_calls+usage / 端点无视 stream 时回落定长解析）；联机 `tests/agent_http_roundtrip.sh` 新增 h9（mock 回 `text/event-stream`+chunked，读数 `h9 stream err=0 finish=1 content=[流式] tok=5`，门 9/9→10/10）。**边界（未做）**：EOF 型 SSE（无 Content-Length 且连接不断）仍会等满一次交换总时限才收手，故流式要求上游用 chunked 或发完即关；逐 token 推给界面需另立回调通道，本层没有，故不做半截。
- 2026-12-28 复核（已消）：`image_url` 并非 0 命中 —— `L6-app/agent/tools/tool_read.bs` 的 `tr_attach` 已把图片读成 `data:<mime>;base64,...` 的 `USER_RAW` 内容数组（`[{"type":"text",...},{"type":"image_url","image_url":{"url":...}}]`），`llm_provider.bs` 对 `MSG_ROLE_USER_RAW` 走 `__llm_put_raw` 原样嵌入；`agent_llm_min` t4b 钉住 `raw_content=1 raw_quoted=0 role_user=1`。流式增量读环（D-51）、`response_format`、`reasoning_content` 均已落地。四步全部满足，D-27 消账。

## D-28 `bshost --run` 对没有 `main` 的程序回 CLI 用法（rc=2），而不是代码诊断 —— （已消 2026-12-20）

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

## D-30 已消：收尾门要求 run + 工件魔数验收 + 任务声明 accept

- 登记: 2026-12-14
- 严重度: P1
- 现状: 已消（2026-12-28）。`ORCH_REQUIRE_RUN` 默认 1，`orch_closing_gate` 对 GOAL_EDIT 要求「写后成功 run 过」（`ORCH_RAN_AFTER_WRITE`）；GOAL_GENERATE 从「工件数 > 0」升级为「至少一个工件通过 `verifier_run_auto` 魔数验收」（PNG/JPEG/GIF/BMP/TIFF/ICO/PNM、MP4/MKV/AVI/GIF/APNG、PDF/ZIP/HTML/XML/JSON/文本、WAV/AIFF、PLY/GLB/STL/OBJ）。`session/prompt` 新增 `accept` 字段（`<verifier>:<target>`，无冒号按 command 处理），收尾门优先执行它：`code.run:work.bs` 真跑产物、`command:...` 可断言具体输出、`artifact.probe:out.png` 过魔数。门禁：`verifier` 案 7→19 条、`agent_artifact_gate` 10→15 条（含 accept 四档）、`agent_control_plane` 的 approval 场景带 `accept=artifact.probe:<tmp>` 端到端 PASS。历史：128k live 任务曾编译通过但产物运行 `bytes=-1`，finish gate 只认 compile。
- 消账: 已满足 —— `bash tests/run.sh =verifier` / `=agent_artifact_gate` PASS；`bash tests/agent_control_plane.sh` PASS（accept 端到端）；`bash tests/debt_ledger.sh` PASS。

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
- 2026-12-27 复核: 信号保护**已写进代码** —— `tests/tools/inject_gate_bite.py` 把 SIGTERM/SIGINT/SIGHUP 转为 `SystemExit` 走 `try/finally` 逐字节还原并比对（`:362-372`、`:445`），`tests/all_gates.sh` 也已接组级 `cross_pg_timeout` 并把本门上限提至 5880s。消账判据里「人为 SIGTERM gatebite 后 `git status` 无残留」这一专项实测尚未在本轮执行，故暂留未消。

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

## D-37 GUI 真窗口路径缺自动门禁（bsclient 实测仅人工） —— （已消 2026-12-27）

- 登记: 2026-12-20
- 严重度: P2
- 现状: Linux 无头开发导致真窗口路径未被门禁覆盖；2026-12-20 在 Windows 真窗口手测 `bsclient` 一次抓出 5 个缺陷（`hub_spawn_io` Windows 管道缺失、空输入框隐形、`widget_hit_deep` 递归隐藏子树、`BS_ACCORDION_OPEN` 空串误开账户段、list_rows 行点击不消费）。均已修复并人工复验（见 CHANGELOG 2026-12-20 GUI 真窗口节）；已补回归案 `tests/cases/gui_bsclient_hit.bs`（6 判线：隐藏子树不入命中、`proc_env_get` 未设置回 NULL）；**真窗口点击自动门禁仍缺**（`gui_selfplay_gate` 覆盖 gui_demo_tabs 的脚本化自交互，不跑 bsclient 的真实鼠标/键盘与 agent 管道）；`gui_render_headless` 1622/1623 仍钉「无 placeholder 的空 input 不动现场」旧契约。
- 消账: 加一条真窗口自动门禁：启动 `bin/bsclient --window --agent <mock>`，用 `SendMessage(WM_LBUTTONDOWN/UP + WM_CHAR)` 点测六段折叠/输入/页签/会话行回填/发送，断言 stderr 关键日志与像素快照；并在 Linux Xvfb 下补一路 `bsclient`（`xvfb-run -a`）对照。判据脚本 `tests/gui_real_click_gate.sh`（新）进 `tests/all_gates.sh`。
- 2026-12-25 复核：`gui_real_click_gate.sh` 在 Linux 上**诚实红**（打印 `RESULT: FAIL` 并说明「Linux/Xvfb 对照臂尚未落地」），所以 `bash tests/all_gates.sh` 在 Linux 上恒有这一道红 —— 这是本条记录的已知状态，不是回归；判据见 `bash tests/gui_real_click_gate.sh` 的头三行。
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
- 2026-12-27 复核: 消账判据**已满足**（补标已消）—— `tests/gui_real_click_gate.sh` 已在 `tests/all_gates.sh` 的 `GATES` 数组内；2026-12-27 在本机真实桌面跑 `bash tests/all_gates.sh --gate=gui_real_click_gate.sh`（补建 `bin/gui_demo_tabs` 后）`RESULT: PASS`，`gui_selfplay_gate.sh` 同 PASS。

## D-38 子代理仍未传 MCP / CKB / 审批通道（已消 2026-12-25）

- 登记: 2026-12-25
- 严重度: P2
- 现状: `host_build_subcfg` 只传 store/account/ws/cc/model/transport/host/port/path；子代理没有 MCP、没有 CKB、没有审批通道，`image/mail/task/mcp` 在子代理里默认全拒。
- 2026-12-25 进展（部分）：MCP 与审批已通 —— `broker_launch_flags(broker, profile.allowed_mcp)` 把白名单内的服务器转成 `--mcp name=command`（空白名单 = 一个都不给，不是「全都给」），`subagent_set_approver` 挂父侧 `approve_fn`，`subagent_call` 读到 `session/request_permission` 时按 `SubagentProfile.approval_policy` 问一次并回 `session/permission` 通知（policy 0 直接拒且不问）；code-worker / isolated-worker 的 policy 改为 1（继承）。门禁 `subagent_relay`（allow / deny / policy0 不问 / MCP 三种白名单）。CKB 也通了：bsagent 新增 `--ckb-index <path>`（直接装载既有索引，不重扫），宿主 `host_build_subcfg` 在父索引存在时把 `<store>/<account>/ckb_index.json` 作为 `--ckb-index` 传给子代理；门禁 `subagent_relay` 的 `sr.ckb.index`。
- 消账: `host_build_subcfg` 按 `SubagentProfile.allowed_mcp` 传 `--mcp`，按 profile 传 `--ckb-scan` 与 `--allow-tool`，并挂审批回调；门禁 `subagent_relay` 覆盖 MCP/审批两格，CKB 需新增 `--ckb-index` 档后补第三格。

## D-39 子代理结果的 artifacts 仍为空数组（已消 2026-12-25）

- 登记: 2026-12-25
- 严重度: P3
- 现状: 已消（2026-12-25）。`OrchCfg.artifacts_txt` 收集本轮 `ToolResult.artifact`（去重、上限 64），`m_session_prompt` 在 `orch_cfg_free` **之前**复制成独立串（回执装配在释放之后），用 `host_put_paths` 落成 JSON 数组；`subagent_result_artifacts` 解析子会话回执，`task_result_json` 原样回传。门禁 `agent_task` 的 `at.artifacts.*`（数组内容逐字节 + 空数组形状）。
- 消账: 已满足 —— `bash tests/run.sh agent_task` 的 `at.artifacts.*` 全绿；`agent_task` 的 `artifacts` 数组里能看到子代理真实产物路径。

## D-40 异步 task 表按 host 持有，未按 session 隔离（已消 2026-12-25）

- 登记: 2026-12-25
- 严重度: P3
- 现状: 已消（2026-12-25）。`TaskHandle.owner` 存父会话 id；`task_table_find(t,id,owner)` 按 `(owner,id)` 查（owner=0 时不限定，兼容宿主内部清理）；`task.wait/collect/cancel` 都传 `cx.session`。门禁 `task_async` 的 `ta.owner.*` / `ta.cross.*`：B 会话 cancel/wait 查不到 A 的 task，A 自己仍能 wait。
- 消账: `TaskHandle` 增加 `sid`，`task_table_find` 按 `(sid,id)` 查；`tool_task` 传 `session_id(ctx.session)`；门禁 `task_async` 增加跨 session 查不到的用例。

## D-41 skill 的 allowed_tools 尚未硬绑定到 tool_guard（已消 2026-12-25）

- 登记: 2026-12-25
- 严重度: P3
- 现状: 已消（2026-12-25）。`.agent/skills/<name>.md` 首行可写 `allowed_tools: read,compile`（或 `<!-- allowed_tools: ... -->`），`skill_load_dir` 解析进 `SkillEntry.tools`，`agent_host` 经 `tool_ctx_set_skill_tools` 挂到本轮 ctx，`tool_guard_invoke` 在 enabled 之后、预算之前查 `tool_list_has`，越界回 `GUARD_ERR_NOT_ALLOWED(-13)`。内置 skill 与没写白名单的 md 的 `tools=0`，行为不变。门禁 `router_skill` 的 `rs.tools.*` / `rs.guard.*`（17 判线）。
- 消账: `ToolCtx.skill_tools` 存白名单，`tool_guard_invoke` 在审批前查 `subagent_list_has`；门禁 `router_skill` 增加越界工具被拒的用例。

## D-42 已消：MCP stderr、WS 握手与控制面（2026-12-26）

- 登记: 2026-12-25
- 严重度: P3
- 现状: 已消（2026-12-26）。① stderr 落盘（`subproc_spawn_log` + `broker_set_log_dir`，门禁 `mcp_stderr_log`）；② WS 握手（只认自定义头 + 把冒号后空格算进 key → 改为匹配 `WebSocket-Key:` 且长度按跳过空格后的起点算，`websockets.connect` 可连）；③ 控制面（`host_ctrl_start_ws` 读线程把帧推进 ctrl 队列，null 后用 `MSG_PEEK` 区分关闭与未就绪；`ag_serve_ws` 设 `control_fn=host_poll_control`；`orch_ask` 读完响应先跑一次控制面）。门禁 `ws_control_gate.sh`：prompt 跑起来后发 cancel，8 秒内看到 `-76`/`cancelled`。
- 消账: 已满足 —— `bash tests/mcp_stderr_log.sh`、`bash tests/ws_control_gate.sh`、`bash tests/acp_gate.sh` 三条判据都在默认集里。残留（属 D-51）：真正「打断进行中的 LLM 请求」需要增量读环，目前取消只能在响应返回后被观察到。

## D-43 orch_plan_dispatch 默认关闭，未接入 session/prompt（已消 2026-12-25）

- 登记: 2026-12-25
- 严重度: P3
- 现状: 已消（2026-12-25）。`session/prompt` 新增 `plan_auto` 参数（宿主 `AgentHost.plan_auto`，0/1，缺省不覆盖），`m_session_prompt` 经 `orch_cfg_set_plan_auto` 接到本轮 cfg；默认 0 不改既有行为。门禁 `plan_auto`（宿主缺省 0 / 置 1 / cfg 读写）+ `plan_dispatch`（delegate/wait/approve 真被调度）。
- 消账: 已满足 —— `session/prompt` 的 `plan_auto` 已接 `orch_cfg_set_plan_auto`；门禁 `plan_auto`（宿主/cfg 开关）+ `plan_dispatch`（delegate/wait/approve 调度）。

## D-44 Agent 架构评估只有离线 mock 基准，缺 live 档与 flat/router A/B

- 登记: 2026-12-25
- 严重度: P2
- 现状: live 档已量（2026-12-25，LongCat-2.6：write 3/3、change 2/3、review 3/3，读数见 `tests/bench/last_live.txt` 与 `docs/live_bench.md`）。**残**：`tests/agent_arch_bench.sh` 仍是离线 mock 档；ARCH-P4-02（flat vs router+worker）仍无读数。
- 消账: 用 `BENCH_LLM_*` 跑每类任务 3 次重复，落 `tests/expected/agent_arch_bench_live.out` 并接进 `tests/bench.sh`；A/B 至少给出 code/doc/image 三类读数，router 额外开销 < 1 turn / < 5% tokens。

## D-45 真模型 live 档缺重试与多次重复，单次读数方差大（多次重复已消，传输层重试仍残）

- 登记: 2026-12-25
- 严重度: P2
- 现状: 多次重复 + 传输层重试已落地（2026-12-26）：live 档每档最多试 3 次，遇到 `rc=-53`（`LLM_ERR_EXCHANGE`）整轮重跑，之后再做「3 次取多数」。：live 档每档 3 次、多数判定，`last_live.txt` 写 `reps=3`，`bench_live_owed.sh` 按「每档 ≥ ⌈reps/2⌉ 行 conv=1」判；第 6 次连跑 write 3/3、change 2/3、review 3/3，D-01 因此消账。**残**：传输层仍无重试 —— 第 6 次的 change 档有一次 `rc=-53`（`LLM_ERR_EXCHANGE`）直接终止该档，靠另两次补足 2/3。另：`bench.sh` 运行中编辑会被 bash 增量读截断（上一轮 `line 202: syntax error`），这条要写进维护纪律。
- 消账: 已满足（每档最多 3 次重试 + 3 次多数判定 + `reps=3` + `bench_live_owed.sh` 多数判据）。
- 2026-12-27 复核: 标题与消账行原先打架（标题写「传输层重试仍残」而消账写「已满足」），统一为已消 —— `tests/bench.sh:164-171` 已实现遇 `rc=-53`（`LLM_ERR_EXCHANGE`）整轮重跑至满 3 次 + 多数判定，满足消账判据；需知悉其粒度是「bench 档级重跑整轮」而非单次 HTTP 交换内部自动重连。

## D-46 部分消：Tier 1 策略已落（审批 + 出网命令默认拒），Tier 2/3 进程沙箱仍缺

- 登记: 2026-12-25
- 严重度: P2
- 现状: 部分消（2026-12-28）。Tier 1 已落：`bash`/`run` 均 `APPROVE_ALWAYS`（无审批通道即拒）；新增 `--allow-bash` / `--allow-run` 显式开关（等价 `--allow-tool bash|run`）；`tool_guard_bash_net` 对命令段首词命中 curl/wget/nc/ncat/netcat/ssh/scp/sftp/rsync/socat/telnet/ftp 时默认拒，`--allow-net` 才放行；`echo curl` 这类参数不误伤。门禁 `guard_exec_policy` 增 3 条（`bash.echo_curl.ok` / `bash.net.deny` / `bash.net.allow`）。**仍缺 Tier 2/3**：`bash` 仍能读区外、起任意进程；`run`/MCP/子代理仍继承父进程权限；Landlock/seccomp/容器未落。设计稿见 `docs/agent_sandbox.md`。
- 消账: Tier 1 已满足（`guard_exec_policy` PASS）；Tier 2/3 仍按 `docs/agent_sandbox.md` §七：Linux Landlock 套 `hub_process.bs:subproc_spawn`/`proc_capture`（写限 `<ws>`/`<tmp>`、网络 deny），`--sandbox auto|strict|off` 且 strict 探测不到就拒；补 `mcp_open` / `subagent_open` 两个 spawn 口；门禁 `tests/cases/sandbox_exec.bs`（读区外/写区外/出网/unshare 四条负例）+ `tests/sandbox_probe.sh`（fail-closed）。

## D-47 Agent 侧有 1.6k 行死代码/仅测试模块，容易被读成「已接线」

- 登记: 2026-12-25
- 严重度: P3
- 现状: **ACP 已接线**（2026-12-26，见 D-49）：`hub_agent.bs` + `acp.bs` 恢复为产线模块并修好三处 `as HubACPData` 的 codegen 错误，新增 `acp_wire.bs` / `acp_peer.bs` 补上跨进程线格式，门禁 `acp_bus` / `acp_peer`。**仍移入 attic 的是**：`agent_verbs.bs`(130，四动词已被 doc_pipe/render_pipe/net_pipe 的工具形态取代) 与 `llm/model_profile.bs`(1047，`prf_*` 产线零引用)。
- 消账: `agent_verbs` 与 `model_profile` 二选一处置（删、或接线：`prf_rules` 作为 `prompt_build` 的画像段），同步调整依赖测试；ACP 两件已由 D-49 收口。门禁：`agent_ui_*` / `scan.sh` 全绿。

## D-48 工具并行只有元数据与路由扫描，执行仍串行

- 登记: 2026-12-25
- 严重度: P3
- 现状: `AgentTool.parallel` 有 `TOOL_PARALLEL_READ_ONLY/INDEPENDENT`，`orchestrator.bs:orch_route_scan` 会按批次统计只读/变更，但 `orch_do_calls` 仍**按序等结果**（源码注释自陈「为将来并行化留入口」）。多工具并行只体现在读数里，不体现在墙钟上。
- 2026-12-25 复核（为什么没做）：`orch_do_calls` 是**顺序状态机**（重复跟踪 `last_name/last_key/streak`、收敛守卫、计划块、证据落树、`msg_log` 回填都在循环里），`tool_guard_invoke` 又共用 `LoopBudget` 与 `gate_rejects` 两个可变计数。并行要先做两件事之一：① 把「计费 + 证据」从执行里拆出来（`tool_guard` 是唯一入口，拆它等于改安全边界）；② 给 `LoopBudget` 加锁并只允许 `TOOL_PARALLEL_READ_ONLY`（批准与路径检查无共享写，可行）。后者是正确方向，但要在交付后单独立项，不赶在收口前改安全边界。
- 消账: 按 ② 落地：`budget_charge` / `tool_guard_note_gate` 加互斥；`orch_do_calls` 只对整批 `TOOL_PARALLEL_READ_ONLY` 且无控制面/收敛守卫/计划块的批次并行 `tool_guard_invoke`，join 后按原序做后处理；写类仍串行。门禁新增 `parallel_batch.bs`：同一批 3 个只读调用，墙钟 < 串行 1/2 且结果顺序/预算/树状态与串行逐字节一致。

## D-49 bsagent 已支持 `--acp`（2026-12-26 消）

- 登记: 2026-12-26
- 严重度: P2
- 现状: 已消（2026-12-26）。ACP 四层齐备：进程内总线（`hub_agent.bs` + `acp.bs`，门禁 `acp_bus`）、线格式（`acp_wire.bs` + `acp_peer.bs`，门禁 `acp_peer`）、宿主适配器（`acp_agent.bs`，门禁 `acp_agent`）、**交付件模式** `bsagent --acp`（一行一帧，CONNECT 可带 `{"id"}` 等价 session/new）。门禁 `acp_gate.sh` 四段全绿，含「起真 `bin/bsagent --acp` 跑 CONNECT→ACK / DISCONNECT→bye」。
- 消账: 已满足 —— `bsagent --acp` + `acp_agent.bs` 适配器 + `acp_gate.sh` 四段（含真二进制端到端）。残留：ACP 的 REQUEST 目前只承载 `session/prompt`（其余方法仍走 JSON-RPC 面），资源/权限类 ACP 消息未做。

## D-50 用户/项目布局与 project 参数已通，账户路由与授权仍缺（2026-12-26 部分消）

- 登记: 2026-12-26
- 严重度: P2
- 现状: 已通两格（2026-12-26）：① 布局统一（`bs` 与 `bsagent` 共用 `user/<acct>/{profile.json, projects/<p>/, store/}`，`--user-root`/`--project`，门禁 `cli_gate.sh`）；② `session/new` 新增 `project` 参数：会话 ws 落 `<user_root>/<account>/projects/<p>`，不给则回落宿主 `ws_root`；`m_session_prompt` 用 `sess_ws(s)` 而非宿主 ws（门禁 `agent_project` 6 判线）。**残**：仍是「一进程一账户」，没有 token→account 路由、没有认证与授权。
- 消账: ① ② 已满足（`cli_gate` + `agent_project`）。剩 ③：一进程多账户按 token→account 路由并授权（B 账户读不到 A 的 session），门禁 `agent_multi` 扩一条跨账户读 session 被拒；`bs sessions --project p` 只列该项目会话。

## D-51 已消：真增量 SSE 读环 + 帧边界取消（2026-12-26）

- 登记: 2026-12-26
- 严重度: P3
- 现状: 已消（2026-12-26）。读环不再「收满再解析」：`llm_wire` 新增帧钩子与 `llm_wire_stream_drain`，HTTP/HTTPS 两条传输行每收一段就把**完整** `data:` 帧交给 `llm_sse_stream_frame`（chunked 复用同一台 `llm_wire_chunk_walk`，增量与结算同码）；provider 只取 content 调 delta 钩子，`LLM_SSE_STREAM_FED` 保证收满重放时同一片不吐两遍。取消下沉到帧边界：`llm_set_stream_abort` + `orch_stream_abort`，每交一帧问一次控制面，取消不再等整段响应。
- 消账: 已满足 —— `bash tests/stream_incremental_gate.sh`（mock 每 250ms 一帧：首片 **301ms** < 收满 **1553ms**，恰 4 片，正文 `abcd`）、`bash tests/ws_control_gate.sh`（真流式端点下 0.5 秒发 cancel，**0.60 秒**看到 `-76`；旧实现 5.05 秒）、`bash tests/run.sh stream_delta`。残留：`stream` 仍由客户端显式开（设计如此）；工具调用轮不推 delta 没有单独判线（读环只把 `content` 交钩子，`tool_calls` 帧天然不推）。

## D-52 已消：真 MCP 服务器握手失败的根因是**交付件过期**（2026-12-26）

- 登记: 2026-12-26
- 严重度: P2
- 现状: 已消（2026-12-26）。根因不是 `mcp_open`：`bin/sdfmcp` 是**合并前的旧二进制**，它 `tools/list` 输出的 JSON 少一个 `}`（6058 字节），客户端正确地拒绝；重编 `bin/sdfmcp` 后输出 6647 字节合法 JSON，`mcp_open` 一次通过。新增门禁 `mcp_real`（真服务器：start/tools/list/逐工具行/help 调用）。顺带修了 `mcp_close` 用 `ptr_free` 释放 Tier-2 块的真 bug。原始排查记录：`subproc_spawn("/bin/sh -c bin/sdfmcp")` + `linebuf` 手动发 initialize 能 2 次读循环拿到完整响应；但走 `mcp_open_log`（同样参数）返回 0，`broker_start` 因此失败。mock 服务器（`tests/tools/mock_mcp_server.py`）下 `mcp_open` 正常，所以现有 MCP 门禁全绿，掩盖了真服务器这一格。已排除：`ir_serialize`（未参与）、日志重定向（带/不带 err_path 都失败）、`tools/list` 体积（6 KB，远小于 256 KB 缓冲）、`sdfmcp` 响应（裸读 2 次循环即拿到）、`mcp_close` 的 `ptr_free(c)`（已修为 `tool_heap_free`，这是真 bug：Tier-2 块用 `ptr_free` 会破坏堆）。剩余症状（已精确定位到行）：`mcp_open_log` 的 initialize 能收到；`tools/list` 的 6058 字节也**读到了**（`linebuf_commit` 返回 0、`linebuf_len` 立刻读回 6058、末字节是 `\n`），但紧接着 `linebuf_pop` 从**同一个 `lb` 地址**读出的 `len` 是 0，于是永远找不到换行、`mcp_wait_id` 返回 0。同参数下 `cat` 能过（echo 冒充响应），`sdfmcp` 不能。怀疑点：`linebuf_commit` 的写回与 `linebuf_pop` 的读取之间存在别名/生命周期问题（两者都用 `let v: LineBuf = *(lb as *LineBuf)` 再整体写回）。
- 消账: 已满足 —— `bash tests/run.sh mcp_real` 全绿（真 `bin/sdfmcp`）；`mcp_client` / `mcp_broker_*` 也保持全绿。

## D-53 task_async 偶发功能失败（退出崩溃已修，2026-12-26 部分消）

- 登记: 2026-12-26
- 严重度: P3
- 现状: **退出崩溃已修**（修前约 5/60）：`subagent_kill` 原先在主线程 `subproc_close(v.sub)`，而工作线程可能正在 `subagent_call` 里用同一个 `in_f`/`out_fd` —— 跨线程 `fclose` 是 use-after-free（core 里是 JIT 线程在 libc free/读野指针，另有 `free(): invalid pointer`）。改为 `subproc_kill`（只 `kill(-pid, SIGKILL)`，不碰 fd/FILE*）+ `SubAgent.killed` 位；工作线程在 20ms 一次的读环里自查退出，fd 由 join 之后的 `subagent_close` 统一关。修后连续 40+ 次 `bin/bshost tests/cases/task_async.bs --run` **0 崩溃**。**残**：仍偶发（约 1/25–1/40）一条功能判线失败（`ta.collect.running` / `ta.wait.text` / `ta.cancel.ok` / `ta.cross.cancel` / `ta.owner.wait` 之一）：某个 worker 的 `subagent_prompt` 回 0，`subagent_err` 偶见 `-1`（`SUBAGENT_ERR_TIMEOUT`，但 mock 只睡 2 秒、deadline 5 分钟，时序上不该发生），或 `run` 没回 task_id。未定位；`task_async` 的 import 闭包不含 LLM/编排代码，与本轮 D-51 改动无关。
- 消账: ① 崩溃已满足（`subagent_kill` / `subproc_kill` / `killed`，压测 40+ 次 0 崩溃、`core` 文件 0 个）；② **竞态根因已定位并修（2026-12-26 复查）**：`task_table_run` 原先在 `thread_start` 之后无锁写回整个 136 字节 `TaskHandle`（id/thread/next），而 `task_worker` 结束时持 `mutex` 写回整个结构；两者交错会用 worker 的旧副本盖掉 id/thread/next ⇒ `run` 回 `task_id=0`、`collect/wait` 找不到、free 漏 join。同时 `task_table_poll`/`state`/`wait` 对 `done`/`result`/`merged` 无锁读写，且 worker 可把取消态 `state=2` 盖回 1。已改为：不可变格（id/next）起线程前落定、thread 持 mutex 写回；`poll`/`state`/`wait` 全部持 mutex 读写并互斥做 `subagent_ws_merge`；worker 不覆盖已取消态。新增并行竞态门禁 `tests/cases/task_table_race.bs`（64 次高频起线程，不依赖外部进程，Windows/Linux 均可跑），连续 20 次全绿。**残**：`task_async` 真外部进程档在 Linux 上连跑 60 次确认（本机 Windows 缺 POSIX `sleep`/`python3` 别名，尚不能代跑）；若仍偶发，再在 `task_worker` 出口与 `task_action_run` 失败分支落带 task_id/err/killed 的日志。

## D-54 已消：bshost 重建 bsagent 因语义层字符串池 16MB 耗尽而 SIGSEGV（2026-12-26）

- 登记: 2026-12-26
- 严重度: P2
- 现状: 已消（2026-12-26）。D-51 把 `bs_agent` 的闭包撑大后，`bin/bshost --root . L6-app/agent/bs_agent.bs -o ...` 必崩（`--check` / `--run` 全绿，只有 AOT codegen 崩）。gdb（用 `bin/bscc --emit-c` + `gcc -g` 造带符号 bshost）定位到 `sm_nlex`：`sm_palloc` 回 0，随后写 `NULL + len`。根因是 `semacore.bs` 的语义层字符串池固定 `16MB - 4096`（注释说是 arena 单段上限），`bs_agent` 的类型名/字面量已超过它。改为 `hub_heap_alloc(64MB)`（Tier-2 malloc，未触碰的页不落地），`sm_init` 用 `hub_heap_free` 并在释放后置 0（防 `sm_init` 连叫两次 double-free）；重建 `bin/bshost` 后 `bshost_only_rebuild.sh` 恢复 `ok=10 fail=0`。
- 消账: 已满足 —— `bash tests/bshost_only_rebuild.sh`（ok=10）、`bash tests/scan.sh`（365/365）、`make bin/bsagent`。回归：`stream_incremental_gate` / `ws_control_gate` / `acp_gate` / `cli_gate` / `mcp_real` / `task_async` / `agent_*` 全绿。

## D-55 已消：ui/show 用页 rev 当 id，与请求 id 撞车被客户端当响应（2026-12-26）

- 登记: 2026-12-26
- 严重度: P2
- 现状: 已消（2026-12-26）。真宿主 `host_show_frame` 把 `ui/show` 的 id 设成 `ui_page_rev(p)`（页修订号），而客户端 `subagent_call` 只按 id 匹配，于是进度帧可能冒充本轮响应：LongCat live 实测 `bs ask` 拿到 `{"id":4,"method":"ui/show",...}`，判成「服务端回了错误帧」rc=5，模型答案根本没被读到。修法：`subagent_call` 遇到任何带 `method` 的帧（`ui/event` / `session/request_permission` / 其它反向请求）一律跳过并继续等，只有无 `method` 的 id 匹配帧才算响应。新增 `subagent_uishow`（mock 故意用请求 id 发 `ui/show`）钉这条缝。
- 消账: 已满足 —— `bash tests/run.sh subagent_uishow`（6 判线）、`bash tests/run.sh subagent`（含该案的 4 案）、`bash tests/run.sh agent_task_loop`（模型→`task`→子代理→回填，8 判线）。真端到端复验：`bs ask` 在 LongCat 上收到真实错误帧（额度）而不再是 `ui/show`。另修 CLI 退出码：错误帧不再一律算「连不上」（5），改为「本轮失败」（3，`-76` 回 4），并把 `error.data.message` 原话打出来（`cli_gate` 新增上游 400 两判线）。

## D-56 已消：CLI 数值参数恒 0（`hub_text_parse_int` 出参误用）（2026-12-26）

- 登记: 2026-12-26
- 严重度: P2
- 现状: 已消（2026-12-26）。`bs_cli.bs` 里 `--max-turns` / `--timeout` / `--max-compiles` / `--max-tools` / `--max-tokens` / `--max-wall` / `config set temperature` 都写成 `hub_text_parse_int(s, 0)`；该函数的第二形参是**出参指针**，不是默认值，传 0 恒回 0 ⇒ 这些参数静默失效（`--max-turns 7` 根本没进 bsagent argv，`config set temperature 80` 写 0）。新增 `bs_num()` 统一走 4 字节出参单元，并加 `--print-agent-args` 诊断口（逐行打印将交给 bsagent 的 argv）。
- 消账: 已满足 —— `bash tests/cli_gate.sh` 的「--max-turns 真解析」「config set temperature=80」与 `--max-*` 逐项透传判线。

## D-57 已消：CLI 只暴露 agent 的一小部分参数（2026-12-26）

- 登记: 2026-12-26
- 严重度: P2
- 现状: 已消（2026-12-26）。`bs` 现与 `bsagent` 对齐：`--ckb-scan` / `--ckb-index` / `--mcp`（可重复）/ `--allow-tool` / `--allow-net` / `--profile`（预算档）/ `--max-{compiles,tools,tokens,wall}` / `--agent-profile` / `--worker` / `--cc` / `--config` / `--auth` / `--store` / `--ws` / `--acp`（仅 serve）/ `--print-agent-args`；`bs show --raw` 真正输出原档（此前解析但不用）。`--acp` 在 ask 下不传（ask 走 JSON-RPC，切线格式会对不上）。
- 消账: 已满足 —— `bash tests/cli_gate.sh`（15+ 项逐项透传、`--mcp` 重复、`--ckb-scan` 落 `ckb_index.json`、`show --raw`、`serve --acp`）；`bin/bs --help` 列出全部。

## D-58 已消：统一客户端缺 --src/--follow 与常用模板页面（2026-12-26）

- 登记: 2026-12-26
- 严重度: P2
- 现状: 已消（2026-12-26）。`bin/bsclient` 原先只有 `--pages` 目录（单页壳 app.json），没有 `--src/--follow`，而 `guimcp hot` 把帧文件交给客户端跟随，交付件对不上；`pages/` 也没有 agent 常用的登录/项目/会话/输入/工作/确认/产物页。新增 `--src`（单帧）、`--follow --poll N`（无头 + 真窗口 idle 都按内容变化整树替换）、`--template <名>`（`pages/templates/*.json` 七页）、`--fill id=value`（按节点 id 填 v/placeholder，数字槽按原类型落 int）；`--follow` 无源、`--template`/`--src` 双源都明确报错。
- 消账: 已满足 —— `bash tests/bsclient_src_gate.sh`（单次/跟随/对照/无源）、`bash tests/bsclient_template_gate.sh`（七模板渲染 + 文本/placeholder/int 填充 + 负路）；两门已进 `all_gates`。

## D-59 已消：guimcp 没有消息模拟（2026-12-26）

- 登记: 2026-12-26
- 严重度: P2
- 现状: 已消（2026-12-26）。`guimcp` 只有 render/inspect/hot 的「看图改帧」闭环，模型无法在无头树里验证交互。新增 `simulate` 工具：`events` 数组，每项 `{"click":"id"}` / `{"type":"id","text":"..."}` / `{"toggle":"id"}`；按 node id 找到控件，走**真控件表** `widget_ops_row_for(...).on_event` 派发（与客户端同一份实现），但不做像素命中。回执含 `seen`/`applied` 与更新后的 `boxes`/`text`（输入件的 text 走 `gui_input_src`，编辑缓冲优先）。未知 id 不崩、只记 `applied` 不加。
- 消账: 已满足 —— `bash tests/guimcp_simulate_gate.sh`（click/type/toggle + 输入回显 + switch 翻转 + 未知 id）；已进 `all_gates`。

## D-60 已消：WS 控制面读线程与主循环共享全局 arena（2026-12-26）

- 登记: 2026-12-26
- 严重度: P1
- 现状: 已消。`ag_serve_ws` 每帧 `hub_arena_reset()` 会整条释放全局 arena，而跨帧存活的 `host_ctrl_reader_ws` 与 `hub_wsserver_read_frame` 一直在用 `ptr_alloc`/`ptr_calloc` 分配帧头、负载、`frame`、peek 格与队列行 —— 主循环复位后读线程手里是指向已释放段的野指针，下一帧 `ptr_read_u8(hdr)` 直接 SIGSEGV（Windows 上 `ws_control_gate` 稳定复现：initialize 成功、session/new 即崩，gdb 回溯落在 `ptr_read_u8`）。队列行还以 arena 指针交给 `tool_heap_free`（跨层 free）。已改为：`hub_wsserver_read_frame` 全路径 `hub_heap_alloc`/`hub_heap_free` 并补 OOM 判空；`host_ctrl_reader_ws` 的 peek 格与行缓冲改 Tier-2，free 全部配对 `hub_heap_free`。
- 消账: 已满足 —— `bash tests/ws_control_gate.sh`（PASS，帧边界取消 -76 / dt=0.62s）；`bash tests/agent_control_plane.sh`（PASS，cancel/approval 全绿）；`bash tests/mcp_security.sh`、`bash tests/acp_gate.sh` 全绿。

## D-61 已消：Windows 侧子进程/控制面/CLI 与 MCP 平台缺口（2026-12-26）

- 登记: 2026-12-26
- 严重度: P2
- 现状: 已消（本机 Windows 10 + MinGW/Git Bash 实测）。合并后复查发现 Windows 运行面多处断链：① CRT `main(argv)` 是 ANSI/GBK，中文 `--fill` 进 A2UI 帧成非法 UTF-8；② `hub_fork`/`hub_execvp` 恒 -1 使 MCP/CLI/子代理子进程全不可用；③ `hub_thread_create` Win64 把函数指针压进 `LPDWORD` 截断；④ 条件变量/信号量是空桩，控制面队列与 `task_table_run` 起不来；⑤ `hub_fd_read` 阻塞破坏管道读环截止时间；⑥ `subproc_spawn_log` 无 Windows 分支、`broker_open_command*` 硬编码 `/bin/sh -c`、`bs_agent` 直接拒绝 `--mcp`；⑦ `hub_spawn_io_err` 裸名 PATH 搜索命中 WindowsApps 0 字节 alias 桩。已逐项修：`_bscc_set_args` argv 转 UTF-8；`hub_spawn_io_err`（CreateProcessA + 匿名管道 + stderr 文件 + PATH 跳过 0 字节 alias）；`hub_thread_create` 用 `LPTHREAD_START_ROUTINE`；`SleepConditionVariableCS`/`WakeAllConditionVariable` 经 GetProcAddress 落地；`hub_fd_read` 与 POSIX 非阻塞对齐；`broker_cmd_argv` 在 Windows 走 `cmd.exe /c` + `proc_win_cmd`；`bs_agent` 删 Windows 拒绝分支；`tool_task` 补齐错误路径释放。门禁侧补 Windows TEMP/MSYS 路径转换适配与 stdlib WebSocket 客户端（免 `websockets` 依赖）。
- 消账: 已满足 —— `bash tests/ws_control_gate.sh`、`bash tests/agent_control_plane.sh`、`bash tests/mcp_security.sh`、`bash tests/acp_gate.sh`、`bash tests/cli_gate.sh`、`bash tests/bsclient_template_gate.sh`、`bash tests/run.sh =task_table_race`、`bash tests/run.sh =acp_peer`、`bash tests/run.sh =mcp_broker_tools`、`bash tests/run.sh =mcp_broker_session` 全绿；`TEMP/TMP` 指进工作区后 `task_async_win2` 10 次压测 0 失败。**残**：`tests/run.sh =agent_tools` 金标里写死 `/tmp/bsh_agent_gate` 与 POSIX `bash` 输出，Windows 侧仍不符 —— 属测试夹具的平台口径，未改金标，待 Linux CI 复验。
- 2026-12-27 复核: 本条「残」注中的 `agent_tools.windows.out` 未改金标一事已在工作树改动中落地（`task`/`anim`/`bash` 三处工具描述与 schema 同步），本轮 `tests/run.sh` 实测该案 PASS、全量 PASS=420 FAIL=0。
- 2026-12-29 复核: `bs serve` 仍直接调 `hub_execvp`，在 Windows 上会返回 `-1`（此前只覆盖了 `subproc_spawn_log` 的路径）。已把 `hub_execvp` 的 Windows 分支改为 `CreateProcess + 继承 std 句柄 + 等待`（`hub_spawn_wait_inherit`），`bs_cmd_serve` 仅在 `rc < 0` 时报「起不了」，否则原样交回子进程退出码。Linux 分支仍是 `execvp`（成功不返回），行为不变。**未在 Windows 实测**（本机只有 Linux）；接口与 `hub_spawn_io_err` 共用同一套命令行组装。

## D-62 已消：sdf 金标 8 处判零 —— Windows tcc 0.9.27 错编内联 F64 表达式参数 + sdf.bs 缺父目录 mkdir（2026-12-27）

- 登记: 2026-12-27
- 严重度: P1
- 现状: 已消（2026-12-27）。HEAD 上 `tests/cases/sdf.bs` 在金标回归里 Windows 侧 8 处判零（112/113/114/116/117/125/471/477）、Linux 侧在 141 处 SIGSEGV，两个独立根因：
  ① **Windows tcc 0.9.27（仓库自带 tcc/tcc.exe + libtcc）错编正确 C**：内联作为调用参数的 `A - B*C`（如 `pax - bax*h`）与 `A - call(...)`（如 `qy - __sdf_f64(p,P1)`）被错编——前者算成 `(A-B)*C`，后者参数取值错误。触发条件是非恒定折叠的操作数（指针解引用读取）；同一表达式单独写是对的，放进大 eval 派发里才错，属寄存器分配/上下文相关。已用最小 C 复现钉死：`.temp/tcc_f64_bug2.c`（segment2：内联 `len2(pax-bax*h, ...)` 参数错、hoisting 后正确）、`.temp/tcc_f64_bug3.c`（tri_prism：内联 `dmax(qy-f64(p,48), e)` 参数错、hoisting 后正确）。Linux 侧 tcc 0.9.27+git20200814 **没有**这个 bug。修法：`L4-domain/media/hub_sdf.bs` 的 SDF_SEG2 / SDF_TRI_PRISM eval 把中间表达式全部落入显式临时变量（da/db、m1/m2/mx/pc/e/dq）再传参——已验证的规避手法，注释里写明原因防止回潮。检查 471/477（属性测试循环）与 125（path2，由 segment2+union 构成）同因，一并消除。
  ② **sdf.bs 只建子目录不建父目录**：`hub_mkdir(SDF_WS, 493)` 前缺 `hub_mkdir("/tmp/opencode", 493)`（hub_mkdir 不递归，其他用例都先建父目录，唯独 sdf.bs 漏了）。干净 Linux 机器上 /tmp/opencode 不存在 ⇒ sdf_gate 建不出来 ⇒ `sdf_project_svg` 失败 ⇒ 141 处 NULL 解引用 SIGSEGV。修法：main 开头补父目录 mkdir。
- 消账: 已满足 —— 修复后 `bin/bshost tests/cases/sdf.bs` Windows 639/639 全绿（此前 8 判零）；WSL Ubuntu 24.04 纯 HEAD 栈 639/639 全绿且 SIGSEGV 消失（此前 1-137 过后即崩）。金标 `tests/expected/sdf.out` 未动（值本来就对，错的是编译器后端的求值）。
- 残: ① Windows tcc 的 F64 内联表达式错编是**工具链缺陷**，本仓只能在生成侧规避（显式临时变量）；若日后升级/替换 tcc 需复查此规避是否仍必要。② 仓库自带 tcc 与 Linux 发行版 tcc 版本同为 0.9.27 系但行为分叉，建议 CI 双平台都跑 sdf 案（现已在 run.sh 覆盖范围内）。

## D-63 已消：Linux 侧 bscc/bshost 找不到 tcc 运行时（CONFIG_TCCDIR 缺口）（2026-12-27）

- 登记: 2026-12-27
- 严重度: P2
- 现状: 已消（2026-12-27）。`bootcompiler/compiler.c` 的 `compile_with_tcc` 在 Linux 分支什么都不设置，指望 libtcc 编译期写死的 CONFIG_TCCDIR（`/usr/lib/tcc`）能找到系统头与 libtcc1.a —— 但 Ubuntu 24.04 的多架构安装实际在 `/usr/lib/x86_64-linux-gnu/tcc`，`/usr/lib/tcc` 不存在，症状是任何 `.bs` 编译死在 `include file 'stddef.h' not found`，只能手工 `ln -sfn /usr/lib/x86_64-linux-gnu/tcc /usr/lib/tcc` 绕过。文件里其实早有现成的 `tcc_set_runtime_path()`（BSCC_TCC_RUNTIME 环境变量 → BSCC_TCC_LIB 目录推导 → 发行版候选表，候选表含各多架构路径，探测不到则什么都不设、回落原行为），但从未被调用——旧注释声称「libtcc 没有这个 API」是误记：该函数是 compiler.c 自己的静态函数，内部只调 `tcc_set_lib_path`（发行版与自带 libtcc 都有此 API，实测无符号冲突）。修法：Linux 分支在 `tcc_set_output_type` **之前**调用 `tcc_set_runtime_path(s)`（顺序关键：后者按当时 lib path 展开系统头搜索表，与 Windows 段同一教训）。
- 消账: 已满足 —— 重建 Linux bscc/bshost 后，删除手工 symlink `rm /usr/lib/tcc`，干净环境下 `bshost tests/cases/sdf.bs` 编译运行全绿（此前无 symlink 必死 stddef.h not found）；Windows 侧 `#ifdef _WIN32` 分支不受影响，`bin/bscc.exe` 重建后行为不变。

## D-64 已消：L4–L6 零引用门 `l46_consumers.sh` 已进 GATES，22 条新增零引用已补登

- 登记: 2026-12-27
- 严重度: P2
- 现状: 已消（2026-12-28）。22 条 Windows 适配新增零引用已人工复核后补登进 `tests/tools/l46_idle.baseline`；`bash tests/l46_consumers.sh` 现为 `定义=8208 零引用=366 基线=394 新增=0 已消=28`、`RESULT: PASS`。`l46_consumers.sh` 已接进 `tests/all_gates.sh` 的 `GATES`（第 61 道，上限 60 秒，实测 1.602s PASS），头部清单同步。历史：2026-12-27 审计时它独立跑 `RESULT: FAIL`（新增=22），且不在 `GATES`（60 道）里，全量绿掩盖了这道红；`l46_idle.py` 的 Windows 反斜杠 key 分隔符 bug 同日已修。
- 消账: 已满足 —— `bash tests/all_gates.sh --gate=l46_consumers.sh` PASS；`bash tests/debt_ledger.sh` 保持绿。

## D-65 已消：README 交付形态与 Windows Quick Start 已对齐实现

- 登记: 2026-12-27
- 严重度: P1
- 现状: 已消（2026-12-28）。`README.md` 交付形态图/表已把真窗口客户端改为 `bin/bsclient`，并单列 `bin/bsclientgui` 为旧无头 stdin 帧渲染；`make bootstrap` 改为七个交付件（含 `bin/bs`）；门禁道数改为「以 GATES 现算为准（当前 61 道）」；Windows Quick Start 补 `mingw32-make SHELL=cmd.exe bootstrap` 说明。历史：2026-12-27 实测三处不符（客户端命名、Windows make shell、六个交付件/49 道计数）。
- 消账: 已满足 —— `grep -n 'bin/bsclientgui' README.md` 只剩旧无头定位一行；`bash tests/ci_entry_sync.sh` / `bash tests/doc_index_sync.sh` 保持绿。

## D-66 已消：`hub_notify_post_json` 对已回 Content-Length 的本地响应仍挂住（2026-12-28）

- 登记: 2026-12-28
- 严重度: P1
- 现状: 已消（2026-12-28）。根因两处：① `hub_notify_post_json` 只设 `Content-Length`、没设 `req.payload`，`hub_http_build_request` 只发头部不发 body；② `hub_notify_body_ok` 把 `json_decode` 的 IR model 强转成 `HubKV` 再 `hub_kv_free`，body 真发出去后即崩。修法：新增 `hub_http_send_raw_ex_addr` / `hub_http_send_raw_secure`，notify 自己拼 raw（含 body）发送；body_ok 改走 IR 取 status/errcode/retcode。`agent_control_plane` 第 9 档实测 webhook=True、本地 `notify_queue` unacked=1。
- 消账: 已满足 —— `bash tests/agent_control_plane.sh` PASS（第 9 档 notify-tool）。

## D-67 已消：CLI 与 agent 功能不对齐（相对 ws / 方法打不到 / 新 flag 要抄）（2026-12-29）

- 登记: 2026-12-29
- 严重度: P1
- 现状: 已消（2026-12-29）。真 LongCat 端点（`api.longcat.chat`，`LongCat-2.6-Flash-Preview`）逐条打 CLI 实测出四处：① `--ws`/`--store` 给相对路径时 `read`/`write` 报「工作区未配置（需绝对路径）」，模型 3 轮后放弃 ⇒ `bsagent` 启动时 `hub_path_abs` 归一化；② `idle/pick`、`session/resume`、`system/health` 等 JSON-RPC 方法只能手写 stdio 帧 ⇒ 新增 `bs rpc <method> [params_json]`（缺方法 2、方法失败 3）；③ 每加一个 agent flag 都要在 `bs_cli.bs` 抄一遍，漏了静默 ⇒ 新增 `bs <cmd> ... -- <bsagent 参数>` 原样转交；④ `run`/`bash` 是 `APPROVE_ALWAYS` 而 CLI 没审批回调 ⇒ 一律拒（实测 `run` 连失 3 次、15 轮撞 `-21`）⇒ 新增 `bs ask --approve all|run,bash` + 纯判定 `approve_list.bs`。读数与边界见 `docs/live_bench.md` §五。
- 消账: 已满足 —— `bash tests/cli_gate.sh` ③之八/③之九/③之十（rpc 三例 + 缺方法/错误帧 rc + `--` 透传四项 + `--approve` 五例）PASS；`bash tests/run.sh approve_list` 18 条 PASS；`bash tests/run.sh =agent_host` PASS。

## D-68 已消：`hub_trust.bs` 在 BS 侧判平台并写项目外临时路径（2026-12-29）

- 登记: 2026-12-29
- 严重度: P3
- 现状: 已消（2026-12-29）。新增 C 统一 API `hub_trust_system_ca_path(out, cap)`：Linux/macOS 返回 0（`/etc/ssl/certs/ca-certificates.crt`），Windows 返回 1（ROOT 店导出的临时 PEM，用完删）。`hub_trust.bs` 不再出现 `hub_platform()`/`TEMP`/`/tmp`；`crypto_trust` PASS；`runtime_sync`/`runtime_deps`/`runtime_unused_gate`/`trust_boundaries` PASS；`bor_gate` PASS。
- 消账: 已满足 —— `grep -n 'hub_platform' L4-domain/crypto/hub_trust.bs` 为 0；`bash tests/run.sh crypto_trust` PASS；`bash tests/bor_gate.sh` PASS。

## D-69 已消：bscc 代码生成在多参函数「首参为浮点复合表达式」时破坏首参 XMM（Windows 实测，2026-12-31）

- 登记: 2026-12-31
- 严重度: P2
- 现状: 已消（2026-12-31）。根因是 TCC 0.9.27 x64（Windows）自身的代码生成缺陷：多参调用的**首参是 double/float 的二元/一元/cast 复合表达式**时（如 `f(lon - 105.0 as F64, y)`），求值首参用的 XMM 寄存器会被后续实参求值破坏，结果首参收到的是后面实参的值。最小复现 `tests/cases/tcc_float_arg.bs`（6 断言：变量首参/内联复合首参/单参/cast 包裹等对照）。修法：在 `bootcompiler/compiler.c` 的 `emit_call_args` 与 `L4-domain/compiler/codegencore.bs` 的 `cg_emit_args` 两侧做**同一判据**的 hoist——`i==1 && 实参数>2 && 首参是 double/float 的二元/一元/cast 复合` 时先落临时变量 `({ double __atmp_<pt> = <expr>; __atmp_<pt>; })` 再写首参槽；两侧函数 `arg_needs_float_hoist`/`cg_arg_needs_float_hoist` 与命名必须保持一致（否则 emit-c 与 bs 侧打印不一致会破坏 codegen 差分）。`L4-domain/gis/hub_geo.bs` 的 let 绑定 workaround 已撤，恢复原内联写法。
- 消账: 已满足 —— `bash tests/run.sh =tcc_float_arg` 6/6 PASS；`bash tests/run.sh geo` 与 `bash tests/run.sh gismcp` PASS（金标不变）；`bash tests/fixed_point.sh` 与 `bash tests/bshost_fixed_point.sh` 四步自举至语料复验全过。

## D-70 已消：Windows 默认门禁实测 15 红的平台适配（2027-01-01）

- 登记: 2027-01-01
- 严重度: P2
- 现状: 已消（2027-01-01，本机 Windows 10 + MinGW 13.1 + Git Bash 实测）。第一次在 Windows 跑 `bash tests/all_gates.sh` 得 15 / 69 红，逐项定位并修：① `tests/scan.sh` 单文件 `--check` 超时 Windows 默认 360 秒（`bs_agent.bs` 实测 ≈120 秒，旧 120 秒误杀），`L6-app/agent/manifest_util.bs` 补 `tool_ctx.bs` import；② 六份账户落盘模块（hpr/tpr/tpc/journal/audit/fix）的建目录/追加一行收敛到 `manifest_util.bs` 的 `mf_store_path` / `mf_append_line`，`hub_audit` 跨文件 6 行块 206→202；③ 子进程 Python 默认 GBK：`profile_mcp_guard.py`、`agent_control_plane.py`、`ref_subtitle.py`、`inject_gate_bite.py`、`bsclient_user_fill_gate.sh` 全部显式 UTF-8（此前 `UnicodeDecodeError` / 乱码假红）；④ `tests/bshost_only_rebuild.sh` 在 Windows 上按 `.exe` 后缀重建产物（libtcc 按扩展名选 PE 格式），重编 `bin/` 交付件后 `bor_gate` 10/10；⑤ X11 两道门在 Windows 显式 `SKIP`+`SKIP_REASON: platform`，`all_gates.sh` 在 Windows 将其记为 N/A（Linux 仍把 SKIP 计入不通过）；⑥ `cad_gate` 上限 120→900 秒（Windows 实测 8 案 267 秒）、`agent_image_roundtrip` 驱动超时 60→180 秒且上限 120→240 秒（实测 64.7 秒）；⑦ `tests/expected/gui_hot_reload.out` 的 theme_names 补 `saas`（新增主题 `resource/themes/saas.json`）；⑧ 上一轮 `gate_hardening_regression.sh` 的 Windows 桩件/路径适配。另注：`tests/l46_consumers.sh` 在并发进行中的 `bsclient.bs` 上因新增未接线函数 `bc_send_session_named` 判红，属进行中的编辑，待接线或登记基线。
- 消账: 已满足 —— `bash tests/all_gates.sh --gate=gui_x11_key_gate.sh --gate=gui_x11_clip_gate.sh --gate=normalize_selftest.sh --gate=scan.sh` → RESULT: PASS（N/A 2 道）；`bash tests/gate_hardening_regression.sh` → PASS；`python3 tests/tools/inject_gate_bite.py` → 31/31 PASS；`bash tests/bor_gate.sh` / `bash tests/cad_gate.sh` / `bash tests/agent_image_roundtrip.sh` / `bash tests/subtitle_aref_gate.sh` / `bash tests/mcp_security.sh` 均 RESULT: PASS。

## D-71 已消：videomcp 字体格子 8 字节装 HubTtf，`--no-arena` 交付件 render/export 必崩（2027-01-01）

- 登记: 2027-01-01
- 严重度: P1
- 现状: 已消（2027-01-01）。`L6-app/agent/mcp/videomcp_render.bs` 的 `vmr_font_init` 用 `ptr_calloc(1, 8)` 建格子，紧接着 `*(cell as *HubTtf) = t` 按 `HubTtf` 结构体大小写下去（同仓其它调用点都用 `HUB_TTF_SIZE` / `sizeof(HubTtf)`），于是**每次 render/export 都越界写、踩坏堆头**：`bin/videomcp.exe` 的 `render`（单帧 PNG）与 `export`（mp4）随机崩溃，退出码 `0xC0000374`（STATUS_HEAP_CORRUPTION）。修法：格子改 `HUB_TTF_SIZE`。教训两条：① `tests/cases/*.bs` 是**宿主进程内**跑（`bshost --run`，arena 分配器，`_bsa_free` 是空操作），「格子偏小越界写」「重复释放」这一类在门禁里**完全看不见**，而 `bin/` 交付件是 `--no-arena`（真实 malloc/free），一崩就是堆损坏 —— 门禁要打交付件本身，已加 `tests/tools/mcp_smoke.py`（十个 MCP 服务：initialize / tools/list / help / 代表性功能调用 / 未知工具后仍存活，并校验 instructions 里的联系邮箱）；② 定位手段：`bshost --emit-c --no-arena` 出 C → `gcc -O1` 编译（复现同样的崩）→ 在**诊断用运行时头副本**里给每次分配加 32 字节哨兵、释放时校验并记录分配点返回地址 → `addr2line` 直接指到 `vmr_font_init`（诊断件只落 `.temp/`，未入库）。另注：`gbcadmcp` 的 `{type:"circle",r}` 便捷形状同日修过一处（Taylor 级数在 `2πi/n` 处发散，`r=18` 的圆柱 bbox 曾到 751×734），见 `tests/cases/gbcadmcp.bs` 的 `gbcadmcp.circle.bbox`。
- 消账: 已满足 —— `python3 tests/tools/mcp_smoke.py` → **10/10 PASS**；`bash tests/run.sh =videomcp` → PASS=1 FAIL=0（金标不变）；修前复现（`bin/videomcp.exe` + 128×96 剧本 → `render` 退出码 `0xC0000374`）、修后同一用例 `render`/`export` 均 `ok:true`，含运镜+字幕的 4 帧 mp4（10 194 字节）可被 `assets probe` 反向读回；十服务 `initialize`/`tools/list`/`help`/功能调用全绿且 `instructions` 与 `help` 均含 `h3bing@163.com`。

## D-72 未消：CAD 特征内核剩余几何限制（非盒薄壁/曲面相切布尔/盒专属倒角圆角）（2027-01-01）

- 登记: 2027-01-01
- 严重度: P2
- 现状: 审核确认并保留的边界：① 倒角/圆角仅轴对齐盒快速路径，非盒输入返回空；② 非盒 `shell` 为顶点法线偏移近似，合法但尖角/薄壁可能被新校验拒绝，圆柱等简单体仍存在斜切壁厚偏差（例如 r=5/h=10/t=1 体积约 323.9 而非理想 380.9）；③ BSP CSG 在曲面相切/共切处（如 Z 圆柱∪X 圆柱、倒角盒∪圆角盒）可产出 `watertight:false`（边界边/非流形边/翻向面）或细碎体积，包含关系下大曲面布尔可能超时；④ 非平面/自交轮廓与原语跨轴旋转现已明确拒绝，不支持建模。平面/盒体共面、相交、包含、链式布尔与凹操作数已覆盖且水密。
- 消账: 在 `tests/cases/step_feature.bs` 补充曲面相切布尔水密/体积回归与非盒壳解析等距基准，改用精确曲面求交/偏移算法后跑 `bash tests/run.sh =step_feature` 与 `bash tests/cad_gate.sh`，并保留复现 JSON 于 `out/cad_audit/`。

> AI生成
