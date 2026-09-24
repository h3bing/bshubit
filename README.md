# ByteStream Hub（bshubit）总纲 README

> 一句话：**一切数据皆是 Hub，一切格式先成一棵树，一切分派只经一张表。**
>
> 本文件是体系的入口总纲：讲清楚整个系统如何工作（附流程图），并以
> **文档管道（doc pipe）**为模板把「打开 → 解码 → IR → 查询/编辑 → 编码 → 保存」全流程跑通一遍，
> 最后给出统一错误码约定与代码风格规范。详细规范见 [`hub.md`](hub.md) 与
> `bootcompiler/lang_spec.md`，各层细节见各目录 README / 文件头注释。

---

## 一、系统是什么

ByteStream Hub 由两部分构成：

| 组成 | 位置 | 职责 |
|------|------|------|
| **ByteStream 编译器（bshost）** | `L4-domain/compiler/` ～ `L6-app/compiler/`、`bin/bshost` | **主力编译器**：.bs → C99 → 内部集成 libtcc（exe / 进程内 jit）；配置 `bin/bshost.json` |
| **LSP 服务（bslsp）** | `L5-pipe/lsp_pipe.bs`、`bin/bslsp` | 长驻 stdio 语言服务，配置 `bin/bslsp.json` |
| **C 引导编译器（bscc）** | `bootcompiler/`、`bin/bscc` | 自举种子与**差分基准**（--emit-tokens/--emit-ast/--check/--emit-c）；不再用于产出交付二进制 |
| **Hub 标准库** | `core.bs` + `L1-base/` ～ `L6-app/` | 六层数据表示与处理能力 |

常用命令：

```bash
bin/bshost --check <file.bs>           # 类型检查（诊断与 bscc 逐字节一致）
bin/bshost --run <file.bs>             # 进程内编译并运行（退出码透传）
bin/bshost <file.bs> -o out            # 编译为可执行文件（内部 libtcc, 不 fork 外部编译器）
bin/bshost --emit-c -o out.c <file.bs> # 导出中间 C 代码（排障用）
bin/bshost --string --jit 'fn main() -> I32:
    return 3'                          # 字符串源直接运行
bin/bslsp                              # LSP stdio 服务
bin/bscc <file.bs> --emit-tokens -     # 导出 token 流（自举词法器交叉验证基准）
bin/bscc <file.bs> --emit-ast -        # 导出 AST 树（自举语法器交叉验证基准）
bash tests/run.sh                      # 全部门禁用例
bash tests/errors.sh                   # 诊断信息质量用例（须 10/10）
bash tests/scan.sh                     # 全库静态扫描基线（files=130 clean=128 total_errors=48）
bash tests/agent_http_roundtrip.sh     # LLM 传输联机：127.0.0.1 mock 跑 HTTP 往返（需 python3，独立于 run.sh）
bash tests/lexer_cross.sh              # 词法交叉：C 词法器 vs L4-domain/compiler/lexer.bs（须 10/10 逐字节一致）
bash tests/parser_cross.sh             # 语法交叉：C 语法器 vs L4-domain/compiler/parser.bs（须 11/11 逐字节一致）
bash tests/sema_cross.sh               # 语义交叉：bscc --check vs bs 语义器（全仓 .bs 逐字节一致）
bash tests/codegen_cross.sh            # 代码生成交叉：bscc --emit-c vs bs 代码生成器
bash tests/compile_pipe_cross.sh       # 编译管道交叉：L5 管道全流程
bash tests/fixed_point.sh              # 引导器自举定点（bscc 版）
bash tests/bshost_cross.sh             # 主力交叉：check + emit-c + 运行（exe 路径 vs jit 路径）三路逐字节一致
bash tests/bshost_failmodes.sh         # 坏输入差分：不存在/目录/设备文件作源或导入 + 阶段失败具名 + 宿主不死
bash tests/bshost_fixed_point.sh       # 主力定点：bshost 重建 bshost/bslsp → 定点 + 冒烟
bash tests/bshost_only_rebuild.sh      # 仅用 bshost 可复现重建全部交付二进制（不调 bscc）
python3 tests/bshost_serve_cross.py bin/bshost # 长驻 --serve: 帧/JSON 合法性 + 诊断逐条对 bscc + jit 折叠常量 + RSS 收敛
python3 tests/bslsp_corpus.py bin/bslsp  # LSP 全语料诊断交叉 + 三轮 RSS 收敛（长跑零泄漏）
```

