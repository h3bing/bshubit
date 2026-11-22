# ByteStream Hub（bshubit）总纲 README

> **一句话（体系）**：一切数据皆是 Hub，一切格式先成一棵树，一切分派只经一张表。
>
> **一句话（范式）**：**主体变了**——程序不再是主体，模型 / agent 是主体，
> 程序退化为模型的执行环境。本仓库是这句话的一份可执行答卷。
>
> **项目概况（每行按自己的实测日期标注，最近一批 2026-10-31；每个数都能自己复算，命令见 §12.1b）**
>
> | 维度 | 数 |
> |---|---|
> | 库文件 | 212 个扫描，**212 干净，0 个错误**（2026-10-31 实测 `bash tests/scan.sh` → `files=212 clean=212 total_errors=0`；上一读数 205/205（2026-10-28）——★这一跳的差额**没有逐只归因**：工作区同时带着多个域的在途新增，压缩域本轮进扫描语料的只有 `L1-base/hub_deflate_enc.bs` 一只。上一段 201/201 的差额**逐只可归因**：本轮入库的四支 `L4-domain/media/hub_subtitle.bs` + `L4-domain/codec/video/{srt,vtt,timed_text}.bs`。再上一读数 195/195 的差额含视频域那轮的 `media/hub_video.bs` + `codec/video/{anim_gif,apng}.bs` 以及此前几轮**尚未提交**的文件，那一段未逐只归因）；那 48 个幻影 API 错已挪进 `network/_unimplemented/` 并在 `scan.sh` 里**显式跳过** —— 见 bug.md §78.17：基线写成「48」会把「别让 48 变大」变成判据，于是真错误不超过 48 就看不见） |
> | 一键门禁 | `bash tests/all_gates.sh` → **15 道**（scan / 自举定点 / 词法·语法·语义交叉 / 失败路径 / L1-L3 消费者 / 运行时声明同步 / 注入基线同步 / 金标输出编码 / **压缩族门禁** / **顶层函数重名**；★第十五道 `view_layout_gate.sh` 是 2026-11-01 接进来的 —— 规范 §7.1 的「view 布局字节级一致」此前只有「`gen_view` 逐字段补 `char _padN[]`」这一个实现动作撑着，**没有任何东西在验**（`view_type_size` 对某类型估错一个字节，就是「字段串位」这种最难查的症状）。现在两层：**编译期**由 `gen_view` 在产物 C 里为每个 view 生成 `typedef char __bsl_<View>[(sizeof(<View>) == <total>) ? 1 : -1];`，布局对不上就编不过（随每次 `bootstrap` 走；★不用 `_Static_assert` —— tcc 0.9.27 不认，实测 `<string>:12: error: identifier expected`）；**求值期**由 `tests/data/view_layout_probe.bs` 把 `sizeof`/`offset_of` 逐条对一遍，全对退出码 0。门禁再把「产物断言里的 total」与「人按 §7.1 推的数」交叉 —— 只比一边的话，编译器和探针一起错会绿；★第十四道 `parser_diag_gate.sh` 是 2026-11-01 接进来的 —— `tests/data/parser_diag/` 那 **25 份反例**此前 `grep -rn parser_diag` **全仓 0 命中**（又一条「存在但不在跑」的判据），它钉的是 S8.1：`static_assert` 的非字符串 message 曾发布成 `...(E0011)` **圆括号**，而 §18.2 的消费约定是「输出含 `[E` 前缀即失败」⇒ 那条诊断在工具链眼里等于**没报错**，一次本该失败的编译被读成成功；现在两侧都发 `[E0011]`，门禁比「两侧诊断逐条相同」+「全仓不许再出现 `(E码)` 形状」；★第十三道 `inject_restore_gate.sh` 是 2026-11-01 接进来的 —— 它真跑四支注入工具（各覆盖一种「还原写回」形态）并在事后审计「源件 ≡ 基线」，因为此前三十几支 `tests/tools/inject_*.py` **没有任何门禁在驱动**、只在有人想起来时手跑，而它们做的是「改写真实源件 → 跑门禁 → 还原」；本仓为此栽过（`mutate_png_dims.py` 把 `png.bs` 写成 0 字节，而那一版的还原检查也被一起跳过）；★第十二道 `name_uniq.sh` 是 2026-10-31 接进来的 —— 它此前只能手动跑，所以**没人跑**，而 `bin/bshost --check` 对**类型相同**的两个同名 `fn` 完全静默（先 import 的那份赢），bug.md §282 就是这么被咬的；2026-11-01 实测 `inject_base_sync` **68 对 diff=0**（§277 记的那三对图像域基线已在 S5.2 闭合）；2026-10-21 曾实测九道 9/9 PASS，2026-10-26 补入 utf8_out 后默认集为十道，2026-10-30 补入 compression_gates 后为**十一道**（§277：压缩族那五道此前只活在半小时的全量回归里，一键门禁对压缩域的覆盖面是**零**），各自带 `RESULT:` 行，总红绿由它汇总。**★`lexer_cross` 这道从 2026-10-27 的 9/10 转为本轮 10/10**：红因从来不是「两侧截点错开」，而是**两侧 dump 口径没对齐** —— 语料里 `plans/gap_todo.bs` 有两条字面量越过当年那道 4095 静默闸（值本体 4802 / 22649 字节），C 侧 `--emit-tokens` 打的是 `MAX_TOKEN_LEN` 定长诊断副本、BS 侧 driver 运行时按需翻倍读全文（形状由 §259 当场量过并记名；本案新增/改写的账本字段**最长 864 字节、不新增越界档** —— 逐字段实测而非推定）。闭合动作落在**读手**而不是判据：C 侧现打完整的 `Token.value.str_val`（`Token.lexeme` 仍留 4096 诊断副本），并把两条越界档与 `tests/cases/long_string.bs`（4101 字节）一起收进语料。★**这一处闭合当时没有对应的 bug.md 条目**（§262 只留了「还剩一道红，且不由本轮裁决」那一句），本轮收口验证按 `git diff` + `tests/lexer_cross.sh` 的头注**补记**，不冒充本轮成果（见 §273）。同一族 `inject_base_sync` 由 42 → **45 对**（§261：新增 aiff 两份基件 + 把发现规则扩到带后缀的第二份源）→ 本轮 **61 对 `diff=0`**（五个新工具的多源件基线全部纳入；§271 那轮把配对规则扩到带后缀的第二/三/四件，此前只校验主件 ⇒ 多源件工具一直是基线同步的盲区）**它的价值不是整理脚本，而是让三道一直红着的门禁把话说完** —— 「串字面量非法转义静默接受」「view 字段类型检查整段是死代码」「sema_cross 退出码与注释矛盾」三个缺陷全部由它暴露（bug.md §152）；同轮顺带把 `bshost_only_rebuild` 从 `ok=5 fail=2` 做到 `ok=7 fail=0`；**但这一道 2026-10-27 实测回落到 `ok=4 fail=3`；★2026-10-28 本轮再测 `ok=3 fail=4`**（漂移的是**交付二进制**本身：`bshost` / `bslsp` / `bsagent` / `bsclientgui` 四件全部与源不一致，本轮**没有**重建它们 —— 重建会连带改金标，见 bug.md §259 的 A/B 两条出路；★**「哪一件从一致变成漂移」这一格归不了因**：这道门禁只印即时读数、不落金标，两次读数的差集没有留档 ⇒ 它只能回答「现在不承重」，回答不了「本轮改坏了什么」。这个缺口本身记在 §273；★这道门禁**不在** `all_gates.sh` 的十二道默认集里，所以它红着也不会让总红绿变红 —— **2026-10-28 那轮「10/10 全绿」与它「`ok=3 fail=4`」同时成立**（★「本轮」两个字会随下一轮变质，这里显式改成日期），必须单独跑才看得见）；（以下为**历史读数**，该道已按上一条闭合）2026-10-27 实测 9/10 —— 当时唯一红的是 `lexer_cross`，红因**不是**两侧截点错开，是 **dump 口径没对齐**（实测：两条越界档上 C 侧 4108 字节恒为 BS 侧 4815 / 22662 字节的**严格前缀**，逐字符比首个不同下标 = None）：BS 侧 driver 在**运行时**逐字节读文件、缓冲按需翻倍，旧 `bin/bshost` 那道 4095 闸只管它自己编译时看到的字面量；C 侧 `--emit-tokens` 打的是 `Token.lexeme` 那道 4095 定长诊断副本。本轮把 `plans/gap_todo.bs` 留在语料里正是为了让这道差**保持可见**（bug.md §259 记了两条收口路 A/B 与「别删这一档」的理由）——★**这一句到 §273 走的是另一条路**：最终不是「留着让差可见」，而是把 C 侧口径对齐把差**关掉**，两条越界档留在语料里改成**回归档**（红过、且现在有判据钉住「不许再退回去」））
> | 离线门禁 | **PASS=235 FAIL=1 SKIPPED=33（探针/活服务 33，欠金标 0）**（2026-10-31 全量实测 `bash tests/run.sh > log 2>&1; echo rc=$?` → `rc=1`，★收尾新增一行**守恒**读数：**`SCOPE=269（PASS 235 + FAIL 1 + SKIPPED 33 = 269 ✓）`**；范围 **243 案 + 25 单元件（`tests/L1` 5 / `tests/L2` 13 / `tests/L3` 7）+ 1 份计划档 = 269 件**，269 − 33 跳过 = 236 = 235 绿 + 1 红；唯一一条红是 `apng`（`bin/bshost exit 139` = SIGSEGV，图像域**既存**缺陷，压缩域本轮按口径未碰）；金标 **236 份在册、235 份逐字节相符、1 份对不上（就是 `apng`）**，★**「1 份欠金标」已闭合**：`tests/expected/long_string.out` 现在在（§273 记的那格），`run.sh` 收尾行读的是**欠金标 0**。★**本行原写 `PASS=241 FAIL=1 / 236 份逐字节相符 / 1 份欠金标`（同稿 bug.md §282「收口验证的四份数」同）—— 那是 2026-10-31 当日**没有任何落盘日志支持**的读数：同日两次全量跑（`/tmp/dyn/final_runsh.log` 11:33 与本轮 `/tmp/docaudit_runsh.log`）都是 **235/1/33**，而 241 与自身给出的 33 跳过在算术上就凑不回 269（241+1+33=275）。★**这就是 §118「清单与实现对不上」落在收口读数上**，见 bug.md §283。上一读数 **PASS=232 FAIL=0**（2026-10-28 全量实测 `bash tests/run.sh` → `PASS=232 FAIL=0`、`SKIPPED=33（探针/活服务 33，欠金标 0）`。本轮（多声道 + 字幕，bug.md §263–§272）新增**五张**：`wav`（199 格，音频域第二支 codec，独立裁判 = python `wave` + 手搭 EXTENSIBLE 档的第二读手）、`subtitle`（135 格，`HubSubtitle` IR 层）、`srt`（150 格）与 `vtt`（156 格，两支互为「防过拟合」的交叉分隔符对拍）、`av_sync`（185 格，跨模块：画面 + 5.1 音轨 + 字幕轨在同一颗 `HubVideo` 上按播放时刻同时取样）。上一读数 227（2026-10-28 §260/§261 那轮新增 `video` / `anim_gif` / `apng` / `video_enc` / `video_ximg` ＋ `aiff` 六张 —— `aiff` 立案时 207 格、本轮扩多声道后 269）；此前 2026-10-22 那轮 `PASS=217` 新增 `jpeg_arith_enc`；再前新增 `mqtt_read` / `ssh_transport` / `flatbuf` / `arrow_stream`；2026-10-12 那轮新增 `jpeg` / `csv_dialect` / `xml_ns` / `latex` / `rst` / `render_media`）；诊断质量 `errors.sh` **10/10**（每族都带改法） |
> | 门禁总量 | `tests/cases/` **243 个案** ＋ `tests/L1/``L2/``L3/` **25 个单元件**（L1 5 / L2 13 / L3 7） ＋ `plans/` **1 个计划档**，共 **269 件**，**236 在跑**（210 案 + 25 单元件 + 1 计划档）、33 跳过（全是探针/活服务/驱动件，**欠金标 0**）（2026-10-31 实测 `bash tests/run.sh > log 2>&1; echo rc=$?` → **`PASS=235 FAIL=1` / `SKIPPED=33（探针/活服务 33，欠金标 0）` / `rc=1`**，唯一一条红 = 图像域既存的 `apng` SIGSEGV；金标 **236 份**与「在跑 236」是同一个数的两种数法；★上一读数 **PASS=232 FAIL=0**（2026-10-28），★但 **232→235 这一格的构成本文没有量**（在跑的案从 206 涨到 210，+4 案里恰好有一条转红 ⇒ 净 +3 绿），只报总账不拆这一档；「239 案 / 265 件」是**抄了没复算**的旧口径，243/269 由 `ls tests/cases/*.bs | wc -l` 与 `ls tests/{L1,L2,L3}/*.bs plans/*.bs | wc -l` 现算；上一读数 234 案 / 260 件 / 227 在跑，本轮 +5 案 = `wav` / `subtitle` / `srt` / `vtt` / `av_sync`，bug.md §263–§273；再上一读数的 +1 案是 2026-10-28 早段的 `tests/cases/long_string.bs` = 长字符串字面量完整保留 —— ★那一轮**没有 bug.md 条目**，其门禁闭合由 §273 补记）；**2026-10-10 起 run.sh 的发现范围从 `tests/cases/` 扩到 L1/L2/L3** —— 那 25 件只印读数、不自断言，回归网**只能是金标**，而在此之前没人跑它们（bug.md §4565「没有考卷的层不是干净的层」、§5202「休眠证人」、§9386 `test_tree.bs` `--check` 零诊断 `--run` 直接 SIGSEGV 当时无人知）；顺带把 `test_path` 从「印堆指针、ASR 必漂、接进门禁等于随机数发生器」改成印分解结果（目录/文件名/扩展名/is_abs/字节数，含「扩展名点必须落在最后分隔符之后」那条），三条反向注入验过承重（bug.md §123）；另有 `tests/agent_soak.py`（agent 长跑 RSS 收敛）、`tests/reject_input_cross.sh`（非法输入：崩溃 vs 拒绝）、`tests/agent_https_roundtrip.sh`（**TLS 联机 13/13 绿**，python ssl 当对面，16 条路径含收尾/跨记录/chunked/不受信证书/握手中途 RST）三张独立门禁；T-NET-09 收口新增 `noarena_flag`（`--no-arena` 产物自报 `hub_arena_is_on()`，四条反向注入验过）与 `flag_unknown`（未识别开关必须报错、bscc/bshost 两侧差分，注入 A/B 分别精确红 3/2 格）；T-DOC-03 收口新增 `fmt_csv`/`fmt_ini`/`fmt_table_csv`/`fmt_table_md`/`fmt_xml` 五张格式往返案（解码→编码逐字节比对 + 边界；顺手修掉探针逼出的三处往返破坏：ini 行缓冲 NUL 终止、table_csv 列计数/列型/parse out 槽/encode 分派、xml 实体转义对称，bug.md §104）；T-IMG-02 收口新增 `png_palette`（调色板色型 3 + PLTE/tRNS 展开 + 灰度+alpha 色型 4 + 五档明拒，八张夹具入库，反向注入五条各精确红，bug.md §105）；T-REN-02 收口新增 `svg_codec`（SVG ⇄ IR ⇄ SVG 往返逐字节 + `doc_pipe` 格式表挂 svg 行 + `svg_render_ir` 与 `svg_render` 双路逐像素一致，反向注入四条各精确红，bug.md §106）；T-NET-01 ② 推进：JSON-RPC 增加 `hub_jsonrpc_call_tls` 真 TLS 孪生（复用 `hub_tls_con`）并顺手修既存 `hub_jsonrpc_call` 的 raw 响应用后释放 resp 的指针（use-after-free），离线判据 `jsonrpc_tls` 进门禁（bug.md §107）；net_pipe 的 http 连接改为持真 `HubTlsCon`（`use_tls=1` 走 `hub_tls_open`/`hub_tls_send_all`/`hub_tls_read`，`opts.trust` 装机失败即拒接、绝不降级明文），并拔掉一个既存总 bug——各 connect impl 把 ctx 写进 `let pipe = *(p as *NetPipe)` 的副本、外层 `p as Ptr` 的写又被出口写回覆盖，导致**任何**已连接管道都拿不到 ctx；ui 判据 `net_pipe_tls`（本地 python TLS 对面，10 格 + 覆盖守线）进门禁，反向注入三条各精确红（bug.md §108）；T-NET-01 ② 收口：hub_sse 补 `hub_sse_connect_tls`（https 真走 `hub_tls_con`，缺省锚回落系统 CA、装不上即拒接；`hub_sse_connect` 保持明确拒接），并拔掉两个被「从没有门禁真连过一条 SSE」掩盖的既存 bug——请求头终止空行只拷了 24/26 字节（服务端根本收不到请求结束）、事件值只剥 `\r` 不剥 `\n`；门禁 `sse_tls`（本地 python TLS 服务流两个事件，10 格 + 覆盖守线）进门禁，反向注入四条各精确红（bug.md §109）；T-NET-04 收口：SMTP 两条 TLS 死路径改走真 TLS——465 由「connect 前嗅探（fd 未建、恒 null）」改为 `hub_tls_open` 真握手后建连（删掉「见明文回退 STARTTLS」的降级形状），STARTTLS 由「另建 TCP 且漏旧 fd」改为在 `hub_tls_con` 新增的 `hub_tls_adopt` 上**就地升格同一条 fd**，收发改走 `hub_tls_send_all`/`hub_tls_read`（记录整条返回 vs 逐字节读行，加 `tls_rbuf` 跨记录续用，结构 88→104 字节），信任锚缺省回落系统 CA、装机失败即拒接不降级；门禁 `smtp_tls`（夹具 `tests/smtp_tls_server.py`：隐式 TLS 口 + 明文/STARTTLS 口，14 格 + 覆盖守线）进门禁，反向注入四条各精确红反向注入四条各精确红（bug.md §110）；T-NET-03（POP3 切片）：`hub_pop3` 从零 TLS 引用补 `hub_pop3_connect_tls`（995/POP3S 走 `hub_tls_open` 真握手，缺省锚回落系统 CA、装不上即拒接不降级），收发统一到 `hub_pop3_write`/`hub_pop3_send_line`/`hub_pop3_read_line`/`hub_pop3_read_byte`（TLS 走 `hub_tls_send_all`/`hub_tls_read`，记录整条返回 vs 逐字节读行，加 `tls_rbuf` 跨记录续用，结构 76→104），并顺手修 RETR 点终止不消费终止行 CRLF、导致其后命令错位的既存 bug；门禁 `pop3_tls`（夹具 `tests/pop3_tls_server.py`：隐式 TLS 口 + 明文口，STAT/RETR 故意拆两条记录发以验跨记录续用，11 格 + 守线）进门禁，反向注入四条各精确红（bug.md §111）；T-NET-03 再吞 imap：`hub_imap_connect_tls` 真握手（缺省锚回落系统 CA、装不上即拒接），行收发 TLS/明文分流 + `tls_rbuf` 跨记录续用（结构 84→112），顺手修 `hub_imap_select` 把调用方 folder 指针挂到 `conn+56` 而 close 会 free 它的所有权错位；门禁 `imap_tls`（夹具把 greeting 与 LOGIN 回应拆两条 TLS 记录发，13 格 + 守线）进门禁，反向注入四条各精确红（bug.md §112）；mqtt 也收口：`hub_mqtt_connect_tls` 真握手 + `hub_mqtt_write` 分流（结构 76→80），并揪出「只发不收」掩盖的两个既存 bug —— 报文字节长度误用 `hub_bytes`（strlen，遇 0x00 截断）、多字节字段用小端写（MQTT 要求网络序），门禁 `mqtt_tls` 14 格（含「对面把密封通道里解出的报文写成标记文件」的跨进程验证，bug.md §113）；ftp 也收口：`hub_ftp_connect_tls` 真握手 + 控制行收发分流 + PASV 数据通道 `hub_tls_adopt` 升格（结构 84→128），门禁 `ftp_tls` 11 格（bug.md §114）；T-NET-03 下游接线补收：`net_pipe.bs` 的 smtp/pop3/imap/ftp/mqtt `connect_impl` 原先一律调**明文** connect（`NetPipeOptions.use_tls` 被静默忽略，同 T-NET-01 那类「参数存在但不被消费」），现按 `use_tls` 走各自 `_connect_tls`、锚取 `net_opt_anchor`（缺省回落系统 CA、装不上即拒接不降级），并让 mqtt `connect_impl` 与其余四者一样自行置 `NET_PIPE_CONNECTED`（仅写法对齐，外层 `net_conn_connect` 成功本来就会置位）；门禁 `net_pipe_implicit_tls`（五协议 × TLS 正例 / 明文正例 / 坏锚拒接 / 闭端口拒接，23 格 + 守线，反向注入两条各精确红，bug.md §115）；T-NET-06（Redis 切片）收口：新增 `hub_redis`（RESP 数组命令编码两遍写，**回复解码为树**——simple/error/int/bulk/nil/array，数组递归挂子回复并递归释放；明文 6379 走 `net_connect_tcp`、rediss 走 `hub_tls_open` 真握手、缺省锚回落系统 CA、装不上即拒接不降级；TLS 侧 `rbuf` 跨记录续用；结构 80 字节、`HUB_REDIS_CONN=416`）+ `net_ops_load` 第 9 行（`NET_PROTO_BUILTIN` 8→9，`MAX=16` 未动）；门禁 `redis_tls` **29 格**（夹具把**真实收到的命令**写成标记文件 `TLS_<CMD>`/`PLAIN_<CMD>`，只谈 TLS1.2 + AES256-GCM-SHA384；含**下游 `net_pipe` 接线**一节——`net_redis_connect_impl`/`close_impl` 此前只有 `--check` 没有门禁，现经 `net_conn_create("redis")` 走五种连法并**先删旧标记再经管道 ctx 发 PING**，因为只看 `connect==OK` 判不出「use_tls 被静默忽略」：明文 connect 撞上 TLS 口照样成功），反向注入三条各精确红（nil 退回空串→仅 `tls_nil` 1 红；数组计数写 0→仅 `tls_array` 1 红；C 拆两档才看清判据结构——**只坏 `hub_tls_send_all` 的返回值**→8 格红而五个 `_seen` 标记格仍绿（证明标记判据与返回值互相独立），**坏 TLS 分支本身**→13 格全红、17 格全绿）（bug.md §116）；交付件重建门禁补齐 `bsagent`/`bsclientgui` 两件——脚本头部与本 README 都写着「全部交付二进制」，实际只比对 `bshost`/`bslsp`，`bin/bsclientgui` 因此在 §105 交付后就没再重建、与源码漂 2416 字节无人红；`core.bs` 是四件交付件的共同闭包，本轮四件全部从源码重建、比对项 `ok=5 → ok=7`，换编译器后全量门禁**重跑**（不拿旧 bshost 的绿当新 bshost 的绿）（bug.md §117）；缺口账本复核：`T-NET-01`/`T-NET-04` 两个早在 §109/§110 就收口的 BLOCKER 仍挂在 `gap` 字段上（而 `gap` 正是被 `--run` 打印的那一处），顺带核出 T-NET-01「SSE 仍是裸 fd」、T-NET-02「8 个协议」计数、T-NET-08「`--no-arena` 完全失效」三处过时读数，一并改正并给 T-NET-03 补「要的是服务端 TLS」范围注记（bug.md §118）；T-DOC-01 收口：`x_text_decode` 补齐**数值字符引用** `&#DDD;` / `&#xHH;`（UTF-8 1/2/3/4 字节全档；长数字溢出护栏；按 XML 1.0 `Char` 产生式校验，`&#0;` / 代理区 / 越界一律拒 —— `&#0;` 是「静默截断 C 字符串」那一族，§113 同源），认不出的引用（未声明命名实体 / 大写 X / 缺分号 / 坏十六进制）**按字面透传**并写明策略；门禁 `xml_entity` 22 格（五个预定义实体回归 + 数值正例 + 八类字面透传 + 文本/属性整合 + 未声明实体往返幂等），反向注入三条各精确红 10/4/6 格（bug.md §119）；图像格式补族（T-IMG-04 本轮收四族）：新增 `bmp`/`pnm`/`gif`/`ico` 四张门禁 —— BMP（BI_RGB 1/4/8/16/24/32bpp；32bpp 第 4 字节当 alpha；PAL 编码明拒）146 格、PNM 系列（P1–P6 全六档；maxval≠255 四舍五入缩放）121 格、GIF（GIF87a/89a **第一帧**：LZW 变长码 + 全局/局部调色板 + 透明色 + 交织，**本仓第一个 LZW**；编码未收（2026-10-26 已收：GIF89a + 256 色 + LZW 往返））94 格、ICO（ICONDIR + 内嵌 PNG 或 DIB + AND 掩码展开成 RGBA，**本仓第一个容器**，复用 `bmp_decode`/`png_decode`；编码未收（2026-10-26 已收：单条目内嵌 PNG，Pillow 独立解回逐像素相等））69 格；夹具由 `make_{bmp,pnm,gif,ico}_fixtures.py` 确定性手写，GIF/ICO 那两张**用 Pillow 独立解回断言**才入库（我编的它认）；四族各做反向注入，**精确红集各自单例**（pnm→{pnm}、bmp→{bmp}、gif→{gif}、ico→{ico}），恢复后与金标逐字节 IDENTICAL（bug.md §120）；T-DOC-04 收口：新增 `proto_schema`（`.proto3` 子集编译器 + 描述符驱动解码）—— `protobuf` 此前只有 wire 层（字段号即字符串键），本轮补上「字段号 → 名字/类型」那份描述符：`proto_schema_parse` 认 syntax/package/message/enum、singular/repeated、标量全集 + 命名引用，产出动态描述符（消息/枚举表 + 字段号→名/类型/线型/标签）；`protobuf_decode_with(schema,msg,data,n)` 按描述符解码（键=字段名、子消息递归、repeated 并 SEQ、proto3 packed 展平、未识别字段退化号键且字节保真、坏 schema 明拒）；**未把 wire 层 `protobuf_decode(Ptr,I32)` 改签名**（`codec_registry` 的 decode_fn 固定 (Ptr,I32)，描述符进不去），故新增带 schema 入口、旧入口原样保留；门禁 `proto_schema` 94 格，夹具由 `make_proto_fixtures.py` 用 Google protobuf 描述符池**独立产出** wire（无 protoc），反向注入七条各精确红（sint zigzag / packed 展平 / 子消息递归 / 枚举判定 / 未知字段号键 / 坏 schema 拒绝 / fixed32 解释），恢复后与金标逐字节 IDENTICAL（bug.md §121）；T-IMG-04 收第五族：**TIFF Classic IFD**（II/MM 双字节序、1/8 位、条状存储，压缩 无/LZW/PackBits/Deflate，Photometric 0/1/2/3 含调色板 ColorMap 平面前后取高字节，Predictor 2 水平差分，多 strip；**本仓第一个 MSB 先出的 LZW**——GIF 那个是 LSB 先出且**码宽在 `next==(1<<w)` 才涨，TIFF 要在 `next==(1<<w)-1` 就涨、早一码**，照搬 GIF 会让码宽变化点之后全错位，只有 64×48 大图夹具能把表撑过 511 才暴露），门禁 `tiff`（TO_UNITS=90；2026-10-26 编码已收：II 小端单条未压缩 灰度/RGB，现 102）进门禁，**每张正例都用 Pillow 解回断言**（大端 MM 与 WhiteIsZero 因 Pillow 写不出而手焊、仍交它读回），反向注入 13 条各精确红（含「只钉大端一族」「只钉 LZW 大图」这类单例红），恢复后与金标逐字节 IDENTICAL（bug.md §122）；T-IMG-04 收第六族：**JPEG 解码器**（基线 SOF0 交错/非交错 + 渐进 SOF2 的 DC 首次/精化与 AC 首次/精化、逐次逼近 Al=2→1→0；采样因子 **h,v ∈ 1..4 全收**（含 3）；**样本精度 8/12（彩色 12-bit 也已收，§225）**（bug.md §218）：SOF precision 字段全收，8-bit 输出 depth=8、**12-bit 输出 depth=16**（u16，低 12 位有效），上采样**按 (fh,fv) 对**（(2,1)/(1,2)/(2,2) 走 libjpeg fancy 三角、**其余整组分**走复制）；1 / 3 / **4（CMYK·YCCK）** 分量；自定义量化表与哈夫曼表；DRI/RSTn；**EXIF 方向自动转正 + 内嵌缩略图**；**无损 SOF3（§234）**：precision 2..16、灰度/RGB、预测器 1..7、Pt、DRI，独立裁判 = libjpeg-turbo 3.2 的 cjpeg/djpeg，门禁 `jpeg_lossless`（TO_UNITS=**493**）；编码已收（基线 + 渐进 + 无损）；明拒含分层/差分/无损算术/截断/缺 EOI），门禁 `jpeg`（TO_UNITS=**1304**；现 1336）进门禁，**金标是 Pillow 解回后入库的裸像素**（`.ref`，不是让门禁现调 Pillow —— 金标必须入库，否则 `tests/jpeg.out` 在没有 Pillow 的机器上复现不出来）。**这一片的诚实记账有三条**（bug.md §132）：① 六个互相独立的根因，每一个单独都能让图花掉而**不报任何错**（指针槽当缓冲区用 / AC 表槽位应为 `4+th` / 之字序与自然序混用 / 暂存区不清零 / 渐进精化没在现有系数上改 / AC 精化的 Run 数的是零系数个数而非位置跨度）；② 与 Pillow 的差异**不是逐字节相等**而是「越界格数 = 0 且 max|Δ| ≤ 档位上限」（灰度 1 / 4:4:4 3 / 4:2:2 与 4:2:0 5 / 渐进 38），成因是 IDCT 定点实现与 libjpeg islow 舍入不同；③ **21 条反向注入里只有 13 条精确变红**，另外 8 条在当前夹具集上证明不了 —— bug.md §132.4 逐条给了「为什么证明不了 + 要补什么夹具」，**不假装它们承重**；同时**渐进 + 块数 > 4（会编出 EOBn 游程）已收**（2026-10-15，bug.md §206：`prog32.jpg` 32×32/16 块 max|Δ|=3，门禁已覆盖；根因是 EOBn 游程被误读，不是「合法档必须拒」）；另记一笔全库 7 处 `HUB_IMAGE_SIZE` 拷贝越界读栈 6 字节（ASan 实测，§132.5）；T-DOC-05 收口：**csv 方言三件 + 表头语义**（`csv_decode_opts`/`csv_encode_opts`，原 `csv_decode`/`csv_encode` 退化成默认方言的包装）—— 分隔符（分号/TSV，**编码侧也按方言取**）/ 引号（单引号方言）/ 转义（反斜杠式 `"` `\`）+ 表头语义开关；引号字段内嵌换行按字面收（RFC 4180 §2.6，实测**本来就是对的**，那一格是补门禁不是修实现）。门禁 `csv_dialect` 75 判线，**13 条反向注入精确红 13/13**；顺带修两个门禁逼出来的真 bug —— 空 `columns` 多写一行（往返一次行数 +1）、行不保证前进导致解码器可挂死（bug.md §133）；T-DOC-02 收口：**XML 命名空间作用域 + CDATA + DOCTYPE 明拒** —— `xml.bs` 原先把 `xmlns` 当普通属性存进 MAP、`CDATA` 落到未定义分支、DOCTYPE **静默跳过**（读下去当没事，调用方拿到一份看不出不完整的树）。本轮补作用域栈（默认 `xmlns` 与前缀 `xmlns:p`，闭标签出栈，元素把解析出的 URI 记在 `#ns`）、CDATA 按**字面**收（不解实体/字符引用，与普通文本交替出现时拼接）、DOCTYPE **明拒**（回空信封，含实体定义那条威胁）；三条规范语义都照规范走：**不带前缀的属性不继承默认命名空间**（Namespaces in XML §3）、**未声明前缀整份拒收**（深层报错也得由 `X_ERR` 标志位汇成出口）、**声明的作用域是所在元素及其后代**。门禁 `xml_ns` 43 判线，**15 条反向注入精确红 15/15**；四个真 bug 全是门禁/注入逼出来的（bug.md §134）：① 作用域出栈弹的是**栈顶**，而自闭合元素自己一格都没压 —— 弹掉的是父元素的声明；② `return h` 只退一层递归，深层的未声明前缀被外层悄悄吞掉；③ 自闭合元素绕过了命名空间解析，`<p:r/>` 被解成成功；④ `x_is_cdata` 把 `!` 与 `[` 的字节序查反，`CDATA` 被当元素名递归下去直到 OOM（rc=137）。往返**三处不对称**全部由门禁逐条钉住（`xmlns` 声明不重现 / CDATA 按普通文本转义输出 / 属性键剥 `URI|`），头注释里原本声称的「含命名空间的文档仍逐字节往返」被注入证伪后改正；另记一个语言坑：**`Bool as I32` 实测恒得 0**，门禁里裸写会让 43 条判据集体失效而门禁自己全绿，（bug.md §134）；T-REN-01 收口：**render media 目标接上真光栅**（真能力已存在、只是没接生产路径，与 §115 `use_tls` 同族）——`rp_render_media` 由 `return UNSUPPORTED` 空桩改为 IR(SVG)→`svg_render_ir` 光栅→**P3 ASCII PPM 文本**。**输出 P3 而非二进制位图是关键取舍**：`RenderTargetOps` 契约是「out=NUL 结尾文本」，位图含 0x00 会让下游按 C 串取长截断；P3 是 ASCII 的、契约一字不改，且 `pnm_decode` 本仓已支持 P3 ⇒ 输出可解回像素、**闭环金标成立**（门禁验「pnm_decode(media 输出) 与 svg_render_ir 直驱逐格相等」）。**码域必须映射不透传**：`SVG_ERR_SYNTAX=-1` 与 `RENDER_ERR_TARGET=-1` 撞码，透传会把「树不对」误报成「目标未注册」（§118 同族），且映射须写成 `else` 链（独立 `when` 会覆盖——BS 的 `when` 是一串独立 `if`），门禁当场红、两条注入精确抓住。门禁 `render_media` 13 判线，**7 条反向注入精确红 7/7**；其中两条先报「未变红」，查下来是**我的注入写错**（改了合法输入不触发的分支），改对后精确变红（bug.md §140/§141）。T-NET-02 复核收口：原读数「9 协议只有 1 个接 handshake」**把两件事混成一件**——handshake 列空=不经这一层（TLS 在 connect 内真握手/redis 无握手/ssh 未实现/明文 HTTP 无升级，只有 ws 需 Upgrade），按 want 第二选项收口；但同表 **send/recv 列只有 http 一家是真缺口**（7 协议连上却发不了数据、底层收发原语齐全只差管道层接线），另立 T-NET-11。**方法论**：「N 个里只有 1 个非 0」要先问那列的语义——「不填」可能是不需要也可能是没做，计数上无法区分（bug.md §141）；T-NET-11 收口：**net_pipe 管道级 send/recv 正式门禁**（`net_pipe_sendrecv`，26 判线 + 金标 + **15 条反向注入精确红 15/15**）—— 对 pop3/imap/ftp/redis 四协议各起**明文**活服务（复用既有 `*_tls_server.py` 明文口 + 最小 RESP 服务），经 `net_conn_create → connect → send → recv` 端到端发一条命令收一条响应并断言**完整内容**；redis 侧覆盖 **simple string / bulk / integer / error 四种回复型**的 reply→文本渲染，**array 与 nil 两支据实标注为未覆盖**（夹具发不出）。三个真发现（bug.md §145）：① **`connect` 已消费服务端问候** —— pop3/imap/ftp/smtp 的 `hub_*_connect` 内部就读掉 `+OK`/`220`/`* OK`（connect 含握手阶段），**只有 redis 没有问候**；我按「连上后先 recv 问候」写门禁，于是前三个协议第一次 recv 去读一条**已被 connect 吃掉**的首行、稳定红在 `NET_ERR_RECV` —— **这是既有契约不是 bug**，教训是写对拍门禁前先确认「connect 的边界在哪」。② **`imap`/`ftp` 的 `recv_impl` 行为完全同构**（conn 布局一致、都走 `hub_*_read_line_buf`），互换后门禁**不红** —— 注册表里这两行的接线**无法用行为注入证明承重**，「注入了但没红」与「红在别处」一样是失败信号。③ **门禁自己先坏了一次**：`proc_fork()` 时父进程输出还在 stdio 缓冲区、子进程继承一份、退出时再刷一遍 ⇒ 同几行凭空多出一份；`redis_tls.bs` 早年为同一坑在 fork 前加 `hub_fflush(hub_stdout())`，我漏了 —— **fork 前 flush 是起活服务门禁的必备一行**，与业务无关但直接决定金标对不对得上。首轮注入 10/15，**5 条不符全是我的红集登记太窄**（长度判线在 recv 下游必然跟着红、五条 send 共用一个 send_impl、`REDIS_REPLY_ERROR` 是独立条件故 `errtext` 不红才对），修正后 15/15 全过、基线还原 0 红；**一条通用陷阱（非单个夹具的毛病）**：跨进程门禁若用「轮询文件存在 → 再读内容」，而夹具是 `open(path,"w")` 之后才 `write`，则文件在内容写完前就**以空文件出现** ⇒ 读到 0 字节 ⇒ 判线假红；修法是**先写临时文件再 `os.replace()` 原子改名**。本轮扫出四处并全修：`ssh_transport_server` / `mqtt_read_server`（本轮新写）与 **既存**的 `mqtt_tls_server` / `redis_tls_server`（14 格 / 29 格，一直带着这条隐患）。**值得记的是我为它错诊三次**（夹具超时 15s→120s、门禁等待 6s→20s、固定端口→现选端口），三次都没先量；真正的判别信号是**失败恒为恰好一条、且对超时与端口都免疫**。另记一处**掩盖**：`mqtt_read` 当初的抖动是被我「把轮询 6s 放宽到 12s」压住的 —— 那是压症状不是修原因（bug.md §149）；T-DOC-07 第二个落点：**flatbuffers 只读层补 struct 向量原语** —— `fb_vector` 的语义是「元素按 uoffset **逐个解引用**」，而 FlatBuffers 的 **struct 向量元素是内联的**（Arrow `RecordBatch.buffers` 的 `Buffer{offset,length}` 每元素 16 字节内联），对它再逐个 `fb_indirect` 会读到垃圾。Arrow 一度**在调用侧自己算 `vp+4+i*16`** —— 那是**绕过**本层、把这条规则藏进单一消费者且**没有独立门禁**。现已补 `fb_vector_struct` 并给它单独 15 条判据（夹具从 pyarrow 产出的 Arrow RecordBatch 帧抽出），`flatbuf` 门禁 45→**60 格**、注入 14→**17/17**。**判据集一变金标必须同步重生成** —— 忘了更新金标，全量门禁立刻报 `FAIL flatbuf: output mismatch`（单跑该门禁只看「失败 0 项」发现不了）。T-DOC-07 首个落点收口：**Arrow IPC Stream 解码**（`arrow_stream.bs`，门禁 32 格 + 注入 13/13 + 无间隔 6/6 绿）。**只做 Stream 不做 File**：Stream 每帧自带 bodyLength、每个字节归属可就地确定；File 的各列 buffer 偏移挂在尾footer 的 Block 表，其字段序**连续四次未解出**且本机无 `.fbs`、外网不通 ⇒ 不猜。门禁抓出**六个真缺陷**（length 按 i32 读致行数变垃圾 / body 切分靠推算致整列错位 / buffers 当 uoffset 解 / `when` 写成并列致值被覆盖成 null / 首帧坏仍返回信封 / EOS 与坏帧混淆），全已修。**三条注入零红并据实记账**：行数判据分辨不出 i32-vs-i64（夹具行数高 32 位恒 0，两种读法恰好同值）；continuation 检查有**冗余守卫**兜着故单条证明不了；header_type 初值污染被真值覆盖。**整数列整帧明拒**：`Int` 是 union、位宽在 `Field.type` 的 union 值表，缺权威字段序 —— 头注释里「统一按 i64 读」那句是我拍脑袋写的、已被 bodyLength 反证推翻，改正后连反证过程一起留档（bug.md §150）；T-NET-07 方案 A 收结构面：`hub_ssh_proto.bs` 里**纯结构、不碰密码学**的部分（版本协商 / 二进制包定帧 / KEXINIT 组包）接真 API 搬进 `L4-domain/network/hub_ssh_transport.bs`，门禁 `ssh_transport` 35 格。**搬运中查出两处过时读数**：该文件自陈「AES-GCM 原语待实现」**是错的**（仓里早有 `hub_gcm_seal/open`），而所谓「13 个幻影 API」里**有 4 个其实存在**（`cryp_random_bytes`→`hub_tls_rand`、`hash_sha256`→`hub_sha2_*`、`cryp_aes_set_key`→`hub_aes256_*`、`gcm_ghash`→`hub_gcm_*`）—— `_unimplemented/README.md` 与 `scan.sh` 那条「13 个名字全落地才算补齐」的补齐条件据此**作废**，真正仍缺的只有 X25519 一族 9 个（bug.md §147）。T-DOC-07 前提铺好：Arrow IPC 的 schema 是 **FlatBuffers** 编码的，而仓里 `flatbuffer`/`vtable`/`soffset` **全库零命中** ⇒ 新增**通用 FlatBuffers 只读层** `L2-structure/hub_flatbuf.bs`，**对照 flatbuffers 25.12.19 官方参考实现逐项验证**（不是自证），门禁 `flatbuf` 45 格 + 注入 14/14 精确红；四条夹具全由 **pyarrow 产出**，期望值由官方参考实现解出 —— 中途手搓的那张 `two_field.fb` **被官方解析器直接判死**（只有我自己错误的理解能接受）遂删（bug.md §148）；T-NET-12 收口：**mqtt 读侧**（此前写侧齐、读侧**一个读原语都没有**，只有两个**无调用方**的死代码解析器，且 `parse_publish` **只回 topic 不回 payload**）—— 照 `hub_redis` 的 reply 树范式补 `HubMqttPacket` 报文树 + `hub_mqtt_read_packet` + `recv_connack/puback/suback/pingresp/publish` 便捷层，conn 加 `tls_rbuf` 三格（80→96）复用 `net_tlsbuf_fill/getc`；顺带揪出**写侧真 bug**：`hub_mqtt_build_publish` 给了 packet_id 空间却**从不写入**（发出去的是未初始化堆垃圾，实测读回 `0x6273`=`"bs"`），旧门禁只看 topic 标记文件所以一直藏着。两条方法论坑：**BS 乘法两操作数都会求值**，判线写成 `yes(p!=0) * ptr_read_i32(p)` 在包为 null 时直接 **SIGSEGV（rc=-11）**、把「判据红」变成「门禁自己崩」；**夹具相邻字段取值必须刻意不同**，否则偏移类注入读到同一个值、天然无分辨力（且 `want==0` 时 null 包回 0 会**假绿**）。门禁 `mqtt_read` 27 判线 + 15 条反向注入精确红 15/15（bug.md §146）；T-IMG-03 收口：**PNG Adam7 真解交织**（七趟按各自步长散射回标准布局、**每趟独立解滤波**——滤波的「上行」只在同一趟内、不跨趟；散射出的缓冲带行标记 ⇒ 下游直读/调色板路径**一行未改**）。门禁 `png_interlace` 翻转：3 档真实档从「拒」变「放行且**逐格等于金标**」（金标=夹具工具像素公式，独立于解码器），**6 条反向注入精确红 6/6**。**「插入面收窄」的设计**（新逻辑只占「解压后、unfilter 前」一个面、下游全复用）是 JPEG 多零 Run 三轮不收敛的**反面教材**的正解——改核心解码路径时插入面越窄越不容易烧预算。顺带修两个**夹具层**真 bug：`adam7_body` 没跳过「宽或高为 0 的空趟」（1×1 多 3 字节，真解会被长度判死）；**1×1 的 forged 档是定义空缺**（adam7 总长=非交织长，截短截了个空、与真档逐字节相同，本就是合法 Adam7，真解接受它是正确的——不能因「以前被拒」就钉「必须拒」，见 bug.md §137/§142）；T-DOC-06 收口：**LaTeX 与 reStructuredText 编解码器**（`latex.bs` 377 行 + `rst.bs` 330 行，接进 `doc_pipe` 的 `G_DOC_OPS` 11→13 行）—— 两者此前都不存在。LaTeX 侧：`\section`/`\subsection`/`\subsubsection`/`\paragraph` → HEADING（级别 1/2/3/4）、`\title{}` → 文档标题、`itemize`/`enumerate` → LIST（**有序/无序落进 level 位**，否则两份只差编号的文档在 IR 里一模一样）、连续列表项合并成一个环境、未识别环境透传不丢。reST 侧：下划线标题（`=`→1/`-`→2/`~`→3/`^`→4，**固定映射**不按「出现顺序定级」）、无序与有序列表、行尾 `::` + 缩进段 → CODE（**缩进由第一个内容行决定**）、指令 → QUOTE。门禁 `latex` 35 判线 + `rst` 34 判线，**14 条反向注入精确红 14/14**。五个真 bug 全是门禁/注入逼出来的（bug.md §135）：嵌套函数 codegen 被拒（`--check` 过、`--run` 失败）、段落累积分隔符加在末尾（latex/reST **两处同错**）、`\item` 参数是空格分隔不是花括号、`R_PEND` 悬垂导致标题识别时对时错、预读游标不还原吃掉一行。**方法论副产品：规范形夹具 = 编码器输出形状** —— 逐字节往返验「不丢信息」，归一化形状单独钉，两类判据分开写；往返不对称（`::` 移到独立行 / 编号归一化成 `1. ` / 列表符归一化成 `* ` / 块内空行不保留）逐条断言。另记两条语言坑：**`when` 守卫不支持 `or`**（只能嵌套）、**`Bool as I32` 恒得 0**；（bug.md §135）；**P0 第一项（往 L1-L3 收敛）**：新增 `json_escape`（28 格）后 PASS=198。3 份手写 JSON 转义收成 L2 一份 `fmt_json_esc_alloc` —— `lp_jesc`/`bh_jesc` 原是**逐字符完全相同的 40 行重复**（`diff` 过只差函数名），各变成一行；**第三处`cg_escaped_str` 刻意不换**（它是唯一真缺 `c<32` 转义的那份，但只经编译流水线到达、无导出读取口，现有门禁驱动串里没有任何需转义的字符 —— 改行为而无人验是纪律禁止的形状）。换之前发现三处**无任何字节级金标**，故先立门禁再换；另补 `hub_fmt_flow` 3b 档（`fmt_write_json_str` 的 `c<32 → \u00xx` 从没被验过，且挖出 `hi>=10` 那一档是**死代码**）；`fmt_itoa_alloc` 已换 7 处（jsonrpc×3 / p_key / w_key / b_arr_key / hub_http_num_str；另 2 处判定不换，形状不同）——**顺带读出一个真 bug**：JSON-RPC 负 id 只序列化成末位数字（`-123`→`3`、`-5`→`5`，负号都没了），根因是数位循环 `when tmp <= 0: break` 在负数上立刻退出、`digits` 停在 1，第一位数字正好落在先写好的 `-` 那一格；而 JSON-RPC 2.0 的 id 是 String/Number/NULL，**负 Number 在规范内**。先立门禁（红两条）再换（绿），注入把旧写法塞回去**红集精确只有那两条**；第三项逐行读只合并真正逐字符相同的那一对，新增 `file_read_line` 14 判线（CRLF 语义**用字节数验**——CR 是控制字符，印出来两档一模一样）（bug.md §128/§129）；**2026-10-16 JPEG 4 分量转放行**（bug.md §214）：解码收 **4 分量 CMYK（Adobe APP14 transform=0）与 YCCK（transform=2）**（此前明拒）——先还原成 libjpeg/Pillow **报告的** CMYK（`= 255 − 存储值`；YCCK 的 C/M/Y = 夹到 [0,255] 的 R'G'B'），再按 Pillow `convert('RGB')` 的 `(255-C)*(255-K)/255` 转 RGB；夹具 `cmyk_444/420`（Pillow 写，只发 transform=0）与 `ycck_444/420`（独立编码器 `tests/tools/jpeg_write_ycck.py`，Pillow 造不出 YCCK），金标 = Pillow 解回再 `convert('RGB')`，实测 max|Δ|≤3；拒档 13→12；门禁 `jpeg` TO_UNITS 181→**212**，三条反向注入各精确红（去 4 分量放行 / 禁 transform=2 分支 / 去掉 255 取反分别精确红 4/2/4 格）；**2026-10-16 JPEG EXIF 方向与内嵌缩略图**（bug.md §215）：APP1 IFD0 的 Orientation（`0x0112`）1..8 解码后**自动转正**（Pillow `ImageOps.exif_transpose` 八种几何；全局 `j_dec_autorot=0` 回存储序），另加 `jpeg_exif_orientation` / `jpeg_exif_thumbnail` 两只入口（缩略图 = IFD1 的 `0x0201/0x0202`，交由主解码器本身解）；门禁加方向八档 + 小端(II)方向 + 缩略图共 9 张 check_pixels（金标 = Pillow `exif_transpose`／缩略图原样解，**独立裁判**）、关开关回存储序、三条无缩略图、非法方向(9)当 0，TO_UNITS 212→**317**；四笔反向注入红集**精确**（关转正 / APP1 不置位 = 31 行；`j_exu32` 小端拼法退回大端 = 8 行；缩略图长度读错 = 2 行）—— **小端那一笔是 Pillow 的大端 EXIF 照不出来的**，只有手拼的 II 档能照出「先读的 16 位是高半」这个写死；**2026-10-16 JPEG 采样因子 3**（bug.md §216）：T.81 合法范围 h,v ∈ 1..4 **全收** —— 先前只收 `h∈{1,2,4}`、`v∈{1,2}`，把**合法的 3** 明拒（`rej_hv3` 那张拒档钉的正是这个错误前提）；上采样**按 (fh,fv) 对**判，混合档 (2,3)/(3,2) 的 2 那一维**也不**做三角（单维判会错）；夹具 `samp31/13/32/23`（Y 3×1/1×3/3×2/2×3，独立编码器产出，色度用**缓坡**让滤波显形，实测 max|Δ| 全 3）+ **自洽**拒档 `rej_samp5`（h=5）；**3×3 三分量 = 11 块/MCU 超 T.81 上限、libjpeg 拒，故不进夹具**；三笔反向注入红集精确，TO_UNITS 317→**349**；**2026-10-16 JPEG 渐进五档 + DRI/RSTn 编码 + EXIF 写侧**（bug.md §217/§218/§221/§222）：`jpeg_encode_prog` 此前硬编码 4:2:0，与 `j_enc_pssm` 同一张五档表（0=4:2:0 1=4:2:2 2=4:4:0 3=4:4:4 4=4:1:1），SOF2 采样字节由 `j_enc_pssm` 选；系数按补全 MCU 网格存，交错扫描无条件铺满虚拟块（§217 实测：不补会与 libjpeg 差 max|Δ|=70）。渐进 AC 精化 ZRL 校正位只发「落进这 16 个零窗口」的那几位（§218，20×20 半块档否则 max|Δ|=145~155）。编码器写 DRI/RSTn（`j_enc_dri`，每 N 个 MCU 一个，末格抑制跟随 libjpeg，§221）与最小 Exif 方向标签（`j_enc_orient` ∈1..8，`j_enc_exif_be` 选 II/MM，段长 34，像素不动，§222）。门禁 `jpeg` TO_UNITS 349→**925**（§217 +119、§218 +80、§221 +217、§222 +150），外设裁判链 `jpeg_enc_dump.bs`→`jpeg_enc_ref.py`（libjpeg 解回 `.ref`）：五档×{基线,渐进}×{16×16,20×20}+灰度 40×40+EXIF 11 张，43 条全被 libjpeg 认，BS-vs-libjpeg max|Δ| 3~4；反向注入 `inject_jpeg_exif.py` 9/9、`inject_jpeg_restart.py` 9/9 | **算术/无损/分层 SOF 变体（bug.md §223）**：记为**未收**，SOF3/SOF5-7/SOF9-11/SOF13-15 继续明拒，门禁不增加判线。**★§224 推翻 §218/§223 的同一句前提**（两节都写着「libjpeg 是 8-bit 编译，造不出 12-bit 夹具，**故无独立裁判**」——**这句是错的**）：独立裁判一直可得，只是要去 **`apt-get source libjpeg-turbo`** 用 **`-DWITH_12BIT=1`** 编出 cjpeg/djpeg；顺带查出**一处规格层面的实质错误**：**12-bit 不能用 SOF0**（T.81 里 12-bit 属扩展顺序 SOF1，SOF0 只定义 8-bit；IJG 亦强制，`jcmarker.c:517` `data_precision != 8` ⇒ 非基线 ⇒ 发 SOF1，`-baseline` 压不住），故 §218 那张 SOF0+P=12 夹具是非规格形状、而 BS 侧又明拒 SOF1 ⇒ **真 12-bit 文件一律解不出**。**现 SOF1 转放行 + 六张真 IJG 夹具**（`g12_grad/check/zigzag/ramp/noise/wide`，金标 = **IJG djpeg 解回**而非原图，实测 BS-vs-IJG max|Δ| 最坏 **2**）、8-bit SOF1 正例 `sof1_8bit`（原 `rej_sof1` 那份字节转正）；反向注入两笔**精确红**（撤 SOF1 放行 ⇒ 恰 6×`g12_*.decode`+`sof1_8bit.decode`+units 守线，**SOF0 那条仍绿**；篡改 `g12_noise.ref` **一个 u16** ⇒ 恰 `maxdiff`+`over` 两格红）。TO_UNITS 925→**986**。**★§225 彩色 12-bit 已收**（SOF1 三分量、输出 u16 RGB）：常量**照抄** `jdcolor.c` —— `FIX()` 与 `BITS_IN_JSAMPLE` 无关，8/12-bit 共用同一段 `build_crange_tables`，随精度变的只有 **中心 128→2048** 与 **上限 255→4095**；改前色度那三行把 128/255 写死 ⇒ 12-bit 偏差是**整档**的（注入实测 ≈3400）。顺带修掉**重复定义**（IDCT 内联 + 色度硬编码各写一遍，本次漏改的正是后者），提成 `j_center`/`j_maxs`/`j_clN`。夹具 `c12_444/422/420/chroma/sat`，金标 = djpeg 转回 **RGB** 的 u16 平面；实测 max|Δ| 3/3/4/3/3，注入「只改色度三行」红集**精确**为 5 张 `c12_*`、**灰度六张全绿**。TO_UNITS 986→**1031**。**★§226 12-bit 渐进（SOF2）已验、零实现改动**：载体一直通（progressive 一律发 M_SOF2，BS 早收 SOF2），§218 那句「渐进 12-bit 未单独验」是**判据缺口不是实现缺口**。夹具 5 张，max|Δ| 1/2/2/3/4。★**查出一处结构性退化的夹具形状**：quality 95 时 DC 量化步长=2、块 DC=4m ⇒ 低两位恒为 0 ⇒ **DC 精化那一位永远是 0**，注入「丢位」时五张新夹具**零红**；改 `PROG_QUALITY=75`（步长 8）后立刻红 —— 与 §206 的 EOBn 退化形状同一族。**证不了的那一格如实记账**：DC 精化整整丢一位只差 1 样本级、埋在 1~4 噪声底里；8-bit 靠往返不变量（base-vs-prog 必须 max|Δ|=0）抓住，12-bit 拿不到它（****12-bit 编码侧已收**（2026-10-18，bug.md §228/§229）：全局 `j_enc_bps` 选 8/12-bit，12-bit 走 **SOF1**（12-bit 属扩展顺序，SOF0 只定义 8-bit）、中心 **2048**、写 u16；判据**两道**缺一不可 —— 金标档 `enc12_*`（**真 IJG 12-bit djpeg** 解我们产的流 ⇒ 钉「别人能读」）**对编码器回归不敏感**（注入①实测 7 档金标一条没红），活体档 `enc12rt_*`/`enc420rt_*`（门禁里现编现解、对原图 ⇒ 才对编码器敏感）；★三处真缺陷由反向注入量出：**`j_fdct` 乘积在 i64 里回绕**（12-bit 满量程块把乘积推到 1.0e19 > i64 上界 ⇒ 实测一系数真值 +12680 被算成 −3707）、**色度输入读侧忽略 bps**（6 处）、**渐进入口守卫挡死 12-bit**（使新算的 bps/SOF2/precision 全成死码）；注入 `inject_jpeg_enc12.py` **7 条全承重**（期望格逐条核对、族外新红算失败）。★**两把尺子不能混用**：金标档容差只能在**同一裁判口径**下定 —— `-nosmooth` 让 IJG 用最近邻、本仓用平滑，同一条流量出 190 vs 4，那是**尺子**的差不是被测对象的错；4:2:0 的容差改成**现场推**（同图案 8-bit 控制档 d8 ⇒ 界 16·d8+32，实测 d8=13 ⇒ 界 240），不照着坏读数定常数**）；注入「补到错位置」可证路径确实被执行。**注入方法论**：第一版注入连 `j_br_bit` 都不调 ⇒ 位流错位红 48 行，那是「读位」失败不是「用位」失败；注入必须**只动被测的那一处语义**。TO_UNITS 1031→**1076**。**★§227 补一条钉不住的拒档**：§225 的 `prec==12 && nfc==4` 明拒**没有夹具钉**。第一版拿 12-bit 三分量档把 Nf 由 3 改成 4，实测**钉不住**（删掉守卫后门禁输出**逐字节相同** —— 那份文件本身就不合法）；正是「拒档要改在真字段上、且改完必须仍然合法」的又一例。正确做法：拿本来就合法的 8-bit 四分量档 `cmyk_444.jpg` 把 **P 由 8 改成 12**；注入红集**精确一行** `rej_cmyk12.jpg.reject`。TO_UNITS 1076→**1077**。**★§228 PQ=1（16-bit 量化表）12-bit**（两张 `g12_pq1_*`）、**★§229 12-bit 编码侧落地**（三处真缺陷：i64 回绕 / 色度读侧忽略 bps / 渐进入口挡死 12-bit；判据两道 —— 真 IJG 金标档 + 活体往返档，缺一半都不算收）、**★§230 算术编码 SOF9 已收**（libjpeg-turbo **普通 8-bit 构建默认带算术**，`cjpeg -arithmetic` 直接产 SOF9 ⇒ **独立裁判一直可得**，§223 的「无裁判」前提又一次被推翻；实现路上查出**四个独立缺陷**：状态机表**写入步长错**（I32 一项 4 字节却按字节偏移写 ⇒ 互相覆盖，**源码看着完全正常**、只有运行期内存与源码逐字节对拍才现形）、**DC 是有符号 16 位**、**DAC 布局全错**（真布局是每项 2 字节）、**虚拟块必须用本帧熵解码器**；另：**段流从真标记续接**（记 pos-2）、**算术档无 DHT 段**）。TO_UNITS 1077→**1270**。**★§231 渐进算术（SOF10）已收**（`cjpeg` 的 `-arithmetic` 与 `-progressive` **可同时给** ⇒ 产 SOF10 ⇒ **独立裁判一直可得**，§223 的「无裁判」前提**第二次**被推翻；SOF10 = **四道扫描** + **逐扫描的 DAC** + **`Al` 左移**；★**顺序算术是 DC+AC 合解的**，不是「DC first 扫描」；★**本轮最贵的教训**：别把**已验证**的顺序算术路径整体重写（第一版改写后顺序档 max|Δ| 1→255，症状像「AC 没实现」极具误导性）⇒ **从 §230 的已提交版本重新起**、把 §231 打成纯增量补丁；★上下文是**格数组**，一律走 `j_xs`/`j_xg`（又踩了一次「格数组 vs 字节偏移」，与 §230 三① 同族）。TO_UNITS 1270→**1302**。**★§232 JFIF 版本号写歪已修**（版本号是**两个字节**，本仓写 `j_w16(out, 1)` ⇒ 版本 0.01 ⇒ 真 IJG 对**每张**自产流 warn `unknown JFIF revision number 0.01`；像素全对但**外部元数据是坏的**）⇒ 两处改成 `01 01` ⇒ **警告消失**；★**只动元数据、不动像素的缺陷，往返像素比对完全分不出** ⇒ 新判据 `check_app0_ver` **直接读那两个字节**；注入 `inject_jpeg_app0.py` 两条全承重。TO_UNITS 1302→**1304**。**★§234 无损 JPEG（SOF3）已收**（libjpeg-turbo 3.0 起有 cjpeg/djpeg 无损，3.2.0 当裁判；解码 P=2..16、灰度/RGB、预测器 1..7、Pt、DRI、首行 1-D、类别 16；编码 `jpeg_encode_lossless` 写 SOF3 + APP14 transform=0 + 分量 ID R/G/B，DRI 归一化；45 张独立解码档 + 8 张本仓编码档交外部 djpeg + 8 张拒档，门禁 `jpeg_lossless` **493 判线**、注入 **10/10**）。★反向注入 `inject_jpeg_arith.py` **十一条全承重、族外附带 0**（含一条专门守「顺序档是 DC+AC 合解」的注入）；★**算术档的重启标记**改了三版才对（终版 = IJG 的 `unread_marker` 模型）；★**DC 精化那条路径在像素级上没有判据覆盖**（真实缺陷只偏 1 级，被 IDCT 舍入吃掉）—— 是**判据的缺口**，诚实记名。**★§236 顺序算术写侧（SOF9）已收**（2026-10-22）：`jpeg_encode` 的 `j_enc_arith=1` 写 SOF9+DAC、不写 DHT，8-bit 灰度/RGB、`j_enc_ssm` 五档、DRI=0；外部裁判链 `jpeg_arith_enc_dump.bs`→`jpeg_arith_enc_ref.py`（真 IJG `djpeg`）→门禁 `jpeg_arith_enc` **172 判线**、注入 **8/8**（12 张 `.ref` 全部无警告解回）。★实测一个**数据相关**真 bug：`j_ae_encode` 的 `zc`（待发 00 计数）/`sc`（待发 0xFF 栈）发射后未清零 ⇒ 同一批字节重复发出；BS 自解仍「自洽」，真 `djpeg` 报 `extraneous bytes before marker 0xd9`，4:2:2 先露头。修法为发射分支末尾 `zc=0`/`sc=0`，门禁的**活体字节比对**专钉。★方法论：第一版注入把 `k <= K` 反过来，预期红 0 —— 查实两组 AC 上下文**初态相同**，交换标签是**对称操作**，码流逐字节不变；必须改成「所有 k 都挤进 189 组」才是承重注入（21 红）。**仍明拒**：渐进算术的**逐次逼近精化扫描**与**带 DRI**（明拒，不静默降级）。**★§237 12-bit 顺序算术写侧已收**（2026-10-22）：算术写侧再收 **12-bit** —— 写 **SOF9 precision=12**（**不是 SOF1**：SOF1 是哈夫曼那条扩展顺序，混了外部 `djpeg` 直接拒；这是 §224「12-bit 不能用 SOF0」那个坑的算术侧翻版）；新增 7 张 12-bit 夹具（灰度 2 + 彩色五档子采样），外部 `djpeg` 解回 **16-bit** 平面（maxval=4095）按 u16 小端入库 `.ref`，门禁 `jpeg_arith_enc` 判线 172→**289**、反向注入 8→**9/9**（新增「precision 写 8」⇒ 恰 7 条 12-bit 活体字节红、8-bit 档全绿）；实测 BS-vs-libjpeg max|Δ| 1~5（容差 8、越界 0）。**★§238 带 DRI 的顺序算术写侧已收**（2026-10-22）：算术档的重启**不是**哈夫曼那套「补 0 到字节边界」，而是 **终止本段算术码 + 发 RSTn + 复位 QM 状态与条件化状态**（IJG `jcarith.c:emit_restart` 口径，与解码侧 `process_restart` **必须对称**）；新增 3 张带 RSTn 的夹具（灰度 ri=2 ⇒ 5 个标记 / RGB 4:2:0 ri=1 ⇒ 3 个 / 12-bit 灰度 ri=1 ⇒ 3 个），外部 `djpeg` 解回**无警告**，门禁判线 289→**338**（新增 DRI 段的值、RSTn 个数与**编号序列**）、反向注入 9→**14/14**（新增五条：不终止本段 / 不发标记 / 不复位 QM / 不清条件化状态 / 不复位 DC 预测）；★顺带修回两条**被静默跳过**的注入（`inject_jpeg_restart.py` 因「间隔计数」判据在源里写了两份而模式不唯一 ⇒ 9 条只跑 7 条）⇒ 判据收到一处 `j_rst_hit`、该工具回到 9/9。**★§239 渐进算术写侧（SOF10）已收**（2026-10-22）：`jpeg_encode_prog` 在 `j_enc_arith=1` 时改走 SOF10 —— **DC 首扫（交错）+ 每分量一道 AC 首扫**（Al=0，无逐次逼近精化）；★**DAC 必须写在 SOS 之前**（IJG `emit_dac`）、**每道扫描重置 QM 与条件化状态并终止本段算术码**（IJG `start_pass`/`finish_pass`）—— DAC 写错时本仓解码器**连自解都对**（默认值恰好相同），只有外部 `djpeg` 照得出错像素；DC 扫描铺满 Y 的**补全网格**（含虚拟块）、AC 扫描走**真实网格**。新增 6 张夹具（灰度 / 12-bit 灰度 / RGB 4:2:0、4:2:2、4:4:4 / **23x19 的 4:2:0**），外部 `djpeg` 解回**无警告**，门禁判线 338→**419**、反向注入 14→**18/18**（新增四条：DAC 写到 SOS 之后 / 扫描前不重置 QM / DC 扫描末尾不终止 / AC 扫描走补全网格）；★**夹具形状退化**照实记：16x12 那批的补全网格与真实网格相等 ⇒ 「AC 走真实网格」照不出来（注入实测 **0 红**），补一张 23x19 的 4:2:0（4x4 vs 3x3）才钉住；SOF10 路径也**消费** `j_enc_orient`（写 EXIF 方向标签，与另外三条写路径同一处调用）。**★§240 渐进算术的逐次逼近精化已收**（2026-10-22）：全局 `j_enc_pal=1` 走**首扫 Al=1 + DC/AC 精化**（Ah=1、Al=0）—— 相机产的那种形状（灰度 4 道 / 彩色 8 道扫描；**DC 精化那道不发 DAC**，IJG `emit_dac` 的规则）；★**点变换两边取整方向不同**（DC `>> al` 向下、AC `|v| >> al` 向零，写反了整图偏）；新增 4 张夹具，外部 `djpeg` 解回无警告（32 条算术流全绿），门禁判线 419→**471**、反向注入 18→**22/22**；★强不变量：带精化的渐进流与顺序算术流经外部 `djpeg` 解回**逐样本相等**（max|Δ|=0）。**★§241 渐进算术带 DRI 已收**（2026-10-22）：重启单元随扫描类型而变（**交错**扫描按 MCU 数、**非交错**扫描按**块数**），每道扫描的标记**编号从 RST0 重来**（T.81 §B.1.2.2），DRI 段写在第一道 SOS 之前；新增 3 张夹具，外部 `djpeg` 无警告（35 条算术流全绿），门禁判线 471→**549**、反向注入 22→**25/25**。 |
> | 突变脚本 | `tests/mutate_*.py` **13 个**（改坏判据必须红，含「按构造量不出来」的诚实记账）；另有 `tests/tools/inject_*.py` **35 支**反向注入工具（2026-10-31 实测 `ls tests/tools/inject_*.py | wc -l`；上一读数 33，差额是压缩域那两轮新立的 `inject_zlib_enc.py`（§281 八格）与 `inject_deflate_dyn.py`（§282 十七格）；每支登记「承重 / 声明缺口 / 崩溃」三档红集，跑前强制 `BASE == 被测源` 逐字节相同 + 基线必须绿，bug.md §266 把「崩溃」升为一等证据形式） |
> | 交叉验证 | **7 条** `tests/*cross*.sh`（2026-10-31 实测：`bshost_cross` / `codegen_cross` / `compile_pipe_cross` / `lexer_cross` / `parser_cross` / `reject_input_cross` / `sema_cross` —— C 引导器与 BS 复刻**逐字节一致**；★`ls tests/*cross*` 会数出 **8** 个，多出来的那一个是 `tests/bshost_serve_cross.py` —— 它是 `bshost --serve` 的联机对拍件而不是 `.sh` 门禁，**同一族「计数」在文档里要先把 glob 的边界说清**）；`sema_cross` 语料 = 全仓 `.bs` 逐只走一遍（★本行此前写「全仓 420 文件 fail=0」是**旧语料规模**的读数，2026-10-31 实测全仓 `.bs` = **647** 只；本轮实印的 `files=… pass=… fail=…` 在下方 §282 收口处随跑随记）；LSP 走全语料诊断差分门（`python3 tests/bslsp_corpus.py bin/bslsp`） |
> | 联机传输 | http **9/9**、https **13/13**（mock，断网可重放） |
> | 统一内部表示 | **20 支格式**建同一枚 `HubIrModel`（**12 document + 8 data**，2026-10-31 实测 `ls L4-domain/codec/document/*.bs` = 12、`ls L4-domain/codec/data/*.bs` = 10 而其中 `base64`（字节转换工具）与 `table_csv`（`HubTable` 直转）按裁决**不落信封契约** ⇒ 8）；★上一读数「15 支（9 document + 6 data）」差的正是那五支：document 侧 `svg`（§106）/ `latex` / `rst`（§135），data 侧 `proto_schema`（§121）/ `arrow_stream`（§150）—— 口径跳变**不是一次改动**而是**四轮的产出从没回写这一行**）—— 与 §118 同族，只是这次对不上的是**总纲自己**；媒体域 `HubVideo` 已带**音轨参数 + 字幕轨**（`HUB_VIDEO_SIZE` 176→236→**368**，bug.md §262/§268），定时文本另有独立 IR `HubSubtitle`（176 字节，cue 记录 24 字节、时间轴 U64 µs、取样口径半开 `[start,end)`，bug.md §267）由 `srt` / `vtt` 两支 codec 读写；`HubAudio` 新增 `layout`（声道掩码 @44，尺寸不变）⇒ 多声道不再被折成立体声（bug.md §264/§265） |
> | 代码规模 | L1 **4,519**（14 支）· L2 **4,091**（16）· L3 **1,972**（11）· L4 **67,518**（131，含 `compiler/` 那 9,793）· L5 **2,738**（5）· L6 **17,777**（42）· `core.bs` **366**（2026-10-31 实测 `find <层> -name '*.bs' | xargs cat | wc -l`；★上一读数 L1 1,917 / L2 3,701 / L4 41,765 / L5 2,083 / L6 16,279 / core 360 是**好几轮之前**的，其中 L4 那 +25,753 行主要是图像域与音视频域那几轮，本行**没有逐轮归因**，只标实测日期 —— 这一行此前从未随轮次回写，是本轮清点出的**最大一处文档滞后**） |
> | 编译器 | C 引导器 **6,259 + 3,300**（`bootcompiler/compiler.c` + `bootcompiler/bscc_runtime.h`，**根信任**）；BS 侧复刻 **9,793**（`L4-domain/compiler/*.bs`，差分交叉验证）（2026-10-31 实测 `wc -l`；上一读数 5,817+3,151 / 8,835） |
> | 文档 | **31,744 行 / 28 份 `.md`**（2026-10-31 实测 `find . -name '*.md' -not -path './.git/*' | xargs cat | wc -l`），含**缺陷账本 `bug.md` 21,185 行**（逐断言 + 突变证据 + 不可测记账）；其余单列：顶层 README 1,232、`hub.md` 458、`ARCH_REVIEW.md` 371、`bootcompiler/lang_spec.md` 2,285、`L6-app/agent/README.md` 1,553、`plans/*.md` 8 份（★上一读数「14,300+ 行 / 账本 7,100+ 行」早已是好几轮前的了） |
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

