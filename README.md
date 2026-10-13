# ByteStream Hub（bshubit）总纲 README

> **一句话（体系）**：一切数据皆是 Hub，一切格式先成一棵树，一切分派只经一张表。
>
> **一句话（范式）**：**主体变了**——程序不再是主体，模型 / agent 是主体，
> 程序退化为模型的执行环境。本仓库是这句话的一份可执行答卷。
>
> **项目概况（本轮实测 2026-09-28；每个数都能自己复算，命令见 §12.1b）**
>
> | 维度 | 数 |
> |---|---|
> | 库文件 | 180 个扫描，**180 干净，0 个错误**（那 48 个幻影 API 错已挪进 `network/_unimplemented/` 并在 `scan.sh` 里**显式跳过** —— 见 bug.md §78.17：基线写成「48」会把「别让 48 变大」变成判据，于是真错误不超过 48 就看不见） |
> | 离线门禁 | **PASS=210 FAIL=0**（2026-10-13 全量实测，新增 `mqtt_read` / `ssh_transport` / `flatbuf`；2026-10-12 那轮新增 `jpeg` / `csv_dialect` / `xml_ns` / `latex` / `rst` / `render_media`）；诊断质量 `errors.sh` **10/10**（每族都带改法） |
> | 门禁总量 | `tests/cases/` **218 个案** ＋ `tests/L1/``L2/``L3/` **25 个单元件**，共 **243 件**，**210 在跑**（`PASS=210 FAIL=0`）、33 跳过（探针/活服务 + 外部依赖），**欠金标 0**；**2026-10-10 起 run.sh 的发现范围从 `tests/cases/` 扩到 L1/L2/L3** —— 那 25 件只印读数、不自断言，回归网**只能是金标**，而在此之前没人跑它们（bug.md §4565「没有考卷的层不是干净的层」、§5202「休眠证人」、§9386 `test_tree.bs` `--check` 零诊断 `--run` 直接 SIGSEGV 当时无人知）；顺带把 `test_path` 从「印堆指针、ASR 必漂、接进门禁等于随机数发生器」改成印分解结果（目录/文件名/扩展名/is_abs/字节数，含「扩展名点必须落在最后分隔符之后」那条），三条反向注入验过承重（bug.md §123）；另有 `tests/agent_soak.py`（agent 长跑 RSS 收敛）、`tests/reject_input_cross.sh`（非法输入：崩溃 vs 拒绝）、`tests/agent_https_roundtrip.sh`（**TLS 联机 13/13 绿**，python ssl 当对面，16 条路径含收尾/跨记录/chunked/不受信证书/握手中途 RST）三张独立门禁；T-NET-09 收口新增 `noarena_flag`（`--no-arena` 产物自报 `hub_arena_is_on()`，四条反向注入验过）与 `flag_unknown`（未识别开关必须报错、bscc/bshost 两侧差分，注入 A/B 分别精确红 3/2 格）；T-DOC-03 收口新增 `fmt_csv`/`fmt_ini`/`fmt_table_csv`/`fmt_table_md`/`fmt_xml` 五张格式往返案（解码→编码逐字节比对 + 边界；顺手修掉探针逼出的三处往返破坏：ini 行缓冲 NUL 终止、table_csv 列计数/列型/parse out 槽/encode 分派、xml 实体转义对称，bug.md §104）；T-IMG-02 收口新增 `png_palette`（调色板色型 3 + PLTE/tRNS 展开 + 灰度+alpha 色型 4 + 五档明拒，八张夹具入库，反向注入五条各精确红，bug.md §105）；T-REN-02 收口新增 `svg_codec`（SVG ⇄ IR ⇄ SVG 往返逐字节 + `doc_pipe` 格式表挂 svg 行 + `svg_render_ir` 与 `svg_render` 双路逐像素一致，反向注入四条各精确红，bug.md §106）；T-NET-01 ② 推进：JSON-RPC 增加 `hub_jsonrpc_call_tls` 真 TLS 孪生（复用 `hub_tls_con`）并顺手修既存 `hub_jsonrpc_call` 的 raw 响应用后释放 resp 的指针（use-after-free），离线判据 `jsonrpc_tls` 进门禁（bug.md §107）；net_pipe 的 http 连接改为持真 `HubTlsCon`（`use_tls=1` 走 `hub_tls_open`/`hub_tls_send_all`/`hub_tls_read`，`opts.trust` 装机失败即拒接、绝不降级明文），并拔掉一个既存总 bug——各 connect impl 把 ctx 写进 `let pipe = *(p as *NetPipe)` 的副本、外层 `p as Ptr` 的写又被出口写回覆盖，导致**任何**已连接管道都拿不到 ctx；ui 判据 `net_pipe_tls`（本地 python TLS 对面，10 格 + 覆盖守线）进门禁，反向注入三条各精确红（bug.md §108）；T-NET-01 ② 收口：hub_sse 补 `hub_sse_connect_tls`（https 真走 `hub_tls_con`，缺省锚回落系统 CA、装不上即拒接；`hub_sse_connect` 保持明确拒接），并拔掉两个被「从没有门禁真连过一条 SSE」掩盖的既存 bug——请求头终止空行只拷了 24/26 字节（服务端根本收不到请求结束）、事件值只剥 `\r` 不剥 `\n`；门禁 `sse_tls`（本地 python TLS 服务流两个事件，10 格 + 覆盖守线）进门禁，反向注入四条各精确红（bug.md §109）；T-NET-04 收口：SMTP 两条 TLS 死路径改走真 TLS——465 由「connect 前嗅探（fd 未建、恒 null）」改为 `hub_tls_open` 真握手后建连（删掉「见明文回退 STARTTLS」的降级形状），STARTTLS 由「另建 TCP 且漏旧 fd」改为在 `hub_tls_con` 新增的 `hub_tls_adopt` 上**就地升格同一条 fd**，收发改走 `hub_tls_send_all`/`hub_tls_read`（记录整条返回 vs 逐字节读行，加 `tls_rbuf` 跨记录续用，结构 88→104 字节），信任锚缺省回落系统 CA、装机失败即拒接不降级；门禁 `smtp_tls`（夹具 `tests/smtp_tls_server.py`：隐式 TLS 口 + 明文/STARTTLS 口，14 格 + 覆盖守线）进门禁，反向注入四条各精确红反向注入四条各精确红（bug.md §110）；T-NET-03（POP3 切片）：`hub_pop3` 从零 TLS 引用补 `hub_pop3_connect_tls`（995/POP3S 走 `hub_tls_open` 真握手，缺省锚回落系统 CA、装不上即拒接不降级），收发统一到 `hub_pop3_write`/`hub_pop3_send_line`/`hub_pop3_read_line`/`hub_pop3_read_byte`（TLS 走 `hub_tls_send_all`/`hub_tls_read`，记录整条返回 vs 逐字节读行，加 `tls_rbuf` 跨记录续用，结构 76→104），并顺手修 RETR 点终止不消费终止行 CRLF、导致其后命令错位的既存 bug；门禁 `pop3_tls`（夹具 `tests/pop3_tls_server.py`：隐式 TLS 口 + 明文口，STAT/RETR 故意拆两条记录发以验跨记录续用，11 格 + 守线）进门禁，反向注入四条各精确红（bug.md §111）；T-NET-03 再吞 imap：`hub_imap_connect_tls` 真握手（缺省锚回落系统 CA、装不上即拒接），行收发 TLS/明文分流 + `tls_rbuf` 跨记录续用（结构 84→112），顺手修 `hub_imap_select` 把调用方 folder 指针挂到 `conn+56` 而 close 会 free 它的所有权错位；门禁 `imap_tls`（夹具把 greeting 与 LOGIN 回应拆两条 TLS 记录发，13 格 + 守线）进门禁，反向注入四条各精确红（bug.md §112）；mqtt 也收口：`hub_mqtt_connect_tls` 真握手 + `hub_mqtt_write` 分流（结构 76→80），并揪出「只发不收」掩盖的两个既存 bug —— 报文字节长度误用 `hub_bytes`（strlen，遇 0x00 截断）、多字节字段用小端写（MQTT 要求网络序），门禁 `mqtt_tls` 14 格（含「对面把密封通道里解出的报文写成标记文件」的跨进程验证，bug.md §113）；ftp 也收口：`hub_ftp_connect_tls` 真握手 + 控制行收发分流 + PASV 数据通道 `hub_tls_adopt` 升格（结构 84→128），门禁 `ftp_tls` 11 格（bug.md §114）；T-NET-03 下游接线补收：`net_pipe.bs` 的 smtp/pop3/imap/ftp/mqtt `connect_impl` 原先一律调**明文** connect（`NetPipeOptions.use_tls` 被静默忽略，同 T-NET-01 那类「参数存在但不被消费」），现按 `use_tls` 走各自 `_connect_tls`、锚取 `net_opt_anchor`（缺省回落系统 CA、装不上即拒接不降级），并让 mqtt `connect_impl` 与其余四者一样自行置 `NET_PIPE_CONNECTED`（仅写法对齐，外层 `net_conn_connect` 成功本来就会置位）；门禁 `net_pipe_implicit_tls`（五协议 × TLS 正例 / 明文正例 / 坏锚拒接 / 闭端口拒接，23 格 + 守线，反向注入两条各精确红，bug.md §115）；T-NET-06（Redis 切片）收口：新增 `hub_redis`（RESP 数组命令编码两遍写，**回复解码为树**——simple/error/int/bulk/nil/array，数组递归挂子回复并递归释放；明文 6379 走 `net_connect_tcp`、rediss 走 `hub_tls_open` 真握手、缺省锚回落系统 CA、装不上即拒接不降级；TLS 侧 `rbuf` 跨记录续用；结构 80 字节、`HUB_REDIS_CONN=416`）+ `net_ops_load` 第 9 行（`NET_PROTO_BUILTIN` 8→9，`MAX=16` 未动）；门禁 `redis_tls` **29 格**（夹具把**真实收到的命令**写成标记文件 `TLS_<CMD>`/`PLAIN_<CMD>`，只谈 TLS1.2 + AES256-GCM-SHA384；含**下游 `net_pipe` 接线**一节——`net_redis_connect_impl`/`close_impl` 此前只有 `--check` 没有门禁，现经 `net_conn_create("redis")` 走五种连法并**先删旧标记再经管道 ctx 发 PING**，因为只看 `connect==OK` 判不出「use_tls 被静默忽略」：明文 connect 撞上 TLS 口照样成功），反向注入三条各精确红（nil 退回空串→仅 `tls_nil` 1 红；数组计数写 0→仅 `tls_array` 1 红；C 拆两档才看清判据结构——**只坏 `hub_tls_send_all` 的返回值**→8 格红而五个 `_seen` 标记格仍绿（证明标记判据与返回值互相独立），**坏 TLS 分支本身**→13 格全红、17 格全绿）（bug.md §116）；交付件重建门禁补齐 `bsagent`/`bsclientgui` 两件——脚本头部与本 README 都写着「全部交付二进制」，实际只比对 `bshost`/`bslsp`，`bin/bsclientgui` 因此在 §105 交付后就没再重建、与源码漂 2416 字节无人红；`core.bs` 是四件交付件的共同闭包，本轮四件全部从源码重建、比对项 `ok=5 → ok=7`，换编译器后全量门禁**重跑**（不拿旧 bshost 的绿当新 bshost 的绿）（bug.md §117）；缺口账本复核：`T-NET-01`/`T-NET-04` 两个早在 §109/§110 就收口的 BLOCKER 仍挂在 `gap` 字段上（而 `gap` 正是被 `--run` 打印的那一处），顺带核出 T-NET-01「SSE 仍是裸 fd」、T-NET-02「8 个协议」计数、T-NET-08「`--no-arena` 完全失效」三处过时读数，一并改正并给 T-NET-03 补「要的是服务端 TLS」范围注记（bug.md §118）；T-DOC-01 收口：`x_text_decode` 补齐**数值字符引用** `&#DDD;` / `&#xHH;`（UTF-8 1/2/3/4 字节全档；长数字溢出护栏；按 XML 1.0 `Char` 产生式校验，`&#0;` / 代理区 / 越界一律拒 —— `&#0;` 是「静默截断 C 字符串」那一族，§113 同源），认不出的引用（未声明命名实体 / 大写 X / 缺分号 / 坏十六进制）**按字面透传**并写明策略；门禁 `xml_entity` 22 格（五个预定义实体回归 + 数值正例 + 八类字面透传 + 文本/属性整合 + 未声明实体往返幂等），反向注入三条各精确红 10/4/6 格（bug.md §119）；图像格式补族（T-IMG-04 本轮收四族）：新增 `bmp`/`pnm`/`gif`/`ico` 四张门禁 —— BMP（BI_RGB 1/4/8/16/24/32bpp；32bpp 第 4 字节当 alpha；PAL 编码明拒）146 格、PNM 系列（P1–P6 全六档；maxval≠255 四舍五入缩放）121 格、GIF（GIF87a/89a **第一帧**：LZW 变长码 + 全局/局部调色板 + 透明色 + 交织，**本仓第一个 LZW**；编码未收）94 格、ICO（ICONDIR + 内嵌 PNG 或 DIB + AND 掩码展开成 RGBA，**本仓第一个容器**，复用 `bmp_decode`/`png_decode`；编码未收）69 格；夹具由 `make_{bmp,pnm,gif,ico}_fixtures.py` 确定性手写，GIF/ICO 那两张**用 Pillow 独立解回断言**才入库（我编的它认）；四族各做反向注入，**精确红集各自单例**（pnm→{pnm}、bmp→{bmp}、gif→{gif}、ico→{ico}），恢复后与金标逐字节 IDENTICAL（bug.md §120）；T-DOC-04 收口：新增 `proto_schema`（`.proto3` 子集编译器 + 描述符驱动解码）—— `protobuf` 此前只有 wire 层（字段号即字符串键），本轮补上「字段号 → 名字/类型」那份描述符：`proto_schema_parse` 认 syntax/package/message/enum、singular/repeated、标量全集 + 命名引用，产出动态描述符（消息/枚举表 + 字段号→名/类型/线型/标签）；`protobuf_decode_with(schema,msg,data,n)` 按描述符解码（键=字段名、子消息递归、repeated 并 SEQ、proto3 packed 展平、未识别字段退化号键且字节保真、坏 schema 明拒）；**未把 wire 层 `protobuf_decode(Ptr,I32)` 改签名**（`codec_registry` 的 decode_fn 固定 (Ptr,I32)，描述符进不去），故新增带 schema 入口、旧入口原样保留；门禁 `proto_schema` 94 格，夹具由 `make_proto_fixtures.py` 用 Google protobuf 描述符池**独立产出** wire（无 protoc），反向注入七条各精确红（sint zigzag / packed 展平 / 子消息递归 / 枚举判定 / 未知字段号键 / 坏 schema 拒绝 / fixed32 解释），恢复后与金标逐字节 IDENTICAL（bug.md §121）；T-IMG-04 收第五族：**TIFF Classic IFD**（II/MM 双字节序、1/8 位、条状存储，压缩 无/LZW/PackBits/Deflate，Photometric 0/1/2/3 含调色板 ColorMap 平面前后取高字节，Predictor 2 水平差分，多 strip；**本仓第一个 MSB 先出的 LZW**——GIF 那个是 LSB 先出且**码宽在 `next==(1<<w)` 才涨，TIFF 要在 `next==(1<<w)-1` 就涨、早一码**，照搬 GIF 会让码宽变化点之后全错位，只有 64×48 大图夹具能把表撑过 511 才暴露），门禁 `tiff`（TO_UNITS=90）进门禁，**每张正例都用 Pillow 解回断言**（大端 MM 与 WhiteIsZero 因 Pillow 写不出而手焊、仍交它读回），反向注入 13 条各精确红（含「只钉大端一族」「只钉 LZW 大图」这类单例红），恢复后与金标逐字节 IDENTICAL（bug.md §122）；T-IMG-04 收第六族：**JPEG 解码器**（基线 SOF0 交错/非交错 + 渐进 SOF2 的 DC 首次/精化与 AC 首次/精化、逐次逼近 Al=2→1→0；采样因子 h/v 各 1 或 2，**上采样用 libjpeg 同款三角滤波、放大倍数 = hmax/h**；1 与 3 分量；自定义量化表与哈夫曼表；DRI/RSTn；13 张明拒含 CMYK/分层/算术/截断/缺 EOI；编码未收），门禁 `jpeg`（TO_UNITS=65）进门禁，**金标是 Pillow 解回后入库的裸像素**（`.ref`，不是让门禁现调 Pillow —— 金标必须入库，否则 `tests/jpeg.out` 在没有 Pillow 的机器上复现不出来）。**这一片的诚实记账有三条**（bug.md §132）：① 六个互相独立的根因，每一个单独都能让图花掉而**不报任何错**（指针槽当缓冲区用 / AC 表槽位应为 `4+th` / 之字序与自然序混用 / 暂存区不清零 / 渐进精化没在现有系数上改 / AC 精化的 Run 数的是零系数个数而非位置跨度）；② 与 Pillow 的差异**不是逐字节相等**而是「越界格数 = 0 且 max|Δ| ≤ 档位上限」（灰度 1 / 4:4:4 3 / 4:2:2 与 4:2:0 5 / 渐进 38），成因是 IDCT 定点实现与 libjpeg islow 舍入不同；③ **21 条反向注入里只有 13 条精确变红**，另外 8 条在当前夹具集上证明不了 —— bug.md §132.4 逐条给了「为什么证明不了 + 要补什么夹具」，**不假装它们承重**；同时**渐进 + 块数 > 4（会编出 EOBn 游程）未收，根因未定位**，那张夹具被撤掉而不是断言「它必须拒」（拿一张合法 JPEG 去钉一条拒判，等于把缺陷固化成规格）；另记一笔全库 7 处 `HUB_IMAGE_SIZE` 拷贝越界读栈 6 字节（ASan 实测，§132.5）；T-DOC-05 收口：**csv 方言三件 + 表头语义**（`csv_decode_opts`/`csv_encode_opts`，原 `csv_decode`/`csv_encode` 退化成默认方言的包装）—— 分隔符（分号/TSV，**编码侧也按方言取**）/ 引号（单引号方言）/ 转义（反斜杠式 `"` `\`）+ 表头语义开关；引号字段内嵌换行按字面收（RFC 4180 §2.6，实测**本来就是对的**，那一格是补门禁不是修实现）。门禁 `csv_dialect` 75 判线，**13 条反向注入精确红 13/13**；顺带修两个门禁逼出来的真 bug —— 空 `columns` 多写一行（往返一次行数 +1）、行不保证前进导致解码器可挂死（bug.md §133）；T-DOC-02 收口：**XML 命名空间作用域 + CDATA + DOCTYPE 明拒** —— `xml.bs` 原先把 `xmlns` 当普通属性存进 MAP、`CDATA` 落到未定义分支、DOCTYPE **静默跳过**（读下去当没事，调用方拿到一份看不出不完整的树）。本轮补作用域栈（默认 `xmlns` 与前缀 `xmlns:p`，闭标签出栈，元素把解析出的 URI 记在 `#ns`）、CDATA 按**字面**收（不解实体/字符引用，与普通文本交替出现时拼接）、DOCTYPE **明拒**（回空信封，含实体定义那条威胁）；三条规范语义都照规范走：**不带前缀的属性不继承默认命名空间**（Namespaces in XML §3）、**未声明前缀整份拒收**（深层报错也得由 `X_ERR` 标志位汇成出口）、**声明的作用域是所在元素及其后代**。门禁 `xml_ns` 43 判线，**15 条反向注入精确红 15/15**；四个真 bug 全是门禁/注入逼出来的（bug.md §134）：① 作用域出栈弹的是**栈顶**，而自闭合元素自己一格都没压 —— 弹掉的是父元素的声明；② `return h` 只退一层递归，深层的未声明前缀被外层悄悄吞掉；③ 自闭合元素绕过了命名空间解析，`<p:r/>` 被解成成功；④ `x_is_cdata` 把 `!` 与 `[` 的字节序查反，`CDATA` 被当元素名递归下去直到 OOM（rc=137）。往返**三处不对称**全部由门禁逐条钉住（`xmlns` 声明不重现 / CDATA 按普通文本转义输出 / 属性键剥 `URI|`），头注释里原本声称的「含命名空间的文档仍逐字节往返」被注入证伪后改正；另记一个语言坑：**`Bool as I32` 实测恒得 0**，门禁里裸写会让 43 条判据集体失效而门禁自己全绿，（bug.md §134）；T-REN-01 收口：**render media 目标接上真光栅**（真能力已存在、只是没接生产路径，与 §115 `use_tls` 同族）——`rp_render_media` 由 `return UNSUPPORTED` 空桩改为 IR(SVG)→`svg_render_ir` 光栅→**P3 ASCII PPM 文本**。**输出 P3 而非二进制位图是关键取舍**：`RenderTargetOps` 契约是「out=NUL 结尾文本」，位图含 0x00 会让下游按 C 串取长截断；P3 是 ASCII 的、契约一字不改，且 `pnm_decode` 本仓已支持 P3 ⇒ 输出可解回像素、**闭环金标成立**（门禁验「pnm_decode(media 输出) 与 svg_render_ir 直驱逐格相等」）。**码域必须映射不透传**：`SVG_ERR_SYNTAX=-1` 与 `RENDER_ERR_TARGET=-1` 撞码，透传会把「树不对」误报成「目标未注册」（§118 同族），且映射须写成 `else` 链（独立 `when` 会覆盖——BS 的 `when` 是一串独立 `if`），门禁当场红、两条注入精确抓住。门禁 `render_media` 13 判线，**7 条反向注入精确红 7/7**；其中两条先报「未变红」，查下来是**我的注入写错**（改了合法输入不触发的分支），改对后精确变红（bug.md §140/§141）。T-NET-02 复核收口：原读数「9 协议只有 1 个接 handshake」**把两件事混成一件**——handshake 列空=不经这一层（TLS 在 connect 内真握手/redis 无握手/ssh 未实现/明文 HTTP 无升级，只有 ws 需 Upgrade），按 want 第二选项收口；但同表 **send/recv 列只有 http 一家是真缺口**（7 协议连上却发不了数据、底层收发原语齐全只差管道层接线），另立 T-NET-11。**方法论**：「N 个里只有 1 个非 0」要先问那列的语义——「不填」可能是不需要也可能是没做，计数上无法区分（bug.md §141）；T-NET-11 收口：**net_pipe 管道级 send/recv 正式门禁**（`net_pipe_sendrecv`，26 判线 + 金标 + **15 条反向注入精确红 15/15**）—— 对 pop3/imap/ftp/redis 四协议各起**明文**活服务（复用既有 `*_tls_server.py` 明文口 + 最小 RESP 服务），经 `net_conn_create → connect → send → recv` 端到端发一条命令收一条响应并断言**完整内容**；redis 侧覆盖 **simple string / bulk / integer / error 四种回复型**的 reply→文本渲染，**array 与 nil 两支据实标注为未覆盖**（夹具发不出）。三个真发现（bug.md §145）：① **`connect` 已消费服务端问候** —— pop3/imap/ftp/smtp 的 `hub_*_connect` 内部就读掉 `+OK`/`220`/`* OK`（connect 含握手阶段），**只有 redis 没有问候**；我按「连上后先 recv 问候」写门禁，于是前三个协议第一次 recv 去读一条**已被 connect 吃掉**的首行、稳定红在 `NET_ERR_RECV` —— **这是既有契约不是 bug**，教训是写对拍门禁前先确认「connect 的边界在哪」。② **`imap`/`ftp` 的 `recv_impl` 行为完全同构**（conn 布局一致、都走 `hub_*_read_line_buf`），互换后门禁**不红** —— 注册表里这两行的接线**无法用行为注入证明承重**，「注入了但没红」与「红在别处」一样是失败信号。③ **门禁自己先坏了一次**：`proc_fork()` 时父进程输出还在 stdio 缓冲区、子进程继承一份、退出时再刷一遍 ⇒ 同几行凭空多出一份；`redis_tls.bs` 早年为同一坑在 fork 前加 `hub_fflush(hub_stdout())`，我漏了 —— **fork 前 flush 是起活服务门禁的必备一行**，与业务无关但直接决定金标对不对得上。首轮注入 10/15，**5 条不符全是我的红集登记太窄**（长度判线在 recv 下游必然跟着红、五条 send 共用一个 send_impl、`REDIS_REPLY_ERROR` 是独立条件故 `errtext` 不红才对），修正后 15/15 全过、基线还原 0 红；**一条通用陷阱（非单个夹具的毛病）**：跨进程门禁若用「轮询文件存在 → 再读内容」，而夹具是 `open(path,"w")` 之后才 `write`，则文件在内容写完前就**以空文件出现** ⇒ 读到 0 字节 ⇒ 判线假红；修法是**先写临时文件再 `os.replace()` 原子改名**。本轮扫出四处并全修：`ssh_transport_server` / `mqtt_read_server`（本轮新写）与 **既存**的 `mqtt_tls_server` / `redis_tls_server`（14 格 / 29 格，一直带着这条隐患）。**值得记的是我为它错诊三次**（夹具超时 15s→120s、门禁等待 6s→20s、固定端口→现选端口），三次都没先量；真正的判别信号是**失败恒为恰好一条、且对超时与端口都免疫**。另记一处**掩盖**：`mqtt_read` 当初的抖动是被我「把轮询 6s 放宽到 12s」压住的 —— 那是压症状不是修原因（bug.md §149）；T-NET-07 方案 A 收结构面：`hub_ssh_proto.bs` 里**纯结构、不碰密码学**的部分（版本协商 / 二进制包定帧 / KEXINIT 组包）接真 API 搬进 `L4-domain/network/hub_ssh_transport.bs`，门禁 `ssh_transport` 35 格。**搬运中查出两处过时读数**：该文件自陈「AES-GCM 原语待实现」**是错的**（仓里早有 `hub_gcm_seal/open`），而所谓「13 个幻影 API」里**有 4 个其实存在**（`cryp_random_bytes`→`hub_tls_rand`、`hash_sha256`→`hub_sha2_*`、`cryp_aes_set_key`→`hub_aes256_*`、`gcm_ghash`→`hub_gcm_*`）—— `_unimplemented/README.md` 与 `scan.sh` 那条「13 个名字全落地才算补齐」的补齐条件据此**作废**，真正仍缺的只有 X25519 一族 9 个（bug.md §147）。T-DOC-07 前提铺好：Arrow IPC 的 schema 是 **FlatBuffers** 编码的，而仓里 `flatbuffer`/`vtable`/`soffset` **全库零命中** ⇒ 新增**通用 FlatBuffers 只读层** `L2-structure/hub_flatbuf.bs`，**对照 flatbuffers 25.12.19 官方参考实现逐项验证**（不是自证），门禁 `flatbuf` 45 格 + 注入 14/14 精确红；四条夹具全由 **pyarrow 产出**，期望值由官方参考实现解出 —— 中途手搓的那张 `two_field.fb` **被官方解析器直接判死**（只有我自己错误的理解能接受）遂删（bug.md §148）；T-NET-12 收口：**mqtt 读侧**（此前写侧齐、读侧**一个读原语都没有**，只有两个**无调用方**的死代码解析器，且 `parse_publish` **只回 topic 不回 payload**）—— 照 `hub_redis` 的 reply 树范式补 `HubMqttPacket` 报文树 + `hub_mqtt_read_packet` + `recv_connack/puback/suback/pingresp/publish` 便捷层，conn 加 `tls_rbuf` 三格（80→96）复用 `net_tlsbuf_fill/getc`；顺带揪出**写侧真 bug**：`hub_mqtt_build_publish` 给了 packet_id 空间却**从不写入**（发出去的是未初始化堆垃圾，实测读回 `0x6273`=`"bs"`），旧门禁只看 topic 标记文件所以一直藏着。两条方法论坑：**BS 乘法两操作数都会求值**，判线写成 `yes(p!=0) * ptr_read_i32(p)` 在包为 null 时直接 **SIGSEGV（rc=-11）**、把「判据红」变成「门禁自己崩」；**夹具相邻字段取值必须刻意不同**，否则偏移类注入读到同一个值、天然无分辨力（且 `want==0` 时 null 包回 0 会**假绿**）。门禁 `mqtt_read` 27 判线 + 15 条反向注入精确红 15/15（bug.md §146）；T-IMG-03 收口：**PNG Adam7 真解交织**（七趟按各自步长散射回标准布局、**每趟独立解滤波**——滤波的「上行」只在同一趟内、不跨趟；散射出的缓冲带行标记 ⇒ 下游直读/调色板路径**一行未改**）。门禁 `png_interlace` 翻转：3 档真实档从「拒」变「放行且**逐格等于金标**」（金标=夹具工具像素公式，独立于解码器），**6 条反向注入精确红 6/6**。**「插入面收窄」的设计**（新逻辑只占「解压后、unfilter 前」一个面、下游全复用）是 JPEG 多零 Run 三轮不收敛的**反面教材**的正解——改核心解码路径时插入面越窄越不容易烧预算。顺带修两个**夹具层**真 bug：`adam7_body` 没跳过「宽或高为 0 的空趟」（1×1 多 3 字节，真解会被长度判死）；**1×1 的 forged 档是定义空缺**（adam7 总长=非交织长，截短截了个空、与真档逐字节相同，本就是合法 Adam7，真解接受它是正确的——不能因「以前被拒」就钉「必须拒」，见 bug.md §137/§142）；T-DOC-06 收口：**LaTeX 与 reStructuredText 编解码器**（`latex.bs` 377 行 + `rst.bs` 330 行，接进 `doc_pipe` 的 `G_DOC_OPS` 11→13 行）—— 两者此前都不存在。LaTeX 侧：`\section`/`\subsection`/`\subsubsection`/`\paragraph` → HEADING（级别 1/2/3/4）、`\title{}` → 文档标题、`itemize`/`enumerate` → LIST（**有序/无序落进 level 位**，否则两份只差编号的文档在 IR 里一模一样）、连续列表项合并成一个环境、未识别环境透传不丢。reST 侧：下划线标题（`=`→1/`-`→2/`~`→3/`^`→4，**固定映射**不按「出现顺序定级」）、无序与有序列表、行尾 `::` + 缩进段 → CODE（**缩进由第一个内容行决定**）、指令 → QUOTE。门禁 `latex` 35 判线 + `rst` 34 判线，**14 条反向注入精确红 14/14**。五个真 bug 全是门禁/注入逼出来的（bug.md §135）：嵌套函数 codegen 被拒（`--check` 过、`--run` 失败）、段落累积分隔符加在末尾（latex/reST **两处同错**）、`\item` 参数是空格分隔不是花括号、`R_PEND` 悬垂导致标题识别时对时错、预读游标不还原吃掉一行。**方法论副产品：规范形夹具 = 编码器输出形状** —— 逐字节往返验「不丢信息」，归一化形状单独钉，两类判据分开写；往返不对称（`::` 移到独立行 / 编号归一化成 `1. ` / 列表符归一化成 `* ` / 块内空行不保留）逐条断言。另记两条语言坑：**`when` 守卫不支持 `or`**（只能嵌套）、**`Bool as I32` 恒得 0**；（bug.md §135）；**P0 第一项（往 L1-L3 收敛）**：新增 `json_escape`（28 格）后 PASS=198。3 份手写 JSON 转义收成 L2 一份 `fmt_json_esc_alloc` —— `lp_jesc`/`bh_jesc` 原是**逐字符完全相同的 40 行重复**（`diff` 过只差函数名），各变成一行；**第三处`cg_escaped_str` 刻意不换**（它是唯一真缺 `c<32` 转义的那份，但只经编译流水线到达、无导出读取口，现有门禁驱动串里没有任何需转义的字符 —— 改行为而无人验是纪律禁止的形状）。换之前发现三处**无任何字节级金标**，故先立门禁再换；另补 `hub_fmt_flow` 3b 档（`fmt_write_json_str` 的 `c<32 → \u00xx` 从没被验过，且挖出 `hi>=10` 那一档是**死代码**）；`fmt_itoa_alloc` 已换 7 处（jsonrpc×3 / p_key / w_key / b_arr_key / hub_http_num_str；另 2 处判定不换，形状不同）——**顺带读出一个真 bug**：JSON-RPC 负 id 只序列化成末位数字（`-123`→`3`、`-5`→`5`，负号都没了），根因是数位循环 `when tmp <= 0: break` 在负数上立刻退出、`digits` 停在 1，第一位数字正好落在先写好的 `-` 那一格；而 JSON-RPC 2.0 的 id 是 String/Number/NULL，**负 Number 在规范内**。先立门禁（红两条）再换（绿），注入把旧写法塞回去**红集精确只有那两条**；第三项逐行读只合并真正逐字符相同的那一对，新增 `file_read_line` 14 判线（CRLF 语义**用字节数验**——CR 是控制字符，印出来两档一模一样）（bug.md §128/§129） |
> | 突变脚本 | 13 个（改坏判据必须红，含「按构造量不出来」的诚实记账） |
> | 交叉验证 | 7 条（C 引导器与 BS 复刻**逐字节一致**）；`sema_cross` 全仓 420 文件 **fail=0**；LSP 走全语料诊断差分门 |
> | 联机传输 | http **9/9**、https **13/13**（mock，断网可重放） |
> | 统一内部表示 | **15 支格式**建同一枚 `HubIrModel`（9 document + 6 data） |
> | 代码规模 | L1 1,917 · L2 3,701 · L3 1,972 · **L4 41,765** · L5 2,083 · L6 16,279 · `core.bs` 360 |
> | 编译器 | C 引导器 5,817+3,151（**根信任**）；BS 侧复刻 8,835（差分交叉验证） |
> | 文档 | 14,300+ 行，含**缺陷账本 7,100+ 行**（逐断言 + 突变证据 + 不可测记账） |
>
> **一句话（自评）**：增量集中在四处——**诊断带改法**、**差分自举**、
> **对模型产出做代码级校验**、**账本与门禁自身可信度**；其余是称职的常规工程。
> 七条命题里只有一条（命题②「工作流 = 代码」）**近乎不可伪证**，
> 而整条依赖链压在它上面 —— 补法见 **§1.7**。逐条裁决见 **§1.5**。
>
> 本文件是体系入口总纲：先讲**为什么这么设计**（§一 范式），再讲**系统如何工作**
> （§二 全景 → §三 真相之源 Hub → §四 Agent → §五 GUI → §六 编译器），
> 然后以 **文档管道（doc pipe）** 为模板把「打开 → 解码 → IR → 查询/编辑 → 编码 → 保存」
> 全流程跑通一遍（§七），最后给出统一错误码、代码风格、门禁与扩展指引（§八～§十一）。
>
> 设计依据：[`AI编程范式.md`](AI编程范式.md)（范式重构的系统性设计文档）；
> 详细规范：[`hub.md`](hub.md) 与 `bootcompiler/lang_spec.md`；
> 子系统形状权威：[`L6-app/agent/README.md`](L6-app/agent/README.md)、
> [`L6-app/gui/README.md`](L6-app/gui/README.md)。

