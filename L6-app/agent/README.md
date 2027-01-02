# L6-app/agent —— 编程智能体子系统

> **状态**：P0～P7 已落地（§一～§十二），P8 界面投影 G1～G5 已落地（§十三，**G6 的像素腿未落地**）；§十四 是 Agent/Subagent/MCP/Tool 边界与迁移规划（**规划，未落地**）
> **上游**：`README.md` 总纲 §六风格规范 / §八扩展指引；`hub.md` §7.3；`AI编程范式.md` §七（agent 是核心）
> **对偶**：[`../gui/README.md`](../gui/README.md)（客户端侧形状权威）—— 接缝只在 §十三 A2UI 一处
> **约束来源**：`bootcompiler/lang_spec.clean.md`（语言规范）、`bug.md`（已知能力边界）

本目录把「四动词空骨架」升级为可长期在线的**编程智能体**。本文是形状的唯一权威来源：
视图布局、注册表行、错误码家族、磁盘 schema、内存纪律。P1～P7 的函数体已按本文落地
（各节标 **已落地** 者为现状，标 **待落地** 者为契约）；§十三 的 G1～G5 已落地；G6 的端到端案 `agent_ui_page_roundtrip` 已在（解帧 → 事件回灌，不含像素），**「headless 客户端 → 像素」那一段未落地**。§十四 是架构演进规划：现状缺口、目标边界、任务类型到编排调用的映射、P0～P4 迁移阶段；逐项施工单见 [`../../plans/agent_arch_todo.md`](../../plans/agent_arch_todo.md)。

---

## 一、类型段位（已写入 `core.bs`）

L6 智能体段原为 1200～1220，本次扩至 1200～1240：

| 段位 | 常量 | 承载视图 | 状态 |
|---|---|---|---|
| 1200 | `HUB_AGENT` | `HubAgent` | 既有 |
| 1210 | `HUB_TOOL` | `AgentTool` | 既有，**本次重构布局** |
| 1220 | `HUB_ACP` | `HubACPData` | 既有 |
| 1221 | `HUB_TOOL_CTX` | `ToolCtx` | 新增 |
| 1222 | `HUB_SESSION` | `AgentSession` | 新增 |
| 1223 | `HUB_LLM_REQUEST` | `LlmRequest` | 新增 |
| 1224 | `HUB_LLM_RESPONSE` | `LlmResponse` | 新增 |
| 1225 | `HUB_MODEL_PROFILE` | `ModelProfile` | 新增 |
| 1226 | `HUB_TASK_PLAN` | `TaskPlan` | 新增 |
| 1227 | `HUB_CKB_INDEX` | `CkbIndex` | 新增 |
| 1228 | `HUB_MEM_STORE` | `MemStore` | 新增 |
| 1229 | `HUB_ORCH_STATE` | `HubOrchState` | 新增 |
| 1230 | `HUB_TURN_RESULT` | `HubTurnResult` | 新增 |
| 1231 | `HUB_LLM_TRANSPORT` | `LlmTransportRow` | 新增（**当初漏登记**，见 bug.md §21.1） |
| 1232 | `HUB_RPC_REQ` | `RpcReq` | 新增（P4-2） |
| 1233 | `HUB_RPC_OUT` | `RpcOut` | 新增（P4-2） |
| 1234 | `HUB_AGENT_HOST` | `AgentHost` | 新增（P4-2b） |
| 1235 | `HUB_HOST_PERM` | `HostPerm` | 新增（P4-2b） |
| 1236 | `HUB_PROMPT_CTX` | `PromptCtx` | 新增（P5） |

1237～1240 **本轮已分配给 A2UI 投影并全部落地**（§十三）：

| 段位 | 常量 | 承载视图 | 状态 |
|---|---|---|---|
| 1237 | `HUB_UI_PAGE` | `UiPage` | 已落地（`ui_page.bs`，G2/G3/G4） |
| 1238 | `HUB_UI_TEMPLATE` | `UiTemplate` | 已落地（`ui_template.bs`，G2） |
| 1239 | `HUB_UI_FILL` | `UiFill` | 已落地（`ui_template.bs`，载体视图不单独建文件） |
| 1240 | `HUB_UI_STREAM` | `UiStream` | 已落地（`ui_stream.bs`，G5） |

**1241～ 目前不分配**。GUI 自己的类型不在本段：领域能力（控件/排版/主题/图标/后端）落
`L4-domain/gui/`（1001～1020），展示壳落 `L6-app/gui/`（1300～1320），
段位表与理由见 [`../gui/README.md`](../gui/README.md) §二。
一句话记法：**真相在服务端的那些（页面栈、模板、槽填充、投影节流）留在 agent 段**。

**新段位一律要在 `core.bs` 的 `hub_type_is_valid` / `hub_type_name` 双表登记**，
否则 `hub_header_is_valid` 直接拒。`hub_type_is_valid` 现已收成一段区间
（`t >= HUB_TOOL_CTX && t <= HUB_PROMPT_CTX`）—— 逐个 `||` 的写法就是这么漏掉 1231 的，
区间让「登记第三个表」这件事不再可能忘，但**上限常量本身仍是那条线**；
那条区间的上限**已随 1237～1240 落地从 `HUB_PROMPT_CTX` 推到 `HUB_UI_STREAM`**（`core.bs:238`），
这是这一步唯一要动的既有代码（`../gui/README.md` §二 另有两段新区间）。

---

## 二、硬约束（来自 `bug.md`，违反即编译失败或静默丢改动）

1. **回调永不返回视图结构体**（bug.md §3.4 未修复）。所有 `fn` 字段、所有出参，
   返回类型只允许 `Ptr` 或标量（`I32`/`U8`/`Bool`）。本目录每一个 `call_fn`/`exchange`/
   `approve_fn` 都遵守：`-> Ptr`（堆 out 单元）或 `-> I32`（返回码）。
2. **跨模块调用前先全项目检索确认签名存在**（bug.md §4.1～4.6 六起幻影 API 事故）。
   按记忆写 API 是本项目最大的历史负债来源。P1b 期间守卫函数在未 import 时被调用，
   编译器直接 E1005 拦下 —— 这条纪律有编译器当裁判，但仍应自查。

另三条沿用总纲 §6.6：出参一律 8 字节堆 out 单元；视图不与 `null`/`0` 比较；
数值字面量不当指针。

3. **view 的 `fn` 字段类型，形参必须匿名**：写 `cb: fn(Ptr, Ptr) -> I32 @ 64`，
   **不写** `cb: fn(ctx: Ptr, what: Ptr) -> I32 @ 64`。后者会被解析器把形参名当成
   视图字段吞掉，`@ 偏移` 同时丢失，报一串假的 E1020 区间重叠。
4. **堆上视图的写入只有一条安全路径**（实测）：`*(p as *View) = View { 全字段 }` 整体写入；
   改单个字段则 `let v: View = *(p as *View)` 拷贝 → 改 `v` → `*(p as *View) = v` 写回。
   `let v = *(p as *View)` 是**整体拷贝**（规范 §18.2），只改 `v` 不回写即静默丢改动。
5. **`(p as *View).field` 一律不可用**（bug.md §12.1.1 未修复）：codegen 发射
   `*(((View*)(p)).field)`，缺 `->`，libtcc 报 `struct or union expected`。
   遍历链表取字段也必须走第 4 条的整体拷贝。故注册表对外只暴露 `agent_tool_row_*()`
   访问器，调用方**不接触任何字段表达式**（见 §四）。
6. **`fn` 类型形参不能进 brace-init**（bug.md §12.1.2）：`AgentTool { call_fn: cb }`
   报「传入 unknown」。注册时先 brace-init `call_fn: 0`，再按第 4 条拷贝-赋值-写回。
   （`fn` 形参的**普通赋值**与 `== 0` 比较均正常，只有 brace-init 不行。）
7. **函数签名必须单行**（bug.md §12.1.3）：参数表折行会让解析器截断参数个数，
   报「期望恰好 N 个参数」。长签名是形状信号 —— 先考虑把参数收进视图。
8. **`-> U8` 的函数不能 `return 0`**（返回 I32 字面量，E1009）；U8 算术每一步都要
   `as U8` 回型。常量字符串进 `Ptr` 形参位一律补 `as Ptr`。`loop:` 内退出用
   `when done: break`，`bshost <file>` 只做类型检查，跑起来要 `--run`/`--jit`。

---

## 三、视图布局总表

`HubHeader` 占 0～31，故带头部视图的字段一律从 32 起。所有偏移显式声明，无隐式 padding。

### 3.1 工具

```bs
view AgentTool:                                    # HUB_TOOL = 1210，SIZE 80
    header:       HubHeader @ 0
    name:         Ptr  @ 32                        # 全局唯一，SAL string
    description:  Ptr  @ 40                        # 供模型选择工具时阅读
    input_schema: Ptr  @ 48                        # JSON 文本（可空）
    risk:         U8   @ 56                        # 0 只读 / 1 写 / 2 执行 / 3 出网
    approval:     U8   @ 57                        # 0 免审 / 1 越界审批 / 2 总审批
    enabled:      U8   @ 58                        # 0 停用 / 1 启用
    reserved:     U8   @ 59
    call_fn:      fn(Ptr, Ptr) -> Ptr @ 64        # (ctx, input) -> ToolResult*
    next:         Ptr  @ 72

view ToolCtx:                                      # HUB_TOOL_CTX = 1221，SIZE 112
    header:      HubHeader @ 0
    workspace:   Ptr  @ 32                         # 账户绝对根，尾可带 '/'（判定前归一化）
    session:     Ptr  @ 40
    actor:       Ptr  @ 48                         # 账户名，审计用
    budget:      Ptr  @ 56                         # -> LoopBudget，可空（空 = 不限额）
    approve_fn:  fn(Ptr, Ptr, Ptr) -> I32 @ 64     # (uctx, ctx, what) -> 0 放行
    tmp_seq:     I32  @ 72                         # 临时文件序号
    out_cap:     I32  @ 76                         # 工具输出上限，默认 4096
    cc:          Ptr  @ 80                         # 编译器绝对路径；0 = 工作区内 ./bin/bscc
    plan:        Ptr  @ 88                         # -> TaskPlan，本轮任务树；0 = 无树（扁平执行）
    goal:        U8   @ 96                         # 本轮目标类型（GOAL_*）；0 = 按最严一档判
    approve_uctx: Ptr @ 104                        # 回调自己的用户上下文（借用）

view ToolResult:                                   # 载体视图，无头部，SIZE 24
    ok:        U8   @ 0
    code:      I32  @ 4
    data:      Ptr  @ 8                            # 堆字节缓冲，调用方释放
    bytes:     I32  @ 16
    truncated: U8   @ 20

view ToolArg:                                      # 载体视图，SIZE 24
    key:  Ptr @ 0                                  # Tier-2 堆串（args 拥有）
    val:  Ptr @ 8
    next: Ptr @ 16

view ToolArgs:                                     # 载体视图，SIZE 24
    head:  Ptr @ 0
    tail:  Ptr @ 8
    count: I32 @ 16                                # 上限 TOOL_ARGS_MAX = 32
```

`ToolArgs` 是**工具入参的唯一载体**，不走 `json_decode`：后者产出 `HubIrModel`，
而 `hub_notify` 把这个指针强转成 `HubKV` 用（一处既有谎言）。本子系统拒绝在它上面盖房子，
改由上层显式把已展平的 `key=value` 对装进链表；键值一律 `hub_heap_dup` 到 Tier-2，
`tool_args_free` 是唯一的释放点（见 §九 所有权）。

`tool_args_int` 显式拒绝尾随垃圾（`used > len` → `TOOL_ERR_SCHEMA`）而非静默读成 0 ——
`"path=3abc"` 被读成 3 会让内循环往错方向收敛。

`risk`/`approval` 是 `tool_guard` 的输入，不是提示词的一部分。

### 3.2 预算（唯一削减点）

```bs
view LoopBudget:                                   # 载体视图，SIZE 56
    max_turns:      I32 @ 0      turns_used:    I32 @ 4
    max_compiles:   I32 @ 8      compiles_used: I32 @ 12
    max_tool_calls: I32 @ 16     tool_calls_used: I32 @ 20
    tokens_cap:     I32 @ 24     tokens_used:  I32 @ 28
    wall_ms:        I64 @ 32     started_ms:   I64 @ 40
    gate_rejects:   I32 @ 48
```

`budget_charge(b: Ptr, kind: U8, n: I32) -> I32`，`kind ∈ {BUDGET_TURN, BUDGET_COMPILE,
BUDGET_TOOL, BUDGET_TOKEN, BUDGET_WALL, BUDGET_GATE}`；次数类超额回 `BUDGET_ERR_EXHAUST`（-21），
墙上时钟超时回 `BUDGET_ERR_WALL`（-22）。
**任何一处绕过 `budget_charge` 直接 `+=` 都算破规**——预算失控是长跑服务的第一死因。

记账点全表（一格一处，不多不少）：

| kind | 记账点 | 超额之后 |
| --- | --- | --- |
| `BUDGET_WALL` | `orch_loop` 轮顶 + `tool_guard_invoke` | 都回 -22：轮顶那次让纯叙述的一轮也能抬头 |
| `BUDGET_TURN` | `orch_loop` 轮顶（在 WALL 之后） | 最后一次请求**不发出** |
| `BUDGET_TOKEN` | `orch_ask`（响应入日志之后、执行调用之前） | 那一轮的工具一律不开工 |
| `BUDGET_TOOL` | `tool_guard_invoke`（执行之前） | 回 `ToolResult`，轮继续 |
| `BUDGET_COMPILE` | `tool_compile`（stage 校验之后、跑子进程之前） | 回 `ToolResult`，轮继续 |
| `BUDGET_GATE` | `tool_guard_note_gate` | 只累计不判定：守卫拒绝改变行为，但不构成「耗尽」 |

两句要紧的口径：

- **超额读数按记账后的原样抄**（`used > max`，不是 `>=`）：跑光那一格写成 `turns=3/2` 而不是
  夹回 `2/2`。「超出多少」本身就是模型和宿主需要知道的事实，夹回去就是把它抹平。
  `max <= 0` 一律视为不限额，只累计不判定。
- **编译与工具两类额度只能以工具结果的形式回报**，绝不打断这一轮：内循环的裁判（`compile`）
  若反过来把选手罚下场，模型就再没有机会基于已有诊断收尾。

`budget_spent_kind(b: Ptr) -> I32` 是对**同一本账**的第二次读（判定口径逐字相同），按
turns→compiles→tools→tokens→wall 的固定顺序点出先见底的那一格，没见底回 0。它是 -21 那句
「额度没了」里被咽下去的半句：轮次跑光该加额度重跑，token 跑光该去裁提示词，处置完全不同。
宿主侧把它作为 `budget_spent` 字段随 `session/prompt` 的 result 一并回给客户端。

轮末那句收尾见 §七「预算护栏：跑光是事实，事实得说出口」。

### 3.3 会话

```bs
view MsgRecord:                                    # 载体视图，SIZE 64
    role:         U8  @ 0        # 1 system / 2 user / 3 assistant / 4 tool
    content:      Ptr @ 8
    tool_call_id: Ptr @ 16       # role=4 时回填
    tool_calls:   Ptr @ 24       # role=3 时保存**回填用数组文本**（RAW 嵌入，不再加工）
    tokens:       I32 @ 32
    ts_ms:        I64 @ 40
    next:         Ptr @ 48
    node_id:      Ptr @ 56       # 界面事件的出处（§13.5）；只有 ui/event 落进来的那类 user 行非空

view Session:                                      # HUB_SESSION = 1222，SIZE 104
    header:  HubHeader @ 0
    id:      Ptr @ 32     account: Ptr @ 40     ws: Ptr @ 48
    log:     Ptr @ 56                            # MsgLog，Session 是唯一释放者
    state:   U8  @ 64     # SESS_OPEN / SESS_CLOSED
    dirty:   U8  @ 65     trimmed: U8 @ 66
    turn_seq: I32 @ 68    created_ms: I64 @ 72    last_ms: I64 @ 80
    next:    Ptr @ 88                            # 进程内会话链（P4-2 注册表用）
    tokens:  I32 @ 96
```

`session.bs`（P4-1）落地的四条口径，都是写在这里而不是藏在实现里的判断：

- **账户名与会话 id 是输入不是标识符**：二者直接拼进 `<store>/<account>/<id>.json`，
  而 id 在 ACP 里由客户端给出，所以白名单逐字节 `[a-z0-9_-]{1,32}`，且在拼接**之前**判完。
- **JSON 字节确定性**与索引同契约（键序固定、不依赖哈希序），故 `save→load→save 逐字节相同`可断言。
- **裁剪是显式的**：`session_trim` 保首尾丢中段并**返回丢了几条**；此外内存行数不到磁盘一半
  即 `SESS_ERR_DEGRADED`（刚裁过或 `force` 放行）。与 `ckb_save_guard_ok` 同性质但判据不同 ——
  索引重建是常态，会话历史不是，所以按行数比例判，不搞绝对值一刀切。
- **轮末裁剪走 `session_trim_blocks`，不走 `session_trim`**（2026-09-30 补）：那一支只按
  **位置**保首尾丢中段，不认消息链的结构，而一段真实的 agent 对话是
  `user → assistant(tool_calls) → tool(tool_call_id) × N → user → …`。
  位置裁剪会从中间切开，把 `tool` 行留下而它的出处（那条 assistant）已被丢掉 ——
  产出**结构上损坏的会话**：下一次请求发回 LLM，OpenAI 兼容端点会因「tool 消息没有
  对应 tool_call」整轮报错。`session_trim_blocks` 的规则只有一条：**丢的区间两端都落在
  `user` 行的边界上**，丢的是整轮不是半轮，配对因此恒完整。门禁 `session_trim_blocks`
  钉的就是「裁完之后每条 `tool` 都能在链上找到它的出处」。
  接在 `m_session_prompt` 轮末落盘前，阈值 `MSG_LOG_MAX * 3 / 4` —— 提前裁，不等撞墙：
  `msg_log_push` 满了回 0，`session_push` 把它译成 -81 从 prompt 返回，那时连**用户的
  这一句话**都进不去，会话就此永久变砖，且没有任何 RPC 能救。
- **坏档不当空档用**：版本不符、缺 `rows`、`rows` 不是数组一律载入失败回空指针，
  由调用方决定新建还是报错。

### 3.4 LLM 侧（transport 接缝）

```bs
view LlmRequest:                                   # HUB_LLM_REQUEST = 1223，SIZE 80
    header: HubHeader @ 0
    model: Ptr @ 32   messages: Ptr @ 40   tools: Ptr @ 48   transport: Ptr @ 56
    max_tokens: I32 @ 64    temperature: F32 @ 68    stream: U8 @ 72

view ToolCallView:                                 # 载体视图，SIZE 32
    id: Ptr @ 0     name: Ptr @ 8     arguments: Ptr @ 16     next: Ptr @ 24

view LlmResponse:                                  # HUB_LLM_RESPONSE = 1224，SIZE 64
    header: HubHeader @ 0
    content: Ptr @ 32     tool_calls: Ptr @ 40     # -> ToolCallView 链
    finish:  U8  @ 48     # FIN_STOP / FIN_TOOL / FIN_LENGTH / FIN_ERR
    err:     I32 @ 52
    prompt_tok: I32 @ 56  compl_tok: I32 @ 60

view LlmTransportOps:                              # 注册表行（载体视图），SIZE 48
    name:         Ptr @ 0
    open:         fn(Ptr, I32) -> Ptr @ 8             # (host, port)
    exchange:     fn(Ptr, Ptr, Ptr) -> I32 @ 16     # (conn, req, out)
    close:        fn(Ptr) -> I32 @ 24
    supports_tls: U8  @ 32
    next:         Ptr @ 40
```

`LlmTransportOps` 是把「主线」与「TLS 风险」解耦的**唯一接缝**：
P1 只注册 `"http"` 行（指向 127.0.0.1 mock）即可跑通全链路；
`"https"` 已落地（P2f）；`"relay"` 是应急止损阀。三者共用同一上层代码。

「把字节送到位」在两行里是**同一职责的两型**，各自实现、互不借用：
http 行防内核缓冲区（`llm_http_send_all` 允许短写，未发完即失败），
https 行防记录上限（`llm_https_send_all` 按 `REC_BODY_MAX - HS_EXP_IV - HS_TAG` 切开逐条密封，
`bug.md §68`：这一处以前一次写完，于是这条链**发不出超过 16376 字节的请求**，
而那一体一个字节都没上过线，症状却写成「上游连接在发送请求阶段断开」）。
分片边界对 HTTP 不可见 —— 对面看到的还是同一条字节流，`Content-Length` 一个字不改。

**`User-Agent` 不是礼貌头，是这一发的准入条件**（`llm_wire_build` 两个臂各写一次，同一处）。
公网网关实测：对没有 UA 的请求不回 4xx、不回 403，而是回 **HTTP 200 + `choices:null`**
的空补全 —— 一个把失败伪装成成功的上游。它在我们这一侧的读数是 -54，与「端点不收这一发的
形状」同一个码、同一句话，所以这一格只能由**请求侧的考卷**看着：`agent_wire` 的「八、请求侧」
17 格逐字节读自己发出去的 POST（身份在空行之前、凭据只在头里、`Content-Length` 是字节数、守卫四臂各有一格）。
以前全库没有任何一格读过自己发出去的字节，缺 UA 的全部症状是基准全红而考卷全绿。

**报文层只有一份**（`llm/llm_wire.bs`）：拼请求、找头部边界、判收满、结算与诊断。
两条传输行各自只管「把字节送到位」—— 连接 / fd 环读 vs TLS 会话 / 记录环读。
收满判定有三型，全由头部决定，实现里不许有哪一处「自己看着办」：

| 形状 | 判「收满」的依据 | 结算口径 |
|------|------------------|----------|
| `MODE_LEN` | 有 `Content-Length`：读满那个数 | 体**恰等于**声明长度，多出来的字节属于下一个响应；不足即判死 |
| `MODE_CHUNK` | `Transfer-Encoding: chunked`：走到终止块的收尾空行 | 重走一遍同一台分帧机并落地字节（判收满与解码同码） |
| `MODE_EOF` | 两者皆无：`Connection: close` | 读环拿到 0 字节才算完 |

