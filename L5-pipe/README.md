# L5-pipe — 管道层

> 最新逐模块读数见 [`docs/hub_audit_modules.md`](../docs/hub_audit_modules.md)（自动生成）。

> 层级：L5（管道层）
> 职责：为上层提供统一的支柱管道，把「格式 × 协议 × 渲染目标 × 编译阶段」收敛为注册表分派的单一接口
> 当前载体：三支柱 `doc_pipe.bs`（文档）、`net_pipe.bs`（连接）、`render_pipe.bs`（渲染）+ 工具链两根 `compile_pipe.bs`（编译）、`lsp_pipe.bs`（语言服务）+ 文档出图 `renderdocpipe.bs`（2026-12-01 新增：文档 IR → 无限画布位图 → 图片字节；DOC 根走块级排版，mermaid 根走流程图布局，其余任意 IR 根按缩进树展开，2026-12-18）

---

## 一、管道层的定位

L5 介于 L4 领域层与 L6 应用层之间，是三支柱的统一入口：

```
L6 app 应用层        # 智能体动词（read / edit / render / send [+ show / progress]）· 编译器宿主
L5 pipe 管道层        # 本层：文档、连接、渲染三条支柱管道 + 编译、LSP 两条工具链管道
L2/L4 通货层          # IR 节点树（内容通货）、HubSlice、L4 协议与自举前端实现
```

L4 已经实现了各格式编解码、各网络协议、各文档渲染的具体能力，但入口签名各异。
**L5 的职责不是重复实现，而是把它们收敛为「注册表 + 统一生命周期」**：
新增格式/协议/目标 = 表加一行，调用方零改动。

三张表操作同一棵 IR 树（L2-structure/hub_ir.bs）：

```
                ┌─ doc_pipe（DocFormatOps）   解析/导出/转换 ⇄ IR
一棵 IR 树 ────┼─ render_pipe（RenderTargetOps） 渲染 ⇄ IR
                └─ net_pipe（NetProtocolOps）  传输 ⇄ 字节流
```

---

## 二、doc_pipe — 统一文档管道

**五十八种格式**（json/jsonc/json5/geojson/csv/ini/toml/yaml/xml/plist/html/markdown/table_md/svg/dxf/latex/rst/mermaid/txt/tsv/ndjson/jsonl/env/properties/commonmark/gfm/mdx/docx/xlsx/pptx/pdf/docjson/ipynb/xhtml/mhtml/eml/roff/man/rss/atom/rtf/odt/ods/odp/odg/fodt/fods/fodp/fodg/epub/asciidoc/org/ics/vcf/srt/vtt/ttml/ass）的编解码器
全部原生收发 **HubIrModel 信封**（arena + root 句柄，`header.type = HUB_IR_MODEL`）。
（★2026-12-30 实测 `grep -c 'DocFormatOps {' L5-pipe/doc_pipe.bs` = **58**，权威名单是该数组本身。历史读数：2026-10-31 实测 `sed -n '/let G_DOC_OPS/,/^\]/p' L5-pipe/doc_pipe.bs | grep -c 'DocFormatOps {'` → **12**；本行此前写「九种」而 `svg`/`latex`/`rst` 三行自 2026-10-07/2026-10-11 起就在表里，属 §118「清单与实现对不上」。★2026-11-10 复测 → **13**：新增 `mermaid` 一行（文本 ⇄ IR，只到规范形文本为止）。★2026-12-01 新增 15 行 → **28**：文本/数据 6 + Markdown 方言 3 + Office/PDF 4 + 网页 2；二进制容器走 ZIP/PDF 文本子集，版面与图像未还原。其后又接入 docjson / man / roff / RSS / Atom / RTF / ODT / ODS / ODP / FODT / FODS / FODP / EPUB / AsciiDoc / Org / iCalendar / vCard ⇒ **45**。★2026-12-18 接入 `dxf`（ASCII 组码流 ⇄ IR：节/记录/组码对，重复组码按原序保留）、`jsonc`（JSON + 注释 + 尾逗号，编码回严格 JSON）、`eml`（RFC 822 邮件，多 part 复用 MHTML 走法）、`ipynb`（Jupyter notebook，markdown/code 格 ⇄ DOC 块）、`json5`（JSON5 宽松语法，编码回严格 JSON）、`odg`（与 odp 共用 draw:page 模型）、`fodg`（平铺 ODG）、`srt`/`vtt`（字幕当文档，cue 摊平成 DOC 块）与 `plist`（XML plist，复用 xml 支）⇒ **55**。★2026-12-30 接入 `geojson`（RFC 7946 九种形状校验，坐标经 `hub_geo` 判合法）⇒ **58**。）

