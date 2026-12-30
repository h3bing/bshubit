# 量化审计目标与全项目审计（2026-12-29）

> 依据本次会话确认的六条原则，把"审计"从"人读代码"变成**可复算的指标 + 目标值 + 现状值**。
> 每条指标都给一条命令；命令能重跑，读数才不是观点。
> 审计顺序固定为 **A 外部依赖 → B 语法 → C 运行时 → D hub**：上层指标依赖下层稳定，反过来审计会被下层噪声淹没。
>
> 图例：✅ 达标 · ⚠️ 未达标但已登记/可排期 · ❌ 违反硬不变式（必须修）。
> 本文件是**目标与现状的快照**；现状随代码变，复算命令是唯一真相。

---

## 0. 一句话结论

| 面 | 得分 | 判断 |
|---|---|---|
| **A 外部依赖** | **6/6 = 100%** | 运行时只依赖 libc/libm；测试期可选裁判依赖已隔离 |
| **B 语法特性** | **7/8 = 87.5%** | 关键字/类型/迁移别名全部达标；错误码表仍有 3 个"登记位未实现" |
| **C 运行时** | **5/7 = 71.4%** | 223 extern（D-68、`hub_recv_timeout`、`hub_is_windows` 各加 1 个 OS 边界）、0 未使用、三道路障全绿；`hub_trust` 分支已修；22 个 BS 可化候选已逐条处置（0 个可安全迁移）；Windows 只剩 `fork`/`setsid` 两个不可实现原语 |
| **D hub 模块** | **7/8 = 87.5%** | 依赖铁律 0 违规；`@score` 100%、头注 95.0% 达标；仅 2 个占位段位未落地 |
| **合计** | **25/29 = 86.2%** | 骨架达标；剩余欠账集中在"按模块基准/占位段位/一处平台分支/错误码登记位"，不在正确性 |

---

## 1. A 外部依赖（目标：最小化）

> 原则：封闭系统；运行时只依赖 OS 基础库；构建只依赖 tcc/libtcc（zlib 已于 2026-12-29 移除）；测试期裁判依赖可选且隔离。

| ID | 指标 | 目标 | 现状 | 状态 | 复算命令 |
|---|---|---|---|---|---|
| A1 | 运行时动态库依赖 | ≤ 4（libc/libm + 平台 vdso） | **2**（`libc.so.6` `libm.so.6`；zlib 已于 2026-12-29 移除） | ✅ | `ldd bin/bshost` |
| A2 | 构建必需系统包 | ≤ 4（tcc、libtcc-dev、make） | **3**（zlib1g-dev 已移除） | ✅ | `sed -n '11,17p' DEPENDENCIES.md` |
| A3 | 非 vendored 第三方代码库 | 0（tcc 已 vendored；zlib 已从构建链移除） | **0** | ✅ | `ls -d tcc; ldd bin/bshost \| grep -v libc` |
| A4 | 测试期 Python 依赖（核心） | 0（裁判依赖只影响外部对拍，不影响核心门禁） | **0 必需**；6 个可选（PIL / pysrt / webvtt-py / lz4 / cryptography / numpy） | ✅ | `for m in PIL pysrt webvtt lz4 cryptography numpy; do python3 -c "import $m" 2>/dev/null && echo $m; done` |
| A5 | 构建期网络依赖 | 0 | **0**（Makefile 无 curl/wget） | ✅ | `grep -nE 'curl|wget' Makefile` |
| A6 | 运行时外部进程依赖 | 0（测试期 `openssl` 可选） | **0 运行时**；测试期可选 1（`openssl`；`gzip`/`curl` 已消除） | ✅ | `grep -nE 'openssl|gzip|curl' tests/*.sh \| wc -l` |

**结论**：A 面满分。风险不在"依赖多"，而在**可选裁判依赖缺失会让部分门禁假红**——`tests/deps_preflight.sh` 已把它们显式列出。

---

## 2. B BS 语法特性（目标：三零 + 最简）

> 原则：20 关键字冻结；15 基本类型；无 `if/while/for/enum/match/mut`；无隐式转换；迁移别名逐步移除。