三条写死在这里的判据：
1) **TE 优先于 Content-Length**（RFC 7230 §3.3.2）：两者同现即以分帧为准、忘掉那个数 ——
   分帧自己说哪里是结尾，那个数字既不可能更可信，也不该被拿来提前收手。
2) **`Transfer-Encoding` 只接「唯一一行、值恰为 chunked」**：复合编码（`gzip, chunked`）、
   重复头、未知编码一律判死并说清是哪一型。请求里我们没要压缩，替上游猜编码顺序就是
   `bug.md §10.1.1` 那类「解码成功但内容是错的」看不见的半截。
3) **chunked 是主路径，不是可选项**：真端点（ModelScope 一类）对 `stream=false` 照样回 chunked。
   分帧的每一道形（15 位十六进制闸、块尾 CRLF、终止块、trailer 空行、2MB 上限先于分配）
   各有一格门禁（`tests/cases/agent_wire.bs`），另有滴喂与体量两档钉住游标
   「既不提前判满、也不每轮从头重扫」。

### 3.5 画像 / 任务树 / 索引 / 记忆

```bs
view ModelProfile:                                 # HUB_MODEL_PROFILE = 1225，SIZE 104
    header: HubHeader @ 0
    provider: Ptr @ 32      model: Ptr @ 40
    verdict: U8 @ 48        # VERDICT_UNTESTED / BARE / HINT / REWRITE
    pass: I32 @ 52          fail: I32 @ 56
    lessons: Ptr @ 64       # ≤16 条 × ≤256B，链按文本升序
    lesson_n: I32 @ 72      # 与链长一致：挤出/命中都要数得清，不靠走链
    probe_ms: I64 @ 80      # 探测耗时；-1 = 没测过（与「测过但很快」可分）
    rules: Ptr @ 88         # 最近一次合成的分档规则文本（prompt_build 消费）
    dirty: U8 @ 96          # 有未落盘的改动

view TaskNode:                                     # 载体视图，SIZE 72
    id: Ptr @ 0     title: Ptr @ 8     deps: Ptr @ 16
    kind: U8 @ 24   # 1 action / 2 produce / 3 verify
    state: U8 @ 25  # NODE_PENDING / RUNNING / DONE / FAILED / SKIPPED
    attempts: I32 @ 28
    produced: Ptr @ 32      verify_cmd: Ptr @ 40
    verdict: U8 @ 48        err: Ptr @ 56      next: Ptr @ 64

view TaskPlan:                                     # HUB_TASK_PLAN = 1226，SIZE 56
    header: HubHeader @ 0
    nodes: Ptr @ 32      count: I32 @ 40
    valid: U8 @ 44       reject_reason: Ptr @ 48

view CkbUnit:                                      # 载体视图，SIZE 56
    kind: U8 @ 0         # UNIT_MODULE / UNIT_FN / UNIT_VIEW / UNIT_CONST
    scope: U16 @ 2       origin: U8 @ 4  trust: U8 @ 5  active: U8 @ 6
    name: Ptr @ 8        file: Ptr @ 16   sig: Ptr @ 24   example: Ptr @ 32
    line: I32 @ 40       score: I32 @ 44  next: Ptr @ 48

view CkbIndex:                                     # HUB_CKB_INDEX = 1227，SIZE 72
    header: HubHeader @ 0
    rows: Ptr @ 32      count: I32 @ 40     cap: I32 @ 44     version: U32 @ 48
    scope_map: Ptr @ 56    dirty: U8 @ 64

view MemEntry:                                     # 载体视图，SIZE 48
    kind: U8 @ 0         # MEM_BUG / MEM_FACT / MEM_PREF
    reserved/reserved2/reserved3: U8 @ 1/2/3   # 补齐，让 count 落在 4 的对齐位
    count: I32 @ 4
    key: Ptr @ 8         val: Ptr @ 16      last_fix: Ptr @ 24
    ts_ms: I64 @ 32      next: Ptr @ 40

view MemStore:                                     # HUB_MEM_STORE = 1228，SIZE 80
    header: HubHeader @ 0
    bugs: Ptr @ 32       facts: Ptr @ 40      prefs: Ptr @ 48
    bug_n: I32 @ 56      fact_n: I32 @ 60     pref_n: I32 @ 64
    dirty: U8 @ 68       dropped: I32 @ 72
```

`dropped` 是**这张表因满而挤掉过多少条**的累计数，不是本轮的渲染截断数。
它与 `dirty` 一起决定一件事：一次 `mem_save` 之后，磁盘上的条数是否还等于内存里的条数。
bug 表满了会挤旧的（计数从不用涨），facts/prefs 满了直接拒收（`dropped` 不动），
所以这个数只可能来自 bug 表 —— 不记下来，"我的修法去哪了"就没法回答。

### 3.6 编排

**已落地**（P1d）的是外循环本体 `OrchCfg`：一轮注入 = 一次配置。它不带头部，
因为一份 cfg 只活过一次 `orch_run`，跨轮存活的是 `MsgLog` 与 `ToolCtx`。

```bs
view OrchCfg:                                    # 载体视图，SIZE 112
    ctx: Ptr @ 0      log: Ptr @ 8       model: Ptr @ 16
    transport: Ptr @ 24     endpoint: Ptr @ 32
    fill: fn(Ptr, Ptr, Ptr) -> Void @ 40   # (链, uctx, 本轮 ctx)   goal: U8 @ 48
    max_tokens: I32 @ 52     temperature_centi: I32 @ 56
    gate_used: I32 @ 60      turns: I32 @ 64
    writes: I32 @ 68         open_writes: I32 @ 72
    compiles_ok: I32 @ 76    tool_calls: I32 @ 80
    plan_rejects: I32 @ 84   plan_degraded: I32 @ 88
    plan_passed: I32 @ 92    plan_left: I32 @ 96
    fill_uctx: Ptr @ 104                          # fill 的第二参（借用）
```

`goal` 只有两值（`GOAL_EDIT` / `GOAL_READ`），且**由宿主注入、绝不由模型自报**：
收尾门的整条判据挂在它上。`open_writes` 是「自上次成功编译以来又写了几处」，
不是失败计数。

**CLI 门面（2026-12-26 落地）**：`bin/bs`（`L6-app/agent/bs_cli.bs`，`make bs`）把「起服务端 + 开一轮会话 + 打印答案」收成一条命令：

```
bs ask "<正文>" [--session ID] [--json] [--stream] [--goal read|edit|generate]
bs sessions [--json]        bs show <ID> [--json] [--raw]
bs project init <名> | ls   bs config get|set model|temperature
bs serve [--listen PORT] [--acp]
```

公共参数 `--account/--project/--user-root/--model/--transport/--host/--port/--path/--max-turns`；**与 `bsagent` 对齐**：`--ckb-scan/--ckb-index/--mcp(可重复)/--allow-tool/--allow-net/--profile/--max-{compiles,tools,tokens,wall}/--agent-profile/--worker/--cc/--config/--auth/--store/--ws`，`serve --acp`；`--print-agent-args` 逐行打印将交给 bsagent 的 argv（支持/门禁用）。退出码 `0 成功 / 2 用法 / 3 失败 / 4 取消 / 5 连不上 / 6 不存在`。目录约定 `user/<acct>/{profile.json,projects/<p>/,store/}`（与 GUI 的 `user/` 对齐）；`profile.json` 由 `bs config set` 写成 canonical 形状。复用 `subagent.bs` 的 ACP 客户端，不新写协议。门禁 `cli_gate.sh`（`--stream` / 错误帧 rc=3 / 逐项透传 / `--ckb-scan` 落索引 / `--raw` / `--acp`）。

**流式（2026-12-26 已通）**：`llm_resp_parse_sse` 的每片 content → `llm_set_delta_hook` → 宿主 `host_stream_delta` 推 `ui/event{text.delta}`（`session/prompt` 带 `stream:1` 才挂）→ `subagent_set_delta` → `bs ask --stream` 打到 stdout。**真增量**在报文层：`llm_wire_stream_drain` 每收一段就把完整 `data:` 帧交给 provider（chunked 与结算共用 `llm_wire_chunk_walk`），`LLM_SSE_STREAM_FED` 防重放。门禁 `stream_delta` + `stream_incremental_gate.sh`（首片 301ms vs 收满 1553ms）+ `cli_gate`。

**ACP 的两半（2026-12-25 接线）**：
- 进程内总线：`hub_agent.bs`（注册表/生命周期）+ `acp.bs`（7 型消息分派 + 渲染回调），门禁 `acp_bus`。
- 跨进程线格式：`acp_wire.bs`（一行一帧 `{"t","c","a","b"}`）+ `acp_peer.bs`（`subproc` + `hub_linebuf` 的行通道），门禁 `acp_peer`。
- 宿主对客户端仍走 JSON-RPC（`rpc_frame.bs` + `agent_host.bs`）；agent 对 agent 用 ACP。`bsagent` 目前没有 `--acp` 模式（见 DEBT D-49），所以 `acp_peer` 的对端需要是说 ACP 线格式的进程（`tests/tools/mock_acp_peer.py` 即样例）。

**尚未落地的目标形状**（P4/P5 再立，不提前占位）：带头部的 `HubOrchState`（1229）
与 `HubTurnResult`（1230）——回合裁决要进会话与 ACP 通知时才需要它们。

`OrchCfg.writes`/`compiles_ok` **不以「编译失败过」为前提**。
这是刻意设计：老版收尾门控只在「编译失败过」时才拦，导致只读轨迹调 5 次工具就
「正常」结束。新规则见 §六。

**P5 已把 `fill` 那一格接上货**（`prompt_build.bs`）：

```bs
view PromptCtx:                                  # HUB_PROMPT_CTX = 1236，SIZE 96
    index: Ptr @ 32      # -> CkbIndex，**借用**：0 = 宿主没装载（地图段会明说）
    account / root @ 40 / 48                     # Tier-2 副本，本模块持有
    rules: Ptr @ 56                            # 画像分档规则（P6 供），可空
    total_cap / l0_cap / scope_cap / focus_max @ 64/68/72/76   # 四层各自的预算
    renders / installs / bytes_last / dropped_last @ 80/84/88/92
```

构建器**由宿主持有**（`host_mount_prompt` 把它存进 `AgentHost.prompt`，`host_free` 连宿主
一起放），编排器侧的注入点是 `orch_cfg_set_fill(cfg, pb_fill, host_prompt(h))`；
`pb_fill` 拿到 0 或不认识的 uctx 时**一律不动链**（编排器照旧跑，只是没地图）——
缝的两端都不许因为「还没接」而改变已有行为。P7-5c 之前这里是一份进程单例 `G_PB`，
因为 `fill: fn(Ptr) -> Void @ 40` 没有回调用户上下文那一格，一个进程只能有一个构建器；
现在缝长成 `fn(链, uctx, 本轮 ctx)`，两宿主两预算就能在同一条进程里各写各的（§3.7）。
一轮的产物 = 骨架六行 + 账户工作区 + L0 地图 + L2 预取
+ 画像规则，渲染成一段 Tier-2 文本，再**就地改写**链首那条 system 行：
链上行数不因注入而涨（`installs` 只数真正改写了几次，同文本不计）。
四条设计判断与全部纪律写在 `prompt_build.bs` 头部，缺陷记录见 bug.md §23。

---

### 3.7 宿主（P4-2b 已落地）

`AgentHost` **不是进程单例**（P7-5c 起 `G_HOST` 已退役）。早先它是，因为
`ToolCtx.approve_fn` 的签名只有 `fn(ctx, what)`——没有回调用户上下文那一格，审批回调
只能回读进程里那一份宿主；两个宿主抢同一个 `approve_fn`，等于把 A 账户的审批送到
B 账户的客户端前，于是 `host_new` 拒绝第二个，靠「要多宿主就多进程」躲掉这个问题。
现在签名是 `fn(uctx, ctx, what)`，宿主从自己挂进去的第一参拿回自己，`tool_ctx_set_approver`
带一个 uctx，于是 `host_new` 不必再拒绝第二个。但**少一个功能才换来的那个不变量已经还回来了**：
`host_approve` 先核 `cx.actor == hv.account`，账户不符一律 `GUARD_ERR_DENY` 且不惊动对端
（挂错人是「问错了人」，不是「换个答案」）。正面证据见门禁 `agent_multi`。

```bs
view AgentHost:                                   # HUB_AGENT_HOST = 1234，SIZE 224（2026-12-14 对齐代码；此前写 176）
    store / account / ws_root @ 32/40/48           # 建时即过白名单
    sessions @ 56      perms @ 64                  # 两条链，都住 Tier-2
    pump_fn @ 72  pump_uctx @ 80                   # (uctx, 一行) -> 1 已发行
    ask_fn  @ 88  ask_uctx  @ 96                   # (uctx, perm)  -> 1 泵到一帧
    approve_deadline_ms @ 104      req_seq @ 112
    model / transport / endpoint @ 120/128/136      # 借用，见下
    approve_ms @ 144   pump_budget @ 148
    ask_count @ 152    deny_count @ 156   out_cap @ 160   init_done @ 164
    prompt @ 168        # 系统提示构建器（P5 接线；0 = 没挂 → 链上不会出现 system 行）
    b_max_turns @ 176  b_max_compiles @ 180  b_max_tools @ 184  b_max_tokens @ 188
    b_wall_s @ 192      # 预算覆盖；<=0 = 用默认
    temperature_centi @ 196                        # 百分度（30 = 0.30）；0 = 客户端没给，不发送
    channels @ 200     # 下行通道表（HostChan 链头）；0 = 没启用多通道，走 pump_fn 单槽
    cc @ 208           # 编译器绝对路径；0 = 退回工作区内 ./bin/bscc
    last_reason @ 216  # 上一条 handler 失败的有界原因文本（宿主分配，256 上限）；0 = 无

view HostPerm:                                    # HUB_HOST_PERM = 1235，SIZE 80
    seq @ 32      # 宿主发出的反向请求 id
    demand @ 40   # 「要干什么」那句人话（Tier-2 副本）
    answered @ 48  allow @ 49  reserved @ 50
    sess @ 56     next @ 64
```

`model/transport/endpoint` 三件套是**借用**：endpoint 里带着 `auth`，dup 到 Tier-2
等于在宿主生命周期之外多留一份密钥副本，而 `host_free` 之后没人保证抹干净。
调用方须保证它们活过 `host_free`（端点表本来就是进程级的）。
`HostPerm.sess` 同为借用 —— 反向帧必须点名「是哪份会话在问」，从链头猜会问错人。

**活宿主登记表（2026-12-14）**：`host_new` 把宿主指针登记进 `HostLive` 链，`host_free` 摘除；
`host_is_host` 先查表、**命中才读头部**。对已释放指针的校验因此不再解引用
（HEAPGUARD guard 档由 SIGSEGV 变 rc=0；见 DEBT D-11）。

**审批有四个拒出口，每个都进 `deny_count`**：ctx 不认得（不去读来历不明的头部）、
没装 `ask_fn/pump_fn`、`approve_ms <= 0`（连帧都不发，别拿「不许等」的请求去打扰人）、
帧发不出去、泵不到答复（对端断 / 墙钟过点 / 泵满额度）。
`ask_count` 只在帧真发出去之后才加 —— 问过几次和想问几次不是一回事。
**拿不到答复就是拒**，不是「再等等」：审批这条路是 `tool_guard` 唯一的上行通道，
它挂在那里的意思是「这一轮别动」，等到天黑也不动。

跨模块只经 accessor（`host_sessions` / `host_perm_count` / `host_ask_count` /
`host_deny_count` / `host_init_done` / `host_req_seq` / `host_perm_seq` /
`host_perm_answered` / `host_perm_allow`），视图本身不出模块 —— 布局是这一层的事。

入口两条：`host_serve_line(h, 一行)` 给「已经有通道、只想借这一层编解码」的调用方
（TCP、测试、将来的 ACP 转发都是它），`host_serve_stdio(h)` 是进程自己那一圈
一行进一行出。后者读行不复用 `hub_readline`：那东西 `fgets` 进 4096 的栈 buf，
一行超 4095 字节就断成两行，后半截根本不是 JSON，而「把一份文件塞进一句提示词」
是本层的日常（bug.md §22.4）。

---

## 四、注册表契约（每个注册表只有一个查找点）

本目录的**链表式**注册表有 2 个：**工具**、**transport**。二者同形：

```
G_<族>_HEAD: Ptr                    # 单例链头，仅 __register/__unregister 可改
<族>_find_ops(name: Ptr) -> Ptr     # 唯一查找点，未命中返回 0
<族>_count() -> I32
```

调用方**只经查找点取行、再经访问器读字段**（见 §二 第 5 条：`(row as *View).field`
不可编译），禁止在多处复制同一条 `when` 字符串级联。
新增工具 = 表加一行；未命中回专属负码（`TOOL_ERR_NOTFOUND` / `LLM_ERR_TRANSPORT`），
**不落兜底实现**。

**其余登记/查找型表（2026-12-29 现算；形状不同，但同样只有一个查找点）**：

| 表 | 文件 | 唯一查找点 | 挂载语义 |
|---|---|---|---|
| UI 模板 | `ui_template.bs` | `ui_tpl_find` | 模板 → `build_fn` |
| 技能 | `skill.bs` | `skill_find` | `.agent/skills/*.md` + 内置 |
| 工具包（**只登记**） | `tool_package_registry.bs` | `tpr_find` | 只写 manifest，**不加载/不编译** |
| 插件（**只登记**） | `hub_plugin_registry.bs` | `hpr_find` / `hpr_find_cap` | 只写 manifest，**不执行** |
| MCP 服务器 | `mcp/broker.bs` | `broker_find` | per-host 链；工具动态写进工具表 |
| Agent（ACP） | `hub_agent.bs` | `agent_find` | 进程内 Agent 注册表 |
| ACP 行为层（**设计存档**） | `acp.bs` | `acp_register_renderer` | 常量/类型被产线用；行为函数仅 `acp_bus` 测试调用 |

**扩展登记 ≠ 挂载**：`tool_package_registry` / `hub_plugin_registry` 目前是**台账**，登记后不会自动变成可调用的工具/插件；要真正挂载仍需各自接线（见 §十四）。不要把「已登记」读成「已挂载」。

**闭集不是注册表**：子代理 profile（`subagent_profile_by_name` 的 7 条 `when/else`）与任务分类（`router_classify` 的关键词级联）是**闭集**，新增 = 改函数 + 改 schema enum，不走注册表。这是有意的（闭集少一层间接），但新增 profile 时不要以为「表加一行」。

注册表行必须**全字段 brace-init**（缺字段即 E1008），运行期注册用 `hub_heap_alloc` 堆表
（**不是 `ptr_calloc`** —— 注册表跨轮存活，arena 每轮复位即失效）；
编译期定死的变体集用静态表字面量 `[Ops; _]` + `countof`（已实测可用，
规范 §6.2）—— 行距用 `sizeof(Ops) as I32`，**不是 `as U64`**（`hub_ptr_add` 收 I32）。

**行的读与写只能经访问器**。§二 第 5 条使 `(row as *AgentTool).name` 无法编译，
故 `agent_tool.bs` 把每个字段封进一个 `agent_tool_row_*()`（内部走整体拷贝），
`agent_tool_invoke_row(row, ctx, args)` 与 `agent_tool_set_enabled/set_approval` 同理。
调用方一律不写裸字段表达式 —— 这条既是编译约束也是好形状。

注册上限 `AGENT_TOOL_MAX = 64`，超限回 `TOOL_ERR_FULL`；重名回 `TOOL_ERR_DUP`
（`tools/registry.bs` 把 DUP 当幂等成功，使 `tool_registry_init` 可重入）。

**当前注册者（两条写入路径，同一张表）**：
1. **静态**：`tools/registry.bs` → `tool_registry_init()` 一次挂载 **19 行** —— read / write /
   edit / bash / compile / run / api_lookup / api_detail / plan / mail_send / mail_read /
   notify / doc / anim / image / task / mcp / context / remember（含 JSON schema 文本、`risk`、`approval`）。
2. **动态**：`mcp/broker.bs:broker_register_tools` 把 MCP 服务器暴露的工具经 `agent_tool_register_ex`
   追加进**同一张表**（`mcp.<server>.<tool>`）。

不是「第二份注册表」，是同一张表的第二个写入者。目录自描述经 `tool_registry_catalog(out_cap)` 输出。

---

## 五、错误码家族

一律 `0 = 成功 / 正 = 跳过 / 负 = 专属失败`；沿用总纲 §五 -1..-7 阶段语义。
码值一经分配不得变更或复用。

**段位互斥是硬要求**：`ToolResult.code` 只有一个整数、不带族字段，两个族共用 -1
就让模型无法区分「工具不存在」与「额度耗尽」。故 P1b 把原先各自从 -1 起编的家族
重划为互不相交的段（bug.md §12.2.4）；**新增错误码前先查全库占用**。

