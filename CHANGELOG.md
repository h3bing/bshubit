# 变更记录（CHANGELOG）

本文件记**对外发布**的变更。版本号的单一真相在 `bootcompiler/compiler.h` 的
`BSCC_VERSION`（口径见 `plans/release_readiness.md` S2.3 与 `DEPENDENCIES.md` §4）；
条目不重复写版本号，改版本时上表列出的各处一起改。

格式参照 Keep a Changelog；条目标注的是**实测日期**，不是「本轮」。
凡是本文件写下的读数，都应当能在当前树上就地复算（命令见 `README.md` §12.1b）。

---

## [Unreleased] — 0.1.0

**状态：尚未打 tag。** 发布就绪度以 `plans/release_readiness.md` 的
Definition of Done 为准。DoD 第 5 条要求「有 CHANGELOG、有 tag」——
本文件是前半句；tag 排在 S1.2（首次提交）之后。

### 交付物

- `bin/bscc` —— C 引导编译器（`make` 产出）
- `bin/bshost` / `bin/bslsp` / `bin/bsagent` / `bin/bsclientgui` / `bin/bsagentgui` /
  `bin/bsclient` —— 由 `bscc` 编译 BS 源码产出，**不入库**，必须经 `make bootstrap` 生成

### 语言与编译器

- 自举定点：`bshost` 产出的 C 与 `bscc` 产出的 C 逐字节一致
  （`tests/bshost_fixed_point.sh`）
- 与 C 引导器的三道交叉差分：词法 token 流、语法 IR 序列化、语义诊断文本
  （`tests/lexer_cross.sh` / `parser_cross.sh` / `sema_cross.sh`）
- 顶层函数同名遮蔽检测：同一 import 闭包内两个同名同类型 `fn` 会让「先 import
  的那份赢」；2026-10-31 先由门禁指名到文件:行（`tests/name_uniq.sh`），
  2026-11-01 起**编译器自己也会报** `[E0003]`（`compiler.c` 与 `semacore.bs` 同改，
  bug.md §284）。两道闸覆盖面不同：编译器管「被编到的」，门禁管「没被编到的」
- `static_assert` 的非字符串 message 诊断由 `(E0011)` 改为 `[E0011]` —— 圆括号
  形状不匹配规范 §18.2 的「输出含 `[E` 前缀即失败」消费约定，会让这条诊断在
  工具链眼里**等于没报错**（2026-11-01，release_readiness S8.1）
- **view 布局的编译期断言**（2026-11-01，S7.1）：`gen_view` 为每个 view 在产物 C 里生成
  `typedef char __bsl_<View>[(sizeof(<View>) == <total>) ? 1 : -1];`，C 的实际布局与
  BS 的 `@偏移` 声明不一致时编译直接失败 —— 规范 §7.1 的「字节级一致」从「设计上成立」
  变成「编不过就发现」。配套 `tests/view_layout_gate.py`（第十五道门禁）用探针交叉核对

### 运行时与域库

- L1–L4 分层：base / structure / 领域 codec / 应用层
- 图像：PNG（含 Adam7 解交织）、JPEG（基线 / 渐进 / 算术 / 无损 SOF0·1·2·3·9·10，
  8-bit 与 12-bit，CMYK/YCCK）、GIF、BMP、PNM、ICO、TIFF、APNG
- 音视频：WAV、AIFF、AV 同步、GIF/APNG 动画、视频编码与 XIMG
- 文档：XML（命名空间作用域 / CDATA / DOCTYPE 明拒）、CSV 方言、LaTeX、
  reStructuredText、protobuf（wire 层 + 描述符驱动解码）
- 结构：JSON、FlatBuffers 只读层、Arrow IPC Stream、BSON
- 网络：HTTP/TLS、SMTP/POP3/IMAP/FTP/MQTT/Redis、SSH（含 X25519，2026-11-17 落地，
  `_unimplemented/` 已清空）、SSE、JSON-RPC


### 2026-12-10 / 12-11 增补（实测）

- **PNG / APNG 写侧接真压缩**：`png_encode` 与 `apng_encode` 改走 `png_zlib_best`
  （`hub_zlib_encode` 三档取最小，失败退回直存）。同一张渲染样例 **16516 → 2198 字节
  （-86.7%）**，Pillow 外部裁判照常读回；APNG 夹具同步重落（T-IMG-PNGZLIB 收口）
- **APNG 调色板动画**（色型 3 + tRNS）：PLTE/tRNS 由块流捕获，索引展开成 RGBA 面；
  夹具 `vp_2f_4x3_pal` 由 Pillow 写出、像素真值由构造表给出并经 Pillow 读回复核
- **AES-128**：`hub_aes` 的轮密钥编排参数化为通用 Nk/Nr，新增 `hub_aes128_new`；
  FIPS 197 附录 B/C.1 与全零向量经 openssl 复核。`hub_gcm` 增加 128 位入口
- **TLS 1.3 客户端**：`L4-domain/network/hub_tls13_con.bs`（`0x1301`，
  RSA-PSS 与 ECDSA P-256 证书、多张证书的链、HelloRetryRequest 的 P-256 重试、
  服务端请求客户端证书时回空 Certificate、应用数据收发）；
  `hub_tls_con` 默认 `BS_TLS13=auto`（同连接协商：发双版本 CH，服务端选 1.2 就交给
  1.2 状态机，不重连），`BS_TLS13=0/1` 可强制版本。
  与 `openssl s_server -tls1_3` / `-tls1_2` 端到端互通，新门禁 `tests/tls13_con_gate.sh` 9 臂
- **ECDSA P-256**：`hub_p256_ecdsa_verify` + `hub_x509_pubkey_ec`
- **HEAPGUARD 确定性档**：`BS_HEAPGUARD_GUARD=1` 时 Tier-2 每块带 guard page，
  越界写当场 SIGSEGV（门禁新增 D 档）
- **LSP 能力**：definition（含跨文档）/ completion / hover / documentSymbol /
  references / workspace/symbol / rename；新门禁 `tests/bslsp_features.sh`（25 条判据）
- **Windows 头撞名判据**：`tests/name_uniq.sh` 增扫 winapi 宏/typedef 与 BS 顶层名的交集
- **摘除 `hub_cert.bs`**（被 `hub_x509` 取代、零引用）

### 2026-12-14 对账与修补（实测）

这一轮以文档对账为主，另修了构建依赖、`run.sh` 组级超时与一处测试双重释放三处缺陷；每个数都在当日树上复算过。

- **规模**：六层 `L1-base`～`L6-app` 共 **305 只 / 160,256 行**（L1 14/4,544 · L2 16/4,615 ·
  L3 11/1,972 · L4 204/116,706 · L5 6/4,867 · L6 54/27,552）；全树已入库 `.bs`
  **930 只 / 303,062 行**。根 `README.md` 的 §六 表与 §一 交付形态表同步。
- **文档管道**：`L5-pipe/doc_pipe.bs` 的 `G_DOC_OPS` 实测 **45 支格式**（此前文档写 28/29 支）；
  根 README、`docs/总纲.md`、`L5-pipe/README.md` 同步。
- **门禁**：`tests/all_gates.sh` 的 `GATES` 数组 **41 道**（不是 15/22/39 道）；
  `tests/ci.sh`、`.github/workflows/ci.yml`、`docs/总纲.md` 的现行口径同步，
  历史快照原样保留并标注「当时读数」。
