# 第三方评估与修复报告（2026-11-16）

> 对象：`gitee.com/h3bing/bshubit`（ByteStream Hub）工作区快照，基线提交 `62df6b0`。
> 方法：从零构建 → 跑它自己的门禁 → 用 ASan / `-fstack-usage` / 限制栈大小做压力测试 →
> 修 → 用同一批命令复验。
> 口径：**每条结论都带一个能复算的数或一条可重跑的命令**；测不出来的写「未测」。
> ★2026-12-20 更正（不改正文其余结论）：本文原写「无浮点」有误 —— BS **有** `F32`/`F64`
> （`bootcompiler/lang_spec.md:164-165,182`，编译器亦实现），真正收窄的是**隐式转换**：
> 浮点与整数/布尔之间必须显式 `as`，浮点→整数溢出为 UB。正文该处已就地改写。

---

## 一、事实基线

| 项 | 读数 | 复现 |
|---|---|---|
| 提交 | 137 个，2026-09-24 → 2026-11-11 | `git log --oneline \| wc -l` |
| 作者 | 133/137 署名 `root`，另 4 个为 `bshubit`/`周志强` | `git log --format='%an' \| sort \| uniq -c` |
| 库代码 | 224 个 `.bs`，101,113 行（L1–L6 + `core.bs`） | `find L1-base … -name '*.bs' \| xargs cat \| wc -l` |
| 引导器 | C 10,042 行（`compiler.c` + 两个头文件） | `wc -l bootcompiler/*.[ch]` |
| 测试 | 245 个金标案；`tests/` 下 `.bs` 共 100,813 行；36 个 `.sh`、131 个 `.py` | `ls tests/cases/*.bs \| wc -l` |
| 门禁 | 默认 22 道（约 15 分钟），`--full` 另加 3 道（小时级） | `tests/all_gates.sh` 头部 |
| 静态扫描 | 221 个文件，221 干净，0 错误（37 秒） | `bash tests/scan.sh` |
| 离线回归 | 范围 271 件 = 238 PASS + 33 SKIP（修复后） | `bash tests/run.sh` |
| 文档 | README 225,684 B / `bug.md` 1,956,116 B / `ARCH_REVIEW.md` 81,724 B | `ls -l` |
| 注释与空行 | 库代码 23.5% | `awk` 统计 |
| CI | **无**（无 `.github/`、`.gitlab-ci.yml`、Jenkinsfile 等） | `ls -a` |
| 许可证 | MIT | `LICENSE` |

库代码与测试代码体量接近 **1:1**（10.1 万行 vs 10.1 万行），这在同类项目里是罕见比例，
也是这个项目最值得肯定的工程事实之一——它不是「写完就算」，而是把每一条约束都写成了可执行的判据。

---

## 二、做对了什么

1. **语言取舍自洽，而且能反推出原因。** 没有 `if/while/for`（只有 `when`/`loop`）、
   结构体显式偏移（`view X: f: T @ off`）、零隐式转换（**含浮点**：F32/F64 存在，但与整数/布尔之间一律显式 `as`）——这些不是口味，
   是「让生成代码的模型少踩坑」这一根因的直接产物。换一个根因，这些设计会立刻塌成偏好。
2. **诊断带改法。** 错误信息不只说「哪里错」，还说「改成什么」（`[E1005] … 幻影 API 改法：…`）。
   对「主体是大模型」这一前提，这比错误码本身更有价值。
3. **用差分测试给自举兜底。** 同一份语言有两份实现（C 引导器 + `.bs` 自举编译器），
   `lexer_cross` / `parser_cross` / `sema_cross` 逐文件比对退出码 + stderr + stdout 全文。
   本轮改编译器时，这三道门禁确实在起作用（每次都重跑）。
4. **门禁被审计过，而且审计结果写回了仓库。** `scan.sh` 曾经是一道「不可能红」的门
   （没有按判据退出、`BSCC=/bin/true` 也能读出 `216/216/0`），仓库自己记录了这次事故并修好了它。
   愿意给自己的门禁打假，是成熟度信号。