| 家族 | 定义处 | 已定成员 |
|---|---|---|
| `TOOL_ERR_*` | `tool_ctx.bs` | OK 0 / NOTFOUND -1 / ARG -2 / SCHEMA -3 / CALL -4 / OUTPUT -5 / DUP -6 / FULL -7 / ROW -8 / **PROTECTED -9** |
| `GUARD_ERR_*` | `tool_ctx.bs` | DISABLED -11 / DENY -12 |
| `BUDGET_ERR_*` | `tool_ctx.bs` | EXHAUST -21 / WALL -22 |
| `PATH_ERR_*` | `tool_path.bs` | ARG -31 / LONG -32 / DEEP -33 / ESC -34 / OUTSIDE -35 / NOMEM -36 |
| `TOOL_EDIT_*` | `tools/tool_common.bs`、`tools/tool_edit.bs` | REPLACE_COUNT -41 / EDIT_NOTFOUND -42 / EDIT_AMBIGUOUS -43 |
| `LLM_ERR_*` | `llm/llm_transport.bs`（P1c 已落地） | TRANSPORT -51 / OPEN -52 / EXCHANGE -53 / PARSE -54 / EMPTY -55 / DUP -56 / FULL -57 / ROW -58 |
| `CMP_ERR_*` | `tools/tool_compile.bs`（P1d） | STAGE -61 / CALL -62 / DIAG -63 / NOMEM -64 / LIMIT -65 |
| `ORCH_ERR_*` | `orchestrator.bs`（P1d） | ARG -71 / GATE -72 / TRUNC -73 / EMPTY -74 / ROW -75 / **CANCEL -76** |
| `SESS_ERR_*` | `session.bs`（P4-1 已落地） | ARG -81 / NOTFOUND -82 / CLOSED -83 / TRIM -84 / DEGRADED -85 |
| `HOST_ERR_*` | `agent_host.bs`（P4-2b 已落地） | ARG -101 / DUP -102 / NOTFOUND -103 / NO_LLM -104 / PERM -105 / NOTINIT -106 / NOMEM -107 / CLOSED -108 / **NOUI -109**（反向下发发不出去：无 pump 通道或对端写不进一行 —— 与审批的「拒」分开，因为调用方要拿它判「这一页到底送到过没有」） |
| `RPC_*`（线上） | `rpc_frame.bs`（P4-2 已落地） | OK 0 / PARSE -32700 / INVALID -32600 / NO_METHOD -32601 / BAD_PARAMS -32602 / INTERNAL -32603 / APP_FAIL -32000 |
| `TREE_ERR_*` | `task_tree.bs`（本轮已落地） | ARG -141 / NODE -142 / DEPS -143 / STATE -144 / RETRY -145 / FULL -146 / NOMEM -147 / **NO_VERIFY -148** / **NO_WRITE -149**；**没有** VERSION / WRITE / DEGRADED —— 本层不落盘（§七） |
| `PLAN_ERR_*` | `tools/tool_plan.bs`（本轮已落地） | LINE -151（某一行不成节点：段数不够 / 超字段上限 / kind 不认识）—— 只有解析这一件事归它，**业务判据仍归 `TREE_ERR_*`**；两套码不互相代答 |
| `CKB_ERR_*` | `ckb/index.bs`（P3） | NOTFOUND / DEGRADED / VERSION |
| `PB_ERR_*` | `prompt_build.bs`（P5 已落地） | ARG -111 / ROW -112；另有**正数**结局 `PB_UNCHANGED = 1`（文本没变，不改链、不记 installs） |
| `MEM_ERR_*` | `memory/store.bs`（P6 已落地） | ARG -121 / FULL -122 / NOMEM -123 / DEGRADED -124 / VERSION -125 / WRITE -126 |
| `PRF_ERR_*` | `llm/model_profile.bs` | 从 -131 起：`ARG −131 / NAME −132 / FULL −133 / VERSION −134 / WRITE −135 / NOMEM −136 / DEGRADED −137` |
| `TPL_ERR_*` | `ui_template.bs`（§十三，**已落地**） | -231..-237：`NOTFOUND -231 / SLOT -232 / DEEP -233 / FULL -234 / BADFILL -235 / EVENT -236 / DUP -237`。`FULL -234` 除了组合数与节点数，还管**整帧文本超 `A2UI_TREE_MAX = 256 KiB`**——尺寸是页层的判据，与「填错了 -232」「树画歪了 -235」各自分家，三个码共成一个就没有回滚依据 |
| `UI_ERR_*` | `ui_page.bs`（§13.5，**已落地**） | -261..-263：`STALE -261`（page_id 不在本会话栈里 → 客户端该重取当前页）/ `NOPAGE -262`（参数不齐，或出处不在这页的帧上 → 客户端造了没发过的 id）/ `BUSY -263`（页在但没在等人：第二个回传落在一句已答过的话上）。三种丢法共用一个遥测计数 `ui_page_event_drops()`，**分开的是返回码、不是计数** |

**本子系统只占 -1..-15x 与新增的 -231..-237 / -261..-263；-201..-229 与 -241..-259 是
GUI 侧的段**（见 `../gui/README.md` §七）。这条分段线要记住：`ToolResult.code` 与 ACP 回执
都可能带着**对端产生的**负码上来了，跨段复用一次号就是一次「无法归责」。

`ORCH_ERR_*` 之外还有两个**正数**结局：`ORCH_AGAIN = 1`（收尾门提醒过，继续）与
`ORCH_DONE = 2`（模型收口且门放行，收工）。单轮若只用 0 表示「跑完工具继续」，
就必然还要用 0 表示「无工具调用即结束」，外循环把收口当继续，一路跑到回合额度
耗尽才停（P1e 门禁首跑即以 -21 收场，见 §14.1）。三态三值，不许合并。

`ORCH_ERR_CANCEL = -76` 与 `BUDGET_ERR_EXHAUST = -21` / `WALL = -22` 是**三件不同的事**，
不许并为一个码：前者是「有人按了取消、这一轮的账不作数」，后两者是「没人干预，额度自己
花光」。宿主据此决定下一句说什么（重开一轮 vs. 先加额度），基准据此把「跑不完」的两种
成因分开归责。判据见 §七 末「取消贯穿」。

`-54 LLM_ERR_PARSE` 管的是「这一发没有补全」，而它有**四条完全不同的来路**，
`llm_provider` 一句点名一条，不并成一句（并了就只剩一个处置方向）：没有 `choices` 键 =
报文根本不是 chat.completion（该看请求路径与端点）；键在而值是 `null` = 端点收下单子却没吐
（真端点两种都有：向不支持工具的模型要 tools 稳定回这形状，现役模型带 tools 三发里也有一发）；
空数组 = 一个候选都没给；不是数组 = 报文在途中被改写过。此外 **端点自己开口时不许替它概括**：
`error.message` 无论是对象型还是数组型都要原文带上（读法同 §七 末「轮末要说完结」——
那句话是判据，不是装饰）。

`ORCH_ERR_TRUNC = -73` / `ORCH_ERR_EMPTY = -74` 是编排层**自己判出**的两种「这一轮没有可用回答」，
与 -51..-55 同属「轮末要说完结」那一档（见 §七 末），三种原因三句专属话、三种处置方向：
收发断了 → 重连或换端点、话被 `max_tokens` 切半 → 拆成更短的几轮、200 但内容全空 → 看端点策略。
判 -73 的位置**在收尾门之前**：拿半截话去判「你说过要改动却没落盘」，是给一个没说完的证人定罪。

`RPC_*` 是**唯一不在 -1..-9x 段里的码族**，因为它在**线上**而非进程内：JSON-RPC 2.0 把
-32700..-32600 定死了含义，改了就不是这个协议。于是本层有两条硬规矩 ——
① 各家族自己的码（`SESS_ERR_NOTFOUND` 等）**只进 `error.data.code`**，线上永远只出现 `RPC_*`；
② `-32000` 只表示「方法跑完了但业务失败」，实现内部缺陷一律 `-32603`。
把两者混起来，客户端就没法判断该重试还是该报错。

`TOOL_*`/`GUARD_*`/`BUDGET_*`/`PATH_*` 四族同处 `tool_ctx.bs` + `tool_path.bs`，
是因为它们都在 `tool_guard_invoke` 的一条返回路径上互相转换 —— 分文件放会诱导再次撞号。
每个负码在出口都经 `tool_take_reason(rc)` 翻成**模型下一步能照做的句子**
（例：`-43` → 「多处命中，请加长 old_string 或置 replace_all」）；
不带可执行改法的错误等于让内循环空转一轮。

`GUARD_ERR_PROTECTED`（实际成员 `TOOL_ERR_PROTECTED`）与 `TREE_ERR_NO_VERIFY`/`NO_WRITE`
是本子系统**用代码而非提示词**约束模型行为的两个落点，见 §六、§七。

---

## 六、`tool_guard`：唯一的工具调用路径

`tool_guard_invoke(ctx, name, args) -> ToolResult*` 是**全库唯一**的工具入口。
绕过它直调 `call_fn` 即破规 —— 围栏、审批、预算、截断四件事只在这一处做，做完全做。
顺序（任一环失败即出口，且**都计入 `LoopBudget.gate_rejects`**）：

```
查表(find_ops) → enabled → 预算(BUDGET_WALL then BUDGET_TOOL) → 红线(仅写类) → 审批 → call_fn → 截断(out_cap)
```

1. **预算**：`budget_charge` 两次（墙上时钟、调用次数）。`ctx.budget == 0` 视为不限，
   仅限单元测试；服务路径必须带预算。
2. **围栏**：带 `path` 参数的工具先经 `tool_path_resolve_into(ws, raw, out)` 归一化
   （`.`/`..`/重复斜杠全消，深度 ≤64，长度 ≤4096），再前缀比对。
   **解析只做一次**，红线与审批共用同一条绝对路径 —— 两次解析之间存在 TOCTOU。
3. **三条保护红线**（`GUARD_PROTECTED_N = 3`：`tests/expected/`、`bootcompiler/`、
   `.agent/gates/`），命中 → `TOOL_ERR_PROTECTED`：
   - 不得写 `tests/expected/**`（禁止「改考卷」通过测试）
   - 不得改 `bootcompiler/**`（裁判不能被被审者改）
   - 不得放宽入库门禁、不得改 `tool_guard.bs` 自身
   - **第四条（§13.7 提案，未落地）**：不得写 `resource/**`（客户端素材是人审基线）——
     它与前两条同性质，但要先在 `GUARD_PROTECTED_*` 表里加行并补门禁，故单独记账不混入现状
   - 前缀比对 = **归一化后的** `workspace + '/' + prefix`（`ws == "/"` 时 `sep = 0`），
     且逐字节 **ASCII 大小写无关**（`tool_guard_same_byte`），防大小写不敏感挂载绕过。
     「归一化」不是修辞：`ctx.workspace` 的口径是「尾带 '/'」，而 `resolve` 交回的
     `abs` 不带，拿原始串比会**两头判反** —— 带斜杠的根下三条红线一条都不拦，
     同一棵根下的每一笔区内写又都被算成越界（P7-5c 探针实测，见 bug.md §三十五）。
     归一化不回来（根不是绝对路径）时按「受保护」处理：红线判不准就是没判
   - **红线只拦写**：判定收窄为 `v.risk != RISK_READ`。智能体必须能读编译器源码与
     期望文件才能做代码审查（需求 12），拦读是把能力砍掉而不是把风险砍掉
4. **审批**：`APPROVE_NONE` 放行；`APPROVE_OUTSIDE` 区内放行、区内之外走 `ctx.approve_fn`；
   `APPROVE_ALWAYS` 总审批。**无审批通道即 `GUARD_ERR_DENY`，超时即拒**
   （不给默认放行 —— 老版 15s 自动放行且与注释的 60s 不符，这条明确否决）。
   带 `path` 的工具要注意一条先后：**工作区围栏在审批之前**，绝对越界路径在
   `tool_path_resolve_into` 就吃 `-35`，到不了审批缝；于是 `APPROVE_OUTSIDE` 对
   它们实际只表达「区内免审」，真要演示审批得换 `APPROVE_ALWAYS`
5. **输出上限**：产物超 `ctx.out_cap` 即换缓冲并置 `truncated=1`，
   截断事实必须回灌给模型（否则模型以为读全了）。
   **推论：工具自己不许按 `out_cap` 预夹正文** —— 预夹会把尾巴静默吃掉而 `truncated` 仍为 0，
   比截断更糟；`api_lookup` 因此一律按底座的 `CKB_RENDER_CAP` 渲染，截断只由守卫这一处做。

**已知围栏缺口（不在本层绕过，记为向底层的请求，P4 处理）**：`hub_stat` 走 `stat`
而非 `lstat`（`bscc_runtime.h:1869`），故**工作区内的符号链接可指向区外**。
需要后端补 `lstat`/`realpath` extern 才能封死。在此之前，围栏的信任前提是
「账户工作区不由被围者自己布置」—— 这条前提要写进 P4 的账户隔离验收。

**判据一句话**：违反必然坏事的进代码；会随经验增长的进技能或记忆；能随时重建的进索引。

---

## 七、计划校验是代码，不是提示词

`task_tree.bs` 已落地。入口 `tree_validate_plan(plan: Ptr, goal: U8) -> I32`，
`goal ∈ {TREE_GOAL_READ, TREE_GOAL_CHANGE}`；返回值 `0` 才是「可以执行」，负值即结论码，
**同时写回计划本身**（`valid` + 一句 `reject_reason`）—— re-plan 要转述它、遥测要记它，
两处各判一遍必然漂移（判断 1）。

它判的五件事：

| 判据 | 负码 | 门禁 |
|---|---|---|
| 节点 id 全树唯一、`produce` 写明产出、`verify` 给出命令、链长 == `count` | `TREE_ERR_NODE -142` | `t3`、`t11.lie_*` |
| 依赖引用的 id 必须存在、不许自环、不许成环 | `TREE_ERR_DEPS -143` | `t6` |
| 至少一个 `kind=VERIFY` 节点的 `verify_cmd` 里有**独立的 `--check` 一词** | `TREE_ERR_NO_VERIFY -148` | `t4` |
| `goal=CHANGE` 时至少一个 `kind=PRODUCE` 节点 | `TREE_ERR_NO_WRITE -149` | `t5` |
| 空计划（`count=0`）不是计划 | `TREE_ERR_NODE -142` | `t11.empty_*` |

三条口径值得单独讲，因为它们都是老版会含糊过去的地方：

- **`--check` 判词不判子串**（`--checker`、`--checked=no` 都不算），且**只扫 `verify_cmd`**
  —— 标题里写 `--check` 不执行任何东西（判断 2）。
- **本层不落盘**（判断 5）：错误码里根本没有 VERSION / WRITE / DEGRADED 三码，
  这就是这条决定的可见后果。宿主持久化的是**目标**，不是树；跨进程的安全恢复
  是重新规划，而不是恢复一棵半执行的树 —— 那个 `DONE` 节点的产物文件可能早被人改过了。
- **判环不许挂死**（判断 7）：`tree_reaches` 走的是带「已看过」表的走查。
  只给递归加深度上限**不算解决**：5 分支 ×12 层仍是 2.4 亿次调用，实测 25 秒不返回。
  门禁里那团六节点互相指着的稠密图（`t6.dense_*`）问一个到不了的目标，
  必须在毫秒级答「够不着」—— 这一条的判据是**门禁跑得完**（`run.sh` 的 30 秒上限）。

`tree_validate_plan` 只是门。**树要有人照着调度**才算数：`tree_ready(p, cap)` 交出
「PENDING 且依赖全 DONE」的清单（外循环的下一步），`tree_plan_settle(p)` 把失败沿依赖
传播成 `SKIPPED` 并返回被砸掉的条数，`tree_plan_passed(p)` 回答「门过没过」——
注意 `settled`（全跑完了）与 `passed`（校验门放行）是两件事，`t9` 专门钉这一对。

调用方语义已经接线，不再是待办：**申报 → 校验 → 带理由退回 → 再退回即降级**，
四步全在代码里（bug.md §二十九）：

1. **申报**：模型只有 `plan` 工具这一条通道（`tools/tool_plan.bs`，注册表中的计划工具）。
   载荷是一串换行分隔的五字段行 `id|kind|title|verify|produce` —— 用行编码而不是嵌套 JSON，
   因为 `ToolArgs` 只运字符串；`kind` 复用 `tree_kind_name` 的词表，不另造一套。
   一行坏就整棵不留（`PLAN_ERR_LINE -151`）：**没有半棵树**这种东西。
2. **目标是代码注入的，不是模型填的**：`orch_run` 先 `tool_ctx_set_goal(ctx, orch_goal_to_tree(goal))`，
   `plan` 工具只从 `tool_ctx_goal(ctx)` 读。没申报目标一律按 `TREE_GOAL_CHANGE` 判（更严的一边）。
   词表陷阱：`GOAL_EDIT=1 / GOAL_READ=2` 与 `TREE_GOAL_READ=1 / TREE_GOAL_CHANGE=2` **数值相反**，
   全库只允许 `orch_goal_to_tree` 这一处跨越（`agent_plan` 的门禁 140s 专门钉死这事实）。
3. **退回即转述**：校验失败回 `TOOL_ERR_*` 之外的原负码，并把 `tree_reject_reason` 抄进回执
   ——「re-plan 要转述它」（判断 1）就在这里兑现。计划槽保持**原封不动**（退回来的树不留）。
4. **两次即降级**：`orch_plan_note` 只认 TREE 段 -142..-149，累计到 `ORCH_PLAN_RETRY = 2`
   即置 `plan_degraded` 并压一条用户消息改走扁平执行，同时 `tree_plan_clear` 清槽 ——
   **一棵从没执行过的树不能当成交工的凭证**。降级不是静默继续：`agent_host` 把
   `plan_rejects`（次数）与 `plan_rejected`（是否降级）原样渲染进 ACP 回执。
   老版正是把这条藏在一个从不执行的 `FORCE_FLAT` 后面，才做到「planner 存在而校验为 0」。
   **这一句「清槽」要一份特定的输入才看得见**：SCR11/SCR12 那种从头退到底的剧本里槽本来是
   空的，清与不清同行为（突变 M8 十六份门禁全绿）。`agent_plan` 的 SCR13 专门造「先通过
   （树装上槽）→ 同轮再连退两次」，M8 才红在快照那两格 —— 而 ctx 上的树仍然看不出差别，
   因为 `orch_run` 出口还会再清一次。见 bug.md §35.7 之 5。

树的宿主是 `ToolCtx`（`plan` 槽 @88），生命周期**只活过一轮**：`orch_run` 的每个出口
都 `tree_plan_clear`，与判断 5（本层不落盘）同一条理由。装与清只经
`tree_plan_install`/`tree_plan_clear` 两个函数 —— 半路 `tool_ctx_set_plan` 会把上一棵树
变成摸不着的 Tier-2 孤儿，长跑 RSS 收敛门禁就是这么来的（§九 之 3）。

证据落树（P7-2）：节点状态**只由机器可查的证据推进**，模型口头汇报一句「我做完了」在树上
不留痕迹。`orch_note` 每次跑完工具都过一遍 `orch_tree_evidence` —— `write`/`edit` 的 `path`
要和某个 produce 节点的声明一字不差才算落地，`bash` 的 `command` 对 verify 节点同理，
只读类（read / api_lookup / api_detail）只喂 action 节点。三条边界钉在函数里：

1. **action 只能自证，因而只能提前开工，不能伪造通过。** 它没有可对撞的申报物，
   证据来了也只是 begin+finish；PRODUCE/VERIFY 才有 `tree_claim_text` 那份声明可比对。
2. **compile 不入树。** 它的功劳已经记在 `open_writes`/`compiles_ok` 那本账上，
   树里再记一次就是两处真相；两处真相迟早互相代答。
3. **匹配只认 byte-exact**（`tree_text_eq`）。多一个空格、少一个绝对路径前缀都不算命中 ——
   宁可让收尾门再提醒一次，也不替模型猜它想改哪个文件。

失败传播是一次性的：`tree_evidence(ok=0)` 当场 `tree_plan_settle` 把下游砸成 SKIPPED，
而 SKIPPED 永不回救。门后来过了，被砸掉的那条下游仍算没落地（`tree_plan_left` 照旧），
**该重报一份计划，不该假装没事**。收尾门因此读得到这三件事：`left > 0` 就说「还有 N 项没落地」，
提醒两次仍不改口即判负；`GOAL_READ` 整体豁免（判断 2），审查档不被落盘门堵死。

树上的两行结论在 `orch_run` 退出**之前**抄成轮末快照（`plan_passed` ∈ {-1 没申报, 0 没过, 1 过了}
与 `plan_left`），因为树在返回前就被 `tree_plan_clear` 回收了；宿主读的是快照，
`agent_host` 把它们与 `plan_rejects`/`plan_rejected` 一并渲染进 ACP 回执。

**渲染进预算**（P7-3）：`prompt_build` 多一段「## 任务树」，排在分档规则之后 —— 易变的内容
放最后，系统文本的前缀才谈得上稳定（provider 侧的 prompt cache 认的就是前缀）。三条口径：

1. **没申报就一个字都不出。** 扁平执行是合法形态，不是降级，每轮塞一句「你还没申报计划」
   等于把提示词当喇叭；而逐字节相同的前缀也让 `PB_UNCHANGED` 那条遥测继续有意义。
2. **整段原子。** `tree_render`(640) + `tree_ready`(320) 先拼成一串再进 sink：装不下就是
   整段不给 + 末尾一句「(+N 段未注入)」，绝不留「有抬头、有前半棵树、没有清单」那种残文 ——
   模型会照着残文往下做。两份各自的「装不下」各说一句，不互相代答。
3. **ctx 的来路只有一条。** `OrchCfg.fill` 现在是 `fn(链, uctx, 本轮 ctx)`：第三参由
   `orch_run` 从 cfg 的 `ctx` 那一格交出，构建器因此看得见「这一轮的工作区、树、账户」
   而不必借一份进程级状态。P7-5c 之前这一格带不出 ctx，`tool_ctx.bs` 只能另立一份进程级
   绑定 `G_TC`（`orch_run` 入口 bind、出口 unbind，与 `tree_plan_clear` 同一点），
   那份绑定连同 `G_PB`/`G_HOST` 一起退役了（§九 之 7）。
   树**只活一轮**：`orch_run` 出口把 `ctx.plan` 清掉，于是「哪一轮该看见树」由
   那一轮之前装不装决定，门禁 `agent_multi` 把这条钉成了正面证据。

树段的真正判据是「模型在请求里看见了几次」：申报之前那一次没有、申报之后每一次都有，
落地之后 `w1 [done]` 也跟着改口。门禁 `tool_plan`（48 项）、`agent_plan`（31 项）、
`agent_sched`（92 项）、`agent_tree_prompt`（39 项）。

### 三档基准：判卷人不只看「对不对」，还看「几步、几次、跑不跑得完」

门禁问的是判据对不对；基准（P7-4）问的是整条链跑一次的**开销与收敛**。三档就是三类真活：

