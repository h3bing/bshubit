# L5-pipe — 管道层

> 层级：L5（管道层）
> 职责：为上层提供统一的支柱管道，把「格式 × 协议 × 渲染目标」收敛为注册表分派的单一接口
> 当前载体：`doc_pipe.bs`（文档管道）、`net_pipe.bs`（连接管道）、`render_pipe.bs`（渲染管道）

---

## 一、管道层的定位

L5 介于 L4 领域层与 L6 应用层之间，是三支柱的统一入口：

```
L6 app 应用层        # 智能体四动词（read / send / edit / render）
L5 pipe 管道层        # 本层：文档、连接、渲染三条管道
L2/L4 通货层          # IR 节点树（内容通货）、HubSlice、L4 协议实现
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

九种格式（json/csv/ini/toml/yaml/xml/html/markdown/table_md）的编解码器
全部原生收发 **HubIrModel 信封**（arena + root 句柄，`header.type = HUB_IR_MODEL`）。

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
| `media` | 在册桩：返回 `RENDER_ERR_UNSUPPORTED`（非静默） |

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

### 支持的协议（内置注册表 8 行）

| 协议 | 阶段 | 底层实现（L4） |
|------|------|----------------|
| `http` | 连接 / 发送 / 接收 / 关闭 | hub_http + net_common |
| `ssh` | 连接 / 关闭 | hub_ssh |
| `smtp` | 连接 / 认证 / 关闭 | hub_smtp |
| `pop3` | 连接 / 认证 / 关闭 | hub_pop3 |
| `imap` | 连接 / 认证 / 关闭 | hub_imap |
| `ftp` | 连接 / 认证 / 关闭 | hub_ftp |
| `ws` | 连接 / 握手 / 关闭 | hub_ws_server + net_common |
| `mqtt` | 连接 / 关闭 | hub_mqtt |

HTTP 的私有状态 `ctx` 布局：`fd@0(I32) host@8(Ptr) port@16(I32)`；
`send` 把 HubSlice 原始字节整段写出，`recv` 读一行到堆缓冲交给 out 单元。

---

## 五、扩展一个协议

1. 实现所需阶段的适配函数，签名与槽位一致：
   `connect(p, host, port) -> I32`、`auth(p, creds) -> I32`、
   `handshake(p, data) -> I32`、`send(p, frame) -> I32`、
   `recv(p, out) -> I32`、`close(p) -> Void`、`free_ctx(p) -> Void`。
2. 填一张 `NetProtocolOps` 载体（不实现的阶段填 0），调
   `net_proto_register(carrier)`；此后 `net_conn_create(name, opts)` 即分派到位。
3. 只改单连接行为时用 `net_conn_bind(c, NET_STAGE_*, carrier)`。

## 六、注意事项

- 三条管道的分派都收敛到唯一查找函数（`doc_find_ops` / `render_find_ops` / `net_find_ops`），
  未命中即返回专属错误码，不落 default 实现。
- 注册表同名不覆盖（先注册者赢），保证装载序确定性。
- 管道只抹平生命周期；协议特有业务操作（SSH 执行命令、FTP 传输文件）仍调 L4 原函数。
- 门禁用例：`doc_convert_matrix`（跨格式矩阵）、`render_pipe_flow`（渲染≡编码）、
  `net_pipe_registry`（假协议注册-分派，不出网）。
