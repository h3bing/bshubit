# 验证思路借鉴 TODO（Rattle → bshubit）

> 来源：2026-12-17 Anthropic 开源的研究预览 Rattle（Rust 风格 + 依赖类型 + `requires/ensures`
> 契约 + AnTT 证明助手，证明从 MIR 落到 x86 字节；前端明示为「被信任」）。
> 它与本项目的共同点是「为 LLM 写多数代码的时代重造语言与工具链」；不同点是本节目的：
> **我们不追求形式证明栈，只借它的证据分级与可检查性做法**。
>
> 状态口径：`TODO` / `DOING` / `DONE`。每项都要有**可执行判据**，没有判据的项不收口
> （本仓 §207 一族：清单与实现对不上 = 静默通过）。
> 本文件是计划，不是账本 —— 在落成 `gap_todo.bs` 式可编译账本或接入门禁之前，
> 它自己的读数不会因为代码变了而变红（`plans/` 不在 `scan.sh` 白名单，教训见 gap_todo 头注）。

## 优先级依据

按「不修会怎样」而不是工作量排序：证据不可见 > 正确性无差分 > 契约无断言 > 账本缺失 > 工具低效。

---

## VER-01 信任边界表（docs/trust_boundaries.md）

- **状态**：DONE（2026-12-21 首版落地）
- **要解决的问题**：仓库里有 AUDIT / DEBT / bug-index / 45 道门禁，但没有一张
  「谁被证明了、谁只是被测过、谁只是假定」的总表。Rattle 的 THREAT_MODEL 把
  proved / trusted / tested 逐项列清，这是最便宜的诚实。
- **判据**：① 每个 `bin/` 交付件、每个 extern 域、每条平台分支都在表里有归属；
  ② 每道门禁至少映射到一项；③ 表内数字带日期与取数命令。
- **后续**：加 `tests/trust_sync.sh`，把「门禁清单 ⊂ 表中映射」做成可判的。

## VER-02 IR / 编译器差分随机测试

- **状态**：DONE（首版落地并接入 `all_gates.sh` 第 46 道，2026-12-21）
- **已做**：`tests/tools/gen_bs_program.py`（确定性生成器）+ `tests/diff_fuzz.sh`
  （bscc vs bshost 比编译 rc / 运行 stdout / 运行 rc；另比 bshost 的 JIT `--run` 与原生 `-o`；
  开跑前有**灵敏度自检**：一对必然不同的程序必须被抓到，否则本门自己判红）。
  覆盖：多参数函数、分支内 return、`when/else`、`loop+break`、有界整数运算、字符串字面量输出、
  `view`（显式偏移 + 传参写回）。
  实测：门禁默认 50 种子 13.212 秒 / 上限 60 秒；**200 种子 `same=200 bad=0`，54.6 秒**。
- **还欠**（可选项，不是判据）：切片 / 字符串操作形状；夜间长跑档
  （非确定种子 + 失败时保留最小复现）。
- **要解决的问题**：现有交叉门禁是**固定语料**上 `bscc` vs `bshost` 的逐字节对比；
  固定语料只覆盖它恰好包含的形状。
- **做法**：`tests/tools/gen_bs_program.py` 生成合法子集程序（算术/分支/循环/字符串/
  结构体/切片），同一程序分别走 `bscc -o` 与 `bshost -o` 运行，比较 stdout/stderr/rc；
  再比较同一编译器 `--run`（JIT）与 `-o`（原生）两条执行路径（已有 `runpath_same.sh`
  的门禁思路，扩到随机输入）。
- **判据**：固定种子 N≥200 全一致；**灵敏度**：注入一条已知缺陷必须红（照 `gatebite_gate`
  的「量具的量具」口径）；接入 `all_gates.sh`。
- **成本**：中。先做固定种子，再谈夜间长跑。

## VER-03 契约式断言（轻量 requires/ensures）

- **状态**：DOING（2026-12-21：机制 + 3 条契约 + 门禁落地；release 零代码未达成）
- **已做**：`core.bs` 增 `CONTRACTS_ON` / `contract_require` / `contract_ensure`（违反时打印并 `trap()`，
  打印后显式 `hub_fflush`，否则 abort 会吞掉缓冲输出）；
  `hub_slice.bs` 三条契约（`slice_create` 分配非空、`slice_get` 界内结果非空、`slice_remove` len 恰好减一）；
  `tests/cases/contracts.bs` + 金标：正常操作静默、require/ensure 违反必非零退出且输出含 CONTRACT、
  越界取址的既有行为不变。`bash tests/run.sh contracts` → `PASS=1 FAIL=0`；
  `bin/bscc` 与 `bin/bshost` 两侧读数逐行一致。
- **实测否掉的一格**：`when false:` 里的契约调用**仍出现在 --emit-c 产物里**（3 处：声明、定义、调用）
  ⇒ 「release 档改 `CONTRACTS_ON=false` ⇒ 零代码」目前**不成立**，只能保证不执行、不能保证不落产物。
  要么查死代码消除为何不删常量假分支，要么接受代码体积代价。
- **还欠**：上述 DCE 一格；扩到设计草案里的 10 条；耗时增幅读数。
- **要解决的问题**：hub 与运行时函数的前置/后置条件现在只活在注释和调用方约定里。
- **做法**：在 `core.bs` 加 `CONTRACT_REQUIRE(cond, msg)` / `CONTRACT_ENSURE(...)`，
  debug 构建（或 `BS_CONTRACTS=1`）下违反即 abort，release 下展开为空；
  先给 `hub_slice` / `hub_ir` / `hub_ptr` 的 10 个承重函数加契约。