| 档 | 起点 | 剧本 | conv 的口径 |
|---|---|---|---|
| `write` 新写 | 文件不存在 | plan → write → compile → bash 校验 | 门放行 + 树跑完 + `writes==1` + `compiles_ok>=1` |
| `change` 改代码 | 文件已在 | plan → read → edit → compile → bash 校验 | 同上，且那一笔 `writes` 来自 edit |
| `review` 审查 | 只读目标 | plan → read → bash 校验 | 门整体豁免，`writes==0`，树仍要跑完 |

`tests/cases/agent_bench.bs` 把每档的 `turns/tools/writes/compiles/tok` 打成三行定长表，
期望文件因此**同时是开销回归的哨兵**：多跑一轮、多编一次都不会让任何断言变红，但会让
stdout 对不上（实测把 `BUDGET_TOKEN` 多记 1，`P=57 F=0` 而门禁红；P7-5c 之后总数是 56，
同一判点照旧 —— 少的那 1 条是轮末检查里的 `tool_ctx_bound()==0`，单例退役后它无对象可问）。
`conv` 里不放 `gate_used`：一次就收敛与提醒两次才收敛是两种成绩，它们都要看得见。

三个模式共用同一套判据与同一张表：`mock`（BS 内剧本，进门禁）→ `socket`
（`agent_bench_live.bs` 打到 127.0.0.1 的脚本服务，真 HTTP 传输 + 真序列化/解析）→
`live`（同一份 .bs 打到真端点，参数只从环境变量来，凭据只进请求头）。
`bash tests/bench.sh` 跑前两档并逐档判「改代码档收敛必须 > 0」，`--live` 才加第三档。
**mock 与 socket 两档的表目前逐字节相同** —— 传输层没有把账记歪，这是这一格真正的产物。

基准不跑扁平模式：三档都申报计划，`plan_degraded` 必须为 0（老版 `FORCE_FLAT=1` 的
重演就是本设计禁止的那件事）。

老版的缺陷正是：规则只活在提示词里，且基准跑在 `FORCE_FLAT=1` 下，
planner 与校验**根本没执行**，实测 0/5。本设计不允许这条重演：**校验要么真跑、要么不存在**。

### 取消贯穿：一个位、一个所有者、三个读点

`session/cancel` 的位早就有了（`Session.reserved`，§3.3），问题是**没人读它** ——
宿主回了「已取消」而编排器照跑不误，那比压根没有这个位更坏。P7-5a 把读者接上：

| 读点 | 位置 | 拦下什么 | 门禁 |
|---|---|---|---|
| 轮顶 | `orch_loop` 每次迭代第一句，**排在记 turn 额度之前** | 旗标立着就一次请求都不发，也不动 `turns_used` | `agent_cancel` B |
| 每个工具调用之前 | `orch_do_calls` 循环顶（不是整轮一次） | 一轮里几个并行调用，取消多半落在第一个跑完的间隙 | A |
| 审批自旋里 | `host_approve` 的 pump 循环，以及发帧之前那一眼 | 不等人答到墙钟，也不向已经不等人答的轮次发帧 | H |

三条口径是这次落地真正花时间的地方，光有「看一眼旗标」都不成立：

- **取消位只有一个所有者、一个读者**。所有者是 `session.bs`（置/清），读者是
  `orch_cancelled`（经 `tool_ctx_session` 借来的会话指针）。两处各存一份「取消了吗」
  必然互相代答，所以 `ToolCtx` 不复制那一位。
- **日志必须自洽**：被跳过的每个 `tool_call_id` 都补一条 `role=tool` 的
  「已取消，未执行。」。悬空的 id 会让下一轮请求在模型侧直接判协议错 —— 比这一轮白跑
  难查得多。这一条是真代价：删掉补写，只读 id 配对的断言全绿，而**下一轮跑得通不通**
  才红（`agent_cancel` 36→48 那一段）。
- **作废的一轮不销毁产物，只拦住后面的动作**：已生成的 assistant 正文照旧入日志，
  轮末快照（`plan_passed` / `plan_left`）照旧读得到，计划照旧被 `tree_plan_clear` 回收，
  对话**照旧落盘**（`m_session_prompt` 早先是 `st < 0` 就跳过 `sess_save`，于是盘上那本
  与内存那本讲的是两个故事，现改为落盘后再回错误码 —— 轮次错误仍是要据以行动的事实）。

清旗标只有一个地方：`m_session_prompt` 开头。上一条的取消不该掐死下一条，
而 `session_clear_cancel` 之外的任何「顺手清一下」都会把这一位变成没人负责的公共变量。

门禁 `tests/cases/agent_cancel.bs`（48 项）按 A/B/C/D/E/H 六行读数打分；
`D`（旗标立着 → 收尾门一句不推）与 `E`（同一卷、旗标清掉 → 两句提醒、`-72`）成对，
缺一条另一条就是空证。

### 预算护栏：跑光是事实，事实得说出口

额度这本账在 P7-5b 之前只有两处「说出口」的地方 —— 守卫那两句理由（「工具调用额度已耗尽」
「本轮墙上时钟已超预算，请收尾」）。轮顶与 `orch_ask` 拿到 `BUDGET_ERR_EXHAUST` 就直接
`return`，于是留下两个洞：

1. **日志断在半截话上**。那一轮的对话没有结局：模型最后一条 assistant（常常正带着工具调用）
   之后什么也没有。下一轮、或重启后读盘，看到的是一份不知死于何处的历史。
2. **宿主只知道「-21」**。而轮次跑光（该加额度重跑）与 token 跑光（该去裁提示词）是两种
   完全不同的处置；一个码把这句话咽回去了。

补法各一处，都不新造账本：

| 缺口 | 补在哪 | 口径 |
|---|---|---|
| 轮末没结局 | `orch_run`：`orch_loop` 回 -21/-22 时补一句 `orch_budget_say` | 以 `role=user` 压在日志末尾 —— 是系统向模型交代，不冒充模型说过的话；下一轮它就在请求里，模型读得到 |
| 不知道哪一格 | `budget_spent_kind`（`tool_ctx.bs`） | 对**同一本账**的第二次读，判定口径与 `budget_charge` 逐字相同；按 turns→compiles→tools→tokens→wall 点出先见底的一格，没见底回 0 |
| 宿主读不到 | `session/prompt` 的 result 多一格 `budget_spent` | 取在 `orch_run` 之后、预算 `free` 之前 —— 晚一步那本就没了 |
| 纯叙述的一轮不抬头 | `orch_loop` 轮顶补一次 `BUDGET_WALL` | 守卫只在**真有工具调用**时量钟；一句工具都不调的一轮可以永远不超时间 |

三处刻意不做：

- **超额读数不夹回上限**。`turns=3/2` 就写 3/2 —— 「超出多少」本身是事实，夹回 2/2 是把它抹平。
- **取消那一轮不写这句**。这句说的是「额度没了」，被人掐掉的轮次说的是另一件事，两者不许混；
  那一句实况由工具回执「已取消，未执行。」承担（见上一小节）。
- **编译额度的超额只是一条工具结果**。内循环的裁判不能反过来把选手罚下场：模型拿到
  「编译额度已耗尽，请基于已有诊断收尾」之后这一轮仍然继续，它还有机会交代结论。

门禁 `tests/cases/agent_budget.bs`（54 项）分六档钉这些：一 turns（停在轮顶，最后一次请求
不发出；加额度后再跑，那句收尾必须出现在新请求里）、二 tokens（同一格 -21 但点名 tokens，
且撞上限那一轮连工具都不开工）、三墙钟（专属码 -22，其余四格读数是干净的 0/上限）、
四编译（以结果回报、轮不断）、五两个对照组（没跑光、没挂预算 —— 都不许多写一个字）、
六宿主读数。变异逐条打靶，每格都有专属靶：删轮末那句 → 11 项红（一/二/三档的收尾句靶
25..28、46..48、55..56 加进不了请求的 31/32）；`budget_spent_kind`
的 turns 那一行不点名 → 24/26；判定 `>` 改成 `>=` → 22/23 外加九项连带读数；
读数夹回上限 → 27/32/48；
收尾句改用 `assistant` 身份 → 28；轮顶不量钟 → 三档全红（51..56）；编译不记账 → 63/66/67；
宿主少回那一格 → 83（全门禁里唯一的靶）。

反方向的靶（「不该写的一个字都不写」）不在本门禁，在 `agent_cancel`：把那句扩成
「任何负码都补一句」时本门禁 54 项全绿 —— 它只钉「该写的写了」—— 而 `agent_cancel` 的
35（会话行数）与 45（取消那一轮的 `额度已尽` 计数）同时红。两个门禁各管半句，缺一个就是空证。

### 轮末要说完结（-51..-55，以及编排层自判的 -73/-74）

额度那一档修过的病，收发这一档一直在生：`orch_ask` 拿到非 0 就把整个 `LlmResponse` free 掉，
只带走一个码。亏在行层其实**为每一种断法都现备了一句可以直接回灌的话** —— `llm_wire_fail`
造出来的 "上游返回 HTTP 503：…"、"chunked 解码后的总长超过 2MB 上限，已放弃"、
"上游连接在发送请求阶段断开"。那句停在 `err_msg` 里，跟着 resp 一起没了：下一轮读日志的人
看见的仍是半截话，宿主读到的 -53 同时可能是限流、连不上、体量超限三种处置方向。

| 缺口 | 补在哪 | 口径 |
|---|---|---|
| 那句活不过 free | `orch_ask`：free 之前 `tool_heap_dup_text(llm_response_msg(resp))` 抄进 `OrchCfg.err_msg` | `tool_ctx.bs` 早就写着「跨轮存活的文本一律经此复制」，本案是这条规则在失败出口上漏的一格。一份 cfg 至多一条：失败即终止本轮，抄的是唯一那一条 |
| 轮末没结局 | `orch_run`：`orch_llm_err(st)` 为真时补 `orch_llm_say` | 与额度那句同款 —— `role=user`，向模型交代，不冒充模型说过的话 |
| 孤儿 | `orch_cfg_free` 清 `err_msg` | `orch_run`/`orch_cfg_free` 的出口负责清 Tier-2 是既有义务，这一块恰好跨过一次失败轮 |
| 宿主读不到 | `orch_err_msg(cfg)` | 回 0 有两种来路（没失败过 / 失败时行层本来就没话），由 `orch_run` 的返回值分诊 |

三条界线：

1) **只对「这一轮没有可用回答」说话**：-51..-55（收发层断的）加 -73/-74（编排层自己判出的：
   话被 `max_tokens` 切半、200 但内容全空）。-56/-57/-58 是注册表与分配的自家缺陷，
   -71/-72/-75/-76 是配置残缺、收尾门、载体分配与取消，对模型编一句"收发断了"
   等于造一句假话 —— 与额度那一档「没挂预算就一个字都不写」同样的处置。
2) **取消不说**。那是人按的，实况由工具回执「已取消，未执行。」承担（见上一小节）。
3) **空诊断也要说，但不替它编**。`-52` 那一档行层本来没话，那句写的是「行层没给出诊断」——
   码才是那件确定发生了的事。

门禁 `tests/cases/agent_llm_error.bs`（38 格）里两个对照组各管一件事：`-58` 那一档钉住
「放宽到一切非 0 就红」（少它则 `return code != 0` 本门禁全绿），正常收口那一档钉住
「不许多写一个字」。`python3 tests/mutate_llm_error.py` 四刀：不抄诊断 → 7 格、
轮末不说话 → 12 格、判定放宽 → 62 格、冒充 `assistant` → 26/44。
**有一处测不到，写在这里而不是装作钉住了**：删 `orch_cfg_free` 里那句 free 不产生任何读数 ——
Tier-2 没有计数接口，本仓库量不到泄漏。

一处行为改动的代价也要留下：`agent_host` 的 5 格与 `prompt_build` 的 `t16.count` 各 +1。
那些轮跑的就是「未注册传输 → -51」，以前它们各自留下一份没有结局的日志。
`bug.md §66.4` 记的是这一笔，读法同 `§65.4`：**红了先读形状**，别把「期望没跟上意图」
读成「实现坏了」。

#### 话没说完的那一轮（-73）：判据的形状与位置各钉一档

`-73` 在码表里写着「输出被 max_tokens 截断」，判据却写成 `content == 0 && raw == 0` ——
只算端点在第一个 token 之前就切断那一种。真端点实测的是另一种：把 `max_tokens` 压到 32，
回一段 15 字节的残句加 `finish_reason=length`，编排层照旧回 `rc=0` —— **一句没说完的话被当成
模型收工了**，宿主读到的是成功。两笔改动：

| 缺口 | 补在哪 | 口径 |
|---|---|---|
| 形状只认一种 | `when fin == FIN_LENGTH`（不再问内容空不空） | 残句与否都算截断；`finish` 是端点自己给的读数，比"有没有字"更近一层 |
| 位置在门后 | 同一道判据**挪到收尾门之前** | 收尾门判的是「说过要改动却没落盘」，半截话没说完整 —— 不许拿去判；否则白花两发提醒、最后报的是 -72 而不是真因 |

截断的**工具调用**不算截断：那一档在上面就 return 了，arguments 到不了合法 JSON 时由参数解析
与守卫逐条判，本轮继续。界线写在**位置**上而不是补一个 `calls == 0`：走到这一行本来就没有工具
调用，多写一遍就是两个答案（§62）。这一处由五档（截断的 tool_call 照旧执行）接住，删不删同
行为的判据不配有一格。

门禁 `tests/cases/agent_trunc.bs`（56 格，假传输 `etrunc` 出四种端点形状）分七档：有残句的
截断、顺序（`GOAL_EDIT` 一个文件没写时回的必须是 -73 而不是「收尾被拒」、`gate_used == 0`）、
没带 `max_tokens` 时要说"端点自己的上限"而不是 `max_tokens=0`、200 但全空（-74）、截断的工具
调用、-72/-75 与正常收口都不许多写一个字、宿主读数。`python3 tests/mutate_trunc.py` 七刀：
判据退回历史形状 → 19 格、判定挪到执行工具之前 → 61-64、挪到收尾门之后 → 31-34、专属原因
接不上 → 16/18/42、空 200 那句接不上 → 54/55、上限读数丢臂 → 42/43、冒充 `assistant` → 17/44/56。

`-54` 那一臂同期补了四句点名（无键 / `null` / 空数组 / 不是数组）与"端点开口就带原话"：
`agent_llm_min` 的 `t2s-*` 九行是一张 4 片段 × 4 来路的表，`python3 tests/mutate_provider.py`
六刀（并回一句、认错 null、不听原话、只认对象型 error、只回原话不点名、退回调用点单句）。

---

## 八、磁盘 schema

| 文件 | 内容 | 预算 |
|---|---|---|
| `.agent/ckb/index.json` | `CkbUnit` 数组，**键按字典序**（确定性序列化契约 §17） | ~6MB / 8k 单元 |
| `<store>/<account>/<id>.json`（P4-1；`store` 由宿主给定，惯例是 `workspace/<account>` 的上一级） | `{version,id,account,turn,created,last,state,tokens,rows[{role,content,tool_call_id,tool_calls,tokens,ts}]}`，**键序即写入序** | 裁剪保首尾丢中段；内存行数 < 磁盘一半即拒写 |
| `.agent/memory/{bugs,facts,prefs}.json`（P6） | `{"version":1,"entries":[{"count":..,"fix":..,"key":..,"ts":..,"val":..}]}`，**每条链恒按 key 升序** ⇒ 插入顺序永远进不了文件 | bugs ≤1024（满了挤掉最差的一条）、facts ≤256 / prefs ≤64（满了拒收 `−122`）|
| `.agent/profiles/<provider>__<model>.json`（P6） | `{"fail":..,"lessons":[..],"model":..,"pass":..,"probe_ms":..,"provider":..,"version":1,"verdict":"HINT"}`，**键按字典序**、`lessons` 恒按文本升序 ⇒ 学到先后进不了文件；`provider`/`model` 是档内自报户口，装载时与文件名对不上即整档拒收 | ≤16 教训 × ≤256B；规则文本预算 2048B（`PRF_MARK=64` 给尾标留位） |
| `.agent/skills/*.md` | 技能（过程性），**mtime 热加载** | — |
| `.agent/telemetry/{turns,compiles}.jsonl` | 步数/编译/收敛遥测 | 追加 |
| `config/providers.json` | provider 列表；密钥只存**环境变量名**，值不落盘 | — |
| `workspace/<account>/` | 每账户一目录，写入围栏根 | — |

索引入库三门禁：编译门禁 + 结构门禁 + 重名改名；
`ckb_save_index` 的**退化覆盖保护**（磁盘健全而内存表 <1000 行时，无论 force 一律拒）必须实现
—— 防误写毁库。

记忆表（P6）把这条规矩抄了一遍，另加两条它自己需要的：

- **计数不再塞进 value 字符串**。老写法 `"count=37|fix=…"` 把三个字段压成一个串，
  于是"按使用度淘汰"要先解析字符串才能比大小 —— 排序键藏在载荷里，等于没有排序键。
  现在 count/ts/fix 各自一格。
- **坏档不当空档用**。`version` 不认识、`entries` 不是数组、有一条 key 不合法 ⇒ 整张表装载失败
  并返回负码，**不会**交出一张空表。空表会让下一次 `mem_save` 合法地把磁盘上的记忆清零。
- 溢出策略是三张表各不相同的，故三张表分开存；共同点只有一条：**新来者不参与淘汰**
  （它恒为 count=1、ts 最新，让它参选就等于满表永远进不来）。
- 渲染给提示词时**整条原子**：装不下的那一行宁可不写，但没写的条数必须由尾行 `(+N 条未列…)` 说话，
  且这份预算只在有正文时才扣 —— 否则小容量下连"我截断了"这句话都发不出去（§沉降会说话）。

---

## 九、内存纪律（长跑服务的生死线）

`main()` 自动进入 Arena 模式，`free()` 是 no-op，块只由 `hub_arena_reset()`/atexit 回收。
故：

1. **瞬态（Tier-1 arena）**：单轮的请求体、响应、工具输出、索引查询结果 ——
   每轮收尾 `hub_arena_reset()`。
2. **跨轮存活（Tier-2 真堆）**：会话消息、索引、画像、记忆、注册表行 ——
   一律 `hub_heap_alloc`/`hub_heap_dup`，显式 `hub_heap_free`。
   错放进 arena 的数据下一轮即失效，这是本子系统最难查的一类 bug。
3. **RSS 三轮收敛 —— ⚠️ 判据存在，门禁从未建立**（bug.md §80.2）。
   原文这里写的是「进门禁」，**那句话是假的**：严格量过，
   `tests/` 里测量 RSS 的只有 `tests/bslsp_corpus.py`（测 **bslsp**）与
   `tests/bshost_serve_cross.py`（测 **bshost**），**两个都不碰 agent**，
   而 `tests/cases/agent_*.bs` 里含 RSS 的**零个**。
   **被「借用」的那个判据存在，但从未被套到本子系统上** ——
   而这一格是 §二（agent 是核心、长期在服务器上跑）的整个要求最终的落点。

   要建它，量的必须是**周期级回收真的发生了**那个循环：
   `host_serve_line` 返回后由**外层主循环**调 `hub_arena_reset()`。
   现成范例是 `tests/bshost_serve_cross.py`（Python 驱动 + 逐行读标记 + 采
   `/proc/<pid>/status`，判据取「末两轮差 ≤ 2048 kB」）。
   三个已量到的前提见 bug.md §80.2（其中一条：**全库没有任何 `.bs` 读过 `/proc`**，
   而 `hub_text_find` 收 `HubText` 不收裸缓冲）。
   **量错单位的结果是一个绿的、什么都没量的门禁** —— 那比如实记着的缺失更坏。
4. 子进程（编译、bash）走 `ulimit -v` + `timeout` 隔离，且经 `proc_capture`；
   长驻子进程走 socket 路径，不走 bash 工具。
5. **一个单元、一种所有权**（bug.md §12.2.1，实测 glibc abort）：跨模块传的 8 字节
   out 单元，**禁止先装借用串再改指堆块** —— 两种所有权同时指向一块 Tier-2 内存，
   出口各 free 一次即双重释放。`tool_take_path` 因此直接 `tool_path_resolve_into(…, out)`，
   不留中间 unit。同理：`ToolArgs` 拥有的键值只由 `tool_args_free` 释放一次，
   工具内需要跨出口存活的路径串一律解析进**自己的** out 单元。
6. 失败出口**先取消息再释放**：工具的失败句子在 `hub_free(abs)` 之前构造完，
   否则 `hub_format` 会读到已释放的参数（`hub_format` 返回 arena 串，本身不需释放）。
7. **三份进程级状态已全部退役**（P7-5c）：`G_PB`（一个进程一个构建器）、`G_HOST`
   （一个进程一个宿主）、`G_TC`（一个进程一个「本轮 ctx」）曾是同一道墙的三张脸 ——
   两条回调缝（`fill` 与 `approve_fn`）带不出回调用户上下文，于是「一次只跑一轮」
   变成实现强加的限制。现在缝各带一个 uctx（`fill(链, uctx, ctx)` /
   `approve_fn(uctx, ctx, what)`），这三样状态改由各层自己持有：构建器随宿主、
   宿主由调用方建、本轮 ctx 随 cfg。**别只拆一个**这句话也兑现了：三份一起走的，
   正面证据是门禁 `agent_multi`（两宿主两账户在一行进程里 A→B→A 交错三轮，
   任何一处漏上下文都会露在「第二次 A 读到 B 的东西」上）。

---

## 十、API 供给：四层注入（需求 11 的答案）

不采纳「把仓库训练进模型」（无 GPU；适配器对精确签名召回不稳，而 BS 一字之差即编译失败；
仓库天天变、适配器天天过期）。改为四层，各有预算：

