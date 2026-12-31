# ByteStream Hub 体系总纲

> 版本：2.0（综述性总纲）
> 更新日期：2026-12-31
> 状态：正式发布
> 语言版本：0.1.0
> 关联文档：ByteStream 语言规范、BS 运行时库、BS 编译器规范

---

## 第一章 定位与核心理念

### 1.1 Hub 是什么

Hub 是 ByteStream 的**统一内部表示**（Unified Internal Representation）。任何进入 ByteStream 生态的数据——无论是文件、网络包、消息、事件，还是 AST、字节码、Agent 工具调用——都以 Hub 形式存在。

一句话概括：**万物皆为 Hub**。

### 1.2 核心理念

1. **统一表示**：所有 Hub 本质上都是 **View + Ptr + String** 的组合。View 描述如何解释字节，Ptr 指向数据所在位置，String 提供名字与元信息。
2. **最小公分母**：Hub 只承诺最基础的能力，不预设任何业务语义。
3. **确定性**：同一份字节流，在任何平台、任何时刻，经同一 Codec 解码后得到的 Hub 结构完全一致。
4. **零拷贝**：HubSlice / HubView 以借用方式引用底层数据，解码不复制、传递不搬迁。
5. **可组合**：复杂 Hub 由简单 Hub 组合而成，组合规则确定且可递归。
6. **编解码分离**：数据的内存表示（Hub）与外部格式（Codec / Protocol）正交。Hub 不知道 Codec 的存在，Codec 可以随时替换。

### 1.3 本文档的定位

本文档是 Hub 体系的**总纲（综述性文档）**，职责是讲清楚 hub 库文件的整体架构：

- 六层体系（L1～L6）的职责划分与依赖方向；
- 各层包含哪些模块、解决什么问题；
- 类型段位的全局规划；
- 各层详细规范以引用方式给出，本文不展开实现细节。

---

## 第二章 整体架构

### 2.1 六层体系总览

``
    +----------------------------------------------------------+
    |  L6  app 应用层                                            |
    |      agent / compiler / gui                                |
    |      （智能体、编译器）                                    |
    +----------------------------------------------------------+
    |  L5  pipe 管道层（三支柱门面）                             |
    |      doc_pipe / render_pipe / net_pipe                    |
    |      （生命周期编排 + Ops 注册表分派，零格式知识）          |
    +----------------------------------------------------------+
    |  L4  domain 领域层                                        |
    |      media / document / font / network / system           |
    |      database / compression / crypto / ai-ml / gui        |
    |      codec（编解码：document / data / image / audio）      |
    +----------------------------------------------------------+
    |  L3  interaction 交互层                                    |
    |      message / event / command / rpc / log / queue        |
    |      config / pipeline / protocol / scheduler / state     |
    +----------------------------------------------------------+
    |  L2  structure 结构层                                      |
    |      slice / buffer / array / map / set / list            |
    |      stack / queue(deque) / heap / tree / table / text    |
    |      path / hub_ir（统一内部表示：一棵树 × 三支柱通货）     |
    +----------------------------------------------------------+
    |  L1  base 基础层                                           |
    |      header / meta / value / ref / handle / ptr / text    |
    +----------------------------------------------------------+

### 2.2 依赖方向（铁律）

    L6 → L5 → L4 → L3 → L2 → L1

- **只能上层 import 下层，禁止反向依赖与循环依赖**。
- 同层模块之间允许有限组合（例如 L3 的 HubRPC 复用 HubMessage），但不允许同层互相形成环。
- L1 是唯一不依赖任何其他层的层。

### 2.3 代码组织

Hub 库文件位于项目根目录，按层组织：

    /root/bshubit
    ├── core.bs                 # 核心：HubHeader / HubMeta / HubValue 等根类型
    ├── L1-base/                # 基础层
    ├── L2-structure/           # 结构层
    ├── L3-interaction/         # 交互层
    ├── L4-domain/              # 领域层
    │   ├── codec/              # 编解码子域：codec_registry + document / data / image / audio / video
    │   └── gis/                # 地理信息（GIS）：hub_geo + GeoJSON codec 接入 doc_pipe
    ├── L5-pipe/                # 管道层：doc_pipe / render_pipe / net_pipe（三支柱门面）+ compile_pipe / lsp_pipe + renderdocpipe
    ├── L6-app/                 # 应用层（README.md = 层索引：谁是主体、唯一接缝、扩展动作）
    │   ├── agent/              # 智能体：agent_tool + 工具层与围栏 + llm/ + 编排（历史设计 hub_agent/acp/agent_verbs 已移 attic/）
    │   ├── compiler/           # 编译器宿主：bs_host（bshost）/ bs_lsp（bslsp）
    │   └── gui/                # 投影壳：app / 窗口 / 无头客户端已落地（gui_app.bs / gui_window.bs / bs_client.bs）；帧循环与事件队列未单独成模块（分别在 `gui_app_run` 与 `gui_app_route`/`gui_interact` 内）
    ├── Makefile
    └── tests/                  # 测试：L1 / L2 / L3 分层测试用例

每一层目录都有一份 `README.md`（层索引），L6 另有两份**形状权威**：
`L6-app/agent/README.md` 与 `L6-app/gui/README.md`。

每个 `.bs` 文件必须带 AI 友好注释头（`@title` / `@layer` / `@category` / `@description` / `@related` / `@ai_keywords` / `@usage` / `@complexity` / `@score`），说明本文件的层级、职责、依赖关系与质量评分。`@score` 的四维 rubric 与信任档见 [`docs/module_score.md`](docs/module_score.md)；未评分的模块按 C 处理。

### 2.4 视图读写与裸对象（Ptr-only）约定

视图（view）是**偏移布局**，同一份布局既挂在栈上的视图变量上，也挂在堆对象上。三条实测事实：

- `let v: SomeView = p as SomeView`（p 为 `Ptr`）是**整块取值拷贝**，改 `v` 改的是栈上的影子；
- 要写进对象必须走**表达式转换**：`(p as SomeView).field = value`，赋值落在 `p` 指向的内存；
- 视图字段可嵌另一个视图（`HubLayer.img: HubImage @ 32`），整体拷贝时嵌套布局随之复制，故「取内嵌图像」返回的视图与原对象共用同一块像素区——画谁都是画本体。