## 零、快速开始（3 步）

> 本章是**唯一**不必读完全文就能动手的部分。其余十三章回答「为什么这样设计」。
> 完整发布计划与验收标准见 [`plans/release_readiness.md`](plans/release_readiness.md)。

### 0.1 前置

| 平台 | 需要 |
|---|---|
| Linux | `gcc`、`make`、`libtcc-dev`、`zlib1g-dev`、`bash` |
| Windows | MinGW-w64（`gcc` + `mingw32-make`）、**Git Bash**（门禁脚本要 bash / timeout / mktemp） |

TCC 运行时树（`tcc/`）与 Windows 的 `libtcc.dll` 已随仓库提供，不必单独安装。

### 0.2 构建

```bash
make                # ① C 引导编译器 → bin/bscc
make bootstrap      # ② 用 bscc 造四个 .bs 交付物 → bshost / bslsp / bsagent / bsclientgui
make test           # ③ 一键门禁（15 道）
make demo           # （可选）GUI 示例：tab 条 + 四页控件 → out/gui_demo/*.png
```

Windows 把 `make` 换成 `mingw32-make`。

> ★**第 ② 步是必须的**：`tests/run.sh` 默认用 `bin/bshost`，而它是构建产物、不入库
> （`.gitignore:3-7`）。在补上 `make bootstrap` 之前，这条命令**任何文档都没写过**
> —— 干净 clone 跑不了门禁，症结就是这一格空白（仓里曾实测并留证：干净 worktree 里四张 agent 门禁全红）。