---

## 一、范式：为什么要有这个仓库

### 1.1 两套隐含假设

传统应用开发建立在「需求编码时确定 / 逻辑编译期写死 / 状态在客户端 / 人直接操作程序 /
改行为要发版 / **程序是主体**」这组假设上。它在确定性需求 + 人工操作的时代是合理的，
代价是程序越来越重。

AI 时代的假设换了一整排：需求在**运行时**才确定（用户说一句，意图才明确）、
逻辑由**模型动态决定**（prompt + 上下文 + 工具调用，而不是 if/else）、
状态在**服务端 / 会话**（客户端无状态）、
**agent 是主要「用户」**（人是发起者与验收者，不逐步骤操作）、
变化靠**数据更新**（改 prompt / 改模板 / 改 JSON，不发版）、
**模型是主体**，程序是它的执行环境。

| 维度 | 传统范式 | AI 范式 | 本仓库的落点 |
|---|---|---|---|
| 主体 | 程序 | 模型 / agent | `L6-app/agent/`（§四） |
| 行为定义 | 编译期写死 | 运行期生成 | HubIrModel + 三张分派表（§三） |
| 逻辑载体 | 代码 | prompt + 上下文 + 工具 | 四层 API 注入 + `prompt_build.bs` |
| 状态 | 客户端持有 | 服务端 / 会话持有 | `session.bs` / `.agent/**`；客户端零状态（§五） |
| 界面 | 人工设计、固定 | 模型选择 + 填充、动态 | A2UI 模板 + 单树替换（§五） |
| 变化方式 | 发版 | 数据更新 | 模板库 / 主题 / 图标 / 索引皆 JSON |
| 人的角色 | 操作者 | 发起者 + 验收者 | 产物验收 + 审批缝（§4.3） |

