# Mermaid flowchart 子集：文本 ⇄ IR 实施方案

## Context

`tests/cases/mermaid.bs` 的 `@plan` / `@see` 指向本档，而本档在 2026-11-10 之前**不存在** ——
一条 `@plan` 引用是空的（同族缺口记在 `T-TOOL-XREF`）。实现（`L4-domain/codec/document/mermaid.bs`）
与门禁都已落地，这里补的是**方案与取舍**，不是再写一遍实现。

Mermaid 是文本格式，天然接进现有文档管线：`doc_pipe` 的 `G_DOC_OPS` 加一行即可
（写作时为 13 支；2026-12-14 实测已 45 支，本格式早已不是最后一支）。

## 范围

**做**：`flowchart` / `graph` 子集 → IR，以及 IR → **规范形**文本。

- 方向：`TD` / `TB` / `LR` / `RL` / `BT`（`graph` 可省）。
- 节点形状：无括号、`[ ]`、`( )`、`{ }`、`(( ))`。
- 线型：`-->`、`---`、`-.->`、`==>`。
- 标签：中缀 `-- t -->` / `-- t ---` / `-. t .->` / `== t ==>`，竖线 `-->|t|`（四种线型皆可）。
- 链式：`A --> B --> C` 拆成两条边，**声明位置照原样保留**。
- `%%` 行注释、行尾单个 `;`、**单层** `subgraph id [标题]` … `end`。

**不做**（明拒，八枚专属负码 `-113..-120`）：

- 语义未实现的声明：`classDef` / `class` / `style` / `click` / `linkStyle` / `direction` / `%%{init}%%`。
- 子集外形状括号：`[[ ]]` / `[( )]` / `{{ }}` / `[>]` / `[/` / `[\`。
- 结构坏档：残缺箭头、缺头或二次头部、嵌套 subgraph、孤立 `end`、单行/标签/语句数越界。
- **渲染**：布局、文本测量、位图都不在本模块，也不在今天仓库里
  （账本 `T-REN-MERMAID-LAYOUT` / `T-DOC-MERMAID-METRIC` / `T-DOC-MERMAID-JUDGE`）。

## 关键取舍

1. **IR 形状走 svg 先例，不抢 U16 tag 空间。** 仓库里 `DOC_IR_TAG_*`（TITLE=255、HLEVEL=256 起）
   与 `SVG_TAG_ATTR=1` 已经在同一套 U16 上各指一件事（§118）。mermaid 再抢一段数字，
   第三份账必然撞上。图结构一律 `MAP` / `SEQ` + 字符串键（`#name` / `stmt` / `from` /
   `to` / `shape` / …）；只有**有界枚举**（形状、线型、标签写法）用带 `GRAPH_` 前缀的常量，
   且只作为 `INT` **载荷**出现、永不当 tag 用。门禁有一条**运行时互斥**格把这两句钉住：
   mermaid 树里 tag 恒为 0，而 rst / latex / markdown 树里永远没有 mermaid 这批键名。
2. **拒档改在码上，不改在「有没有拒」上**（§137）。八枚码各管一件事，落在 `-113..-120`
   （`-94..-99` 归 barcode，`-121..-126` 归 memory）；段内互斥由 `set_err` 那一格当场数。
3. **往返是「规范形恒等」，不是「原文逐字节恒等」。** 缩进、空行、`%%` 注释、链式边的合并
   写法都不保留（rst / latex 同一族）。但语义一件不减：形状、线型、标签**及其写法**
   （中缀 / 竖线）、标签引号、`graph` 与 `flowchart` 之别、subgraph 的 id 与标题都进 IR。
   于是 `encode(decode(encode(decode(x)))) == encode(decode(x))` 是定理，门禁把它当判据跑
   （幂等那一格跑在**非规范**输入上）。
4. **「解析得动」不等于「画得出来」。** 本机没有任何 mermaid 裁判（mmdc / puppeteer 全无，
   实测见账本 `T-DOC-MERMAID-JUDGE`），所以金标是**手抄的规范形**（人写的，不是本实现打印的）
   + 结构计数 + 幂等三样；单靠「跑绿了」在这条腿上不成立。

## 实现与判据

| 文件 | 作用 |
|---|---|
| `L4-domain/codec/document/mermaid.bs` | 解码 / 编码；扫描游标提到模块级（BS 无嵌套函数，rst / latex 同一手法） |
| `tests/cases/mermaid.bs` | 门禁：结构计数、规范形、拒码、互斥、幂等 |
| `tests/tools/make_mermaid_fixtures.py` | 独立 Python 参考实现产夹具与**人写规范形**金标 |
| `tests/data/mermaid/` | 夹具与金标字节 |

**修复记录（2026-11-10）**：门禁起初 14 格红，查出来是**实现 + 测试两侧**各一处：

- `m_chain` 把一个已经挂过父的节点又当下一条边的 `from`，而 `ir_pair` 不接受已有父的节点
  ⇒ 后续 `from` 静默变 0。修法是每条链边之后克隆端点（`m_clone_node`）。
- `w_scan_keys` 只从 MAP 的 pair value 里取 tag；Markdown / reST / LaTeX 把 tag 放在 TEXT 节点
  上，于是互斥格永远读到 0。修法是每个访问到的节点都记 `ir_tag`。
- `idx_load` 把「最后一个文本偏移」与整份文件长度比；多读 `/MM_HDR + NFIX*MM_REC`，
  并处理规范形为空的尾部 reject 记录。

## 门禁与账本

- `bash tests/run.sh mermaid` —— 逐字节金标。
- 账本 `T-DOC-MERMAID-*` 记渲染 / 度量 / 裁判三条缺口；本档只关「文本 ⇄ IR」这一段。
- `plans/gap_todo.bs` 的 `T-DOC-07` 记 Arrow 等列式格式，与本档不是同一件事。