### 0.3 第一条程序

```bs
# hello.bs
import "core.bs"

fn main() -> I32:
    hub_println("hello, bs" as string)
    return 0
```

```bash
bin/bscc hello.bs --run          # 编译并运行
bin/bscc hello.bs --check        # 只做语法/语义检查
bin/bscc hello.bs --json-errors  # 机器可读诊断（agent / CI 用这个）
bin/bscc hello.bs -o hello       # 产出可执行文件
```

### 0.4 出问题时先看这张表

| 症状 | 原因 |
|---|---|
| `include file 'stdio.h' not found` | 内嵌 TCC 没定位到 `tcc/include`；确认从**仓库根**调用，且 `bin/libtcc.dll` 存在 |
| `undefined symbol 'BeginPaint'` | 缺 Win32 导入库；`tcc/lib/` 下应有 `user32.def` / `gdi32.def` / `ws2_32.def` |
| `0xC00000FD`（栈溢出） | 用的是旧的 `bin/bscc`（2 MB 栈帧那版）；重新 `make` |
| Windows 下 `make test` 报 bash 找不到 | 装 Git Bash 并加进 PATH |

> 基线状态与剩余阻断项见 `plans/release_readiness.md`（阶段 4 起）。
> 2026-11-01 实测：`bin/bshost tests/cases/apng.bs --run` → `rc=0`、**失败 0 项**
> —— 此前那条 `apng` SIGSEGV 已闭合；`all_gates` 现为 **15 道**（道数以
> `tests/all_gates.sh` 的 GATES 数组为唯一真相）。★2026-11-14 起**这台 Windows 机器
> 也能出全套读数**：bash 是 WSL 的、`bin/bshost` 是 PE32+，经仓库内相对临时路径 +
> `WSLENV` + `wslpath` 三件互操作（bug.md §291），15 道一键门禁与全量 `run.sh`
> （金标按运行时平台回落，`proc_capture` 等平台语义案有 `<案>.<平台>.out` 真相）
> 在本机均有读数；Linux CI 的绿读数由 `.github/workflows/ci.yml` 认领。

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
| ① 完整体系、从头到尾的重构 | **成立，但有一个必须说出的例外** | 六层 + `core.bs`；扫描 **201 文件 / 201 干净 / 0 错误**；**227** 个离线门禁（`tests/run.sh` 2026-10-28 实测 `PASS=227 FAIL=0`）、13 个突变脚本 `tests/mutate_*.py`、8 条交叉验证脚本 `tests/*cross*`（bshost / bshost_serve / codegen / compile_pipe / lexer / parser / reject_input / sema）；文档 14,000+ 行（含 **7,100+** 行缺陷账本） | **根信任仍是 C**：`bootcompiler/compiler.c` 5,817 行 + `bscc_runtime.h` 3,151 行。BS 侧编译器 8,835 行，但当前职责是**差分交叉验证**（`--emit-tokens` / `--emit-ast` / `--check` 的 stderr 与 rc 逐字节一致），不是产物生成者。自举脚手架是常规做法，但「从头到尾」这句话必须带这个尾巴 |
| ② 工作流均可分解为代码 | **在「可判定」这一侧成立；不可判定的一侧没有划界** | §七 doc 全流程＝`doc_full_flow` 等门禁，产物逐字节可重放 | **这条现在近乎不可伪证**，因而不可伪证的命题撑不起上面整条链。严谨写法是：「凡**可判定**的步骤都归约为代码；不可判定的判断留给模型，模型**只负责产出待判定的数据**」。那条界就是 `ui_validate_tree` / `tree_validate_plan` ——「校验要么真跑、要么不存在」 |
| ③ 主体从人变为大模型 | **成立，是唯一的根因判断** | 它的直接产物：无控制流关键字（写了就 E 诊断）、显式偏移、单一风格、**诊断必须带改法**（`tests/errors.sh` 10/10，每族都带「改法：」） | 无。这条是全仓库最扎实的一处 |
| ④ 语言/编译器/LSP 是模型使用的工具 | **三条全部成立，且 LSP 侧有比预期更硬的凭据** | 语言：`lang_spec.md` 2,118 行 + §9.2 风格唯一 + 布局纪律；工具面：`tool_compile` 的 `--json-errors` 回灌给模型；**LSP：`bslsp_corpus.py` 拿全仓库每一支 `.bs` + `tests/errors/` 的反例逐个 didOpen，断言它 `publishDiagnostics` 的路径/行/列/消息与 `bscc --check` **逐条相同**，并跨轮断言 RSS 平稳** | 无。补一句**写法**上的建议：`bs_lsp.bs` 只有 93 行，薄是**架构义**的（一个壳），但范式若要主张「LSP 是模型用的工具」，还该补一条**交互面**的门禁（悬停/跳转/补全给不给得对）——现在量的是「诊断一致性」，不是「编辑体验」 |
| ⑤ Hub 是统一内部表示 | **在「可被模型读写的域」已证成；在字节域与像素域刻意不成立** | **20 支格式**建同一枚 `HubIrModel`（**12** document + **8** data，2026-10-31 复算 `grep -l ir_model_create L4-domain/codec/*/*.bs \| wc -l`），一个 kind 集、一套错误码 | 必须收窄措辞：图像 / 密码学 / 网络包 / GUI 帧 / agent 状态都**不走** `HubIrModel`，它们走 `HubSlice` 这枚三字段载体。准确说法是「**载体统一、载荷不解释**」——像素与字节域的统一在载体而非语义。这不是缺陷，但写成「统一内部表示」而不划界，就是一个撑不住的普适命题 |
| ⑥ agent 是核心、长期稳定运行 | **成立，且是投入最重的一处** | P0～P7 已落地；8 件工具 + `tool_guard`；会话/预算/取消/调度；常驻宿主；知识底座 ckb；三档基准。L6 16,279 行里 agent 占主体 | 「闭集大小是拍的」这条自己已认（12 件控件、8 件工具、6 格预算）。P8 的 **G6 已落地**（`agent_ui_page_roundtrip`，S6.1，2026-11-01） |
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