据此对象分两类面世：**带视图的**（HubImage / HubSlice / HubCtx，字段名即接口）与**只以 Ptr 面世的裸对象**（图层、句柄、节点：所有权在外部表里，不随拷贝漂移）。后者若需按名取字段，走 `L1-base/hub_slot.bs` 的 `hub_slot_read_*/write_*`；偏移常量（`HL_*` 等）由**公布该对象的模块**定义，并与自家 view 逐字段对齐——常量与布局同模块，检查一处即可。

---

## 第三章 L1 基础层（base）

**目录**：`L1-base/`

L1 提供整个 Hub 体系的原子构件，是唯一不依赖其他层的层。

| 模块 | 文件 | 职责 |
|------|------|------|
| HubHeader | `hub_header.bs` | 所有 Hub 的公共头部，标识类型段位与布局版本 |
| HubMeta | `hub_meta.bs` | 名字、标签、来源等元信息 |
| HubValue | `hub_value.bs` | 基础值类型：整数、浮点、布尔、字符串等 |
| HubRef | `hub_ref.bs` | 引用与引用计数（hub_ref / hub_unref） |
| HubHandle | `hub_handle.bs` | 跨层安全持有的不透明句柄 |
| HubPtr | `hub_ptr.bs` | 指向数据的指针原语（配合零拷贝 View） |
| HubText | `hub_text.bs` | 文本原语（UTF-8 视图与编码处理） |
| HubSlot | `hub_slot.bs` | 裸对象（只以 `Ptr` 面世）按公布偏移读写具名字段（§2.4） |
| HubFn | `hub_fn.bs` | 回调载体视图族（HubCmpFn/HubEqFn/HubEachFn…，§6.6.1 fn 字段的无表头打包） |
| HubCell | `hub_cell.bs` | 规范 §19.3「堆 out 单元」模式的薄封装：跨帧安全回传一个 I32/I64/Ptr |
| HubCrc32 | `hub_crc32.bs` | 标准 CRC-32 一份实现，gzip 与 ZIP 两个容器共用（不再各自抄表） |
| HubLz4 | `hub_lz4.bs` | LZ4 块格式双向（`hub_lz4_block_encode/decode`）+ `hub_xxh32`；帧容器在 L4 `hub_lz4_frame.bs` |
| HubInflate | `hub_deflate.bs` | DEFLATE **全集解压**：stored / 固定 Huffman / 动态 Huffman 三档全收 + zlib 容器入口 + `hub_adler32` |
| HubDeflateEnc | `hub_deflate_enc.bs` | DEFLATE **编码侧**：LZ77 贪心匹配 + fixed / dynamic / stored **三档各真发一遍取最小**（`hub_deflate_best`）+ zlib 容器 `hub_zlib_encode` |

★上表 2026-10-31 补了后五只：`hub_cell` / `hub_crc32` / `hub_lz4` / `hub_deflate` / `hub_deflate_enc`。
本表的「模块清单」曾经停在 9 只而 `ls L1-base/*.bs` 已是 14 只 —— 与 `L1-base/README.md` 同一格账（bug.md §118）。

**内存约定**：L1 不做自动回收，引用计数由 HubRef 提供；每个 Hub 必须提供 `xxx_free`。

**类型段位**：1 ～ 5。★一处例外：`HUB_TEXT = 14` 住在 L2 段（10 ～ 25）里，而它的实现 `hub_text.bs` 属 L1 ——
`core.bs:40` 与 `L1-base/hub_text.bs` 分家，读段位表时别按「14 一定是 L2」推。

**详细规范**：各模块以 `L1-base/` 目录内文件及文件头注释为准。

---

## 第四章 L2 结构层（structure）

**目录**：`L2-structure/`

L2 在 L1 之上提供通用数据结构，是所有复合 Hub 的骨架。核心思想：**结构 = View + 容器原语**。

| 模块 | 文件 | 职责 |
|------|------|------|
| HubSlice | `hub_slice.bs` | 连续字节的零拷贝视图，解码的基础形态 |
| HubBuffer | `hub_buffer.bs` | 可增长字节缓冲区，手动 alloc / free |
| HubArray | `hub_array.bs` | 定长/动态数组 |
| HubList | `hub_list.bs` | 双向链表 |
| HubDeque | `hub_deque.bs` | 双端队列 |
| HubStack | `hub_stack.bs` | 栈 |
| HubHeap | `hub_heap.bs` | 堆（优先队列） |
| HubMap | `hub_map.bs` | 键值映射（键是字符串：哈希与比较都要解引用键，整数不可当键传） |
| HubIntMap | `hub_intmap.bs` | 整数键映射（I32 键 / I64 载荷，开放寻址 + 墓碑；码点→字形一类整数索引专用） |
| HubSet | `hub_set.bs` | 集合 |
| HubTree | `hub_tree.bs` | 树形结构 |
| HubTable | `hub_table.bs` | 二维表（行列结构） |
| HubPath | `hub_path.bs` | 路径（层级键 / 资源定位） |
| HubFmt | `hub_fmt.bs` | 数字/文本格式化（**双遍式**：先测量后写入）；语言内无 variadic printf，编译前端与诊断输出的底座 |
| HubIrArena | `hub_ir.bs` | 统一内部表示：IR 节点 arena、稳定句柄、编辑日志、规范化序列化 |

**类型段位**：10 ～ 21（结构容器）；25 = HUB_INTMAP（整数键映射，`hub_intmap.bs`）；26 ～ 49 为统一内部表示 IR 节点代数预留段（`hub_ir.bs`：HUB_IR_NODE=22、HUB_IR_ARENA=23、HUB_IR_MODEL=24）。结构容器已排满 10～21，故整数键映射另起 25 一档，IR 下界相应推到 26。

**详细规范**：各模块以 `L2-structure/` 目录内文件及文件头注释为准。
---

## 第五章 L3 交互层（interaction）

**目录**：`L3-interaction/`

L3 把结构层数据组织为可通信、可调度的交互语义单元。

