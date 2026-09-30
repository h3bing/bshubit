# 统一内部表示（IR）+ 三支柱落地计划——自 L1 逐级推进

## 执行进度（持续更新）

- 阶段1-pre 探针：**完成**（形参位 Ops 载体直调、brace-init 写 fn 字段、堆行读回，全部通过）。
- 阶段1a L1：**完成**（hub_ref/hub_meta/hub_handle 回调改 L1-base/hub_fn.bs 载体视图；hub_alloc 隐患处置；L1 窄常量 U8 标注；顺带修 ini.bs 真实内存泄漏、修复 slice 排序族既有悬垂指针缺陷）。
- 阶段1b L2：**完成**（slice/tree/list 全量签名迁移至 HubCmpFn/HubEqFn/HubEachFn/HubTreeEachFn/HubDisposeFn 载体，L1+L2 `as Ptr32` 清零；门禁 run.sh 19/19、errors 7/7、scan 93/91）。
- 阶段1c：**完成**（hub_str_compare + hub_map_sorted_keys；确定性序列化契约条款待与 1d 一起写入规范）。
- 阶段1d：**完成**（hub_ir.bs --check 通过；union 语法定稿 `union @ N:` 无花括号；ir_bool_of/返回类型/杂散标签修复；tests/cases/hub_ir_flow.bs 25 断言含 ABA 世代与 MAP 插入序逐字节相等；三门禁 run.sh 20/20、errors 7/7、scan 94/92/48 基线不变；lang_spec.md 新增 §10.6 确定性序列化契约 + clean 版 §17；hub.md 段位表加 22–49 行、L1/L2 表补 hub_fn/hub_ir、L6 HUB_IR 与运行时 IR 同名注记）。
- 阶段2：**完成**（L3 8 模块 ptr_call_*/Ptr32 清零；hub_message 路由改 MsgRouteSlot 值返回+dispatch；rpc 新增方法注册表；command/event/scheduler/statemachine/pipeline/protocol 全部 typed fn 形参+视图行回写；修复 3 处栈逃逸悬挂指针（rpc_call/event_on/command_register 改堆单元）；**编译器修复**：gen_param_list 支持 AST_TYPE_FN 形参（fn(P)->R → "RET (*name)(C)"，与 view 字段同法 bs_fnptr_to_c），fn 形参不再是 int 误码；新用例 tests/cases/hub_rpc_registry.bs（39 值）；门禁 run.sh 21/21、errors 7/7、scan 94/92/48 基线不变、tests/L1–L3 遗留文件 --check 全过）。
- 阶段3：**进行中**——L4 文档域升格为 IR 宿主。

## Context

战略共识（上轮会话）：AI 时代 agent 的核心产物是文档；hub 的三大支柱——**文档管线（内容）、渲染管线（展示）、网络管线（通信）**——应当是同一个**类型化文档代数（IR：事件溯源节点树）**上的三张解释器表。doc_pipe 已用 Ops 注册表示范该形状（9 格式单表分派，24 断言全绿）。本计划把该构想逐级落实，并同步迁移存量不规范写法。

勘察确认的现状与债务（本会话两个 Explore agent 结论）：

| 债务 | 规模 | 位置 |
|---|---|---|
| `as Ptr32` 直调 | 34 处库代码 | L1:3（handle/ref/meta）、L2:16（slice/tree/list 回调）、L3:4、L5 net_pipe:6、L6 agent:5 |
| `ptr_call_*` 底层直调（违反 hub_ptr.bs:139 自身注释） | 11 处 | L3 rpc/protocol/pipeline/command/message/event |
| 窄常量未标 U8 且比较点未转换 | ~250 声明 / ~190 比较点 | 全库；重灾 bson/cbor/msgpack/http/yaml/json/toml/xml |
| `hub_alloc` 读未初始化 | 3 处 | hub_ptr.bs:76、hub_value.bs:202、ini.bs:97–98 |
| `slice_unique` 传 `0 as Ptr` 给出参 | 隐患 | hub_slice.bs:462 |
| net_pipe：`net_conn_bind` 坏（写 0 而非 impl_fn）、HTTP send/recv/close 是桩、无注册表、README 与代码脱节 | — | L5-pipe/net_pipe.bs:192–207, 299–310 |
| map 哈希槽迭代序泄漏进序列化（无确定性序契约） | — | L2-structure/hub_map.bs（无插入序链） |
| float payload 惯例异常：toml.bs:111 `F64 as I64` 截断 vs json 的位模式惯例 | 待验证 | L4-domain/codec/document/toml.bs |