| 函数 | 作用 |
|------|------|
| `doc_pipe_create(format, opts)` | 创建管道 |
| `doc_pipe_open / validate / parse / export / close` | 生命周期五阶段，统一 `DOC_ERR_*` 返回 |
| `doc_pipe_convert(in_fmt, out_fmt, src, n, out)` | 跨格式直转：解码 → IR → 编码 |

- `out` 为堆 out 单元：成功时写入 NUL 结尾文本指针，所有权移交调用方。
- 跨族降级规则：编码器自校验模型根 kind——markdown/html 要求 DOC；
  table_md 兼收 SEQ-of-MAP 与 csv 表格模型 `MAP{columns,rows}`；
  其余收通用 MAP；根 kind 不符输出空切片（非崩溃）。

## 三、render_pipe — 统一渲染管道

以 IR 节点树为唯一输入通货，后端按 kind-keyed 递归解释：

| 目标 | 状态 |
|------|------|
| `markdown` | 已实现（DOC/SEQ/MAP/PAIR/标量） |
| `html` | 已实现（含 `& < >` 转义） |
| `media` | **已实现**（2026-10-12 收口，bug.md §140/§141 T-REN-01）：`rp_render_media`（`render_pipe.bs:392`，注册表 `:483`）走 IR(SVG) → `svg_render_ir` 真光栅 → **P3 ASCII PPM 文本**。★输出 P3 而非二进制位图是**契约取舍**：`RenderTargetOps` 的 `out` 是 NUL 结尾文本，位图含 0x00 会被下游按 C 串截断；且本仓 `pnm_decode` 认 P3 ⇒ 输出可解回像素、闭环金标成立。★**码域必须映射不透传**（`SVG_ERR_SYNTAX=-1` 撞 `RENDER_ERR_TARGET=-1`，透传会把「树不对」报成「目标未注册」）。门禁 `render_media` 13 格 + 反向注入 7 条全承重 |
| `a2ui` | **已落地**（2026-10-31 实测：`rp_render_a2ui` 在 `render_pipe.bs:462`、注册表 `:484`；此前本行写「待落地」而实现早已在册）：UI 树 MAP{t,i,s,l,k} → A2UI 帧文本；形状与字节契约见 `L6-app/gui/README.md` §六 + `L6-app/agent/README.md` §十三。「渲染≡编码」这条既有契约管住界面投影 |

```
rc = render_pipe_emit(arena, root, "html", out)   # out 为堆 out 单元
rc = render_pipe_model_emit(model, "html", out)   # 直接消费 HubIrModel 信封
```

渲染后端与 codec 编码器对同一 DOC 树输出逐字节一致
（门禁用例 `render_pipe_flow`），即「三支柱 = 同一棵树的三张表」的可验证形态。

## 四、net_pipe — 统一连接管道

所有网络协议本质上都是一条管道：连接 →（认证）→（握手）→ 收发 → 关闭；
可空阶段 = 跳过。实现收敛为 **NetProtocolOps 注册表**：

```
view NetProtocolOps:
    protocol / connect / auth / handshake / send / recv / close / free_ctx / transport
```

- `net_conn_create(protocol, opts)` 自动查注册表把整行 typed 拷入连接槽位，
  无需再显式装载（`net_pipe_load` 保留为「重装载默认实现、覆写本地改动」）。
- 阶段实现只经 **typed 函数字段直调**（无指针强转）。
- `net_proto_register(ops)` 注册自定义协议（整行拷贝，载体可即时回收）。
- `net_conn_bind(c, stage, carrier)` 按阶段覆写单连接实现；
  `carrier` 为 `NetProtocolOps` 载体视图指针，`stage` 取 `NET_STAGE_*`。