| 模块 | 文件 | 职责 |
|------|------|------|
| HubMessage | `hub_message.bs` | 消息：LSP 等外部消息统一映射的目标形态 |
| HubEvent | `hub_event.bs` | 事件与订阅分发 |
| HubCommand | `hub_command.bs` | 命令（请求-响应语义） |
| HubRPC | `hub_rpc.bs` | 远程过程调用（基于 HubMessage 组合） |
| HubLog | `hub_log.bs` | 结构化日志 |
| HubQueue | `hub_queue.bs` | 消息队列 |
| HubConfig | `hub_config.bs` | 配置（HubKV 语义的运行时配置） |
| HubPipeline | `hub_pipeline.bs` | 处理管道 |
| HubScheduler | `hub_scheduler.bs` | 调度器 |
| HubStateMachine | `hub_statemachine.bs` | 状态机 |
| HubProtocol（已归档） | `attic/L3-interaction/hub_protocol.bs` | 2026-12-29 归档；协议帧语义的抽象接口（供 L5 协议适配实现） |

**类型段位**：50 ～ 61（61 = `HUB_TIMER`，`core.bs:69`，实现并在册于 `L3-interaction/hub_scheduler.bs`）。

**详细规范**：各模块以 `L3-interaction/` 目录内文件及文件头注释为准。

---

## 第六章 L4 领域层（domain）

**目录**：`L4-domain/`

L4 按领域组织专用的 Hub 类型与操作。每个领域子目录内含该领域的 Hub 定义与编解码辅助。

> 2026-12-25 新增 `L4-domain/system/hub_linebuf.bs`：子进程「半行缓冲」的唯一实现（`linebuf_new/append/pop/free`）。子代理（`subagent.bs`）与 MCP 客户端（`mcp/client.bs`）此前各写一份，边界各错各的；现都改为调用它。策略（超时、按 id 匹配、反向审批）仍留在两个调用方 —— 两者的策略本就不同。

| 领域 | 目录 | 类型段位 |
|------|------|----------|
| 媒体 | `media/` | 100 ～ 131（**2026-10-12 起真能力已接生产路径**：L5 `render_pipe` 的 media 目标接上 `hub_render`，IR(SVG)→`svg_render_ir`→**P3 ASCII PPM 文本**，见 T-REN-01） |
| 文档 | `document/` | 200 ～ 230 |
| 字体 | `font/` | 300 ～ 304 |
| 网络 | `network/` | 400 ～ 420 |
| 系统 | `system/` | 500 ～ 520 |
| 数据库 | `database/` | 600 |
| 压缩 | `compression/` | 700 |
| 加密 | `crypto/` | 800 |
| AI / ML | `ai-ml/` | 900 |
| GUI（领域能力） | `L4-domain/gui/`（**已落地 13 个模块**，2026-12-14 实测：widget / frame / surface / text / layout / theme / icon / fontset / backend / interact / svg / doc_view / view3d） | 1000 ～ 1020（1000 `HUB_WIDGET` 起，二十一件控件闭集已登记并逐件自绘；1006 `HUB_GUI_BACKEND` 已落地 Win32 / X11 / headless 三行，X11 真窗口见 bug.md §427） |
| 编解码 | `codec/` | —（注册表复用 HUB_HEADER，无独立段位） |
| 可执行容器 | `binary/`（`hub_binary` / `hub_elf` / `hub_pe` / `hub_macho` / `hub_binfmt`；ELF32/64 × 双端序 + PE32/64 + Mach-O 32/64 位、`MH_CIGAM` 大端、FAT 与 `LC_MAIN` 入口点解析，门禁 `binary_formats` 十三份接受档 + 二十五份拒解档，外部裁判 binutils + macholib，bug.md §287/§288/§308/§309/§315/§316） | 1400 ～ 1408 |
| 地理信息（GIS） | `gis/`（`hub_geo.bs`：WGS84 点/包围盒/折线、球面距离/方位角/目的地、球面多边形面积、点在多边形内、Web Mercator 与 XYZ 瓦片、GCJ-02/BD-09 互转；`hub_route.bs`：点图 + Dijkstra 最短路；GeoJSON 经 `codec/document/geojson.bs` 接 `doc_pipe`，消费者是 doc_pipe、agent 的 `doc` 工具与 `gismcp`） | 1500 ～ 1503 |
| 编译器前端（自举） | `compiler/`（自带 `README.md`） | —（复用编译期段位 1100 ～ 1130，见第八章；那些类型由 L6 宿主消费） |

**内存约定**：L4 复合 Hub 的释放为递归释放（逐字段调用下层 `xxx_free`）。

**详细规范**：各领域以 `L4-domain/<domain>/` 目录内文件及文件头注释为准。

### 6.1 codec —— 编解码子域（裁决落点）

**目录**：`L4-domain/codec/`（`document/` `data/` `image/` `audio/` `video/` + `codec_registry.bs`）

**裁决**：编解码落 L4 领域层，不落 L6。三条理由：

1. **依赖铁律**：L5 管道必须 import 格式函数（doc_pipe 的 decode/encode 槽位直连编解码器）。编解码若在 L6，则 L5→L6 反向依赖不可避免，违反 `L6 → L5 → L4`。
2. **渲染≡编码逐字节恒等契约**：render_pipe 的 markdown/html 渲染与 codec 编码器必须共用同一实现，二者只能同层或编码器更靠下。
3. **薄门面原则**：L5 只保留生命周期编排与 Ops 注册表分派、零格式知识；格式知识全部收敛在 L4 领域层。

按载荷形态的分类保持不变：