| 层 | 内容 | 预算 | 载体 |
|---|---|---|---|
| **L0 常驻能力地图** | 每**目录**一行「目录 → 模块/fn/view/const 计数 → 首个动词」 | ≤1.5KB，永不超；装不下的域数出来（`(+N 域未列)`） | `ckb_capability_map` ✅ |
| **L1 按需检索工具** | `api_lookup(query, top_k)` / `api_detail(module\|fn)` | 受 `out_cap` 约束，**以工具返回值进上下文** | `tools/api_lookup.bs` ✅ |
| **L2 作用域预取** | 改哪个文件，就按 `import` 图注入它**直接**依赖模块的 fn 声明行 | 每文件 ≤2KB，装不下要说 `(+N 项未列)` | `ckb_scope_api` ✅ |
| **L1 用法示例** | 整树扫描第二遍按「标识符 + `(`」给函数单元挂**第一条真实调用点**（`example`，≤200B）；模块单元仍用头注释 `@usage` | 渲染里签名下多一行 `用法: …` | `ckb_example_pass` ✅（2026-12-14；L4–L6 8,753 单元 1.5 秒） |
| **用层标签** | 每条检索结果带 `[L1]…[L6]` / `[RT]` / `[TEST]` 标签；`api_lookup` 结果前另印一行用层提示（优先 Hub 抽象，L2+ 不直接调 `hub_ptr_*`/`hub_mem*`/`hub_alloc`） | 模型在同一决策点看到「选哪层」 | `ckb_layer_tag` ✅（2026-12-14） |
| **L3 编译器兜底** | `--json-errors` 每条带「改法:」与建议签名，错误码触发定向再检索 | — | `tools/tool_compile.bs` |

编译器是终审，前三层只需**大概率对**。
索引原料是 G3 独有的头注释约定（`@title/@layer/@description/@related/@ai_keywords/@usage`）——
比老版按实现体抽取更准。**这也是每个 `.bs` 必带头注释的第二个理由。**
现状：**L1 两件已挂载**（`api_lookup` / `api_detail`，注册表因此从 5 件变 7 件；
其后 `plan` 与网络通讯三件（`mail_send`/`mail_read`/`notify`）接入后共 11 件，见 §七），底座是
`ckb/index.bs`（扫描/打分/渲染/存取四件事）；**L0 也已落地**（`ckb_capability_map`，
按目录分组、有序 top-K 组表、1.5KB 硬预算 + 未列域计数，见 §十之末与 bug.md §19.6）；
**L2 的底座也已落地**（扫描器在顶层认 `import "…"` 并记边，`ckb_scope_api` 渲出一个文件的
直接依赖，`ckb_save_index`/`ckb_load_index` 存取 `edges`，索引格式因此升到 version 2，
见 `ckb/index.bs` §十二与 bug.md §19.8）。
**接线也已落地**（P5 `prompt_build.bs`）：L0 地图与 L2 预取由 `pb_render` 渲进系统提示，
`pb_install` 就地改写链首 system 行，`pb_fill` 是 `OrchCfg.fill` 的实现体。
「本轮点名了哪些文件」不另立状态 —— 从链尾 `PB_WINDOW=16` 行里 assistant 的
`tool_calls` 反推 path（去重、取最后 `focus_max` 个、按字典序排版），
所以预取的输入和真发生过的动作不会漂移。**宿主接线也已落地**（P5 收尾）：
`host_mount_prompt(h, index)` 建并挂 `PromptCtx`（挂两次即 `HOST_ERR_DUP`，构建器随
`host_free` 一起释放；它不再复位任何进程级状态，P7-5c 起 `G_PB`/`pb_mount`/`pb_current`
三件套都已退役，要看「这个宿主用的是哪份预算」只能问 `host_prompt(h)`），`m_session_prompt`
在 `orch_cfg_new` 之后无条件 `orch_cfg_set_fill(cfg, pb_fill, hv.prompt)` —— uctx 不是
构建器时 `pb_fill` 不动链，所以这里不判 `hv.prompt` 是否非 0：少一个分支就少一处
「接了但没生效」查不出来的地方。索引装载
（`ckb_load_index` → `ckb_default_set`）仍是**可执行入口**的职责，而带 `main` 的那个入口还没建，
故 `host_mount_prompt` 目前只被门禁调用过 —— 见 §3.6 与 bug.md §23。
按目录而不是按模块聚合是刻意的：全库上百模块，一模块一行最省也 ~5KB，预算一破这条层就废了；
而模型缺的那层知识本来就是「该去哪个前缀族找」，目录正是那一层。
另外**索引装载是宿主职责**（★给了 `--ckb-scan` 就以源树为准：旧索引丢弃重扫 —— 库天天变，旧签名被当权威比没有索引更坏）（P4 `agent_host`：`ckb_load_index` 或 `ckb_scan_paths` 后
`ckb_default_set`），未装载时两件工具都回 `-91` 并明说是宿主没做，而不是让模型反复重试查询。

---

## 十一、模块清单与落地状态

```
L6-app/agent/
  # 既有（P1 后 AgentTool 布局已重构为 80B 带 call_fn）
  hub_agent.bs  agent_verbs.bs  acp.bs
  # P1b 已落地（P1c/P1d 在其下追加，见两处标注）
  tool_ctx.bs        # 错误码族 + ToolCtx + LoopBudget + ToolResult + 预算/审批常量（P7-5c 起「本轮 ctx」不再另存进程级绑定）
  tool_path.bs       # 归一化与工作区围栏（PATH_ERR_* -31..-36）
  agent_tool.bs      # 注册表 + row_* 访问器（§二 第 5 条逼出的形状）
  tool_args.bs       # ToolArg/ToolArgs 入参载体（不走 json_decode，见 §三 3.1）
  tool_guard.bs      # 唯一调用路径：围栏 / 红线 / 审批 / 预算 / 截断
  tools/tool_common.bs   # take_path / take_reason / sh_quote / replace_all
  tools/{tool_read,tool_write,tool_edit,tool_bash}.bs
  tools/tool_compile.bs  # 子进程编译裁判：check / emit-c，content 走一次性副本（CMP_ERR_* -61..-65）
  tools/tool_run.bs      # 执行模型写的代码（D-30）：exit 码 + stdout/stderr；2026-12-25 从 tool_compile 拆出
  tools/registry.bs      # 挂载点：十九件（read/write/edit/bash/compile/run/api_lookup/api_detail/plan/context/mcp/task/anim/image/mail_send/mail_read/notify/remember/doc）；MCP 工具由 mcp/broker.bs 动态追加进同一张表
  llm/llm_transport.bs   # 传输注册表 + LlmEndpoint（auth 永不入消息）
  llm/transport_http.bs  # http 行：自写读环（hub_http_send 的 8192 缓冲会截半条 JSON）
  llm/llm_wire.bs        # 报文层唯一一份：拼请求 / 定边界 / 三型收满判定（CL·chunked·EOF）/ 结算与诊断回灌
  llm/llm_provider.bs    # IR 装配请求 + 解析响应 + llm_chat 一轮
  msg_log.bs             # 消息链（assistant 的 tool_calls 以 RAW 逐字节回填）
  orchestrator.bs        # 外循环 + 收尾门（含「申报的树得跑完」那条）+ 参数回灌 + 工具结果落到树状态的 orch_tree_evidence + 轮末快照 plan_passed/plan_left + 额度跑光那句轮末收尾 + 遥测计数（ORCH_ERR_* -71..-76）
  journal.bs             # P1-06 断点续跑：每会话 JSONL 追加日志（turn_start/tool_start/tool_end/turn_end/resume）+ 幂等工具键（工具名 + crc32 参数）+ 未完成轮判据 + 崩溃轮已完成键清单 + journal_scan_open/system/health open_turns + session/resume + bsagent --resume-once + journal_tool_count
  idle.bs                # P2-01 空闲调度器：JSONL 工作队列 + 风险/预算选题（低风险自动、中风险通知、高风险阻塞）+ 7 天模拟；原子落盘；agent_host idle/pick、idle/done RPC；bsagent --idle-once / --idle-loop / --idle-max / --idle-max-tokens 自动跑；退出打 idle 摘要行
  fix_ledger.bs          # P2-02/P2-05 修复账本：每账户 JSONL 追加（症状/根因/补丁/验证）+ 关键词/签名回查最近同类；agent_host fix/record、fix/find RPC
  repair_plan.bs         # P2-02 自修复四阶段状态机：reproduce→locate→patch→verify；复验失败回 locate，到上限 stopped；可挂 fix_ledger 先验；agent_host repair/start RPC
  notify_queue.bs        # P4-02 通知队列：每账户 JSONL（decision/approval/failure），add/add_unique/ack/count/digest（只列未确认，按级分组；add_unique 带时间去重（已确认也算，窗口内不重复入队）；add_unique_global 跨账户去重），原子落盘；agent_host notify/digest、notify/ack RPC
  audit.bs               # P4-02 审批审计：每账户 JSONL（ask/answer + request 号 + 问句/allow-deny + 毫秒时间戳），只追加不重写；audit_find/audit_find_since/audit_find_kind/audit_trim + agent_host audit/find RPC（since_ms/kind）；行内含 actor
  backup.bs              # P3-06 备份/恢复：store 递归打 zip（stored）+ 按条目恢复；传子目录即按用户/会话选择；条目名过 mf_rel_ok 防 zip-slip；MODES 条目保留权限；二进制读写不经 strlen
  backup_enc.bs          # P3-06 备份加密：HKDF-SHA256(随机 salt, 口令) → AES-256-GCM（随机 IV）；magic+salt+iv+tag+ct；错口令/改 tag 均失败
  autonomy.bs            # P2-06 自治等级：L0–L4 策略表（读/写/执行/出网/合并/部署 → allow/ask/deny）+ kill switch；越级一律 deny；tool_guard 已接（DENY 直接拒、ASK 强制审批）；bsagent --autonomy/--kill-switch
  tool_package.bs        # P2-03 自扩展工具包：manifest 格式与静态校验（name/version/entry/test/risk/approval/effects/progress + 路径越界）+ tool_package_name/risk 注册前取字段；不编译/不注册
  tool_package_registry.bs # P2-03 工具包登记：先过 validate 再写 <store>/<account>/tool_packages.jsonl；按 name 查最近一条；重名拒绝
  tool_package_check.bs  # P2-03 工具包编译/测试：validate 后对 entry/test 各跑一次 --check（proc_capture + timeout/mem）
  tool_package_canary.bs # P2-03 工具包灰度/回滚状态：每账户 JSONL（name→canary/stable/rolled_back），按 name 取最近状态；tpc_rollback/tpc_promote/tpc_report
  manifest_util.bs       # 工具包/插件共用的 manifest 判据：名字/语义版本/相对路径/文件存在性/枚举
  hub_plugin.bs          # P2-04 hub 插件合同：manifest（name/version/abi/entry/capabilities/risk）静态校验 + hub_plugin_caps 能力发现；不加载/不执行
  hub_plugin_registry.bs # P2-04 插件登记：先过 validate 再写 <store>/<account>/hub_plugins.jsonl；按 name/capability 查最近一条；重名拒绝；hpr_remove 卸载
  hub_plugin_conformance.bs # P2-04 插件 conformance：manifest capabilities 必须逐项包含必需能力（逗号分隔）
  # P3 已落地（索引底座 + 整树扫描 + L0 地图 + L1 两件检索工具）
  ckb/index.bs           # 扫描 / 检索 / JSON 存取 / 退化覆盖保护 / 整树扫描 / L0 能力地图 / L2 import 图（CKB_ERR_* -91..-93）
  tools/api_lookup.bs    # query+top_k → 「种类 名字 (文件:行) + 签名」；未装载即 -91 说清宿主职责
  tools/api_detail.bs    # 精确名（含模块路径）取详情；未命中指回 api_lookup
  # P4-1 已落地
  session.bs             # 身份白名单 / 确定性 JSON 存取 / 保首尾裁剪 / 退化覆盖保护（SESS_ERR_* -81..-85）
  # P4-2 已落地（帧层）
  rpc_frame.bs           # 一行一帧的 JSON-RPC 2.0 编解码，无 I/O 无状态（RPC_* 线上码 -32700..-32000）
  # P4-2b 已落地（宿主：派发 + 会话挂载 + 反向审批）
  agent_host.bs          # 五方法派发 + stdio 主循环、会话链按账户挂、审批「泵到答复 / 墙钟 / 泵额度」三连限、`ui/show` 反向下发（`host_show_frame` 装配 + `host_show` 泵给对端，发不出去回 -109）（HOST_ERR_* -101..-109）
  # P5 已落地（系统提示构建器：需求 11 的四层在这里合流）
  prompt_build.bs        # 骨架 + L0 地图 + L2 预取 + 画像规则 + 任务树段渲成一段有预算的系统文本，就地改写链首 system 行；sink 整段读写、装不下必说话（PB_ERR_* -111/-112、PB_UNCHANGED +1）
  # P6 已落地（分级记忆 + 模型画像：跨轮存活的两样东西）
  memory/store.bs        # 三张表各自的溢出策略 / 链恒按 key 升序换取字节确定性 / 坏档不当空档 / 退化覆盖保护 / 渲染整条原子且截断必说话（MEM_ERR_* -121..-126）
  llm/model_profile.bs   # 档位只由对照探测决定、运行期计数只决定要不要追加保守策略 / 教训去重且按文本升序 / 合成文本抬头整块、少列必说话（装不下就整段不给）/ 装载认档内自报的名字（认不出主人即整档拒收）/ 访问器一律交出可释放的副本（PRF_ERR_* -131..-137）
  # 本轮落地（任务树与计划硬校验：§七 的那道门在这里）
  task_tree.bs         # 单一写入口建树（重名/缺字段/满员当场拒且不留半个节点）/ 判环带「已看过」表 / 状态机与重试额度 / 失败沿依赖传播 / settled 与 passed 分开 / 渲染与 ready 各有字节预算、少列必说话、连尾标都写不下就整段不给 / 结构一变即作废上次结论（TREE_ERR_* -141..-149）/ 树的宿主是 ToolCtx，装与清只经 tree_plan_install/tree_plan_clear / 证据入口 tree_evidence：按 kind+申报文本对撞候选（PENDING/RUNNING/FAILED），命中即 begin+finish，失败当场向下传播（TREE_ERR_STATE -144 只留给「命中了却进不了 RUNNING」这种内账，工具层不看它）
  tools/tool_plan.bs   # 模型申报计划的唯一通道：换行分隔五字段行 → 建树 → tree_validate_plan（goal 由代码注入，不读模型的）→ 通过即装槽并回「现在可做」，退回即抄 reject_reason（PLAN_ERR_LINE -151）
  # 待落地
  # --- P2f 的两行已落地，登记在 §三 3.4 与 §十一 上面的 P1c 段（llm_wire.bs / transport_http.bs 同一处）---
  # llm/transport_https.bs   # **已落地**：TLS 1.2 客户端行（唯一套件、SNI、系统 CA 信任库、会话跨 exchange 复用、无降级臂）
  # --- 以下三行已落地，从「待落地」挪到 §13.2 的位置登记（G2～G5）---
  ui_template.bs     # 模板目录注册表 + tpl_find_ops 唯一查找点 + build_fn + ui_validate_tree 六判（§十三，TPL_ERR_* -231..-237）
  ui_page.bs         # 页面栈 + waits 判定 + 一次 show 的压栈路径 + **ui/event 的裁决与出处入账**（§13.5）
  ui_stream.bs       # 已落地（§13.6）：OrchCfg 八组计数 → progress 帧 + 合并窗口 + coalesced/QUIET 两本账
  prompts/*.md

  # 同时需要的既有改动（不是新增文件）
  msg_log.bs / session.bs   # **已落地**：MsgRecord 加 `node_id: Ptr @ 56`，SIZE 56 → **64**（原先写的 72 是估的，按 packed 布局实算是 64），磁盘 rows 多一键（§13.5）
  agent_host.bs             # 派发方法集 + ui/event（通知）；回执渲染 ui_rejects / ui_degraded（§13.4）
  tool_guard.bs             # 第四条保护红线：不得写 resource/**（§13.7）
  L5-pipe/render_pipe.bs    # 目标表加一行 "a2ui"（§13.1 三条理由）
  core.bs                   # 1237..1240 登记 + 既有区间上限推到 HUB_UI_STREAM（§一）
```

`ckb/index.bs` 落地的只是**底座**，四条刻意的口径记在这里，免得后来者以为已经齐了：

- **`CkbUnit.score` 字段留着但不写**。检索分只存在于一次调用的候选表里，绝不写回共享单元 ——
  P4 起索引是多会话常驻的，往里写分数就是把数据竞争埋进底座。
- **L2 只做一跳，且只记「写过 import」不校验目标存在**。边表是**追加序 = 文档序**：
  存取往返因此逐字节不变（链表头插会把次序翻一面，每存一次翻一次，「载入等价」就成了假命题）。
  传递闭包没做 —— 环形依赖要带 visited 集，而 2KB 预算本来装不下三跳的签名。
- **打分不是全文检索**，是四档整数（精确名 1000 / 整串包含 300 / token 命中名字 40 或 sig 15 /
  命中 example 10），切不出 ASCII token 的查询（中文关键词）退化为整串子串一档。
  它只负责「大概率把对的那条排到前面」，终审永远是编译器（§十 末句）。
- **L0 地图的进表集合按字典序定，不按遍历序**。组表是有序插入的 top-K（`ckb_l0_place`）：
  追加式固定槽表会把「哪些目录进得了 prompt」交给 readdir，同一棵仓库换台机器换一张地图。
  与此配套的三条：预算 1536 硬顶、每行为标记预留 48 字节、装不下的域数出来而非静默少列。

`session.bs`（P4-1）的四条口径记在 §3.3，这里只记它的门禁 `agent_session` 钉住了什么：
注入名（`../x`、`a/b`、空、33 字节、大写、中文、含 `.`、含 `;`）全拒；
`save→load→save` **逐字节**自洽，含 `tool_calls` 原文与每行的 `tokens`/`ts`；
裁剪只丢中段并报条数 —— 三条改接路径（留头丢中、头一条不留、头尾都不留）分别断言，
无解裁剪（头尾之和超上限）一条都不动；退化保护端到端可拒且**磁盘一字节不变**，`force` 才放行；
坏档（版本不符 / 缺 `rows` / `rows` 非数组 / 非 JSON）一律载入失败而非当空档；
`session_open` 因此也**不顺手新建** —— 盘上没这条档就是回 0，「有没有」与「建一条空的」
不能是同一个返回值，否则 `session/new` 报不出 `mounted`，而新建那条还会丢 `ws_root`。
六条突变逐条验证过能红，见 bug.md §20.1。

`rpc_frame.bs` 的门禁 `agent_rpc` 有 64 条断言：入帧判定表 26 帧（三态合法 / 四种坏 id /
版本三态 / 方法两态 / params 三态 / 非对象根与空行 / 三种截断 / 尾随空白 / 中文方法名）、
出帧逐字节 17 帧（result 与 error 不共存、`data` 缺省整字段省略、setter 调用序不改键序、
通知无 id、中文与 `\n` 与引号的转义）、拒绝与边界 11 帧、`carry_id` 八态。
**它反过来抓到一个真缺陷**：首版把 `id_kind`/`id_s` 留到函数末尾才写回，
于是 params 那一档的拒绝把已经判好的 id 丢了 —— 三条 `t4.params-*` 当场红。
14 条突变（截断门 / 版本比较 / 空方法 / 坏 id 拒绝 / params 类型 / id 落盘 / 根键名 /
换行扫描 / 一次渲染 / 响应空体 / 方法必需 / data 省略 / carry 丢 id / 通知判据）逐条验证能红。
接上宿主之后才发现这条缺陷只修了一半：id 虽然判完就落行，**版本与方法仍排在它前面**，
于是「版本写错」「方法为空」两类帧照样把 id 丢掉。id 块提到最前后，`agent_rpc` 有 9 条
期望随之重订（全是「这一行到底带不带 id」），见 bug.md §22.2。

`agent_host.bs` 的门禁 `agent_host` 有 199 条断言 / 200 行逐字节线上文本，钉的是**派发与拒的形状**：
建宿主的一切不合规入参（store/ws/account 空、`../etc`、`.`、33 字节）一律不建，外物指针当宿主用
拿不到回音；`host_mount`/`host_unmount` 是走得通的往返（挂两次只算一份、非会话不挂、摘不在链上的
不动链）；`initialize` 之前只有 `session/permission` 豁免（它拿 -105 而不是 -106，这才证明豁免生效）；
通知两种身份都不回话；坏 id 的帧带 `"id":null`、id 完好的帧必带原 id；`session/new` 的白名单、
DUP、从盘重开（`mounted`/`rows` 各指各的）；`session/prompt` **缺端点即 -104 且历史一字不动**，
而传输没注册那条 (-51) 才允许历史长一句；审批的九条拒出口逐条数 `deny_count`（1..9），
`ask_count` 只在帧真发出去后加、每种路径跑完审批链必空；反向帧能被本层自己解回一行请求；
外部答一次即出待答表（第二次答拿 -105，否则一次放行顶两次用）；`host_free` 之后待答表与
额度都随宿主一起没，换个账户再建一个是干净对象 —— 单例时代那句「复位后还能再建」现在
不成其为判点（两宿主**本来**就能并存，`t1` 里 alice 与 bob 各一个），真正的判点挪到了
`t19`：`uctx` 为空连该记给谁都不知道，拒且一遥测不碰；`ctx` 不认得这个宿主 / 宿主不认得
这笔的账户，一律 -12 且不惊动对端；`host_read_line` 的长帧（9000 字节一行）、CRLF 掉尾、
无换行收尾、空文件与 EOF 各一条。**`hub_readline` 不能用**：它 `fgets` 进 4096 的栈 buf，
一行超 4095 字节就断成两行、后半截不是 JSON，而「把一份文件塞进一句提示词」是本层日常。
12 条突变（DUP 判、无端点判、fail-open 收尾、从不读盘、`G_HOST` 不复位、通知恒回话、
墙钟判点、泵额度判点、`any` 标记、CRLF 掉尾、扩容上限钉死 4095）逐条验证能红，
见 bug.md §22.5。其中「`G_HOST` 不复位」这条在 P7-5c 之后**已无对象可改**（单例退役了，
`t2.singleton` 那格随之消失）：同一事实的非单例版判点是 `t19.cross-account-deny`，
它与其余五档突变一起重跑过，见 bug.md §35.7。
其中「墙钟 vs 额度」那两条是**改门禁而不是改代码**才分开的：
首版两条判点共用一组限值，去掉任一个都还是同一条断言红 —— 假覆盖，见 bug.md §22.3。
另一条只有差分跑看得见的：绝对计数器不许进逐字节期望（`t17` 印 `G_ASK_N` 原值，
里头含着 `t15` 按墙钟泵的次数，bshost 17 / bscc 16），见 bug.md §22.4。