- 选项消费：`opts.host/port` 在 connect 传空时兜底；`opts.use_tls`
  实际传给 http 连接的 TLS 参数；`transport` 由注册表行在 create 时写入连接。

| 函数 | 作用 |
|------|------|
| `net_conn_create(protocol, opts)` | 创建并自动装载 |
| `net_conn_connect(c, host, port)` | 建立传输连接（host/port 空则取 opts） |
| `net_conn_auth(c, creds)` / `net_conn_handshake(c, data)` | 可选阶段（空槽 = `NET_ERR_SKIP`） |
| `net_conn_send(c, frame)` | 发送（frame 为 HubSlice；空槽/失败 = `NET_ERR_SEND`，不静默 0） |
| `net_conn_recv(c, out)` | 接收（out 堆单元写入 NUL 结尾文本；空槽/失败 = `NET_ERR_RECV`） |
| `net_conn_close(c)` | `close` 释放协议资源 → `free_ctx` 回收私有内存 → 置 CLOSED |
| `net_conn_state(c)` | 查询阶段状态（`NET_PIPE_NEW/CONNECTED/AUTHED/HANDSHAKE/CLOSED`） |

### 支持的协议（内置注册表 9 行）

| 协议 | 阶段 | 底层实现（L4） |
|------|------|----------------|
| `http` | 连接 / 发送 / 接收 / 关闭 | hub_http + net_common |
| `ssh` | 连接 / 发送 / 接收 / 关闭 | hub_ssh（`hub_ssh_transport` 的 `hub_ssh_tr_*`；2026-12-14 复核，表里原写「连接 / 关闭」） |
| `smtp` | 连接 / 认证 / 发送 / 接收 / 关闭 | hub_smtp（`use_tls` 走 `hub_smtp_connect_tls`） |
| `pop3` | 连接 / 认证 / 发送 / 接收 / 关闭 | hub_pop3（同上） |
| `imap` | 连接 / 认证 / 发送 / 接收 / 关闭 | hub_imap（同上） |
| `ftp` | 连接 / 认证 / 发送 / 接收 / 关闭 | hub_ftp（同上，PASV 数据通道另经 `hub_tls_adopt` 升格） |
| `ws` | 连接 / 握手（校验）/ 发送 / 接收 / 关闭 | hub_ws（客户端）+ net_common |
| `mqtt` | 连接 / 发送 / 接收 / 关闭 | hub_mqtt（send = `hub_mqtt_write`，recv = `hub_mqtt_read_packet` 渲染成文本；2026-12-14 接通，门禁 `net_mqtt_pipe`） |
| `redis` | 连接 / 发送 / 接收 / 关闭 | hub_redis（按 `use_tls` 分派明文 6379 / rediss 隐式 TLS） |

★**「N 个里只有 1 个非 0」要先问那一列的语义**（bug.md §141）：`handshake` 列 `ws` 非空是**校验而非握手**（Upgrade 在 connect 内完成；TLS 在 connect 内真握手、redis 无握手、ssh 未实现、明文 HTTP 无升级）；而 `send`/`recv` 列的空槽当时是**真缺口**，2026-10-22 由 T-NET-11 收口（本表四行「发送 / 接收」那句就是那次接线；`ssh`/`ws`/`mqtt` 三行后都已接通 —— `ws` 与 `mqtt` 于 2026-12-14，门禁 `net_ws_pipe` / `net_mqtt_pipe`）。门禁 `net_pipe_sendrecv` **26 判线**（pop3/imap/ftp/redis 四协议各起**明文**活服务，端到端一条命令一条响应判**完整内容**；★**既有契约**：`connect` 已消费服务端问候 —— pop3/imap/ftp/smtp 的 `hub_*_connect` 内部就读掉 `+OK`/`220`/`* OK`，**只有 redis 没有问候**，所以「连上后先 recv 问候」这种写法是错的）。另：`imap` 与 `ftp` 两支 `recv_impl` 行为**完全同构**（conn 布局一致、同走 `hub_*_read_line_buf`），互换后门禁**不红** —— 这两行的接线**无法用行为注入证明承重**（bug.md §145 据实记名，不假装已证）。