- `document/`：**33 支 `.bs` 文件**（2026-12-30 实测 `ls L4-domain/codec/document/*.bs | wc -l` = 33；2026-12-18 为 32 支，2026-12-14 为 28 支，2026-11-02 为 12 支），覆盖 json / csv / ini / toml / yaml / xml / html / markdown / table_md / svg / dxf / latex / rst 以及其后接入的 PDF / Office / ODF / EPUB / RTF / roff / RSS-Atom / iCalendar-vCard / Mermaid / GeoJSON 等（权威注册表是 `doc_pipe.bs:G_DOC_OPS`，2026-12-30 共 58 支），全部 **IR 原生**——decode 统一返回 HubIrModel 信封（`HUB_IR_MODEL=24`），encode 自校验信封；由 L5 doc_pipe 的 `DocFormatOps` 注册表绑定分派。**两处能力边界如实标在文件头注释里，各有门禁钉住**：`xml` 支（`xml.bs`）解 CDATA 按字面、`xmlns` 按作用域解析进 `#ns`、DOCTYPE **明拒**；但编码侧**不重现 `xmlns` 声明**（声明吃进作用域栈、IR 里无落点），故**含命名空间的文档往返不是逐字节一致** —— 往返不对称逐条断言在 `tests/cases/xml_ns.bs`，不靠注释声称。`csv` 支的 `csv_decode_opts`/`csv_encode_opts` 把分隔符/引号/转义三件做成可选方言，原 `csv_decode`/`csv_encode` 退化成默认方言的包装。`latex` 支与 `rst` 支是 T-DOC-06 新增（此前不存在）：`\section` 系列 → HEADING、`itemize`/`enumerate` → LIST（有序/无序落 level 位）、`::` + 缩进段 → CODE；行内标记 2026-12-18 起收一层进 run（`\textbf` / `**strong**` / `*em*` / ``` ``lit`` ``` 等），其余仍在块文本里原样保留。
  **2026-10-11 补 csv 方言**（T-DOC-05）：分隔符 / 引号 / 转义三件可配 + 表头语义开关，走 `csv_decode_opts(opt, data, n)` / `csv_encode_opts(opt, hub)`；原 `csv_decode`/`csv_encode` 退化成**默认方言（RFC 4180）的包装**，不是另一条实现。引号字段内嵌换行按字面收（RFC 4180 §2.6）。门禁 `tests/cases/csv_dialect.bs` 75 判线，**13 条反向注入精确红 13/13**（注入脚本 `tests/tools/inject_csv.py` 把「未变红 / 超时 / 模式未命中」分开计数 —— 「挂死」与「判据红」不是同一读数）。顺带修两个门禁逼出来的真 bug：空 `columns` 多写一行（往返行数 +1）、行不保证前进导致解码器可挂死（bug.md §133）。
- `data/`：**16 支 `.bs` 文件**（2026-12-14 实测；2026-11-02 为 10 支），含 bson / cbor / msgpack / protobuf / proto_schema / avro / parquet / arrow_stream / arrow_encode / arrow_encode2 / gltf / hub_feather2 / hub_orc / mesh_formats / base64 / table_csv；其中原列的八支（bson / cbor / msgpack / protobuf / proto_schema / avro / parquet / arrow_stream）全部 **IR 原生**——decode 统一返回 HubIrModel 信封（根 = MAP；二进制载荷 = RAW），encode 自校验信封，与 `document/` 同一契约（门禁 `tests/cases/data_ir_roundtrip.bs`）。**裁决豁免**：base64 是字节转换工具（transport transform，ssh/ws/smtp 直调，不是格式↔Hub 编解码器）；png 是图像域编解码（像素不进树，载荷不是树的载体）——两支均不落信封契约，理由记于此。
- `image/`、`audio/`：媒体载荷编解码（同上豁免理据：媒体像素/采样不进树）。
- `codec_registry.bs`：发现层（`Codec` 视图 + `codec_create()`/`codec_find()`）；各 codec 的 `<fmt>_codec()` 经 `codec_create()` 登记，文档管线的运行时分派只走 `DocFormatOps`，不经此注册表。
- **新增格式挂哪张表（唯一判定，2026-12-29）**：
  - 文档/数据格式要能被 `doc_pipe` 读写 ⇒ 挂 **L5 `DocFormatOps`**（`decode/encode/free_model/model_type` 四槽）。**只登记 `codec_registry` 而不挂 `DocFormatOps`，`doc_pipe` 看不到它。**
  - `codec_registry` 只服务 `codec_find()` 发现与 `table_csv`/`base64` 这类**非 IR 信封**的直转；它不是文档管线的分派点。
  - 命名：`<fmt>.bs` + `<fmt>_codec()` 为统一形态；`arrow_encode2` 的 `2` 是「多列通用二期」、`hub_feather2` 的 `V2` 是 Feather 格式版本，**都不是「被淘汰的第一版」**（文件头 `@related` 已写明）；新代码不要用 `2` 后缀表达「新版」。

Codec 只管载荷，不管帧（帧由协议/管道层负责），二者正交。

---

## 第七章 L6 应用层（app，原 L5 顺延）

**目录**：`L6-app/`

L6 是整个 Hub 体系的**最上层**，面向应用与扩展生态。凡是不属于数据表示本身、而是服务于『数据如何被处理、转换与驱动』的模块，全部归入 L6。当前包含三个子系统：**agent（智能体，已落地）、compiler（编译器宿主，已落地）、gui（投影壳：帧解码→盒求解→二十一件自绘→像素、真窗口后端、滚动与脏矩形均已落地；独立的事件队列 / 帧循环模块仍待落地）**；编解码器经架构裁决落位 L4 领域层子域（见 6.1）。

### 7.1 codec —— 裁决与迁移记录

编解码不是应用层子系统。本轮架构裁决：codec 整体迁至 **`L4-domain/codec/`** 子域——依赖铁律（L5 管道 import 编解码器，放 L6 即反向依赖）、渲染≡编码逐字节恒等契约、薄门面原则三条理由，以及各分支现状与裁决豁免（base64 / png），均见 **6.1**。本节保留原编号以免破坏交叉引用，无正文内容。

### 7.2 compiler —— 编译器子系统

**目录**：`L6-app/compiler/`（**宿主已落地**：`bs_host.bs` → `bin/bshost`、`bs_lsp.bs` → `bin/bslsp`）

已落地的是**宿主**两枚：四阶段（check / c / exe / jit）经 L5 `compile_pipe` 注册表分派，长驻 `--serve` 与 LSP 循环经 L5 `lsp_pipe`，配置一律取与可执行文件同目录的 JSON。规划中的是**编译器即库**那一半（对应总纲 v1.0 的工具链章节，后续实现迁移至此）：