`rpc_frame.bs`（P4-2）落的是**帧层**，四条口径：

- **换行分帧，不用长度前缀**。`transport_http.bs` 里已经手写过一个读环去收「半条 JSON」，
  那正因为对端按块给、不按消息给。长度前缀要么把那份状态机在这儿再写一遍，要么把它推给对端；
  行分帧只需「读到 `\n` 为止」，且 stdio 与 TCP 上同一条规则成立。
  代价是载荷不许含裸换行 —— 所以 render 在出口扫一遍并**拒发**（回 0），而不是信任每个 setter
  都记得转义：IR 的 RAW 节点是逐字节原样吐出的，一条就能把整条流带偏（门禁 `t16.raw-newline`）。
- **截断要在解码之前认出来**。解码器宽容，半条 JSON 常能解出个像样的 MAP，
  于是「少了尾巴」会被洗成 `-32600`（结构非法）而不是 `-32700`（不是 JSON）——
  而分帧协议最常见的故障恰恰就是半条消息。所以剥掉尾随空白后要求结尾是 `}`。
  它不是花括号配对校验（`}` 会出现在字符串里），只是一眼可见的截断门。
- **`id` 只有自己被拒时才丢**。null / bool / float / map / seq 四种 id 一律 `-32600` 且不带 id
  （一条发不回去的响应比一条报错更糟：客户端只能靠超时收尾，而超时在审批里等于拒）；
  但 `-32601`、params 非法那些帧的 id 是可信的，响应照带 —— `carry_id` 因此**不看 `code`**。
- **一帧只渲染一次**。render 无论成败都置 `rendered`，第二次回 0：键是往 root 上挂的，
  再挂一次就是重复键。要留什么，留 render 出来的那一行 Tier-2 文本 ——
  两个视图都住在 arena 上（包着 `json_decode` 的节点句柄，句柄不跨 arena），跨帧持有即失效。

ACP 现为进程内 HubMessage 协议（7 个子类型）。P4-2 在其旁边立了 JSON-RPC 帧层
（`rpc_frame.bs` 编解码 + `agent_host.bs` 派发），方法集：
`initialize` / `session/new` / `session/prompt` / `session/cancel`(通知) /
`session/permission` / `session/close`；stdio 与 TCP 双协议按 `initialize` 参数判别，

**`session/close`（2026-09-30 补）**：在那之前 `host_mount` 头插进 `AgentHost.sessions`，
而唯一的释放点是 `host_free`（= 进程退出）—— 于是每 `session/new` 一次，
一整条 MsgLog（Tier-2，随轮次超线性地长）就多挂一份，直到进程死。
这一条是那个增长唯一的出口：先落盘、再摘链、再 `session_free`；重复关如实回 -103。
实测（`bin/bsagent` 反复建/关）：**1500 个会话 RSS 恒定 2304 kB、零漂移**。
与 MCP 共存时同样由 `initialize` 载荷区分。**§十三 的界面投影要往这个方法集里再加两个**：
`ui/show`（服务端下发一页树，客户端只在同进程形态下直接收到）与
`ui/event`（客户端 → 服务端通知，§13.5）——**已落地**：`m_ui_event` 进 `agent_host` 派发表（`needs_init=1`，通知不回话），裁决全在 `ui_page_event`。键名只认 `gui/README.md` §6.2 那一份 `session/page/i/e/v`（2026-11-01 对齐，S6.2：早先宿主读 `id/node/event/value`，两侧各写一半谁都没跑通过；`i/e/v` 与树上三格同名，客户端原样搬即可，`params` 里也不再放与 JSON-RPC 顶层 `id` 同名的键）。`ui/show` **下行已落地**（`host_show_frame` 装一行、`host_show` 泵给对端，发不出去回 `HOST_ERR_NOUI -109`；门禁 `tests/cases/agent_host.bs` 的 t30 一组），端到端闭环由 `tests/cases/agent_ui_page_roundtrip.bs` 钉住（S6.1）：出页 → 下行帧 → 客户端用 `rpc_frame` 解帧、从帧里抄节点 id → `ui/event` 落账清 waits → 换页再下发、旧页回传不得冒充。图形客户端 `bsclientgui` 的 stdin 解复用同日接上（gui README §6.2 末：含 `"jsonrpc"` 按 `ui/show` 解、带 id 回一行确认；联调管道 `tests/probe/ui_show_line_probe.bs`）—— 方法集这一格**没有剩余缺口**；「点按钮」的命中求解仍归 gui P3 真后端。`agent_progress` 已落地在 `ui_stream.bs`，但它**还没有 host 侧的方法名**：
进度帧是服务端自己往当前页刷的（`render_pipe` 的同一条出口），客户端不请求「给我进度」，
所以它既不是 `ui/*` 也不是 `session/*`——要等 G6 那条端到端水位线定下「客户端怎么拿到中间帧」再补。

**落地次序：先出视图 + 注册表行 + 空实现 + 门禁桩（形状先定），再填函数体。**
P1b 即按此序：形状定完当日就出现 4 处「编译器/围栏」真缺陷（§二 5/6/7、§12.2.1/2），
都比填函数体便宜得多。

**门禁**：`tests/cases/tool_path.bs`（26 断言：归一化、逃逸、兄弟前缀 `/root/ws/ac` +
`../acct/secret`、深度界）与 `tests/cases/agent_tools.bs`（42 断言：注册往返、
write→read、edit 唯一/歧义、围栏三态、红线含**否定断言 `t6-notcreated=0`**、
停用/无审批通道、bash pwd 与退出码与超时、截断、预算耗尽、整数入参三态、清空）、
`tests/cases/agent_llm_min.bs`（18 断言：注册表接缝、六种响应形状、装配确定性与转义、
RAW 回填、**密钥不入错误消息**、移交与清理）、
`tests/cases/agent_loop_min.bs`（外循环闭环，见 §十二 P1），
`tests/cases/ckb_index.bs`（索引底座：形状、只认顶格声明、重名改名保留首现原名、四档打分的
次序、`top_k` 夹取、渲染预算含「一行都装不下时交回首行前缀」这条、存取的字节确定性、
载入等价、force 覆盖，以及退化保护 **999/1000/1001 三边界**；整树扫描的目录口径 ——
跳过隐藏目录与非 `.bs`；**L0 地图行序 = 目录字典序** —— 被试目录反序创建（`zz/mm/aa`），
判据不靠 readdir 的运气，把 `ckb_l0_place` 的冒泡删掉这条即红，见 bug.md §19.6；
1.5KB 预算与「(+N 域未列)」标记；**L2 import 图** —— 重复/自环/空引号丢弃与缩进行不算边、
`"./"` 与根相对路径同源、一跳渲染里「自己的 fn 不进来」这条否定断言、预算内的
「(+N 项未列)」、边的存取往返逐字节不变；四条突变逐条验证过能红，见 bug.md §19.8）。
最后一段扫的是仓库自己（`L1-base/hub_ptr.bs`），但只断言区间与命中名字、**不打印正文** ——
把无关改版绑进本例的期望文件，是 §十一 上面那条编译裁判同样的坑。

`agent_loop_min` 的形状值得单独说一句：mock 传输**无状态**，它按「请求体里已经回填了
几条 `role":"tool"`」决定下一手，于是「工具结果真的进了下一轮请求」这条承诺被顺带钉住；
而编译是**真编译**（子进程跑 `bin/bscc`），期望文件里只落判定码、不落诊断正文——
诊断文字属于编译器，钉进来就是把本例的成败绑在一次无关的编译器改版上。

P6 两个存储门禁各自钉一件"字节会说话"的事。`memory_store`（194 断言）钉**顺序渗不进文件**：
同一批条目、两个 store、不同注入顺序、固定 ts ⇒ 文件逐字节相同，于是确定性是"序立在唯一写入口"
的顺带结果，而不是落盘排一次序的产物。`model_profile`（331 断言）钉**副本归属**：
`prf_synth / prf_digest / prf_rules / prf_lesson_at / prf_provider / prf_model` 六个出口各有
`*_copies` 判据 —— **连调两次必须拿到两个不同指针**。只比文本相等测不出"返回了编译器管的
`hub_format` 串"，而那一条在本轮真的把进程 abort 掉过（`free(): invalid pointer`，
见 bug.md §25.2）。它同时钉装载认名：档里自报的 provider/model 与这份画像对不上 ⇒ 整档拒收，
两个模型的教训不许互相污染。

### 自举台阶

| 台阶 | 谁写码 | 判据 |
|---|---|---|
| **A 骨架自足** | 人 | agent 独立完成总纲 §8.1「新增一种 doc 格式」：自己 `api_lookup` 出五槽契约 → 写 codec → 表加一行 → 编译 → 过往返逐字节门禁。**不达标不进 B** |
| **B 造模块** | agent 写、人验收 | 开工单 = `spec.md`（字段表 + 签名表 + 门禁清单）。三重收口：`bshost --check` / 逐字节 / 人审 diff |
| **C 造 agent** | agent 改自己源码 | §六 三条红线代码化后才放权 |
| **D 造底座** | agent 写、向量裁判 | 密码学：测试先行，无 NIST/RFC 向量覆盖的原语不进主线 |

**台阶 B/C 的硬前提**：本仓库当前不是 git 仓库，agent 自主改码没有回滚与 diff 审查能力。
需 `git init` + 基线提交，或在 `tool_guard` 内置 `.agent/snapshots/<seq>/` 快照-回滚。
P1 不依赖此项。

---

## 十二、阶段

- **P1 走通骨架（全离线）**：`proc_capture`（纯既有原语，零 C 改动）→ 四工具注册 →
  `transport_http` + python mock → `tool_compile` → `orchestrator` 最小循环 + `tool_guard` +
  `LoopBudget` → 门禁 `tests/cases/agent_loop_min.bs`（「需求→写文件→编译失败→修复→通过→落盘」
  逐字节可重放）。
  三条验收标准防 0/5 重演：(a) 收尾门控为「本轮无写/编译产物即拒绝纯叙述结束」；
  (b) 种子路径分词符集含 `:` `(` `)`，基准**不得**跑扁平模式；(c) 计划校验要么真跑、要么不存在。
- **P1 已达成**（当时 `tests/run.sh` → `PASS=45 FAIL=0`，`agent_loop_min` 为其收口用例；
  本轮提交后**提交历史**在干净 worktree 里是 `PASS=84 FAIL=1`，开发机工作树 `PASS=105 FAIL=0`：
  那一张红的就是 `agent_host`，红的 5 格全是 §66.4 那笔「期望要 +1」，它的改法压在未提交的
  P8 那一批里 —— 不是回归，是一笔**已知、点名、等落地**的债。总纲 §十 的基线数随每批更新）：
  (a) 由 `t2 verdict=-72`（改动类目标只叙述 → 两次提醒 → 判负）与 `t3`（只读目标一句结论即放行）
  两侧钉死，前件是 `writes`/`open_writes` 而非失败计数；(c) 此刻没有任务树，也就没有
  任何 prompt-only 的「计划校验」规则 —— 成立方式是**不存在**，P5 落地 `tree_validate_plan`
  时必须是代码判定；(b) 与种子分词无关的模块尚未落地（P3 ckb），记为 P3 的验收前提而非已完成项。
- **P2 真 TLS/加密**：先探测端点再决定最小子集；逐原语向量先行；`relay` 行为止损阀。
  **P2e～P2f 已落地**：TLS 1.2 客户端（唯一套件 `TLS_RSA_WITH_AES_256_GCM_SHA384`、SNI、
  系统 CA 信任库、记录层序号与重协商红线）+ `llm/transport_https.bs` 那一行表。
  ClientHello 带三条扩展：SNI、ALPN(`http/1.1`)、`supported_signature_algorithms`
  （只列本层真能验的 `rsa_pkcs1 + sha256/sha384`；RFC 5246 §7.4.1.4.1 在 offered 套件需要
  数字签名时把它列为**必带**）—— 改这一处报文形状要连出题侧一起改，`bug.md §64` 记的就是漏掉
  另一只手的那一次。
  收尾的一块是 **P2f-4 的报文层**：`llm/llm_wire.bs` 把收满判定收成三型（Content-Length /
  chunked / EOF），两条传输行同问一处。落这一刀的直接理由是实测读数 ——
  ModelScope 对 `"stream": false` 的请求照样回 `Transfer-Encoding: chunked`，
  所以分帧不是兼容项，是公网主路径；把它判死等于这条链在真端点上根本走不通。
  验收：`tests/cases/agent_wire.bs`（181 格：选边 / TE 唯一型 / 五道分帧形 /
  滴喂 1~11 字节 / 两万块体量档 / 请求侧一条 POST 的完整字节）+ 两条联机门禁各加一档 chunked
  （`tests/agent_http_roundtrip.sh` 7/7、`tests/agent_https_roundtrip.sh` 10/10，均只碰 127.0.0.1）。
  https 档里那一格 `s8` 是**发出去的一侧**：一发 20146 字节的请求跨两条记录，
  判点是「对面按 `Content-Length` 真正数到的体长 == 我们声明的体长」—— 只看我们这侧的
  `rc` 读不出「只发了第一条记录」与「发了但少了尾」这两种不同的错。它的来历见 `bug.md §68`。
  闸门本身另经一轮突变取证（`tests/mutate_p2f.py` 十四刀，每刀都必须有名字对得上的那格红：
  TE 选边 → `form.te-wins`，接受 `gzip, chunked` → `te.gzip-after`，去掉 15 位十六进制闸 →
  `ck.hexdigits`，收尾空行起点挪到 `data` → 37 格连红，游标不写回 → 体量档直接跑不完，
  上限挪到分配之后 → `ck.overcap`；请求侧八刀 W1～W8 钉的是**发出去的那一侧** ——
  身份值置空 / 身份头改名 → `req.*.ua`，Content-Length 偏一字节 → `req.nauth.cl_bytes` 与
  `req.empty.cl0`，体不落地 → `req.nauth.body_tail`，结束空行少一行 → `req.nauth.in_head`，
  无钥时多写一行 Authorization → `req.nauth.no_auth`，守卫另两臂 → `req.guard.host` /
  `req.guard.body`。后两格是这一轮补的：`host == 0` 与 `body == 0` 那两句原本**没有任何一格**
  看着，删掉它们考卷全绿 —— 见 `bug.md §67.7`）。
  发送分片另有一张表（`tests/mutate_p2g.py`，跑的是联机门禁而不是 `run.sh` —— 体长这个数
  只有对端口径说了算）：不分片 / 片长取错数 → `s8 got_equals=0`，游标不前进 / 片间重叠一字节
  → 七处连红；另列**两组等价突变**并写明为什么不红（`!= piece` 与 `< 0` 在
  `hub_hs_write` 的返回契约上是同一集合；上限少一字节还是两片，只是边界挪一格）——
  等价的不算抓住，写在报告里而不是从表里删掉。真端点那一发见 `bug.md §68.5`：
  20264 字节跨两条记录，`err=0 tok=10117`，修之前同一发是 `-53`。
  **真端点读数**（`agent_bench_live`，不进门禁）：同一套三档判据打到
  `api-inference.modelscope.cn`（TLS 直连、DeepSeek 一档），三档**全收敛**：
  `conv write=1 change=1 review=1`（甲趟读数 `turns=8/6/4`、`tok=22113/10691/6727`），
  盘上产物与题面逐字对上（新建的 `.bs` 被模型自己 compile 过、被改的文件确实改了、
  审查档一个字没动）。同一趟里 `grep -rl "ms-…"` 在工作区与产出目录都为空 ——
  这是门禁侧那条「凭据不外泄」断言在**真凭据**下的同一次。
  另两趟被端点的两种瞬时形状打断（200+`choices:null` → `-54`；非 2xx → `-53`），
  两种都落在已有的码上 —— 但**落在同一个码上不等于同一件事**：`choices:null` 与「没有
  choices 键」与「choices 不是数组」与「空数组」是四条不同来路，旧的那一句把四条并成一句、
  还说成了「端点没产出补全」。这一族后来拆成四臂、并把端点原话读出来，见 §五 与 `bug.md §67`。
  因此这一档的读数从一格变成三格：`rc` 说是不是端点停的、
  `plan` 说收尾门放没放行、`left` 说申报的树跑没跑完 —— 少了后两格，
  「自己提前收口」「收尾门判不合格」「活没干完」三种病与「没收敛」同格。
  重试策略**有意没做**，理由见 `bug.md §65.3`。
  那一趟读出的另一半（诊断能读、日志有结局）落在编排层：见上面
  「轮末要说完结（-51..-55，以及编排层自判的 -73/-74）」一节与 `bug.md §66`、`§67`。
  **端点会自己变**：`DeepSeek-V3` 已下架，复跑时三档一律 `rc=-53 turns=1 tools=0 tok=0` ——
  那个形状说的是第一发请求就没成（读法同 `§65.4`），而端点的原话「has no provider supported」
  现在读得到（`orch_err_msg` 与日志末尾那句），这本身就是 §66 那一刀的验收。
  现役复跑：`deepseek-ai/DeepSeek-V4-Pro`，`conv write=1 change=1 review=1`
  （最新一趟 `turns=10/6/4`、`tok=30340/10812/6641`，`bug.md §67.6`；同一趟的截断探针读到
  `raw err=0 finish=3` 而 `orch rc=-73` —— 报文自己说发完了、话却没说完，那是另一档）。
- **已登记、故意没做的三件**（各有一条理由在 `bug.md`，不许被"让基准跑绿"这个动机顺手做掉）：
  1) **重试**（`§65.3`）：限流是公网端点常态，但重试会把「我们发了几发请求」这笔账变得不可信，
     而 `agent_bench_live` 唯一值钱的地方就是它是开销的实测。
  2) **宿主多回一格 `error_msg`**：编排层的读数 `orch_err_msg(cfg)` 已经在了（§三之二 末），
     接进 `session/prompt` 的 result 要动 `agent_host.bs` —— 那个文件压着未提交的 P8 改动
     （`ui/event` 进 `methods` 表），因此本轮只走到读数为止。
  3) **Tier-2 泄漏没有测量面**：`orch_cfg_free` 少一句 free 不产生任何读数（`hub_heap` 只有
     alloc/dup/free，没有计数），所以突变表里**故意不列这一刀**，改由口径与归属规则看着（`§66.3`）。
- **P3 知识底座**（§十）· **P4 常驻服务+账户+会话** · **P5 循环强化+画像** ·
  **P6 技能/记忆分层** · **P7 加固与量化基准** · **P8 界面投影 A2UI**（§十三，G1～G5 已落地，**G6 的像素腿未落地**）。

每阶段验证：`bin/bshost --check` 全绿 → `tests/run.sh`（PASS 只增不减）→
`tests/errors.sh` 10/10 → `tests/scan.sh` 基线不增长 → 相关 `*_cross.sh` 逐字节一致。
提交之后还要在**干净 worktree** 里重跑一遍，且把 `bin/bshost` 与 `bin/bscc` 一起带过去 ——
这两个产物不入库，少带 `bscc` 时那几张「要真编一遍代码」的考卷会**假红**（`compiles=0` 打头，
见 `bug.md §65.4`，那一节登记的正是把环境读成了依赖）。
后一阶段发现前一阶段缺陷，回那一层修，不在下游打补丁。

---

## 十三、A2UI：agent 侧的界面投影（G1～G5 **已落地**，G6 的像素腿未落地）

> 本节是 `AI编程范式.md` §2.4 / §6.7 / §7.2 在 agent 侧的收口。
> 客户端侧的对应契约（JSON Schema、控件闭集、事件路由、headless 门禁）在
> [`../gui/README.md`](../gui/README.md)，两文件**只在 §6（A2UI 帧）一处握手**。

### 13.1 动手前的缺口清单（**历史读数**，非现状）

> **这一节是 G1 开工前写的缺口清单，逐项已补（见 §一 1237～1240 与各 G 的门禁）。
> 留在原处是刻意的：它记着「当时缺什么」，而**不许**被读成「现在还缺什么」——
> 本会话核对时发现本节标题曾写着「未落地」而同文件 §一 写着「全部落地」，
> 两句话都在同一份文件里（bug.md §77.1 那一族：文档替代码撒了谎）。

范式说「界面由 agent 动态决定：模板选择 + 填充」。动手前逐项对照本子系统现状：

| 范式要求 | 现状 | 结论 |
|---|---|---|
| agent 能产出 UI 树 | `agent_verbs.bs` 只有四动词（read / edit / render / send_model），**没有一手面向「人看」** | **缺第五动词** |
| 预置模板库 + 选择 + 填充 | 全库零命中（无 template 相关模块、无注册表、无 `resource/` 素材） | **缺整层** |
| agent 动态投影成进度 | `OrchCfg` 已有 `turns / tool_calls / writes / compiles_ok / plan_rejects / plan_degraded / plan_passed / plan_left` 八组计数，但只在 `agent_host` 里被**渲染成回执文本** | 数据在，**投影不出去** |
| 结构由模板保证，避免畸形树 | 无形状校验器 | 违反 §A3「要么真跑、要么不存在」，**缺代码判定** |
| 页面栈由服务端维护 | `AgentHost.sessions` 是会话链，会话下没有页概念 | **缺页面栈归属** |
| 人给的输入回到会话 | `m_session_prompt` 把用户正文入 `MsgLog`（role=user），**但按钮点击 / 选项选择没有来源可审计** | **缺出处字段** |

好消息是四动词的形状可以**原样平移**：范式 §6.7 那条链（模板目录 → 选 → 填 → 树 → 下发）
与 doc 模板（源文本 → 查表 decode → IR → 查表 encode → 目标文本）是**同一条生命周期**。
所以 A2UI 不新立一套机制，而是**给 `render_pipe` 加一行目标**：

```
render_pipe 目标 "a2ui"：HubIrModel（UI 树形状） → 逐字节 JSON 帧文本
```