---

## 二、六层架构

```
L6  app       应用层     agent（智能体四动词/工具/ACP） · compiler（bshost/bslsp 宿主与 JSON 配置）
L5  pipe      管道层     doc_pipe · render_pipe · net_pipe · compile_pipe · lsp_pipe   ← 三支柱
L4  domain    领域层     codec/document · codec/data · network · media · document · system · compiler（自举前端）…
L3  interact  交互层     message · event · command · rpc · pipeline · statemachine …
L2  structure 结构层     slice · map · set · tree · table · **hub_ir（统一内部表示）** · hub_fn 惯例 …
L1  base      基础层     header · value · ref · handle · ptr · text …
core.bs                类型段位、HubHeader、根类型
```

**依赖铁律**：只能上层 import 下层（L6 → L5 → L4 → L3 → L2 → L1），禁止反向与成环。

---

## 三、核心思想：一棵树 × 三张表

所有网络协议、所有文档格式、所有渲染目标，本质上都是同一条生命周期套在同一棵树上：

```
                       ┌────────────────────────────────────────────┐
   源文本 ──decode──▶  │        HubIrModel（L2 hub_ir.bs）           │   ──encode──▶ 目标文本
                       │   一棵不可变句柄树 + append-only 编辑日志     │
                       └────────────────────────────────────────────┘
                          ▲                ▲                 ▲
                 doc_pipe 表        render_pipe 表       net_pipe 表
                 （9 种格式）        （markdown/html…）   （http/ssh/ws…）
```

- **树是唯一通货**：编解码器一律 IR 原生——`decode(文本) → HubIrModel`、`encode(HubIrModel) → 文本`。
  任意两格式互转（`doc_pipe_convert`）因此不需要两两适配器，N + M 而非 N × M。
- **表负责分派**：每支柱一张 Ops 注册表，分派收敛到**唯一查找点**；未命中返回专属错误码，
  绝不落到 default 实现。新增格式/目标/协议 = 表加一行。
- **确定性由契约保证**：MAP 序列化按键字典序、子链保序、编辑日志可回放；
  相同输入树 + 相同注册表状态 ⇒ 相同输出字节（门禁用例即以此断言逐字节恒等）。

IR 节点种类（`L2-structure/hub_ir.bs`）：

| kind | 值 | 含义 | kind | 值 | 含义 |
|------|----|------|------|----|------|
| NULL | 0 | 空 | DOC | 7 | 有序块链（块语义看 tag） |
| TEXT | 1 | 借用字符串 | RAW | 8 | 原文兜底（无损保留） |
| INT | 2 | 整数 | PAIR | 9 | 键值对（子0=键，子1=值） |
| FLOAT | 3 | 浮点 | | | |
| BOOL | 4 | 布尔 | 信封 | | `HubIrModel{arena, root}`，`header.type = HUB_IR_MODEL(24)` 自判别 |
| SEQ | 5 | 有序序列 | | | |
| MAP | 6 | 映射（子须为 PAIR） | | | |

---

## 四、模板全流程：以 doc 管线为例

### 4.1 流程图