层级铁律（hub.md:70–76）：`L6→L5→L4→L3→L2→L1`，只能向下依赖。IR 被 L4/L5/L6 共用且不含格式语义 → **IR 节点代数落位 L2-structure/hub_ir.bs**，占用 core.bs 预留段 **22–49**（文档域 200–230 保持为"文档域宿主结构"，1100–1130 仍是 L6 编译器 IR 名号，不冲突但将在 hub.md 注明"HUB_IR 运行时节树在 L2=22–49，L6 编译器段另名"）。

语言立场不变：原语冻结；唯一语法增项（静态表字面量 + `countof`）放最后评审，且仅当注册表样板在实践中反复出现才立项。**本计划预计零编译器改动**；若探针证伪某个必要形状，才回到编译器。

每阶段门禁（全绿才进下一阶段）：
`make -s`（如编译器被动）→ `tests/run.sh` PASS 数只增不减 → `tests/errors.sh` 7/7 → `tests/scan.sh` 92/90 基线 → 全库 `--check` 与 doc_pipe_flow、codec 冒烟 `30 15 6 6 17 2` 稳定。

---

## 阶段 1：L1/L2 基座（回调形状规范化的起点 + IR 落地层）

**1a. L1 修复与扫尾**
- `hub_ptr.bs:76`、`hub_value.bs:202`：`hub_alloc` → `ptr_calloc`（或紧跟 `hub_memset`），消除读未初始化。
- L1 三个 `as Ptr32`（hub_handle.bs:163、hub_ref.bs:46、hub_meta.bs:113）：这三处是"回调参数/字段"形态——按 1b 的规范形状（Ops 视图包裹）改造其公共 API 的回调载体。
- 窄常量：L1 内被比较的 U8/枚举常量补 `: U8` 标注（§4.2 惯例）。

**1b. L2 回调形状规范化（消灭 16 处 Ptr32，确立全库范式）**
- 新增 **`L2-structure/hub_fn.bs`**：定义回调载体视图族（typed fn 字段是 §6.6.1 唯一合法形态）：
  ```bs
  view HubCmpFn:  compare: fn(Ptr, Ptr) -> I32 @ 32
  view HubEqFn:   eq:      fn(Ptr, Ptr) -> Bool @ 32
  view HubFreeFn: free:    fn(Ptr) -> Void @ 32
  ```
  （首字段 HubHeader @ 0，SIZE 显式；调用点形如 `ops.compare(a, b)`。）
- **签名迁移**：`slice_sort_bubble/insertion/quick/merge/heap`、`slice_qsort/msort/merge`（内部）、`slice_binary_search`、`slice_min_index/max_index/unique`、`slice_search/startswith/endswith`，以及 hub_tree.bs:151,170、hub_list.bs:51,172,186,237 的 `cmp_fn: Ptr / eq_fn: Ptr / free_fn: Ptr` 参数改为 `ops: HubCmpFn` 等。库内直调 `ops.compare(...)`，删除全部 `as Ptr32`。
- `hub_slice.bs:462` `slice_pop(s, 0 as Ptr)`：改为弹出到堆哨兵单元或内部直接 len-- 路径，消除空出参隐患。
- 影响面：`grep -rn "slice_sort\|slice_binary_search\|slice_unique\|tree_.*cmp\|list_.*cmp" tests/ L*-*/` 逐个改调用点（构造 Ops 视图行，模式同 doc_pipe 的 brace-init：`HubCmpFn { header: …, compare: my_cmp }`——需先探针确认"形参视图字段直调"与"brace-init 传函数名进 fn 字段"在形参位可用；探针不过则退回"每个使用点局部 `let o: HubCmpFn; o.compare = fn…`"）。
- **1c. 确定性序契约（为 IR 序列化与 KV 族 codec 铺路）**
  - `hub_map.bs` 新增 `hub_map_sorted_keys(m: HubMap) -> HubSlice`：收集键 → 用 HubCmpFn(字符串比较) 排序。哈希序 `iter_first/next` 保留为"无序枚举"，规范注明。
  - lang_spec 新增条款（§11.4 或 §10 新小节）："**确定性序列化契约**：任何 encode 路径不得依赖 map 槽位序；KV 族编码器必须按 `hub_map_sorted_keys` 序（或插入序旁表序）输出。"
