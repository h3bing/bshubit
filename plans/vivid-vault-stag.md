# BS 编程智能体设计（bshubit L6-app/agent）— 数据结构与框架先行

## Context

> ★**时效（2026-12-14 补）**：本文是 agent 立项时的设计快照，下面「G3 45.5k LOC / 全库无 AES、SHA-256、HMAC、RSA、大数 / G3 目录不是 git 仓库」等是**当时**的事实，不再代表现状。现行规模与能力见根 `README.md`：本仓库已是 git 仓库，密码学、TLS、GUI 等均已大幅推进。

目标：把 `L6-app/agent/` 的四动词空骨架升级为可长期在线的**编程智能体**（12 条需求），并且**后续模块主要由 agent 自己实现**。

三代代码并存，`bshubit` 是唯一现役落地目标：

| 代际 | 位置 | 体量 | 角色 |
|------|------|------|------|
| G1 | `/root/ByteStream` | lib/hub 96k + agent 19.9k LOC | 素材库：`cryptoext.bs`(4899L)、`net/tls.bs`(1812L)、`orchestrator.bs`、`code_kb.bs`、`acp_interact.bs` |
| G2 | `/root/bshub` | agent 2791L | 素材库：`prompt_adapt.bs`（模型档案+教训闭环，需求 5 最佳语义蓝本）、`verify.bs`、`hub_mount.bs`、`task_queue.bs` |
| G3 | `/root/bshubit` | 45.5k LOC，六层，IR+三支柱已收口 | **落地目标** |

本机事实（决定设计边界）：4 vCPU / 3 GB RAM / **无 GPU**；G3 无 `execve`/`dup2` 但有 `hub_system`；`bscc` 已支持 `--json-errors`（compiler.c:5561）；G3 全库无 AES/SHA-256/HMAC/RSA/大数（`bug.md` 4.5 记为独立密码学专项）；G3 目录不是 git 仓库。

## 一、边界声明（本计划不做的事）

1. **不动编译器与语言**：`bootcompiler/**`（compiler.c / bscc_runtime.h / runtime.bs 的 extern 面）视为只读。需要新能力时在 `.bs` 层用既有原语组合解决（例：子进程输出捕获 = `hub_system` + `sh -c '… > tmpfile 2>&1'` + 读文件，老版 compile_tool 正是此形）。确实需要后端新增 extern 时，写入 `bug.md` 的向底层请求单，不自行改 C。
2. **不采纳 Code2LoRA + LoRAX**（需求 11）：本机无 GPU 跑不了 LoRAX；超网络适配器对「精确函数签名」召回不稳，而 BS 零隐式转换、签名一字之差即编译失败；仓库天天变、适配器天天过期；权重注入服务不了代码审查。G1 的实证反向支持检索路线：CKB 词法检索 + 12KB 上限即可（KB-on 时 `json_get_string` 1 次编译收敛，KB-off 需 2 次）；G1 那份 4352 条签名、3 万+ token 的 `api_reference.md` 只能切块进 RAG —— 这正是「一次性全量提交不现实」的实证。
3. **不考虑向后兼容**：G3 是新仓库，视图布局、注册表形状、错误码、文件 schema 均可随时重构；旧码的形状一律不继承，只继承**语义**。
4. **不直搬旧代码**（详见第六节移植纪律）。
5. **G1 的 79 工具 / 10 角色 / supervisor-peer 多智能体spawn / episodic 记忆 / 常驻任务树** —— 明确否决，不重新引入。

## 二、设计基线：参考而不受牵制

**继承其语义（已被验证有效）**：工具循环里保留 assistant 原始 `tool_calls` 数组回填（DeepSeek 系要求）；工具结果截断上限；编译成功即短路退出；「内存编译通过后才落盘」；子进程隔离（`ulimit` + `timeout`）；结构化错误 + 每错误码建议；`bug:<码> = count|fix=<上次生效修法>` 记忆；词法检索 + 依赖扩展 + 体积上限注入；入库三门禁 + 退化覆盖保护；模型画像必须有消费者；cwd 边界内自动放行写操作。

**否决其形状（历史包袱）**：prompt-only 规则（必须代码校验）；模块级可变全局（G2 `let pa_model: string = null`）；`bsrt_*`/`HubJsonValue` 旧 ABI；`as Ptr32` 回调（G3 已清零，禁止回流）；只写不读的画像文件；权限审批超时自动放行（G1 实际 15s 放行且与注释的 60s 不符 → 本设计**超时即拒**）。