> **传统范式是编译期写死逻辑、运行期执行；AI 范式是运行期生成逻辑、编译期只提供原语和环境。**

### 1.2 核心命题：客户工作流 = 代码

客户的工作流本质上是一串可执行的操作序列：读输入、做变换、生成产物、校验、输出。
这串序列全部可以表示为代码——**客户不关心用什么语言写、怎么编译、在哪运行，
只关心产物是否符合要求**。

由此三条定位：

1. **BS 语言只有一个设计目标：提高大模型生成代码的成功率。**
   它不需要讨好人类程序员，它需要讨好大模型（§六）。
2. **编译器只是辅助工具**——从「语言实现主体」变成「大模型生成代码的校验器和执行器」：
   让生成的代码尽可能一次通过；通不过时，错误信息必须能让模型自我修正（§六）。
3. **GUI 只是辅助工具**——它是 **agent 状态的投影**，不是应用主体（§五）。

### 1.3 十一条设计原则 → 本仓库的哪一处

范式设计文档收尾列了十一条原则。这里逐条给出**它在代码里的落点**，
否则原则只是修辞（原则与落点对不上，就是要修的缺陷）：

| # | 原则 | 落点（可判的形状） |
|---|---|---|
| 1 | 客户工作流可转为代码执行，客户只为产物买单 | §七 doc 模板全流程 = 门禁 `doc_full_flow.bs`，产物逐字节可重放 |
| 2 | BS 语言唯一目的是提高生成成功率 | `bootcompiler/lang_spec.md`：无 if/while/for、只有 when/loop、代码风格唯一、显式偏移布局（§9.2） |
| 3 | 编译器只是辅助工具 | 诊断必须给改法（`tests/errors.sh` 10/10，§十）；错误信息回灌给模型（`tool_compile` 的 `--json-errors`） |
| 4 | Hub 是真相，agent 是主体，GUI 与编译器都是工具 | 唯一通货 `HubIrModel`（§三）；四/五动词是唯一对外行为（§4.1）；客户端不持状态（§5.2） |
| 5 | 界面是 agent 状态的投影，不是产品 | A2UI 单向：服务端下发树、客户端只画与回传事件（§五） |
| 6 | 正确性由 agent 保证、丰富度由模板库保证、演进由数据更新决定 | `ui_validate_tree` 六判是代码不是提示词；模板/主题/图标皆 JSON 数据（agent README §13.4） |
| 7 | 客户端保持极简，跨平台适配不增加新负担 | `BackendOps` 一层 host_api + 12 件控件闭集（§五） |
| 8 | 每一层都极简，每一层都解耦 | 六层依赖铁律：只能上向下 import，禁止反向与成环（§2.3） |
| 9 | 充分使用 hub 现有的数据结构和模块 | GUI 不引入 FreeType/stb，复用 `hub_truetype` + `hub_font_render` + `hub_gfx`（gui README §十四 G8） |
| 10 | 每个决策都问：它提高还是降低生成成功率 | `hub.md` §九点五裁决记录（A1 否决微调改走检索注入即此问的答案） |
| 11 | 每个工具都要问：它在为 agent 服务，还是喧宾夺主 | §八 扩展指引「未命中即失败、不落兜底」——工具不许自作主张 |

### 1.4 七条命题的依赖顺序：它们互相生成，不是并排的七条

七条命题若只是并排，它们就只是七条愿望。真正的判据是**它们能否互相生成**：

```
③ 生产力主体从人变为大模型            ← 唯一的根因级判断
      │ 生成
      ▼
② 用户工作流均可分解为代码             ← 于是「代码」的生产者要换人
      │ 生成
      ▼
④ 语言/编译器/LSP 都是大模型使用的工具  ← 于是语言要按「模型会不会写错」设计
      │ 生成
      ▼
⑤ Hub 是统一内部表示，承载模型产出      ← 于是必须有**一个**载体而不是一堆格式
      │ 生成
      ▼
⑥ agent 是核心，需长期稳定运行        ← 主体需要一个长期在线的身体
      │ 生成
      ▼
⑦ GUI 退化为展示壳与简单交互窗口       ← 主体需要一个可被观察的表面
      │ 生成
      ▼
① 这是一套完整体系，不是若干软件的组合  ← 七条共用同一套错误协议/门禁/账本
```

**这条链是本范式最强的一处内在一致性**：③ 不是修辞，它是 ④ 全部设计的**唯一**成因。
把「主体变了」换成「我们要做一个更好用的库」，④ 立刻塌成一堆口味偏好 ——
为什么没有 `if/while/for`？为什么布局要显式偏移？为什么要单一风格？
这三条都只能由「写代码的是模型」回答，不能由「写代码的是人」回答。

### 1.5 逐条裁决：哪条被证成了，哪条只在某个域成立，哪条还欠一刀

| 命题 | 裁决 | 可核对的凭据 | 欠的那一刀 |
|---|---|---|---|
| ① 完整体系、从头到尾的重构 | **成立，但有一个必须说出的例外** | 六层 + `core.bs`；扫描 **185 文件 / 185 干净 / 0 错误**；**139** 个离线门禁、13 个突变脚本、7 条交叉验证脚本；文档 14,000+ 行（含 **7,100+** 行缺陷账本） | **根信任仍是 C**：`bootcompiler/compiler.c` 5,817 行 + `bscc_runtime.h` 3,151 行。BS 侧编译器 8,835 行，但当前职责是**差分交叉验证**（`--emit-tokens` / `--emit-ast` / `--check` 的 stderr 与 rc 逐字节一致），不是产物生成者。自举脚手架是常规做法，但「从头到尾」这句话必须带这个尾巴 |
| ② 工作流均可分解为代码 | **在「可判定」这一侧成立；不可判定的一侧没有划界** | §七 doc 全流程＝`doc_full_flow` 等门禁，产物逐字节可重放 | **这条现在近乎不可伪证**，因而不可伪证的命题撑不起上面整条链。严谨写法是：「凡**可判定**的步骤都归约为代码；不可判定的判断留给模型，模型**只负责产出待判定的数据**」。那条界就是 `ui_validate_tree` / `tree_validate_plan` ——「校验要么真跑、要么不存在」 |
| ③ 主体从人变为大模型 | **成立，是唯一的根因判断** | 它的直接产物：无控制流关键字（写了就 E 诊断）、显式偏移、单一风格、**诊断必须带改法**（`tests/errors.sh` 10/10，每族都带「改法：」） | 无。这条是全仓库最扎实的一处 |
| ④ 语言/编译器/LSP 是模型使用的工具 | **三条全部成立，且 LSP 侧有比预期更硬的凭据** | 语言：`lang_spec.md` 2,118 行 + §9.2 风格唯一 + 布局纪律；工具面：`tool_compile` 的 `--json-errors` 回灌给模型；**LSP：`bslsp_corpus.py` 拿全仓库每一支 `.bs` + `tests/errors/` 的反例逐个 didOpen，断言它 `publishDiagnostics` 的路径/行/列/消息与 `bscc --check` **逐条相同**，并跨轮断言 RSS 平稳** | 无。补一句**写法**上的建议：`bs_lsp.bs` 只有 93 行，薄是**架构义**的（一个壳），但范式若要主张「LSP 是模型用的工具」，还该补一条**交互面**的门禁（悬停/跳转/补全给不给得对）——现在量的是「诊断一致性」，不是「编辑体验」 |
| ⑤ Hub 是统一内部表示 | **在「可被模型读写的域」已证成；在字节域与像素域刻意不成立** | **15 支格式**建同一枚 `HubIrModel`（9 document + **6** data），一个 kind 集、一套错误码 | 必须收窄措辞：图像 / 密码学 / 网络包 / GUI 帧 / agent 状态都**不走** `HubIrModel`，它们走 `HubSlice` 这枚三字段载体。准确说法是「**载体统一、载荷不解释**」——像素与字节域的统一在载体而非语义。这不是缺陷，但写成「统一内部表示」而不划界，就是一个撑不住的普适命题 |
| ⑥ agent 是核心、长期稳定运行 | **成立，且是投入最重的一处** | P0～P7 已落地；10 件工具 + `tool_guard`；会话/预算/取消/调度；常驻宿主；知识底座 ckb；三档基准。L6 16,279 行里 agent 占主体 | 「闭集大小是拍的」这条自己已认（12 件控件、8 件工具、6 格预算）。且 P8 只剩 **G6**（`agent_ui_page_roundtrip`）未落地 |
| ⑦ GUI 退化为展示壳 | **定位成立；与现状的观感冲突，但冲突可解** | 客户端零状态、单树替换、`BackendOps` 一张表、**闭集 12 件**——壳在**表**这一格是真的：`WidgetOps.measure/layout` 至今仍是 `gui_stub_noops3`（布局由中心求解器 `gui_layout` 统一做，`grow=fit` 回 -242） | 观感冲突在于：GUI 恰是**全库取证最密的一处**（`gui_render_headless` 二十四案逐区像素取证 `n minx miny maxx maxy sr sg sb sa`，另 9 张门禁）。像素级断言与「壳」相反。**解法不是改代码而是改措辞**：「壳」是**架构义**的（无状态、无业务逻辑、决策全在服务端），不是**范围义**的（代码少）。执行集中在中心求解器，正是范式最想要的那一格——§5 补一句即可 |