- **回归资产**：`tests/cases/*.bs` **351 案**、`tests/expected/` **363 份金标**、
  `tests/L1..L3` **25 件**；`tests/scan.sh` 实测 **305/305/0**（不是 288 或 310 案那一档）。
- **模块清单**：`L1-base/README.md` 总计 4519 → **4544 行**；`L2-structure/README.md`
  的 `hub_ir` / `hub_path` / `hub_slice` 三行与总计（302/4091 → **326/4615**）重算；
  `hub.md`（GUI 领域现 13 支 / 21 件控件 / 后端已落地；codec 目录现 16+28 支；
  `codec_registry` 不再写「零调用者」）、`L4-domain/README.md`（`apng` 案与金标已入库且
  SIGSEGV 已修、TLS 客户端现状与 SAN 校验）、`L5-pipe/README.md`（LSP 已实现方法补全）、
  `L6-app/README.md` 与 `L6-app/gui/README.md`（21 件控件、measure 已装、`WIDGET_MAX=23`）
  一并按 2026-12-14 实测改正；`bootcompiler/README.md` 的 `compiler.c` 行数改 7,558。
- **构建**：`Makefile` 的 `.bs` 交付件依赖从「只挂主源」改为「主源 + 全树库源」
  （`BS_LIB_SRCS`，`$(wildcard …)`）。此前改库模块后 `make` 认为产物是新的，`bin/`
  与源码静默漂移且默认门禁不红（2026-12-14 实测 `bshost_only_rebuild` → `ok=3 fail=4`）；
  改后 touch 一只库源即触发六个交付件整批重编（实测 6 道编译、6.9 秒）。
- **`tests/run.sh` 单案超时改为进程组级**（D-13）：此前裸 `timeout` 只杀直接子进程，
  实测 `bshost tests/cases/redis_tls.bs` 的孙进程会被 PID 1 收养后继续存活。
  现复用 `tests/lib/cross_timeouts.sh` 的 `cross_pg_timeout`（setsid + 整组 TERM→KILL，
  退出码归一 124）；helper 同时补了「正常退出也收尸」和「进程已退出不空等」两处
  （快路径 1.3 秒 → 0.01 秒）。合成挂死实测 rc=124 / 3 秒 / 无残留。
- **`tests/run.sh` 跳过成分分组**：`field_fnptr_repro` 的原因短语（负例诊断件）此前落进
  「其它」那一格，现单列为「负例诊断件：由 errors.sh 判」（单案实测分组输出）。
- **量具的量具复跑**：`bash tests/gatebite_gate.sh` → **PASS（31/31 档全落期望位）**，
  `real 12 分 20.1 秒`（此前的红项是 `inject_base_sync` 基线落后，已在上一条修掉）。
- **`sema_cross` 的 OOM 隔离档**：第一遍全量 `all_gates` 实测 **40/41 PASS**（35 分 27 秒），
  唯一红是 `agent_budget` 读成「退出码 137 vs 0」；`dmesg` 证实 OOM killer 杀掉了
  `bscc`（本机 3.3 GB，`JOBS=nproc=4`，单份 `--check` 峰值实测约 1.4 GB）。
  同一道门单跑 **PASS 1012/1012**（13 分 19 秒）⇒ 是掷硬币式假红。修法：任一侧
  rc=137 的结果在全部并发结束后**串行重跑该文件一次**，仍 137 才算红；重跑份数打印。
  分片验证 `CROSS_SHARD=0/100` → 11/11 PASS。**第二遍全量复取：41/41 PASS**
  （`real 36 分 32 秒`，`rc_all=0`）；**最终树**（含 ws/net_pipe 改动与基线重落后）
  再取一遍：**41/41 PASS，`real 34 分 0.3 秒`，`rc_all=0`**；mqtt 接线后的最终树再取：**41/41 PASS，`real 33 分 40 秒`，`rc_all=0`**；收口遍（agent 压缩/收敛守卫/路径修复后）：**41/41 PASS，`real` 33 分 16.9 秒，`rc_all=0`**。
- **net_pipe 的 mqtt 行接通**：connect 现在消费 CONNACK（此前它留在流里，第一次
  `recv` 永远读到 CONNACK 而不是调用方等的东西），send 接 `hub_mqtt_write`，
  recv 把 `hub_mqtt_read_packet` 渲染成文本（PUBLISH 交 payload；CONNACK / PUBACK /
  SUBACK / UNSUBACK / PINGRESP / DISCONNECT 各有固定文本）。新门禁 `net_mqtt_pipe`
  （`tests/tools/mqtt_echo_broker.py` 最小回显 broker），金标
  `tests/expected/net_mqtt_pipe.out`；`net_pipe_implicit_tls` 的 mqtt 夹具补回 CONNACK。
- **net_pipe 的 ws 行接通**（D-26 收口）：connect 改用客户端 `hub_ws_connect`
  （TCP + Upgrade 一次完成），handshake 改为校验，send/recv 接 `hub_ws_send_binary` /
  `hub_ws_recv`。同轮修了帧层三处：`hub_ws_recv` 返回**载荷长度**（原返回 opcode）、
  遵守 `out_cap`、用 `net_recv_all` 读满整帧（TCP 分段不再错位）；
  `hub_ws_send_frame` 的扩展长度改**大端**（200 原被对端读成 51200）、补 64 位长度档、
  部分写判失败。新门禁 `net_ws_pipe`（本地 `tests/tools/ws_echo_server.py` 回显服务
  + 126 扩展长度档 200 字节），金标 `tests/expected/net_ws_pipe.out`。
- **宿主指针校验改用活登记表**：`host_is_host` 原先直接读 `h` 的头部，`host_free` 之后
  就是 use-after-free；HEAPGUARD guard 档下 `agent_host` / `agent_multi` 当场 SIGSEGV。
  新增 `HostLive` 登记链（`host_new` 登记、`host_free` 摘除、**命中之前只比指针**），
  两案 guard 档现 **rc=0**（`agent_host`「失败 0 项」、`agent_multi` `P=85 F=0`）；
  guard 档 agent 全族 25 件 **PASS=24 FAIL=0 SKIPPED=1**（6 分 11.8 秒，与普通档同读数）；
  `heapguard_gate` 6/6 PASS。
  同轮把 `AgentHost` 的尺寸注释对齐到代码的 224（`agent_host.bs` 原注 216、形状文档原写 176）。
- **JSON ⇄ IR 的 DOC 投影**：`json_enc_node` 原先把 DOC 落到 `null` 兜底 ⇒ 文档树投影成
  JSON 时整棵消失。现定义 `["$doc", {"t":块类型,"l":级别,"v":载荷}, …]`，编码/解码对称
  （块 tag = `t + l*256`）。新案 `json_doc_ir`（12 判线），`bshost` 与 `bscc` 输出逐字节相同。
- **`anim` 工具（第十八件工具）**：时间轴脚本 → 校验 → 逐帧渲染 `HubVideo` → APNG 落盘，
  回路径/帧数/字节数。门禁 `agent_anim` 5 判线，agent 全族 30/0/1。