```mermaid
flowchart LR
    A[文件/内存源] -->|hub_file_open / read_ex| B[源文本 Ptr]
    B -->|doc_pipe_create + open + parse| C{格式在 DocFormatOps 表中?}
    C -- 否 --> E1[DOC_ERR_PARSE 显式失败]
    C -- 是 -->|decode → ir_set_root| D[HubIrModel 树]
    D --> Q[查询: ir_map_find / child_at / text_of / int_of ...]
    Q -->|命中句柄| D2[编辑: ir_set_text / set_int / append_child / insert_child]
    D2 -->|自动记编辑日志| D
    D -->|doc_pipe_export 或 doc_pipe_convert| F[encode 自检根 kind]
    F -- 形状不符 --> E2[空切片: 退化不崩溃]
    F -- 通过 --> G[目标文本 HubSlice]
    G -->|hub_file_write_ex| H[保存落盘]
```

阶段状态机（`DocPipe.state`）：

```
DOC_PIPE_NEW(0) ──open──▶ DOC_PIPE_OPENED(1) ──validate──▶ DOC_PIPE_VALIDATED(2)
      │                                                          │
   close ◀── DOC_PIPE_CLOSED(4) ◀──parse── DOC_PIPE_PARSED(3) ◀──┘
```

`parse/export` 前有状态门禁：`NEW/CLOSED` 状态直接返回 `DOC_ERR_NOT_OPENED`，不会静默半路执行。

### 4.2 一次完整的「打开 → 解码 → 查询 → 编辑 → 编码 → 保存」

```bs
import "core.bs"
import "L4-domain/system/hub_file.bs"
import "L2-structure/hub_ir.bs"
import "L5-pipe/doc_pipe.bs"

fn main() -> I32:
    # ── 1. 打开并读入源文件 ────────────────────────────────
    let h: Ptr = hub_file_open("/tmp/data.json" as Ptr, 0 as U8)     # 0=只读
    when h == 0:
        return 1
    hub_file_seek(h, 0 as I64, 2)                                     # 末尾
    let n: I32 = hub_file_tell(h) as I32
    hub_file_seek(h, 0 as I64, 0)                                     # 回起点
    let buf: Ptr = ptr_calloc(n as U64 + 1, 1 as U64)
    let got: I32 = hub_file_read_ex(h, buf, n)
    hub_file_close(h)
    when got != n:
        return 1

    # ── 2. 解码：doc_pipe 三段（opts 直传文本指针 = 内联源语义）──
    let p: DocPipe = doc_pipe_create("json" as Ptr, buf)
    when doc_pipe_open(p, buf) != DOC_ERR_OK:
        return 2
    when doc_pipe_parse(p) != DOC_ERR_OK:                             # 查表解码 + 信封 tag 自校验
        doc_pipe_close(p)
        return 3
    let model: Ptr = p.doc                                            # HubIrModel 信封
    let ar: Ptr = ir_model_arena(model)
    let root: U64 = ir_model_root(model)

    # ── 3. 查询：线性扫描 MAP 的 PAIR 子链按键取句柄 ─────────
    let vh: U64 = ir_map_find(ar, root, "name" as Ptr)
    when vh == 0:
        doc_pipe_close(p)
        return 4

    # ── 4. 编辑：写记于树（append-only 日志，可回放审计）────
    when ir_set_text(ar, vh, "ByteStream" as Ptr) != 0:
        doc_pipe_close(p)
        return 5
    # 读回验证（写后读文本，确定性契约）
    let eq: I32 = hub_str_eq(ir_text_of(ar, vh), "ByteStream" as Ptr) as I32
    when eq == 0:
        doc_pipe_close(p)
        return 6

    # ── 5. 编码：同一棵树的另一个出口（也可 doc_pipe_convert 跨格式）
    let slot: Ptr = ptr_calloc(1 as U64, 8 as U64)                    # 堆 out 单元
    when doc_pipe_export(p, slot) != DOC_ERR_OK:                      # 文本指针写入该单元
        doc_pipe_close(p)
        return 7
    let text: Ptr = *(slot as *Ptr)

    # ── 6. 保存落盘 ────────────────────────────────────────
    let w: Ptr = hub_file_open("/tmp/out.json" as Ptr, 1 as U8)       # 1=写
    when w == 0:
        return 8
    hub_file_write_ex(w, text, hub_strlen(text))
    hub_file_close(w)

    doc_pipe_close(p)                                                 # 经表释放模型
    return 0
```