理由三条：① 渲染≡编码逐字节恒等的既有契约（`hub.md` 第七章之二）直接管住 UI 树的确定性；
② L5 分派表形态已有，客户端 `WidgetOps` 与它同形，两侧一张表读法一致；
③ 不引入新语法、不新立帧层（`rpc_frame.bs` 换行分帧已有，§6 只借用）。

### 13.2 视图布局

```bs
view UiTemplate:                                   # HUB_UI_TEMPLATE = 1238，SIZE 96
    header: HubHeader @ 0
    id: Ptr @ 32         # "login"（不含版本）
    version: I32 @ 40    # 目录里以 "<id>@<version>" 呈现，串只存 id
    slots: Ptr @ 48      # slot 描述链（每项：名 / 必填 / 类型档 / 示例）
    slot_n: I32 @ 56
    build_fn: fn(Ptr, Ptr, Ptr) -> I32 @ 64        # (uctx, UiFill 链, out HubIrModel) -> 0
    depth: U8 @ 72                                  # 本模板展开后的树深（模板自报，校验器复核）
    flags: U8 @ 73       # TPL_PAGE（可作为整页）/ TPL_FRAGMENT（只能嵌）
    reserved2: U16 @ 74
    next: Ptr @ 80
    hits: I32 @ 88   rejects: I32 @ 92              # 被选次数 / 填充被判负次数（遥测）

view UiFill:                                       # 载体视图，SIZE 32
    slot: Ptr @ 0      value: Ptr @ 8      evt: Ptr @ 16      next: Ptr @ 24

view UiPage:                                       # HUB_UI_PAGE = 1237，SIZE 80
    header: HubHeader @ 0
    page_id: Ptr @ 32    # 服务端分配（"<tpl>@<seq>"），客户端只原样带回
    tree: Ptr @ 40       # 已渲染的帧文本（Tier-2）；**树文本即页面真相，不另存控件对象**
    tree_len: I32 @ 48   revision: U32 @ 52
    session: Ptr @ 56    next: Ptr @ 64             # 会话内页面栈（** newest 在链头**）
    waits: U8 @ 72       # 1 = 本页在等一个 ui/event（回灌前不发新帧）
    closed: U8 @ 73

view UiStream:                                     # HUB_UI_STREAM = 1240，SIZE 80
    header: HubHeader @ 0
    session: Ptr @ 32    page: Ptr @ 40             # 借用
    last_emit_ms: I64 @ 48    min_interval_ms: I32 @ 56
    coalesced: I32 @ 60   emitted: I32 @ 64          # 被合并掉的帧数 / 实发帧数
    reserved: U32 @ 68
    last_stage: Ptr @ 72                             # 上次**实发**那句话的副本（Tier-2）
```

`last_stage` 是这一层最后才补上的一格，它换掉了一个看起来很自然的写法：
「同一次调用里拼两棵树、对同一棵 arena 发两次 `render_pipe_emit`」——第二次发出来的
`tree` 是 `null`（见 `bug.md`），于是「上一帧长什么样」这句话只能存下来，不能现拼。
存的是**那句话**（`last_stage`）而不是帧文本，理由和 `UiPage.tree` 一样：只存一份真相，
而这里更细一层——签名只在**实发之后**才更新，被窗口吞掉的那几帧不许改它，
否则「合并」会退化成「把没发出去的帧冒充成发出去的」。

`UiFill.evt` 那一格是**事件绑定**（slot 名 → 事件 id）：模板声明哪里要回传，
填充者只填语义值，**不填回调、不填地址**——「agent 只负责语义（选哪个页面、填什么内容、
绑定什么事件）」这句范式原文，落到形状上就是这一格只能是串。

### 13.3 第五动词与四动词的关系

| 动词 | 走向 | 底层 | 状态 |
|---|---|---|---|
| `agent_read` / `agent_edit` / `agent_render` / `agent_send_model` | 三支柱 | 见 §4.3 | **已落地** |
| `agent_show(session, tpl_id, fills, out)` | 模板 → IR → A2UI 帧文本 | `ui_tpl_find` → `ui_fill_check` → `build_fn` → `ui_validate_tree` → `render_pipe_emit(arena, env, "a2ui", out)` → 帧尺寸预算 → 压栈 | **已落地**（`ui_page.bs` + 门禁 `agent_ui_show`） |
| `agent_progress(stream, cfg, out)` | `OrchCfg` 八组计数 → progress 帧 | `UiStream` 节流 + 同一编码器；返回 0/1/2/3 = 发了 / 被并 / 那句话没变 / 已取消 | **已落地**（`ui_stream.bs` + 门禁 `agent_ui_stream`） |

**第六动词不在 `agent_verbs.bs`，这一条偏离原计划且有实测理由**：`agent_verbs.bs` 单独装载要 23.3s，
门禁 `agent_ui_show` 已经跑到 23.8s（墙是 30s，抬墙属第二条红线、未做）。把 `agent_progress`
接进那个文件，`agent_ui_stream` 就要背上同一张图，节流这种逐轮调用的东西反而测不动。
所以动词的**登记处是这张表**，函数按「谁拥有它的那份状态」分文件：`agent_show` 住在动词文件（它无状态），
`agent_progress` 住在 `ui_stream.bs`（它就是 `UiStream` 的那次写入）。

`agent_show` 走的是**新页面栈出口**，因此它与 `session/prompt` 同级而非同一条路：
一次 prompt 可以产出 0..N 个页面（先「确认任务」再「选方案」再「展示结果」）。
`out` 是 8 字节堆单元（总纲 §6.6）；失败即 `-23x`，**页面栈一个字节不动**。

### 13.4 校验是代码，不是提示词（§A3 在界面侧的兑现）

`ui_validate_tree(model, tpl_row) -> I32`，判六件事，全在函数体里：

| 判据 | 负码 | 为什么不能交给提示词 |
|---|---|---|
| 每个节点的 `t` 在客户端 `WidgetOps` 在册（服务端持一份镜像目录） | `TPL_ERR_BADFILL -235` | 模型发明一个 `"t":"slider"` 是**必然会发生**的事 |
| 必填 slot 全部有值、类型档对得上 | `TPL_ERR_SLOT -232` | 「忘了填 title」的界面照样能画，只是空白 |
| `i`（节点 ID）全页唯一且由模板派生，不含 `/`、`..`、空白 | `TPL_ERR_BADFILL` | ID 是事件路由键，撞号 = 点 A 触发 B |
| 展开深度 ≤ `TPL_DEPTH_MAX = 6`（模板自报 `depth` 与实测**双判**） | `TPL_ERR_DEEP -233` | 嵌套子模板是合法需求，也是无限递归的合法通道 |
| 每页 ≤ `UI_PAGE_TPL_MAX = 3` 个模板组合，`flags` 必须是 `TPL_PAGE` | `TPL_ERR_FULL -234` | 组合数无上限 = 畸形树的乘法来源 |
| 事件名在 `ui_event` 词表内（`click` / `submit` / `pick` / `cancel` / `page_next`） | `TPL_ERR_EVENT -236` | 模型自造事件名会让客户端静默不响应（最难查的一类） |

三条口径照抄本子系统已验证过的经验：

1. **负码同时写回页面本身**（`reject_reason`，与 `tree_validate_plan` 同一条判断 1）：
   re-fill 要转述它、遥测要记它，两处各判一遍必然漂移。
2. **两次退回即降级**（`orch_plan_note` 的同一形状）：改发**纯文本**结果
   （登录页可以退化成一个提示 + 输入框，进度页可以退化成一段日志文本），
   并记 `ui_degraded`——**界面是投影，投影失败不能拖累主线**（范式 §2.4）。
   降级不静默：`agent_host` 把 `ui_rejects` / `ui_degraded` 一并渲染进回执。
3. **一页只等一个回传**（`UiPage.waits`）：`waits=1` 期间到达的第二个 `ui/event`
   直接拒（`UI_ERR_STALE -261`），因为「哪一帧的哪个按钮」已经不确定了。
   这是 §7「取消贯穿」的同一条纪律换了个方向：**过时的动作不作数**。
4. **填槽发的类型必须与客户端那一格的类别同**：样式档 `s` 里每一格在
   `gui_theme.bs` 的 `G_STYLE_KEYS` 上写着它的类别（颜色 / 数 / 四元 pad / 三个档位名），
   服务端只有 `ui_kv_text` 一支笔时，`"rows":"6"` 与 `"rows":6` 长得几乎一样，
   而客户端那一格是 U16 —— 它只能整帧拒收。于是 `ui_template.bs` 另开 `ui_kv_int`
   （`hub_text_parse_i64` 必须**整串吃完**，`used <= 0 || strlen != used` → `TPL_ERR_BADFILL`），
   `requirement` 的 `rows` 从此走它。这一条是 `agent_gui_roundtrip` 把 `s` 那一列
   从「印出来看看」改成真判**当天**抓到的（bug.md §47.1）：两侧互相核对会一起写错同一个名字，
   所以那份名单只许有一份。

### 13.5 事件回灌：`ui/event` 的入账形状

`ui/event` 帧（`../gui/README.md` §6.2 定义）到宿主后：

```
ui/event 通知 ──▶ 认页（page_id + session 链；不认得 → 丢且记 UI_ERR_STALE）
             ──▶ 校验 waits（不是等它的那一页 → 丢）
             ──▶ 落成一条 MsgRecord：role=user, content="<事件语义文本>", 
                 node_id=<出处>, 并清 waits
             ──▶ 下一次 orch_run 的请求里，模型看到的就是这一条
```

两个形状变化要如实说：`MsgRecord` 需要新增一格 `node_id: Ptr @ 56`（现 SIZE 56 → 72），
`role=user` 的行从此可能带出处。**为什么复用 role=user 而不新造 role**：
模型侧只有 user/assistant/system/tool 四档是各家 provider 都认的，
新造一档就是在 §十 那条「大概率对」的赌注上加注。出处走 `node_id` + 正文里的显式前缀
（`[页面 req / 按钮 send] 把这段需求实现`），审计要的是**这一句是谁按的**，不是模型理不理解它。

**`ui/event` 不挤 `session/prompt`**，也不进 `session/permission`：
审批是「能不能做」，界面事件是「选哪个 / 填什么」，两码混起来客户端就无法区分
「点了确认」与「批准了一次越界写」（同 §五 那句段位互斥的理由）。

### 13.6 进度投影与节流（`UiStream`）

`agent_progress` 不逐工具调用发帧：`OrchCfg` 的八组计数在一次外循环里可以变动几十次。

- **合并窗口** `min_interval_ms`（默认 120 ms）：窗口内的多次变化只保留最新一帧，
  `coalesced` 计数加一。**被合并掉的帧数必须能读出来**——「为什么界面卡了一下」
  与「为什么进度跳了一格」是同一个问题的两面，答不上来就只能改窗口大小瞎试。
- **进度类帧永不占 `waits`**：progress 页不是对话框，它不许阻塞任何回传。
- **墙钟唯一来源**：`dt_now_ms()`（`L4-domain/system/hub_datetime.bs`），
  与 `LoopBudget.wall_ms` 同一只表；两处各读各的时钟 = 节流与预算互相看不见。
- 取消那一轮**不发进度帧**（§七「取消贯穿」的第三条同一条理由：被人掐掉的轮次说的是另一件事），
  且这一判排在**拼那句话之前**——被取消的轮连字符串都不必生成，`emitted`/`coalesced`/`last_stage` 三本账全冻结。
- **「没变化」与「被合并」是两件事**，判据是那句话：八组计数一个字没动 → `UI_PROGRESS_QUIET`（不生成帧、
  **不记合并账**，否则一段静止的循环会把 `coalesced` 涨成一条假曲线）；动了但在窗口里 → `UI_PROGRESS_COALESCED`
  （记一笔账，且**不许改 `last_stage`**——改了就等于把没发出去的帧冒充成发出去的）。
- **窗口默认 120 ms，负数按 0 处理**（限流窗口没有「负」这个物理量；0 = 每变必发）。
  进度页与被并掉的帧共用同一页：`agent_progress` 只 `ui_page_revise`，不新铸页，
  所以客户端看到的是**同一页的 revision 在涨**，而不是刷屏。页被关掉（会话收尾、被栈深挤下）时
  重新铸一页、revision 从 1 起——往 closed 页上刷 rev 等于告诉客户端「这一页又活了」。
- **一条平台事实（钉在 `bug.md`）**：同一棵 arena 上第二次 `render_pipe_emit` 出来的 `tree` 是 `null`。
  规则是「一个 arena 一次 emit」，所以「上一帧长什么样」不能现拼，只能存下来（`last_stage`）。

### 13.7 红线补一条（§六 的第四条）

现有三条保护红线拦的是「改考卷 / 改裁判 / 放宽门禁」。**`resource/` 加为第四条**：
不得写 `resource/**`（字体、`OFL.txt`、`icons.json`、主题文件）。理由与 `tests/expected/`
同性质——**客户端素材是人验收过的基线，agent 改它等于给自己改考卷**：
换一张字形图集可以「修好」任何一处文字排版的红门禁，正如改期望文件可以修好任何输出断言。

`icons.json` / 主题的**新增**要走人审提交，agent 侧只读。这条也解释了为什么模板库住在
`.agent/ui/`（可写、可被降级逻辑覆盖）而素材住在 `resource/`（只读）：**生成物可弃，人审基线不可弃**。

### 13.8 磁盘与目录

| 路径 | 内容 | 契约 |
|---|---|---|
| `.agent/ui/pages/<session>.json` | 页面栈（`page_id` / `tpl@ver` / `revision` / `waits`），**树文本不落盘** | 键序即写入序（`session.bs` 同一条确定性契约）；重启后**页面栈可空**，客户端下一帧自然重建——**树是投影，不是真相** |
| `.agent/ui/templates/*.json`（可选覆盖层） | 模板目录的数据化形态（`build_fn` 仍在 .bs 里） | 覆盖层与代码内目录冲突 → 代码内为准，并记 `TPL_ERR_DUP` 计数 |
| `resource/icons.json`、`resource/themes/*.json` | 客户端素材 | **只读**（§13.7 第四条红线） |

页面栈**不落盘树文本**这条要单独说：把 256 KiB 的帧文本写进会话目录，等于把投影当真相存一份，
下次载入时它会和 `session/*.json` 的 `rows` 讲两个故事。落盘的只有「哪一页在等谁」。

### 13.9 门禁清单（G2～G5 已建，G1/G6 属客户端侧）

| 门禁 | 钉什么 | 突变靶 |
|---|---|---|
| `agent_ui_tpl` | 六判逐条、`tpl_find_ops` 唯一查找点、`TPL_PAGE`/`FRAGMENT` 不可混用、目录计数与实写行数一致 | 必填 slot 判空改成判 `""`（空串合法化即静默空白页）；`depth` 只信模板自报 |
| `agent_ui_event` | `ui/event` 的四种拒与一种答：正例落 `role=user` 且**正文自带出处逐字节进期望**、node_id 另占一格；答过的页不吃第二个回传（-263）；伪造 page_id → -261；伪造节点 id → -262 且 **waits 不被误清**；事件名缺失 → -262；三种丢法只涨 `ui_page_event_drops()` 不涨链 | 删 waits 判定（第二句谎话进历史）；删出处核对（客户端可自造 ID）；删 `msg_record_set_node_id`（审计丢了那一格）；成功后不清 waits（页永远挂着「等人答」） |
| `agent_ui_show` | `agent_show` → 帧文本逐字节；失败即页面栈一字不动；两次退回 → 降级纯文本 + `ui_degraded=1`；`waits` 从帧里的 `x` 判、不向调用方要旗标；整帧超 256 KiB → `-234` 且不动模板层的拒收计数 | 降级路径不发文本（则「投影失败拖累主线」复活）；`-235` 与 `-232` 共用一个码；尺寸预算抬高四倍。**「`waits` 硬编 1」这一靶不在本门禁**——在册两支模板都必绑 `x`，`ui_page_show` 造不出 waits=0 的页，它由 `agent_ui_stream` 案 1/案 12 击杀（进度帧没有 `x`，是现成的反例）。**已知未覆盖位**：`ui_page.bs:370` 那句 `return rc`（把 `ui_validate_tree` 的码传出）改成都别码也不红——现存两支模板的 `t`/`i` 全是静态字面量，填充值只进 `v`/`s`，没有任何输入能让 validate 失败。这一行是给「表加一行」预留的过路判据，不是死代码；**第一支自带 id 派生的模板落地时必须补一案钉它** |
| `agent_ui_stream` | **已落地**（12 案）。钉七件事：窗口内合并且 `coalesced` 逐笔可读；**被并掉的帧不吞最新计数**（超窗那一帧带的是最后一刻的八组数，合并 ≠ 丢弃）；那句话没变 → QUIET 且不涨 `coalesced`；取消轮三本账全冻结；句柄型别不符 → `-264` 且 `out` 钉在 0；进度页吃回传 → `-263`（不是「页不存在」）；与模板页混栈时两个 `waits` 互不污染。`waits` 的两个方向都在此钉：`ui_page_new` 硬编 1 → 案 1 红，`ui_page_revise` 不重判 / 硬编 0 / 硬编 1 → 案 12 红 | `coalesced++` 挪空（并掉的帧不留账）；删取消判定；窗口比较 `<`→`>`（窗口内照发、超窗反而不发）；删 QUIET 判定；实发后不记 `last_stage`（QUIET 永不命中）；首次建页也走 revise（丢新页）；`ui_frame_waits` 永真/永假/判据串换掉 |
| `agent_ui_page_roundtrip` | **服务端渲染的帧文本 → headless 客户端 → 像素**，与手工基线逐字节相同（与 `../gui/README.md` §十三 `gui_render_headless` 共用水位线） | 两侧各自实现一份「控件类型名 → 内部 kind」映射而不共表 |

最后一条是**整份 A2UI 设计的唯一端到端判据**：模型选了什么、填了什么、画成了什么，
中间三跳任何一跳都能悄悄错掉。§十三之 5 与客户端 P2 必须同期落地，
**单独落地任何一侧都不算完成**（否则「接缝」只是两份各写各的文档）。

**一条会咬人的装载期事实（不是被裁决路径慢）**：只 `import "L6-app/agent/agent_verbs.bs"` 而 `main` 什么都不做的探针要 23.3s；`agent_show` 调 1 次与调 10 次只差 0.2s（23.16 vs 23.38）；而 arena/build/validate/render 分阶段实测各 0–1ms，图里三个可疑模块单独 import 各 2.8/5.7/0.9s——合起来超线性。所以 `tests/run.sh` 那句 `timeout 30` 量到的是「这张考卷 import 了多少东西」，`agent_gui_roundtrip`（30.5–31.8s）已贴墙。抬墙属第二条红线，**未做**，记在这里等一次显式决定；真要修的是解释器的符号装载，不是门禁。

### 13.10 落地次序

```
G1 客户端 P0+P1（形状 + 排版）── 无 agent 依赖，可先行
G2 服务端模板层（UiTemplate 表 + build_fn + ui_validate_tree）+ 门禁 agent_ui_tpl
G3 render_pipe 加 "a2ui" 目标（一行表）+ agent_show + 门禁 agent_ui_show
G4 事件回灌（MsgRecord.node_id + host 派发 ui/event）+ 门禁 agent_ui_event
G5 进度投影（UiStream + agent_progress）+ 门禁 agent_ui_stream   ← 已落地
G6 端到端（gui_render_headless × agent_ui_page_roundtrip）
```

**G1/G2 可并行**，G3 起必须有 G1 的 Schema 定稿。每格落地时同步更新
§一 段位表（1237～1240 的状态列，**G5 时四格均已置「已落地」**）与 §十一 清单。
G2～G5 已全部落地。**G6 分两半**：`agent_ui_page_roundtrip`（服务端帧文本 → 客户端解帧 → 事件回灌）**已落地**并有金标；
「headless 客户端 → 像素」那一段仍未接成一条端到端案，`gui_render_headless` 属客户端侧（见 [`../gui/README.md`](../gui/README.md)）。
已落地的是 `agent_gui_roundtrip`——它只到「解回同一棵 Widget 树」那一跳，不含像素，
且它和 `agent_ui_stream` 一样为了躲开 `agent_verbs.bs` 的装载开销走 `ui_page_show` 这一层。

---

## 十四、架构演进：Agent / Subagent / MCP / Tool 的边界（规划，2026-12-24）

> **本节是规划，不是现状。** 现状仍是 §一～§十三；目标形状与逐项 TODO 见
> [`../../plans/agent_arch_todo.md`](../../plans/agent_arch_todo.md)。
> 写作背景：agent 目前是“大杂烩”——任务分解、能力执行、MCP 网关、子进程、收尾门
> 都压在一条 `orchestrator.bs` 里；MCP 只作为单个 `mcp` 工具存在；子代理是父代理的 clone。
> 本节把边界写成可执行的契约，后续按 TODO 分阶段落地。

### 14.1 一句话边界

| 层 | 负责 | 不负责 |
|---|---|---|
| **Agent** | 为什么做、做什么、做到什么算完、谁来批、记什么 | 直接写领域算法；硬编码工具名；替 MCP 管协议 |
| **Subagent** | 在给定边界内把一件事做完；隔离上下文；产出工件与证据 | 全局策略；用户谈判；写全局记忆；无限递归 |
| **MCP** | 提供一种外部能力；协议、生命周期、隔离由提供者负责 | 任务分解；对话；记忆；审批决策 |
| **Tool** | 一条确定性原语；单步、可测、副作用可见 | 多步工作流；模型调用；外部生命周期 |
| **Orchestrator** | 按任务合同调度；预算/取消/审计；把结果交回 Agent | 认识具体领域工具名；替 skill 选能力 |

一句话记法：**Agent 管“为什么”，Subagent 管“做完”，MCP 管“能力”，Tool 管“原语”，
Orchestrator 管“调度”。**

### 14.2 现状缺口（按严重度）