| ID | 指标 | 目标 | 现状 | 状态 | 复算命令 |
|---|---|---|---|---|---|
| B1 | 保留关键字 | = 20（+1 上下文 `union`） | **20 / 20**（C 与 BS 两侧一致） | ✅ | `bash tests/syntax_surface.sh` |
| B2 | 基本类型 | = 15（`Ptr32` 不计） | **15** | ✅ | `sed -n '/### 3.2/,/### 3.3/p' bootcompiler/lang_spec.md` |
| B3 | EBNF 产生式 | ≤ 28（不新增语法） | **28** | ✅ | `sed -n '/^```ebnf/,/^```/p' bootcompiler/lang_spec.md \| grep -cE '^[^ ]'` |
| B4 | `mut` 生产源使用 | 0（计划 v0.2.0 移除） | **0** | ✅ | `python3 tests/tools/mut_scan.py` |
| B5 | `Ptr32` 直调 | 0（只作存储/ABI 兼容） | **0 直调**；6 处引用全在编译器类型处理 | ✅ | `git grep -n 'Ptr32' -- '*.bs' \| grep -v '^tests/'` |
| B6 | 错误码表"登记位未实现" | 0 | **3 未实现 + 1 已撤回**（E0007/E1004/E1013；E1027 撤回） | ⚠️ | `grep -nE '尚未实现|已撤回|未实现' bootcompiler/lang_spec.md` |
| B7 | 语法面门禁 | PASS | **PASS** | ✅ | `bash tests/syntax_surface.sh` |
| B8 | 规范一致性 | PASS（21/21） | **PASS 21/21** | ✅ | `bash tests/spec.sh` |

**结论**：B 面 7/8。唯一欠账是 **B6**：错误码表里 3 个"登记位"（E0007/E1004/E1013）没有实现、E1027 已撤回。它们不是运行期缺陷，但会让"错误码是稳定契约"这句话打折。建议：把未实现码移到"规划中"表，或补实现。

---

## 3. C 运行时（目标：最小化 + 跨平台）

> 原则：能 BS 就 BS；只有 OS/硬件边界留 C；平台差异只在 C `#ifdef`；默认 extern 面不膨胀。

| ID | 指标 | 目标 | 现状 | 状态 | 复算命令 |
|---|---|---|---|---|---|
| C1 | `runtime.bs` extern 总数 | ≤ 223（不新增无理由 extern） | **223**（`hub_trust_system_ca_path`、`hub_recv_timeout`、`hub_is_windows` 都是 OS 边界，有理由） | ✅ | `grep -c '^extern fn' bootcompiler/runtime.bs` |
| C2 | 平台专用 extern | 只许平台适配层调用；BS 侧无平台分支 | **28**（win 13 / x11 9 / gdi 3 / clip 2 / cursor 1）；调用者：`L4-domain/gui/*`（4）、`L6-app/gui/*`（2）；`hub_trust` 的 BS 侧分支已收进 C（D-68） | ✅ | `grep -cE '^extern fn hub_(win\|x11\|gdi\|clip\|cursor)_' bootcompiler/runtime.bs`；`git grep -lE 'hub_(win\|x11\|gdi\|clip\|cursor)_' -- '*.bs' \| grep -v tests/` |
| C3 | 未使用 extern | 0（基线为空） | **0** | ✅ | `grep -vE '^\s*(#\|$)' tests/runtime_unused_baseline.txt \| wc -l` |
| C4 | 白名单 extern | ≤ 17（每条有理由） | **17**（新增 `hub_win_root_pem_write`：C 内部调用） | ✅ | `grep -vE '^\s*(#\|$)' tests/runtime_whitelist.txt \| wc -l` |
| C5 | 可 BS 化候选 | 逐条处置（保留必须有理由） | **22/22 已处置，0 个可安全迁移**（codegen 生成 / 全局可变态 / Windows 编码语义三类硬约束；详见 `docs/RUNTIME_DEPS.md`） | ⚠️ | `bash tests/runtime_deps.sh`（含 `--names` 与台账对表） |
| C6 | 运行时三道路障 | 全 PASS | **PASS**（deps / sync / unused） | ✅ | `bash tests/runtime_deps.sh; bash tests/runtime_sync.sh; bash tests/runtime_unused_gate.sh` |
| C7 | 跨平台 | Linux + Windows 均绿；无 Windows 桩 | Linux **PASS**；Windows `run.ps1` **PASS**；只剩 `fork`/`setsid` 返回 `-1`（Windows 无此能力，`fork` 有 `hub_spawn_io` 替代）；`execvp` 已用 spawn+wait 模拟；`cond/mutex/waitpid`/`dir_is_dir` 是真实现；`epoll`/`mmap`/`shm`/`termios` BS 侧不可达（`docs/platform_stubs.md`） | ⚠️ | `bash tests/run.sh`; `powershell -File tests/run.ps1 -TempRedirect` |

**结论**：C 面 5/7。两个缺口：
- `C5`：22 个 BS 可化候选已**逐条处置**，但结论是 **0 个可安全迁移**（codegen 生成 / 需全局可变态 / Windows 编码语义）。运行时未再缩小（223），这是判断不是遗漏。
- `C7`：只剩 `fork`/`setsid` 返回 `-1`（Windows 无此能力；`fork` 有 `hub_spawn_io` 替代）。`execvp` 已用 spawn+wait 模拟，`cond/mutex/waitpid`/`dir_is_dir` 是真实现，`epoll`/`mmap`/`shm`/`termios` BS 侧不可达。
- ~~`C2`~~：**已修**（D-68，`hub_trust_system_ca_path`）。

