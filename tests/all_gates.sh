#!/usr/bin/env bash
# ================================================================
# 一键门禁：把「确定性」那几道依次跑完，最后给一个总红绿。
#
# **它只管能自判红绿的几道** —— `run.sh`（金标回归，311 支 case + L1–L3 单元件
# + 计划档，范围以它收尾的 `SCOPE=` 行现算、每案最长
# 400s，见该文件头部为何是 400 而不是早先写的 120）**故意不在这里**：把半小时的回归塞进「一键」会让日常改一行代码
# 也等半天，那就没人跑了。回归仍由 `tests/run.sh` 单独跑（提交前必跑）。
#
# 覆盖的门禁（道数一律以 GATES 数组现算为准，详见 :229 的 _ndef；这张表与
# 下面的 GATES 数组必须一致 —— 清单与实现对不上，
# 是本仓 §118 那一族的又一格；★自 §302 起**每道的上限数字也在表里**，
#   且表里的数与数组里的数**逐道比对**，见下面那道自检）：
#   scan.sh                 文件级静态扫描（import 解析/幻影 API/换行参数表） 〔上限 720 秒〕
#      ★2026-12-10 由 270 改 720：270 是旧样本的 3 倍，而现在的干净实测是 232.8 秒
#      （= 86%，见那一遍 all_gates 的逐道读数），并发跑一遍直接贴到 269.999/270。
#      按本文件自己的规则 max(60, 3×样本最大值, 内部限时求和+60) ⇒ 3×232.8 ≈ 720。
#      这是「上限是实测的推论」的应用，不是放宽判据；scan 提速后应跟着降。
#   bshost_fixed_point.sh   自举定点：产物 C ≡ bscc 产物 C、重建件冒烟 〔上限 210 秒〕
#   lexer_cross.sh          词法交叉：BS 与 bscc 两侧 token 流逐字节相同 〔上限 60 秒〕
#   parser_cross.sh         语法交叉：IR 序列化确定性 〔上限 60 秒〕
#   diff_fuzz.sh            差分随机测试（2026-12-21 加，计划 VER-02）：固定种子生成合法 BS 子集程序，bscc / bshost 两侧比编译 rc、运行 stdout 与 rc，再比 bshost 的 JIT 与原生两条执行路径；开跑前先做灵敏度自检（一对必然不同的程序必须被抓到，否则本门自己判红） 〔上限 180 秒〕
#   gguf_fuzz.sh            GGUF 变异模糊（2026-12-21 加）：合法 GGUF 随机破坏（截断/翻字节/超大计数/清零/全 0xFF）后逐个打开，接受或拒绝都行但**绝不崩**；含灵敏度自检（原样必须接受、坏 magic 必须拒） 〔上限 120 秒〕
#   normalize_selftest.sh   规范化器自检（2026-12-21 加）：编译前规范化会改模型输出，改错一次就可能把对的改坏；自检案的期望值是手写的 〔上限 60 秒〕
#   sema_cross.sh           语义交叉：诊断文本差分 〔上限 5400 秒〕
#     ★2026-12-17 重估：单跑实测 993 秒 PASS（旧上限按约 490 秒的旧样本 ×3 定）；
#     样本有保鲜期，语料与机器都在变，按 3 × 993 ≈ 2979 取整 3000。
#   bshost_failmodes.sh     失败路径：崩溃 vs 拒绝 〔上限 90 秒〕
#   l123_consumers.sh       L1-L3 消费者：收敛计划逐条给结论 〔上限 60 秒〕
#   l46_consumers.sh        L4-L6 零引用台账（2026-12-28 接进 GATES，D-64）：基线之外新增的零引用函数判红；22 条 Windows 适配新增读口已补登 〔上限 60 秒〕
#   runtime_sync.sh         运行时声明同步：runtime.bs 的每个 extern fn 都要有 C 定义 〔上限 60 秒〕
#   runtime_unused_gate.sh  运行时反向门禁：未登记的新增 unused extern 判红、基线漂移判红 〔上限 60 秒〕
#   runtime_deps.sh         运行时依赖台账（2026-12-29 接线）：新增 extern 判红（要求先回答「为什么 BS 做不到」），此前只在 ci.sh 里 〔上限 60 秒〕
#   trust_boundaries.sh     信任边界表读数同步（2026-12-21 加，VER-04）：docs/trust_boundaries.md 的 extern 清点必须与 runtime.bs 现算值一致，否则文档在「看起来仍然是对的」状态下腐烂 〔上限 60 秒〕
#   inject_base_sync.sh     注入基线同步：tests/data/*_inject_base.bs ≡ 被验对象 〔上限 60 秒〕
#   utf8_out.sh             金标输出编码：每份 tests/expected/*.out 必须能按 UTF-8 解码 〔上限 60 秒〕
#   compression_gates.sh    压缩族金标五道（deflate/gzip/zip/lz4+bzip2/bzip2 闭环，约 2 分） 〔上限 390 秒〕
#   name_uniq.sh            顶层函数重名（2026-10-31 加，bug.md §282）：同闭包内两个同名声明，遮蔽的那一对 〔上限 60 秒〕
#   bscc_ident.sh           引导器标识符上限（2026-11-02 加，bug.md §286）：>127 字节必须报错，不许静默截断成同一个符号 〔上限 60 秒〕
#   syntax_surface.sh       语法面基线（2026-12-29 加）：关键字表三方对表（C compiler.c / BS lexcore.bs / tests/data/syntax_keywords.txt），并钉住规范「关键字（N 个）」与上下文关键字 union 不占保留字名额 〔上限 60 秒〕
#   skill_docs_gate.sh      技能文档基线（2026-12-29 加）：`.agent/skills/*.md` 与基线/索引/注册表工具名对表；首行 allowed_tools 合法、正文非空、无孤儿 〔上限 60 秒〕
#   module_score_gate.sh    模块评分门禁（2026-12-29 加）：@score 四维格式/范围/证据一致性 + 试点覆盖；rubric 见 docs/module_score.md 〔上限 60 秒〕
#   hub_audit_gate.sh       Hub 分层审计基线（2026-12-29 加）：子域 SCC 空 / 反向边 0 / orphan 0 / test-only ≤59 / 头注 ≥356 / @score ≥10 / 重复簇 ≤92·292 / 近重复 ≤15 / 块 ≤198；只许变好 〔上限 120 秒〕
#   agent_llm_wired_stdio.sh 已接端点的 prompt 腿（2026-11-03 加，bug.md §289）：本地 mock 记请求体里的 model，钉住 argv 接线在 arena 复位后不发歪、不段错误 〔上限 330 秒〕
#   agent_control_plane.sh 控制面端到端（2026-12-25 加）：真 bin/bsagent + 本地 mock LLM；prompt 跑 bash sleep 时发 session/cancel 必须回 -76；mcp 审批发 session/request_permission，客户端 allow 后工具执行、status=0 〔上限 120 秒〕
#   mcp_config.sh          MCP 多服务器配置（2026-12-25 加）：bsagent.json 的 mcpServers 起两个 mock 服务器，stderr 必须出现两个名字与“2 个服务器” 〔上限 120 秒〕
#   mcp_security.sh        MCP 安全基线（2026-12-25 加）：逐工具 allowlist/isError/image、session 隔离、多服务器配置、控制面 〔上限 300 秒〕
#   bsclient_template_gate.sh  客户端页面库 + 模板槽填充（2026-12-26 加）：7 个模板可渲染、--fill 文本/placeholder/int、负路 〔上限 180 秒〕
#   guimcp_simulate_gate.sh  guimcp 消息模拟（2026-12-26 加）：click/type/toggle 按 node id 注入并回状态、未知 id 不崩 〔上限 120 秒〕
#   bsclient_src_gate.sh  统一客户端热加载（2026-12-26 加）：bsclient --src/--follow 单次/跟随/对照/无源 〔上限 120 秒〕
#   ws_control_gate.sh     WS 控制面（2026-12-26 加）：--listen + 真流式端点，prompt 跑起来后 0.5 秒发 session/cancel，必须在 3 秒内看到取消（-76 或 cancelled:true） 〔上限 180 秒〕
#   stream_incremental_gate.sh  真增量流式（2026-12-26 加）：mock 每 250ms 一帧，首片必须早于收满（判据 first_ms < total_ms - 250 且 < 900） 〔上限 120 秒〕
#   cli_gate.sh            bs CLI 门面（2026-12-26 加）：project init / config set-get、mock 端点 ask、sessions/show、流式、错误帧 rc=3、四类退出码、bs rpc 直调 agent 方法、`--` 原样转交 agent 参数、`--approve` 非交互审批白名单 〔上限 180 秒〕
#   acp_gate.sh            ACP 总线与线格式（2026-12-26 加）：进程内 acp_bus（注册两个 agent → ACK 发现 → REQUEST→RESPONSE → EVENT 分发 render）+ 跨进程 acp_peer（CONNECT→ACK、REQUEST→EVENT+RESPONSE、坏行不崩） 〔上限 180 秒〕
#   bench_live_owed.sh     live 档读数门禁（2026-12-25 由红转绿后进门禁集）：判 last_live.txt 在不在、三档是否多数收敛 〔上限 60 秒〕
#   no_line_continuation.sh 全树跨行续行（2026-11-03 加，bug.md §291）：它此前**一直红着**——红的却是自己的夹具目录，修完才第一次能绿 〔上限 60 秒〕
#   diag_utf8.sh            诊断输出编码（2026-11-03 加，bug.md §294）：编译器自己的诊断必须能按 UTF-8 严格解码 〔上限 60 秒〕
#   diag_bytesync.sh        诊断顺序两侧同步（2026-11-03 立案时**红 3 档、留在集外**，§294；★2026-11-04 收口后接入，§295）：同一份坏输入，`bscc` 与 `bshost` 的 stderr 逐字节相同 〔上限 60 秒〕
#   xref_ledger.sh          缺口名与 bug.md 节号的交叉引用（2026-11-12 加，bug.md §313，账本 T-TOOL-XREF）：注释/文档点名的 `T-…` 缺口名必须在账本 `id:` 名单里；`§NNN` 不许越过 bug.md 现存最大节号 〔上限 60 秒〕
#   qr_png_ref.sh            QR 出图外部裁判（2026-11-14 加，bug.md §317，账本 T-IMG-QR-PNGREF）：写侧探针落盘 BS 自产 PNG/PGM，读侧 Pillow 读回与参考平面逐字节对表；本机没有 Pillow 时**红**（裁判缺席即这一腿缺席） 〔上限 60 秒〕
#   memory_wired.sh          记忆通道接线（2026-11-16 并入，bug.md §278）：store.bs 的写口/读口必须被**非测试、非 store 自身**的代码调用；只 import 不调用同样算「没接上」 〔上限 60 秒〕
#   debt_ledger.sh           欠账账本可信（2026-11-16 加，DEBT.md）：每条已知欠账都在账上、有登记日期、有可执行消账路径、编号连续无洞 〔上限 60 秒〕
#   doc_index_sync.sh        文档索引同步（2026-11-16 加，DEBT.md D-06）：bug-index.md 的节号集合必须与 bug.md 的 `^## §` 集合逐条一致，且索引不许含行号 〔上限 60 秒〕
#   bor_gate.sh              交付件重建按件名对表（账本 T-TOOL-BINTRACE）：跑 bshost_only_rebuild.sh，稳定判线 bor.<件名> 与金标逐行对表，漂移**精确红到件名**；判线缺席也红 〔上限 240 秒〕
#   gatebite_gate.sh         量具的量具登记表对表（账本 T-TOOL-GATEBIT ②）：跑 inject_gate_bite.py（10 条注入，每条三档：基线绿/注入落期望档/还原回绿；金标 tests/expected/gate_bite.out 抽 **28 条稳定判线** —— 不是 10×3=30，个别档没有可抽的稳定判线），稳定判线与金标逐行对表；档不落位或还原比对失败即红 〔上限 5880 秒〕
#      ★2026-11-22 由 600 改 1500（bug.md §403）：600 是**猜的**，且此前从未被触发 —— 那时 scan.sh 被 §393 的反引号
#      挂在 vim 上、裸名 bash 又是 WSL（§402）⇒ 工具秒退或读到假读数，从来没有跑满过 28 档。两处修好之后它第一次
#      真跑，实测 **998 秒**（.temp 里 detached 的同一遍，08:44:59→09:01:37）⇒ 600 就是 §298 那一族的**恒红**。
#      1500 = 实测的 1.5 倍；大头是 scan.sh 两档（各约 190–200 秒，§401 的 bscc --check 超线性）与 sema_cross
#      三档（各约 110 秒）。★若哪天 sema/scan 提速，这个数应当跟着降 —— 上限是实测的推论，不是常量。
#   http2_frames_gate.sh    HTTP/2 帧层分格真值（账本 T-NET-05）：hub_h2_parse_frame 六种帧 9 字节头手算逐字段、长度边界三臂、CONTINUATION 重组、回环真套接字往返（Settings ACK）、PRIORITY 忽略（RFC 9113 弃用优先级）、GOAWAY 载荷 Last-Stream-ID 〔上限 60 秒〕
#   agent_reason_frame.sh   失败帧带原因文本（账本 T-TOOL-AGENT-ERRMSG）：死端点 / 回 500 两种红的失败帧 message 各自携带行层诊断、互不相同且非恒名 "method failed"、有界 256；撤验承重 〔上限 240 秒〕
#   agent_pure_text.sh      纯文本交付收口（账本 T-TOOL-AGENT-GOAL）：默认 goal 下零工具调用 + finish=stop 按 read 口径收口，同题两种 goal 轮末读数一致；调过工具零写文件不豁免 〔上限 240 秒〕
#   subtitle_aref_gate.sh    字幕外部裁判（账本 T-SUB-JUDGE）：pysrt + webvtt-py 复验正档口径，15 夹具读数与金标逐行一致；裁判 python 不在场红并明说（SKIP 档不存在，装回即复绿） 〔上限 60 秒〕
#   errors.sh                诊断族负例：tests/errors/*.bs 的预期错误码逐案核对；此前**只在 spec.sh 里被提到过**，从未接进门禁网（2026-11-22 接线） 〔上限 60 秒〕
#   spec.sh                  规范一致性（2026-12-29 接线）：21 案，两侧实现**各自**对上 lang_spec.md 明文 —— 这是唯一能抓「两侧一起错」的套件（差分门对它永远绿，ARCH_REVIEW §3.1/§5.2）；此前只能手跑 〔上限 300 秒〕
#   parser_diag_gate.sh      语法/语义诊断差分 26 案（2026-11-22 接线：脚本早已在册却不在 GATES，release_readiness 误称"第十四道"） 〔上限 60 秒〕
#   view_layout_gate.sh      视图布局/尺寸对表（2026-11-22 接线：同上，"第十五道"实际缺席） 〔上限 60 秒〕
#   heapguard_gate.sh        HEAPGUARD 探针灵敏度与读数（2026-11-23 加，bug.md §404 / DEBT D-11 ②）：确定性越界写必须命中且程序跑完（钉住「不再故意 AV」），干净档必须 hits=0，另抽 hub_path/vtt 两案读当前命中数。★抽检档**布局敏感**，0 不等于「无越界写」（③未完成）〔上限 240 秒〕
#   gui_hot_reload_gate.sh   GUI 热加载/动态展示（2026-11-23 加，bug.md §416）：真实子进程上验 `--src` 换帧源（单帧回放恰好 r1、EOF 即止）与 `--follow` 尾随追加（追加 rev+1 后必出 r2）；不带 --follow 时追加**不得**出 r2 —— ③是②的对照臂，缺了它「尾随」就是恒真 〔上限 120 秒〕
#   bsclient_pages_gate.sh  bsclient 单页壳渲染回归（2026-12-07 加，自判无金标）：四套主题（webadmin/modern/classic/light）各跑一遍 pages 目录，汇总必须是 1 页全渲染、stderr 零行计数 tall=0 short=0、盘上一张非空 PNG；另带负臂（发送按钮文案换成 WenKai 没有的 ☑，必须 failed>0）证明门不是恒真 〔上限 120 秒〕
#   gui_x11_key_gate.sh     真实 X11 按键 → VK 归一化/修饰位（2026-12-08 加）：XSendEvent 注入 11 种按键，事件表与金标逐行对表；不正不存在的窗口必须失败、比较器有灵敏度 〔上限 60 秒〕
#   gui_x11_clip_gate.sh    跨进程系统剪贴板（2026-12-08 加）：owner/reader 两个真进程经 X11 CLIPBOARD 传文本；无主必须有界回空，比较器要有灵敏度 〔上限 60 秒〕
#   gui_selfplay_gate.sh     GUI 控件自交互（2026-11-24 加，bug.md §417；2026-11-25 扩到 42 项）：Windows 真窗口下 bin/gui_demo_tabs --selfplay 的 42 项断言（页签/输入/焦点环/slider/switch/checkbox/datetime/video/滚动条拖拽/modal/resize/陈列页 19 件在场/折叠展开/resize 后控件盒随动）+ 第 35 项绘制零负码 + 第 36/37/39 项像素级墨迹（sp_ink 数盒内异色像素）；退出码必须 == fail 计数、四个独立计数器非零、九处墨迹过下界 60（实测 13.6 秒）〔上限 150 秒〕
#   gui_real_click_gate.sh  bsclient 真窗口外部消息门（2026-12-20 加，账本 D-37）〔上限 240 秒〕
#     ★形态：进程外 python(ctypes) 用 SendMessage 发 WM_LBUTTONDOWN/UP/WM_CHAR，走与人手同一条
#     WNDPROC→route；坐标不写死像素，由产品 `BS_GUI_BOXES=1` 量具按帧 dump 的
#     `box <id> x y w h` 现查现点（折叠重排后仍点得中）。断言六段折叠、输入收字、
#     建议+发送、会话行回填、WM_CLOSE 收口；内置对照臂（塞残值盒必须判红）。
#     ★平台边界：Win32 臂；Linux/Xvfb（xdotool）臂未落，非 Windows 上诚实红。
#   bsclient_user_fill_gate.sh bsclient --user 档案填充回归（2026-12-20 加）：--dump-full 取整帧 JSON 按控件 id 验 v 值 —— demo/default 两个真实用户各 5 个字段必须上屏，不足的行必须清空（不留页面示例文案），不带 --user 必须是页面原文案（对照臂），两用户帧必须不同且互不串味（灵敏度臂），未知用户必须照常渲染且不泄漏任何真实用户数据（负臂）；裁判 python3 不在场即红 〔上限 120 秒〕
#   agent_image_roundtrip.sh 文生图联机往返（2026-12-20 加）：本地 mock（127.0.0.1）跑 images/generations —— 请求体形状（model/prompt/response_format=b64_json/缺省 size 与 n）、b64 分支落出真 PNG（魔数 + 69 字节）、url 分支如实回地址且不落盘、端点 error 原文带出、缺 prompt/out 当场 schema 错、密钥进得了线但进不了任何输出；Windows 实测 64.7 秒（驱动冷编译慢，60 秒超时曾误杀）⇒ 上限 240 秒 〔上限 240 秒〕
#   ci_entry_sync.sh       CI 入口不漂移（2026-12-20 加）：ci.yml 必须真有一条 run 行执行 tests/ci.sh（判据是 run 行不是字符串——只删调用、留注释时旧判据实测仍绿）、ci.sh 的产物清单必须取自 Makefile bootstrap 行（写死过「五个产物」，漏了 bsagentgui 与 bsclient）、ci.sh 不得写死门禁道数 〔上限 60 秒〕
#   crypto_crosssign.sh      证书链「交叉签名止锚」（2026-11-27 加）：现场合成「链末=被老根签的根 R'、信任库=自签同名根 R」的链，钉住判据 4 第④形（同名同公钥止锚）通过，与同名异键 / 空信任库 / 错主机名三反例拒绝；并与 openssl verify 对账 〔上限 60 秒〕
#   bslsp_features.sh        bslsp 能力（2026-12-10 加）：definition 使用点→声明点行列逐格、空白处必须 null；completion 顶层声明带 kind（fn=3 / let|const=6）、空文档必须空 items 〔上限 60 秒〕
#   tls13_con_gate.sh        TLS 1.3 端到端（2026-12-11 加）：对 openssl s_server -tls1_3 真握手 + 应用数据；空信任锚 / 错主机名两负路必须 -9 〔上限 120 秒〕
#   sfx_gate.sh              SFX 自解压往返（2026-12-30 加）：bshost 编内层程序→sfxpack 目录打 ZIP 追加 128B trailer→运行产物；必须解包/chdir/exec 内层、stdout/argv/退出码对上、资源落盘，裸 stub 必须拒（magic 不符）；机制见 docs/sfx.md 〔上限 120 秒〕
#   cad_gate.sh              CAD/STEP 门禁（2026-12-31 加）：step21 / step_mesh / step_view / stepmcp 库 / gbcadmcp 等金标比对；Windows 实测 8 案串行 267 秒（每案 run.sh 冷编译 26-60 秒），120 秒会被外层杀掉 ⇒ 上限 900 秒 〔上限 900 秒〕
#
# ★这两道**共用**夹具单 `tests/diag_utf8_cases.sh`（档数由夹具单现算，全在临时目录里造、不入库）：
#   `diag_utf8` 判**形状**（诊断文本自己可严格解码），`diag_bytesync` 判**差分**
#   （两侧逐字节相同）。夹具只有一份，改一处两侧同时生效。
#   `diag_bytesync` 上一版**故意留在集外**，因为它红 3 档（两侧架构不同：BS 预词法整文件、
#   C 惰性逐 token ⇒ 词法错与语法错的排列分家，另有一处列号差 1）。§295 把顺序契约定成
#   「按 (行, 列, 消息逐字节) 的规范序」并把它落在**两侧诊断表完整的那一点**（★不是打印函数 ——
#   同一张表有三个出口，写在打印处就得抄三遍，实测那样做时门**比改前还多红一档**），
#   之后它 8/8 绿 ⇒ 进集。
#   ★它是全仓第一道把「两侧诊断文本逐字节相同」当判据的门：`sema_cross` 那条
#   「语法/词法级不计入 fail」的豁免同轮撤掉（撤之前实测计数器为 0）。
# 
# 每道末尾都印 `RESULT: PASS` / `RESULT: FAIL`，这里汇总成总红绿；
#   ★这句从 §297 起是**被强制的**：以前它只是愿望（`scan.sh` 与 `no_line_continuation.sh`
#   一道都不印，而聚合器把「没印」读成「没过」的反面 = 过）。
# 退出码 0 = 全绿，1 = 至少一道红。
#
# 为什么需要它：这些门禁此前**各自为政、输出形状不一**，没有一处能一眼看出
# 「今天全绿了吗」。0.3 之前更糟 —— 定点那道只印 `ok=5 fail=0` 一行，
# 要人自己读。现在每道自己判、这里只汇总。
#
# 用法： bash tests/all_gates.sh          # 默认道数由 GATES 数组现算，别抄
#        bash tests/all_gates.sh --full   # 追加三道全语料差分（改编译器后必跑）
#                                          # （2026-11-19 三道已各完整跑完一轮：codegen 17 分 / bshost 35 分 /
#                                          #   pipe 15 分，读数 728/728 等；上限 3060/6300/2700 秒，D-05 消账）
#        bash tests/all_gates.sh --gate=scan.sh      # ★只跑选中的那一道（可重复；§303）
#        CROSS_SHARD=0/6 PROGRESS_EVERY=50 bash tests/codegen_cross.sh   # 抽查六分之一、每 50 份报一次进度
#
# ★**为什么「只跑一道」要长在聚合器里**（2026-11-05 §303，账本 `T-TOOL-GATEBIT`）：
#   §302 那条超时提示写的是「要更大的预算重跑这一道：**单独** bash tests/$script」——
#   而单独跑那道门时**判定链整条都不在**：① 天花板没了（挂死没有尽头）；
#   ② `RESULT: SKIP` 那一档没了（自己报告没跑的门，shell 只看到 rc=0 = 过，§297 的原形状）；
#   ③ 「绿 = rc==0 ∧ 有 PASS 行 ∧ 无 FAIL 行 ∧ 无 SKIP 行」那四半判决**只有这一份**。
#   反向注入工具 `tests/tools/inject_gate_bite.py` 要的正是**这一份判决**
#   （§62「一条规则不许写三处」）⇒ 它跑 `--gate=`，**不抄判据**。
#   ★名字不猜：`--gate=scan` 补成 `scan.sh` 后查表，查不到**整集一道不跑**并列出可选名字
#   （§300 那一格：选择旗标若被静默忽略 = 白跑十三分钟，而读数看着像「全绿」）。
#   ★上限校验**仍对整集做** —— 校验便宜，而「只验选中那道」会让一份写坏的表在抽查时看着是好的。
#
# ★**每道自己印耗时**（2026-11-05 §301，账本 `T-TOOL-GATECEIL`）：此前这道聚合器
#   只有一遍**总**墙钟 ⇒ 「哪一道该配天花板、配多少」这件事**连问都问不出来**，
#   而它自己也是那 15 道里的一份（★改前对本文件逐道数限时：**一处都没有**）。
#   计时取 bash 内建 `$EPOCHREALTIME`（★零 fork），取不到才退到 `date +%s%N`；
#   ★两样都取不到就印「未知」并**计入「未知 N 道」**，不许把测不出来读成 0 秒（§77.2）。
#   收尾那行把「各道相加」与「本脚本自己掐的总耗时」并列 ⇒ 差值就是聚合器自身的开销，
#   以后谁改了聚合器也能看出来是不是它变慢了。
# ================================================================
set -u