### 1.6 范式的真实增量：哪几处确实难，哪几处是常规工程

诚实的账，分两栏。**把常规工程说成创新会让整个范式失信**。

**真正难、且别处少见：**

1. **语言按「模型会不会写错」设计，且这个判据被做成可伪证的。**
   无控制流关键字、显式偏移、单一风格只是表象；真正锋利的是**诊断带改法**：
   `[E1005] 未定义的函数 'fe_from_bytes': … 幻影 API 改法: 检索确认实际函数名; 跨模块函数需先 import 其定义模块`。
   「告诉模型怎么修」和「告诉人哪里错了」是**两种不同的编译器产物**。10/10 诊断族都带改法。
2. **自举用差分交叉验证，而不是用信念。**
   7 条交叉脚本要求 C 编译器与 BS 复刻在**词法 token、AST、`--check` 的 stderr 与 rc 上逐字节一致**。
   这把「我们用 BS 写了个编译器」从声明变成了**差分测试**。本仓库做这件事的门槛很高。
3. **对模型产出做代码级校验，而不是提示词级请求。**
   `ui_validate_tree` 是代码；提示词里从不写「请你自查」。范式说「要么真跑、要么不存在」，
   这条被真的执行了。
4. **一条判据纪律（本轮用三个自己的错误换来的）**：
   **判据要能区分「按你要的方式失败」与「因为别的原因失败」** ——
   否则它测的根本不是它声称测的那件事，而一个测错对象的门禁**比没有门禁更贵**：
   它会让人以为这一格有人管。本轮三个实例（都让门禁先报绿、缺陷仍在，记在
   `bug.md §95.2`）：① 拿「末两轮差」当泄漏主判据，而泄漏样本每 50 轮稳定续上
   792 kB —— 该问「一直涨否」不是「涨得多否」；② 判据的被测源文件从未落盘，
   两侧都回「无法读取文件」rc=1，而「拒绝非法输入」与「读不到文件」退出码一样；
   ③ 用 `timeout` 包着编译器，而它把子进程的**信号死翻译成自己的退出码**，
   于是「编译器崩了」长得像「编译器正常拒绝」。
5. **缺陷账本是一等公民。** 6,713 行，逐断言的表、突变证据、以及**「按构造量不出来」的诚实记账**
   （含可证的两条：base64 的 B1/B4、bson 的 D3）。这类账本罕见且真的有用。
5. **门禁自己的可信度被当成对象来审。** 本会话查出 `run.sh` 里一个 `continue`
   让 168 个案中的 57 个**一次也没跑过**，而收尾仍读「PASS=111 FAIL=0」——
   于是改成**报出跳过数并区分「欠金标」与「本就是探针」**（§10.4）。

**常规工程（必要，但不必声称创新）：**

- 六层分层 + 依赖铁律（行业标准，本仓库的增量是**机器检查**：扫描 174 文件、**174 干净、0 错误**）
- C 作目标 + libtcc JIT + 外部 AOT 工具链（标准编译器构造）
- JSON 作数据驱动扩展面（主题/图标/模板皆 JSON = 按数据插件，标准做法）
- 「agent + 工具」（标准）
- 「GUI 作薄客户端」（标准）

**结论：增量集中在错误协议、差分自举、对模型产出的代码级校验、以及账本这四处；
其余是称职的常规工程。** 这个分布是健康的——一个体系的地基必须是常规的，
它的价值才在承重结构上。

**而差分自举有一个已量到的天花板**（`ARCH_REVIEW.md` §3.1）：它**抓「两边不一样」**，
**抓不到「两边一起错」**。本轮补的 `tests/spec.sh` 就是补那一半 ——
它让两侧**各自对上规范**。

**两轮共抓到 3 处两侧一致地违反规范，差分门禁一条都抓不到**：

| 规范 | 规范说的 | 两侧实测 | 状态 |
|---|---|---|---|
| §11.1 | 常量表达式溢出 = 编译期错误 | `2147483647 * 2` 静默折成 **`-2`** | 已修 `[E1019]` |
| §11.2 | 常量表达式除零 = 编译期错误 | `1 / 0` 静默折成 **`0`** | 已修 `[E1025]` |
| **§17.4-1** | 「`&p` / `p as Ptr` 得到的是**副本地址**」＋「偏移写与字段名写**结果一致**」 | `p as Ptr` 指向**调用方那个对象**（绕过入口副本），出口写回**静默覆盖**通过它做的修改 → `cast a=77 b=88`（调用方原封不动） | **红着钉住**，**13 处生产代码已是同一形态**（`bug.md` §82） |

**而两族门禁是互补的，任何一族单独都会漏**（`bug.md` §82.4）：落 E1019 时我在 BS 侧
漏了运算符参数，`16777216 - 4096` 被按乘法误判溢出，于是 `bscc` 放行而 `bshost` 报错 ——
`scan.sh` 抓到（`clean=168 total_errors=6`），而 `spec.sh` **全绿没抓到**
（它判「各自对上规范」，管不了两侧互不一致）。反向已实证三次（上面那三条）。

**首跑还抓到了我自己一条假断言**（`bug.md` §79.5，比那两条更值钱）：
我把 §11.3 的「**变量**移位量 → **运行期** trap」记成了「SIGSEGV」，
而那一行 `dumped core` **`abort()` 也打** —— 实测 `exit=134` = SIGABRT，
两侧生成 C 里**都有规范要求的那格守卫**，功能早就在那里。
根因是**判据的类型**跟着「我以为会怎么错」走：我给它写了 `.err`（编译期错误），
等于要求一个按规范在运行期 trap 的编译器**提前编译失败**。
所以这套件现在有**三档判据**（`.out` / `.err` / `.trap`），
**类型必须逐条对着规范那句话定**。

### 1.7 范式最需要补的一刀：命题②的界

上面七条里，**只有②近乎不可伪证**，而整条依赖链压在它上面。这不是措辞问题：

- 若②按字面理解（「均可」），那么「凡不能归约为代码的东西」这一集合没有名字，
  而**没有名字的东西无法被工程管理**——它会渗进实现，变成「这里要人工判断一下」。
- 收窄成「凡**可判定**的归约为代码；不可判定的交给模型，模型只产出待判定的数据」之后，
  那个集合立刻有了名字与形状：**它就是「可判定的代码判定」的补集**，
  而本仓库已经有一整族这样的判定器（`ui_validate_tree` / `tree_validate_plan` /
  `hub_rpc` 的码族 / `errors.sh` 的十族）。
- 一旦这么说出来，「校验要么真跑、要么不存在」就不再是一句原则，
  而是**「把不可判定的部分压缩到最小」这一目标的可测形式**。

这一刀值得现在补，因为它改变的是**验收标准**，不是措辞。

**这一轮补上的三处硬缺口**（2026-09-29 审查，详见 [`ARCH_REVIEW.md`](ARCH_REVIEW.md)）：

1. **范式的核心指标没有任何自动化测量** —— `bench.sh` 三档里**进门禁的两档全是 mock**
   （mock 档的「模型」是 `agent_bench.bs:83` 一段写死的 JSON），**唯一有真模型的 live 档
   缺 env 就跳过且不判失败**。所以「BS 语言为生成成功率服务」这句话目前**不可证伪**。
2. **同一份语言有两份实现**（C 引导器 9,192 行 + BS 前端 6,444 + BS 后端 2,647 = 18,283 行），
   耦合它们的**只有 7 条差分脚本**；而 `lang_spec.md` 的 **63 个代码块一次也没被执行**，
   以规范为判据的门禁**零个**。**差分抓「不一致」，抓不到「两边一起错」。**
3. ~~**「长期稳定运行」落在唯一没有 soak 门禁的子系统上**~~ —— **2026-09-30 已补齐**：
   新建 `tests/agent_soak.py`（真驱动 `bin/bsagent` 的 stdio 循环采 `/proc/<pid>/status`），
   补的就是 `bug.md §80.2` 记的那笔账「agent 侧 RSS 收敛门禁**从来没建立过**」。
   它第一次跑就**报红**：宿主 arena 循环体不复位，2000 轮 RSS 3 MB→36 MB 单调爬升、
   每 50 轮 +792 kB 永不收敛（必然撞 16 MB arena 上限 abort）。修法是循环体每帧
   `hub_arena_reset()`，**修后 2000 轮 RSS 恒定 2320 kB、四十档零漂移**。

第 1 条是本范式**最要紧的**方向性风险：**指标没在量，方向就不可证伪**。
最高性价比的修法是**把 live 档变成进门禁的档**（`ARCH_REVIEW.md` §5.1）。

---

## 二、体系全景

### 2.1 架构全景（谁操作谁）

```
                    ┌──────────────────────────────┐
                    │           Agent（核心）        │
                    │  读 / 改 / 生成 / 建立关系      │
                    └──────────────┬───────────────┘
                                   │ 操作
                                   ▼
                    ┌──────────────────────────────┐
                    │      文档 Hub（统一内部表示）   │
                    │  文本 / 结构 / 代码 / 表格 /   │
                    │  图表 / UI 树 / 关系 / 元数据   │
                    └──────┬────────────────┬──────┘
                           │ 编解码          │ 投影
                           ▼                ▼
              ┌────────────────────┐  ┌──────────────────┐
              │  外部文档格式        │  │  GUI（辅助工具）   │
              │  docx/md/json/代码  │  │  展示 agent 状态  │
              │  表格/图表/...      │  │  接收简单交互      │
              └────────────────────┘  └──────────────────┘
```

**Hub 是真相，agent 是主体，GUI 和编译器都是工具。**

### 2.2 客户工作流的执行路径

```
客户工作流（一段可执行的操作序列）
    ▼
BS 代码  ◀── 大模型生成（成功率是核心指标）
    │
    │  编译器（辅助工具）
    ▼
C 代码（可移植 IR，受控有限子集）
    ├──▶ libtcc JIT（内存执行）      ← bin/bshost --run / --jit
    └──▶ 外部工具链 AOT（交叉编译）   ← Win / Mac / Android / 鸿蒙
    ▼
产物（文档、程序、界面、报告……）
    ▼
客户检查：产物是否符合要求（能自动判的就进门禁，见 §十）
```

### 2.3 六层架构

```
L6  app       应用层     agent（智能体四/五动词·工具·ACP·宿主） · compiler（bshost/bslsp 宿主与 JSON 配置） · gui（投影壳，形状已定）
L5  pipe      管道层     doc_pipe · render_pipe · net_pipe · compile_pipe · lsp_pipe   ← 三支柱
L4  domain    领域层     codec/document · codec/data · network · media · document · system · font · compiler（自举前端）· gui（**8 模块已落地**）…
L3  interact  交互层     message · event · command · rpc · pipeline · statemachine · scheduler …
L2  structure 结构层     slice · map · intmap · set · tree · table · buffer · **hub_ir（统一内部表示）** · hub_fmt（双遍式格式化）…
L1  base      基础层     header · value · ref · handle · ptr · text · slot · **hub_fn（回调载体）** …
core.bs                类型段位、HubHeader、根类型
```

**依赖铁律**：只能上层 import 下层（L6 → L5 → L4 → L3 → L2 → L1），禁止反向与成环。
同层允许有限组合（L3 的 HubRPC 复用 HubMessage），不许成环。

**层索引**：每一层目录都有一份 `README.md`（该层有什么、怎么用、往哪儿扩）。应用层另有
两份**形状权威**——`L6-app/README.md` 是层索引（谁是主体、唯一接缝、扩展动作），
`L6-app/agent/README.md` 与 `L6-app/gui/README.md` 各写 A2UI 帧契约的一半。

### 2.4 各层定位

| 层 | 传统定位 | BS 体系定位 |
|---|---|---|
| 语言 | 程序员表达工具 | 大模型生成目标（§六） |
| 编译器 | 语言实现主体 | 辅助工具：校验 + 执行（§六） |
| C 代码 | 目标代码 | **可移植 IR**（§6.2） |
| GUI | 应用主体 | agent 状态投影（§五） |
| agent | 功能模块 | **体系核心**（§四） |
| 客户 | 操作者 | 产物验收者（§1.2） |

---

## 三、真相之源：Hub 与「一棵树 × 三张表」

所有网络协议、所有文档格式、所有渲染目标（含 UI 树），本质上都是同一条生命周期套在同一棵树上：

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
| FLOAT | 3 | 浮点 | 信封 | | `HubIrModel{arena, root}`，`header.type = HUB_IR_MODEL(24)` 自判别 |
| BOOL | 4 | 布尔 | | | |
| SEQ | 5 | 有序序列 | | | |
| MAP | 6 | 映射（子须为 PAIR） | | | |

**Hub 是 agent 的工作台**：模型的产物（BS 代码、文档、UI 树、数据）都放在 Hub 里，
agent 在其中读写、修改、建立关系；编译器是「把 BS 代码变成可执行产物」的一个工具，
GUI 是「把 agent 状态投影成界面」的一个工具。

**表达力自检**（范式 §4.2 五条要求逐条对号）：
① 八种 kind + tag 信封承载文本/结构/代码/表格/UI 树/元数据；② 编解码器可插拔（§十一）；
③ 稳定句柄 `U64`（带世代）可寻址、可 diff、编辑日志可增量回放；④ 关系载体 = PAIR/SEQ 子链
+ `@related` 头注释 + `ckb` 的 import 图（§4.4 L2）；⑤ 视图是投影不是真相（§五）。

---

## 四、Agent：体系的核心（**已落地**）

> 形状权威：[`L6-app/agent/README.md`](L6-app/agent/README.md)。本节只给全景与索引。

### 4.1 对外只有动词

| 动词 | 走向 | 底层 | 状态 |
|------|------|------|------|
| `agent_read(a, 源文本, 格式)` | 文档管道入 | doc_pipe parse → 模型句柄写入会话上下文 | 已落地 |
| `agent_edit(模型, 句柄, 新文本)` | IR 原语 | `ir_set_text`（返回编辑日志条数） | 已落地 |
| `agent_render(模型, 目标, out)` | 渲染管道出 | `render_pipe_model_emit` | 已落地 |
| `agent_send_model(模型, 协议, 管道)` | 网络管道出 | `json_encode` → `net_conn_send` | 已落地 |
| `agent_show(会话, 模板 id, 槽填充, out)` | A2UI 投影出 | 模板 `build_fn` → `ui_validate_tree` → render_pipe `"a2ui"` | **已落地**（`ui_page.bs`，门禁 `agent_ui_show`） |
| `agent_progress(流, cfg)` | agent 动态投影 | `OrchCfg` 八组计数 → progress 帧（合并窗口） | **待落地**（P5） |

Agent 不接触裸文本与裸 socket；一切能力都是「查表 → 调表里的函数 → 翻错误码」。

### 4.2 已落地的八件子系统件（要点）