### 2.4b 压缩族：一条不走三支柱的数据通路

★**这一节此前在总纲里一个字都没有**（2026-10-31 文档核实时发现：五层文档、`ARCH_REVIEW.md`、
`hub.md` 全都在讲文档/渲染/网络三支柱，而压缩是**第六条独立通路**，只在 `L4-domain/README.md` 里有表）。
它值得单列的理由不是「多了一个功能」，是**它的判据形状与别处不同**：

| 件 | 位置 | 公开 API（2026-10-31 实测 `grep -hoE 'fn hub_[a-z0-9_]+'`） |
|---|---|---|
| DEFLATE 解压 + zlib 容器 | `L1-base/hub_deflate.bs` | `hub_inflate`（stored / fixed / dynamic 三档全收） |
| DEFLATE **压缩侧** | `L1-base/hub_deflate_enc.bs` | `hub_deflate_stored` / `hub_deflate_fixed` / `hub_deflate_dynamic` / `hub_deflate_best` |
| 校验和 | `L1-base/hub_crc32.bs` · `L1-base/hub_deflate.bs` | `hub_crc32`（`hub_crc32.bs`）· `hub_adler32`（`hub_deflate.bs`） |
| LZ4 **块级** | `L1-base/hub_lz4.bs` | `hub_lz4_block_encode` / `hub_lz4_block_decode` / `hub_xxh32` |
| 容器层 | `L4-domain/compression/`（**5 支**：`hub_zip` `hub_gzip` `hub_bzip2` `hub_bzip2_enc` `hub_lz4_frame`） | `hub_zip_parse` / `hub_zip_encode` / `hub_zip_add` / `hub_zip_find` / `hub_gzip_encode` / `hub_gzip_decode` / `hub_bzip2_encode` / `hub_bzip2_decode` / `hub_lz4_encode` / `hub_lz4_decode`（**帧级**在 `hub_lz4_frame.bs`，与块级那两个不同名，不是遮蔽） |