cd "$(dirname "$0")/.." || exit 1

# D-34（2026-12-20）：超时门要**组级杀** —— 旧写法 `timeout -k 10` 只把 TERM 送给
# 直接子进程 bash；gatebite 里正在做注入的 python 孙进程收不到，注入原样留在树里
# （实测 `sema-missing-negfixture` 把 tests/errors/mutability.bs 删了没还原）。
# 共用 cross_timeouts.sh 的 cross_pg_timeout：setsid 起独立组，超时对整组 TERM→KILL。
# 没有 setsid 的平台（原生 Windows/MSYS）它自己退回 plain timeout（不谎称有护栏）。
if [ -f tests/lib/cross_timeouts.sh ]; then
  # shellcheck disable=SC1091
  . tests/lib/cross_timeouts.sh
fi

# 路径唯一真相：config/paths.conf（2026-12-27 裁定，见 tests/paths.sh 头部）
source "$(dirname "$0")/paths.sh"

# ★2026-11-23（bug.md §410）：`bscc_w_path`（`bootcompiler/bscc_runtime.h`）把 BS
# 程序里的 `/tmp/...` 映射成 `%TEMP%\...`，而本机只放行工作区写（§405）。
# ★2026-12-27 裁定：旧 `.shim/mktemp` PATH 垫片**已删** —— 它只拦命令行 mktemp，
#   且把「/tmp 重写」这件事藏进 PATH，属于环境垫片，违反路径唯一真相裁定；
#   各脚本的 /tmp 已直接改为 `$BSH_TEMP`（config/paths.conf 驱动）。
# ★为什么 export 本身**不能删**（同日裁定，§410 的补充）：
# 原生 PE 子进程（bscc/bshost/MinGW gcc）在 Windows 上只能经环境变量拿临时目录
#（GetTempPath 只读 TEMP/TMP/TMPDIR），且 `mktemp -d` 只认 TMPDIR。
# ⇒ export 必须留着，但**值**一律来自 config/paths.conf（tests/paths.sh 的
# BSH_TEMP / BSH_TEMP_WIN），不再各入口自己 pwd 拼目录、不再看环境原值。
case "$(uname -s)" in
  MINGW*|MSYS*|CYGWIN*)
    export TEMP="$BSH_TEMP_WIN" TMP="$BSH_TEMP_WIN" TMPDIR="$BSH_TEMP_WIN"
    ;;
  *)
    export TEMP="$BSH_TEMP" TMP="$BSH_TEMP" TMPDIR="$BSH_TEMP"
    ;;