要点逐条对应模板原则：

1. **每个阶段都显式检查返回值**——负数是错误、`-6` 之类的专属码可直接诊断，不存在「不知道错在哪」。
2. **模型只经管道装卸**：`p.doc` 是唯一的树入口，`doc_pipe_close` 经注册表 `free_model` 统一释放。
3. **写记于树**：任何 `ir_set_*` 都自动进编辑日志（`ir_edit_count / ir_edit_at` 可回放），
   上层动词（如 L6 的 `agent_edit`）只做守卫与返回语义包装。
4. **编码是同一棵树的另一个出口**：`encode` 自检根节点 kind，形状不符输出空切片（退化，不崩溃）。
5. 同样的骨架换三行代码即可平移到 render_pipe（`render_pipe_model_emit`）与
   net_pipe（`net_conn_create → connect → send/recv → close`）；
   L6 的 `agent_read / agent_edit / agent_render / agent_send_model` 就是这套骨架的动词化。

### 4.3 上层视角（L6 四动词 = doc 模板的收口）

| 动词 | 走向 | 底层 |
|------|------|------|
| `agent_read(a, 源文本, 格式)` | 文档管道入 | doc_pipe parse → 模型句柄写入会话上下文 `a.context["model"]` |
| `agent_edit(模型, 句柄, 新文本)` | IR 原语 | `ir_set_text`（返回编辑日志条数） |
| `agent_render(模型, 目标, out)` | 渲染管道出 | `render_pipe_model_emit` |
| `agent_send_model(模型, 协议, 管道)` | 网络管道出 | `json_encode` → `net_conn_send`（载荷归编解码器、传输归管道） |

---

## 五、统一错误码约定

三个家族共用同一套**符号语义**，调用方只需记一条规则：

> **0 = 成功；正数 = 特殊但非错误（如"跳过本阶段"）；负数 = 失败，且码按阶段专属。**

| 家族 | 成功 | 跳过 | 阶段专属失败 |
|------|------|------|--------------|
| 文档 `DOC_ERR_*` | `OK = 0` | `SKIP = 1` | `OPEN=-1 · VALIDATE=-2 · PARSE=-3 · CONVERT=-4 · EXPORT=-5 · NOT_OPENED=-6 · BIND=-7` |
| 网络 `NET_ERR_*` | `OK = 0` | `SKIP = 1` | `CONNECT=-1 · AUTH=-2 · HANDSHAKE=-3 · NOT_CONNECTED=-4 · SEND=-5 · RECV=-6 · BIND=-7` |
| 渲染 `RENDER_ERR_*` | `OK = 0` | — | `TARGET=-1 · ARG=-2 · UNSUPPORTED=-3`（在册未实现要**显式**报，不静默） |
| 动词 `AGENT_ERR_*` | `OK = 0` | — | `ARG=-1 · FORMAT=-2 · PARSE=-3 · TARGET=-4 · NOPIPE=-5 · SEND=-6` |

负向码的通用语义（新模块必须沿用）：

```
-1 第一入口阶段失败        -2 第二入口阶段失败 / 参数无效
-3 解析·握手类失败         -4 前置状态不满足
-5 写出失败                -6 读回失败 / 未打开未解析
-7 绑定非法（注册表拒绝）
```

规则：
1. **禁止用 0 兼报「跳过」**——跳过用正数 `*_ERR_SKIP`，否则与成功混淆。
2. **未注册即失败**：注册表查找未命中要返回专属负码并让调用方决定，不许悄悄走兜底分支。
3. 码一律 `const` 命名导出（`NET_ERR_RECV` 而不是 `-6`），窄用途常量按风格加类型（见 §6）。

---