- **1d. IR 节点代数入库（新模块 `L2-structure/hub_ir.bs`）——纯库，不动语言**
  - **节点信封**（§7.6 union 载荷组）：
    ```bs
    view IrNode:
        header: HubHeader @ 0        # type = HUB_IR_NODE (段位 22 起), size = 48
        kind:   U8 @ 32              # IR_KIND_*（文本/数/布尔/空/映射/序列/文档/块…）
        flags:  U8 @ 33
        refcount/next 索引等: U32 @ 36
        union @ 40 之外不足 → 实际布局：IR_NODE_SIZE = 72
        union @ 40 { as_int: I64, as_float: F64, as_str: Ptr, as_kid: U32 /*首子节点句柄*/ }
        len:    U32                  # 子节点数 / 文本长度（视 kind）
    ```
    （最终偏移在实现时按"显式固定偏移、字段不重叠除非 union"规则定稿，L2 README:390 要求。）
  - **句柄与 arena**：`Hir` = U32 arena 索引（0 = 空句柄哨兵）；arena = `HubSlice(elem_size=IR_NODE_SIZE)` + `slice_get`；**世代号 U32 并入 header.flags 或独立字段**防 ABA（节点释放后索引复用）。稳定句柄跨编辑有效。
  - **编辑日志**：`IrEdit` 记录 view（op: U8 = SET/APPEND/REMOVE/INSERT、target: U32 句柄、field: U8、payload union）存 `HubSlice`，append-only；`ir_apply(arena, edit)` 正向回放，`ir_log` 供审计/回滚（本阶段只做 append + apply，undo 后置）。
  - **公共 API 草案**：`ir_arena_create/free`、`ir_new(arena, kind…) -> U32`、`ir_get(arena, h) -> Ptr`、`ir_text/ir_int/ir_float/ir_bool/ir_null` 构造、`ir_append_child/ir_remove_child/ir_children`、`ir_get_key/ir_set_key`（映射节点 = 有序键值对子列表，键存子节点）、`ir_edit_begin/log/apply`、`ir_canonical_serialize(arena) -> HubSlice`（前序 + `hub_map_sorted_keys` 序 → 字节确定）。
  - core.bs 注册：`HUB_IR_NODE: U8/U16 = 22` 起，`IR_KIND_*` 窄常量全部 `const X: U8 = …`；hub.md §八 段位表加 22–49 行说明。
  - 新用例 `tests/cases/hub_ir_flow.bs`：构造/编辑/回放/两次不同插入序 → canonical 序列化逐字节相等（锁死确定性序契约）。

## 阶段 2：L3 回调与事件形状统一
- 11 处 `ptr_call_*`（rpc/protocol/pipeline/command/message/event）+ 4 处 `as Ptr32`（command:145、statemachine:73/81、scheduler:78）全部改为阶段 1b 的 Ops 载体或直接 typed fn 字段（存储型字段如 `HubPipelineNode.handler`、`HubCommandNode.fn_ptr`、`HubEvent…handler` 从 `Ptr @ n` 升级为 fn 字段，视图 SIZE 调整并同步构造点）。
- hub_rpc/hub_message 中 `fn_ptr: Ptr` 载荷：改为 `HubHandlerFn { header…, call: fn(Ptr) -> Ptr }` 载体入表（RpcMethod 表本身可顺手升级为 §6.6.6 Ops 注册表形状，作为 L3 示范）。
- L3 窄常量 U8 扫尾（statemachine/queue 等状态比较点）。
- 门禁 + 新用例：`hub_rpc_registry.bs`（注册-分派往返）。

## 阶段 3：L4 文档域升格为 IR 宿主
- **HubDocument v2**（L4-domain/document/hub_document.bs）：blocks 槽改存 IR 句柄（arena 随文档持有），新增块 kind KV=7、ROW=8；保留 `hub_doc_add_block/hub_doc_free/hub_doc_clone` 公共签名。
- **九 codec 改发/收 IR**：decode 返回模型堆单元改为 IR arena 根句柄信封（模型自校验 `model_type` 相应更新为 HUB_IR_* 判别），encode 从 IR 读。**公共 codec 签名 `fn(Ptr,I32)->Ptr` / `fn(Ptr)->HubSlice` 不变**——doc_pipe 注册表与 24 断言因此免疫。分两批：批 A（json/csv/ini/toml/yaml/xml：HubKV→IR 映射节点），批 B（html/markdown→IR 文档节点树；table_md→IR 序列-of-映射）。
- **float 惯例统一**：探针确认 json `JSON_IS_FLOAT` 路径的位存法后，修 toml.bs:111（及同形点）为同一惯例；`tests/cases` 补浮点往返断言。
- **doc_pipe_convert 启用**：`DocFormatOps` 增两字段 `to_ir: fn(Ptr) -> Ptr` / `from_ir: fn(Ptr) -> HubSlice`（同族恒等/直连；跨族经 IR 中枢）；新公共函数 `doc_pipe_convert(in_fmt, out_fmt, src, n, out) -> I32`；无通路返回已预留的 `DOC_ERR_CONVERT`。复合值（HUB_V_PTR）跨族降级规则写进 doc_pipe 头注释。
- 新用例：`doc_convert_matrix.bs`（json→yaml→toml→json 幂等、csv→markdown 表、任意→json 稳定）。