esac

# ★纳秒读数。优先用 bash 内建 `$EPOCHREALTIME`（形如 秒.微秒，**展开即得、零 fork**）；
#   补成纳秒靠的是「微秒后面补三个 0」，★不是浮点 —— 浮点会在 1.79e18 这个量级丢精度。
#   读不到就退 `date +%s%N`（一次 fork，34 次而已）；★再读不到返回 -1，由调用处印「未知」，
#   绝不返回 0 —— 0 会被读成「这道门快得可以忽略」，那是 §77.2 那一族。
_now_ns() {
  local t=${EPOCHREALTIME:-}
  if [ -n "${t%.*}" ] && [ "${t#*.}" != "$t" ]; then
    printf '%s%s000' "${t%.*}" "${t#*.}"
  elif t=$(date +%s%N 2>/dev/null) && [ -n "$t" ] && [ "${t#*N}" = "$t" ]; then
    printf '%s' "$t"
  else
    printf -- '-1'
  fi
}
# ★把纳秒写成「秒.毫秒」；_now_ns 返回 -1（读不到钟）时印「未知」而不是 0.000。
_fmt_s() {
  if [ "$1" -lt 0 ]; then printf '未知'; else
    local ms=$(( $1 / 1000000 ))
    printf '%d.%03d' "$(( ms / 1000 ))" "$(( ms % 1000 ))"
  fi
}
# ★差值那一格必须能显示**负数**（墙上时钟会被 NTP 调，负差是真读数，不是「测不出来」；
#   拿 `_fmt_s` 去印它会把「时钟往回跳过」报成「未知」—— 同一个符号在两份账里各指一件事）。
_fmt_signed() {
  local v=$1 s=+
  if [ "$v" -lt 0 ]; then s=-; v=$(( -v )); fi
  local ms=$(( v / 1000000 ))
  printf '%s%d.%03d' "$s" "$(( ms / 1000 ))" "$(( ms % 1000 ))"
}