**它的裁判不是自己**：这一族每一支都拿**外部工具**当独立读手 —— 系统 `gzip` / `python3 zlib` /
`bzip2` 二进制 / `python3 bz2` / LZ4 帧格式手搭夹具，**绝不允许拿本仓编码器的输出当金标**
（`bug.md` §277 那条「拿被测实现的输出当真理」就是这一族立的规矩）。
判据因此是**双向的**：外部产的必须能解，本仓产的必须被外部解得开。

**门禁五道**（`bash tests/compression_gates.sh`，它把「**到底跑了几道**」也当判据，少于五道即红 —— §277 的起因就是这五道此前不在任何一键路径上）：
`deflate_roundtrip` · `gzip_roundtrip` · `zip_roundtrip` · `bzip2_roundtrip` · `lz4_bzip2_roundtrip`。
**反向注入**另有 `tests/tools/inject_deflate_dyn.py`（十七格）、`inject_zlib_enc.py`（八格）等，
每支跑前强制「基线 == 被测源」逐字节相同 + 基线必须绿。

★**未收的能力**（诚实记账，见 `plans/gap_todo.bs`）：zstd / brotli / xz-LZMA / snappy **不实现、只记缺口**；
PNG 写侧目前仍只发 stored 块（`hub_deflate_best` 就位两轮而未接线）。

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
- 方法集现状：`initialize` / `session/new` / `session/prompt` / `session/cancel` / `session/permission`，
  另有 `ui/event`（客户端通知，键名 `session/page/i/e/v`，与 gui README §6.2 同一份定义）与
  **反向请求 `ui/show`**（`host_show_frame` 装配 + `host_show` 泵给对端）——
  两侧闭环由 `tests/cases/agent_ui_page_roundtrip.bs` 端到端钉住（S6.1 已落地）；
  图形客户端 `bsclientgui` 的 stdin 已带解复用：含 `"jsonrpc"` 按 `ui/show` 解并回一行确认，
  其余仍按 `ui_page_show` 直出的树文本（联调管道 `tests/probe/ui_show_line_probe.bs`）。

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