- **多模态内容通道（第一半）**：`MsgLog` 新增 `MSG_ROLE_USER_RAW`（内容已是 JSON 原文），
  wire 对这类 user 行原样嵌入 `content` 而不加引号转义 ⇒ 可以携带
  `[{"type":"text",…},{"type":"image_url","image_url":{"url":"data:image/png;base64,…"}}]`。
  `agent_llm_min` 新增一格：`raw_content=1 raw_quoted=0 role_user=1`，两侧一致。
- **`doc` 渲染成图片**：`to=png|bmp` 时把 `from` 文本解成统一 IR、经 `renderdocpipe`
  光栅化并以二进制落盘到工作区 `out`，回「路径 + 字节数」（模型据此修正再重试）。
  `doc_convert_tool` 4 → **10 判线**，产物用 Pillow 独立读回是 800×138 RGB 真图。
- **文档 IR 接入视频/音频/3D 嵌入**：HTML 解码把 `<video>` / `<audio>` / `<embed>` /
  `<object>` 解成 `DOC_BLOCK_EMBED`（`mime\tname\tpath`；mime 优先取 `type` 属性，
  否则按扩展名 mp4/webm/mp3/wav/png/gif/glb/gltf/obj/stl…），编码按 mime 回
  `<video>` / `<audio>` / `<embed type>`。新增 `doc_embed` 门禁（10 判线）与
  `html_roundtrip` 门禁（9 判线：七个块级元素 + 编码标签 + 再解码块数守恒），
  `bin.bshost` 与 `bin.bscc` 输出逐字节相同。IR 只存引用，媒体本体仍归
  `HubImage` / `HubVideo` / `HubScene3D`。
- **最简单的代码生产探针**（LongCat-2.5 直连；脚本落 `/tmp`、不入库）：A 平方表 **1 轮**、
  B 求和 **1 轮**、C 大写计数 **2 轮**（E1008 带改法，一次修好）、D view 布局 **4 轮**、
  E 库 API **4 轮仍未过**（连续四次幻觉 `doc_pipe*` 名字）。结论：纯逻辑一次过；类型错误
  靠诊断可自修；view / 运行时 API 要 3–4 轮；**库 API 没有检索就修不动**（agent 的
  `api_lookup` / `api_detail` 正是补这一格的机制）。顺带发现 D-28。
- **轮内动态压缩**（D-29 ① 的一半）：`orch_compact_log` 在 token 预算过半后，把较早的
  TOOL 正文换成一行标记（保留最近 6 条全文；USER/SYSTEM/ASSISTANT 不动；幂等）。
  新案 `agent_compact`，两侧逐字节相同。65k live 复跑仍烧尽（9 轮 / 21 工具 / 0 写），
  说明还要做 ② 收敛策略。
- **CKB 索引过期**：`--ckb-scan` 现在总是丢弃旧索引并按源树重扫（此前先装载旧索引，库改了也照用）。实测第二次启动打印「丢弃旧索引，按源树重扫」，索引随即重建。
- **MCP 接入 agent**：服务器登记表 + `bsagent --mcp "<command>"` 启动即拉起并登记，
  退出统一关停；网关工具 `mcp` 默认 `RISK_EXEC + APPROVE_ALWAYS`。
- **修 Tier-2 所有权 bug**：MCP 客户端、缓冲与 `HubSubproc` 壳曾用 arena 分配，
  而 agent 每轮 `hub_arena_reset` ⇒ 退出释放时段错误。改成 Tier-2（`HubSubproc` 结构拷入真堆），
  `--mcp` 启动+EOF 退出实测 **rc=0**。
- **MCP 网关工具 `mcp`（第十六件工具）**：`list` 列服务器与 `tools/list` 原文；`call` 转发
  `tools/call`（`arguments` 先验合法 JSON）。`RISK_EXEC + APPROVE_ALWAYS`，需要
  `--allow-net` 或审批通道。新门禁 `agent_mcp`（7 判线：list 含 echo、call 回显、
  未知服务器 `-1`、非 JSON 参数 `-3`、空文本结果算成功）。
- **MCP 客户端协议层**：`L6-app/agent/mcp/client.bs`（`mcp_open` / `mcp_tools` / `mcp_call` /
  `mcp_close`；逐行 JSON-RPC、半行缓冲、按 id 匹配响应、error.message 与
  result.content[0].text 两路）。新门禁 `mcp_client`（本地 mock 服务器），两侧逐字节一致；
  Windows 分支据实跳过。下一步是把 MCP 工具接进 agent 注册表（网关工具或动态行）。
- **子进程取消级联**：`HubSubproc` 子进程 `setsid` 自成组，`subproc_close` 有界回收
  （WNOHANG 轮询 2 秒 → `kill(-pgid, 9)` → 再收）；`hub_setsid` 重新登记进 runtime 面。
  门禁 `subproc` 增 `sp.kill.bounded`（`sleep 30` 不理 stdin EOF，关停实测 2.27 秒）。
- **子智能体 `task` 工具（第 17 件）**：宿主经 `ToolCtx.subcfg` 挂 `SubCfg{exe,argv}`，
  工具起进程外子会话并完成 ACP 三跳，结果行交回父模型；凭据不进 argv。
  门禁 `agent_task` 4 判线，agent 全族 29/0/1。
- **双向 stdio 子进程抽象 `HubSubproc`**：把 `agent_channel` 的父子管道形状抽到
  `L4-domain/system/hub_process.bs`（spawn / send / read / close / free；读端非阻塞、
  stderr 不并入协议通道）。新案 `subproc`（`cat` 回显 14 字节逐字节相等），
  `bshost` 与 `bscc` 输出一致；Windows 分支据实跳过（`execvp` 未实现）。
- **MCP 模板与 Sculta 实测**：新增通用 stdio 探针 `tests/tools/mcp_stdio_probe.py`
  （initialize → tools/list → 可选 tools/call）；对 Sculta 的 MCP server 实测通过：
  4 个工具（eval/inspect/tx/export），`eval` 返回真实几何（V=8 F=6 WT=ok vol=1.0）。
  配置样例与接入边界写进 `plans/mcp_integration.md` §六。
- **计划节点强制**：下一个可做节点是 `produce` 时，只放行 `write`/`edit`（落盘）与
  `plan`（重报）；继续检索/读取被拒，并把节点 id 与目标路径交回模型。
  `agent_compact` **38 判线**（action 在前放行；produce 就绪后 read 拒 / write 放 / plan 放）。
- **任务级 API 预取**：首轮从任务文本抽 ASCII 片段检索 CKB，带层级标签渲染 top-6（≤900B）
  成「候选 API（未核实；落笔前用 api_detail 确认）」，纯中文任务不硬凑查询。
  `prompt_build` 三格判据：有候选 / 命中 `main_work` / 纯中文无候选。
- **`context` 工具（第十五个工具）**：模型主动看上下文用量（行 / 工具行 / 工具字节 / token），
  或丢弃较早的工具结果正文（保留最近 K 条、幂等）。`agent_compact` **33 判线**覆盖核心，
  `bshost` 与 `bscc` 输出逐字节相同。
- **按工具名的精确放行**：`--allow-tool a,b`（逗号分隔）登记进 `tool_guard` 的放行名单，
  `APPROVE_ALWAYS` 一档里只放这些工具；`agent_tools` 两格判据（在名单 → 放行，
  不在名单 → `-12`）。这是 MCP 服务器/工具风险策略的落点。