# 默认十九道：都是「自判红绿且相对快」的。
# 2026-10-15 加 `runtime_sync.sh`（bug.md §207）：`bootcompiler/runtime.bs` 是
# **编译器自动导入**的运行时声明源，头注释与 `compiler.c:3691` 都写着它与
# `bscc_runtime.h`「一一对应」—— 而那句话**此前没有任何东西在验**。
# 本轮据此查出并删掉一条**幻觉 API**（`hub_isxdigit`：有声明、无 C 定义、无人用）。
#
# 2026-10-30 加 `compression_gates.sh`（bug.md §277）：同一族的又一格 ——
# 压缩那五道金标案**此前只活在 run.sh 那套半小时回归里**，而本文件刻意不接 run.sh，
# 于是「改了 `hub_deflate.bs` 随手按一下一键门禁」的压缩覆盖面是**零**。
# 它约 2 分 07 秒，慢在 bzip2 编码闭环那一道（122s，`CASE_TIMEOUT` 240s 的一半）；
# 两分钟换「压缩有人看着」划得来，半小时不划得来 —— 判据与逐道耗时写在该文件头部。
# 2026-10-31 加 `name_uniq.sh`（bug.md §282）：这道闸**早就在仓里**，但只能手动跑，
# 于是本轮「新写一个 `hub_deflate_stored`」撞进 `hub_deflate.bs` 里那个同名零调用者的
# 旧函数时，`--check` 一个字没报（类型相同 ⇒ 静默取先 import 的那份），压缩门禁也照样绿
# —— 症状只剩「产出的字节与刚写的那份不符」。代价约 1 秒（扫 647 个 .bs），
# 判据是「同一 import 闭包里同名声明只能出现一次」，逐条指名到文件:行。
# 2026-11-03 加 `agent_llm_wired_stdio.sh`（bug.md §289）：**接了 LLM 端点之后走
# `session/prompt` 这一整条腿，此前在任何门禁里都没跑过** —— 传输层那两张联机案
# 直调传输层（`tests/fixtures/agent_http_driver.bs`），两张 soak 案不接端点、在
# 「没接」那一格就早退（-104）。这条腿一跑就 SIGSEGV：`--model`/`--transport` 存的
# 是 argv 带来的 **arena 拷贝**，而 `host_serve_stdio` 每帧末尾 `hub_arena_reset()`。
# ★判据盯**请求体里的 model 字符串**而不是退出码：同一份未打补丁的源码，两份构建
# 读数不同（一份恒 139、一份恒 rc=0 且名字照发不误）—— 悬垂指针的可见症状由后续帧
# 往 arena 起点覆写了多少决定，「没崩」不等于「对」。**两帧之间必须再走一轮 prompt**：
# 第一次 `hub_arena_reset()` 之后那份才是被测的那一份。代价实测 0.2 秒整道
# （全本地 127.0.0.1 mock，不出公网；交付件是原生 ELF，四次冷启动各十几毫秒）。
# 2026-11-03 加 `diag_utf8.sh`（bug.md §294，账本 `T-TOOL-LEXDIAG`）：**判的是量具自己
# 的输出形状** —— 编译器把多字节字符的**原始字节**打进诊断，诊断文本自己就不是合法
# UTF-8，于是下游（金标比对、日志、`utf8_out` 那一道）全得替它兜着。这一格此前被**误诊**
# 过一次：同一形状先被当成「agent 写坏了会话文件」，按字节增量解码数出 4854 处假位点。
# ★它当时进得来、而**同一轮的** `diag_bytesync.sh` 进不来，是因为两者判据不同族：前者是
# **形状判据**（一份输入、单侧可判，今天 8/8 绿），后者是**差分判据**（要两侧逐字节相同，
# 当时 5/8 红）。代价实测 real 0.662 秒（8 份临时夹具，每份两侧各一次 `--check`）；
# 夹具不入库 ⇒ 不给 `scan.sh` 与形状判据的语料添负样本。★下一轮（§295）差分那半边也修绿了，
# 于是 `diag_bytesync.sh`（实测 real 0.418 秒）成为第 17 道。
# 2026-11-12 加 `xref_ledger.sh`（bug.md §313，账本 `T-TOOL-XREF`）：上一轮它**已经写成文件、
# 也已经能跑**，但既不在本集里、也没进 git —— 也就是「装了一道没人跑的门」，正是本仓 §278
# 那一族（修好了但没人看）。本轮把它接进来，同时补上它此前**声称做不了**的那半边：
# ★`§` 节号只判**上界**（> `max(^## §)` ⇒ 红），并在接入**之前**先把全仓越界引用清成 0：
#   起手实测 **25 处**（开卷分类 = bug.md 归档区**行号**式引用 / 类型码号段 / 两处写错的节号），
#   清扫中途另有一次 **18 处** 的读数 —— 那 18 里有 8 处是「§313 这一节还没落笔」的**合法待解**引用，
#   写完本节它们自动转绿 ⇒ 两个数都真，但量的不是同一件事（★注释里抄数要把口径抄上，§118 那一族）。
#   否则这道门开局就红一片 —— 恒红的门等于没有门（§291）。
#   ★耗时：`--gate=xref_ledger.sh` 实测 **5.241 秒** = 那道 60 秒上限的 8.7%（扫 888 件正文）。
#
# ★**每道的天花板（2026-11-05 §302，账本 `T-TOOL-GATECEIL` 的第②件）**：
#   §301 装了逐道计时，第一次量出 17 份秒数 ⇒ 这一节的数**不是拍的**，是那份底账。
#   规则（机械可复算，三道候选取最大、再向上取整到 30 秒的整数倍）：
#     上限 = max( 地板 60 秒, 3 × 该道样本最大值, 该道内部限时求和 + 60 秒 )
#   三个参数各有各为什么：
#   ① **3 倍**只敢用在慢道上：慢四道各 4–6 个样本，**极差 ÷ 均值 = 0.74%–1.16%**
#      （scan 6 样本 81.472/80.829/81.760/81.242/81.004/81.333 → 极差 0.931 秒 = 1.15%；
#       sema 5 样本 488.832/486.245/485.081/483.495/483.216 → 极差 5.616 秒 = 1.16%；
#       压缩族 4 样本 → 0.74%；自举定点 4 样本 → 0.87%）
#      ⇒ 3 倍 = 300%，★远在噪声之外；它买的是「挂死有尽头」，不是「贴着测量」。
#      ★口径要分开写：§301 那句「复现到 ±1% 以内」量的是**相邻两遍之差**（那四道 ≤0.86%），
#      ★不是极差。这一版原先把两个口径塞在同一行（同一个「±」一会儿指半极差、一会儿指全极差），
#      ★而全极差那一半其实已经过了 1% ⇒ §118 那一族：同一个符号在两份账里各指一件事。
#   ② **地板 60 秒**是给快道的：快道**相对**摆动极大（`utf8_out` 四样本极差 = 均值的 197%、
#      `l123_consumers` 102%、`inject_base_sync` 71%），★但**绝对**极差最大也只有 **0.115 秒**
#      （`name_uniq` 0.419–0.534；§301 当时只有两样本，那句写的是「<0.11 秒」，第四样本把它顶过了）
#      ⇒ 对一道样本 0.023 秒的门取 3 倍 = 0.069 秒，**比一次 fork 的抖动还小**，
#      那就是 §298 刚造出来的恒红。60 秒 = 最慢那道「快道」（parser 3.491 秒）的 17 倍、
#      = 上面那个绝对极差上界 0.115 秒的 **520 倍** ⇒ 地板买的是「噪声怎么摆都碰不到」。
#   ③ **内部限时求和**这条护栏是查出来的，不是想到的：逐道 `grep -o 'timeout [0-9]*'` 求和实测
#      只有两道非零 —— scan **120**（`:41`/`:56` 各 `timeout 60`）、agent_llm **270**
#      （`:128`/`:206`/`:221` 各 `timeout 90`），其余 15 道各 **0**。★外面的上限若小于里面
#      几个上限之和，就会**在内层还合规地等的时候把整道门杀掉** = 又是一道恒红。
#      ⇒ agent_llm 样本只有 0.17 秒而上限 330 秒，**顶上去的是它自己那三处 90**，不是猜。
#   ★`--full` 那三道带**明写的正数上限**（3060 / 6300 / 2700 秒），上限要印出来、
#   收尾要计数。三道已于 2026-11-19 各完整跑过一轮，预算由该轮实测推导；三道
#   内部另有逐案 / 逐段的 FRONT_TIMEOUT=600 与 CASE_TIMEOUT=240。显式 0 仍只表示
#   无上限，不再用于这三道已经拥有实测依据的门禁。
#   ★被上限杀掉的那道**印「超时被杀」而不是「实现红」**（§298 那个形状）：这两道门的
#   默认 gate 自己的退出码只有 0/1（实测 scan / agent_llm 两道的 `exit` 行），所以聚合器
#   看到的 124 **只可能**来自外面这一枪 ⇒ 归因不含糊。
GATES=(
  "scan.sh:文件静态扫描:720"
  "bshost_fixed_point.sh:自举定点:210"
  "lexer_cross.sh:词法交叉:60"
  "parser_cross.sh:语法交叉:60"
  # 60 → 180（2026-12-27）：60 秒是按旧 bin/bscc（词素指针化前、大文件内存尖峰版）
  # 定的。实测该旧二进制单跑 68.266s 撞 60 秒上限被杀（rc=124），但那是外部超时杀，
  # 不是实现红；bin/bscc 修复（词素空串 + 内存回落）后，两个独立计时样本
  # 55.427s / 53.688s（极差 3.2%，稳定档），按 §302 口径 3 × 55.427 ≈ 166.3，
  # 取整 180。60 秒的上限会被 55 秒级真实耗时贴着跑，噪声一冲就误杀。
  "diff_fuzz.sh:差分随机测试:180"
  "gguf_fuzz.sh:GGUF 变异模糊:120"
  "normalize_selftest.sh:规范化器自检:60"
  # 3000 → 5400（2026-12-25）：语料从 774 份涨到 1200 份（+55%），而 3000 秒的上限是
  # 按 774 份、512 秒样本 ×3 算的。实测：1200 份扫完时正好撞 3003 秒被外面杀掉，
  # 而它还在串行重跑一个被 OOM（SIGKILL 137）掐掉的 bscc 子进程 —— 不是实现红，
  # 是预算按旧语料定的。按同一口径重算：512 × (1200/774) × 3 ≈ 2375 秒，
  # 再留 OOM 串行重跑的余量，取 5400（仍远低于 5880 的 gatebite）。
  "sema_cross.sh:语义交叉:5400"
  "bshost_failmodes.sh:失败路径:90"
  "l123_consumers.sh:L1-L3 消费者:60"
  "l46_consumers.sh:L4-L6 零引用台账:60"
  "runtime_sync.sh:运行时声明同步:60"
  "runtime_unused_gate.sh:运行时反向门禁:60"
  "runtime_deps.sh:运行时依赖台账:60"
  "trust_boundaries.sh:信任边界表同步:60"
  "inject_base_sync.sh:注入基线同步:60"
  "utf8_out.sh:金标输出编码:60"
  "compression_gates.sh:压缩族门禁:390"
  "name_uniq.sh:顶层函数重名:60"
  "bscc_ident.sh:引导器标识符上限:60"
  "syntax_surface.sh:语法面基线:60"
  "skill_docs_gate.sh:技能文档基线:60"
  "module_score_gate.sh:模块评分门禁:60"
  "hub_audit_gate.sh:Hub 分层审计:120"
  "agent_llm_wired_stdio.sh:已接端点的 prompt 腿:330"
  "agent_control_plane.sh:控制面取消与审批:120"
  "mcp_config.sh:MCP 多服务器配置:120"
  "mcp_security.sh:MCP 安全基线:300"
  "cli_gate.sh:bs CLI 门面:180"
  "bsclient_src_gate.sh:客户端热加载:120"
  "bsclient_template_gate.sh:客户端模板库:180"
  "guimcp_simulate_gate.sh:guimcp 消息模拟:120"
  "ws_control_gate.sh:WS 控制面:180"
  "stream_incremental_gate.sh:真增量流式:120"
  "acp_gate.sh:ACP 总线与线格式:180"
  "bench_live_owed.sh:live 档读数:60"
  "no_line_continuation.sh:全树跨行续行:60"
  "diag_utf8.sh:诊断输出编码:60"
  "diag_bytesync.sh:诊断顺序两侧同步:60"
  "xref_ledger.sh:缺口名与节号交叉引用:60"
  "qr_png_ref.sh:QR 出图外部裁判:60"
  "memory_wired.sh:记忆通道接线:60"
  "debt_ledger.sh:欠账账本可信:60"
  "doc_index_sync.sh:文档索引同步:60"
  "bor_gate.sh:交付件重建按件名对表:240"
  "gatebite_gate.sh:量具的量具登记表对表:5880"
  "http2_frames_gate.sh:HTTP/2 帧层分格真值:60"
  "agent_reason_frame.sh:失败帧带原因文本:240"
  "agent_pure_text.sh:纯文本交付收口:240"
  "subtitle_aref_gate.sh:字幕外部裁判对表:60"
  "errors.sh:诊断族负例:60"
  "spec.sh:规范一致性:300"
  "parser_diag_gate.sh:语法语义诊断差分:60"
  "view_layout_gate.sh:视图布局对表:60"
  "heapguard_gate.sh:HEAPGUARD 探针灵敏度与读数:240"
  "gui_hot_reload_gate.sh:GUI 热加载动态展示:120"
  "gui_selfplay_gate.sh:GUI 控件自交互:150"
  "gui_real_click_gate.sh:bsclient 真窗口点击门:240"
  "gui_x11_key_gate.sh:GUI 真实 X11 按键:60"
  "gui_x11_clip_gate.sh:GUI 跨进程剪贴板:60"
  "bsclient_pages_gate.sh:bsclient 单页壳渲染:120"
  "bsclient_user_fill_gate.sh:bsclient --user 档案填充:120"
  "agent_image_roundtrip.sh:文生图联机往返:240"
  "ci_entry_sync.sh:CI 入口不漂移:60"
  "crypto_crosssign.sh:交叉签名链止锚:60"
  "bslsp_features.sh:LSP 能力:60"
  "tls13_con_gate.sh:TLS 1.3 端到端:120"
  "sfx_gate.sh:SFX 自解压往返:120"
  "cad_gate.sh:CAD STEP 门禁:900"
)
# ★默认集的条数（§302）：**在这里**取，不是在 `--full` 追加之后 —— 下面那道逐道比对
#   靠它区分「该在头部表里有一行」与「全语料那三道、本来不进表」。
#   ★写死道数是另一格 §118：加一道门忘改这里 ⇒ 比对**默默少验一道**（故此处一律现算，不写数字）。
_ndef=${#GATES[@]}

# `--full` 加三道**全语料级**差分门禁（codegen / bshost 主力 / 编译管道）。
#
# **实测代价（2026-10-14）**：`codegen_cross` 单道跑 **58 分钟仍未结束**，
# 另两道更慢 ⇒ 「必跑」那一档实际是**一两个小时**。
# **一道跑一小时的门禁，喊「必跑」等于喊「不会跑」**（bug.md §154）。
# 所以它们**保留在 `--full` 里但不进默认集**，且注释如实标注耗时 ——
# 那样至少不会有人以为随手按一下就有覆盖。
#
# ★**2026-11-03 补：这三道现在能被观察、也能被抽查了**（bug.md §292，账本
#   `T-TOOL-FULLDIFF`）。它们原来**只在收尾印一行**（逐文件的 `FAIL` 例外），
#   中途被中断时「还在推进」和「已死锁」在读数上一模一样 —— 本轮实测就是这么
#   撞出来的：三道各给 1500 秒，全部 `rc=124` 且**零行输出**。现两个开关：
#     PROGRESS_EVERY=N   每 N 份往 **stderr** 印一行 `进度 k/总数 文件名`（默认 25）
#     CROSS_SHARD=i/n    只跑第 i 片（0 <= i < n），改一行编译器时抽查 1/n 语料
#   ★两道护栏：`CROSS_SHARD` 的 i 越界直接红（写错片号原本会**一片不跑而印
#     `fail=0`**）；`total=0` 也直接红 —— 「没处理任何文件」不是通过（§207 那一族）。
#
# 真正覆盖「改了编译器」那一档的是**默认集里的三道**：`lexer_cross` /
# `parser_cross` / `sema_cross` —— 它们逐文件比退出码 + stderr 全文 + stdout 全文，
# 足以发现「bscc 接受而 bshost 拒绝」这类分歧（2026-10-14 那轮据此判定
# 无需 `codegen_cross` 兜底，论证写在 bug.md §154）。
#
# ★**同一道重复喊 `--full` 不加第二遍**（§302 顺带查出）：这一版以前把 `GATES+=(...)`
#   写在 `for a in "$@"` **里面** ⇒ `--full --full` 会把那三道各加**两次**：整集变 20 道、
#   那三道各跑两遍，而**默认那 17 道一道不多** —— 读数上唯一可见的痕迹是标题写着 20 道。
#   上限合计（下面那行「最坏墙钟」）还包含追加三道的正数上限
#   （3060 + 6300 + 2700 = 12060 秒），不能再让默认预算冒充全语料预算 ⇒
#   ★**预算那份账和实际跑的那份清单会不是同一份**，而重复跑的代价是小时级。
#   改法：旗标先收成 `full=1`，追加在参数循环**之外**做一次。
full=0
only=()
while [ "$#" -gt 0 ]; do
  a="$1"; shift
  if [ "$a" = "--full" ]; then
    full=1
  elif [ "${a#--gate=}" != "$a" ] && [ -n "${a#--gate=}" ]; then
    only+=("${a#--gate=}")
  elif [ "$a" = "--gate" ]; then
    # ★分开报：`--gate scan.sh`（空格分隔）在这里**不会**被当成名字 —— 把它接过来
    #   就得让 `--full` 那半边也支持吃下一个参数，而「旗标吃不吃参数」正是别人猜不到的那一格。
    echo "!! --gate 要写成 --gate=名字（例：--gate=scan.sh），不接受空格分隔" >&2
    echo "RESULT: FAIL"
    exit 1
  else
    # ★未知参数**当场红**（§300）。这一句以前只有 `[ "$a" = "--full" ]` 而**没有 else**
    #   ⇒ 拼错的旗标被**静默丢弃**。2026-11-05 实测的代价：`bash tests/all_gates.sh --list`
    #   （★`--list` 根本不存在）照常跑完整集 17 道 = **十三分钟 CPU**，而那一遍正好抢在
    #   一份正在量的 `run.sh` 发布读数中间 **14 分 28 秒**（§299 记了污染的方向与后果）。
    #   ★两种错都不许不吭声：少认一个旗标 = **少跑三道**、多打一个旗标 = **白烧十三分钟**，
    #   而两者的 stdout 读数**一模一样**都是「17 道全绿」。
    echo "未知参数: '$a' —— 本脚本只认 --full / --gate=名字，不猜你想要什么" >&2
    echo "用法: bash tests/all_gates.sh [--full] [--gate=名字]…" >&2
    echo "RESULT: FAIL"
    exit 1
  fi
done
if [ "$full" -eq 1 ]; then
  # ★上限那一格（§341 更新，D-05 消账）：三道已于 2026-11-19 各自以 --full
  #   整道跑完一轮全语料（实测 codegen 17 分钟 / bshost 35 分钟 / pipe 15 分钟，
  #   读数见 DEBT.md D-05），上限按「3 × 实测最大值」推导：
  #   codegen 3×1020=3060s、bshost 3×2100=6300s、pipe 3×900=2700s。
  #   之前填 0 =「明说的无上限」，是因为整道从未跑完过、没有推导依据；
  #   现在有实测读数了，就不再用无上限——天花板必须来自测量，不是免检。
  GATES+=(
    "codegen_cross.sh:代码生成交叉:3060"
    "bshost_cross.sh:主力交叉:6300"
    "compile_pipe_cross.sh:编译管道交叉:2700"
  )
fi

# ★**自检（2026-10-15 加，bug.md §207）**：本文件头部那张「覆盖的 N 道」清单
# 与下面的 GATES 数组**必须对得上**。
#   为什么要有：加 `runtime_sync.sh` 时我**忘了改头部那张表** ——
#   头部还写着「覆盖的六道」且**根本没有列 `l123_consumers.sh`**（它早就在数组里）。
#   **清单与实现对不上，正是 §118 那一族**（「字段被读才对一半」），
#   而这张表**恰恰是给人判断覆盖面的那一份** —— 它错了，覆盖面就被讲错了。
#   代价 4 行。**别的地方也有这个毛病，本轮只堵这一处。**
#
# ★**这道自检自己也栽了一次，必须记**：第一版的模式是
#   `^#   [a-z_]*\.sh ` 与 `^  "[a-z_]*\.sh:` —— **`[a-z_]` 不含数字**，
#   于是 `l123_consumers.sh`（**名字里就有 `123`**）在**两侧同时匹配不上**：
#   头部删掉那一行，`_have` 仍然是 7、`_want` 仍然是 7 ⇒ **自检照样 PASS**。
#   **它对它自己要抓的那个 bug 完全失明** —— 而读数「7 == 7」看着还挺像在工作。
#   改法：模式补上数字 `[A-Za-z0-9_]`。**教训与 §207 的 static 分类器、
#   §205 的注入基线一脉相承：量具的静默通过比量具的报错更危险。**
# ★**跑之前那一趟**（清单自检 + 上限校验）自己也要有数：它发生在 `_run_t0` **之前**，
#   所以它**不在**收尾那个「聚合器自身」的差值里 —— 不说这一句，它就会被读成「没有」（§77.2）。
_pre_t0=$(_now_ns)
_have=$(grep -c '^#   [A-Za-z0-9_]*\.sh ' "$0")
_want=$(grep -c '^  "[A-Za-z0-9_]*\.sh:' "$0")
if [ "$_have" != "$_want" ]; then
  echo "!! 头部清单列了 $_have 道，GATES 数组有 $_want 道 —— 两者对不上（§207）"
  echo "RESULT: FAIL"
  exit 1
fi

# ★**上限校验（2026-11-05 §302，账本 `T-TOOL-GATECEIL` 第②件）**：跑任何东西**之前**先把
#   17（或 20）条条目里的上限那一格验一遍，三件事缺一件就整集不跑：
#   ① 条目必须是**三段**（名字:标签:上限）。★多一个冒号不许「取前两截」—— 那正好把
#     「上限那一格漏了」读成「上限是标签的一部分」。
#   ② 上限必须是非负整数。★空、`60s`、`-1` 一律红：这里**没有默认值可 coerce**，
#     「漏填就当无上限」和 §300 那句「拼错的旗标被静默丢弃」是同一个形状。
#     唯一的合法 0 是**明写的**「无上限」，且它必须在收尾被数出来。
#   ③ ★头部表里那个〔上限 N 秒〕必须与数组里的 N **逐道相同**（不只对条目数）。
#     上一版自检只比**数量**（`_have == _want`），于是「17 行对 17 条」而**每行数字各写各的**
#     照样绿 —— 而给人看的那份恰恰是头部那张表：它写着 60、真跑的是 600，读的人无从发现。
_ceil_err=""
_ceil_sum=0; _noceil=0; _i=0
for _e in "${GATES[@]}"; do
  _s="${_e%%:*}"; _r="${_e#*:}"; _c="${_r##*:}"
  _col="${_e//[^:]/}"
  if [ "${#_col}" -ne 2 ]; then
    _ceil_err="$_ceil_err
  条目不是三段（名字:标签:上限）: $_e"; _i=$((_i + 1)); continue
  fi
  case "$_c" in ''|*[!0-9]*)
    _ceil_err="$_ceil_err
  上限不是非负整数（不 coerce、不给默认值）: $_e"; _i=$((_i + 1)); continue;;
  esac
  if [ "$_c" -eq 0 ]; then _noceil=$((_noceil + 1)); else _ceil_sum=$((_ceil_sum + _c)); fi
  if [ "$_i" -ge "$_ndef" ]; then
    # ★`--full` 那三道**不在**头部那张表里（那张表列的是默认集），所以这里不查表；
    #   三段格式与非负整数校验已经在上面对它们生效，不再要求上限必须为 0。
    _i=$((_i + 1)); continue
  fi
  _h="$(grep -c "^#   $_s .*〔上限 [0-9]* 秒〕$" "$0")"
  if [ "$_h" -ne 1 ]; then
    _ceil_err="$_ceil_err
  默认集第 $((_i + 1)) 道 $_s 在头部表里带〔上限 N 秒〕的行有 $_h 行（要恰好 1 行，§207）"; _i=$((_i + 1)); continue
  fi
  _hv="$(sed -n "s|^#   $_s .*〔上限 \([0-9]*\) 秒〕\$|\1|p" "$0")"
  if [ "$_hv" != "$_c" ]; then
    _ceil_err="$_ceil_err
  $_s：头部表写〔上限 $_hv 秒〕、数组里是 $_c —— 给人看的那份和真跑的那份不是同一个数（§207）"
  fi
  _i=$((_i + 1))