- **编译器即库**：HubAST → HubIR → HubBytecode 三段表示；CompilerPass 以挂载方式接入，phase = PARSE / LOWER / CODEGEN。
- **LSP**：LSP 消息统一映射为 HubMessage，诊断使用 HubDiagnostic。
- 相关类型段位：HUB_AST / HUB_IR / HUB_BYTECODE / HUB_DIAGNOSTIC（1100 ～ 1130）。注意：此处 HUB_IR 是**编译期**中间表示；运行时节树（三支柱共享的统一内部表示）是 L2 的 HUB_IR_NODE/HUB_IR_ARENA（22 ～ 49 段），二者不同名不同物。

### 7.3 agent —— 智能体子系统

**目录**：`L6-app/agent/`

- `agent_tool.bs`：AgentTool，工具的 Hub 化封装（类型段位 1200 ～ 1220：HUB_AGENT / HUB_TOOL / HUB_ACP）；`call_fn` 同为类型化 fn 字段。
- `hub_agent.bs` + `acp_wire.bs` + `acp_peer.bs` + `acp_agent.bs`：**产线 ACP 的四层**（2026-12-25/26 接线）。`hub_agent.bs` 是 Agent 注册表与生命周期（`on_start`/`on_message`/`on_stop` 为类型化 `fn` 字段）；`acp_wire.bs` 是线格式（一行一帧 `{"t","c","a","b"}`）；`acp_peer.bs` 是跨进程对端（`subproc` + `hub_linebuf`，于是 ACP 能过 stdio/pipe/TCP/WS）；`acp_agent.bs` 是宿主适配器。门禁 `acp_peer`（与 mock 对端跑完 CONNECT→ACK、REQUEST→EVENT+RESPONSE）。`acp.bs` 只提供常量/类型（`ACP_*`、`HubACPData`），其行为层（`acp_connect`/`acp_request`/`acp_serve`）是**设计存档**，仅 `tests/cases/acp_bus.bs` 调用 —— 不要把 `acp.bs` 读成「产线 in-process 总线」。
- `agent_verbs.bs` 已移入 `attic/agent/`（2026-12-25）：它的四个动词（read/edit/render/send）已被 doc_pipe / render_pipe / net_pipe 的工具形态取代；`agent_show` 并入 `ui_page.bs`。
- `tool_ctx.bs` / `tool_path.bs` / `tool_guard.bs` / `tool_args.bs`：工具层的上下文与预算、工作区围栏、**唯一调用路径**（红线 / 审批 / 预算 / 截断都在这一条路上）、入参载体。
- `tools/registry.bs` + `tools/tool_*.bs`：19 件内置工具的挂载点（read/write/edit/bash/compile/run/api_lookup/api_detail/plan/mail_send/mail_read/notify/doc/anim/image/task/mcp/context/remember）。`compile` 是内循环的裁判——子进程跑 `bin/bscc`，`--json-errors` 的诊断原文回灌给模型。
- `msg_log.bs`：消息链；assistant 的 `tool_calls` 以 RAW 逐字节回填，多轮回填不丢函数调用序列。
- `orchestrator.bs`：外循环（请求 → `tool_guard` 执行 → 回填 → 再请求）与**收尾门**——改动类目标「写过却没编译通过」不放行，两次提醒即判负；只读类目标不受此门约束；`orch_plan_dispatch` 可自动执行 delegate/wait/approve 节点（默认关闭）。
- `mcp/client.bs` / `mcp/broker.bs`：MCP stdio 客户端与 per-host 服务器链；多服务器、逐工具 `mcp.<server>.<tool>` 注册、超时/健康/重启、有状态服务器按 session 隔离。
- `catalog.bs` / `router.bs` / `skill.bs`：动态工具目录、任务类型 → skill、`.agent/skills/*.md` 热加载。
- `subagent.bs` / `tools/tool_task.bs`：子代理 profile、能力白名单、异步 task（run/wait/collect/cancel）、工作区副本/合并。
- `verifier.bs`：任务合同验证器（artifact/code/command/媒体最小检查）。
- `README.md`：编程智能体子系统的**形状权威**——1221～1231 视图布局、工具/transport 两张注册表契约、错误码家族、`tool_guard` 红线（含禁止改 `tests/expected/**` 与 `bootcompiler/**`）、`.agent/**` 磁盘 schema、Arena/Tier-2 内存纪律、四层 API 注入与自举台阶；§十三另定 **A2UI 界面投影**（1237～1240、`agent_show` / `agent_progress` 两动词、`ui_validate_tree` 六判、事件回流），与 `L6-app/gui/README.md` 合成同一帧契约。
- `llm/llm_transport.bs`：`LlmTransportOps` 传输注册表（HUB_LLM_TRANSPORT=1231），`open` 收 `LlmEndpoint` 视图；`http`/`https`/`relay` 各占一行，**主线与 TLS 风险解耦的接缝**。回调一律返回 `Ptr` 或标量，不返回视图（§3.4）。

### 7.4 gui —— 投影壳子系统（像素侧、真窗口与输入侧已落地；事件队列/帧循环未单独成模块）

**目录**：`L6-app/gui/`（壳：app / mainwindow；⏳ 帧循环 / 事件队列待落地）+ `L4-domain/gui/`（领域能力：控件、排版、主题、图标、后端）

范式定位（`AI编程范式.md` §六）：GUI **不是应用主体，而是 agent 状态的投影**——
展示 agent 动态、接收简单交互、无状态、界面由 agent 选模板 + 填充。三行职责
（app 加载与派发 / mainwindow 建树与转发 / widget 全自绘）、单树替换模型（无路由无页面栈）、
`BackendOps` 一层 host_api、以及 **headless 后端进门禁**这条支点，全部写在
`L6-app/gui/README.md`。本文件只登记它的段位（§八）与依赖边界：
GUI 向下用 L4 media/font 既有底座与 L3 message/event/statemachine，
**不持有任何业务真相**；与 agent 的唯一接缝是 A2UI 帧契约（两份 README 各写一半，同一帧文本比对）。

### 7.5 L6 层约束