---

## 4. D hub 模块（目标：规范化 + 通用化）

> 原则：六层依赖铁律；扩展走注册表；用 `HubSlice`/`HubIrModel`/`HubMap` 不用裸指针；头注与评分可见。

| ID | 指标 | 目标 | 现状 | 状态 | 复算命令 |
|---|---|---|---|---|---|
| D1 | 依赖违规 | 0 | **0**（`scan.sh` 380/380 干净） | ✅ | `bash tests/scan.sh` |
| D2 | 头注 8/8 完整率 | ≥ 95% | **362/381 = 95.0%** | ✅ | 见 §7 片段 |
| D3 | `@score` 覆盖率 | 100% | **381/381 = 100%** | ✅ | `python3 tests/tools/module_score.py --report` |
| D4 | 零引用函数 | ≤ 基线 372（不增长） | **343 / 基线 372** | ✅ | `python3 tests/tools/l46_idle.py --report` |
| D5 | N 变体分派注册表 | 全部走表，不写级联 | **7 个 Ops 视图 / 7 个 `find_ops`**（Backend/CompileStage/DocFormat/LlmTransport/NetProtocol/RenderTarget/Widget） | ✅ | `grep -rhoE 'view [A-Za-z]+Ops' L4-domain L5-pipe L6-app --include='*.bs' \| sort -u` |
| D6 | 占位段位（有常量无承载者） | 0 或显式标注 | **2 个占位段位**（6 行引用：`HUB_GUI_EVENTQ=1303`、`HUB_SSH_CRYPTO=412`） | ⚠️ | `grep -oE 'HUB_GUI_EVENTQ\|HUB_SSH_CRYPTO' core.bs \| sort -u` |
| D7 | 已评分模块的 S/A 比例 | ≥ 80% | **329/381 = 86.4%**（329 A + 52 B） | ✅ | `python3 tests/tools/module_score.py --report` |
| D8 | `@score` 证据一致性 | PASS | **PASS** | ✅ | `bash tests/module_score_gate.sh` |

**结论**：D 面 7/8，主要欠账只剩 D6 两个占位段位：
- `D1=0` 说明六层依赖铁律是机器检查的，不是约定；
- `D2=95.0%` 已达标（362/381，19 个模块各缺 1–2 个字段）；
- `D3=100%` 已清零（381 个模块全部有 `@score`）；剩余短板是 D6 两个占位段位；
- `D6=2 个占位段位` 需要"补承载者或显式标注"。

> **2026-12-29 逐层/逐模块复核**：上述 8 条是高层指标，未覆盖"L4 子域环 / 62 个 test-only 模块 / 精确重复 / 风格方言"。
> 展开见 [`docs/hub_audit.md`](hub_audit.md)（H1–H10 + 381 模块附录）。**H2 已于 2026-12-29 修复**（`hub_imagedoc`/`hub_timeline_render`/`hub_font_color` → gui，`tls_session_ops` → network；全量/used-only 子域 SCC 均为空），当前 **H7（@score 100%）已 ✅**，H3/H4/H5/H6/H8/H9/H10 为 ⚠️。

### D 面细化：裸 `Ptr` vs hub 规范结构（2026-12-29）

> 这是原则③"能使用 hub 规范数据结构的不要使用裸指针"的直接量。口径是 grep（含返回值/内部助手，偏保守），不是语义分析。

| 指标 | L1–L3 读数 | 说明 |
|---|---|---|
| 模块数 | **42** | `find L1-base L2-structure L3-interaction -name '*.bs' \| wc -l` |
| `fn` 总数 | **694** | `grep -rhoE '^fn [a-z_0-9]+\(' ... \| wc -l` |
| 含裸 `Ptr` 参数 | **388（56%）** | `grep -rhoE 'fn [a-z_0-9]+\([^)]*\bPtr\b[^)]*\)' ... \| wc -l` |
| 含 hub 规范结构参数 | **157（23%）** | 结构 = `HubSlice/HubMap/HubText/HubArray/HubTable/HubIrModel/...` |
| 含 TODO/未实现/stub 的模块 | **0** | 好：L1–L3 没有"半实现"模块 |

**判断**：
- 裸 `Ptr` 仍是公开 API 的**多数形态**（56%），hub 结构只有 23%。这不全是错：`hub_meta_create(key: Ptr, value: Ptr)` 这类 C 字符串入口、`dflc_*` 这类纯算法内部函数，用 `Ptr` 合理。
- 但**新代码**应优先 `HubSlice`/`HubMap`/`HubText`；存量裸 `Ptr` 应逐批迁移。
- 建议新增一道**增量门禁**（仿 `runtime_deps.sh`）：新增公开 `fn` 若参数含裸 `Ptr` 且不含任何 hub 结构，判红并要求理由；存量用基线，不追溯。