**G3 `bug.md` 已记录的坑，直接约束本设计**：
- **3.4【未修复】经函数指针返回聚合类型编译失败** → 一切 `fn` 回调字段与出参一律返回 `Ptr` 或标量，**永不返回视图结构体**（工具、transport、审批回调同此约束）。
- 3.3 视图直转指针返回 → 堆拷贝 out 单元；3.1 视图不参与空比较；3.5 数值字面量不当指针。
- 4.1「TLS 函数名漂移」等 6 起幻影 API 事故 → 纪律：**任何跨模块调用前先全项目检索确认签名存在**，禁按记忆写 API（这条同时是需求 11 的反面教材：模型也会犯同样的幻影调用，所以必须有编译器当裁判）。

## 三、框架总览

```
ACP(JSON-RPC) 帧 ──▶ agent_host.bs ──▶ session.bs ──▶ orchestrator.bs（外循环）
                                                │
              prompt_build.bs ◀─────────────────┤ 合成提示（L0地图+画像规则+技能+记忆+种子）
              ckb/index.bs   ◀── api_lookup ────┤
              memory/store.bs◀── bug 召回 ───────┤
                                                ▼
                                    llm/provider.bs ──▶ LlmTransportOps 表
                                                          ├ "http"   （P1，127.0.0.1 mock/本地 ollama）
                                                          ├ "https"  （P2，真 TLS）
                                                          └ "relay"  （止损退路）
                                                ▼
                                        tool_calls ──▶ tools/registry.bs（唯一查找点）
                                                        ├ read/write/edit/bash/compile/api_lookup/api_detail
                                                        └ 每一次调用先过 tool_guard.bs（围栏+审批+预算）
                                                ▼
                                        产物 → compile_tool → 失败结构化回灌（内循环）
                                        成功 → tree 验证节点判定 → 收敛 → 入库/记忆更新
```

目录：

```
L6-app/agent/
  agent_host.bs  acp.bs(扩)  session.bs  orchestrator.bs  task_tree.bs
  prompt_build.bs  tool_guard.bs
  llm/{provider,transport_http,transport_https,model_profile}.bs
  tools/{registry,read,write,edit,bash,compile,api_lookup,api_detail}.bs
  ckb/index.bs   memory/store.bs
  prompts/*.md   （技能与任务模板，外置热加载）
```

## 四、数据结构总表（先定形状，后填函数体）

新 Hub 段位 **1221–1240**（1200–1220 已被 HUB_AGENT/HUB_TOOL/HUB_ACP 占；同步写入 `hub.md` 段位表）。`HubHeader` 占 0–31，故字段从 32 起，与既有视图一致。

**工具注册表**（`view AgentTool`，重构既有 1201 段位视图，按 `DocFormatOps` 五槽契约补字段）：

```
header: HubHeader @ 0    name: Ptr @ 32        description: Ptr @ 40
input_schema: Ptr @ 48   risk: U8 @ 56         approval: U8 @ 57
enabled: U8 @ 58         call_fn: fn(ctx: Ptr, input: Ptr) -> Ptr @ 64
next: Ptr @ 72                                   # SIZE 80
```
`risk`：0 只读 / 1 写 / 2 执行 / 3 出网。`approval`：0 免审 / 1 工作区内免审、越界审批 / 2 总审批。`call_fn` 返回**堆 out 单元**（受 §二 3.4 约束）。注册三件套照库惯用法：`G_TOOL_HEAD` 单例、`tool_find_ops(name) -> Ptr` 唯一查找点、未命中回 `TOOL_ERR_NOTFOUND`。

**`view ToolCtx`（1221）**：`workspace: Ptr @ 32`（账户绝对根，尾带 `/`）、`session: Ptr @ 40`、`actor: Ptr @ 48`、`budget: Ptr @ 56`、`approve_fn: fn(ctx: Ptr, what: Ptr) -> I32 @ 64`、`tmp_seq: I32 @ 72`、`out_cap: I32 @ 76`（工具输出上限，默认 4096B）。取代 G2 的模块级全局。