- **静默权限策略（第一档）**：`bsagent --allow-net` 打开 `tool_guard` 对 `APPROVE_ALWAYS`
  一档的自动放行（默认关 ⇒「无通道即拒」的规矩不变）。`agent_tools` 加两格：
  策略关 → `code=-12`；开 → 执行成功（`ok=1 code=0`）。区外写仍由路径围栏拒绝，不在本档。
- **计划完整状态持久化（P0-3 收口）**：计划档现在是
  `{"nodes": <申报原文>, "state": [{id,st,at,vd,err?}, …]}`，恢复时用
  `tree_node_restore` 写回 state/attempts/verdict/err；旧纯文本档兼容。
  `agent_host` t31 判「done + attempts 原样恢复」，agent 全族 29/0/1。
- **计划结构持久化（P0-3 MVP）**：`tool_plan_install_text` 在安装成功时记住申报原文；
  `agent_host` 轮末把**未完成**的计划写到 `<store>/<account>/plan_<session>.txt`，
  下一轮入口重放安装，计划完成后删除。`agent_compact` **30 判线**
  （安装 → 原文 → 清树 → 重放，计数一致；两侧逐字节相同）。
  边界：只恢复结构，节点 state/verdict/attempts 由本轮证据重判。
- **预算档位 `--profile`**：`quick` 64k token / 24 轮 / 10 分 · `standard` 256k / 48 轮 / 30 分 ·
  `long` 1M / 100 轮 / 1 小时；显式 `--max-*` 按命令行顺序覆盖档位。依据是本日 live 读数：
  简单生成 103k、多文件 358k、复杂单文件约 400k、定点自修复 509k。
- **CKB 引导复测（新索引，65k）**：9 轮 / 10 工具 / 1 写 / 1 编译 / 66,804 token 用尽；
  产物仍有 `&n`（已废止）、`hub_print(n as string)`（用法错）、从工作区 import 不到 L4 模块三处错。
  ⇒ 引导把探索成本压下来了（工具 20 → 10），但 **65k 仍不够**。
- **CKB 引导复测（新索引，128k）**：17 轮 / 26 工具 / 2 写 / 2 编译 / 133,736 token 用尽；
  产物 `work.bs` 自己声明了 `extern fn hub_file_read_all / ptr_calloc / ptr_read_i32 / ptr_free`
  （用 extern 声明把 E1005 压掉），最终链接报四条 `undefined symbol`。⇒ 仍不正确：
  模型会用**自造 extern** 绕过「未定义函数」诊断，这是下一道要补的判据。
- **CKB 用层标签与提示**：每条检索结果带 `[L1]…[L6]` / `[RT]` / `[TEST]` 层级标签；
  `api_lookup` 在结果前印一行「优先复用 Hub 现有类型/模块；裸指针与 `hub_*` 运行时调用
  只在 L1/FFI 边界，L2 及以上禁止直接调 `hub_ptr_*`/`hub_mem*`/`hub_alloc`」；
  系统提示（`PB_SKEL_3`）同步同一条。金标：`ckb_index` / `ckb_tools` / `prompt_build` / `agent_host`。
- **CKB 用法示例**：整树扫描的第二遍给每个函数单元挂一条**真实调用点**（`example`，
  上限 200 字节），`ckb_render` 在签名后印「用法: …」。实测 L4–L6 共 **8,753 单元、
  1.5 秒**；`hub_file_read_all` / `doc_pipe_convert` / `tool_guard_invoke` 都返回了正确用法。
  `ckb_index` 门禁更新，两侧逐字节相同。
- **CKB 索引补 runtime `extern fn`**：`ckb_scan_source` 此前只收 `fn`，不收 `extern fn`
  ⇒ 模型查 `hub_print*` 这类最常用的运行时函数时零命中或错命中。现两类都入库；
  `ckb_index` 门禁加两格（`t2.scan_extern` / `t2.extern_detail`），两侧逐字节一致。
  实测 `hub_print` 0 → **5 条**，`hub_print_newline hub_print_int` 0 → **2 条**。
- **真实 agent 探针**：LongCat-2.5 真端点 + `bin/bsagent`，同一简单任务在 65k（有/无 CKB、
  含明确指令）与 200k 四种配置下都烧尽预算、写入 0–1 次 ⇒ 记 **D-29**
  （轮内无上下文压缩 + 检索不收敛）。
- **收敛守卫（D-29 ②）**：预算过半且零写入时只放行 `write`/`edit`/`compile`/`plan`，
  其余调用回一行「先落最小版本」的拒绝；`agent_compact` 15 判线。
- **write 自建父目录 + 路径围栏逐层上退**：模型写 `a/b/c.bs` 时父目录可能不存在，原先直接
  `PATH_ERR_NOPARENT`；同一轮它想 `bash mkdir` 又被收敛守卫挡住（live 实测死锁）。
  现 `tool_path_real_ok` 从最近存在的祖先 realpath 起判整条，`tool_write` 负责 `mkdir -p`；
  `symlink_fence` 的「深层新建」期望随之从 NOPARENT 改为放行（软链逃逸档仍全拒，
  端到端 `escaped_file=0`）。
- **128k live 读数**：同一任务在 128k 下完成（15 轮 / 16 调用 / 2 写 / 1 编译，`status=0`），
  但产物只保证编译、行为是错的（没有 import、在仓库根运行回 `bytes=-1`）⇒ 新登记 **D-30**。
- **简单生成端到端成功（第一次行为正确）**：补上「import 根 = 工作区」的提示后，1M 档
  12 轮 / 14 调用 / 2 写 / 1 编译、`status=0`，产物运行输出 `bytes=24`；实际只用
  **103,333 token**（默认 65k 只差一点，128k 档足够）。
- **自修复 1M 档成功**：同一注入 bug 在 1M 预算下修好（509,937 token / 34 轮 / 40 调用，
  1 次最小 `edit`），`run.sh hub_text` 复绿、`tests/` 零改动 ⇒ 200k 的失败是预算先耗尽。
- **长程任务探针**（LongCat-2.5，400k token / 60 轮 / 30 分钟）：任务 = 递归下降计算器
  `calc.bs` + 20 条内置断言，要求 compile 与 run 都通过。实测 **30 轮 / 42 工具
  （bash 35 · write 3 · compile 4 · edit 2 · api_lookup 1 · plan 1）/ 0 次运行**，token 用尽；
  但交付的 `calc.bs`（256 行）用 `bin/bscc --run` 实测**自断言全 PASS、exit 0**。
  ⇒ 长程产出能力成立，瓶颈是探索成本与收尾确认。
- **SVG 渲染路径**：`doc to=png` 对 `from=svg` 改走矢量渲染器 `svg_render_ir`
  （文档排版器只排 DOC 文本块，对纯图形必然 `RDP_ERR_LINES`）；画布由可选 `w/h` 指定（缺省 512）。
  `doc_convert_tool` 加三格：32×16 SVG → 32×16 RGBA PNG。
- **Markdown 表格**：解码器把连续 `|` 行落成 `DOC_BLOCK_TABLE`（跳过 `---` 分隔行），
  HTML 编码器补上首行 `<tr><td>`；`doc_formats_md` 加两格（`<table>` 与 `<tr><td>` 都在）。
  五模态测试里 `report.md` 的表格此前整段落成 `<p>| … |</p>`。