- L6 只能向下依赖 L1～L5，禁止任何 L1～L5 模块 import L6。
- L6 内部子系统之间允许显式组合（如 GUI 壳依赖 `L4-domain/media` + `L4-domain/font`、agent 依赖 L5 三支柱），但必须通过文件头 `@depends` / `@related` 声明。
- **agent 与 gui 不互相 import**：两者只共认 A2UI 帧文本，帧契约分写两份 README 且以同一帧逐字节比对为一致性判点（`L6-app/README.md` §六）。
- L6 不定义新的基础数据表示；一切数据仍是 L1～L5 的 Hub。
- GUI 的**领域能力**（控件、排版、主题、图标、后端）落 `L4-domain/gui/`，本层只放壳——排版与主题会被 IDE、录屏、单测渲染复用，放 L6 即被壳绑死。

---

## 第七章之二 三支柱与 IR（一棵树 × 三张表）

L4 编解码器、L5 三条管道与 L6 智能体共同构成体系的**三支柱**：文档管道（doc_pipe）、渲染管道（render_pipe）、网络管道（net_pipe）。三支柱之所以能互操作，是因为它们共享同一棵语法/语义树——**L2 统一内部表示 HubIrArena / HubIrModel（`L2-structure/hub_ir.bs`，类型段位 22/23/24）**。

### 树：唯一的通货

```
源文本 ──doc_pipe(json/csv/yaml/toml/ini/xml/html/markdown/table_md)──▶ HubIrModel（信封：arena + 根句柄）
                                                                          │
                    ┌─────────────────────────────────────────────────────┤
                    ▼                     ▼                               ▼
              ir_edit 原语          render_pipe                    net_pipe（载荷先经 json 编码）
           （set/append/insert，  （markdown / html / media）        （连接 / 认证 / 收发 / 关闭）
            全部记入编辑日志）      与 codec 编码器逐字节一致
```

- 编解码器一律 **IR 原生**：`decode(文本) → HubIrModel`、`encode(HubIrModel) → 文本`；模型信封以 `header.type = HUB_IR_MODEL(24)` 自判别。
- **退化规则**：编码器自检根节点种类，形状不符输出空切片而非崩溃；渲染目标按 kind 分派，未知 kind 只输出可确定内容。
- 渲染管道与编解码器等价：同一模型渲染 markdown/html 与 `markdown_encode/html_encode` 逐字节相同（门控用例 `render_pipe_flow`）。

### 表：注册表分派（规范 §6.6.6）

每支柱一张 Ops 注册表，分派收敛到**唯一查找点**；未命中返回专属错误码，不落 default 实现。新增格式/目标/协议 = 表加一行。

| 注册表 | 位置 | 键 | 槽位 |
|--------|------|----|------|
| `DocFormatOps` | doc_pipe.bs | 格式名 | decode / encode / free_model / model_type |
| `RenderTargetOps` | render_pipe.bs | 目标名 | render_node(arena, 根句柄, out) |
| `NetProtocolOps` | net_pipe.bs | 协议名 | connect / auth / handshake / send / recv / close / free_ctx / transport |

回调一律走**载体视图的 typed fn 字段**（规范 §19.2：回调只住 typed fn 字段），语言内不存在 Ptr→fn 转换；表行经全字段 brace-init 写入，查找返回 `Ptr` 行指针后整体解引用拷贝为值再调用。

### 确定性契约

- MAP 序列化按键字典序；IR 子链保序；编辑日志 append-only 可回放（`ir_edit_count / ir_edit_at`）。
- 相同输入树 + 相同注册表状态 ⇒ 相同输出字节（门控用例即以此断言）。

### IR 优先的智能体四动词（历史设计，2026-12-25 起见 `attic/agent/agent_verbs.bs`）

产线不再用这一层：`read` 走 `doc` 工具 → `doc_pipe`，`render` 走 `doc`/`image` 工具 → `render_pipe`，`send` 走 `mail_*`/`notify` 工具 → `net_pipe`，`show` 由 `ui_page.bs:agent_show` 承担。下表保留原设计供对照：

| 动词 | 走向 | 实现 |
|------|------|------|
| `agent_read(a, 源文本, 格式)` | 文档管道入 | doc_pipe parse → 模型句柄写入会话上下文 `a.context["model"]` |
| `agent_edit(模型, 句柄, 新文本)` | IR 原语 | ir_set_text（自动记编辑日志，写后读文本） |
| `agent_render(模型, 目标, out)` | 渲染管道出 | render_pipe_model_emit |
| `agent_send_model(模型, 协议, 管道)` | 网络管道出 | json_encode → net_conn_send（载荷归编解码器、传输归管道） |

Agent 不接触裸文本与裸 socket；四动词全链路离线门控见 `tests/cases/agent_four_verbs.bs`。

### 无新语法

三支柱与四动词完全建立在既有语言能力之上：视图内嵌 typed fn、显式偏移布局、`when/loop`、brace-init 全字段要求。本轮体系收敛**没有引入任何新语法**。

### 表达式不能跨行（无续行语法，写长式必须拆中间变量）

**规则**：一条表达式**必须写在一行内**。行尾**不得**以二元运算符（`+` `-` `*` `/` `&&` `||`）结束再换行继续。
BS **没有**续行语法（反斜杠、括号包裹、隐式接续都试过，都不支持）。

写长式时的正确做法是**拆中间 `let`**，例如：

```bs
# 错（bshost 报「编译错误 (N)」，且每条的**消息与位置全空**，见下）
let len: I32 = hub_ptr_read_u8(hub_ptr_add(src, sp)) as I32 +
               (hub_ptr_read_u8(hub_ptr_add(src, sp + 1)) as I32) * 256

# 对：拆成中间变量，每一步能单独命名
let lo: I32 = hub_ptr_read_u8(hub_ptr_add(src, sp)) as I32
let hi: I32 = hub_ptr_read_u8(hub_ptr_add(src, sp + 1)) as I32
let len: I32 = lo + hi * 256
```

**为什么不加续行语法**：`bscc`（C 引导器）给出 `语法错误: 意外的 token '换行'` 并附 `--> ` 源码行，
两侧一致、行为可预期；而 `bshost` 目前对同一份代码报的是**空消息 + 位置 0:0**
（bug.md §97）。也就是说**现在写了续行，得到的是一条指不出位置的诊断**。
在 `bshost` 能报出同形诊断之前，加续行语法等于把「写不出好诊断」变成「写不出诊断」——
所以先立规则（拆中间变量），修诊断另计。