5. **金标回归真的能抓到东西。** 本轮三个「本来红」的案子（时序、lz4、PKI）都不是
   实现坏了，而是**测试对环境做了未声明的假设**——这恰恰说明测试确实在跑真实路径。
6. **自举定点可验证。** `bin/bshost` 由 `bin/bscc` 重新编译后字节一致，固定点不是口号。

---

## 三、问题与风险（按严重度）

### P0 — 没有 CI

22 道门禁约 15 分钟、`--full` 三道以小时计，而仓库里没有任何自动化触发。
所有「全绿」都是人手跑出来的，靠的是一位作者的自律。一旦作者离开一周，
回归就会静默腐烂。这是当前**最大的结构性风险**，也是最容易补的一项。
本轮补了 `.githooks/pre-push`（第 18 条）作为本机兜底，但它不是 CI：
不覆盖异地/定时/全量，且 `git push --no-verify` 一次就能绕过 —— **P0 结论不变**。

> **★ 2026-11-16 已处理。** 补了 `.workflow/MasterPipeline.yml`（push 到 master 跑快档）
> 与 `.workflow/FullPipeline.yml`（每天 03:00 跑全量），判定逻辑收在 `tests/ci.sh`
> （`make ci` 可本地复现）。快档实测 40.6 秒全绿；失败路径实测：注入一个坏 `.bs` 后
> `ci.sh` 退出码 1 且**停在 scan 那一步**、不继续跑后续门禁。
> 本机 `pre-push` 钩子保留为互补层（更快、推送前就拦）。

### P1 — 两份实现只靠差分耦合

C 引导器与 `.bs` 自举编译器共享语言规范，但不共享实现，耦合它们的只有差分测试。
差分能抓「两边不一致」，抓不到「两边一起错」。本轮修的 4 个内存安全缺陷全部在 C 侧，
BS 侧根本没有对应代码——这类缺陷差分永远看不见。`ARCH_REVIEW.md` 自己把这条列为「缺口 B」，
判断准确，但至今未闭合。

### P1 — 测试对运行环境有未声明的假设

本轮三次红全是环境假设：

- `lz4_bzip2_roundtrip` 依赖 Python `lz4`（未安装时直接 ModuleNotFoundError）；
- `tls_net_con` 的夹具生成依赖 `cryptography`，且新版（≥42）**拒绝 SHA-1 签名**；
- `agent_ui_stream` 用忙等「空转 2,000,000 轮 ≈ 1 秒」，实测每轮 18 ns ⇒ 只有 37 ms，
  守卫把被测的 60 ms 等待一起掐断了。

前两个是依赖未声明，第三个是**用轮数近似时间**。三者都已修（见第四节）。

### P2 — 核心指标仍不可证伪

`bench.sh` 的 live 档缺环境变量就跳过、且不判失败；`ARCH_REVIEW.md` 把它列为「缺口 A」，
到今天仍未变。也就是说「BS 语言为生成成功率服务」这句主张，在门禁里没有对应的测量。

### P2 — 文档规模失控

`bug.md` 单文件 21,616 行 / 1.9 MB，`README.md` 1,312 行 / 225 KB（大量千字符级长行），
`ARCH_REVIEW.md` 532 行 / 81 KB。内容质量不低，但**单文件 2 MB 的缺陷账本**无法被新读者使用，
也无法被 diff 审阅。信息密度高 ≠ 可读。

### P2 — 解析栈预算（已修，但值得记）

`CompilerContext` 内嵌 `ViewTable`（1024 × 64 个字段）≈ **2.1 MB**。
它被放在两处**栈上**（主编译的 `rt_ctx`、每个 import 的 `import_ctx`），
叠加后 **2 MB 栈**的进程在**任何带 import 的输入上**都会 SIGSEGV（实测 `hub_binary.bs`：
旧二进制 rc=139，3 MB 栈才恢复），与输入内容无关；Windows 主线程默认栈只有 1 MB。
详见第四节第 6 条。