- **`long` 预算上调**：1M → **2M token**、100 → 200 轮、1 → 2 小时（五模态实测两次撞顶）。
- **单轮输出默认上限**：客户端没给 `max_tokens` 时编排层取 **16384**。不设上限时
  reasoning 型模型能把一轮拖到一小时（2026-12-17 实测 `session/prompt` 一小时无进展帧），
  这是延迟刹车而非能力限制；显式给了就照用。
- **`sema_cross` 上限重估**：旧上限 1470 秒是按约 490 秒的旧样本 ×3 定的；2026-12-17 单跑
  实测 **993 秒 PASS**（语料涨到 1052 文件 + 机器当日偏慢），按 3× 取整到 **3000 秒**。
  样本有保鲜期，这一格按本仓规则随读数更新，不是「把上限调大交差」。
- **修 D-32（编译器双实现分歧）**：`sm_exprtype` 量浮点字面量长度时用了 `hub_strlen`，
  而 `TP` 词素池里的 token 首尾相接、NUL 会被下一个 token 覆盖 ⇒ 实际读的是池尾字符；
  闭包越大越容易把 `0.0` 判成 F32（C 引导器判 F64）。`bs_agent.bs` 因此扫描出 66 条红。
  改用节点自带的 `ND_X`。最小探针与 `bin/bshost L6-app/agent/bs_agent.bs --check` 均 rc=0。
- **run 收尾默认开**（D-30 路线 2）：默认要求改动类任务在
  「写过 → 编译过 → 计划跑完」之后还要求一次成功的 `run`（无 `main` 的库文件由 D-28 的
  专属诊断算确认）。`BS_ORCH_REQUIRE_RUN=0` 可关。迁移了五个 mock 用例
  （agent_bench / agent_loop_min / agent_sched / agent_tree_prompt / agent_compact），
  agent 全族 **26 PASS / 0 FAIL / 1 SKIP**。
  65k live 复测：9 轮 / 14 工具 / 0 写 / 0 编译 / 67,370 token 用尽 —— 收尾门
  管不到「从未走到收尾」的轨迹，说明预算与探索效率才是主约束。
- **`bshost --run` 对无 `main` 的程序不再递归进宿主 CLI**（D-28）：JIT 前判生成物有无
  `main` 定义，没有就回专属码并打印「缺少入口 fn main：--run/--jit 只能执行可执行程序；
  库文件请用 --check」。`bshost_failmodes` 第 4 节新增判据（不许出现「用法: bshost」）。
- **`bsagent --max-wall` 从未生效**：`G_BSAG_FLAGS` 有 18 条而 `spec.flag_count` 写死 **17**
  ⇒ 解析器看不见第 18 条，传 `--max-wall` 直接报「未知选项」。改成
  `countof(G_BSAG_FLAGS)`（单一来源）。长程任务测试时撞出，属「清单与实现对不上」那一族。
- **验证面补跑**：`compiler_robustness` **PASS=7 FAIL=0 SKIP=1**；ASan 版（`make asan CC=gcc`）
  **PASS=8 FAIL=0**，`detect_leaks=1` 同样 8/0；`spec.sh` **21/21**（两侧）；`inject_restore_gate`
  4 支工具 / 83 对 PASS；`bench.sh` 的 **mock / socket 两档三档全收敛**（live 档仍欠，D-01）。
- **全量回归**（2026-12-14，重建后的 `bin/`）：`bash tests/run.sh` → `rc=0`、
  **PASS=348 FAIL=0 SKIPPED=29（欠金标 0）**、守恒行 `SCOPE=377 ✓`、
  `real 27 分 36.6 秒`（最终树；日志 `/tmp/final_chain11.log`）。
- **七份注入基线同步**：`inject_base_sync` 先实测 `pairs=150 diff=11`（`arrow_stream` / `csv` /
  `latex` / `rst` / `orc` / `xml` 六份），重落后归零；net_pipe 接通 ws 时又改了
  `L5-pipe/net_pipe.bs`，其基线 `tests/data/net_pipe_inject_base.bs` 同步重落
  （再测 `pairs=150 diff=0`、`RESULT: PASS`）。根因是源件的修复只改了源、没同步
  `tests/data/*_inject_base.bs`；不同步时注入会先把修复回滚，而注入结果仍可能全绿。
- **`tests/name_uniq.sh` 只扫仓库源**：`.scratch` / `.temp` / `tmp` 三个被 `.gitignore`
  排除的目录此前也被读进来；`.scratch/aesdec.bs` 里一份 `hub_aes` 草稿副本使本闸对一棵
  **不属于仓库的树**报红。排除后实测 `files=904`、`closures_with_dup=0`、`RESULT: PASS`
  （winapi 撞名 0）。
- **缺口登记**（见 `DEBT.md` / `plans/gap_todo.bs` 与各 README 的 ⏳ 标记）：
  `L6-app/gui` 的 `gui_eventq.bs` / `gui_frame_loop.bs` / `bin/bsgui` **在树上不存在**（此前 README 把它们画进目录树）；
  `net_pipe` 的 ws 行半成品（16 字节 fd 持有者被当 `HubWsConn` 读，越界）→ 本轮已接通并收口 **D-26**；
  `plans/release_readiness.md` 的 0.5.0 / `v0.5.0` tag 与现状不符（现行版本 **0.1.0**、`git tag -l` 为空）；
  LSP 的 hover/definition/completion 等已于 2026-12-10 落地；本轮把 `docs/总纲.md` 里残留的「待建」改正。

### 2026-12-18 增补（实测）

- **文档管道新增 DXF**（ASCII 组码流 ⇄ IR）：`L4-domain/codec/document/dxf.bs`
  把两行一对的组码流按节/记录收敛为 `HubIrModel`（`section{name,items}` +
  `item{#name,lead,pairs}` + `pair{code,value}`），HEADER 变量按组码 9 独立成记录，
  重复组码（LWPOLYLINE 顶点 10/20、字典 3/350）按原序保留；编码按插入序写回、统一
  LF 行尾并补 `0/EOF`，二进制 DXF 哨兵明拒。`G_DOC_OPS` 加一行 ⇒ **46 支格式**；
  头注「暂不支持」逐条列出边界（二进制 DXF、DWG、实体语义、字符集转码、编码保真）；
  新金标 `tests/cases/dxf_codec.bs` / `tests/expected/dxf_codec.out`，
  `doc_pipe_coverage` 金标同步为 46 行体检。
- **新增 JSON5 入口**（`json5_codec`）：预处理成严格 JSON 再交解析器 —— 收注释、
  单引号串、无引号键、`0x` 十六进制、正号与尾逗号，字符串内的注释样式/单引号原样
  保留；编码回严格 JSON。`G_DOC_OPS` 加一行 ⇒ **50 支格式**；未收构造
  （Infinity/NaN、多行串）明拒回空指针。
- **新增 ODG 图形文档**（`odf_formats`）：与 ODP 共用 `draw:page` 解码/编码，只把包的
  mimetype 换成 `application/vnd.oasis.opendocument.graphics`；`G_DOC_OPS` 加一行
  ⇒ **51 支格式**。`doc_hub_matrix`（`odg 2 9`）/ `doc_pipe_coverage` /
  `doc_route_safety`（51/51）同步。