| 件 | 一句话 | 权威节 |
|---|---|---|
| 八件工具（read/write/edit/bash/compile/api_lookup/api_detail/plan） | 唯一挂载点 `tools/registry.bs`，带 JSON schema + risk + approval | agent README §四 |
| `tool_guard` | **全库唯一**工具调用路径：查表→enabled→预算→红线→审批→执行→截断，七环一条路 | §六 |
| 三条保护红线 | 禁改 `tests/expected/**`、`bootcompiler/**`、放宽门禁/守卫自身——**用代码而非提示词约束模型** | §六 |
| `LoopBudget` | 六格额度（turns/compiles/tools/tokens/wall/gate）唯一削减点 `budget_charge`；超额读数不夹回 | §3.2 |
| 任务树 + 计划硬校验 | 申报→校验→带理由退回→再退回即降级，四步全在代码；证据推进、失败沿依赖传播 | §七 |
| 知识底座 ckb | 索引 / L0 能力地图 / L1 两件检索 / L2 import 图预取 / L3 编译器兜底 | §十 |
| `session` + `AgentHost` | 确定性 JSON 落盘、裁剪保首尾、身份白名单；JSON-RPC 宿主五方法 + 反向审批；非单例（多宿主交错） | §3.3 / §3.7 |
| `prompt_build` | 系统提示 = 骨架 + 账户工作区 + L0 地图 + L2 预取 + 画像规则 + 任务树段，就地改写链首 system 行 | §3.6 |

### 4.3 协议与部署形态

- **ACP**（agent ↔ GUI、agent ↔ agent）：进程内 HubMessage，7 个子类型（CONNECT/REQUEST/RESPONSE/EVENT/CANCEL/DISCONNECT…）。
- **A2UI**（agent ↔ GUI 传 UI 树）：一行一帧 JSON，**复用 `rpc_frame.bs` 的换行分帧**，不另立帧层。
- **JSON**：控件树、图标库、模板、配置的载体格式。
- **部署**：GUI 是客户端；agent 可驻服务器，也可驻本地（`host_serve_stdio` / TCP 同一份代码）。
- 方法集现状：`initialize` / `session/new` / `session/prompt` / `session/cancel` / `session/permission`；
  界面投影要再加 `ui/show`（服务端反向请求）与 `ui/event`（客户端通知）——**未落地**。

### 4.4 与 GUI 的唯一接缝

两份 README **只在 A2UI 帧契约一处握手**（gui README §六 ↔ agent README §十三）。
两侧各自落地时必须同期将同一帧文本喂给同一编码器比对，
**单独落地任何一侧都不算完成**（否则「接缝」只是两份各写各的文档）。

---

## 五、GUI：agent 状态的投影（**渲染已落地且是全库取证最密的一处；P8 投影只剩 G6**）

> 形状权威：[`L6-app/gui/README.md`](L6-app/gui/README.md)（视图布局、三张表、Schema、错误码、门禁）。
> `L6-app/gui/` 只有 `gui_window.bs` 一个文件，**形状在 `L4-domain/gui/`（8 个模块）**——
> 这一分法本身就是本范式的一个可判后果：**壳要薄，所以壳里没有逻辑，只有窗口与热加载回环**。
> 渲染链路已落地并有 10 张门禁（`gui_render_headless` 二十四案逐区像素取证是全库最密的一处），
> 所以下面这一节讲的不是「将来要做什么」，而是「为什么它可以这么薄，以及薄在哪一格」。

### 5.1 职责变窄，不是变简单

AI 时代的 GUI **退化为一个展示壳**：展示 agent 的动态，并进行一些简单交互。
复杂的东西（布局求解、状态、逻辑、业务）上移到服务器，客户端只保留「渲染 + 事件」这一最薄的核心。

### 5.2 三层与单树替换

| 层级 | 职责（唯一） | 位置 |
|---|---|---|
| **app** | 字体加载与三级缓存、主题、图标库、配置、主窗口创建/消息派发/销毁 | `L6-app/gui/gui_app.bs` |
| **mainwindow** | 动态创建控件树（JSON）、整树替换、焦点与命中、转发消息 | `gui_window.bs` |
| **widget** | 全部自绘（零原生控件） | `L4-domain/gui/gui_widget.bs` + 各控件 |

```
每个控件在 image 上自绘  ──bitblt──▶  上层控件  ──bitblt──▶  主窗口表面  ──present──▶ 平台后端
```

- 控件镶嵌在**布局**中，位置和大小只由布局求解结果决定；
- 外观**不硬编码**，颜色/间距/圆角/字号一律来自**主题**（`resource/themes/*.json`）；
- 图标采用 **`resource/` 下 JSON 格式的图标库**，运行期只贴不自绘。

客户端永远只持有**一棵当前页面的 UI 树**：切页 = 整树替换、热加载 = 替换重绘、推送 = 同一代码路径。
**没有路由、没有页面栈、没有导航器**——页面栈归服务端（`UiPage` 链，agent README §13.8）。

### 5.3 模板机制（界面正确性的来源）

```
预置页面模板库 ──agent 选择──▶ 页面模板 ──agent 填充──▶ 具体 UI 树 ──▶ 客户端绘制
                                                                    │
                                                       需要回传时 ◀──┘
```

agent 只管语义（选哪个页面、填什么内容、绑定什么事件），**结构由模板保证**，
畸形树出不了服务端（`ui_validate_tree` 六判是代码，agent README §13.4）；
客户端仍兜底一次（未注册控件类型 → 整帧拒收 `GUI_ERR_KIND`，绝不画兜底控件）。
模板可组合、可嵌套子模板，深度 ≤ 6。

### 5.4 首批控件（12 件闭集，`WIDGET_MAX = 16`）

单行/多行输入框（登录、输入需求）· 图像（logo）· 多页面（页面控制）· 标签 ·
一组单选 / 多选（方案选择）· 按钮（触发动作）· 可变高度自绘项目列表（会话历史）·
折叠容器（分组收纳）· 进度条（展示 agent 动态）· 结果表。**表外控件不存在。**

### 5.5 平台适配边界

语言跨平台、输出的 C 跨平台，平台差异压缩到 `host_api` 一层——
本层写成 `BackendOps` 表的四件事：**开窗口、给表面、转事件、提交帧**。
桌面走 X11 / Win32（既有裸 extern 的 .bs 封装），移动端（Android / 鸿蒙）各写一套薄适配（表加行）。
`"headless"` 是这张表的**正式一行**：内存表面 + 事件注入 + 帧缓冲落期望文件——
它是「GUI 是投影」这句话第一次能被机器判定的原因（gui README §十二 P2、§十三）。

### 5.6 核心难点不在渲染，在字体排版

渲染底座已齐（`hub_image` / `hub_image_fx` 的 bitblt / `hub_gfx` 裁剪栈 / `hub_gpath` 圆角描边 /
`hub_layer` z 序 / `hub_truetype` + `hub_font_render` 定点光栅与字形缓存）。
**缺的是排版**：换行与行盒已落地（`L4-domain/font/hub_text_wrap.bs`，门禁 `gui_text_wrap`），把行盒装进框也已落地（`L4-domain/gui/gui_text.bs`：对齐 / 按框高裁行 / 省略号回退，门禁 `gui_text_layout`），把一棵树装进框也已落地（`L4-domain/gui/gui_layout.bs`：前序盒数组 + 后序绘制链，溢出是状态、量不出就出声，门禁 `gui_layout`），一个码点归哪一档也已落地（`L4-domain/gui/gui_fontset.bs`：同尺度收档 + 首中即止 + 占位不算覆盖 + `settle` 独占 -252，门禁 `gui_fontset`），**把一棵算好盒的树画到一块像素上也已落地**（`L4-domain/gui/gui_surface.bs` 1001：自有像素 + 本帧现场 + 前序走树，`label`/`progress`/`button`/`pages`/`input_line`/`input_multi`/`list_rows`/`collapse`/`table_view`/`radio_group`/`check_group` 十一件真自绘 —— 正文那条腿只有一份（`gui_glyph_text`，label / button / input_line / input_multi 四件共用），脸与描边那一对也只有一份（`gui_face_paint`，button、pages、list_rows、collapse、table_view 五件共用），button 第一次把脸（`bg`）、描边（`border`）、字（`fg`）叠在同一个盒上，`pages` 第一次让容器自己铺底（父子同树的「前序」从此可判：把下钻改成后序，父就把子擦掉），`list_rows` 第一次让容器**不只铺底**（行分隔线的三格 —— 子盒顶 / 可绘区 / `border_w`+`border` —— 全有产地，而行高数组、滚动偏移、回收窗口还在 `impl` 里没产地，所以「可变高度」与「滚动」今天不画），`collapse` 是第三件会画的容器（它多画的那件事是**盒顶那一行标题**：把可绘区收成 `line_px` 一行，「父的字在上、子的墨在下」这条不重叠才第一次可判，且**父不代子画一个字**；展开位图无产地，所以一枚恒定的三角也不画），`table_view` 是第四件会画的容器、也是这一表里唯一一件二维的（它多画的那件事是**列线**：位置取子盒的 `box_x`、高取这张子盒自己的高，两格都由布局写进控件；**只画列线不画行线** —— 行线那条腿在 `list_rows`，两件各画一轴；列宽数组没有产地，所以既不按子数等分、也不按可绘区缩进），`radio_group`/`check_group` 是第五、第六件会画的容器，也是这一表里**第一次把「选项」接到产地**的两件（接的是子链而不是新格键：选中态早有产地 —— 帧里的 `v` 整数进 `Widget.value`，缺的只有选项文本，所以产地侧的改动就是容器表那两行；标记压在子盒左沿之外、右沿正贴住那条左边线，**序号跟文档序不跟可见序**，形状分岔只取 `kind` 这一格、不开布尔参数，位图只有 64 位 —— 第 65 项出 -217 且判在铺脸之前），剩下一件（`image`）逐件回 -212，且它要画的那件事今天连产地都没有；`input_line` 交出的口径是「单行在帧里没有产地，只能由绘制层把可绘区收成一行兑现」，且它不铺脸（底归容器），`input_multi` 交出的口径是「行数有产地（`s.rows`），但它赢不过盒」—— 两把尺取小；图集的生产者与落色在 `font/hub_font_bake.bs` / `font/hub_font_draw.bs`，门禁 `gui_render_headless` 逐字节 22 案 / 113 靶（112 灭 + 1 靶的落点是语言自己的移位陷阱，见 bug.md §55.6））；`gui_layout` 读的那张前序规格表也有产地了（`gui/gui_frame.bs` §七 `gui_frame_specs`：帧里的 `l` 六键 → 一行一节点，判在建树之前，门禁 `gui_frame_tree` 案 10）；仍欠字形缓存淘汰，以及把回退链接进换行与盒求解；窗口层尚无 .bs 封装、无剪贴板、无脏矩形。
缺口与「归谁补」逐条记在 gui README §十 的请求单——**不许在 GUI 层绕过自己的下层**（§十末句）。

---

## 六、语言与编译器：辅助工具的正确姿势

### 6.1 BS 语言的定位与五条设计原则

传统语言追求程序员效率 / 性能 / 生态，特性越多越好，允许歧义，风格多样，靠人 review；
BS 语言反过来：**语法简单规整可预测、特性最少化、禁止歧义、代码风格唯一、由大模型写、靠编译+校验+测试审查。**

1. **语法简单、规整、可预测**——减少生成时的歧义；
2. **特性最少化**——每个特性都要问「它提高还是降低生成成功率」；
3. **错误处理显式、结构化**——便于模型自我修正；
4. **代码风格唯一**——不留「选择风格」的空间；
5. **专为特定领域设计**——不做通用语言，只做能可靠生成的语言。

规范正文：`bootcompiler/lang_spec.md`（干净版 `lang_spec.clean.md`）；
§9.2 的惯用法库与本文件 §九 同源，**冲突以规范为准**。

### 6.2 编译路径与 C 子集纪律

```
DSL 源码 ──▶ 自研编译器 ──▶ C 代码 ──┬──▶ libtcc JIT（内存编译执行）
                                      └──▶ 外部工具链 AOT（交叉编译）
```

生成的 C 是**受控的有限子集**，可支持 Win / Mac / Android，甚至鸿蒙；
平台相关能力全走 `host_api` 抽象，生成的 C 不 include 平台头文件。五条纪律：
① 明确的「允许清单」；② 新增特性必须双路径验证（libtcc + 多平台 GCC/Clang）；
③ 不让 C 子集膨胀；④ 生成代码不依赖平台头文件；⑤ `host_api` 不泄露平台细节，接口用纯 C 类型。

CI 覆盖：libtcc（JIT）· 本地 GCC · mingw-w64 · NDK clang · 鸿蒙 clang——**任何一边失败都是 bug**。