done
if [ -n "$_ceil_err" ]; then
  printf '%s\n' "$_ceil_err"
  echo "!! 上限校验没过 ⇒ **一道都没跑**（配置错了的天花板比没有天花板更坏：它会杀正常的门）"
  echo "RESULT: FAIL"
  exit 1
fi
_pre_dn=$(( $(_now_ns) - _pre_t0 ))

# ★**选中集**（§303）：`--gate=` 在**上限校验之后**才筛 —— 校验永远对整集做（见头注）。
#   ★重复选同一道**只跑一遍**并数出来（§302 那条「`--full --full` 加两遍」是同一个形状：
#   读数上唯一可见的痕迹是标题的道数，而预算那本账会对不上）。
_run=()
_dupsel=0
for _w in "${only[@]}"; do
  _hit=""
  for _e in "${GATES[@]}"; do
    _s="${_e%%:*}"
    if [ "$_w" = "$_s" ] || [ "$_w.sh" = "$_s" ]; then _hit="$_e"; break; fi
  done
  if [ -z "$_hit" ]; then
    echo "!! 未知门: '$_w'（补「.sh」后仍查不到）⇒ **一道都没跑**；可选名字："
    printf '   %s\n' "${GATES[@]}"
    echo "RESULT: FAIL"
    exit 1
  fi
  _dup=0
  for _x in "${_run[@]}"; do [ "$_x" = "$_hit" ] && _dup=1; done
  if [ "$_dup" -eq 1 ]; then _dupsel=$((_dupsel + 1)); else _run+=("$_hit"); fi