- **新增 XML plist**（`plist_codec`）：`plist` 行复用 xml 编解码（外部 DTD 的
  DOCTYPE 已可跳过），元素树原样进 IR；二进制 plist（`bplist00`）如实拒。
  `G_DOC_OPS` 加一行 ⇒ **55 支格式**；`doc_hub_matrix`（`plist 2 2`）/
  `doc_pipe_coverage` / `doc_route_safety`（55/55）同步。
- **新增平铺 ODG（FODG）**（`odf_formats`）：单文件 XML 形态，与 fodp 同族，
  内容走 ODG。`G_DOC_OPS` 加一行 ⇒ **52 支格式**；`doc_hub_matrix`
  （`fodg 2 9`）/ `doc_pipe_coverage` / `doc_route_safety`（52/52）同步。
- **XLSX 图形写侧**（`doc_formats_xlsx_multi`）：`drawings` SEQ 经 `of_xdr_drawings`
  写成 `xdr:sp` + `custGeom` 的 drawing 部件，同时生成工作表关系与内容类型；
  实测解码 1 个图形 → 编码 → 再解码仍是 1。`--no-arena` 档另抓出一处条目名/内容
  提前释放（zip 会借用条目名；内容当场复制），已改为活到 `ox_pack` 之后。
- **新增 JSONC 入口**（`jsonc_codec`）：`jsonc_decode` 剥 `//`、`/* */` 注释与尾逗号
  后交严格 JSON 解析器（按引号/转义状态走，字符串内的注释样式原样保留），
  `G_DOC_OPS` 加 `jsonc` 一行（编码仍是严格 JSON）⇒ **47 支格式**；
  新金标 `tests/cases/jsonc_codec.bs`，`doc_hub_matrix` / `doc_pipe_coverage` 同步。
- **新增 EML 邮件格式**（`eml_roundtrip`）：`eml_decode` 先复用 MHTML 的多 part
  走法（text/html 载荷），单 part 时按 Content-Type 选 html/txt、按
  Content-Transfer-Encoding 还原（base64 / quoted-printable / 其余原样）；
  `eml_encode` 产单 part 纯文本邮件（非 DOC 根退化为 IR 文本聚合）。
  `G_DOC_OPS` 加一行 ⇒ **48 支格式**；新金标 `tests/cases/eml_roundtrip.bs`，
  `doc_hub_matrix`（`eml 2 11`）/ `doc_pipe_coverage` 同步。
- **新增 Jupyter notebook 格式**（`ipynb_roundtrip`）：解码把 markdown 格交
  markdown 解码器（块级结构进 DOC）、code 格与 `text` / `data.text/plain` 输出落
  CODE、raw 等落 PARA；编码按块回写 markdown/code 格（nbformat 4.5），图形/富
  MIME 输出只留占位。`G_DOC_OPS` 加一行 ⇒ **49 支格式**；`doc_hub_matrix`
  （`ipynb 2 11`）/ `doc_pipe_coverage` / `doc_route_safety`（49/49）同步。
- **通用 IR 渲染兜底**（`L5-pipe/renderdocpipe.bs`）：非 DOC 根不再画空白画布 ——
  MAP/SEQ/TEXT/PAIR 按缩进树逐层展开（MAP 的每个 PAIR 先画「键:」再下探值），
  深度上限 20。于是 `G_DOC_OPS` 里每个格式的解码产物都能上无限画布；DOC 与
  mermaid 仍走各自的专用布局。金标 `render_doc_pipe` 新增 MAP/SEQ/TEXT/真实 DXF
  四种根形状与「记录越多越高」一格。
- **JSON 编解码配对修复**：`json_encode` 把 DOC 根投影成 `["$doc",…]`，而 `json_decode`
  原先只收对象根 ⇒ 自家编码产物解不回来（`doc_hub_matrix` 里 json 恒为 bad）。现在
  根数组只在能提升成 DOC 时放行，其余数组仍拒；`doc_hub_matrix` 的 json 转 ok
  （bad=1→0），并新增「非空编码必须可解码 + 三档之和 = 注册表行数」两条断言。
- **文档 codec 头注补 `@support`**（28 支）：逐支写明清什么、产什么，以及已记名的
  未收项（如 CSV 的 BOM/注释/列对齐、XML 的 xmlns 不重现、PDF 的表单裁剪与竖排、
  XLSX 图形写侧）；没有逐条登记的边界明确指向 `tests/cases/<格式>.bs`，不替实现
  发明拒档。
- **跨族文档路由**（`L4-domain/document/doc_normalize.bs` + `doc_pipe`）：直接编码
  失败后按 DOC → MAP → TABLE → SEQ 四种规范形状重试，打通
  json→markdown、csv→markdown、markdown→yaml、markdown→csv、table_md→csv、
  dxf→markdown、markdown→ndjson；目标要求专属 schema 时（svg/mermaid/dxf/feed/ics/vcf）
  仍如实回 `DOC_ERR_EXPORT`。`doc_convert_matrix` 新增六条非空判据。
- **语义核心声明**（`DocFormatOps.core` / `project_in`）：48 行各声明目标接受的语义
  形状（PROSE/TREE/LIST/TABLE/GRAPHIC），转换变三级（原生 → 语义投影 → 结构兜底），
  `doc_last_route()` 可观测。新门禁 `doc_route_stage`（十条投影路径）
  与 `doc_route_safety`（两个源 × 48 目标的安全矩阵：现 `ok=48 exp=0 other=0`）。
- **五支专属目标接通**：`dxf`（文档文本 → TEXT 实体）、`mermaid`（树 → flowchart 节点）、
  `ics` / `vcf`（文档 → 最小 VEVENT/VCard）、`svg`（文档块 → `<text>` 元素树）。
  归一化路由从 43/48 到 **48/48**（两个源各一遍）。
- **YAML 的 SEQ 读写配对**：`yaml_encode` 此前遇到序列只写「键:」就换行，数组内容被
  静默丢掉；现在 `a:\n  - 1\n  - 2` 正常写出。解码侧由单块映射解析重写为 MAP/SEQ
  双块递归（`- 标量`、`-` + 子块、`- key: v` 续行），回退游标改为保存原值，
  CRLF 下不再差一字节。`doc_convert_matrix` 新增 json→yaml→json 恒等与
  序列套映射两条判据。
- **DOC 渲染补全**（`L5-pipe/renderdocpipe.bs`）：富块的 run 链先聚合成纯文本再排版
  （此前 `ir_text_of` 取不到 DOC 节点载荷，整块消失）；`FIGURE` 真正光栅化
  （`dv_to_svg` → `svg_render` → 缩放贴图），`EMBED` 无正文时画可见占位。
  `render_doc_pipe` 金标同步。
- **run 样式进光栅化**（`L5-pipe/renderdocpipe.bs`）：富块的样式区间随文本一起进
  行表（`RDP_L_STYLE`），粗体双描、斜体按行剪切位图、下划线/删除线画横线；
  `render_doc_pipe` 用同一段文字的墨量差（解码 PNG 数暗像素）与像素签名钉住
  「样式真的画出来了」，四档样式各有判据。
- **EPUB 图像与多章写侧**（`epub_roundtrip`）：编码时 IMAGE 块引用的文件读进内存，
  登记 OPF manifest 并作为 `OEBPS/imgN.ext` 打进 ZIP；一级标题切章，每章一个
  XHTML，manifest/spine/nav 同步（单章输出与旧行为一致）。顺带修掉一处
  use-after-free：`ox_add` 只借用内容指针，章节/opf/nav 必须活到 `ox_pack` 之后
  —— 普通 arena 档看不出来，`--no-arena` 下解回 0 块，正是那道门禁的用途。