**`view LoopBudget`（载体视图，无 header）**：`max_turns/turns_used`、`max_compiles/compiles_used`、`max_tool_calls/tool_calls_used`、`tokens_cap/tokens_used`、`wall_ms/started_ms`、`gate_rejects`。**唯一削减点** `budget_charge(b: Ptr, kind: U8, n: I32) -> I32`，耗尽回 `BUDGET_ERR_EXHAUST`。

**会话**：`view MsgRecord`（载体：`role: U8 @ 0`、`content: Ptr @ 8`、`tool_call_id: Ptr @ 16`、`tokens: I32 @ 24`、`ts_ms: I64 @ 32`、`next: Ptr @ 40`；role 1 system/2 user/3 assistant/4 tool）；`view AgentSession`（1222：`id: Ptr @ 32`、`cwd: Ptr @ 40`、`user: Ptr @ 48`、`head: Ptr @ 56`、`tail: Ptr @ 64`、`msg_count: I32 @ 72`、`token_used: I32 @ 76`、`token_cap: I32 @ 80`、`state: U8 @ 84`、`plan: Ptr @ 88`、`next: Ptr @ 96`）。

**LLM 侧**：`view LlmRequest`（1223：`model @ 32`、`messages @ 40`、`tools @ 48`、`transport @ 56`、`max_tokens: I32 @ 64`、`stream: U8 @ 68`、`temperature: F32 @ 72`）；`view ToolCallView`（载体：`id @ 0`、`name @ 8`、`arguments @ 16`、`next @ 24`）；`view LlmResponse`（1224：`content @ 32`、`tool_calls @ 40`、`finish: U8 @ 48`、`err: I32 @ 52`、`prompt_tok: I32 @ 56`、`compl_tok: I32 @ 60`）。

**`view LlmTransportOps`（1225，注册表行）**：`name: Ptr @ 0`、`open: fn(host: Ptr, port: I32) -> Ptr @ 8`、`exchange: fn(conn: Ptr, req: Ptr, out: Ptr) -> I32 @ 16`、`close: fn(conn: Ptr) -> I32 @ 24`、`supports_tls: U8 @ 32`、`next: Ptr @ 40`。**这是把「主线」和「TLS 风险」解耦的关键接缝**：P1 只注册 `http` 行即可跑通全链路，`https` 行是后补的一行表。

**`view ModelProfile`（1226）**：`provider @ 32`、`model @ 40`、`verdict: U8 @ 48`、`pass: I32 @ 52`、`fail: I32 @ 56`、`lessons: Ptr @ 64`（≤16 条 × 256B）、`probe_ms: I64 @ 72`、`rules: Ptr @ 80`（合成后的分档规则文本）。

**任务树（需求 3）**：`view TaskNode`（载体：`id @ 0`、`title @ 8`、`deps: Ptr @ 16`、`kind: U8 @ 24`（1 action/2 produce/3 verify）、`state: U8 @ 25`、`attempts: I32 @ 28`、`produced: Ptr @ 32`、`verify_cmd: Ptr @ 40`、`verdict: U8 @ 48`、`err: Ptr @ 56`、`next: Ptr @ 64`）；`view TaskPlan`（1227：`nodes @ 32`、`count: I32 @ 40`、`valid: U8 @ 44`、`reject_reason: Ptr @ 48`）。

**`tree_validate_plan(plan, goal_kind) -> I32` 是代码校验，不是提示词**（治 G1 的 0/5）：必须含 ≥1 个 `kind=verify` 且 `verify_cmd` 含 `--check`；改动类目标必须含 ≥1 个写类工具节点；违反 → `TREE_ERR_NO_VERIFY` / `TREE_ERR_NO_WRITE` → **带理由 re-plan 一次** → 仍违反则**降级为扁平工具循环并在遥测里记 `plan_rejected`**（而非静默继续）。G1 的缺陷正是：基准跑在 `BYTESTREAM_FORCE_FLAT=1` 下，planner 与「必须含编译步骤」的校验**根本没执行**，规则只活在提示词里。