## 六、代码风格规范

> 本节五条核心惯用法已收口为语言规范条款：`bootcompiler/lang_spec.md` §19「惯用法库」（精简版 §18），冲突以规范为准。

### 6.1 文件头（每个 .bs 必带，AI 友好注释）

```bs
# ================================================================
# @title: DocPipe — 统一文档处理管道
# @layer: L5-pipe
# @category: document
# @description: 一句话说清职责与机制（写给检索者，不写给编译器）
# @related: core.bs, L2-structure/hub_ir.bs, …（直接依赖逐个列全）
# @ai_keywords: hub, docpipe, 文档管道, 注册表
# @usage: d = doc_pipe_create("json", opts) 后 open/parse/export，最后 close
# @complexity: medium
# ================================================================
```

### 6.2 布局：显式偏移，同址入 union

```bs
# 好：每个字段显式 @ 偏移；共用地址的字段包进 union（规范 §7.6）
view IrNode:
    kind:  U8  @ 32
    gen:   U32 @ 36
    union @ 40:
        as_int:   I64
        as_text:  Ptr
    len:   U32 @ 48

# 坏：让编译器排布局、或两个不同类型同址不声明 union —— 跨模块即漂移
```

视图带 `header: HubHeader @ 0` 的即为 Hub 对象，类型段位取 `core.bs` 注册常量；
无头视图（如 `IrEdit`、载体视图）不是 Hub 数据，不参与引用计数。

### 6.3 控制流：只有 when / loop

```bs
# 好
when state == DOC_PIPE_NEW:
    return DOC_ERR_NOT_OPENED
loop:
    when i >= n:
        break
    i = i + 1

# 坏：语言没有 if / while / for，写了就是 E 诊断
```

### 6.4 回调：只住视图的 typed fn 字段（E1046）

语言内**不存在 Ptr → fn 转换**，回调一律经载体视图携带：

```bs
# 好：字段类型即签名；判空后直调；注册表行用全字段 brace-init
view DocFormatOps:
    decode: fn(Ptr, I32) -> Ptr @ 8
...
when p.decode_fn != 0:
    let model: Ptr = p.decode_fn(src, n)

# 坏：遗留形态 `let cb: Ptr32 = fn_ptr as Ptr32`（全库已清零，禁止回流）
```

视图整体作为值传递时按 `*(x as *View)` 解引用拷贝后使用；同址字段不能
`*(x as *View).field` 直接取，须先拷贝为局部值。

### 6.5 注册表惯用法（新增格式/协议/目标的标准动作）

```
let G_XXX_OPS: Ptr = 0            # 单例表
fn xxx_ops_load()                 # 一次性构建：ptr_calloc(行数, ROW_SIZE) + 逐行全字段 brace-init
fn xxx_find_ops(key: Ptr) -> Ptr  # 唯一查找点：命中=行指针，未命中=0（调用方出专属错误码）
```

### 6.6 出参：堆 out 单元

函数要「返回一段文本/一个结构」时，签名取 `out: Ptr`（8 字节堆单元），
把结果指针写进该单元（`*(out as *Ptr) = s.data`）；调用方 `ptr_calloc(1, 8)` 接。
不用栈地址出参、不借用函数内存在返回后继续有效。

### 6.7 常量：窄类型注册

只与 `U8/U16` 字段比较的常量按类型声明，比较处免 `as`：

```bs
const DOC_PIPE_NEW: U8 = 0        # 好：与 state: U8 字段比较免转型
const NET_ERR_OK = 0              # 参与 I32 返回值的错误码保持默认 I32
```

### 6.8 注释与命名

- 注释写「为什么/契约/算法要点」，不复述代码；每个模块头部有编号章节线（`# 一、……`）。
- 函数前缀 = 模块家族：`hub_*`（L1–L4 基础/领域）、`doc_pipe_*` / `net_conn_*` / `render_pipe_*`（L5）、
  `agent_*`（L6）；内部辅助前缀同族 + 不导出约定（`__ir_at` 双下划线 = 模块内私有）。