- **内联图片**（`L5-pipe/renderdocpipe.bs`）：`DOC_BLOCK_IMAGE` 的 `data:` base64 URI
  直接解码成图像上画布（HTML/MHTML 里常见的内嵌图），不再只认磁盘路径；
  `render_doc_pipe` 用现编的 PNG 转 data URI 钉住整条链。
- **DXF 矢量渲染**（`render_doc_pipe`）：`dxf_to_svg` 把 ENTITIES 里的
  LINE/CIRCLE/ARC/POLYLINE/POINT/TEXT 写成 SVG（y 轴翻转、文本转义、固定 800×600
  画布），画布对 `#name=dxf` 的根走这条语义路径并按比例缩放；不再是纯组码树。
- **EMBED 图像资产上画布**（`render_doc_pipe`）：`EMBED` 的 `media-type` 是
  `image/*` 且有路径时，按图像块加载并绘制（DOCX/PPTX/PDF 提取出的图片资产
  直接可见）；其余媒体类型仍显示 `【嵌入】name (type)` 文本。
- **排版 SVG 导出图形**（`doc_layout`）：排版盒的 runs 槽为图形块保存 IR 句柄，
  `doc_layout_to_svg` 用 `dv_to_svg` 内嵌真实矢量（平移进盒位），不再画灰框。
- **Markdown 行内样式进 IR**（`markdown_inline`）：解码侧把 `**bold**`、`*italic*`、
  `` `code` ``、`~~strike~~` 切成带 `DOC_RUN_*` 样式位的 run（代码块/表格块不解析，
  不成对标记保持纯 TEXT，嵌套标记整体落一个 run）；与既有 `md_run_open/close`
  编码侧配对，再解码 run 数不变。
- **HTML 行内样式进 IR**（`html_inline`）：`<b>/<strong>/<i>/<em>/<code>/<u>/<s>/
  <sub>/<sup>` 解成一层带样式的 run，未知标签原样留在正文，代码块不解析；
  与 `html_run_open/close` 编码侧配对（再解码 8 个 run 不变）。
- **LaTeX 行内命令进 IR**（`latex_inline`）：`\textbf{}` / `\emph{}` / `\textit{}` /
  `\texttt{}` / `\underline{}` 解成一层 run（花括号配对、嵌套花括号按深度收），
  编码侧写回同一组命令；`latex` 原案的行内判据改为结构断言。
- **LaTeX 转义字符**：`\& \_ \# \$ \{ \}` 解码还原、编码再转义（`\%` 故意不收，
  注释行作为内容透传是既有语义）；`latex_inline` 增两格。
- **reST 行内标记进 IR**：`r_add_block` 接 `rst_inline` tokenizer（docutils 规约），
  `literal` / `strong` / `em` 落成带样式的 run，编码侧写回 ``` ``literal`` ``` /
  `**strong**` / `*em*`；`rst` 原案的行内判据改为四条结构断言。
- **表格语义投影**（`doc_normalize`）：目标为 TABLE 时，若源 DOC 里有
  `DOC_BLOCK_TABLE`，按其正文 `c1 | c2` 还原 columns/rows，而不是把每个块压成
  `type/level/text` 三列；`doc_convert_matrix` 新增 markdown 管道表 → CSV 精确判据。
- **新增专属案** `yaml_codec` / `toml_codec` / `ods_roundtrip`：覆盖映射、嵌套、
  序列套映射、标量类型、规范形往返与幂等、CRLF/行内注释归一、退化形状，以及
  ODS/FODS 的表格模型双向回读；顺带修 `toml_encode` 在文档以节开头时多写的
  前导空行。
- **文档对账**：`pdf.bs` 头注与路由账原写「不做图像编码」，实树已有 IMAGE →
  图像 XObject 写侧（JPEG 原样 / PPM 原始像素）且 `doc_formats_pdf_rich` 钉住
  三张图写回再读；两处已改正。
- **长行内存安全**（`markdown` / `latex` / `rst` / `toml` / `xml`）：五个读者原先用
  512/1024/128 字节固定块 + 无界写入，超长行/键名/元素名是堆溢出写。现全部改成
  动态 `HubSlice`；新增 `tests/cases/long_lines.bs`（5000 字节行/键/元素名各一判据）。
  同一形状此前已在 `yaml` 修过（2000 字节长键判据）。

- **新增字幕文档格式 SRT / VTT**（`subtitle_doc`）：`HubSubtitle` 的 cue 摊平成
  DOC 块（`HH:MM:SS.mmm --> HH:MM:SS.mmm<TAB>台词`，格式名进 META），编码按块写回
  SRT（序号 + 逗号毫秒）或 VTT（WEBVTT 头 + 点毫秒）；无时间轴的块按 2 秒顺排。
  `G_DOC_OPS` 加两行 ⇒ **54 支格式**；`doc_hub_matrix`（`srt 2 11` / `vtt 2 11`，
  `ok=33`）/ `doc_pipe_coverage` / `doc_route_safety`（54/54）同步。

- **真实文件语料工具**（`tests/tools/doc_real_files.sh` + `tests/probe/doc_file_probe.bs`）：
  按扩展名扫描系统目录（或任意给定根），生成「格式<TAB>路径」清单并逐份调用
  `doc_pipe` 解码器；不是门禁（语料随机器而变），但把「真实文件解不解得动」变成
  可重跑的一步。本机默认根实测 **ok=32 fail=1**，唯一失败是带 DOCTYPE 的 XML。
- **树视图类型着色**（`render_doc_pipe`）：通用 IR 树排版按节点类型上色（字符串
  绿、数字蓝、布尔紫、空值灰，容器保持前景色）；`rdp.color.typed` 解码 PNG 数绿色
  像素，钉住「颜色真的进了光栅化」。
- **YAML 锚点/别名**：`&name` 登记子树、`*name` 克隆引用（IR 是树，不允许同一
  节点两个父）；`yaml_codec` 增映射与标量两格。
- **YAML 文档标记**：`---` / `...` 已识别；首个 `---` 跳过，第二份文档起只收
  第一份（此前 `---` 会被当成键，把整篇吞进它的子块）。
- **YAML 流式集合**（`yaml_codec`）：`[1, 2]` 解成 SEQ、`{x: 3, y: z}` 解成 MAP，
  嵌套括号与引号内的逗号/冒号不误切；`on: [push, pull_request]` 这类真实写法
  不再是一整段文本。
- **YAML 引号标量**（`yaml_codec`）：`"…"` / `'…'` 去引号并按字符串落 IR（`"123"`
  不再被猜成整数），双引号还原 `\n \t \r \" \\`，单引号 `''` 还原为 `'`。
- **JSONC / JSON5 尾逗号前瞻跳过注释**：`, // 注\n}` 这种尾逗号此前被保留，严格解析
  器当场拒；两个预处理器现在都跳过空白与注释再判。
- **JSON5 更宽的无引号键与数字**：UTF-8 多字节键（中文）与 `.5` 前导小数点已收。
  这些是 LongCat 生成的样本跑出来的真实缺口。