**知识索引（需求 11）**：`view CkbUnit`（载体：`kind: U8 @ 0`、`name @ 8`、`file @ 16`、`line: I32 @ 24`、`sig: Ptr @ 32`、`example: Ptr @ 40`、`scope: U16 @ 48`、`origin: U8 @ 50`、`trust: U8 @ 51`、`active: U8 @ 52`、`score: I32 @ 56`、`next: Ptr @ 64`）；`view CkbIndex`（1228：`rows @ 32`、`count: I32 @ 40`、`cap: I32 @ 44`、`version: U32 @ 48`、`scope_map: Ptr @ 56`、`dirty: U8 @ 64`）。检索打分继承 G1 `ckb_similarity` 语义（精确名 1000 / 名含问 500 / 问含名 300 / 源含问 200 / token 命中 +200 +60 / 反模式在错误上下文 ×3），**索引原料换成 G3 的头注释**（`@title/@layer/@description/@related/@ai_keywords/@usage`，G1 时代没有这套约定）→ 比 G1 更准。

**记忆（需求 6）**：`view MemEntry`（1229：`kind: U8`（BUG/FACT/PREF）、`key: Ptr`、`val: Ptr`、`count: I32`、`last_fix: Ptr`、`ts_ms: I64`）。

**统一返回载体**：`view ToolResult`（载体：`ok: U8 @ 0`、`code: I32 @ 4`、`data: Ptr @ 8`、`bytes: I32 @ 16`、`truncated: U8 @ 20`）。

**错误码家族**（一律 `0=成功 / 正=跳过 / 负=专属失败`，沿用 §五 -1..-7 阶段语义）：`TOOL_ERR_*`、`LLM_ERR_*`、`SESS_ERR_*`、`TREE_ERR_*`、`CKB_ERR_*`、`GUARD_ERR_*`、`BUDGET_ERR_*`。

## 五、磁盘 schema 与预算

| 文件 | 内容 | 预算 |
|------|------|------|
| `.agent/ckb/index.json` | CkbUnit 数组，键按字典序（确定性契约） | ~6MB / 8k 单元 |
| `.agent/sessions/<id>.json` | `{id, cwd, user, msgs[{role,content,tool_call_id,ts}], token_usage}` | 裁剪至 8K token / ≤1000 条 |
| `.agent/memory/bugs.json` | `"bug:E1005": "count=37|fix=<300B>"` | ≤1024 条 |
| `.agent/memory/facts.json` | 项目约定 | ≤256 条 |
| `.agent/profiles/<provider>__<model>.json` | ModelProfile（`__` 分隔解决 G2 遗留的同名模型跨供应商冲突） | ≤16 教训 |
| `.agent/skills/*.md` | 技能（过程性），mtime 热加载 | — |
| `.agent/telemetry/{turns,compiles}.jsonl` | 步数/编译/收敛遥测 | 追加 |
| `config/providers.json` | provider 列表（本地 + 云端 base_url/model，密钥走环境变量名，**不落盘**） | — |
| `workspace/<account>/` | 每账户一目录（需求 10），写入围栏根 | — |

## 六、移植纪律（旧码融入 hub 体系的硬规则，逐条可检）

1. 只走六层依赖：L6 只 import L1–L5；禁 `import "hub/runtime.bs"`、禁直调 `bsrt_*`。
2. 状态入 `view`（显式 `@ 偏移`，同址包 `union @ N:`）；**禁止模块级可变 `let` 全局**。
3. 回调只住 typed `fn` 字段，判空直调；`as Ptr32` 禁止回流；**回调永不返回视图结构体**（bug.md 3.4）。
4. 新增工具/格式/协议 = Ops 注册表加一行 + 唯一查找点 + 全字段 brace-init；未命中回专属负码，不落 default。
5. 出参一律 `out: Ptr` 堆 8 字节单元；禁返回借用（规范 §8.7.2）。
6. `hub_str_eq` / `slice_*` / `HubBuffer`，不手写 memcpy 循环；无插值，`+` 拼接。
7. 只有 `when/else/loop+break`；零隐式转换，`as` 必写。
8. 每个新 .bs 必带 `@title/@layer/@category/@description/@related/@ai_keywords/@usage/@complexity` 头（**同时是需求 11 的索引原料**）。
9. 命名前缀同族（`agent_*`/`tool_*`/`hub_*`），私有 `__xxx`。
10. 每步过门禁：`bshost --check` 绿 + `bscc --check --quiet` stderr 逐字节一致 + `tests/run.sh` PASS 只增不减 + 新能力配 `tests/cases` 与 `tests/expected` 逐字节断言。
11. 与既有裁决冲突时显式记裁决条目（照 codec 落 L4 / base64-png 豁免的既有格式），不默默破规。
12. 落地次序：**先出视图 + 注册表行 + 空实现 + 门禁桩**（形状先定），再填函数体。