**目标**是覆盖 libtcc（JIT）· 本地 GCC · mingw-w64 · NDK clang · 鸿蒙 clang 五路。
**当前实际（2026-11-01）**：`.github/workflows/ci.yml` 已落地，**Linux 一路**（build-and-smoke
必须全绿：构建 + 冒烟 + 静态扫描 + 三交叉；gates 跑 15 道一键门禁但 `continue-on-error` ——
转硬性的判据是「CI 上出现一次 `全部 15 道门禁通过`」，在那之前一个长期红的门禁与没有门禁同类）；
Windows/MinGW 两条仍是本机手工验证（构建链与踩坑记在 `plans/release_readiness.md`），
NDK / 鸿蒙只是「设计上可扩展」。**注意**：仓库尚未首次提交（S1.2 ⏸），这份 CI 配置**还没有
真正在 CI 上跑过一次** —— 「配置存在」与「CI 绿」是两件事，后者要等提交之后才有读数。
★原文曾把上面五个并列写成「CI 覆盖……任何一边失败都是 bug」—— 那是一句**没有实现的陈述**，
按本仓自己的口径（§118「清单与实现对不上」）属于必须改正的那一类：要么接 CI，要么如实写现状。

### 6.3 系统构成

| 组成 | 位置 | 职责 |
|------|------|------|
| **ByteStream 编译器（bshost）** | `L4-domain/compiler/` ～ `L6-app/compiler/`、`bin/bshost` | **主力编译器**：.bs → C99 → 内部集成 libtcc（exe / 进程内 jit）；配置 `bin/bshost.json` |
| **LSP 服务（bslsp）** | `L5-pipe/lsp_pipe.bs`、`bin/bslsp` | 长驻 stdio 语言服务，配置 `bin/bslsp.json`。**能力边界**：诊断回灌已落地（`publishDiagnostics` 与 `bscc --check` 逐条一致，`bslsp_corpus.py` 钉）；悬停/跳转/补全等交互面**待建**（release_readiness S9.1 甲案，按 D3 默认执行；补齐留到 1.0 前） |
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
bash tests/spec.sh                     # 规范一致性：两侧各自对上 lang_spec.md 明文（21 案，判「两边一起错」，与 *_cross 互补）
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
bash tests/l123_consumers.sh           # L1–L3 消费者：新加一个上层没人 import 的模块就红（bug.md §154 一族，闲置面只能被看见）
bash tests/runtime_sync.sh             # `bootcompiler/runtime.bs` ↔ `bscc_runtime.h` 一一对应核对（extern 声明与 C 实现两侧不许单边增长，§207）
bash tests/inject_base_sync.sh         # 反向注入基线同步：每个 `tests/tools/inject_*.py` 的 `tests/data/*_inject_base.bs` 必须与被测源逐字节相同
bash tests/utf8_out.sh                 # 金标输出必须是合法 UTF-8（半个汉字的坏字节会让 diff 读出「改了字」而不是「改了数」，§242）
bash tests/compression_gates.sh        # 压缩族五道金标案逐道跑，并把「到底跑了几道」也当判据（少于五道即红，§277）
bash tests/memory_wired.sh             # 记忆通道「有读取方」：`L6-app/agent/memory/store.bs` 不许只剩它自己的测试当唯一引用者
bash tests/no_line_continuation.sh     # 全树机检「表达式不能跨行」：踩中时诊断空泛指不出位置，只能靠二分截文件（§97）
bash tests/all_gates.sh                # 一键门禁：上面十五道自判红绿的依次跑完 + 总红绿（2026-10-14 新增；2026-10-26 起含 utf8_out，2026-10-30 起含压缩族门禁，2026-10-31 起含 `name_uniq`，2026-11-01 起含 `inject_restore_gate` 与 `parser_diag_gate` ⇒ **默认集十五道**（道数以 `all_gates.sh` 的 `GATES` 数组为唯一真相）；2026-10-31 整轮实测 13 分 21 秒（同轮两次读数 13m21s / 13m28s），其中 compression_gates 一道约 2 分；★新增那一道本机实测 139–140 秒，**加进去之后的整轮读数尚未复测** —— 没有落盘日志的时长不写）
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
  ★原写「当前基线 **PASS=158 FAIL=0**（2026-10-07 实测）」——「当前」两字会随下一轮变质：**2026-10-31 复算 = PASS=235 FAIL=1**（唯一红为图像域既存 `apng` SIGSEGV），见顶部「离线门禁」那一行。全离线不出网；`agent_loop_min` 例外地**真起子进程编译**
  （`bin/bscc`，无网络），期望文件只落判定码、不落诊断正文，故编译器改版不牵连本例。
  §7.2 的全流程走查即门禁 `doc_full_flow.bs`：含磁盘读入/落盘、IR 查询编辑与日志计数、
  持久化回读、以及逐码对号的异常路径。