- **YAML 块标量**（`yaml_codec`）：`key: |` / `key: >` 收后续更深缩进的行，
  `|` 保留换行、`>` 折叠成空格；chomping 指示符与块内空行按简化口径处理。
  真实 workflow YAML 不再把块内容误读成键。
- **JSON 根放宽**（`json`）：按 RFC 8259 接受任意根值（对象/数组/字符串/数字/
  布尔/null），`["$doc",…]` 仍提升成 DOC；真实系统里 5 份数组根 JSON 由拒转收。
- **XML 预定义 `xml` 前缀**：`xml:lang` 等属性此前被当未声明前缀而整份拒收；现按规范
  隐式绑定 `http://www.w3.org/XML/1998/namespace`。系统 300 份真实 XML 从 23/300
  到 **300/300** 全解（`xml_ns` 增 `ns.xmlpre`）。
- **XML DOCTYPE 两档**（`xml_ns`）：没有内部子集的 DOCTYPE（外部 DTD）跳过并继续解析，
  带 `[ … ]` 内部子集的仍整份明拒（可能定义/递归展开实体）。真实语料里 xkb、D-Bus
  introspection 等 XML 因此可读；`/usr /etc /opt /var/lib` 复跑 **ok=49 fail=0**。
- **reST 嵌套样式**：带样式的段再交给 tokenizer 递归，外层样式按位或进内层
  （`**a *b* c**` → BOLD / BOLD|ITALIC / BOLD）；`rst` 增 `rst.nest` 判据。
- **LaTeX 嵌套样式**（`latex_inline`）：命令内容递归解析、外层样式按位或进内层
  （`\textbf{a \emph{b} c}` 得三个 run，中间是 `BOLD|ITALIC`）。
- **HTML 行内样式栈**（`html_inline`）：开/闭标签不再用 XOR 翻位，而是压栈/清栈再
  重算掩码 —— `<b>x<b>y</b>z</b>w` 里 z 保持粗体、w 回到普通（XOR 版恰好相反）。
- **HTML 实体还原**（`html_inline`）：解码时五个预定义实体与数值引用经
  `ox_unescape` 还原（代码块除外），编码侧照旧转义；`hi.entity` 判据钉住
  `&amp;` → `&` 的往返。
- **Markdown 嵌套行内样式**（`markdown_inline`）：run 切分改为按区间递归，外层样式
  按位或进内层 —— `**a *b* c**` 得三个 run（中间 `BOLD|ITALIC`），`***x***` 解成
  一个组合 run。同轮修掉递归覆盖全局标记长度导致的尾字符残留。
- **配对矩阵扩成四种子**（`doc_hub_matrix`）：除 DOC 块树外再试通用 MAP、表格、
  记录序列，`ok=49 empty=5 bad=0`（此前 `ok=29 empty=21`）—— 只剩 5 支专属
  schema 格式没有原生种子，配对结论不再只依赖 DOC 一条路。
- **run 颜色**（`hub_document` + `renderdocpipe`）：样式 tag 的高位 8-11 位存 4 位
  调色板档（0 = 文档前景色），新增 `doc_run_style/color/tag` 三个访问函数统一位段；
  渲染器按档取 RGB。`render_doc_pipe` 用 docjson 的 `s=257`（粗体+红色）数红色像素。
- **跨 arena 克隆的文本所有权**（`hub_ir`）：`ir_clone_subtree` 复制的文本此前只
  写进节点、不登记目标 arena 的文本池，arena 释放时无人归还。新增
  `ir_take_ownership`（`ir_text_take` 也改为复用它），克隆现在登记所有权；
  `ir_gaps` 断言目标池计数 > 0，普通与 `--no-arena` 双档通过。
- **全格式渲染矩阵**（`render_doc_matrix`）：四种种子（DOC / 通用 MAP / 表格 /
  记录序列）逐支 encode→decode→`renderdoc_pipe_export`，**49 支出图、0 失败**，
  只剩 5 支专属 schema 目标没有原生种子；守恒行 `ok + empty = 注册格式数`。
- **ODS 写侧形状校验**（`odf_formats`）：非表格 MAP 不再产出「空电子表格」
  （与 `xlsx_encode` 同口径回空切片）—— 渲染矩阵用它抓出：空表能解码却没有一行。
- **元素树 facet**（`doc_normalize`）：TREE→PROSE 时 `#text` 直接成段、`#name`
  不再作为正文键（XML/SVG 树转文稿更可读）；`doc_convert_matrix` 新增
  xml→markdown 判据（含「不得出现 #name」）。
- **元数据 facet 补齐**（`meta_facet`）：TREE→PROSE 时已知元数据键（title/author/
  subject/keywords/creator/producer/date/description/language）落 `META` 块，不再
  混进正文段落；Markdown 编码把 META 写成 `**key**: value`（不再丢弃）⇒ 元数据在
  文稿目标上不消失。`doc_hub_matrix` 的 markdown/commonmark/gfm/mdx 各 +1 块。
- **元数据 facet（半个方向）**（`doc_normalize`）：DOC→TREE 投影时 `META` 块除
  `blockN.*` 外另出结构化 `meta.<key>` 字段；`doc_convert_matrix` 新增
  docjson→yaml 判据。TREE→PROSE 方向未做（markdown 编码不承载 META）。

### 测试与门禁

- 一键门禁 **41 道**：`bash tests/all_gates.sh`（每道自判 `RESULT: PASS/FAIL`，
  道数以 `GATES` 数组现算；头部清单与数组由脚本自带自检核对）
- 全量回归 `bash tests/run.sh`：金标逐字节比对 + 收尾 `SCOPE=` 守恒行
  （`PASS + FAIL + SKIPPED` 必须等于发现总数）
- 反向注入体系：42 支 `tests/tools/inject_*.py`（另有 16 支 `tests/mutate_*.py`）。每支跑前强制
  「基线件 ≡ 被测源」逐字节相同，且基线必须全绿；每条注入登记
  「承重 / 声明缺口 / 崩溃」三档红集
- **还原写回自检（2026-11-01）**：所有注入工具的还原写回都带**字节级**读回比对
  （不是文本比对 —— 文本读回会把 `\r\n` 规范化成 `\n`，恰好漏掉行尾污染这一
  事故类型）。`:finally` / `atexit` / 信号处理三条兜底路径上的 `_restore()` 一并覆盖
- `tests/inject_restore_gate.py`（2026-11-01）：真跑四支代表性注入工具（各覆盖
  一种写回形态），并在**前后各审计一次**「源件 ≡ 基线」—— 事后那次不依赖工具自证
- 注入基线同步：`tests/inject_base_sync.sh`，2026-12-11 实测 **150 对 diff=0**

### 构建与 CI

- `make`（C 引导编译器）/ `make bootstrap`（六个 BS 交付物）/ `make test`
  （= 一键门禁）/ `make dist`（按版本号打包）
- GitHub Actions：`build-and-smoke`（硬性）+ `gates`（`all_gates`，在 CI 上看到一次
  整集全绿的落盘日志之前保留 `continue-on-error`）

### 许可

- 主项目：MIT（`LICENSE`）
- 内嵌 TCC 运行时：LGPL-2.1（`tcc/COPYING` 全文与 `tcc/THIRD_PARTY_LICENSES.md`，
  其中写明**源码获取途径** —— 分发时这是义务，不是可选项）