- 字符串比较用 `hub_str_eq`；切片操作用 `slice_*`，不手写 memcpy 循环。

---

## 七、测试与门禁

- **门禁用例**：`tests/cases/<name>.bs` + `tests/expected/<name>.out`（stdout 逐字节相等）才算入 `run.sh`；
  当前基线 **PASS=45**。全离线不出网；`agent_loop_min` 例外地**真起子进程编译**（`bin/bscc`，
  无网络），期望文件只落判定码、不落诊断正文，故编译器改版不牵连本例。§4.2 的全流程走查即门禁 `doc_full_flow.bs`：
  含磁盘读入/落盘、IR 查询编辑与日志计数、持久化回读、以及逐码对号的异常路径。
- **诊断质量**：`tests/errors.sh` 10/10——报错必须给出改法，不许裸 `type mismatch`。
- **全库扫描**：`tests/scan.sh` 基线 `files=130 clean=128 total_errors=48`（残留为 ssh 幻影，不允许增长）。扫描目录含 `L6-app`（旧名 `agent` 不存在，L6 一度脱扫）。
- **LLM 传输联机**：`tests/agent_http_roundtrip.sh`（127.0.0.1 mock，不进 `run.sh`——门禁必须断网可重放）：读环、tool_calls 回填、非 2xx、端口未监听四条路径。
- **词法交叉**：`tests/lexer_cross.sh` 以 `bscc --emit-tokens` 为基准，与自举词法器
  `L4-domain/compiler/lexer.bs` 对 10 个代表文件逐字节比对 token 流与退出码（含 sizeof 文本预展开与词法错误前缀契约）。
- **语法交叉**：`tests/parser_cross.sh` 以 `bscc --emit-ast` 为基准，与自举语法器
  `L4-domain/compiler/parser.bs` 对 11 个代表文件逐字节比对 AST 导出树与退出码（含错误树一致契约与 `parse_edge.bs` 语法夹具）。
- **语义交叉**：`tests/sema_cross.sh` 以 `bscc --check --quiet` 为基准，与自举语义器
  `L4-domain/compiler/sema.bs`（含 import 合并 / 五遍重排 / E0001..E1024 全族诊断）
  对全仓 .bs（排除 bootcompiler 与 tests/fixtures 语法恢复夹具）逐字节比对 stderr/stdout 与退出码。
- 每阶段改动的模块必须 `bin/bshost --check` 全绿（`bscc --check --quiet` 为差分基准，两者 stderr 逐字节一致）；
  L5/L6 不在 scan 目录范围内，逐文件手动 `--check`。
- **主力编译器 = bshost**：`bin/bscc` 只作引导种子与交叉基准，交付二进制（bshost / bslsp）一律由
  `bin/bshost` 构建；`tests/bshost_only_rebuild.sh` 证明不调 bscc 也能逐字节重建全部产物。
  边界如实声明：`bootcompiler/compiler.c` + `bscc_runtime.h` + 内部 libtcc 是 C 运行时/种子层，
  任何 .bs 编译器都不产出它（与 GCC/clang/GHC 依赖 C 运行时同构）。
- **失败路径差分**：`tests/bshost_failmodes.sh`——源文件/导入项取"不存在、目录、设备文件"
  三类坏输入时，bshost 的诊断与退出码必须与 bscc 逐字节一致，且宿主不被单个坏文件打死
  （曾：`import "tests"` → `ftell` 目录返回 `LONG_MAX` → arena OOM `abort()`）；
  阶段失败（libtcc/产物缺失）必须打印具名原因，不许冒充"编译错误 (0)"。