### 6.3 系统构成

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
bash tests/scan.sh                     # 全库静态扫描基线
bash tests/name_uniq.sh                # BS 无命名空间：每个文件 import 闭包内顶层函数名不许重名
bash tests/agent_http_roundtrip.sh     # LLM 传输联机：127.0.0.1 mock 跑 HTTP 往返（需 python3，独立于 run.sh）
bash tests/agent_https_roundtrip.sh    # LLM 传输联机：同一 mock 走 TLS 1.2（交叉证书 + 真握手 + 记录层）
bash tests/lexer_cross.sh              # 词法交叉：C 词法器 vs L4-domain/compiler/lexer.bs（逐字节一致）
bash tests/parser_cross.sh             # 语法交叉：C 语法器 vs L4-domain/compiler/parser.bs（逐字节一致）
bash tests/sema_cross.sh               # 语义交叉：bscc --check vs bs 语义器（全仓 .bs 逐字节一致）
bash tests/codegen_cross.sh            # 代码生成交叉：bscc --emit-c vs bs 代码生成器
bash tests/compile_pipe_cross.sh       # 编译管道交叉：L5 管道全流程
bash tests/fixed_point.sh              # 引导器自举定点（bscc 版）
bash tests/bshost_cross.sh             # 主力交叉：check + emit-c + 运行（exe 路径 vs jit 路径）三路逐字节一致
bash tests/bshost_failmodes.sh         # 坏输入差分：不存在/目录/设备文件作源或导入 + 阶段失败具名 + 宿主不死
bash tests/bshost_fixed_point.sh       # 主力定点：bshost 重建 bshost/bslsp → 定点 + 冒烟
bash tests/bshost_only_rebuild.sh      # 仅用 bshost 可复现重建全部交付二进制（bshost/bslsp/bsagent/bsclientgui 四件，不调 bscc）
bash tests/bench.sh                    # 三档基准（write / change / review；--live 才打真端点）
python3 tests/bshost_serve_cross.py bin/bshost # 长驻 --serve: 帧/JSON 合法性 + 诊断逐条对 bscc + jit 折叠常量 + RSS 收敛
python3 tests/bslsp_corpus.py bin/bslsp  # LSP 全语料诊断交叉 + 三轮 RSS 收敛（长跑零泄漏）
```

---

## 七、模板全流程：以 doc 管线为例

### 7.1 流程图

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

### 7.2 一次完整的「打开 → 解码 → 查询 → 编辑 → 编码 → 保存」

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
   L6 的 `agent_read / agent_edit / agent_render / agent_send_model` 就是这套骨架的动词化，
   **`agent_show`（§五之 5.3）也将是**——UI 树同为一棵 IR，投影同为一个编码出口。

### 7.3 上层视角（四动词 = doc 模板的收口）

见 §4.1 表：每个动词恰接一根支柱，动词层只做守卫 + 错误码映射（`agent_verbs.bs`）。

---

## 八、统一错误码约定

各家族共用同一套**符号语义**，调用方只需记一条规则：

> **0 = 成功；正数 = 特殊但非错误（如"跳过本阶段"）；负数 = 失败，且码按阶段专属。**

| 家族 | 成功 | 跳过 | 阶段专属失败 |
|------|------|------|--------------|
| 文档 `DOC_ERR_*` | `OK = 0` | `SKIP = 1` | `OPEN=-1 · VALIDATE=-2 · PARSE=-3 · CONVERT=-4 · EXPORT=-5 · NOT_OPENED=-6 · BIND=-7` |
| 网络 `NET_ERR_*` | `OK = 0` | `SKIP = 1` | `CONNECT=-1 · AUTH=-2 · HANDSHAKE=-3 · NOT_CONNECTED=-4 · SEND=-5 · RECV=-6 · BIND=-7` |
| 渲染 `RENDER_ERR_*` | `OK = 0` | — | `TARGET=-1 · ARG=-2 · UNSUPPORTED=-3`（在册未实现要**显式**报，不静默） |
| 动词 `AGENT_ERR_*` | `OK = 0` | — | `ARG=-1 · FORMAT=-2 · PARSE=-3 · TARGET=-4 · NOPIPE=-5 · SEND=-6` |
| 界面（客户端）`GUI_ERR_*` / `A2UI_ERR_*` / `LAY_ERR_*` / `TEXT_ERR_*` | `OK = 0` | `A2UI_ERR_REV_STALE = 1`（帧版本回退 → 忽略整帧，不算错） | gui README §七（-201.. / -221.. / -241.. / -251..） |
| 界面（服务端）`TPL_ERR_*` / `UI_ERR_*` | `OK = 0` | — | agent README §五（-231..-237 / -261..-263） |
| 智能体其余各族 | `OK = 0` | — | `TOOL_ · GUARD_ · BUDGET_ · PATH_ · TOOL_EDIT_ · LLM_ · CMP_ · ORCH_ · SESS_ · HOST_ · RPC_ · TREE_ · PLAN_ · CKB_ · PB_ · MEM_ · PRF_`，共 17 族，见 agent README §五 |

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
3. 码一律 `const` 命名导出（`NET_ERR_RECV` 而不是 `-6`），窄用途常量按风格加类型（见 §9.7）。
4. **段位互斥是硬要求**：一个整数码不带族字段，两族共用 -1 就让对端无法归责。
   新增错误码前**先查全库占用**（上表所有节 + `grep -rn '_ERR_' core.bs L*/ `）。
   `RPC_*`（-32700..-32600）是唯一例外，因为那是 JSON-RPC 2.0 定死的线上含义。
5. 负码在出口要翻成**模型/人下一步能照做的句子**（`tool_take_reason` / `gui_take_reason`），
   不带可执行改法的错误等于让内循环空转一轮。

---

## 九、代码风格规范

> 本节五条核心惯用法已收口为语言规范条款：`bootcompiler/lang_spec.md` §19「惯用法库」（精简版 §18），冲突以规范为准。

### 9.1 文件头（每个 .bs 必带，AI 友好注释）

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

**头注释是 L0/L1/L2 三层 API 注入的原料**（agent README §十）——不写头注释，模型就查不到这个模块。

### 9.2 布局：显式偏移，同址入 union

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

### 9.3 控制流：只有 when / loop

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

### 9.4 回调：只住视图的 typed fn 字段（E1046）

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
`*(x as *View).field` 直接取，须先拷贝为局部值。**回调永不返回视图结构体**（bug.md §3.4）。

### 9.5 注册表惯用法（新增格式/协议/目标/控件的标准动作）

```
let G_XXX_OPS: Ptr = 0            # 单例表
fn xxx_ops_load()                 # 一次性构建：ptr_calloc(行数, ROW_SIZE) + 逐行全字段 brace-init
fn xxx_find_ops(key: Ptr) -> Ptr  # 唯一查找点：命中=行指针，未命中=0（调用方出专属错误码）
```

### 9.6 出参：堆 out 单元

函数要「返回一段文本/一个结构」时，签名取 `out: Ptr`（8 字节堆单元），
把结果指针写进该单元（`*(out as *Ptr) = s.data`）；调用方 `ptr_calloc(1, 8)` 接。
不用栈地址出参、不借用函数内存在返回后继续有效。

### 9.7 常量：窄类型注册

只与 `U8/U16` 字段比较的常量按类型声明，比较处免 `as`：

```bs
const DOC_PIPE_NEW: U8 = 0        # 好：与 state: U8 字段比较免转型
const NET_ERR_OK = 0              # 参与 I32 返回值的错误码保持默认 I32
```

### 9.8 注释与命名

- 注释写「为什么/契约/算法要点」，不复述代码；每个模块头部有编号章节线（`# 一、……`）。
- 函数前缀 = 模块家族：`hub_*`（L1–L4 基础/领域）、`doc_pipe_*` / `net_conn_*` / `render_pipe_*`（L5）、
  `agent_*` / `tpl_*`（L6 agent）、`widget_*` / `gui_*` / `backend_*`（GUI，见 gui README）。
  内部辅助前缀同族 + 不导出约定（`__ir_at` 双下划线 = 模块内私有）。
- 字符串比较用 `hub_str_eq`；切片操作用 `slice_*`，不手写 memcpy 循环。

---

## 十、测试与门禁

- **门禁用例**：`tests/cases/<name>.bs` + `tests/expected/<name>.out`（stdout 逐字节相等）才算入 `run.sh`；
  当前基线 **PASS=158 FAIL=0**（2026-10-07 实测）。全离线不出网；`agent_loop_min` 例外地**真起子进程编译**
  （`bin/bscc`，无网络），期望文件只落判定码、不落诊断正文，故编译器改版不牵连本例。
  §7.2 的全流程走查即门禁 `doc_full_flow.bs`：含磁盘读入/落盘、IR 查询编辑与日志计数、
  持久化回读、以及逐码对号的异常路径。
- **诊断质量**：`tests/errors.sh` 10/10——报错必须给出改法，不许裸 `type mismatch`。
  这条不是体验问题：诊断文字是模型自我修正的**唯一输入**（§六 核心指标之二）。
- **全库扫描**：`tests/scan.sh` 基线不增长——实测 **`total_errors=0`**、`files=clean=180`（`files`/`clean` 随新增文件同步增长，判据是**错误总数 = 0**）。
  那 48 个幻影 API 错（`fe_*` 有限域 / `cryp_*` / `gcm_ghash`，两个文件共 1,179 行，**无任何模块 import**）
  已挪进 `L4-domain/network/_unimplemented/`，由 `scan.sh` 显式跳过并在那一层的 README 里写明补齐条件；
  **理由是判据不能被一个能力缺口写成基线**（bug.md §78.17）。
  扫描目录含 `L6-app`。
- **顶层函数重名**：`tests/name_uniq.sh`，判据是**每个文件的 import 闭包内，同一顶层函数名
  只能被一个文件声明**——BS 没有命名空间，闭包里出现两个同名声明时后者遮蔽前者，
  于是类型不同的同名函数会在**我没碰过的调用点**报类型错（bug.md §101：这一类红过 10 个用例）。
  不是「全库不许重名」（各用例各写各的 `c1`/`b2i` 是常态，全库重名几百处），
  而「同一闭包里不许有两个声明」——遮蔽只在这时候才发生。
  另：**新加一个模块后要重跑全量扫描**，只 `--check` 自己改过的文件不够（§101 我漏了这一步）。
- **TLS 判据分三张、读数各不相同，别混成一句「TLS 已验」**：
  - `tests/cases/tls_net_con.bs`（**进门禁**，25 格）—— 考网络域共用传输层：真握手、
    **协商出的套件号**（不是「没报错」）、状态行逐字节（明文连 TLS 口解不出状态码）、
    收尾自己会到、失败分档，外加「带凭据的 POST 在 https URL 上不落明文口」的纯判定；
  - `tests/cases/tls_ossl.bs`（**不进 run.sh**，外部依赖）—— 拿系统 openssl 的 `s_server` 当对面，
    **32 格 0 红**（T-NET-10 收口：夹具模型错两格 + 实现违背收尾合约三格，都归因后修复并反向注入
    验过判据力；`to.units` 31≠32 靠补**真判线** `to.closed1` 对平）。单独跑：
    `bin/bshost tests/cases/tls_ossl.bs --run`。账在 `plans/gap_todo.bs` T-NET-10 与 bug.md §103；
  - `bash tests/agent_https_roundtrip.sh`（**13/13 绿**，独立于 run.sh）—— python ssl 当对面，
    16 条路径**含收尾**（close_notify）、跨记录大包、chunked、不受信证书、握手中途 RST。
  - 由第二条与第三条可得：**「字节层有红判据」这一档折扣已随 T-NET-10 收口抹平** —— tls_ossl
    32 格 0 红，三簇收尾红（序号差一 / 收尾后回码错 / 收尾后写 -82）全部归因落地：夹具期望值
    两处（明文记录不进密封序号空间）+ 实现两处（close_notify 后保持 DONE、收尾后读无条件 -88）。
  - `tls_net_con` 依赖系统 openssl **3.x**（`-cipher ...@SECLEVEL=0` 是 3.x 专有语法）。
    本机不是 3.x 时这一案会红，且它**红时会自曝原因**：打出 openssl 版本与 `s_server` 日志。
    门禁里另有 10 个案同样硬依赖系统 openssl 与 python3，所以这不是本轮新引入的失效模式。
- **LLM 传输联机**：`tests/agent_http_roundtrip.sh`（127.0.0.1 mock，不进 `run.sh`——门禁必须断网可重放）：
  读环、tool_calls 回填、非 2xx、端口未监听，以及**掐流两档**（对面 RST 掐在第一个字节之前 /
  声明长度之前）——后两档的读数与 https 门禁的 `s12`/`s13` **逐格相同**，
  「同一个 socket 事件在两条传输行上同一个码同一句话」这句话的凭据就是两门 EXP 并排读
  （`bug.md` §71.3；这两档先前 mock 侧备好了而驱动侧没发过，详见 §71.3）。
  密封行那一门是 `tests/agent_https_roundtrip.sh`（13/13，含跨记录收发、证书链、掐流、握手中断）。
- **交叉验证五连**：`lexer_cross` / `parser_cross` / `sema_cross` / `codegen_cross` / `compile_pipe_cross`
  以 C 引导器为基准，与 .bs 自举前端逐字节比对（token 流 / AST / 诊断 / C 输出 / 管道全流程）。
- **主力即基准**：`bshost_cross`（check + emit-c + 运行，exe ↔ jit 三路一致）、
  `bshost_fixed_point`（bshost 重建自己与 bslsp 收敛到定点）、
  `bshost_only_rebuild`（不调 bscc 也能逐字节重建全部交付二进制 —— 四件 `bshost`/`bslsp`/`bsagent`/`bsclientgui`；§117 之前头部写着「全部」却只比对两件，`bin/bsclientgui` 因此与源码漂了 2416 字节没人红，现四件全部重建并纳入比对）、
  `bshost_failmodes`（坏输入差分：不存在 / 目录 / 设备文件，阶段失败必须具名且宿主不死）。
- **长跑不泄漏**：`python3 tests/bslsp_corpus.py`、`bshost_serve_cross.py` 的三轮 RSS 收敛判据；
  agent 侧 `agent_*` 各门禁同守此规（agent README §九）。
- **基准不只看对不对**：`bash tests/bench.sh` 三档（`write` / `change` / `review`）打成 `turns/tools/writes/compiles/tok`
  定长表，期望文件同时是**开销回归的哨兵**（agent README §七「三档基准」）。
- 每阶段改动的模块必须 `bin/bshost --check` 全绿（`bscc --check --quiet` 为差分基准，两者 stderr 逐字节一致）。
  `tests/scan.sh` 覆盖 `L1-base L2-structure L3-interaction L4-domain codec protocol L6-app`，
  **`L5-pipe` 不在其内** —— 改 L5 须逐文件手动 `--check`，别把「扫描没红」当成 L5 已过。
- **codegen 不变式**：同一 AST 只能过一次 `cg_emit`（折叠值只活在侧表，二次出 C 全读到 0）；
  换产物变体必须回 `check` 重编译（详见 `bug.md`）。
- **门禁必须能红**：每条新门禁都要跑一遍**突变验证**——把被试判据改坏，断言必须红。
  「两门禁各管半句，缺一个就是空证」这条在 agent 侧反复兑现（agent README §七 末）。
- **一格规则只许有一个出处**（§62）：尺寸/容量的算术若在两个文件里各写一遍，
  两处**会各自漏**——`png_decode`（收）与 `hub_image_create`（造）是同一族的两处，
  `hub_image_fx` 里还藏着第三份副本。四处现在共用 `hub_image_pixel_bytes` 一个判点
  （`bug.md` §72、§73）。**新增尺寸/容量类判据时先问「这条规则在别处有没有第二份」**。
- **规范一致性门禁**（`tests/spec.sh`，14 案）：要求 `bin/bscc` 与 `bin/bshost`
  **各自**对上 `bootcompiler/lang_spec.md` 的**明文**，而不是互相对。
  **差分抓「两边不一样」，抓不到「两边一起错」** —— 而差分门禁对后者永远绿
  （`ARCH_REVIEW.md` §3.1：`lang_spec.md` 63 个代码块一次也没被执行过，
  以规范为判据的门禁**零个**）。本门禁**期望手写自规范，缺期望时报「不许现生成」** ——
  现场 `cat` 一份运行结果就写进去，这套件当场退化成差分测试，而那正是它要替代的东西。
  判据**三档**，且**类型必须逐条对着规范那句话定**：`.out`（逐字节）/
  `.err`（**编译期**非零）/ `.trap`（**编译须过** + 运行期非零 + **唯一否决 139
  = SIGSEGV**）。第三档是被自己的错误逼出来的：我把 §11.3 的「**变量**移位量 →
  **运行期** trap」写成了 `.err`，等于**要求一个按规范在运行期 trap 的编译器
  提前编译失败**；它照规范做了而我判它红。顺带更正一条我自己记下的假 bug ——
  我看到 `dumped core` 就写「SIGSEGV」，而 **`abort()` 也打这一行字**，
  实测 `exit=134` = SIGABRT，两侧生成 C 里都有规范要求的那格守卫
  （`bug.md` §79.5）。
  读数 **`pass=16 fail=1 total=17`**（第一轮 §11 十四条曾 `pass=14 fail=0` 全绿）。
  覆盖 **17 / 63** 个规范代码块。第二轮扩到 **§17 view 传参语义**（4 条规范性条款），
  新抓到 §17.4-1 的 `p as Ptr` **静默别名**（上表第 3 行）；`[E1015]`（NULL 视图实参）/
  `[E1016]`（副本地址跨帧逃逸）**已落地且绿**。
  **选节的判据是量出来的**：§19「惯用法库（规范性条款）」也是规范性章节，
  但全是 ✅/❌ 风格条款，`grep -c "^| "` = **0** 条表格 —— **规范性 ≠ 可执行**。两处诊断码 `[E1019]`（常量溢出）/
  `[E1025]`（常量除零）经 `diff` 实测两侧**逐字节相同**，因为错误码是
  **稳定性契约**（§18.1），两侧给两个答案就是违约。
  §11.1 那一格**只判 32 位**（`w=64` 需除法反查，而两侧整数除法的截断语义
  无成文保证，会把分歧写进契约；`bug.md` §81.3）。