**这条规则是可机检的**：`tests/no_line_continuation.sh` 扫全树 `.bs`，
去掉注释后找「行尾是二元运算符」的行。门禁红即表示有人写了续行。

**为什么值得单列一条**：2026-09-30 写 `L1-base/hub_deflate.bs` 时踩了 7 处，
定位成本远高于缺陷本身 —— 诊断不给信息，只能靠二分截断文件，
而二分过程中还误判了两次（先怪「尾部不可达 return」，再怀疑「循环内 let 重复声明」，都被推翻）。
真正解决问题的是**一条两行的最小复现**。纪律：**先写两行最小复现，再动手二分**。

---

## 第八章 类型段位总览

全局类型段位规划如下，新增类型必须落在对应段位内：

| 段位 | 归属 |
|------|------|
| 1 ～ 5 | L1 基础层 |
| 10 ～ 21 | L2 结构层 |
| 22 ～ 24 / 25 / 26 ～ 49 | L2：IR 用 22～24（HUB_IR_NODE / HUB_IR_ARENA / HUB_IR_MODEL），25 = HUB_INTMAP，26～49 仍为 IR 节点代数预留 |
| 50 ～ 61 | L3 交互层（61 = HUB_TIMER） |
| 100 ～ 131 | L4 媒体 |
| 200 ～ 230 | L4 文档 |
| 300 ～ 304 | L4 字体（HUB_FONT / HUB_TTF / HUB_GLYPH / HUB_FONT_RENDER / HUB_CACHED_GLYPH） |
| 400 ～ 420 | L4 网络 |
| 500 ～ 520 | L4 系统 |
| 600 | L4 数据库 |
| 700 | L4 压缩 |
| 800 | L4 加密 |
| 900 | L4 AI/ML |
| 1000 ～ 1020 | L4 GUI（1000 = `HUB_WIDGET`、1001 = `HUB_GUI_SURFACE`、1003 = `HUB_GUI_TEXT`、1005 = `HUB_GUI_LAYOUT`、1007 = `HUB_GUI_FONTSET`，**均已落地**：`L4-domain/gui/gui_widget.bs`、`gui_surface.bs`（可绘表面：自有像素 + 本帧现场 + 前序走树合成；**不设脏标记**）、`gui_text.bs`、`gui_layout.bs`、`gui_fontset.bs`（多字体回退链，`TEXT_ERR_FALLBACK -252` 的唯一产地）。1002 THEME/1004 ICON **已落地**（`gui_theme.bs` / `gui_icon.bs` + 素材 `resource/icons.json`）；1006 BACKEND **薄封装已落地**（`L4-domain/gui/gui_backend.bs`：9 个 `hub_x11_*` FFI 收口 + `gui_backend_pack_rgb` 的 RGBA→RGB 逐行打包，C runtime 本就是真实现；bug.md §317）。换行的行盒数组 `HubTextLine` **不占段位**——它是 `L4-domain/font/hub_text_wrap.bs` 里的普通 view，1003 留给 `gui_text` 组装出的 `GuiTextLayout`。形状见 `L6-app/gui/README.md` §二） |
| 1100 ～ 1130 | L6 编译器（HUB_AST / HUB_IR / HUB_BYTECODE / HUB_DIAGNOSTIC） |
| 1200 ～ 1240 | L6 智能体（1200/1210/1220 既有；1221～1231 编程智能体子系统，含 1231 传输注册行；1232～1235 帧层与宿主；1236 `HUB_PROMPT_CTX` 系统提示构建器；1237～1240 A2UI 投影（UI_PAGE / UI_TEMPLATE / UI_FILL / UI_STREAM，**已落地**），见 `L6-app/agent/README.md`） |
| 1300 ～ 1320 | L6 GUI 展示壳（1300 APP / 1301 WINDOW / 1302 FRAME / 1303 EVENTQ；1300 `gui_app.bs` 与 1301 `gui_window.bs` **已落地**，1302 的帧装配在 `L4-domain/gui/gui_frame.bs`，1303 事件队列**未单独成模块**（路由在 `gui_app_route` / `gui_interact`），见 `L6-app/gui/README.md` §二） |
| 1400 ～ 1408 | L4 可执行容器（1400 `HUB_BINARY` 根对象 / 1401 节 / 1402 段 / 1403 符号 / 1404 导入 / 1405 导出 / 1406 ELF 动态依赖 / 1407 PE 数据目录 / 1408 ELF note，`L4-domain/binary/hub_binary.bs` 全量落地；格式分派码 `HUB_BINFMT_*` 不占对象段位，Mach-O 一档已由 `hub_macho.bs` 解析（§308/§309），见 bug.md §288 与账本 `T-BIN-*`） |
| 1500 ～ 1503 | L4 地理信息（1500 `HUB_GEO_POINT` / 1501 `HUB_GEO_BBOX` / 1502 `HUB_GEO_PATH` / 1503 `HUB_GEO_GRAPH`，`L4-domain/gis/`） |

---

## 第九章 包管理规划

> **状态：规划，未实现（2026-12-29 标注）。** 仓库当前**没有包管理器、没有独立发布物**；
> `make dist` 只把 `bin/` + `tcc/libtcc.dll` 打成 zip，不产出下列任何 `bshub-*` 包。
> 下表是**目标形态**，不是现状；读的时候不要把它当成「已经能 `import bshub-core`」。

| 包 | 内容 |
|----|------|
| bshub-core | L1 + L2 |
| bshub-interaction | L3 |
| bshub-media / bshub-document / bshub-network / bshub-gui | L4 各领域（`bshub-gui` = `L4-domain/gui/` 的控件/排版/主题/图标/后端均已落地） |
| bscodec-image / bscodec-document / bscodec-data | L4 codec 子域 |
| bstoolchain-compiler / bstoolchain-lsp | L6 compiler 子系统 |
| bshub-agent | L6 agent 子系统 |
| bshub-gui-shell | L6 gui 投影壳（app / 窗口 / 帧循环 / 事件队列 + `BackendOps` 各平台后端），形状见 `L6-app/gui/README.md` |

---

## 九点五 裁决记录