HTTP 的私有状态 `ctx` 布局：`fd@0(I32) host@8(Ptr) port@16(I32)`；
`send` 把 HubSlice 原始字节整段写出，`recv` 读一行到堆缓冲交给 out 单元。

`mqtt` 的 `recv` 渲染口径：**PUBLISH → payload 原文**（topic 不交，要 topic 走 `hub_mqtt` 层）；
CONNACK / PUBACK / SUBACK / UNSUBACK / PINGRESP / DISCONNECT → 固定文本；
其余 → `MQTT <type> <rlen>`。

---

## 五、compile_pipe — 统一编译管道

L4-domain/compiler 的自举前端（词法/语法/语义）与后端（代码生成 + 内部集成 libtcc）
收敛为 **CompileStageOps 注册表**，四行阶段：

| 阶段 | 前置状态 | 做什么 |
|------|----------|--------|
| `check` | `CP_NEW` | 词法 → 语法 → 语义 → 诊断表 |
| `c` | `CP_CHECKED` | 折叠 / DCE / 代码生成 → C99 串 |
| `exe` | `CP_GENERATED` | libtcc 内存编译 → 可执行文件 |
| `jit` | `CP_GENERATED` | libtcc MEMORY 模式进程内编译并直接运行 `main` |

**`exe` 与 `jit` 的链接形状不同，这是本模块一处必须分清的事**（bug.md §78.4）。
libtcc 的**代码**要进产物的是 `exe`（`tcc_output_file` 落盘真 ELF，链接期要解出
`tcc_*`）；`jit` 恰恰**不要**那个静态归档（归档成员一被拉进来，就会和符号登记撞成
`tcc: error: 'tcc_new' defined twice`），它只按**符号**登记宿主自己那份 libtcc 的
API。两侧现在是 `cp_libtcc_link_exe` / `cp_libtcc_link_jit` 两个函数，不共用一份 ——
原先是「exe 侧有归档没符号、jit 侧两样都没有」，即同一条规则写两处、各漏一半（§62）。

**为什么符号登记是必需的**（§78.1）：宿主用 `-ltcc` **静态**链接 libtcc，产物又被
strip，动态符号表里一个 `tcc_*` 都没有；而 `tcc_add_file(libtcc.a)` 救不了
**自引用**（要解的正是 libtcc 自己的 API，静态归档按「当前未解引用符号」拉成员，
拉不出来）。症状：任何调用 `hub_tcc_*` 的 BS 程序在 `--run` 下立刻死，
`tcc: error: undefined symbol 'tcc_new'` —— 而**本模块自己就是那个唯一的调用方**。

门禁 `tcc_selfref`（四案四十字）：create 回非空、释放后仍能再建、反复 16 圈
（静态链接 + 符号登记最易出的错是第二次起状态串了）、同族符号逐个调得到。
**它的靶子不在 `.bs` 源码里** —— 在 `bootcompiler/bscc_runtime.h`（编译期注入、
烘进产物），所以突变验证是「改 header + **重建工具链** + 跑一次」，
比别处重一档（§78.15）。

```
p = compile_pipe_create(src, root)            # 或 compile_pipe_create_str(name, text, root)
rc = compile_pipe_run(p, "check")             # 单阶段；rc ∈ COMPILE_ERR_*
rc = compile_pipe_to(p, "jit")                # 逐阶段推进到目标（自动补前置）
```

- **状态机**：`CP_NEW(0) → CP_CHECKED(1) → CP_GENERATED(2)`，`CP_CLOSED(3)`；前置未跑即 `-5`（`NOT_OPENED`），阶段名未注册即 `-6`（`STAGE`），不落兜底。
- **错误码族** `COMPILE_ERR_*`：`OK=0 · SKIP=1 · OPEN=-1 · LEX=-2 · PARSE=-3 · SEMA=-4 · NOT_OPENED=-5 · STAGE=-6 · EMIT=-7 · BIND=-8 · JIT=-9`。
- **诊断原文可取**：`compile_pipe_diagnostic(p, i)` 逐条给出 `path:line:col …` 串——这是 agent 内循环的裁判输入。
- **jit 退出码**：`compile_pipe_jit_rc(p)` 取被运行程序的返回值（宿主据此透传）。
- **长跑零泄漏**：每请求 = 一个编译周期，`compile_pipe_cycle_reset()` 在周期末整体回收 arena；
  必须跨周期存活的字符串（C 源、诊断串）走 **Tier-2 真堆**（`hub_heap_*`），故 `bshost --serve` / `bslsp` 常驻不涨。