done
if [ "${#_run[@]}" -eq 0 ]; then _run=("${GATES[@]}"); fi
_sel_n=${#_run[@]}
_sel_sum=0; _sel_noceil=0
for _e in "${_run[@]}"; do
  _c="${_e##*:}"
  if [ "$_c" = "0" ]; then _sel_noceil=$((_sel_noceil + 1)); else _sel_sum=$((_sel_sum + _c)); fi
done
# ★没选就是整集 ⇒ 这两个数与上面那两道校验的数**同源**，默认那遍的输出一个字都不变。
_budget=$_ceil_sum; _noc_print=$_noceil
_selq=""
if [ "$_sel_n" -ne "${#GATES[@]}" ]; then
  _budget=$_sel_sum; _noc_print=$_sel_noceil
  _selq="（★本遍只跑**选中的** $_sel_n 道，整集 ${#GATES[@]} 道 ⇒ 「逐道耗时合计」「预算比值」量的都是这一子集）"
fi

bad=0
_run_t0=$(_now_ns)
_sum_ms=0; _unknown=0; _times=(); _killed=0; _noclk124=0
# ★Windows 适配：平台不适用（如 X11 专属门在 Windows 上没有 X11 后端）的 SKIP 不算红；
#   判据是门禁自己印 `SKIP_REASON: platform` 且结果为 SKIP。Linux 上 SKIP 仍计入不通过。
case "$(uname -s 2>/dev/null || echo unknown)" in
  MINGW*|MSYS*|CYGWIN*) _is_win=1 ;;
  *) _is_win=0 ;;