- **判据**：故意违反的契约在 debug 下 abort、release 下零代码；门禁全绿；
  契约不计入对外 API 字节。
- **成本**：中高（要动 core 与运行时宏）。

## VER-04 不安全点 / extern 账本

- **状态**：DOING（2026-12-21：extern 清点已成自检账本；裸指针不变量待做）
- **已做**：`runtime.bs` 214 条 extern 按域清点（ptr 34 / tcc 15 / win 13 / x11 9 / …）；
  已有门禁 `runtime_sync.sh`（每条 extern 有 C 定义）、`runtime_unused_gate.sh`（未登记新增判红）、
  `heapguard_gate.sh`（探针灵敏度）覆盖了「声明 ↔ 定义 ↔ 使用」这条链。
- **要解决的问题**：`bootcompiler/runtime.bs` 声明 214 个 extern（2026-12-21 实测），
  `bscc_runtime.h` 是其 C 实现；裸指针与 arena 生命周期不变量散在各模块注释里。
- **做法**：一张账本：每个 extern 域（文件/网络/内存/线程/GUI/平台）与每个裸指针热点
  登记不变量 + 最小门禁 + 归属人。可与 `runtime_unused_gate.sh` / `heapguard_gate.sh`
  的基线合并。
- **判据**：`runtime.bs` 的 extern 数与 `bscc_runtime.h` 的定义/映射数对表；
  账本内每一格至少有一条门禁或明写「无门禁（为什么）」。

## VER-05 Agent 技能包（给模型的语言手册）

- **状态**：DOING（文档首版落地 2026-12-21：`docs/agent_skill_bs.md`）
- **已做**：工作流、20 个关键字、15 种基本类型、`when/loop` 硬约束、常用运行时、本仓特有的坑
  （跨行续行 / 重名 / 标识符 127 字节 / `plans/` 不扫描 / 金标自指 / Windows 独立金标）、门禁地图、提交前清单。
- **还欠**：接进 bsAgent 的系统提示。★接线点已查清：prompt_build 的规则文本来自
  `prf_rules`（model_profile），不是静态文件 ⇒ 接线是代码改动 + 金标更新，不是拷文档。
- **要解决的问题**：`@ai_keywords/@usage` 头注释是给人看的散装信息；agent 每次都要
  `api_lookup → 猜 → 编译失败 → 重试`。
- **做法**：把 BS 语法速查、hub API 检索流程、门禁清单、常见失败模式、契约模板聚成
  一份机器可读技能（建议 `docs/agent_skill_bs.md`，格式对齐 harness 的 skill）。
- **判据**：agent 能据此在一次编译内写对 hello-world 级别的程序；列出的每个 API
  都能被 `api_lookup` 命中（不列过期名字）。

## VER-06 规范 + 多实现互证（弱化金标）

- **状态**：DOING（2026-12-21 盘点：媒体域已是这个模式，其它域仍以金标为主）
- **现状盘点**：视频域的 `.ref`（MREF）由**独立写手/读手**产出（ffmpeg 出夹具、
  Pillow 解像素、独立 EBML 解析器取结构），被测 BS 解码器不参与金标产地；
  字幕域另有 `subtitle_aref_gate.sh`（pysrt + webvtt-py 外部裁判）。这两处已满足
  「金标退化为样例、真值来自独立实现」。
- **缺口**：文档/网络/GUI 等域的回归仍主要是 `tests/expected/*.out` 自指金标；
  跨平台还要维护 `.windows.out` 变体。
- **做法**：把媒体域的「独立裁判 + 共享 spec 用例」提炼成模板，先在一个非媒体域小范围试点。
- **判据**：同一 spec 跑 ≥2 实现 0 差异；删掉单个金标不会让覆盖面变空（spec 仍在）。

## VER-07 增量构建 / 测试影响分析

- **状态**：DOING（2026-12-21：测试影响分析首版落地；编译缓存未做）
- **已做**：`tests/impact.sh` + `tests/tools/impact_map.py`：按 import 传递闭包把改动映射到
  测试案 / 建议门禁；无静态归属的改动（数据夹具、测试工具、构建配置）进 `UNMAPPED` 段被点名，
  不静默丢弃。支持 `--run` 逐案执行。实测：`--run tests/cases/arith.bs` → `PASS=1 FAIL=0`。
- **已做（续）**：`make quick`（diff_fuzz + trust_boundaries）与 `make impact` 入口；
  `impact_map` 支持数据夹具的字面引用归属。
- **还欠**：编译缓存（按源哈希；现状 Makefile 已挂全树依赖，任何 `.bs` 改动重编全部交付件）
  —— 这是编译器级工程，不是一行 Makefile 能解决的。
- **要解决的问题**：全量 scan ≈ 4 分钟、全量回归 20+ 分钟；agent 迭代成本高。
- **做法**：① 按源文件哈希缓存 `.o`/生成的 C；② `tests/run.sh` 按改动文件集合选跑
  相关案（映射表可由 import 图生成）；③ Makefile 暴露 `make quick`。
- **判据**：无改动时重建 < 5 秒；改一个 hub 模块只跑相关案且**漏跑的案有映射依据**；
  全量入口不变。