- **codegen 不变式**：同一 AST 只能过一次 `cg_emit`——`cg_fold_expr` 就地改写节点 kind，
  折叠值只存在会被 `cg_init` 释放的 `CG_LV/CG_LXS` 侧表里，第二次出 C 时所有常量读到 0
  （程序照跑、结果照错）。换产物变体（exe C ↔ JIT 镜像）必须回 `check` 重编译，
  由 `compile_pipe_to` 按 `G_CP_GEN_JIT/G_CP_WANT_JIT` 守卫。
- 后一阶段发现前一阶段的缺陷：**回到那一层修复**，不许在下游打补丁。

---

## 八、扩展指引（往三张表里加东西）

| 想做的事 | 动作 |
|----------|------|
| 新文档格式 | L4 写 `xxx_decode/xxx_encode`（IR 原生），`doc_ops_load` 表加一行，`model_type` 填 `HUB_IR_MODEL`（详见 §8.1） |
| 新渲染目标 | 实现 `fn(arena, 根句柄, out) -> I32`，`render_ops_load` 表加一行 |
| 新网络协议 | 实现所需阶段函数（签名与 `NetProtocolOps` 槽位一致），`net_ops_load`/`net_proto_register` 加行；不支持的阶段留 0 = 跳过 |
| 新 Agent 动词 | 组合三支柱入口，动词层只做守卫 + 错误码映射（见 `agent_verbs.bs`） |

全部改动**不需要新语法**：显式偏移视图、typed fn 字段、`when/loop`、brace-init 全字段要求，
就是这套体系唯一的语言地基。

### 8.1 doc 管线新增格式：介入点与接口契约

**唯一的介入点是注册表加一行——所有阶段代码零改动。** 分派链是：

```
调用方("新格式名")
   └─ doc_pipe_open/parse/export/close          ← 永不修改（统一入口）
        └─ doc_find_ops(format)                 ← 唯一查找点（永不修改）
             └─ DocFormatOps 表                 ★ 唯一改动处（doc_ops_load 加一行）
                  ├─ decode(src, n)  → HubIrModel   ← 你要实现的 L4 编解码器
                  └─ encode(model)   → 目标文本      ←（放 L4-domain/codec/document/）
```

#### 接口：DocFormatOps 五槽契约（L5-pipe/doc_pipe.bs）

| 槽位 | 签名 | 契约 |
|------|------|------|
| `format` | `Ptr` | 判别键（格式名，全表唯一） |
| `decode` | `fn(Ptr, I32) -> Ptr` | 源文本 → **`ir_model_create(arena)` 信封**；解析失败返回 `0` → parse 自动出 `DOC_ERR_PARSE(-3)`，你不需要碰错误码 |
| `encode` | `fn(Ptr) -> HubSlice` | 信封 → 字节切片。**入口两连自检**：`header.type == HUB_IR_MODEL`、根 kind 形状；不符返回**空切片**（退化不崩溃）→ export 自动出 `DOC_ERR_EXPORT(-5)` |
| `free_model` | `fn(Ptr) -> Void` | IR 原生格式一律复用现成的 `doc_free_ir`，不写新的 |
| `model_type` | `U16` | 一律 `HUB_IR_MODEL`（parse 用它做信封 tag 自校验） |

#### 三步落地

**第 1 步：L4 编解码器**（`L4-domain/codec/document/<fmt>.bs`，import 用规范根路径，见阶段 5 教训）：

```bs
import "core.bs"
import "L2-structure/hub_ir.bs"

# 解码：逐段建树，MAP 根 + PAIR 子（键值族格式的通用形状）
fn jsonl_decode(src: Ptr, n: I32) -> Ptr:
    let a: Ptr = ir_arena_create(32)
    let root: U64 = ir_map(a)
    ir_set_root(a, root)
    loop:
        # …按行切分；每行 json_decode 片段或手工建 TEXT/INT 值…
        let val: U64 = ir_text(a, v)
        ir_append_child(a, root, ir_pair(a, k, val))
    return ir_model_create(a)          # 失败路径 return 0 as Ptr

# 编码：两连自检后按子链序输出
fn jsonl_encode(model: Ptr) -> HubSlice:
    let out: HubSlice = slice_create(1, 128)
    when model == 0 || *(model as *U16) != HUB_IR_MODEL:
        return out                     # 退化：空切片
    let a: Ptr = ir_model_arena(model)
    let root: U64 = ir_model_root(model)
    when ir_kind(a, root) != IR_KIND_MAP:
        return out
    # …遍历 PAIR 子链写一行 "k=v\n"…
    return out
```