### P3 — 一次性进程的泄漏

`bin/bscc-asan hub_text.bs --check` 报 **2035 次分配 / 566 KB 未释放**：
token 与 AST 基本不回收。批处理编译器跑完即退，危害有限，但这是一笔明账。
清账需要给 AST 一套完整 teardown，属独立工程，本轮**未修**（已在 `Makefile` 注明）。

### P3 — 时间源用墙上时钟（已修）

`dt_now_ms()` 基于 `CLOCK_REALTIME`。用它算间隔，遇到 NTP 校时/手动改表会得到负值或跳变。
本轮补了单调时钟一族并切换了所有**间隔**用途（见第四节第 16 条）；
`dt_now_ms()` 仍保留墙上语义——时间戳要能和外部对表，这一条不该改。
「改表后间隔不为负」无法在本机复现（需要 `CAP_SYS_TIME`），故**未测**，只做了代码审阅。

### P3 — 33 个跳过件

`run.sh` 报 271 件、其中 33 件因缺环境/活服务跳过。这些是有意分类，不是欠账，
但「271 案」读起来比「238 案实际通过」大，引用时应写清分母。

---

## 四、本轮修复（18 项）

### A. 内存安全（全部由 ASan 抓到并复验）

| # | 缺陷 | 证据 | 修法 |
|---|---|---|---|
| 1 | `bscc_config_str` 对已关闭的 `FILE*` 再 `fclose` | ASan use-after-free | 删除多余 `fclose` |
| 2 | 默认输出路径把 `out_buf` 声明在 `if` 块内，出块后仍被读 | ASan stack-use-after-scope | 提升到分支作用域；顺带处理路径过长 |
| 3 | 诊断提示用 `strcat` 拼字段名，120 字段的 view 打穿 1 KB 栈缓冲 | ASan stack-buffer-overflow | 新增 `diag_strcat`，12 处全部有界 |
| 4 | `bscc --emit-c out.c`（漏写源文件）→ `strdup(NULL)` | 实测 SIGSEGV，现 rc=1 + 用法 | `main` 与 `bscc_compile` 双守卫 |

### B. 递归与栈预算

| # | 缺陷 | 证据 | 修法 |
|---|---|---|---|
| 5 | 5000 层括号 / 400 层块 → C 栈打穿 | 修复前 SIGSEGV | 加 `[E1006]`/`[E1007]` 护栏；上限按 `RLIMIT_STACK` **自适应**（8 MB→128 层，2 MB→32 层），ASan 档单独收紧 |
| 6 | `CompilerContext`（≈2.1 MB）在两处栈上实例化 | `-fstack-usage`：`bscc_compile` 帧 **2,178,272 B**；2 MB 栈下带 import 的文件 SIGSEGV（旧二进制 rc=139） | 两处改 `calloc` 上堆；`gen_forward_declarations` 的 1 MB 名字表改 `static`。修后 `bscc_compile` 帧 **34,272 B**、全文件最大帧 34,272 B；2 MB 栈下同一文件 `rc=0`、130 层嵌套得到干净的 E1006 |

### C. CLI 与构建可移植性

| # | 缺陷 | 证据 | 修法 |
|---|---|---|---|
| 7 | `--backend gcc/cc` 是死选项（`(void)backend`） | 换后端后产物无差别 | 真正调用外部编译器；失败给出可操作提示 |
| 8 | libtcc `.a` 写死 `/usr/lib/x86_64-linux-gnu/`；不探测 tcc sysinclude | 非 Debian/非 x86 直接失败 | 多架构路径探测；`tcc_set_lib_path` 探测；删掉从未展开的死宏 `TCC_LIB` |
| 9 | Makefile 依赖硬编码、没有 bootstrap、没有 ASan 档 | 从零 `make` 失败 | 重写：`all/bootstrap/test/gates/asan/clean`，头部写明 apt 与 Python 依赖 |