- **核心指标欠账门禁**（`tests/bench_live_owed.sh`，**当前红**）：判的不是
  「基准跑没跑」，是**「真模型那一档的读数在不在」**。`tests/bench.sh` 三档里
  进门禁的两档**全是 mock**（mock 档的「模型」是 `tests/cases/agent_bench.bs:83`
  一段写死的 JSON；socket 档是 `BENCH_LLM_MODEL=scripted` 剧本服务），
  **唯一有真模型的 live 档原文是「不判失败」** —— 于是范式核心指标
  「BS 语言为提高生成成功率服务」**从来没被量过，且从读数上看不出来**
  （另外两档每次都跑、每次都打漂亮的读数）。本门禁把它变成一条
  **红着、且写着怎么消掉的账**：`bench.sh --live` 跑成后把读数落盘
  `tests/bench/last_live.txt`（**凭据一个字节不写**，且**只有三档全收敛才落盘**
  —— 没收敛的读数不该消掉这笔账，它该继续红着）；门禁判该文件存在 +
  有 `date=`/`host=`/`model=` + 三档各一行且 `conv=1`。
  **刻意不判「读数有多旧」** —— 按日期判会周期性假红，而假红代价大于慢的代价
  （§78.11 同一族）；过期该由 CI 调度频率管，不该由门禁管。
  消掉它：`BENCH_LLM_HOST=… BENCH_LLM_MODEL=… bash tests/bench.sh --live`。
  （`bug.md` §80.1）
- **「每个概念一种拼法」门禁**（`tests/spec/spelling_probe.py`，24 个最小程序）：
  枚举 ptr/view 取址、解引用、函数地址、函数调用、view 传参返回、指针↔view 互转
  这 6 个概念的**全部现行拼法**，**每个程序只用一个拼法**，两侧各跑一次。
  复算：`python3 tests/spec/spelling_probe.py`；逐项现状与目标见
  `tests/spec/ONE_SPELLING.md`，规范侧是新增的 **§20 规范性章节**。
  判据**不是**「拼法越少越好」，而是**「拼法 ↔ 语义是否一一对应」**——
  **正确拒绝（[E1015]/[E1016]）不是同义写法**，把它算进「冗余」等于把守卫记成冗余。
  首跑量到三件规范自己已有一条是错的：**函数指针规范文档化 3 条机制、只有 1 条能用**
  （`Ptr32 直调` 不可达、`hub_ptr_call*` 桥接一侧零诊断一侧崩溃）；
  `const` view 形参（§6.2 规定）**报的是与真实原因无关的 [E0010]**。
  **探针自己错了三次才出表**（`bug.md` §83.1）—— 探针错了表就错了。
- **按编译器诊断恢复**（`tests/recover_amp.py`）：**判据来自被恢复的系统本身**
  （`bin/bscc --check` 的 `file:line:col`），不是正则、不是「我记得哪里该改」。
  用法：`python3 tests/recover_amp.py <文件>…`（不给参数则全量）。
  **它的存在理由是一次事故**（`bug.md` §89）：我用一个扫全仓的正则做批量回退，
  改了 **409 处 / 60 个文件**，而只该改 33 处 —— 因为**正则扫全仓时，
  匹配面没有先在一处验证过**。恢复时也栽了两次（正则删相邻声明、行号盲切）。
  **所以：批量改写必须先在一处验证「手段」，判据必须来自被改的那个系统。**
  它现在也是 `&` 废止迁移（第 3 步存量适配）的工具。
- **突变脚本的锚点要预检**：锚点是子串时，`count != 1` 必须在**开跑之前**停下来问，
  不能逐条报一句 SKIP 就继续（`tests/mutate_icon_path.py` / `mutate_gui_group.py` 的
  `preflight`，`tests/mutate_p2h.py` 本轮补上）。理由是读数分不出两种情况：
  「2 刀里跑掉了 1 刀」与「2 刀都跑了、1 刀没红」在收尾那行是同一个数
  ——而它们要修的东西完全不同（`bug.md` §71.4 实测：一条误列为等价的刀，
  因为锚点漂移而**一次也没跑过**，就活过一整轮）。
  锚点只取**结构**，不要连注释一起锚：改注释不该变成「考卷与实现已漂移」。
- **门禁不许静默跳过没金标的案**（本轮实测，bug.md §77.2）。`run.sh` 曾经用一句
  `[ -f "$expected" ] || { continue; }` 把**没有金标文件的案**悄悄放过去，
  于是 `tests/cases/` 里 168 个案中的 **57 个一次也没跑过**，而收尾那行读出来
  仍然是 `PASS=111 FAIL=0`——**一个让人以为全套都跑过的数字**。
  现在收尾会**报出跳过数并分类**：
  `SKIPPED=57（探针/活服务 26，欠金标 31）`。
  两类的区别只在**有没有人认领**：`net_*_realtime` / `*_probe` / `agent_bench_live`
  依赖活服务或只量一次，属探针；而 `doc_step1`～`doc_step4`、`doc_trace_full`、
  `http_min`、`json_dup_probe` 这类**输出稳定且退出码为 0**，只是还没补金标文件——
  **欠金标不是「不属于门禁」，是「还没进门禁」**。
  §七 引作「工作流 = 代码」凭据的 `doc_step*` / `doc_trace_full` 正在这一类里，
  所以旗舰命题的凭据有一部分**当时并不在门禁里跑**。
  **规则**：`tests/cases/` 只放两种东西——进门禁的（有金标）与自认的探针（文件名以
  `_probe` 结尾或列进 `run.sh` 的白名单）。第三种「忘了补金标」不许存在。
- **门禁的判据不许骑在别的层上**：一格能力的判据若住在**别处**（本轮最典型的一例是
  `bootcompiler/bscc_runtime.h` —— 编译器**运行期**的符号登记，而它是被**注入**到
  生成 C 里、**烘进**产物的），那么「改一行 `.bs` 再跑一次」量到的**不是**那一格。
  实测：把 `compile_pipe.bs` 里那行 `hub_tcc_register_api(s)` 换成注释，
  新门禁 `tcc_selfref` **照样全绿**；真靶子在 header —— 撤掉那 12 行登记、
  **重建工具链**，门禁才红成原症状（bug.md §78.15）。
  **所以「突变验证不红」的第一问是「靶子真的在这一层吗」**，不是「门禁写错了」。
- **超时不是一个装饰性的数**：30 秒是最慢几案的 **90%**（实测 27/25/24/24s），
  于是一有并行任务就**假红** —— 而且两次实测红在**不同的一对**案上，
  逐个单跑全过。已放宽到 `CASE_TIMEOUT=120`（真值 4 倍以上，留 env 供 CI 调），
  并把 `124` 单独归类打印：124 不是断言红，它说的是「跑太慢 / 挂死 / 机器被占」，
  与「实现坏了」的下一步完全不同。**假红的代价比慢的代价大**（bug.md §78.11）。
- 后一阶段发现前一阶段的缺陷：**回到那一层修复**，不许在下游打补丁。

---

## 十一、扩展指引（往表里加东西）

| 想做的事 | 动作 |
|----------|------|
| 新文档格式 | L4 写 `xxx_decode/xxx_encode`（IR 原生），`doc_ops_load` 表加一行，`model_type` 填 `HUB_IR_MODEL`（详见 §11.1） |
| 新渲染目标 | 实现 `fn(arena, 根句柄, out) -> I32`，`render_ops_load` 表加一行（A2UI 的 `"a2ui"` 目标即走此路，§五之 5.3） |
| 新网络协议 | 实现所需阶段函数（签名与 `NetProtocolOps` 槽位一致），`net_ops_load`/`net_proto_register` 加行；不支持的阶段留 0 = 跳过 |
| 新 Agent 动词 | 组合三支柱入口，动词层只做守卫 + 错误码映射（见 `agent_verbs.bs`） |
| 新工具 | `tools/` 写一个 `tool_xxx.bs` + `tools/registry.bs` 挂载一行（含 schema、`risk`、`approval`）；**调用必须经 `tool_guard_invoke`** |
| 新页面模板 | 服务端 `ui_template.bs` 表加一行（`slots` 描述 + `build_fn`）；客户端**零改动**——除非是新型控件 |
| 新控件 | 客户端 `WIDGET_*` 枚举 +1、`WidgetOps` 表加一行（measure/layout/draw/hit/on_event 五槽），**并同步服务端在册目录**（`../gui/README.md` §五） |
| 新平台后端 | `BackendOps` 表加一行（开窗口/给表面/转事件/提交帧），生成的 C 不 include 平台头（§6.2 五条纪律） |

全部改动**不需要新语法**：显式偏移视图、typed fn 字段、`when/loop`、brace-init 全字段要求，
就是这套体系唯一的语言地基。

### 11.1 doc 管线新增格式：介入点与接口契约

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

**第 1 步：L4 编解码器**（`L4-domain/codec/document/<fmt>.bs`，import 用规范根路径）：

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

同时 `DOC_FORMAT_COUNT: 9 → 10` 并补 `import`。**注意：COUNT 常量与实写行数靠人工同步**
（加行忘改计数 = 表越界写）——这正是已立项的「静态表字面量 + countof」要消灭的点
（见 [`plans/static-table-literal.md`](plans/static-table-literal.md)，已随设计史入库），立项落地前这是新增格式唯一要小心的手工步骤。

**第 3 步：门禁固化**——照 `doc_convert_matrix.bs` 加断言：本格式 parse→export **往返逐字节恒等**、
与既有格式经 IR 中转到发（`json→jsonl→json` 幂等）、`doc_full_flow` 风格错误路径自动成立
（未注册即 -3/-5，无需新码）。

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
| **UI 树族** | `MAP{t,i,s,l,k}` | **A2UI 帧文本**（§五之 5.3，已落地：`gui_frame.bs` 解帧 → `gui_window.bs` 单树替换） |

形状不符时对方编码器退化成空切片而非崩溃——填对根 kind，跨族矩阵自动接通。

> 附注：`codec_registry.bs`（`Codec` 视图 + `codec_create()` 登记 + `codec_find()` 查找）是预留的**按名发现层**，
> 供 agent 侧探测编解码能力用；doc 管线的运行时分派**不经过**它，只认 `DocFormatOps` 表。
> `codec/data/` 六支（bson/cbor/msgpack/protobuf/avro/parquet）已同守信封契约（根 = MAP，二进制 = RAW，
> 门禁 `data_ir_roundtrip`）；base64（字节转换工具）与 png（媒体像素不进树）为**裁决豁免**，理由见 hub.md 6.1。

---

## 十二、关键约束、完成度与开放问题

### 12.1 关键约束（六条，全部可判）

| 约束 | 判它的东西 |
|---|---|
| C 子集必须保持纪律性，防止膨胀 | 允许清单 + 双路径验证（§6.2） |
| 生成代码不依赖平台头文件；`host_api` 不泄露平台细节 | `BackendOps` 签名只用纯 C 类型（gui README §4.3） |
| CI 覆盖多目标编译器 | 五路交叉 + JIT/AOT 双路径门禁（§十） |
| 客户端无状态，状态在服务器 / 会话 | 单树替换 + `page_id` 只原样带回（§5.2）；会话与页面栈在 `.agent/**` |
| 平台适配压缩到 host_api 一层 | `BackendOps` 一张表，四件事（§5.5） |
| 校验要么真跑、要么不存在 | `tree_validate_plan` / `ui_validate_tree` 是代码判定（§4.2、§5.3）；提示词里不写「请你自查」 |

### 12.1b 完成度：一张可核对的账（本轮实测，2026-09-28）

不给百分比——百分比的分子分母都可以调，而**下面每个数都能自己复算**。

| 维度 | 实测 | 怎么复算 |
|---|---|---|
| 库文件（扫描口径） | **180 个，180 干净，0 个错误** | `bash tests/scan.sh` |
| 顶层函数重名（BS 无命名空间） | **477 个文件、闭包内重名 0 处** | `bash tests/name_uniq.sh` |
| 那 48 个幻影 API 错去哪了 | `network/hub_ssh_crypto.bs` + `hub_ssh_proto.bs`（1,179 行，引用 13 个全项目不存在的 API，**无任何模块 import**，而 `hub_ssh.bs` 不需要它们）已挪进 **`L4-domain/network/_unimplemented/`**，`scan.sh` 显式跳过。**基线因此从 48 变成 0** —— 判据从「别让 48 变大」回到「一个都不许有」 | `tests/scan.sh` 的跳过分支 + 那一层的 README（bug.md §78.17） |
| 离线门禁 | **PASS=157 FAIL=0**；`errors.sh` **10/0** | `bash tests/run.sh` / `errors.sh` |
| **未进门禁的案** | `tests/cases/` 共 190 个案，**157 个有金标并在跑**；`run.sh` 报出 `SKIPPED=33（探针/活服务，**欠金标 0**）` | `bash tests/run.sh \| tail -3` |
| **交付的 agent（`bin/bsagent`）** | ACP JSON-RPC 的 stdio 宿主。方法集 `initialize` / `session/new` / `session/prompt` / `session/cancel` / `session/permission` / `session/close` / `ui/event`。LLM 接线走命令行或 `bsagent.json`（`model` + `transport`(http/https) + `host`/`port`/`path`/`auth`）；没配时 `session/prompt` 如实回 -104，不假装能答。**`--ckb-scan <仓库根>`** 在盘上没有索引时现扫一棵库树建一份（`api_lookup`/`api_detail` 靠它：扫 `L1-base` 得 177 单元 / 42 KB） | `bin/bsagent --help` |
| **agent 长跑门禁** | 真驱动 `bin/bsagent` 的 stdio 循环跑 N 轮，采 `/proc/<pid>/status` 判 RSS 收敛。**它第一次跑就报红**并抓到一个必挂缺陷（宿主 arena 循环体不复位，2000 轮 3 MB→36 MB 单调爬升）；修后 2000 轮 RSS 恒定 2320 kB。判据以**总漂移**为主（泄漏的特征是「一直涨」不是「涨得多」） | `python3 tests/agent_soak.py [轮数]` |
| **agent 会话长跑门禁** | 驱动「建→用→关」多会话：每轮建一个会话、推 3 轮对话、再 `session/close`。量的是 `session/close` 真的把会话从宿主链摘下并释放（在那之前每建一个会话永久挂一份 MsgLog），加上轮末裁剪与 arena 复位在「会话在换」时同样成立。**实测 200 个会话 RSS 恒定 2308 kB、零漂移** | `python3 tests/agent_session_soak.py [轮数]` |
| **文件读取门禁** | 钉住 `hub_readfile` 按 `strlen` 取长这件事：含 `0x00` 的文件它**静默截断**（不报错）。实测一张 68 字节的外部 PNG 只读出前 8 字节。读二进制必须走 `hub_file_size` + `hub_fopen`/`hub_fread` | `bash tests/run.sh hub_file_io` |
| **执行路径一致性门禁** | `tests/run.sh` 跑用例走 `bshost <案> --run`（JIT / 内部 tcc），而六张交叉门禁走 `bshost <案> -o`（libtcc 落原生）—— **这两条路径此前从未被同一份用例同时验过**，中间那条缝没人看。本门禁对每张有金标的案把两条路径各跑一遍、要求 stdout+stderr 与退出码**逐字节相同**。它抓到过一个真缺陷：`session_trim_blocks` 用裸指针大小比较判链上先后，而堆布局在两条路径上不同 ⇒ `--run` 丢 0 条、`-o` 丢 4 条 | `bash tests/runpath_same.sh [过滤]` |
| **非法输入门禁** | `for`/`while` 不是本语言关键字（只有 `when`/`loop`），两侧编译器都该拒绝：`bin/bscc` 回诊断、`bin/bshost` **段错误**。`if`/`else` 两侧都拒（判绿）。既有 `parser_cross` 的语料是合法文件清单，对「该被拒的输入处理不一致」结构性失明 | `bash tests/reject_input_cross.sh` |
| 突变脚本 | 13 个，覆盖 icon_path / p2e-f-g-h / trunc / provider / llm_error / png_dims / image_cap / b64_neg / bson_neg / gui_group 等 | `ls tests/mutate_*.py` |
| 交叉验证脚本 | 7 条（lexer / parser / sema / codegen / compile_pipe / bshost / …），要求 C 与 BS 两侧**逐字节一致**。`lexer_cross` 10/10 · `parser_cross` 3/3 · **`sema_cross` 全仓 420 文件 `fail=0`**（从本轮开始前的 13 fail 降下来） | `ls tests/*_cross.sh` |
| 差分门禁的**范围** | `sema_cross` / `codegen_cross` 对**语义级**诊断逐字节比；**语法/词法级**那一族两侧形状不同（C 侧给「码 + 消息 + 上下文行」，BS 侧给「文件:行:列」），差异**印出来并单独计数**，不计入 fail —— **那是个可盯的数**，补齐词法/语法级诊断后它归零 | 两个脚本的收尾行 `语法级诊断文本差异=N` |
| 联机传输 | http **9/9**、https **13/13**（127.0.0.1 mock，断网可重放） | `bash tests/agent_http_roundtrip.sh` |
| 代码规模 | L1 1,917/9 · L2 3,701/15 · L3 1,972/11 · **L4 41,765/102** · L5 2,083/5 · L6 16,279/39 · `core.bs` 360（另有 1,179 行在 `network/_unimplemented/`） | `wc -l` |
| 编译器 | C 引导器 5,817 + runtime 3,151；BS 侧复刻 8,835（`L4-domain/compiler/`，当前职责是**差分交叉验证**） | `wc -l bootcompiler/*.c L4-domain/compiler/*.bs` |
| 统一内部表示的覆盖 | **15 支格式**建同一枚 `HubIrModel`（9 document + **6** data）。**这个数以前写成 16（data 写成 7）并在 6 处被当承重论据** —— 按上面那条复算命令跑一次就是 15：data 族只有 6 支调 `ir_model_create`，`base64` 是豁免（不建 IR）、`table_csv` 是无调用者的孤儿。一个撑不住的数被用来支撑「加一支格式不用动核心」这个结论，而复算命令就印在同一行 —— 2026-09-30 改正 | `grep -l ir_model_create L4-domain/codec/*/*.bs \| wc -l`（= 15） |
| 文档 | 14,000+ 行（总纲 1,000+ · 范式 419 · hub 416 · **缺陷账本 7,100+** · agent 1,518 · gui 845 · 语言规范 2,118 · 设计史 176KB/10 份在 `plans/`） | `wc -l *.md L*/README.md` |
| GUI | 8 模块（`L4-domain/gui/`）+ 1 窗口壳；**10 张门禁**，`gui_render_headless` 二十四案**逐区像素取证**（全库最密） | `ls tests/expected/gui_*.out` |
| Agent | P0～P7 落地；10 件工具 + `tool_guard`；P8 的 G1～G5 落地，**G6 未落地** | `L6-app/agent/README.md` §一 |