## 七、需求 11：检索式分层注入（四层，各有预算）

- **L0 常驻能力地图 ≤1.5KB**：每模块一行「层/域 → 前缀族 → 代表动词 → 计数」，由 `ckb/index.bs` 从头注释派生。永不超预算，因为它只有 N 模块行、不是 N 千签名。
- **L1 按需检索工具**：`api_lookup(query, top_k) -> 签名行`、`api_detail(module|fn) -> 完整签名 + 一个可编译范例`。**以工具返回值进上下文，而非预置** —— 这就是「动态提供 API 列表」的落地形态，天然符合 pi-agent 形状，也天然受 `out_cap` 预算约束。
- **L2 作用域预取**：任务命中某目录时，按 `import` 图自动注入被 import 模块的函数头（G1 `ckb_search_expand` 的依赖扩展语义，保留）。
- **L3 编译器兜底**：`--json-errors` 每条带 `改法:` 与建议签名（G3 的 `tests/errors.sh` 10/10 就是为此服务），错误码触发**定向再检索**（G1 `orchestrator_err_refs` 语义）。编译器是终审，前三层只需大概率对。
- 入库门禁：G1 编译门禁 + G2 结构门禁 + G3 重名改名；`ckb_save_index` 的**退化覆盖保护**（磁盘索引健全而内存表 <1000 行时无论 force 均拒）必须移植 —— 防 AI 误写毁库。

## 八、自举路线：让 agent 自己实现后续模块

| 台阶 | 谁写代码 | 判据 / 前提 |
|------|----------|-------------|
| **A 骨架自足** | 人 | P1 完成后，agent 能独立完成 README §8.1 的模板任务：「新增一种 doc 格式」→ 自己 `api_lookup` 出 `DocFormatOps` 五槽契约 → 写 codec → 表加一行 → 编译 → 过往返逐字节门禁。这条即「agent 能造模块」的定义判据，不达标不进台阶 B |
| **B 造模块** | **agent 写、人验收** | P3/P4/P6 交给 agent。开工单 = `spec.md`（视图字段表 + 函数签名表 + 门禁断言清单），由人写或 agent 起草人审。三重收口：`bshost --check` / `tests/run.sh` 逐字节 / 人审 diff。选它们的理由：数据结构清楚、编译器能当裁判、失败可回退 |
| **C 造 agent** | agent 提交对自己源码的改动 | P5 编排增强。红线**代码化**（进 `tool_guard`，命中即 `GUARD_ERR_PROTECTED`，不是写进提示词求模型自觉）：① 不得改 `tests/expected/**`（禁止"改考卷"来通过测试）；② 不得放宽 G1/G2 门禁与 `tool_guard` 围栏自身；③ 不得改 `bootcompiler/**`（裁判不能被被审者改）。这三条同时是需求 6「哪些必须代码固化」的具体答案：**约束模型行为的规则，凡是能被违反的，一律固化为代码** |
| **D 造底座** | agent 写、向量裁判 | P2 密码学。纪律：**测试先行** —— 先由 agent 把 NIST/RFC 向量用例写成门禁（可借 G1 `tests/test_gcm_nist.bs` + `.out`、`test_x25519_nist.bs`），跑通后再实现；无向量覆盖的原语不进主线 |

**台阶 B 的硬前提**：G3 目录**不是 git 仓库**，agent 自主改码没有回滚与 diff 审查能力，需求 12 的代码审查也无从下手。→ 建议开工前先 `git init` + 基线提交（或退一步：`tool_guard` 内置 `.agent/snapshots/<seq>/` 快照-回滚）。这一步需要你点头，我不擅自建 `.git`。

**回退能力**是台阶 B/C 的安全网：任何 agent 改动都必须能被单条命令还原。

## 九、TLS / 加密攻坚（P2）：先探测、分步对拍、留止损阀

**第 0 步 = 探测，不是写码。** 用 `openssl s_client` 摸清目标端点（`/root/ByteStream/.env` 里的 `BYTESTREAM_API_URL`）实际接受什么：TLS 版本、套件（是否还有 `TLS_RSA_WITH_AES_256_GCM_SHA384` = 0x009D，G1 唯一实现的形状）、曲线（X25519 与否）、证书链深度、SNI/ALPN 要求。**据此决定实现哪条最小子集**，避免实现完发现端点不接受。