- **诊断质量**：`tests/errors.sh` 10/10——报错必须给出改法，不许裸 `type mismatch`。
  这条不是体验问题：诊断文字是模型自我修正的**唯一输入**（§六 核心指标之二）。
- **全库扫描**：`tests/scan.sh` 基线不增长——实测 **`total_errors=0`**、`files=clean=212`（2026-10-31；同一条命令的旧读数是 180，该行未标日期。`files`/`clean` 随新增文件同步增长，判据是**错误总数 = 0**）。
  那一批幻影 API 错（2026-10-31 实测：两个文件共 **1,184** 行 = 152 + 1,032，引用而全仓无定义的函数 **19 个 / 50 处调用** —— `fe_*` 有限域 9、`x25519_*` 7、`cryp_*` 2、`gcm_ghash` 1；**无任何模块 import**；scan 当时的报错数是 48，与 50 不同口径，别互相核对）
  已挪进 `L4-domain/network/_unimplemented/`，由 `scan.sh` 显式跳过并在那一层的 README 里写明补齐条件；
  **理由是判据不能被一个能力缺口写成基线**（bug.md §78.17）。
  扫描目录含 `L6-app`。
- **顶层函数重名**：`tests/name_uniq.sh`，判据是**每个文件的 import 闭包内，同一顶层函数名
  只能被一个文件声明**——BS 没有命名空间，闭包里出现两个同名声明时后者遮蔽前者，
  于是类型不同的同名函数会在**我没碰过的调用点**报类型错（bug.md §101：这一类红过 10 个用例）。
  不是「全库不许重名」（各用例各写各的 `c1`/`b2i` 是常态，全库重名几百处），
  而「同一闭包里不许有两个声明」——遮蔽只在这时候才发生。
  **读数**（2026-11-01 复算 `bash tests/name_uniq.sh`）：`files=627 closures_with_dup=0 dup_pairs=0`
  （★这一道 2026-10-31 之前**只能手动跑**、从没进过任何一键路径，所以 §282 那个同名遮蔽它「查得到而没人查」；
  已接入 `all_gates.sh` 作第十二道。旧读数 `477 个文件`（§12.1b 原表）随语料增长到 647；
  2026-11-01 起排除 `tests/data/parser_diag/` 那 26 份**故意写坏**的反例后为 **627**）。
  ★**2026-11-01 起编译器自己也会报**（release_readiness S8.2）：同名同类型 `fn` 在同一个
  import 闭包里第二次出现时发 `[E0003] 函数 'x' 已在同一个 import 闭包内声明过`（`compiler.c`
  与 `semacore.bs` 同改，两处措辞逐字节一致）。本闸因此从「唯一的闸」变成「第二道闸」——
  它仍然管编译器**看不见**的那些：整支不在任何 import 链上、只剩在 `_unimplemented/` 里的孤儿文件。
  边界：两个**不同文件**的同名 `fn` 恰好同文件同列时编译器会放行（按 line/col 判同一节点），那种
  情况由本闸在源码文本层兜住 —— 两道闸各自管一半，都在默认集里。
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
- **规范一致性门禁**（`tests/spec.sh`，**21 案**，2026-10-31 实测 `pass=21 fail=0 total=21`；★本行原写 14 案）：要求 `bin/bscc` 与 `bin/bshost`
  **各自**对上 `bootcompiler/lang_spec.md` 的**明文**，而不是互相对。
  **差分抓「两边不一样」，抓不到「两边一起错」** —— 而差分门禁对后者永远绿
  （`ARCH_REVIEW.md` §3.1 那句「`lang_spec.md` 63 个代码块一次也没被执行过、以规范为判据的门禁**零个**」
  ★是**当时的**状态，现已由本门禁闭合，但块数应读作 **61**（`grep -c '^```bs' bootcompiler/lang_spec.md`）；
  且**没有「代码块 ↔ 案」映射，所以本文不报块级覆盖率**，见 ARCH_REVIEW §5.2 的追加读数）。本门禁**期望手写自规范，缺期望时报「不许现生成」** ——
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
- **测试夹具层**（`tests/helpers/gate_lib.bs`，2026-11-15 新增）：通用「机器事实」助手
  （`winpath` / `pjoin` / `slurp` / `has_s` / `have` / `yes` / `runcode` / `runlog` /
  `gate_dir` / `exe_name`）只有一个出处，**判据不进夹具**（want 多少永远是各案自己的）。
  迁移纪律三条写在夹具文件头：金标零变化 / 重复 ≥3 处才收编 / **收编即删本地副本**
  —— 同签名重名会被 E0003 红，这条红线就是迁移进度的量具（已迁：
  `flag_unknown` / `noarena_flag` / `forwhile_nocrash`，金标逐字节不变）。
