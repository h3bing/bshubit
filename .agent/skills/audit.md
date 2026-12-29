allowed_tools: read,api_lookup,api_detail,compile,bash
# 代码审计规范（BS / bshubit）

## 何时用
- 判断一段 BS 代码、一个 hub 模块、一次运行时/语言/挂载扩展是否违反本仓不变式。
- 需要给出「能复现、能修、能验」的审计结论，而不是风格意见。

## 不可协商的六条
1. **依赖铁律**：只允许 L6→L5→L4→L3→L2→L1；同层不成环。新增 import 前先看 `hub.md` §2.2。
2. **语法面**：20 个关键字 + 上下文 `union`；不新增语法特性（见 `lang-ext`）。
3. **运行时面**：新增 extern 必须先回答「为什么 BS 做不到」（见 `runtime-ext`）。
4. **挂载面**：扩展走注册表，不写第二串 `when` 级联（见 `hub-mount`）。
5. **书写面**：一条表达式一行；无 `&`；无隐式转换（见 `module-style`）。
6. **证据**：每条结论必须带 `文件:行` + 一条可复算命令；指不出来的写「未测」，不写「应该没问题」。

## 审计流程（按顺序，不要跳）
1. **静态扫描**：`bash tests/scan.sh`（依赖 / 幻影 API / 换行参数表）。
2. **规范一致性**：`bash tests/spec.sh`（两侧各自对上 `lang_spec.md`，抓「一起错」）。
3. **语法面**：`bash tests/syntax_surface.sh`（关键字表三方对表 + `mut` 别名 + 规范里的 20 个）。
4. **运行时面**：`bash tests/runtime_deps.sh` + `bash tests/runtime_unused_gate.sh`。
5. **单文件**：`bin/bshost <file>.bs --check --quiet`；真跑 `--run`。
6. **域回归**：`bash tests/run.sh <case>`；整道 `bash tests/all_gates.sh --gate=<gate>.sh`。

## 报告格式（每条一行）
```
[P0/P1/P2] <文件>:<行> — 违反的不变式；证据：<命令/读数>；改法：<最小改法>；验证：<门禁>
```
- **P0**：会崩 / 会静默错 / 会破坏发布（依赖反向、语法面新增、运行时新增未登记、红线被改）。
- **P1**：会让门禁假绿/假红，或让扩展者选错挂载点。
- **P2**：可读性 / 命名 / 文档漂移（不阻断）。

## 先看模块评分
审计前先读文件头的 `# @score:`（rubric 见 `docs/module_score.md`）：
- `trust=yes`（S/A）：可信任，**非必要不动**；发现新证据才升级问题。
- `trust=touch`（B）：可用，碰它时才补短板。
- `trust=fix`（C）：优先修 / 补测 / 补基准。
- `trust=experimental`（D）或**未评分**：不要依赖，先补证据。
评分与证据不一致时，以 `python3 tests/tools/module_score.py --module <path>` 的复算为准。

## 红线（违反即停）
- 不许改 `tests/expected/**` 来让门禁变绿；改行为要重 bless，并说清「为什么新金标是对的」。
- 不许放宽门禁、删判据、把红门改成 `SKIP`。
- 不许改 `bootcompiler/**`（C 引导器已冻结，只修安全缺陷）。
- 不许把「没跑过」写成「通过」；`RESULT: SKIP` 不是绿。