**已知陷阱清单（逐条有对策）**：

1. G1 `tls.bs` **无证书链验签**，只做主机名匹配 = 加密不认证 → 必须新写 X.509 签名校验 + 系统 CA（`/etc/ssl/certs`）+ SAN 匹配（G1 的 CN-only 对现代证书常失败）。
2. G1 `rsa_encrypt` 内部有 LE↔BE 反转 + PKCS#1 v1.5 type-2 —— 端序是自研密码学头号 bug 源 → 每个函数进出端序写进头注释，配向量测试。
3. G1 `cryptoext` 有**全局可变态 `aes_round_keys`**（:2939）→ 服务端多会话直接坏 → 移植时改显式 ctx（这也是第四节的数据形状要求）。
4. G3 无 bigint 模块，RSA-2048 modexp 的大数算术埋在 4899 行里 → 先单独定位提出，RFC 3447 向量单测。
5. TLS1.2 PRF 是 `P_SHA256` 双路 HMAC，`verify_data` 顺序敏感；握手哈希必须累积**明文**握手字节 → record 层任何拆分/合并都让它不匹配。
6. **record 层跨 recv 边界**（一次读可能半条 record / 多条粘连 / handshake 与 app data 交错）→ 必须实现「缓冲 + 按 5 字节头取长」的读环，**禁止假设一次读 = 一条记录**。自研 TLS 最常见死法。
7. ASN.1 多字节长度（>0x7F）、证书链 2–3 张各 >1KB → 固定 1KB 缓冲会截断。
8. 空 record / 16KB 上限 / renegotiation 拒绝 / `close_notify` 与 EOF 区分 / 半开超时。
9. 通配符主机名只允许最左标签且不跨标签。
10. 随机数：现有 `tls_handshake.bs:37` 用 **LCG**（`HS_RAND_SEED`），密码学不可用 → 换 `/dev/urandom` 或 `getrandom`。
11. SAL 内存归属：握手 arena 显式释放，长跑 RSS 收敛进门禁（借 `tests/bslsp_corpus.py` 的三轮收敛法）。3GB 内存下不允许缓冲只增不减。
12. 幻影 API（`bug.md` 4.1 正是 TLS 函数名漂移）→ 跨模块调用前一律全项目检索确认签名。

**未知坑的兜底结构**：① 逐原语向量门禁先行 → ② 与本机 `openssl s_server -tls1_2` 对拍（消息级可定位）→ ③ 再公网冒烟 → ④ `LlmTransportOps` 的 `"relay"` 行是**止损阀**（本机 127.0.0.1 极简 HTTPS 中继，主线永不被 TLS 卡死；这是应急，不是默认路线）→ ⑤ 时间盒：逾期即走 ④ 并把缺口记 `bug.md`。备选实现顺序也据此定：RSA-KX（无需 ECDHE/X25519，最省码）优先打通，再评估 ECDHE 补口（G3 `hub_ssh_crypto.bs` 有 X25519 ladder 但依赖全库不存在的 `fe_*`，是死桩，不可依赖）。

## 十、分阶段实施

**P0 设计收口**：本文件第四、五节落成 `L6-app/agent/README.md`；段位表补 1221–1240；`hub.md` 加裁决条目。

**P1 走通骨架（全离线，不出网）**
1. `L4-domain/system/hub_process.bs` 新增 `proc_capture(cmd: Ptr, timeout_ms: I32, memlimit_kb: I32, out: Ptr) -> I32`：**纯既有原语**（`hub_system("sh -c 'ulimit -v N; exec timeout T … > tmp 2>&1'")` + `hub_readfile` + `hub_file_delete`），零 C 改动。
2. `tools/{read,write,edit,bash}.bs` + `tools/registry.bs`：第一次真正用上 `agent_tool.bs`（**目前全库零注册者**）。
3. `llm/provider.bs` + `llm/transport_http.bs`：OpenAI 兼容请求/`tool_calls` 解析；P1 指向 `python3` 起的本地 mock（固定 tool_calls 脚本）。
4. `tools/compile_tool.bs`：走 `L5-pipe/compile_pipe.bs`（`check|c|exe|jit`）或 `proc_capture` 调 `bscc --json-errors`；结构化错误回灌；**内存编译通过才落盘**。
5. `orchestrator.bs` 最小循环 + `tool_guard.bs` + `LoopBudget`。
6. 门禁 `tests/cases/agent_loop_min.bs`：mock 下「需求→写文件→编译失败→修复→通过→落盘」逐字节可重放。