> **2026-12-29 复核（本节写于 2026-12-24，部分条目已过期）**：
> - **第 3 条已解决**：`orchestrator.bs` 的 8 个函数现在都走 `agent_tool_find_ops` + `agent_tool_row_*` 元数据（`progress/effects/evidence/parallel`），不再按名字写表；唯一残留的名字耦合是 `orch_plan_dispatch` 里内部委派 `"task"`（第 1645 行），不是逐工具表。
> - **第 4 条已解决**：`mcp/broker.bs:broker_register_tools` 现在把每个 MCP 工具经 `agent_tool_register_ex(full, desc, schema, RISK_EXEC, APPROVE_ALWAYS, ...)` 注册成独立行，有自己的 schema/risk/approval。
> - **第 5 条已解决**（DEBT D-38/D-39/D-40/D-41，2026-12-25）：`host_build_subcfg` 现在传 MCP / CKB / 审批通道，子代理有 `--mcp`/`--ckb-index`/`--allow-tool`，异步 task 按 session 隔离。
> - **第 6 条已解决**（DEBT D-42/D-51/D-60，2026-12-26）：WS 控制面 + 增量 SSE 读环，取消/审批在 `agent_control_plane` / `ws_control_gate` 有门禁。
> - **第 1 条部分解决**：`tool_task.bs:task_result_json` 已回传 `"text": subagent_result_text(...)`（子代理最终回答），`artifacts` 也已回填（D-39）；但 `session/prompt` 的 result 是否还需要单独暴露子代理回答，未在本轮逐条验证。
> - **第 2 条仍需逐项复核**：D-30 已把 GOAL_GENERATE 升级为「至少一个工件过 `verifier_run_auto` 魔数验收」，但计划 verify 节点仍要求 `--check`；收尾门对非 write/edit 产物的接受面未在本轮全量验证。

1. **`task` 拿不回子代理的答案。** `subagent.bs` 的 `subagent_prompt` 返回整条 ACP 响应行；
   `tool_task.bs` 直接把它当文本回给父模型；`agent_host.bs` 的 `session/prompt` result
   只有 `session_id/turns/calls/status/plan_*`，没有子代理的最终回答。
2. **收尾门和计划是“代码中心”。** `orch_closing_gate` 只认 `write/edit` 的 `writes` 与
   `compile/run`；`tree_validate_plan` 要求 verify 节点带 `--check`。文生图/视频/文档
   即使产出了工件，也会被要求“去 write/edit 一个文件”。
3. **工具语义长在编排器里。** `orchestrator.bs` 至少有 8 处按名字写的表
   （`orch_repeat_key` / `orch_repeat_watch` / `orch_route_readonly` / `orch_read_tool` /
   `orch_force_allowed` / `orch_plan_blocks` / `orch_tree_evidence` / `orch_note`）。
   新增一个工具，`registry.bs` 加一行不够，`orchestrator` 还要改。
4. **MCP 只是网关，不是能力层。** `AgentTool.call_fn` 是 `fn(ctx,args)`，没有 `name`；
   所以只注册一个 `mcp` 工具，模型先 `list` 再 `call`。每个 MCP 工具没有自己的
   schema/risk/approval/预算/证据；`--allow-tool mcp` 是一放全放；`mcp_line_text`
   只取 `content[0].text`，`isError` 不读，image content 会丢；`mcp_call` 的 tool 名
   直接 `%s` 插进 JSON，没有转义。
5. **子代理是 clone，不是 worker。** `host_build_subcfg` 不传 `--mcp`/`--ckb-scan`/
   `--allow-tool`/`--config`；子代理没有 MCP、没有 CKB、没有审批通道；`--ws` 与父相同，
   `goal=read` 只影响收尾门、不限制工具；不能取消、不能并行、没有结果契约。
6. **生产 stdio 上审批/取消不可用。** `bs_agent.bs` 只挂 `pump_fn`，`ask_fn=0`；
   `host_approve` 在 `ask_fn==0` 时直接 `DENY`。`host_serve_stdio` 单线程，
   `orch_run` 期间读不到 `session/cancel`。

### 14.3 目标形状

```text
用户/客户端
   │ ACP / JSON-RPC
   ▼
Agent Core
  ├─ Session / MsgLog / Memory / Skills
  ├─ Router（任务类型 → SkillProfile）
  ├─ Orchestrator（plan → dispatch → verify → synthesize）
  ├─ Budget / Approval / Audit
  └─ PromptBuilder（skill + 动态能力目录）
        │
        ├── Capability Registry（统一的 AgentTool 行）
        │     ├─ Builtin tools（read/write/edit/bash/compile/run/...）
        │     ├─ MCP tools（mcp.<server>.<tool>，逐工具 schema/risk）
        │     └─ Delegate tools（task.<profile>）
        │
        ├── MCP Broker（per host / per session）
        │     ├─ gbcadmcp（主工具 + step_* / sdf_*）/ sculta
        │     ├─ imagemcp / videomcp / audiomcp
        │     └─ lifecycle / health / restart / audit
        │
        └─ Subagent Runner
              ├─ inline worker（只读、可重入）
              ├─ process worker（隔离工作区、profile、预算）
              └─ async handle（run / wait / collect / cancel）
```

模块上建议把 `orchestrator.bs` 拆成：`orch_loop.bs`（通用循环）、`orch_dispatch.bs`
（能力解析/守卫/结果归一化）、`orch_plan.bs`（计划调度/证据）、`orch_gate.bs`
（验证器/任务合同）、`orch_compact.bs`（上下文压缩）、`router.bs`（任务分类/skill）、
`delegate.bs`（子 agent 生命周期）、`catalog.bs`（动态工具目录）。

### 14.4 任务类型 → 编排调用

| 任务 | 计划节点 | 编排器调用（目标名 / 现状） | 验证 |
|---|---|---|---|
| 聊天/答疑 | `action` | `read`/`api_lookup`（可选） | 回答非空；无落盘门 |
| 文生代码（单文件） | `produce` + `verify` | `read` → `api_lookup` → `write/edit` → `compile` → `run`/`bash` | compile ok + run exit 0 |
| 文生代码（多文件） | `produce×N` + `verify` | `task.run(code-worker)` → `task.wait` → `write/edit` 集成 → `compile`/`run` | 每个模块 + 集成测试 |
| 文生文档 | `produce(doc)` + `verify` | `write` 源文 → `doc`（或 `mcp.hub-mcp.doc_convert`）→ `verify.artifact` | `doc_pipe` 解析/渲染 |
| 文生图片（矢量） | `produce(image)` + `verify` | `mcp.imagemcp.build` → `inspect` → `render` → `export` | PNG 解码/尺寸 |
| 文生图片（扩散） | `produce(image)` + `verify` | `image`（prompt/out/size/model） | PNG 解码/尺寸 |
| 文生视频（时间轴） | `produce(video)` + `verify` | `anim`（script/out/format） | 帧数/时长/格式 |
| 文生视频（MCP） | `produce(video)` + `verify` | `mcp.videomcp.build` → `render` → `export` | ffprobe/帧检查 |
| 音频 | `produce(audio)` + `verify` | `mcp.audiomcp.build` → `render`/`export` | WAV/AIFF 解析 |
| 3D | `produce(mesh)` + `verify` | `mcp.gbcadmcp.sdf_build`/`sdf_export` 或 `mcp.sculta.eval`/`export` | mesh 解码 |
| 研究/审查 | `research` + `verify` | 并行 `task.run(research-worker)` / `read` / `api_lookup` / `mcp.search` | 引用/证据 |
| 混合多模态 | `delegate` + `wait` + `produce` | `task.run(image/video/doc-worker)` 并行 → `task.wait` → 集成 → `verify` | 每个工件 + 最终交付 |

编排器的最小工具集：`plan`、`task.run/wait/cancel`、`read`、`api_lookup`、`api_detail`、
`write`、`edit`、`compile`、`run`、`bash`、`verify.artifact`、`verify.command`、
`context`、`remember`、`notify`、`mail_send`、`ui.show`；领域能力由 `skill.*`/`mcp.*`
按 router/skill 绑定，不再由编排器硬编码。

### 14.5 迁移阶段

| 阶段 | 目标 | 主要内容 |
|---|---|---|
| **P0** | 先修功能硬伤 | `task` 真实结果；MCP 结果归一化（`isError`/image/structured）；工件门禁；`task` 超时/组杀 |
| **P1** | 统一能力注册表与控制面 | `AgentTool` 元数据；`invoke_fn`/`bind`；删 8 处名字表；动态 catalog；stdio 取消/审批事件循环 |
| **P2** | MCP broker | per-host/per-session 注册表；多服务器；逐工具 schema/risk/approval；生命周期/健康/超时 |
| **P3** | 子代理 + router/skill | `SubagentProfile`；worker 模式；异步 task；工作区隔离；router/skill 热加载；plan 的 delegate/wait 节点 |
| **P4** | 评估与灰度 | 每类任务 benchmark；flat vs router+worker；MCP vs builtin provider；安全审查 |

### 14.6 不变量与非目标

- **唯一调用路径不变**：一切工具调用仍经 `tool_guard_invoke`；MCP 工具也是“工具行”，
  不是旁路。
- **flat mode 保留**：简单任务仍可直接 `read/write/edit/compile/run`，不强制起子代理。
- **不把 MCP 当子代理**：MCP 是能力协议；多步工作包用 Subagent（ACP/进程内/进程外）。
- **不把子代理当函数**：子代理有独立上下文/预算/结果契约，不是同步 RPC。
- **不一次性重写**：先加元数据/结果契约，再逐步删名字表；每步都要有能红的门禁。
- **不做插件树**：不引入 Cordis 式的完整插件生命周期；注册表 + broker 足够当前规模。
- **MCP resources/prompts 暂不做**：P0～P2 只收 tools；resources 可作为只读上下文，
  prompts 可作为 skill 模板，留到 P3 之后再评估。

### 14.7 逐项 TODO

见 [`../../plans/agent_arch_todo.md`](../../plans/agent_arch_todo.md)。该文件按
P0～P4 列出每项的 ID、现状、改动、验收门禁、突变靶、依赖与状态；完成定义是
“代码 + 门禁 + 金标 + 文档 + 回归”，不是“函数写完了”。

### 14.8 P0 落地记录（2026-12-24）

P0 的四项功能硬伤已落地，门禁与金标同步：

| 项 | 落点 | 门禁 |
|---|---|---|
| P0-01 `task` 真实结果 | `subagent_result_status/text`；`agent_host` 的 `session/prompt` result 增加 `text`；`tool_task` 回 `status=ok; text=...` | `agent_task` 的 `at.has.text` / `at.no.jsonrpc` / `at.fail.*` |
| P0-02 MCP 结果归一化 | `McpCallResult` / `mcp_call_ex` / `mcp_result_parse`；`tool_mcp` 处理 `isError`、image 落盘、structured、tool 名转义 | `agent_mcp` 的 `am.fail.*` / `am.image.*` / `am.structured.*` / `am.quote.*` |
| P0-03 工件门禁 | `ToolResult.artifact/mime`；`tool_image`/`tool_anim`/`tool_doc`/`tool_mcp` 挂工件；`OrchCfg.artifacts`；`GOAL_GENERATE`；`TREE_GOAL_GENERATE` | `agent_artifact_gate` |
| P0-04 `task` 超时/组杀 | `SubAgent.deadline_ms`；`subagent_set_deadline`/`subagent_err`；`tool_task` 的 `timeout_ms` | `agent_task` 的 `at.timeout.*` |

P0 之后，`task`、文生图/视频/文档/音频/3D 才真正可用；P1 的统一能力注册表与控制面
（`AgentTool` 元数据、删 8 处名字表、动态 catalog、stdio 取消/审批）仍是下一阶段。

### 14.9 P1 进展（2026-12-24）

P1 的六项已落地：

| 项 | 落点 | 门禁 |
|---|---|---|
| P1-01 `AgentTool` 元数据 | `origin/effects/evidence/progress/parallel/idempotent`；19 个工具逐行填 | `agent_tools` / `agent_artifact_gate` |
| P1-02 `invoke_fn`/`bind` | `agent_tool_register_ex`；`agent_tool_invoke_row` 优先 `invoke_fn(ctx,name,args)` | `agent_tools` / `agent_artifact_gate` |
| P1-03 删名字表 | `orchestrator` 的 repeat/route/read/force/plan/evidence/note 改为读元数据 | agent 全族回归 |
| P1-04 动态 catalog | 新增 `catalog.bs`；`PB_SKEL_2` 只留纪律句，`pb_skel` 注入分组目录 | `prompt_build`（`t3.bytes` 3621 / floor 2906） |
| P1-05 容量/前缀 | `AGENT_TOOL_MAX` 64→256；`agent_tool_find_prefix` / `agent_tool_count_by_origin` | `agent_registry_scale`（219 行） |
| P1-06 控制面 | `AgentHost` ctrl 队列（上限 256）+ 读线程；`host_poll_control` 挂在 `orch_loop`/`orch_do_calls`；`ag_ask` 轮询审批 | `agent_control_plane`（真 `bin/bsagent`：cancel -76；审批 allow 后工具执行） |

P1-03 之后，`image/anim/doc` 会被识别为 WRITE/ARTIFACT，`task` 为 DELEGATE，`mcp` 为
ACTION；`orch_force_allowed` 不再把生成类工具拦在预算压力之外。P1-04 之后，新增工具
或 MCP 工具不需要改 `PB_SKEL_2`，目录会从注册表自动出现。

**WS 模式**：握手已支持标准客户端（`WebSocket-Key:` + 正确 accept）；控制面已接（读线程 + ctrl 队列 + `host_poll_control`）；取消已下沉到 SSE 读环的帧边界（`llm_set_stream_abort` + `orch_stream_abort`），`ws_control_gate.sh` 在真流式端点下 0.5 秒发 cancel、0.60 秒看到 `-76`（旧实现 5.05 秒）。原边界（已解）：`--listen` 走单槽 pump、审批按「无通道即拒」。

回归读数（2026-12-24）：agent 全族 26 案（`agent_tools` / `agent_task` / `agent_mcp` /
`agent_host` / `agent_plan` / `agent_sched` / `agent_budget` / `agent_cancel` /
`agent_loop_min` / `agent_llm_min` / `agent_llm_error` / `agent_trunc` / `agent_session` /
`agent_multi` / `agent_tree_prompt` / `prompt_build` / `agent_artifact_gate` /
`agent_anim` / `doc_convert_tool` / `agent_compact` / `t13_router` / `t14_fail_stats` /
`subagent` / `mcp_client` / `agent_registry_scale` / `agent_image_gen`）全部 PASS；
`ToolResult` 的其他消费者 `tool_plan` / `ckb_tools` / `agent_run` / `symlink_fence` /
`tc_tool_mail` 也全部 PASS；控制面 `agent_control_plane`（真 `bin/bsagent` + mock LLM）
PASS；`tests/scan.sh`（357 文件 / 0 错误）、`tests/xref_ledger.sh`、
`tests/doc_index_sync.sh` 全绿。

### 14.10 P2 进展（2026-12-25）

P2 的五项已落地：

| 项 | 落点 | 门禁 |
|---|---|---|
| P2-01 per-host broker | `mcp/broker.bs`；`AgentHost.mcp_broker`；`ToolCtx.mcp`；`tool_mcp` 优先走 broker | `mcp_broker` |
| P2-02 多服务器配置 | `--mcp name=command` 可重复；`bsagent.json` 的 `mcpServers`；`broker_start` | `mcp_config` |
| P2-03 逐工具注册 | `ToolCtx.raw_args`；`broker_register_tools` → `mcp.<server>.<tool>`；`--allow-tool` 逐工具；`broker_result_to_tool` | `mcp_broker_tools` |
| P2-04 生命周期 | `McpClient.deadline_ms`；`mcp_call_ex_timeout`；`broker_call` 失败清健康位；`broker_restart` | `mcp_broker_lifecycle` |
| P2-05 会话隔离 | `McpServerEntry.sessions`；`broker_call_session` 按 session 选客户端 | `mcp_broker_session` |

P2 之后，MCP 不再是“一个 `mcp` 网关 + 一段 raw tools/list”，而是
**per-host 多服务器 + 逐工具 schema/risk/approval + 超时/重启 + 会话隔离**。
`mcp` 网关仍保留 `list`/`call` 兼容入口；新代码应优先用 `mcp.<server>.<tool>` 行。

**残**：MCP 服务器的 stderr 仍继承 agent stderr，没有 per-server 日志文件；P3 可补。

### 14.11 P3 进展（2026-12-25）

P3 的七项已全部落地（P3 完成，下一阶段 P4 评估与灰度）：

| 项 | 落点 | 门禁 |
|---|---|---|
| P3-01 `SubagentProfile` | `subagent.bs` 内置 read-only/code-worker/image-worker/doc-worker/research-worker；`SubCfg.profile`；`subagent_argv_profile` | `subagent_profile` |
| P3-02 worker 能力裁剪 | `bs_agent --agent-profile <name>` 按白名单停用工具；`--worker` 默认 read-only | `subagent_profile` 的 `sp.reg.*` |
| P3-05 结果契约 | `subagent_result_turns/calls`；`tool_task` 回 `{"status","text","turns","calls","artifacts"}`（artifacts 为子会话产物路径数组，D-39 已消） | `agent_task` |
| P3-08 子代理 MCP/审批/CKB | `broker_launch_flags` 传 `--mcp`；`subagent_set_approver` 中继反向审批；`--ckb-index` 复用父索引 | `subagent_relay` |
| P3-06 router/skill | `router.bs` 规则分类；`skill.bs` 内置提示 + `<ws>/.agent/skills/*.md` 热加载（首行 `allowed_tools:` 白名单由 `tool_guard` 硬执行）；`ToolCtx.skill` / `ToolCtx.skill_tools`；`prompt_build` 注入 | `router_skill` |
| P3-03 异步 task | `TaskTable`/`TaskHandle`（`owner` 按父会话隔离）；`task.run/wait/collect/cancel`；工作线程跑 `subagent_prompt` | `task_async` |
| P3-03b `task` 全链 | 模型发 `task` 调用 → `orch_do_calls` → `tool_guard` → mock ACP 子代理 → 结果回填第二轮 | `agent_task_loop` |
| 响应匹配 | `subagent_call` 跳过一切带 `method` 的帧（`ui/show` 用页 rev 当 id，会与请求 id 撞车） | `subagent_uishow` |
| P3-04 工作区隔离 | read-only 裁剪注册表；shared 用 `.agent/locks/workspace.lock`；isolated 用 `.agent/worktrees/<tag>` 副本 + 合并 | `subagent_profile` / `task_lock` / `task_isolated` |
| P3-07 verifier + plan 节点 | `verifier.bs`；`TaskNode` 增加 delegate/wait/approve 与 tool/agent/verifier；`tree_validate_plan` 校验；`orch_plan_dispatch` 自动执行 | `verifier` / `plan_delegate` / `plan_dispatch` |

P3 之后，子代理不再只是“同一个 agent 的 clone”：它有 profile、能力白名单、结果契约；
主 agent 会按任务类型选 skill，并把 skill 提示注入系统行。

**残**：
- 子代理已传 MCP / 审批 / CKB（`broker_launch_flags` + `subagent_set_approver` 反向审批中继 + `--ckb-index` 复用父索引，门禁 `subagent_relay`）；**异步 task 不挂审批中继**（worker 可能活过本轮，父 `ToolCtx` 届时已释放，挂上去就是悬空回调；按「无通道即拒」）。
- `artifacts` 已回传（`OrchCfg.artifacts_txt` 去重、上限 64 → `session/prompt` 的 `artifacts` 数组 → `task` 原样回传；门禁 `agent_task` 的 `at.artifacts.*`）。
- 异步 task 已落地；任务表按 host 持有，但按 `(owner,id)` 隔离（`TaskHandle.owner` = 父会话）。
- read-only 硬约束、shared 锁、isolated 副本/合并均已落地。
- `verifier.bs`、plan 的 delegate/wait/approve 节点校验与 `orch_plan_dispatch` 已落地；默认关闭（`OrchCfg.plan_auto=0`）。
- skill 的 `allowed_tools` 已硬绑定到 `tool_guard`（`.agent/skills/*.md` 首行 `allowed_tools:` 白名单；越界回 `GUARD_ERR_NOT_ALLOWED`）。

### 14.12 P4 进展（2026-12-25）

P4 是评估与灰度，四项的落点与门禁：

| 项 | 落点 | 门禁 |
|---|---|---|
| P4-01 每类任务 benchmark（已量） | `tests/agent_arch_bench.sh`：15 个任务类型门禁（chat/code/doc/image/anim/mcp/plan/subagent/relay/task/async/isolated），打印 PASS/FAIL + 墙钟；脚本门自己 `bash tests/<name>.sh`（交给 `run.sh` 会 `SCOPE=0` 假绿）。真模型档见 `docs/live_bench.md`（LongCat-2.6：write 3/3、change 2/3、review 3/3；`tests/bench/last_live.txt`） | `agent_arch_bench.sh` |
| P4-03 MCP 安全审查 | `docs/agent_security.md`：威胁模型、唯一调用路径、MCP/子代理/控制面/提示注入的已落地控制与残 | `mcp_security.sh`（已进 `all_gates.sh`） |
| P4-04 文档收口 | `docs/总纲.md` §4.2（19 件内置工具 + MCP 逐工具行）、`hub.md` §7.3、`plans/mcp_integration.md`（网关降为兼容入口）、`DEBT.md` D-38～D-44 | `xref_ledger.sh` / `doc_index_sync.sh` / `debt_ledger.sh` |

**同时补掉两条 P3 欠账**（门禁已进对应案）：

- D-40 任务表按会话隔离：`TaskHandle.owner` + `task_table_find(t,id,owner)`；`ta.owner.*` / `ta.cross.*`。
- D-41 skill `allowed_tools` 硬绑定：`.agent/skills/*.md` 首行白名单 → `SkillEntry.tools` → `ToolCtx.skill_tools` → `tool_guard_invoke` 查 `tool_list_has`，越界 `GUARD_ERR_NOT_ALLOWED(-13)`；`rs.tools.*` / `rs.guard.*`。

**残**：
- P4-01 的 live 档（`BENCH_LLM_*`、每类 3 次重复、成功率/turns/tokens 分阶段归因）待做；离线基准不是成功率。
- P4-02 flat vs router+worker A/B 需 live 模型，未开始。
- `docs/agent_security.md` 列的 D-38 / D-39 / D-42 / D-43 四条欠账仍未还（D-40 / D-41 已消）。