- **可注入的三件外部量**：`compile_pipe_set_libtcc(path)`、`compile_pipe_set_depth_limits(expr, stmt)`（递归深度硬限保证小栈平台只出诊断不栈溢出）、`compile_pipe_bind(p, stage, impl_fn)`（单管道覆写某阶段）。
- 产物落盘：`compile_pipe_write_c(p, out_path)` / `compile_pipe_set_out(p, out_path)`。
- 与 `bin/bscc --emit-c` **逐字节一致**是契约（交叉门禁 `tests/codegen_cross.sh`、`tests/bshost_cross.sh`）。

## 六、lsp_pipe — LSP 语言服务管道

stdio 上的 `Content-Length` 帧 + JSON-RPC 分派层。**自己不编译**：
所有编译动作委托 `compile_pipe`（同一张阶段注册表）。

| 函数 | 作用 |
|------|------|
| `lsp_configure(root, expr_lim, stmt_lim, libtcc)` | 注入工作区根、深度硬限与 libtcc 路径 |
| `lsp_read_frame(f)` / `lsp_write_frame(s)` | `Content-Length` 帧进出 |
| `lsp_handle(body) -> Bool` | 单条 JSON-RPC 请求分派（返回 false = 该退出） |
| `lsp_serve()` | 长驻服务循环 |

- 已实现：`initialize` / `shutdown` / `exit` + `textDocument/didOpen` / `didChange` / `didClose`，
  变更后回 `textDocument/publishDiagnostics`（通知，非应答）；以及 `textDocument/definition`
  （含跨文档）/ `completion` / `hover` / `documentSymbol` / `references` / `rename` 与
  `workspace/symbol`（2026-12-10 落地，门禁 `tests/bslsp_features.sh` 25 条判据）。
- 诊断的 `path:line:col` 前缀**解析为结构化 range**；解析失败退化为 `1:1` 而不是丢消息。
- 文档缓冲表（uri → 文本）存 Tier-2 真堆跨周期存活，应答发出后本轮 arena 整体回收。
- 全语料回归：`python3 tests/bslsp_corpus.py bin/bslsp`（诊断逐条对 `bscc` + 三轮 RSS 收敛）。

## 七、扩展一个协议

1. 实现所需阶段的适配函数，签名与槽位一致：
   `connect(p, host, port) -> I32`、`auth(p, creds) -> I32`、
   `handshake(p, data) -> I32`、`send(p, frame) -> I32`、
   `recv(p, out) -> I32`、`close(p) -> Void`、`free_ctx(p) -> Void`。
2. 填一张 `NetProtocolOps` 载体（不实现的阶段填 0），调
   `net_proto_register(carrier)`；此后 `net_conn_create(name, opts)` 即分派到位。
3. 只改单连接行为时用 `net_conn_bind(c, NET_STAGE_*, carrier)`。

## 八、注意事项

- 五根管道的分派都收敛到唯一查找点（`doc_find_ops` / `render_find_ops` / `net_find_ops` /
  编译阶段表 / `lsp_handle` 的方法链），未命中即返回专属错误码，不落 default 实现。
- 注册表同名不覆盖（先注册者赢），保证装载序确定性。
- 管道只抹平生命周期；协议特有业务操作（SSH 执行命令、FTP 传输文件）仍调 L4 原函数。
- **本层零格式知识、零编译知识**：格式细节在 `L4-domain/codec/`，前端与后端在 `L4-domain/compiler/`；
  L5 只做生命周期编排 + 表分派。谁想在管道里 `if 格式名 ==`，就是架构回退。
- 门禁用例：`doc_convert_matrix`（跨格式矩阵）、`render_pipe_flow`（渲染≡编码）、
  `net_pipe_registry`（假协议注册-分派，不出网）、`compile_pipe_drv`（阶段状态机与错误码逐条对号）、
  交叉基准 `tests/codegen_cross.sh` / `tests/compile_pipe_cross.sh` / `tests/bshost_cross.sh`。

> AI生成