### D. 门禁与测试自身

| # | 缺陷 | 证据 | 修法 |
|---|---|---|---|
| 10 | `scan.sh` 默认清单漏掉 `L5-pipe` | L5 只被 L6 import 闭包间接覆盖 | 纳入默认清单（221 个文件全扫） |
| 11 | `agent_ui_stream` 用轮数当时间 | 2,000,000 轮实测 37 ms，60 ms 等待被掐断 | 改为 `hub_sleep_ms` 循环，轮数上限只防时钟坏掉 |
| 12 | `pki_gen.py` 在新版 `cryptography` 上直接抛 `UnsupportedAlgorithm` | 实测 OpenSSL 3 策略拒绝 SHA-1 | 仅 `--pem-out` 允许跳过该夹具；`--emit/chain/report` 照旧报错 |
| 13 | 测试依赖未声明 | 新机器三处红 | `Makefile` 头部写明 `python3-cryptography`、`python3-lz4` |
| 14 | `make` 只产出 3 个二进制，而定点门禁检查 4 个 | 干净构建后 `bshost_only_rebuild.sh` 报 `ok=5 fail=2` | `bootstrap` 补 `bin/bsagent`、`bin/bsclientgui` 目标，`clean` 同步 |
| 15 | 定点脚本把「文件不存在」当「字节不一致」 | 缺件时打印 20 行 `od` diff | 缺件单独报「这是没构建不是不一致（先 make）」 |

### E. 运行时与回归闭环

| # | 缺陷 | 证据 | 修法 |
|---|---|---|---|
| 16 | 间隔计算用墙上时钟 | `dt_start`/`dt_elapsed` 基于 `CLOCK_REALTIME`；校时即得负值或跳小时 | 新增 `hub_time_mono_ms/micros`（`CLOCK_MONOTONIC`）→ `dt_mono_ms/micros`；`dt_start`/`dt_elapsed*` 与 `ui_stream` 时间窗、`agent_ui_stream` 夹具全部改用单调钟；`dt_now_ms` 保留墙上语义 |
| 17 | 崩溃类修复没有回归看守 | 4 个内存缺陷修完只做过一次性复验，下一轮改坏无人知 | 新增 `tests/compiler_robustness.sh`：深括号 5000 / 深块 400 / 漏写源文件 / 120 字段 view / ASan 复跑 / 2 MB 栈带 import / 正常文件对照，判据是「**退出码不是信号** + 诊断含关键字」，已进 `make test` |
| 18 | 没有任何自动化触发（P0） | 22 道门禁全靠人跑 | `.githooks/pre-push` + `make hooks`：push 前跑 `scan` + 健壮性（实测 37.8 秒），`BSHUBIT_HOOK_FULL=1` 加跑金标回归。**这不等于 CI**——它只挡在推送这一端，绕过 `--no-verify` 即失效；P0 仍未闭合 |

**修复后的验证**（同一台机、默认 8 MB 栈）：

- `make clean && make`：**1.9 秒**，`bscc` / `bshost` / `bslsp` / `bsagent` / `bsclientgui` 全部重建；
- `bash tests/scan.sh` → `files=221 clean=221 total_errors=0`；
- `bash tests/run.sh` → `SCOPE=271（PASS 238 + FAIL 0 + SKIPPED 33 = 271 ✓）`，退出码 0，**10 分 11 秒**；
- `make asan` + `ASAN_OPTIONS=detect_leaks=0 bin/bscc-asan …`：正常文件、带 import 的文件、
  生成并运行可执行文件，均无 ASan 报告；同一份 120 字段夹具在 HEAD 的 ASan 构建上报
  `stack-buffer-overflow @ check_expr:2476`，修后只报诊断；
- 小栈复验：`ulimit -s 2048` 下旧二进制 SIGSEGV、新二进制 `rc=0`；
  130 层嵌套在 2/3/4/8 MB 栈下全部是 `E1006`，无崩溃；