| # | 议题 | 裁决 | 理由 |
|---|---|---|---|
| A1 | 是否把仓库训练进模型（LoRA / 超网络适配器注入 API） | **否决**，改走检索式四层注入 | 本机无 GPU；BS 零隐式转换、签名一字之差即编译失败，适配器对精确签名召回不稳；仓库日变而适配器日过期；训练无法服务代码审查。实证支持检索路线：知识库开则 1 次编译收敛、关则 2 次；4352 条签名 / 3 万+ token 的全量清单只能切块检索，不可常驻 |
| A2 | `AgentTool.call_fn` 返回值形状 | 一律 `-> Ptr`（堆 out 单元），**永不返回视图结构体** | `bug.md` §3.4【未修复】：经函数指针返回聚合类型编译失败。同约束适用于 `LlmTransportOps` 全部槽位与 `approve_fn`（后者回 `I32`） |
| A3 | 计划（任务树）校验放哪儿 | **放代码**（`tree_validate_plan`），不放提示词 | 老版规则只活在提示词里、且基准跑在扁平模式下从未执行，实测 0/5。新规则：要么真跑、要么不存在；校验失败先 re-plan 一次，仍失败则降级扁平并记 `plan_rejected`，禁止静默继续 |
| A4 | 权限审批超时行为 | **超时即拒** | 老版实际 15s 自动放行且与注释的 60s 不符，属隐式许可，服务端不可接受 |
| A5 | 智能体自改源码（自举）的放权前提 | `tool_guard` 三条红线代码化 + 快照/回滚齐备后才放权 | 红线写进提示词等于没有红线。三条：禁改 `tests/expected/**`、禁放宽入库门禁与守卫自身、禁改 `bootcompiler/**`（裁判不能被被审者改） |
| A6 | 编译器与语言是否随 agent 需求改动 | **只读**，新能力在 `.bs` 层用既有原语组合 | 例：子进程输出捕获 = `hub_system("sh -c 'ulimit … timeout … > tmp 2>&1'")` + 读文件，零 C 改动。确需后端新增 extern 时记入 `bug.md` 向底层请求单 |
| A7 | 历史兼容 | **不考虑**，形状不继承、只继承语义 | bshubit 为新仓库，视图布局 / 注册表形状 / 错误码 / 文件 schema 可随时重构；六层依赖铁律与门禁纪律仍然有效 |

---

## 第十章 总纲之外

本文为总纲，以下内容不在本文展开，以对应位置的详细规范为准：

- 各层各模块的字段定义、函数签名、错误码：见对应 `L*/` 目录内 `.bs` 文件及其注释头；
- 编解码器的逐格式映射细节：见 `L4-domain/codec/` 各子目录；
- 编译器三段表示与 Pass 挂载细节：见 `L6-app/compiler/`（宿主已落地，Pass 挂载为规划中）；
- 三个子系统谁是主体、唯一接缝与扩展动作：见 `L6-app/README.md`；
- ACP 消息逐条语义：见 `attic/agent/acp.bs`（历史设计；产线协议为 `rpc_frame.bs` 的 JSON-RPC）。
--- 二进制类型段位（1400 段）——已在 core.bs 的 1400 号段注册

| 常量 | 编号 | 对象 | 结构关联 |
|------|------|------|----------|
| HUB_BINARY | 1400 | HubBinary 根对象 | `hub_binary.bs` 全量 |
| HUB_BIN_SECTION | 1401 | HubBinSection | `hub_binary.bs` 节结构 |
| HUB_BIN_SEGMENT | 1402 | HubBinSegment | `hub_binary.bs` 段结构 |
| HUB_BIN_SYMBOL | 1403 | HubBinSymbol | `hub_binary.bs` 符号结构 |
| HUB_BIN_IMPORT | 1404 | HubBinImport | `hub_binary.bs` 导入结构 |
| HUB_BIN_EXPORT | 1405 | HubBinExport | `hub_binary.bs` 导出结构 |
| HUB_BIN_DEP | 1406 | HubBinDep | `hub_binary.bs` 动态依赖 |
| HUB_BIN_DIR | 1407 | HubBinDir | `hub_binary.bs` PE 数据目录 |
| HUB_BIN_NOTE | 1408 | HubBinNote | `hub_binary.bs` ELF note |

这些常量已在 `core.bs` 中注册，并同步更新 `hub_type_is_valid` 与 `hub_type_name` 的 1400 段区间。参见 `L4-domain/binary/hub_binary.bs` 中的 `view HubBinary` 定义与 `hub_header_create` 初始化流程。

---

### 八·一、地理信息类型段位（1500 段）——已在 core.bs 注册

| 常量 | 编号 | 对象 | 结构关联 |
|------|------|------|----------|
| HUB_GEO_POINT | 1500 | 经纬度点（lon/lat/alt/crs） | `hub_geo.bs` 的 `HubGeoPoint` |
| HUB_GEO_BBOX | 1501 | 地理包围盒（允许跨 180° 经线） | `hub_geo.bs` 的 `HubGeoBBox` |
| HUB_GEO_PATH | 1502 | 折线/多边形环（24 字节点步长） | `hub_geo.bs` 的 `HubGeoPath` |
| HUB_GEO_GRAPH | 1503 | 路径规划图（节点 + 边 + 有向位） | `hub_route.bs` 的 `HubRouteGraph` |

四个 view 都是**值类型**（无 `HubHeader` 首字段），按 `hub_gpath` 的既有形态使用；`hub_type_is_valid` / `hub_type_name` 已同步 1500 段。GeoJSON 是 L4 codec，本身复用 `HUB_IR_MODEL=24`，不另占段位。

> **占位段位（常量已登记、承载者未落地，2026-12-29）**：`HUB_GUI_EVENTQ=1303`（事件队列未单独成模块，路由在 `gui_app_route`/`gui_interact`）、`HUB_SSH_CRYPTO=412`（`L4-domain/network/hub_ssh_crypto.bs` 有结构面，密码学面未搬；`L4-domain/README.md` 自认「常量真、模块假」）。这两行**不是可挂载点** —— 扩展时不要按「段位已登记 = 有模块」去 import；要么先补承载者，要么在段位表里继续标「未落地」。