esac
_plat_na=0

if [ "$full" -eq 1 ]; then
  echo "=== 一键门禁（全量）：${#GATES[@]} 道 ==="
else
  echo "=== 一键门禁：${#GATES[@]} 道（加 --full 可并入三道全语料差分）==="
fi
if [ "$_dupsel" -gt 0 ]; then
  echo "!! 重复的 --gate= 有 $_dupsel 个 ⇒ 各只跑一遍（整集变胖而默认那几道一道不多 = §302 那格的形状）"
fi
if [ -n "$_selq" ]; then
  echo "★只跑选中的 $_sel_n 道：${_run[*]%%:*}"
fi
echo

for entry in "${_run[@]}"; do
  script="${entry%%:*}"
  label="${entry#*:}"; label="${label%:*}"
  ceil="${entry##*:}"
  # ★上限那一格怎么显示：0 **不许**显示成「0 秒」（会被读成「上限 0 秒 = 一跑就杀」），
  #   也不许显示成空白（会被读成「忘了填」）。⇒ 明写「无上限」，并在收尾数出来。
  if [ "$ceil" = "0" ]; then _ct='无上限'; else _ct="${ceil} 秒"; fi
  printf '%-28s ' "$label"
  _t0=$(_now_ns)
  # ★`timeout -k 10`：先 TERM、10 秒还不退再 KILL。★这里**只包外层**，
  #   不动那 15 道自己的脚本（§302 要的是「一处加天花板」，不是「十五处各拍一个数」）。
  if [ "$ceil" -gt 0 ]; then
    if command -v cross_pg_timeout >/dev/null 2>&1 && command -v setsid >/dev/null 2>&1; then
      out="$(cross_pg_timeout "$ceil" bash "tests/$script" 2>&1)"
    else
      out="$(timeout -k 10 "$ceil" bash "tests/$script" 2>&1)"
    fi
  else
    out="$(bash "tests/$script" 2>&1)"
  fi
  rc=$?
  _t1=$(_now_ns)
  _dn=$(( _t1 - _t0 ))
  if [ "$_dn" -lt 0 ]; then _unknown=$((_unknown + 1)); _ms=-1; else _ms=$(( _dn / 1000000 )); _sum_ms=$(( _sum_ms + _ms )); fi
  _times+=("$_ms|$(_fmt_s "$_dn")|${label}|${script}")
  # ★**是不是外面这一枪杀的**，用「用时 ≥ 上限」判，不只看 rc=124：
  #   实测 scan.sh / agent_llm_wired_stdio.sh（全仓仅有的两处内部限时）自己的退出码只有 0/1，
  #   而其余 15 道没有任何内部限时 ⇒ ★**默认集里** 124 只可能来自外面。但这条**留给读数验证**，
  #   不写死成判据：真出现「124 而用时明显低于上限」时，得让下面那段把它说出来。
  _tk=0
  if [ "$rc" -eq 124 ] && [ "$ceil" -gt 0 ] && [ "$_dn" -ge 0 ] &&
     [ "$_dn" -ge $(( ceil * 1000000000 )) ]; then
    _tk=1; _killed=$((_killed + 1))
  fi