- 定点：`bash tests/bshost_only_rebuild.sh` → `ok=7 fail=0`（四个交付物逐字节一致 + 二级定点稳定）；
- 健壮性：`bash tests/compiler_robustness.sh` → `PASS=7 FAIL=0 SKIP=0`；
  其中 ASan 档复跑 120 字段夹具无 `AddressSanitizer` 报告，2 MB 栈带 import 文件 `rc=0`；
- 钩子：`make hooks` 后直接执行 `.githooks/pre-push` → 37.8 秒，`scan` 221/221 + 健壮性 7/7；
- 运行时同步：`bash tests/runtime_sync.sh` → PASS（`hub_time_mono_ms/micros` 两侧声明与实现一一对应）；
- 门禁：`bash tests/all_gates.sh` 的读数见文末「门禁读数」。

---

## 五、尚未修复（建议按此顺序）

1. **加远端 CI**（成本最低、收益最大）。本地 pre-push 已能挡一道，但它挡不住
   「直接 `--no-verify`」「只在别人机器上注册」「定时跑 `--full`」。至少跑
   `scan` + `run` + 三道交叉门禁；`--full` 三道放 nightly。仓库在 gitee，可用 Gitee Go 或任意 runner。
2. **让 bench live 档进门禁**：缺 env 记 SKIP 但要有一道「上周跑过」的时效检查，
   否则核心主张永远无法被证伪。
3. **给 AST/token 加 teardown**，让 `make asan` 在 `detect_leaks=1` 下也能绿。
4. **拆分 `bug.md`**：按主题或按季度拆文件 + 一个索引；单文件 2 MB 已经不可维护。
5. **收敛双实现**：短期把 C 侧作为「参考实现」冻结、只修安全；长期考虑用 `.bs` 单实现 +
   一个极小的 C 启动器，把「两份实现」降为「一份实现 + 一份引导」。

---

## 六、结论

**这是一个野心、纪律与风险都很突出的项目。**

- 它真的把「给大模型用的语言」当成一个工程问题来做：诊断带改法、无隐式转换、
  显式偏移、双实现差分、自举定点、金标回归、门禁自审。这套东西在个人项目里极少见。
- 它的主要短板不是「写得差」，而是**自动化不足 + 双实现耦合 + 文档不可读**：
  三件事都不影响它今天能跑，但都决定了它能不能被别人接住。
- 本轮修掉的 18 项里，4 项是内存安全（任意输入可触发崩溃）、2 项是栈预算
  （小栈环境下必然崩溃）、3 项是构建/路径可移植性、1 项是门禁覆盖缺口、5 项是测试自身，
  3 项是运行时与回归闭环（单调时钟、崩溃回归、推送前钩子）。
  这些都是**可复现、可验证**的缺陷，不是风格意见。

**适用场景**：语言/编译器研究、LLM 代码生成实验、教学与自举实践。
**不建议**：未经 CI 与独立复现就直接用于生产。

一句话：**方向对、证据意识强、工程闭环还差最后一公里——那一公里是远端的自动化；
本轮只在本机修了半公里（pre-push 钩子），`--no-verify` 一次就能绕过去。**

---

## 附：门禁读数（2026-11-16 本机）

`bash tests/all_gates.sh`（默认 22 道）：

```
全部 22 道门禁通过
RESULT: PASS
逐道耗时合计 412.755s / 全程 412.850s（聚合器自身 +0.095s；整脚本 414.383s）
最慢三道：语义交叉 216.234s · 压缩族 98.875s · 静态扫描 38.258s
上限：22 道各有一道，相加 3840s = 最坏墙钟；实测用掉 12.0%
```

同树复跑：`scan` 221/221/0、`run.sh` **238/0/33（271 件守恒，10 分 11 秒）**、
`bshost_only_rebuild` 7/0、`errors.sh` 两侧各 10/0。
**全绿是在本机（4 核、gcc、默认 8 MB 栈）上取得的**；
`--full` 三道（小时级）本轮未跑，故「全语料级差分」明确列为**未测**。