**第 2 步：表加一行**（`L5-pipe/doc_pipe.bs` 的 `doc_ops_load`）：

```bs
*(r as *DocFormatOps) = DocFormatOps { format: "jsonl" as Ptr, decode: jsonl_decode, encode: jsonl_encode, free_model: doc_free_ir, model_type: HUB_IR_MODEL }
```

同时 `DOC_FORMAT_COUNT: 9 → 10` 并补 `import`。**注意：COUNT 常量与实写行数靠人工同步**（加行忘改计数 = 表越界写）——这正是已立项的「静态表字面量 + countof」要消灭的点（见 `~/.qoder-cn/plans/static-table-literal.md`），立项落地前这是新增格式唯一要小心的手工步骤。

**第 3 步：门禁固化**——照 `doc_convert_matrix.bs` 加断言：本格式 parse→export **往返逐字节恒等**、与既有格式经 IR 中转到发（`json→jsonl→json` 幂等）、`doc_full_flow` 风格错误路径自动成立（未注册即 -3/-5，无需新码）。

#### 你不需要做的事（三支柱架构免费送的）

- ❌ 不改 `doc_pipe_open/validate/parse/export/close/convert` 任何一行——查表分派自动覆盖；
- ❌ 不写错误处理分支——未注册/失败信封经统一错误码显式上抛；
- ❌ 不写任何"格式对"适配器——与全部在册格式的互转 = decode 进树 + encode 出树，N+M 而非 N×M；
- ❌ L6 四动词零改动——`agent_read(a, src, "jsonl")` 的 format 串直接查表生效。

#### 根 kind 约定（决定新格式能跨族到达哪些目标）

| 数据形状 | 根 kind | 可直达 |
|----------|---------|--------|
| 键值配置族 | `MAP` | json/yaml/toml/ini/xml 互转 |
| 文稿块族 | `DOC`（块语义看 tag） | markdown/html 渲染与互转 |
| 表格族 | `SEQ`-of-`MAP` 或 `MAP{columns,rows}` | csv/table_md 双向 |

形状不符时对方编码器退化成空切片而非崩溃——填对根 kind，跨族矩阵自动接通。

> 附注：`codec_registry.bs`（`Codec` 视图 + `fmt_codec()` 工厂）是预留的**按名发现层**，
> 供 agent 侧探测编解码能力用；doc 管线的运行时分派**不经过**它，只认 `DocFormatOps` 表。
> `codec/data/` 六支（bson/cbor/msgpack/protobuf/avro/parquet）已同守信封契约（根 = MAP，二进制 = RAW，
> 门禁 `data_ir_roundtrip`）；base64（字节转换工具）与 png（媒体像素不进树）为**裁决豁免**，理由见 hub.md 6.1。

---

## 九、文档地图

| 想了解 | 去读 |
|--------|------|
| 体系总纲（六层、类型段位、各层职责） | [`hub.md`](hub.md) |
| 语言规范 + 惯用法库 | `bootcompiler/lang_spec.md`（干净版 `lang_spec.clean.md`） |
| 管道层用法（三支柱） | [`L5-pipe/README.md`](L5-pipe/README.md) |
| 统一内部表示 | `L2-structure/hub_ir.bs` 文件头 + `tests/cases/hub_ir_flow.bs` |
| 六层重构计划与进度 | `~/.qoder-cn/plans/slim-wood-snipe.md`（项目内镜像 `.qoder/plans/`） |
| 已知缺陷账本 | `bug.md` |