# ★**绿必须是三道门一起点头**（§297）：`rc==0`、有 `RESULT: PASS` 行、且没有 `RESULT: SKIP` 行。
#   旧的判定式只有前两半（`rc==0` 且没有 `RESULT: FAIL`），于是两个方向都通向「全绿」：
#   ① **一句不说的门**算过 —— `scan.sh` 与 `no_line_continuation.sh` 此前**根本不印判决行**，
#      而 `scan.sh` 连退出码都不按判据走（实测：`BSCC=/bin/true bash tests/scan.sh` 与真跑一遍
#      **逐字相同**、`bash tests/scan.sh nope_dir` 读出 `files=0` 也是 rc=0 ⇒ 判 PASS）；
#   ② **自己报告没跑的门**算过 —— `agent_llm_wired_stdio.sh` 在 `bin/bsagent` 或 python3 缺失时
#      印 `RESULT: SKIP` 并 exit 0（实测 `BSAGENT=/tmp/nope bash tests/agent_llm_wired_stdio.sh`
#      → rc=0、PASS/FAIL 行各 0 ⇒ 判 PASS）。⇒ 同一份注释（上面第 41 行「每道末尾都印
#      `RESULT: PASS` / `RESULT: FAIL`」）在 17 道里有 2 道不成立，而聚合器看不出来。
#   SKIP 现在**单列一档**并计入不通过：它不是「红」，但它是「今天没人看过这一格」，
#   不能读成绿（§77.2「不许静默跳过」、§291「恒红的门等于没有门」的中间那一档）。
  res="$(printf '%s\n' "$out" | grep -c '^RESULT: PASS')"
  refail="$(printf '%s\n' "$out" | grep -c '^RESULT: FAIL')"
  rskip="$(printf '%s\n' "$out" | grep -c '^RESULT: SKIP')"
  if [ "$_tk" -eq 1 ]; then
    echo "FAIL  ($script, rc=124, $(_fmt_s "$_dn")s, 上限 $_ct —— ★**超时被杀，不是实现红**）"
    # ★这里贴的是**尾 12 行**而不是「标红的行」：被杀的那道**根本没有**判决行可贴，
    #   唯一有信息的是它**停在哪儿** —— 有 PROGRESS_EVERY 的道，最后一行就写着那份文件。
    printf '%s\n' "$out" | tail -n 12 | sed 's/^/    │ /'
    echo "    │ ⇒ 要更大的预算重跑这一道：bash tests/all_gates.sh --gate=$script（★走判定链：带天花板、带 SKIP 那一档），"
    echo "    │   或改本文件 GATES 里这一条的上限；单独 bash tests/$script 也能跑，但**那三样都没有**（§303 头注）"
    bad=$((bad + 1))
  elif [ "$rc" -eq 0 ] && [ "$refail" -eq 0 ] && [ "$rskip" -eq 0 ] && [ "$res" -ge 1 ]; then
    echo "PASS  ($script, $(_fmt_s "$_dn")s / 上限 $_ct)"
  elif [ "$rskip" -gt 0 ] && [ "$refail" -eq 0 ]; then
    if [ "$_is_win" -eq 1 ] && printf '%s\n' "$out" | grep -q '^SKIP_REASON: platform$'; then
      echo "N/A   ($script, $(_fmt_s "$_dn")s / 上限 $_ct —— 平台不适用：不计通过也不算失败)"
      _plat_na=$((_plat_na + 1))
    else
      echo "SKIP  ($script, rc=$rc, $(_fmt_s "$_dn")s / 上限 $_ct —— **这道门今天没跑，不算绿**）"
      bad=$((bad + 1))
    fi
  else
    echo "FAIL  ($script, rc=$rc, $(_fmt_s "$_dn")s / 上限 $_ct, RESULT行 pass=$res fail=$refail)"
    if [ "$rc" -eq 124 ]; then
      # ★124 而**没到**上限 ⇒ 不是外面这一枪杀的 —— §298 那个形状的镜像：
      #   「超时必须点名是谁打的」，方向报错了同样是假信息（这里报的是「没有超时」）。
      if [ "$ceil" -eq 0 ]; then
        echo "    │ ★rc=124 而这一条填的是**无上限** ⇒ 不是外面杀的，是这道门**内部**的限时（逐案 240 / 逐段 600）"
      elif [ "$_dn" -lt 0 ]; then
        echo "    │ ★rc=124 而耗时**读不出来** ⇒ 不能断定是不是上限杀的（§77.2：测不出来不等于没发生）"
        _noclk124=$((_noclk124 + 1))
      else
        echo "    │ ★rc=124 但用时 $(_fmt_s "$_dn")s < 上限 $_ct ⇒ **不是外面这一枪**，是这道门自己返回 124"
      fi
    fi
    # ★把红的那道**自己的**输出贴出来：这里原先收尾写「详见上方各道的输出」,
    #   而上面什么都没有 —— out 被捕获后就丢了。「一键门禁红了」必须再手工逐道
    #   跑一遍才知道红在哪, 与 §277 门禁层「静默通过」同族: 不是判据错,
    #   是**判据拒绝说出它看见了什么**。
    #   ★第一版取「尾 25 行」, 当场量出**贴错了部位**：`inject_base_sync` 按脚本名
    #   字典序打印, DIFF/MISS 全排在头部, 尾巴是一串 OK —— **有界不等于有用**。
    #   现在按**判据自己标红的词**挑行（有界：15 行）, 挑不到才退回尾 25 行,
    #   保证「红但没有一句解释」这种形状不会再次出现。
    reason=$(printf '%s\n' "$out" | grep -E 'FAIL|DIFF|MISS|^!!' | head -n 15)
    [ -n "$reason" ] || reason=$(printf '%s\n' "$out" | tail -n 25)
    printf '%s\n' "$reason" | sed 's/^/    │ /'
    bad=$((bad + 1))
  fi
done

echo
echo "=============================="
# ★耗时小结（§301）。三样都要说清，缺一样这行就是半句话：
#   ① 各道相加 ② 本脚本自己掐的全程 ③ ★两者之差 = 聚合器自身的开销。
#   只报①会让人以为知道了整遍墙钟，只报②会让人以为每道都一样慢。
_run_dn=$(( $(_now_ns) - _run_t0 ))
_aggr_dn=$(( _run_dn - _sum_ms * 1000000 ))
echo "逐道耗时合计 $(_fmt_s "$((_sum_ms * 1000000))")s / 全程 $(_fmt_s "$_run_dn")s（★差 = 聚合器自身 $(_fmt_signed "$_aggr_dn")s：逐道 fork + 判决那几个 grep）"
echo "  ★「全程」的取点在**上限校验之后**（这个定义 §301 就在用，本轮不改它）⇒ 跑之前那一趟不在上面那个差值里，"
echo "    它单独量得 $(_fmt_s "$_pre_dn")s（清单自检 2 次 grep + 逐道比对每道 2 次外部命令），"
echo "    ★整脚本口径（从 cd 到收尾）= 全程 + 那一趟 = $(_fmt_s "$(( _run_dn + _pre_dn ))")s"
if [ "$_unknown" -gt 0 ]; then
  echo "!! ★其中 **$_unknown 道耗时未知**（量具没读到位：既没有 \$EPOCHREALTIME、「date +%s%N」也没给出数字）"
  echo "!! ⇒ 上面那个合计**不完整**，不许当整遍墙钟用，更不许拿它去定天花板（§77.2：测不出来不是 0）"
fi
echo "最慢三道（★这是「先逐道计时、再谈预算」的那份底账，账本 T-TOOL-GATECEIL 要的就是这几个数）："
printf '%s\n' "${_times[@]}" | sort -t'|' -k1,1 -rn | head -3 |
  while IFS='|' read -r _ms _s _label _script; do
    printf '  %8s  %-26s %s\n' "${_s}s" "$_label" "$_script"
  done

# ★预算小结（§302）。这三行说的是**另一件事**，不许和上面那行混读：
#   上面那行是**实测**（今天真跑了多久），这里是**预算**（各道上限相加 = 最坏墙钟）。
#   两个数各自的用处也不同：实测用来定天花板，预算用来回答「整集最坏挂多久」。
echo "天花板：默认 ${_ndef} 道**各有一道上限**，相加 = ${_ceil_sum} 秒 = $(( _ceil_sum / 60 )) 分 —— ★这是**最坏墙钟**（每道都用满），不是实测"
if [ "$_sel_n" -ne "${#GATES[@]}" ]; then
  echo "  ★本遍是 --gate 选中的 $_sel_n 道：这几道的上限相加 = ${_budget} 秒（整集 ${#GATES[@]} 道 = ${_ceil_sum} 秒）"
  echo "    ★比值按**选中集**算 —— 拿一道门的实测去除以 ${#GATES[@]} 道门的预算，得到的是「这一道占整集多少」，不是「这一道余量够不够」"
fi
if [ "$_budget" -gt 0 ]; then
  # ★比值取**一位小数**：整数百分比在只跑几道的场合会把 0.3 秒 / 120 秒 报成「0%」，
  #   而「0%」读起来像「没跑」—— 同一个位置的 0 又成了 §77.2 那种「测不出来读成没有」。
  _pct10=$(( _sum_ms / _budget ))          # = 百分比 × 10
  printf '  实测合计 %s 秒 = 那份预算的 %d.%d%%（★比值低不等于余量浪费：慢四道的余量买的是「挂死有尽头」）\n' \
    "$(_fmt_s "$((_sum_ms * 1000000))")" "$(( _pct10 / 10 ))" "$(( _pct10 % 10 ))"
fi
if [ "$_noc_print" -gt 0 ]; then
  echo "  无上限 $_noc_print 道（★这是**明写的** 0、不是漏填；追加的三道全量门已改用正数上限）"
else
  echo "  无上限 0 道 ⇒ 本遍每一道都在自己的上限之内（跑 --full 时追加的三道也带正数上限）"
fi
if [ "$_killed" -gt 0 ]; then
  echo "!! ★本轮 **$_killed 道被上限杀掉**（rc=124）⇒ 判决是「预算不够」或「真挂死」，**不是实现红**；"
  echo "!!   各道下面贴了它停在哪儿。★要收口先查它为什么不停，不许把上限调大交差（§298 那一格的原话）"
fi
if [ "$_noclk124" -gt 0 ]; then
  echo "!! 另有 $_noclk124 道 rc=124 而耗时**读不出来** ⇒ 归因未定，★不许把它算成「没超时」"
fi

if [ "$bad" -eq 0 ]; then
  if [ "$_plat_na" -gt 0 ]; then
    echo "平台不适用 $_plat_na 道（N/A，不计通过也不算失败）"
    echo "全部 ${_sel_n} 道已判：通过 $((_sel_n - _plat_na)) 道，平台不适用 $_plat_na 道$_selq"
  else
    echo "全部 ${_sel_n} 道门禁通过$_selq"
  fi
  echo "RESULT: PASS"
  exit 0
fi
echo "$bad / ${_sel_n} 道门禁失败 —— 红的那几道已把自身标红的行贴在各自行下（≤15 行, 前缀 │）$_selq"
echo "RESULT: FAIL"
exit 1