- **平台层收口**（bug.md §291 第十节）：临时目录的唯一出处是 `hub_path_tmpdir()`
  （TEMP → TMP → /tmp；此前 `proc_tmpdir` 与各案硬编码 `/tmp` 三处各说各话，盘一换读数跟着变）；
  `system()` 返回值的归一收在 `proc_run_code`；`hub_sys_close` / `hub_recv` /
  `hub_trust_load_system` 的 Windows 分支与来龙去脉同见 §291 第十节。
- **账本索引**：`bug_index.md`（2026-11-15 首次生成：主节 186 / 显式 § 条目 88）由
  `tests/tools/bug_index_gen.py` 生成，`--check` 核对**过期即红**（bug.md 变了索引不改，
  check 退出码 1；做过反向验证：手改索引一字 check 即红，重新生成回绿）。

---

## 十一、扩展指引（往表里加东西）

| 想做的事 | 动作 |
|----------|------|
| 新文档格式 | L4 写 `xxx_decode/xxx_encode`（IR 原生），`doc_pipe.bs` 的 `G_DOC_OPS` 表字面量加一行，`model_type` 填 `HUB_IR_MODEL`（详见 §11.1） |
| 新渲染目标 | 实现 `fn(arena, 根句柄, out) -> I32`，`render_pipe.bs` 的 `G_RENDER_OPS` 表字面量加一行（A2UI 的 `"a2ui"` 目标即走此路，§五之 5.3，`render_pipe.bs:484`） |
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
             └─ DocFormatOps 表                 ★ 唯一改动处（G_DOC_OPS 表字面量加一行）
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

**第 2 步：表加一行**（`L5-pipe/doc_pipe.bs` 的 `G_DOC_OPS` 静态表字面量）：

```bs
let G_DOC_OPS: [DocFormatOps; _] = [
    DocFormatOps { format: "json" as Ptr, decode: json_decode, encode: json_encode, free_model: doc_free_ir, model_type: HUB_IR_MODEL },
    …
    DocFormatOps { format: "rst" as Ptr, decode: rst_decode, encode: rst_encode, free_model: doc_free_ir, model_type: HUB_IR_MODEL },
    DocFormatOps { format: "jsonl" as Ptr, decode: jsonl_decode, encode: jsonl_encode, free_model: doc_free_ir, model_type: HUB_IR_MODEL }
]
```

★**本节原先教的写法已经作废**（原文：`*(r as *DocFormatOps) = DocFormatOps {…}` 逐行写入 +
`DOC_FORMAT_COUNT: 9 → 10` 手工同步，还特意写了一段「注意：COUNT 常量与实写行数靠人工同步 —— 加行忘改计数 = 表越界写」）。
那正是 `plans/static-table-literal.md` 要消灭的东西，**该计划档已落地**：
现在表是 `let G_DOC_OPS: [DocFormatOps; _] = [...]` 的**字面量**，行数由字面量推导，
唯一查找点 `doc_find_ops` 用 `countof(G_DOC_OPS)` 取界（`doc_pipe.bs:111/128/131`），
**新增格式 = 加一行，没有手工计数要同步**，「加行忘改 COUNT」这一类缺陷在结构上消失了。
渲染侧同形：`let G_RENDER_OPS: [RenderTargetOps; _] = [...]`（`render_pipe.bs:480`）+ `countof`（`:492`）。
在册行数（2026-10-31 实测 `sed -n '/let G_DOC_OPS/,/^\]/p' L5-pipe/doc_pipe.bs | grep -c 'DocFormatOps {'`）= **12** 支。
补 `import` 这一半仍然要做 —— 表里那一行引用的 codec 函数得先被 import 进来。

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

### 12.1b 完成度：一张可核对的账（原表本轮实测，2026-09-28）

不给百分比——百分比的分子分母都可以调，而**下面每个数都能自己复算**。

★**下面这张表是 2026-09-28 那棵树的快照，它已经不是现状了**（保留是为了让「当时怎么判的」可复核）。
**2026-10-31 复算**，同一批维度、同一条复算命令：

| 维度 | 2026-10-31 实测 | 怎么复算 |
|---|---|---|
| 库文件（扫描口径） | **212 个，212 干净，0 个错误** | `bash tests/scan.sh` |
| 门禁范围 | **243 案 + 25 单元件 + 1 计划档 = 269 件**，236 在跑、33 跳过、**欠金标 0** | `find tests/cases tests/L1 tests/L2 tests/L3 plans -maxdepth 1 -name '*.bs' \| wc -l` |
| 离线门禁 | **PASS=235 FAIL=1**（唯一红 = 图像域既存 `apng` SIGSEGV）；`errors.sh` **10/10** | `bash tests/run.sh`（收尾带 `SCOPE=` 守恒行） |
| 代码规模 | L1 4,519/14 · L2 4,091/16 · L3 1,972/11 · **L4 67,518/131** · L5 2,738/5 · L6 17,777/42 · `core.bs` 366 | `find L? -name '*.bs' \| xargs wc -l` |
| 编译器 | C 引导器 **6,259**（`compiler.c`）+ runtime **3,300**（`bscc_runtime.h`）；BS 侧复刻 **9,793** | `wc -l bootcompiler/compiler.c bootcompiler/bscc_runtime.h` · `find L4-domain/compiler -name '*.bs' \| xargs wc -l` |
| 统一内部表示的覆盖 | **20 支格式**建同一枚 `HubIrModel`（**12 document + 8 data**） | `grep -l ir_model_create L4-domain/codec/*/*.bs \| wc -l` |
| 文档 | **31,770 行 / 28 份 `.md`**（缺陷账本 **21,185**） | `find . -name '*.md' -not -path './.git/*' \| xargs wc -l` |
| GUI | 8 模块 + **10 张门禁**，`gui_render_headless` 逐区像素取证（`region(` 调用 **52** 处、最大判线号 **2456**） | `ls L4-domain/gui/*.bs` · `grep -c 'region(' tests/cases/gui_render_headless.bs` |
| 交叉 / 注入 / 突变 | `tests/*cross*.sh` **7** 道 · `tests/tools/inject_*.py` **35** 支 · `tests/mutate_*.py` **13** 支 | `ls tests/*cross*.sh tests/tools/inject_*.py tests/mutate_*.py` |
| agent 长跑 | **两张**：`tests/agent_soak.py`（单会话 arena）+ `tests/agent_session_soak.py`（多会话建/用/关） | 缺 `bin/bsagent` 时 SKIP 不 FAIL |

★**这一轮复算查出来的不是某个数，而是一种形状**：原表里「15 支格式（9 document + 6 data）」这一格
在写下之后变成 20 支（12 + 8），而**没有任何一处文档跟着动** —— 也就是说这张表的问题不是「写错了」，
是「**写完就不再被复算**」。
所以本仓现在对口径的做法是：**每个读数带实测日期 + 带复算命令**，日期过期时命令还能跑。

以下为 2026-09-28 原表：

| 维度 | 实测 | 怎么复算 |
|---|---|---|
| 库文件（扫描口径） | **180 个，180 干净，0 个错误** | `bash tests/scan.sh` |
| 顶层函数重名（BS 无命名空间） | **627 个文件、闭包内重名 0 处**（2026-11-01 复算；同日编译器侧也开始报 `[E0003]`） | `bash tests/name_uniq.sh` |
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
| Agent | P0～P7 落地；8 件工具 + `tool_guard`；P8 的 G1～G5 落地，**G6 未落地** | `L6-app/agent/README.md` §一 |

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

已落地的部分（L1～L6 六层、**20 支格式同一枚 IR**、三支柱、编译器主力化与差分自举、
八件工具与守卫、常驻宿主、知识底座、三档基准、GUI 渲染十门禁）与只定契约的部分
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

> AI生成