**复算命令**：
```bash
grep -rhoE 'fn [a-z_0-9]+\([^)]*\bPtr\b[^)]*\)' L1-base L2-structure L3-interaction --include='*.bs' | wc -l
grep -rhoE 'fn [a-z_0-9]+\([^)]*\bHub(Slice|Map|Text|Array|Table|IrModel|Buffer|List|Deque|Set|Tree|Heap|Path|IntMap)\b[^)]*\)' L1-base L2-structure L3-interaction --include='*.bs' | wc -l
```

---

## 5. 审计发现（按优先级）

| 优先级 | 发现 | 证据 | 建议 |
|---|---|---|---|
| ~~**P1**~~ | ~~`@score` 覆盖仅 2.6%（371 个模块未评分）~~ | **已做（2026-12-30）**：`module_score.py --init` 批量落复算值，`--check` 改为 100% 覆盖基线 | 后续改行为重评；`perf` 仍待按模块补基准 |
| ~~**P1**~~ | ~~**BS 侧平台分支 + 项目外临时路径**~~ | **已修（D-68）**：`hub_trust_system_ca_path` | `crypto_trust` PASS |
| **P2** | Windows 只剩 `fork`/`setsid` 两个不可实现原语（`exec` 已补，`cond/mutex/waitpid` 是真实现） | `docs/platform_stubs.md` | `fork` 走 `hub_spawn_io`；`setsid` 在 Windows 不适用 |
| **P1** | 无按模块性能基准，`perf` 仍以 `@complexity` 复算为主 | **373 个 perf=2、8 个 perf=1** | 给热点模块（`bscc --check`、压缩族、codec）加 bench + 上限 |
| **P2** | 错误码表 3 个"登记位未实现" | `lang_spec.md` E0007/E1004/E1013 | 移到"规划中"表或补实现 |
| **P2** | 2 个占位段位 | `core.bs` HUB_GUI_EVENTQ/HUB_SSH_CRYPTO | 补承载者或显式标"未落地" |
| ~~**P3**~~ | ~~头注 8/8 率 94.0%（23 个模块缺字段）~~ | **已做（2026-12-30）**：`hub_orc`/`hub_ssh_auth`/`hub_ssh_cipher` 补头注，`semacore` 补 `usage/complexity`；**362/381 = 95.0%** | 剩余 19 个模块各缺 1–2 个字段 |
| **P3** | 22 个"可 BS 化"运行时候选已处置，但 **0 个可安全迁移** | `docs/RUNTIME_DEPS.md` 两节；`runtime_audit.py` | 若再减：改 codegen 并重 bootstrap / 给 BS 加受控状态原语 / 升级 `hub_stat` 为 wide |

---

## 6. 复算方式（一条命令跑完静态指标）

```bash
# A 外部依赖
ldd bin/bshost
sed -n '11,17p' DEPENDENCIES.md

# B 语法
bash tests/syntax_surface.sh
bash tests/spec.sh
python3 tests/tools/mut_scan.py

# C 运行时
grep -c '^extern fn' bootcompiler/runtime.bs
bash tests/runtime_deps.sh
bash tests/runtime_sync.sh
bash tests/runtime_unused_gate.sh

# D hub
bash tests/scan.sh
python3 tests/tools/module_score.py --report
python3 tests/tools/l46_idle.py --report
bash tests/module_score_gate.sh
```

> 硬门禁（`scan.sh` / `syntax_surface.sh` / `runtime_*` / `module_score_gate.sh`）已在 `tests/all_gates.sh` 的 67 道里；
> 本文件的 A/B/C/D 指标是**目标层**，硬门禁是**判据层**，两者不重复。

---

## 7. 头注完整率的复算片段

```bash
python3 - <<'PY'
import subprocess, re
files = subprocess.check_output(['git','ls-files','*.bs'], text=True).split()
mods = [f for f in files if not f.startswith(('tests/','attic/','bootcompiler/','plans/','tmp/','.temp/'))
        and (f=='core.bs' or f.startswith(('L1-','L2-','L3-','L4-','L5-','L6-')))]
n8 = n0 = 0
for f in mods:
    fields = set(re.findall(r'^\s*#\s*@([a-z_]+):', open(f, encoding='utf-8', errors='replace').read(), re.M))
    if len(fields) >= 8: n8 += 1
    if not fields: n0 += 1
print(f"modules={len(mods)} header8={n8} header0={n0}")
PY
```

---

> AI生成