**三条 G1 断点写进 P1 验收标准**：(a) 收尾门控条件为「本轮无写/编译产物即拒绝纯叙述结束」，**不以 `compile_failures>0` 为前提**（G1 正因如此，只读轨迹 5 次调用就"正常"结束）；(b) 种子文件路径解析的分词符集必须含 `:` `(` `)`，且基准不得跑在扁平模式（G1 的 `FORCE_FLAT=1` 让被测对象绕过规划校验）；(c) 计划校验要么真跑、要么不存在，禁止 prompt-only 规则。

**P2 真 TLS**（§九）。**P3 知识底座**（§七，需求 11）。**P4 常驻服务 + 账户 + 会话**（需求 1/9/10：ACP stdio/TCP 双协议按 `initialize` 参数判别；审批**超时即拒**；`auth` + HS256 JWT 依赖 P2 的 SHA-256；`workspace/<account>/` 围栏；systemd + 看门狗 + RSS 收敛门禁）。**P5 循环强化 + 画像**（需求 3/4/5：`model_profile.bs` 按 G2 `prompt_adapt.bs` 语义重写，首调跑 bare/hint 矩阵 → verdict 分档 → `prompt_build.bs` 消费 → 每轮评判反向更新档案；re-plan 回路；同错连犯换策略；遥测）。**P6 技能/记忆分层 + 任务类型**（需求 6/12）。**P7 加固与量化**（并发多会话、取消、预算护栏、三档基准：新写 / 改代码 / 审查，**改代码档收敛必须 > 0**）。

**需求 6 的边界裁决**（你问的那个"边界"）：**代码固化** = 语言与协议不变式（零隐式转换、`as Ptr`、when/loop、回调只住 typed fn 且返回 Ptr、brace-init 全字段、堆 out 单元、错误码语义、依赖铁律）+ 一切「模型可违反的红线」（§八 台阶 C 三条）；**技能** = 过程性做法（格式约定、管道用法、审查清单、工具手册），外置 `.agent/skills/*.md` 热加载；**记忆** = 事实与历史（`bug:<码>`、项目约定、会话）；**索引** = 可重建的 API 签名，永不常驻。判据一句话：**违反必然坏事的进代码，会随经验增长的进技能或记忆，能随时重建的进索引。**

## 十一、验证

每阶段：`bin/bshost --check` 全绿 → `bash tests/run.sh`（当前 PASS=32，只增不减）→ `tests/errors.sh` 10/10 → `bash tests/scan.sh` 基线 `total_errors=48` 不增长 → 相关 `*_cross.sh` 逐字节一致。后一阶段发现前一阶段缺陷，回那一层修，不在下游打补丁（README §七）。

端到端判据（同时验需求 11 + 12 + 台阶 A）：给 agent 一个真任务「为 bshubit 新增一种 doc 格式」，要求它自己 `api_lookup` 出五槽契约 → 写 codec → 表加一行 → 编译 → 往返逐字节恒等，**全程人不写一行 BS 代码**。

## 十二、风险

1. **TLS-1.2 RSA-KX 正在退役**：可能实现完发现端点不接受 → 先探测（§九第 0 步），并保留 relay 止损阀。
2. **~4.5–5.5k LOC 密码学移植破内存安全**（无类型 `Ptr` 算术 + 全变态 + 无 GC）→ 拆模块、删全变态、向量先行、逐文件过门禁。
3. **无 `execve`/`dup2` 的执行工具表达力受限**：只能跑「跑到结束」的命令，拿不到交互式/流式子进程 → 明确边界：长驻子进程（如 bs-lsp）走既有 socket 路径，不走 bash 工具。
4. **3GB 内存 + 6MB 索引 + 进程内编译** → 索引分段加载、编译子进程 `ulimit` 隔离、RSS 三轮收敛进门禁。
5. **SAL 悬垂**（规范 §8.7.2）：agent 大量拼字符串 → 一律 `HubBuffer` 拥有 + 堆 out 单元，禁返回借用。
6. **台阶 B/C 放权过快** → 红线代码化 + 快照/回滚 + `tests/expected/**` 受保护，三者齐备才允许 agent 自改源码。