## 阶段 4：L5 三支柱对齐
- **render_pipe.bs（新建 L5-pipe）**：与 doc_pipe 同构的 `RenderTargetOps { target, render_node: fn(Ptr arena, U32 h, Ptr out) -> I32 }` 注册表 + `render_pipe_emit(arena, root, target)`，先做三个后端：markdown 文本、html 文本、（L4 media 光栅可选桩）。kind-keyed 解释 IR，示范"三支柱=同一棵树的三张表"。
- **net_pipe 补齐**：`net_conn_bind` 修复（真正写入 stage 槽）；when-cascade 装载改 **NetProtocolOps 注册表**（照 DocFormatOps 形状：protocol/connect/auth/handshake/send/recv/close/free_ctx）；6 处 `as Ptr32` → 形参字段直调（阶段 1 探针结论适用）；HTTP 四桩接真（委托 L4 hub_http.bs 已有客户端）；ws/mqtt/其余协议保留 bind 但 send/recv 未实现路径返回 `NET_ERR_*`（不再静默 0）；`transport/use_tls/host/port` 要么被 http/tls 绑定实际消费，要么删字段（连同 README 行）；重写 L5-pipe/README.md 与代码一致。
- L5 窄常量 U8 全量扫（net_pipe 18 处）。
- 新用例：`render_pipe_flow.bs`（IR→markdown/html 恒等冒烟）、`net_pipe_registry.bs`（假协议注册-分派，测试不出网）。

## 阶段 5：L6 agent 四动词收口
- hub_agent 顶层暴露 `agent_read / agent_edit / agent_render / agent_send`，全部以 IR arena 为唯一内容通货（read=doc_pipe 入、edit=ir_edit、render=render_pipe 出、send=net_pipe 出）。
- 5 处 `as Ptr32`（hub_agent:84/106/158、acp:122、agent_tool:120）→ Ops 载体；`acp_register_renderer` 链保留但 `AcpRenderHandler.render_fn: Ptr @ 40` 升级 fn 字段，分派走 widget/kind 表（与 render_pipe 合流）。
- hub.md 增"三支柱与 IR"一节（架构图：一棵树 × 三张表）。

## 阶段 6：规范回填 + 语法增项评审
- lang_spec.md / lang_spec.clean.md：新增规范性章节"**惯用法库**"（Ops 注册表、回调载体视图、堆 out 单元、确定性序契约、IR 节点信封模式，各配正/误对照例）；§18 如新诊断则补码（预计无）；变更记录 0.4.0。
- **静态表字面量 + countof 评审**：统计阶段 1–5 中 `ptr_calloc(N,SIZE)+N 行 brace-init` 样板重复次数；≥3 个模块重复才立项，作为唯一语法改动另出计划。

## 存量窄常量全库扫（穿插执行）
阶段 1–5 中被触碰文件必改；未触碰的 codec 内部常量（bson/cbor/msgpack/protobuf 等 ~190 点）单列一个收尾机械批：`const X: U8/U16 = …` + 删冗余 `as U8`，每模块过门禁。

## 关键文件
- 新建：`L2-structure/hub_fn.bs`、`L2-structure/hub_ir.bs`、`L5-pipe/render_pipe.bs`、对应 tests/cases 若干
- 改动重点：`L2-structure/hub_slice.bs`（签名迁移核心）、`L2-structure/hub_map.bs`、`L3-interaction/hub_{rpc,command,message,event,pipeline,statemachine,scheduler,protocol}.bs`、`L4-domain/document/*.bs`、`L4-domain/codec/document/*.bs`、`L5-pipe/{doc_pipe,net_pipe}.bs + README`、`L6-app/agent/*`、`core.bs`、`hub.md`、两份规范
- 不改：`bootcompiler/compiler.c`（除非探针证伪形状；届时单独回炉计划）

## 风险
1. **slice/tree/list 公共签名变更**是最大爆炸半径（tests/L1-L3 + 库内调用点全要改）——探针先行、一模块一门禁、失败即回退该模块（非 git 仓库，改动前先 `cp` 到 `.bak-<phase>`）。
2. 形参位 typed fn 字段直调若探针不过：退路是 Ops 视图整体 `as Ptr` 后 `(*(x as *HubCmpFn)).compare(...)`（doc_pipe 已验证的形态）。
3. codec 模型换血可能扰动 doc_pipe_flow/codec 冒烟基线——公共签名不变 + 分两批 + 每批全门禁可收敛。
4. 段位 22–49 启用需同步 hub.md 与 core.bs 的 `hub_type_is_valid`，漏一处即全库扫描可见。