**欠金标那 31 个的构成本身就是一张表**（`run.sh` 收尾会原样列出来）：

| 类别 | 个数 | 是哪几个 | 性质 |
|---|---|---|---|
| **§七 旗舰证据** | 10 | `doc_step1`～`doc_step4`、`doc_trace_full`、`doc_trace_full2`、`doc_pipe_json_flow`、`doc_pipe_smoke`、`doc_pipe_trace`、`doc_state_probe2` | 「工作流 = 代码」这条命题的**逐段**凭据。聚合门禁 `doc_full_flow` 在跑，所以命题不算无证；但**逐段**的那一档没在跑 |
| **L5 管道逐步档** | 6 | `pipe_stepA`～`pipe_stepD`、`pipe_flow_test`、`pipe_exe_tool` | 聚合门禁 `doc_pipe_flow` / `render_pipe_flow` / `net_pipe_registry` 在跑，逐步档全缺 |
| **网络/渲染基础档** | 9 | `net_socket_min`、`net_udp_raw`、`net_udp_send`、`http_min`、`http_step1`、`render_all`、`render_trifill`、`viewport_debug`、`slice_min` | 多数输出稳定且退出码 0（实测 `http_min` 印 `1 1 200`、`doc_step1` 印 `0`），补金标即可进门禁 |
| **真坏的一例** | 1 | `compile_pipe_drv` | **exit 1**：`tcc: undefined symbol 'tcc_new' / 'tcc_delete' / 'tcc_set_output_type'`。这不是「忘了金标」，是**这个案子过不了编译** |
| 其余零散 | 5 | `field_fnptr_repro`、`meta_foreach_min`、`probe_av3`、`render_thick_test`、`tls_ossl` | 混合：一次性量 / 探针 / 外部依赖（`tls_ossl` **32 格 0 红**，T-NET-10 已收口，单独跑不进 run.sh） |

**这张账上最该被看见的三行**：

1. **48 个错误使 SSH 的 crypto/proto 层整体缺席** —— 那两个文件**通不过编译**，
   所以这是能力缺口，不是待办细节。
2. **168 个案里只有 111 个真的进门禁跑** —— 而旗舰命题所引的 `doc_step*` /
   `doc_trace_full` / 全部 6 个 `pipe_step*` 正在欠金标的那一类里。
   聚合门禁在跑，所以两层证据都不缺；缺的是**逐段**那一档，
   而逐段那一档恰好是最容易在改动中悄悄退化的地方。
3. **`compile_pipe_drv` 是真坏的**（exit 1，libtcc 三个符号未定义）——
   它躺在 `tests/cases/` 里，而那个目录本来只该有两种东西：进门禁的与自认的探针。

三者都不是「差一点」，都是**账上的洞**。第 1 条是能力缺口，第 2 条是测量口径缺口，
第 3 条是分类缺口 —— **三种不同的洞，不该混成一句「基本完成」**。

### 12.2 开放问题（诚实记账，不假装已解决）

- **（本轮新增）SSH 的一层加密原语缺席，但**已定位、已显式化、**不再伪装成基线**：
  `hub_ssh_crypto.bs` / `hub_ssh_proto.bs`（1,179 行）引用 13 个全项目不存在的 API
  （`fe_*` 有限域 / `cryp_*` / `gcm_ghash`），**无任何模块 import**，
  而 `hub_ssh.bs` **不需要它们**（`--check` rc=0，只有 2 个 import）——
  所以 SSH 主模块是齐的，缺的是一层**从没有接上的**原语。
  真正的密码能力在 `L4-domain/crypto/`（23 模块 / 12 门禁）。
  已挪进 `L4-domain/network/_unimplemented/`，`scan.sh` 显式跳过，
  **基线因此从 48 变成 0**（bug.md §78.17）。**仍然欠的那一笔**：
  那 13 个名字要落地、两个文件要 `--check` 干净、**而且要有门禁在看** —— 三条齐了才算补齐。
  从零手写有限域算术与 GCM 而**没有门禁**，在「校验要么真跑、要么不存在」这条纪律下不成立。
- **（本轮新增）门禁口径**：`tests/cases/` 168 个案里 31 个欠金标文件（§12.1b 有分类）。
  `run.sh` 现在报出来，但**欠的还没补**。其中 `compile_pipe_drv` 是**真坏的**（exit 1，
  libtcc 三个符号未定义），它属于第 3 类「既不是门禁也不是探针」，应当移走或修好。
- **（本轮新增）命题②的界没划**（§1.7）：七条里只有这一条近乎不可伪证，而整条链压在它上面。
  这是**验收标准**的缺口，不是措辞缺口。
- **生成成功率的上限在哪**？BS 能把它推到多高——目前只有三档基准的收敛数（§十）作经验证据，无理论界。
- **模型操作边界怎么定**：模板、原语、协议如何平衡「发挥」与「可靠」？
  现答：闭集 + 代码校验 + 两次退回即降级；但**闭集大小本身是拍的**（12 件控件、8 件工具、6 格预算）。
- **Hub 的表达力够不够**：端到端意味着所有文档都要能被统一表示。
  八种 kind 对文本/结构/表格/UI 树够用；**图表与栅格载荷走 RAW 兜底**，是否算「统一表示」待裁。
- **错误如何闭环**：编译器报错 → 模型修正 → 验证产物，这一段已能自动闭合（`tool_compile` + 收尾门）；
  **跨进程、跨设备的错误闭环还没有**（GUI 的 `GUI_ERR_*` 目前只落到日志行，无人回填给模型）。
- **人的验收如何自动化**：「符合要求」本身需要可验证。逐字节门禁能验**产物形状**，
  验不了**好不好看**与**对不对题**——GUI 侧连这个都还没有（gui README §十四 开放问题 1）。
- **安全与可控性**：模型是主体，决策范围远大于传统程序。现有落点是 `tool_guard` 一条路 +
  三条红线 + 审批超时即拒 + 预算硬顶 + 非单例宿主核账户；
  **已知缺口**：`hub_stat` 走 `stat` 非 `lstat`，工作区内符号链接可指向区外（agent README §六末）。
- **GUI 落地的第一号风险是排版**，不是渲染（§5.6）；请求单已列——其中「换行 + 行盒」「装进框（对齐/裁行/省略）」「装进树（盒求解 + 绘制序）」「回退链（档号 / 覆盖率 / -252）」「画到一块像素上（前序合成 + 十一件真自绘）」与「帧里的 `l` 有产地」（`gui_frame_specs`，判在建树之前）与「档位名只在一处解成裸值」（`gui/gui_theme.bs`：主题文档装载 + `#RRGGBBAA` + `s` 的解析点）七格已落地（`font/hub_text_wrap.bs`、`gui/gui_text.bs`、`gui/gui_layout.bs`、`gui/gui_fontset.bs`、`gui/gui_surface.bs`、`gui/gui_frame.bs` §七、`gui/gui_theme.bs`），缓存淘汰未排期，把回退链接进前两层也未动刀；帧里那一格 `s` 已接到 `GuiStyle`（`gui_frame.bs` 逐键问主题那张词表，不拿全零当默认，归属记在节点上），判点是 `gui_frame_tree` 案 11 与 `gui_render_headless` 案 14。

---

## 十三、文档地图

| 想了解 | 去读 |
|--------|------|
| **范式判断与设计依据**（本文为什么这么组织） | [`AI编程范式.md`](AI编程范式.md)（十部分：范式判断 → 核心命题 → 架构 → Hub → 语言编译器 → GUI → Agent → 原则 → 约束 → 总结） |
| 体系总纲（六层、类型段位、各层职责、裁决记录） | [`hub.md`](hub.md) |
| 语言规范 + 惯用法库 | `bootcompiler/lang_spec.md`（干净版 `lang_spec.clean.md`） |
| 应用层（三个子系统谁是主体、唯一接缝、扩展动作） | [`L6-app/README.md`](L6-app/README.md) |
| **Agent 形状权威**（视图布局 / 两张注册表 / 十九族错误码 / 红线 / 磁盘 schema / 内存纪律 / 四层注入 / A2UI 契约） | [`L6-app/agent/README.md`](L6-app/agent/README.md) |
| **GUI 形状权威**（控件闭集 / 三张表 / A2UI Schema / 主题与图标 / headless 门禁 / 排版请求单） | [`L6-app/gui/README.md`](L6-app/gui/README.md) |
| 管道层用法（三支柱） | [`L5-pipe/README.md`](L5-pipe/README.md) |
| 结构层（切片、映射、树、表、IR） | [`L2-structure/README.md`](L2-structure/README.md) |
| 交互层（消息、事件、命令、RPC、状态机、调度） | [`L3-interaction/README.md`](L3-interaction/README.md) |
| 领域层（编解码、网络、媒体、字体、系统） | [`L4-domain/README.md`](L4-domain/README.md) · `L4-domain/network/README.md` |
| 基础层 | [`L1-base/README.md`](L1-base/README.md) |
| 统一内部表示 | `L2-structure/hub_ir.bs` 文件头 + `tests/cases/hub_ir_flow.bs` |
| 六层重构计划与进度（设计史） | [`plans/`](plans/) —— **7 份共 176 KB，本轮从 `~/.qoder-cn/plans/` 搬进仓库并入版本控制**。原来文档地图指的那个路径在**仓库外**，换机器 / 换人 / 事后回看都点不开，而计划是代码的来源依据，不该住在仓库外 |
| **架构与范式审查**（2026-09-29；逐条带复算的数，含**推翻本文件 §1.5 一条结论**的记录） | [`ARCH_REVIEW.md`](ARCH_REVIEW.md) |
| 已知缺陷账本 | `bug.md` |

---

## 十四、总结

这是一次**以模型为主体、以产物为终点、以生成成功率为核心指标**的编程范式重构尝试，
在语言、编译器、文档表示、界面、工作流五个层面同时重新定义「编程」这件事：

- 客户工作流 = 代码，客户只为产物买单（§1.2）
- BS 语言为生成成功率服务，编译器只是辅助工具（§六）
- Hub 是真相，agent 是主体，GUI 是 agent 状态的投影（§三、§四、§五）
- 传统范式编译期写死逻辑、运行期执行；AI 范式运行期生成逻辑、编译期只提供原语和环境（§1.1）

**本质不是技术升级，而是主体变了**——从「程序是主体」变成「模型是主体，程序是模型的执行环境」。

这套体系的内在一致性在于：所有设计选择——BS 语言、C 作为 IR、libtcc JIT、外部工具链、
GUI 哑终端、JSON 控件树、模板选择、客户端无状态、host_api、文档 Hub、ACP/A2UI——
都指向同一个目标：**让大模型能可靠地端到端完成客户工作流。**

已落地的部分（L1～L6 六层、**15 支格式同一枚 IR**、三支柱、编译器主力化与差分自举、
十件工具与守卫、常驻宿主、知识底座、三档基准、GUI 渲染十门禁）与只定契约的部分
（A2UI 投影只余 G6、GUI 的 `grow=fit` 槽回 -242）用同一把尺子量：
**每一条承诺都必须有一张能红的门禁在看着它**（§十末条）。
尝试未必一次成功，但方向是清晰的：**主体变了，整套体系都要跟着变。**

**自评（§1.5 / §1.6）**：七条命题互相生成而非并排，③ 是 ④ 全部设计的唯一成因 ——
这是本范式最扎实的一处。真实增量集中在**诊断带改法**、**差分自举**、
**对模型产出做代码级校验**、**账本与门禁自身可信度**四处；六层分层、C 作 IR、
JSON 扩展面是称职的常规工程，不必声称创新。
两条需要补的：**命题②要划界**（§1.7，它现在是整条链上唯一不可伪证的一环），
**「统一内部表示」要收窄措辞**（它在可读写的结构域证成，在字节与像素域是「载体统一、
载荷不解释」）。两条能力/测量缺口按重要性排：**SSH crypto/proto 整体缺席**、
**168 个案里 31 个欠金标**（含 1 个真坏的）—— 见 §12.1b。
