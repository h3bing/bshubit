# L4 领域层 (Domain Hub)

## 定位

L4 是面向具体应用场景的高层 Hub 层，直接可用。所有领域结构以 L1 的统一 HubHeader 开头，通过 L2 的通用数据结构（切片/缓冲/映射）承载数据，收发路径复用网络公共层，禁止直接调用运行时裸函数（统一走 `L1-base/hub_ptr.bs` 的 `ptr_*` 系列）。

## 融合规范（全层强制）

1. **统一头部**：所有领域结构首个字段必须为 `header: HubHeader @ 0`，创建时调用 `hub_header_create`（尺寸参数显式 `as U32`）
2. **类型常量**：每个领域结构在 `core.bs` 注册类型常量，并同步更新 `hub_type_is_valid` 校验与 `hub_type_name` 名称映射
3. **内存管理**：统一通过 L1 指针封装（`ptr_alloc/ptr_free/ptr_memcpy/ptr_read_*/ptr_write_*`），裸运行时函数零残留
4. **数据结构复用**：动态数据用 L2 切片/缓冲（自动扩容），键值数据用 L2 映射，字符串拼接用 L1 文本模块
5. **行协议收发**：复用 `network/net_common.bs`（连接/完整发送/行读写），禁止重复实现
6. **确定性布局**：字段大小固定、偏移显式，跨平台字节级一致

## 类型常量表（core.bs 网络段 400 段）

| 常量 | 编号 | 对象 | 结构大小 |
|---|---|---|---|
| HUB_PACKET | 400 | 网络包 | — |
| HUB_TCP_SOCKET | 401 | TCP 套接字 | — |
| HUB_POP3_CONN | 402 | POP3 连接 | 104 字节 |
| HUB_FTP_CONN | 403 | FTP 连接 | 128 字节 |
| HUB_SMTP_CONN | 404 | SMTP 连接 | 104 字节 |
| HUB_IMAP_CONN | 405 | IMAP 连接 | 112 字节 |
| HUB_SSE_EVENT | 406 | SSE 事件 | 64 字节 |
| HUB_SSE_CLIENT | 407 | SSE 客户端 | 72 字节 |
| HUB_MQTT_CONN | 408 | MQTT 连接 | 80 字节 |
| HUB_WS_CONN | 409 | WebSocket 服务端连接 | 72 字节 |
| HUB_WS_FRAME | 410 | WebSocket 服务端帧 | 56 字节 |
| HUB_H2_CONN | 411 | HTTP/2 连接 | 96 字节 |
| HUB_SSH_CRYPTO | 412 | SSH 密码学状态 | 96 字节 |
| HUB_HTTP | 413 | HTTP 消息 | — |
| HUB_URL | 414 | URL | 80 字节 |
| HUB_REDIS_CONN | 416 | Redis RESP 连接 | 80 字节 |

其余领域常量：WEBSOCKET=420、FILE=500、PROCESS=510、TIME=520、RESULT_SET=600、ARCHIVE=700、HASH=800、KEY=801、CERT=802、TLS_SESSION=803、TENSOR=900、MODEL=901、WIDGET=1000 等，定义见 `core.bs`。

## 网络类 (network/)

### 行协议家族（邮件与文件传输，已全面融合）

| 模块 | 协议 | 融合要点 |
|---|---|---|
| `hub_pop3.bs` | POP3 (RFC 1939) | 连接/收发/行读取复用公共层；命令拼接用 L1 文本模块；正文用 L2 缓冲自动扩容 |
| `hub_ftp.bs` | FTP | 同上；数据通道（LIST/RETR）用 L2 缓冲自动扩容 |
| `hub_smtp.bs` | SMTP | TLS 感知收发（对齐 tls_session_ops 实际 API）；邮件组装按当前消息模型（载荷 + 收发件人字段） |
| `hub_imap.bs` | IMAP | 带标签命令用 L1 文本模块两级拼接；行读取复用公共层 |

四个模块的连接对象均为『统一头部 + 确定性布局』，字段访问保持显式偏移。

### Web 与消息类

| 模块 | 职责 | 融合要点 |
|---|---|---|
| `hub_http.bs` | HTTP 语义（请求/响应/头部/载荷） | 头部集为 L2 映射结构（示范实现）；TCP 收发复用套接字模块 |
| `hub_url.bs` | URL 解析 | 统一头部，确定性布局 |
| `hub_tcp_socket.bs` | TCP 套接字封装 | 统一头部，供 HTTP 等上层复用 |
| `hub_web_socket.bs` / `hub_ws_server.bs` | WebSocket 客户端/服务端 | ✅ 客户端为确定性布局示范；服务端连接与帧双对象融合（409/410），完整读取复用公共层 |
| `hub_sse.bs` | Server-Sent Events | 事件与客户端双对象纳入统一头部（406/407） |
| `hub_jsonrpc.bs` | JSON-RPC 2.0 over HTTP | 手工构建 JSON 字符串路线（未使用的视图定义已清理） |
| `hub_notify.bs` | 通知推送 | — |
| `hub_scraper.bs` | 网页抓取 | 纯算法实现，无领域结构 |
| `hub_redis.bs` | Redis RESP 客户端 | 连接对象融合（416）；回复解码为**树**（数组递归挂子回复），读缓冲跨 TLS 记录续用；明文 6379 / rediss 隐式 TLS 双通道 |

### 二进制协议类（已全面融合）

| 模块 | 职责 | 融合要点 |
|---|---|---|
| `hub_mqtt.bs` | MQTT 客户端 | 连接对象融合（408）；连接建立复用公共层 |
| `hub_http2.bs` + `hub_hpack.bs` | HTTP/2 与 HPACK 头部压缩 | 连接对象融合（411）；线格式帧视图属死代码已清理；HPACK 为纯编码算法 |
| `hub_dns.bs` | DNS 消息解析 | 线格式解析，无领域结构 |
| `hub_ssh_proto.bs` | SSH 传输层协议 | 密码学状态对象融合（412）；与线格式共存的结构已清理；AES-GCM 原语待实现（独立密码学专项） |
| `hub_ssh.bs` | ssh 命令会话管理 | 会话对象，独立于传输层 |
| `hub_ssh_crypto.bs` | X25519 密码学层 | 纯算法实现 |

## 密码学与认证 (crypto/)

**读表先读这一句**：下表右侧一列是**编译融合状态**，不是密码学可用性。摘要（SHA-1 / SHA-256 / SHA-384 / HMAC / TLS 1.2 PRF）、分组密码（AES-256 / GHASH / GCM）、**大数算术**（32 位 limb 的加/减/乘/Knuth 除法/模乘/模幂）与 **RSA 公钥侧**（模幂 + PKCS#1 v1.5 加密/验签）这四层已经从骨架变成**真实现**，全部与 openssl、pycryptodome、cryptography(OpenSSL 后端) 及 python 的 `int` 逐字节对拍，见「向量门禁」段；**握手与记录层仍是有形状的骨架** —— 视图、偏移、Hub 头部与注册位齐全，但 ClientHello 不带 ALPN/supported_versions/key_share、Finished 是抄字节、证书主机名只看 CN。**「已融合」不等于「能保护任何东西」**，把它当现成 TLS 客户端复用会直接得到一条假的安全链路。逐文件的实/假/幻影判定与缺口清单见 `bug.md §15.2`。

| 模块 | 职责 | 融合状态 |
|---|---|---|
| `hub_crerr.bs` | 密码学错误码段（-81..-86）的唯一持有者 | 纯常量；新增负码只改这一处，避免各模块各定各的 -81 |
| `hub_sha2.bs` | SHA-256 / SHA-384（FIPS 180-4，显式上下文 + 分段喂入） | ✅ 真实现；六组向量对拍通过（`tests/cases/crypto_sha2.bs`） |
| `hub_hmac.bs` | HMAC-SHA256 / HMAC-SHA384（RFC 2104/4231） | ✅ 真实现；十组向量对拍通过（`tests/cases/crypto_hmac.bs`） |
| `tls_prf.bs` | TLS 1.2 PRF = `P_SHA384`（RFC 5246 §5） | ✅ 真实现；跨块/截断/空密钥/空 seed 十组对拍（`tests/cases/tls_prf.bs`） |
| `hub_aes.bs` | AES-256 单块加密（FIPS 197，**只有前向**） | ✅ 真实现；十组 KAT + 轮密钥字 + 原地/链式各一组对拍（`tests/cases/crypto_aes.bs`），解密在 GCM 用例里用不到 |
| `hub_gcm.bs` | AES-256-GCM（NIST SP 800-38D，AEAD + 16 字节标签） | ✅ 真实现；九组 seal / 两组 open / 往返 / 三种篡改必回 -85 / 分段喂入等于一次性喂入 / 状态机负码（`tests/cases/crypto_gcm.bs`） |
| `hub_bn.bs` | 无符号大数算术（边界大端、内部 32 位 limb）：装卸 / 比较 / 加减 / 乘 / Knuth D 带余除法 / 模乘 / 左到右模幂 | ✅ 真实现；与 python `int` 对拍 —— 24 组钉死向量 + **240 例恒等式扫描**（`q*d+r==a ∧ r<d`）+ RSA-2048 模数上 e=65537/e=17 各一次（`tests/cases/crypto_bn.bs`）。形状是「8 字节头 + 内联 limb」的一次性堆缓冲，容量不足一律 `-86` 不静默截断；**只有公钥侧**，没有 Montgomery / 窗口 / CRT |
| `hub_asn1.bs` | 严格 DER 读取器：TLV 走法、OID/小非负整数/时间三类取值，**只回偏移不复制字节** | ✅ 真实现；每节点 `(off,tag,hdr,vlen,next)` 逐字节对拍 `openssl asn1parse -inform DER -i` 的 11 棵树（含两字节长度字段的 311 字节树），14 条畸形树全部拒绝，另有 240 轮 × 至多 24 孩子的**长度恒等式扫描**（读取器报出的三元组 == 构造时的已知值，共 5687 例，`tests/cases/crypto_asn1.bs`）。**拒 BER**：不定长、非最小编码、长度前导零一律 `-87`，而这六条本机 openssl 全都照收（rc=0）——「openssl 能读」不是合法 DER 的证据，这一层必须自己判。**结构失败只有一个码** `-87 CR_ERR_DER`，「没有兄弟了」是 `-88 CR_ERR_END`（控制流与错误相反，绝不能混），证书级判决另立 `-89 CR_ERR_X509`；细节一律留在出参，不进返回值。INTEGER 只解 ≤8 字节的非负最小编码（`00 80` 是 128 的**必需**形式，`00 7f` 才是多余的填充），时间只认必须带 `Z` 的 UTCTime/GeneralizedTime。**不做 DER 写、不做 X.509 语义** |
| `hub_rsa.bs` | RSA **公钥侧**：`m = x^e mod n`、EME-PKCS1-v1_5 加密（type 02）、EMSA-PKCS1-v1_5 验签（SHA-256/SHA-384 的 DigestInfo 定长表） | ✅ 真实现；2048 位真钥匙上 openssl / pycryptodome / cryptography 三口径同意的密文与签名各一组，外加「`encrypt` 输出 == 对同一 EM 直接做公钥运算」的构造恒等式与逐字节钉死的 EM（`tests/cases/crypto_rsa.bs`）。**没有私钥、没有 CRT、没有解密**；填充随机数由调用方给，PS 里出现 0x00 回 `-81` 而**不替换**；`sig >= n` 与「验不过」合并成同一个 `-85`（失败种类不外泄），`-81/-86` 只留给调用方自己递错东西；比较一律累加异或不提前退出；不做 OAEP/PSS。**公钥的 `nlen` 是量值长度，不是 DER INTEGER 的字节数**（判据 7）：1024 位模数在 DER 里被符号位补成 129 字节，而 PKCS#1 的 `k` 必须是量值长度 —— 拿 129 当 `k` 的症状是「每一张真证书都验签失败」，见 `bug.md §三十六` |
| `hub_x509.bs` | X.509 v3 证书字段定位：一张 DER 走成 128 字节栈上视图（TBS / 版本 / 序列号 / 两个 AlgorithmIdentifier / issuer / subject / 有效期 / SPKI / 扩展清单 / 签名的**偏移表**），外加按 OID 取名字属性、按 OID 找扩展、从 SPKI 造 `hub_rsa_pub` | ✅ 真实现；八张**真证书**（RSA-1024，root/int/leaf/two/gtime/int/plain/unk 各自覆盖一条结构分支）由 `tests/pki_gen.py` 造，取证字节与**全部考卷**同批生成为 `tests/pki_fx.bs`，门禁里一条期望字面量都没手抄（`tests/cases/crypto_x509.bs`）。整行对拍 + 三条独立重新实现的走法（扩展表 / SAN GeneralName / `find_ext` 命中表）+ 公钥 `nbits/nlen`。13 个破坏样本钉住 `-87 结构不合法 / -89 形状合法但本层不支持 / -88 找不到（正常终止）` 三档，其中 **11 条本机 openssl 收得下**，以 `xr.selfclaim n=11` 登记为本层独立主张的严格性。**只做定位，一个策略都不判**：不验签、不判期、不认 CA、不比主机名（那些分别归 §15/§16/§17 的模块）；序列号只按字节存在，绝不走 `hub_asn1_uint`（20 字节合法而 uint 只吃 8）；BIT STRING 的 unused bits 与 BOOLEAN 一律严格。**`tbs_off/tbs_len` 是这张视图里唯一含 TL 头的区间**（判据 12）：`signatureValue` 签的是 TBSCertificate 的**完整 DER 编码**，按值域去 hash 等于每一张真证书都验签失败，见 `bug.md §三十六` |
| `hub_tls_session.bs` | TLS 会话对象（统一头部，803） | ✅ 结构已融合；无转录/随机数/密钥块/序列号字段 |
| `tls_session_ops.bs` | 会话状态管理与收发（替代裸指针访问器） | ✅ 导入路径全规范化；`recv` 把「对端关闭」与「出错」混为同一返回值 |
| `tls_handshake.bs` | TLS 握手（消息编解码） | 纯算法辅助；随机数为 LCG、Finished 为抄字节，**握手本身不可用于真 TLS** |
| `tls_consts.bs` | TLS 常量表 | 纯常量 |
| `hub_host.bs` | 服务端主机名判决：拿 `hub_x509` 的视图走 SAN 的 `dNSName` / `iPAddress` 两路，加一条纯字符串的通配规则与 IPv4 严格解析 | ✅ 真实现；八判据在文件头（**只看 SAN 绝不回落 CN**、通配符只能独占最左标签且绝不跨 `.`、参考身份里的 `*` 一律不匹配、两边都不许有空标签、host 允许剥一个根点而证书名字不许、253/63 超限**不截断**、IP 字面量绝不与 dNSName 比、IPv6 只判定不比对）。考卷是**五张证书 × 96 格**判决位串，默认基准 `openssl x509 -checkhost`，本层按 RFC 6125/CA/B 主张更严的 **11 格逐个在 `pki_gen.py:HN_SPEC` 里写明判据出处**，脚本反查「标了覆盖却与基准一致」的假登记并当场炸；绊线 `hh.selfclaim n=11 want=11`（字面量）+ `hh.units`（59 行无基准的单元格）。含三对**可判别格**（253/254、63/64、`10.0.0.1`/`010.0.0.1`），专治「超限就截断」与八进制读法。错误码与判决**分开**：返回码说判断成没成，`out` 说匹不匹配；畸形 SAN 回 `-87` 而不是判 0。见 `bug.md §18.11` |
| `hub_trust.bs` | 信任锚装载：一份 PEM 的 CA 文件 → 只读锚表 + 按主体名查槽（**不做任何信任判定**） | ✅ 真实现；九判据在文件头（标签必须恰好是 `CERTIFICATE`，出现 `PRIVATE KEY`/`TRUSTED CERTIFICATE` 是错而不是「跳过」；块内不许再出现 `-----`；**base64 严格到比特** —— 字母表只 `A-Za-z0-9+/`、`=` 只在末尾且个数与余量配对、**填充位的非零余比特判死**（比 openssl 严）；入表前先过 `hub_x509_parse`；一次 `add_pem` **全进或全不进**（`trust_rollback` 只退本次新槽）；去重只认字节全等；三道容量上限回 `-86` 不 realloc；返回码说装载、`added` 说张数、`why` 说本机原因；失败路径不改表）。考卷是 `pki_gen.py` 生成的 **22 个 PEM 样本**，每行钉 (返回码, 本机原因, 表里锚数, 本次新增数) 四格：合法样本的锚数由**第三方读者逐块解 DER 再去重**算出（块数 ≠ 锚数正是判据 6 在测的东西），坏样本的锚数恒 0（只钉返回码等于允许「报错了但表已脏」）。绊线为字面量：`ht.selfclaim n=2 want=2`、`ht.samples=22`、`ht.units=81`。另有**系统 CA bundle** 那一段（`/etc/ssl/certs/ca-certificates.crt` 装得成、非空、每张锚能用自己的字节查回自己）—— 只报派生布尔，张数不进逐字节基线。见 `bug.md §18.12` |
| `hub_chain.bs` | 证书链判决（调用方给顺序，**不搜索建链**）：一张链 + 一张锚表 → 能不能信 + 本机原因 | ✅ 真实现；十二判据在文件头（**止于锚有三种形状**：锚签发链末 / 自签锚就在链里（那一次自签验签照做）/ 链末本身在锚表里（pinning 一张非自签中间 CA，跳过那次永远验不过的自验签，过期与 CA 两道照判）、**除叶子每张都要 cA=TRUE**（`basicConstraints` 缺失即拒，不回落）、pathlen 按**链上真实索引**算（`i - 1 <= pathlen`，锚在链里时是 `n - 2`）、有效期含两端且**锚也判**、`now` 由调用方给（本层不读时钟）、KU/EKU **只在存在时判**、做父的必须 v3、两处算法标识必须相等且只在 `{sha256,sha384}WithRSA` 白名单内（不支持回 `-89` 不与 `-85` 混档）、名字比较 = **原始 DER 字节全等**（不做任何规范化）、两道容量上限回 `-86` 不 realloc、`why` 每次调用先重置）。门禁 `tests/cases/crypto_chain.bs`：**18 个场景 × (加载, 返回码, why, 张数, 与基准是否相反)** 全部来自 `pki_gen.py:CHAIN` 表，`OSSL` 列是本机 `openssl verify` 的退出码（`-partial_chain -auth_level 0 -check_ss_sig` 三个开关各自改了什么写在脚本判据 C2），与基准相反的行必须在 `CHAIN_SPEC` 里逐行写明判据出处、脚本反查假登记；绊线是**硬编码字面量** `hc.selfclaim n=2`、`hc.scenes=18`、`hc.units=66`。另有表本身的两段：插入序即返回序、返回指针是拷贝不是别名、`-86` 在解析**之前**判、验证只读（同一张表能连着判两次）。见 `bug.md §三十六` |
| `hub_cert.bs` | X.509 证书（统一头部，802，DER 拷入切片） | 结构已融合；CN 提取为裸扫字节、主机名校验只看 CN。**已被 `hub_x509.bs` 取代** —— 朴素 DER 读取（不拒 BER）+ 只认 CN 的校验在两处都是安全边界，P2f 之后的 TLS 代码一律**不得** import 本文件；本行留到它被摘除的那一轮 |
| `hub_hash.bs` | 哈希（FNV/CRC）与密钥（统一头部，800/801） | ✅ 已融合；`digest` 为 U32，装不下 384 位摘要，定长摘要一律走 `hub_sha2` |
| `sha1.bs` | SHA-1 算法 | ✅ 真实现（只服务 WebSocket 握手与旧数据校验）；输出序列化曾漏掉末两字节，已由 `tests/cases/crypto_sha1.bs` 钉住 |

向量门禁的纪律：**期望值一律取自第三方工具（openssl / python `hmac` / `int` / pycryptodome / cryptography），不凭记忆手写**；两处独立实现（如 pycryptodome 与走 OpenSSL 后端的 cryptography）对不上时谁都不能当基准，只能再找第三个口径。门禁同时打印实算十六进制 —— 常量钉住「实现改了没察觉」，实算值摆出「哪一字节先错」。凭记忆写错的那一类已经踩实过三次（SHA-1 的 RFC 6455 握手样例记成了另一串、AES 轮密钥记错两个字，都是靠门禁红字才发现）。第四次要感谢门禁没红：**GCM 慢通道的一条标签「看着对不上」，实际是我复核时把 16 字节明文写成了 32 字节** —— 差点把正确的期望值改错。所以复核向量用的脚本也要打印明文长度，且必须与门禁里那一行的 `plen` 一字不差。第五、六例在大数层：`e.big` 的期望值是凭记忆编的（登记前换成 python 实算）、`V_DR3` 抄错一位（这一次门禁先红，python 复核证明该改的是常量）—— **门禁红字与复核脚本必须至少有一方打印完整输入与输出**，否则「是实现错还是期望错」根本判不了。新增的 `.bs` 门禁必须**在 bscc 与 bshost 两侧同时 `--check` 干净、`--run` 输出逐字节一致**才登记期望文件（`"\x00"` 那类只被一侧接受的写法已经踩过一次）。

第七例不在「记错常量」这一类里，而是**基准本身口径太宽**：`hub_asn1.bs` 的十六个畸形 DER 负例里，有六条本机 `openssl asn1parse -inform DER` 与 `openssl x509 -inform DER` 都返回 rc=0 —— 不定长 `3080…`、非最小编码 `308103`、长度前导零 `3083000003`、尾部多余字节、`308100` 零长形的长度、裸 `0000`。它是 BER 解析器，「openssl 能读」从来不是「合法 DER」的证据。这类坑的害处在双侧不对称：验签侧宽容、签发侧严格，两种读法看到的字节区间可以不一样，签名-内容分离攻击就长在缝上。处理方式是把这六条**逐个显式登记为本层独立主张的严格性**，并在门禁里加一条 `st.selfclaim n=6 want=6` 的绊线 —— 日后谁想以「openssl 也接受」为理由放宽判据，这条会先红。同理，凡第三方工具与判据的严格程度不一致，期望值就只能取自它「比自己更严」的那一侧。

三条与「拿别人口径当基准」同等级的坑，登记在此避免再撞：**① 除数为运行时表达式的 U64 `/` 与 `%` 在两侧都被编成有符号除法**（除零守卫把操作数降级成 `long long`），只有被除数 ≥ 2^63 才露馅，字面量除数则走正确的无符号通路 —— 详见 `bug.md §18.1`，本层大数用 `bn_divrem64` 规避，提单落实前**任何半个双字的算法都别直接写 `/`**。**② 钉死向量盖不住「只在一部分输入上错」的缺陷**：右移进位取错半边时，`bits == 0` 那一条除数恰好免疫，五条除法向量全绿而模幂仍错；补的是**恒等式扫描**（`q*d + r == a ∧ r < d`，240 组确定性伪随机）。扫描只需要口径自洽、不需要第三方基准，因此不违反上述纪律，且应当成为**每一个有除/移位/进位的模块的默认门禁形态**。**③ 自己验自己的恒等式，钉不住「两边同错」的构造**：RSA 的 EM 少写最前面那个 `0x00`，密文长度照常、`pow(c,d,n)` 往返照样"成功"（往返两端用的是同一条错 EM），抓它的是 cryptography 与 pycryptodome 同时拒绝解密。所以 `crypto_rsa.bs` 里**构造恒等式（`encrypt` == 对同一 EM 直接公钥运算）与第三方实算密文、逐字节钉死的 EM 三条并存**，少一条就留下一整块盲区。另记一条语言事实：`loop:` 只认 `break`，`loop: when i < n: …` 条件转假后并不退出而是原地转圈（详见 `bug.md §18.7`）。

另有一条同等级，来自 `hub_x509.bs`（`bug.md §18.10`）：**只测「解析成功」的证书门禁等于没测。** 它的 `parse` 一直是绿的，而 `name_attr` 与 `pubkey_rsa` 对**每一张真证书**都错 —— 前者一律回 `-87`，后者更糟，静默回 `null`（调用方只看到「这证书没有 RSA 公钥」，症状出在验签上，怀疑方向就此歪掉）。`--check` 干净、类型干净、总字段数也对，因为没有任何一条断言伸手进取值路径。抓住它们的是「三条**独立重新实现**的走法」（拿 `hub_asn1_child/sibling` 自己走一遍扩展表与 GeneralName，而不是复用 `hub_x509` 内部的走法）加公钥的 `nbits/nlen`。推论：**视图里存的每个 `*_off/*_len` 都必须被至少一条走法读出**，只钉 `parse` 的返回值与字段总数不算覆盖。

还有一条同级的判据形状教训：畸形样本的期望不能默认写成「`parse` 必须失败」。**拦住点在哪个函数**要跟着样本一起登记（`pki_gen.py` 的 `REJ_AT` → `PKI_<M>_AT`，门禁据此分发探针）—— `mbool01`（扩展里的 `BOOLEAN = 0x01`）按判据就该由 `find_ext` 拦、`parse` 放行，拿 parse 当唯一判据会把这条严格性误读成「没落实」。这与 §18.9 对 `crypto_asn1` 定的「整棵树必须被拒绝，而非 `read` 必须失败」是同一条口径。

第八例是**基准适配器自己坏掉**，而且坏在只会朝一个方向坏（`bug.md §18.11`，`hub_host.bs`）：`openssl x509 -checkhost` 的判决**不在退出码里**，配与不配都返回 rc=0，只在 stdout 写 `does match` / `does NOT match`。按 `asn1parse` 的经验拿 rc 表态，五张证书 × 96 格就全被判成「匹配」—— 这是所有基准失效模式里最贵的一种：**错的不是实现而是取答案的那段代码**，于是实现与考卷一起绿，且绿得比真话更整齐。把它照出来的是上一轮装的绊线（反查「登记了覆盖却与基准一致」的假登记），它开火的症状像是一条安全主张失效了，真相是 oracle 恒真。两条纪律由此而定：**① 只认基准工具明写的判决文本，认不出就中止生成**（措辞变了会卡住，不会静默翻成一边倒）；**② 对第三方工具行为的任何推测都要实测**，本轮实测掉四条猜测（`-checkhost` 不查 `iPAddress`、会回落 CN、接受前缀通配、两侧都不剥根点）。

同轮立的一条判据：门禁的每一格都要问「哪一种错法会让它变红」。**两边都回 0 的格子没有区分力**，所以要配**可判别对** —— `n253` 匹配 / `n253+"x"` 不匹配（截断实现会在 254 那条上判成匹配）、`b*63` / `b*64`（单标签上限）、`10.0.0.1` / `010.0.0.1`（八进制读法）；并硬性要求每行判决位串里**有若干格为 1 且来源各不相同**，否则「把所有名字一律判不匹配」这条最省事的错法能整列过关。绊线的计数（差异格数、无基准单元行数）一律写**字面量**，不跟随生成值 —— 让被约束的一方自己报数就是没约束。

同一轮的突变表里有一条**红了两个、绿了一个**，绿的那条比红的更值得记：把「证书侧的 `*` 只能独占最左标签」这条限制整个放开，96 格**全绿**。原因是两条主张并不对称 —— 通配分支只在名字以 `*.` 打头时才进，其余一律逐字面比，所以非最左位置的 `*` 只能匹配到「host 里也真写着 `*`」的名字，而那种 host 已被另一半挡掉。这条形状规则因此是**结构上被吸收的纵深防御**，不是可判别行为。正确的处理不是把那些单元行说成覆盖，而是**在判据、门禁注释与 `bug.md` 各写一遍它测不出差别、以及它哪天才测得出差别**（有人给匹配加后缀通配的那天）。推论：**每一格要能指出「哪一种错法会让它红」，指不出来的格子必须自己声明它是纵深防御**，否则下一轮读考卷的人会把「全绿」当成「已钉住」。

`hub_trust.bs` 那一轮（`bug.md §18.12`）补一条与上面同级、但方向相反的纪律：**考卷自身的物理属性（长度、编码、能不能被读进来）也是被测面，出题侧要有守卫，不能靠答题侧的红字来告诉你**。引导编译器读字符串字面量到 `MAX_STRING_LEN` 就**静默截断**（不报错不警告），一条 4504 字符的十六进制样本于是变成一条 4095 字符的样本，症状却落在三个模块上：hex 解出奇数长度 → 少一字节 → 「扫不到第二个块」→ 写文件那一路又因为 `hub_writefile` 对空串回 `true` 而留下一个 0 字节的临时文件。落法是 `pki_gen.py:guard_literals`：**写出之前**扫一遍每条 `: Ptr = "…"`，越界就拒绝出题。同一轮还撤掉一条**已经想好但没写**的断言（`dlen == TRUST_DER_MAX` 配一张短缓冲会让 `hub_x509_parse` 越界读，而且以「返回 0」的样子通过）—— 它不是弱测试，是假测试，红不红取决于堆的运气；登记为缺口比留一行绿字好。**样本被迫改形的时候，要把「少了哪一半、那一半现在由谁钉」写进说明**（`pemdup` 从三块变两块，非相邻那一半挪到 `hs.dupmid`），否则下一个人只看到覆盖变弱了。

认证链路：`hub_chain.bs` 那一轮（`bug.md §三十六`）把这条纪律推到它必须成立的地方：**「每一张真证书都失败」的缺陷，可以在三个模块各自都有绿门禁的情况下活着**。本轮抓到的两条都在「定长进出」与「区间口径」的缝上：① DER INTEGER 把 1024 位模数符号补成 129 字节，而 PKCS#1 的 `k` 要的是量值长度 —— `crypto_rsa` 的向量从原始大数字节起步造钥匙，于是永远看不见这半字节；② `X509.tbs_off/tbs_len` 按「视图里存的全是值域」的一致性定成值域，而被签的区间**含 TBSCertificate 自己的 TL 头** —— 模幂、填充、摘要三处单独取证全对，错的是「拿去 hash 哪一段」。推论写成了两条判据（`hub_rsa` 判据 7、`hub_x509` 判据 12）和一个只能这样判的门禁形态：**P2e 的最后一档必须是「造一张真链、判一次通过」**（`tests/cases/crypto_chain.bs` 的 18 个场景里，通过的那 6 行才是这一档的全部内容；全失败的门禁与没有门禁等价）。同时，**口径改了就必须自报**：本轮 `tbs=` 的定义变了，`tests/expected/crypto_x509.out` 属于**故意重基线**（差异只有 `tbs=` 那一格），不是把红字擦掉。

另一条由此轮确定的基准口径：**基准工具「收得下这段文本」不等于它认了我们断言的那件事**。`openssl x509 -inform PEM` 只读文件里**第一张**证书，所以任何多块样本上它的 rc 都与本层的断言无关。这类样本走 `pki_gen.py` 的 `PEM_NA_FIRST` 登记（基准不适用），并由 `check_pem_spec` 反查它**真是**多块、期望码非 0、且不与「本层比基准严」的登记同时出现 —— 豁免位必须自己带反查，否则它会变成藏差异的后门。

认证链路：`tls_session_new → tls_session_connect → tls_send/tls_recv → tls_session_close`，证书与密钥挂接在会话对象上，全部走 Hub 生命周期管理。

### 密码学专项（2026-09-22 立项）钉死的最小子集

TLS **1.2** + `TLS_RSA_WITH_AES_256_GCM_SHA384`（0x009D，实测公网端点接受）+ `P_SHA384` PRF + ALPN `http/1.1` + 服务端 X.509 链验证（信任库 `/etc/ssl/certs`）。**明确不做**：TLS 1.3、会话恢复、客户端证书、重协商（遇即失败）、ECDHE/ECDSA、压缩。

新增原语落位与纪律：摘要与 AEAD 侧（SHA-256/384、HMAC、PRF、AES-256、GHASH/GCM）**已按此落位** —— 用 `HubSha2Ctx` / `HubHmacCtx` / `HubAesCtx` / `HubGcmCtx` 这类**定长上下文视图**，不往 `HubHashResult.alg` 里塞 id 冒充 4 字节摘要，且全程显式上下文、不留全局游标（GCM 的计数器也不带游标：第几组密钥流由已喂字节数现推，见 `hub_gcm.bs` 判断 3、4）。仍未做的：ASN.1/X.509 解析与链验证（`hub_rsa_verify` 已是它缺的那块拼图）、记录层与告警、CSPRNG（`tls_handshake.bs` 现在是 LCG；`hub_rsa_encrypt` 的 PS 也等它 —— 本层不自带 RNG，丢弃 0x00 重采的非零字节循环归调用方写）。类型 id 续 `core.bs` 的 8xx 段并补 `hub_is_*` 与名字表。剩余每一原语仍走**向量门禁先行**（官方向量、先红后绿），再与本机 `openssl s_server -tls1_2` 对拍，最后才公网冒烟。记录层真起来时 `hub_smtp.bs` 必须同批改接线（它现在拿 `hub_tls_send/recv` 当明文用），`net_pipe` 里 `"tls"` 还**不是一个已注册协议行**。

## 编解码子域 (codec/)

**裁决**：编解码落 L4 领域层，不落 L6（依赖铁律 / 渲染≡编码逐字节恒等契约 / L5 薄门面三条理由，见 `hub.md` 6.1）。
Codec 只管载荷，不管帧——帧归协议与管道层，二者正交。

| 分支 | 模块 | 契约 |
|---|---|---|
| `document/` | `json` `csv` `ini` `toml` `yaml` `xml` `html` `markdown` `table_md`（9 支） | **IR 原生**：`decode(文本) → HubIrModel` 信封（`header.type = HUB_IR_MODEL(24)`）；`encode` 两连自检（信封 tag + 根 kind），形状不符输出**空切片**（退化不崩溃）。分派只经 L5 `DocFormatOps` 表 |
| `data/` | `bson` `cbor` `msgpack` `protobuf` `proto_schema` `avro` `parquet`（7 支） | 与 `document/` 同一信封契约：根 = MAP、二进制载荷 = RAW；门禁 `data_ir_roundtrip` |。**读侧三道边界**（bug.md §76）：`b_cstring` 键名上限 `B_KEY_MAX = 255`（原来分到一只 **128 字节**固定缓冲而���标一路加，127 字节以上的键名就是一次**不崩的堆溢出写** —— 实测 200 字节的键解出 **129** 字长，129 = 128+1 本身就是证据；超长**判死不截断**，截断出来的键名是**另一个键**）、`b_raw` 的边界判按「**还剩多少**」而不是「走过多少」（`B_POS + n` 真的绕：`B_POS=11`/`n=0x7FFFFFFF` → -2147483638）。门禁 `bson_neg` 七案 + `tests/mutate_bson_neg.py`。**注意**：同形的 `B_POS + total - 5` 那一处**绕不回来**（那个 `-5` 把它压在 I32 范围内，实测 2147483646），两者形状相同而病不同。**2026-10-09 补一支**：`proto_schema`（最小 `.proto3` 子集编译器 —— syntax/package/message/enum、singular/repeated、标量全集 + 命名引用，产出动态描述符；`protobuf_decode_with(schema,msg,data,n)` 按描述符解码：键=字段名、子消息递归、repeated 并 SEQ、proto3 packed 展平、未识别字段退化号键、坏 schema 明拒；**未把 wire 层 `protobuf_decode(Ptr,I32)` 改签名** —— `codec_registry` 的 decode_fn 固定为 (Ptr,I32)，描述符进不去，故新增带 schema 入口、旧入口原样保留；门禁 `proto_schema` 94 格 + Google protobuf 描述符池独立产出夹具，bug.md §121） |
| `data/` | `table_csv` | CSV ↔ `HubTable` 表格载体直转（不经 IR 信封，走 `codec_registry`） |
| `data/` | `base64` | **裁决豁免**：它是字节转换工具（transport transform，ssh / ws / smtp 直调），不是「格式 ↔ Hub」编解码器，故不落信封契约。**四条判据**（bug.md §74）：长度必须是 4 的倍数（同时是那一道**读越界**的关）、`b64_val` 对字母表外回 **-1**（从前回 0 = 'A'，于是 `'-'`/`' '`/`0x80` 全都「解成功」而内容是错的）、填充按 RFC 4648 §3.2 收全（只在末组、只在第 3/4 格、`c2=='='` 时 `c3` 也必须是）、**失败交回 `data == 0` 而空输入交回 `data != 0`**（两个态分家 —— `hub_ssh_read_file` 早就在判 `dec.data == 0`，而那句话从前**永不成立**）。可达路径是 `hub_ssh_read_file` 收远端 stdout。门禁 `b64_neg` 十一案 + `tests/mutate_b64_neg.py`（含**两条可证的「没有独立靶」**）|
| `image/` | `png` `bmp` `pnm` `gif` `ico` `tiff` `jpeg`（7 支） | **裁决豁免**：媒体域编解码，像素不进树（载荷不是树的载体）。**尺寸上限 `PNG_RAW_MAX` = 64 MiB（`png_raw_cap`）**：`w`/`h` 都来自 IHDR，而 `h*(w*ch+1)` 在 I32 里会绕回（`w=2^30,h=4,ch=1` → `2^32+4` → I32 里只剩 4），于是缓冲只分到 4 字节而 unfilter 按 `2^30` 宽的行写出去 —— **72 字节的输入就是一次越界写**。修法三件：乘法在 I64、分配前比上限、calloc 返回值要判；尺寸的合法性与容量收在同一格（`w=0` 算出的 `h` 是个看着正常的正数）。门禁 `png_dims` 十四案两族 + `tests/mutate_png_dims.py`（详见 bug.md §72）。**2026-10-09 补四支**：`bmp`（BI_RGB 1/4/8/16/24/32bpp；32bpp 第 4 字节当 alpha；调色板 `clrUsed` 优先；PAL 编码明拒）、`pnm`（P1–P6 全六档；maxval≠255 四舍五入缩放）、`gif`（GIF87a/89a **第一帧**：LZW 变长码 + 全局/局部调色板 + 透明色 + 交织；**本仓第一个 LZW**；编码未收）、`ico`（ICONDIR + 内嵌 PNG 或 DIB + AND 掩码展开成 RGBA；**本仓第一个容器**；编码未收）。四支各暴露 `<fmt>_codec()`/`<fmt>_decode`/`<fmt>_encode`，门禁 `bmp`/`pnm`/`gif`/`ico` 各 146/121/94/69 格（bug.md §120）。**2026-10-10 补第五支**：`tiff`（Classic IFD：II/MM 双字节序、magic 42、**条状**存储；位深 1/8；压缩 无/LZW/PackBits/Deflate；Photometric 0/1/2/3 含调色板 ColorMap（**平面前后**、取**高 8 位**）；Predictor 2 水平差分；多 strip。**本仓第一个 MSB 先出的 LZW**，且**码宽比 GIF 早一码涨**：GIF 是 `next==(1<<w)` 才涨，TIFF 是 `next==(1<<w)-1` 就涨，照搬 GIF 会让码宽变化点之后全错位 —— 小图表长不够 512 照不出来，只有 64×48 噪声大图夹具能暴露。BigTIFF / 分块 / planar / 16 位 / CCITT 全明拒；编码未收。门禁 `tiff` 90 格（bug.md §122）。**2026-10-11 补第六支**：`jpeg`（基线 SOF0 的交错与非交错扫描 + 渐进 SOF2 的 DC 首次/精化、AC 首次/精化、逐次逼近 Al=2→1→0；采样因子 **h,v ∈ 1..4 全收**（2026-10-16，bug.md §216；4:4:4 / 4:4:0 / 4:2:2 / 4:2:0 / 4:1:1，外加 h=3、v=3/4），**上采样按 (fh,fv) 对**判（实测，bug.md §213/§216）：(2,1)/(1,2)/(2,2) 用 libjpeg 的 fancy 三角、**其余整组分**走 `int_upsample`（复制，3× 与 4× 同族），放大倍数 = `hmax/h`、`vmax/v` —— 倍数挂在**色度**上，挂在 Y 上是 1，取错就是「一格没放大」，与 libjpeg 差出整条色带；**混合档必须整组一起判**（(2,3) 的 h 维也不做三角）；**样本精度 8/12**（2026-10-16 收 8/12 灰度，2026-10-17 修载体，bug.md §218/§224）：SOF precision 字段全收，8-bit 输出 depth=8、**12-bit 灰度输出 depth=16**（u16，低 12 位有效）；★**彩色 12-bit 已收（2026-10-17，bug.md §225）**：SOF1 三分量 YCbCr，输出 depth=16 的 u16 RGB。常量**照抄**不推导 —— `jdcolor.c` 的 `build_crange_tables` 里 `FIX(1.40200)` 等与 `BITS_IN_JSAMPLE` **无关**，8/12-bit 共用同一段代码，随精度变的只有 **CENTERJSAMPLE 128→2048** 与 **MAXJSAMPLE 255→4095**；改前三行把 128/255 写死，12-bit 拿 8-bit 中心减 2048 量级色度 ⇒ 误差**整档**（注入实测 max|Δ|≈3400）。顺带修掉**重复定义**：「中心/上限」此前 IDCT（内联）与色度转换（硬编码）各写一遍，本次漏改的正是色度那三行；已提成 `j_center`/`j_maxs`/`j_clN` 只读一处定义。夹具 `c12_444/422/420/chroma/sat`，金标 = **djpeg 转回 RGB** 的 u16 平面（非 YCbCr、非原图）；图案刻意非灰度：`c12_chroma` 亮度恒定只摆色度（专钉 2048 中心）、`c12_420/422` 考上采样、`c12_sat` 逼色度 DC 差分。实测 BS-vs-IJG max|Δ| 3/3/4/3/3，容差 `TOL_IJG12=8`；注入「只改色度三行」红集**精确**为 5 张 `c12_*` 各两格、**灰度六张全绿**；**4 分量 12-bit 仍明拒且写了理由**（CMYK/YCCK 路径有三处以 255 为基数的算法，升 12-bit 属另一处改写）；**12-bit 渐进 SOF2 已验、零实现改动**（2026-10-17，bug.md §226）：载体一直通（`jcmarker.c:538` 对 progressive 一律发 M_SOF2），§218 那句「渐进 SOF2 的 12-bit 未单独验」是**判据缺口不是实现缺口**。夹具 `g12p_gray/noise/wide`+`c12p_444/420`，实测 max|Δ| 1/2/2/3/4。★**查出一处结构性退化的夹具形状**：quality 95 时 libjpeg DC 量化步长=2、块 DC=4m ⇒ **低两位恒为 0** ⇒ **DC 精化那一位永远是 0**，该形状永远验不到 DC 精化（注入零红）；改 `PROG_QUALITY=75` 后立刻红。与 §206 的 EOBn 退化形状同一族。**证不了的那一格**：DC 精化**整整丢一位**只差 1 样本级、埋在 1~4 的噪声底里；8-bit 靠往返不变量（base-vs-prog 必须 max|Δ|=0）抓住，而 12-bit 拿不到它，因为**编码侧不产 12-bit**；注入「补到错位置」可证路径**确实被执行**。TO_UNITS 1031→**1076**。**★§227 补一条钉不住的拒档**：§225 的 `prec==12 && nfc==4` 明拒**没有夹具钉**。第一版拿 12-bit 三分量档把 Nf 由 3 改成 4，实测**钉不住** —— 删掉守卫后门禁输出**逐字节相同**（那份文件本身就不合法，本来就会因别的原因被拒）；正是「拒档要改在真字段上、且改完必须仍然合法」的又一例（§213/§137/§206 同族）。正确做法：拿**本来就合法的 8-bit 四分量**档 `cmyk_444.jpg` 把 **P 由 8 改成 12** —— 守卫在则拒、守卫删则**合法地**走进 CMYK 路径（解出错图但非空）⇒ 判据变 1；注入红集**精确一行** `rej_cmyk12.jpg.reject`。TO_UNITS 1076→**1077**。★**§224 修正一处规格层面的实质错误 —— 12-bit 不能用 SOF0**：T.81 里 12-bit 属**扩展顺序**（SOF1），SOF0 只定义 8-bit；IJG 亦强制（`jcmarker.c:517`：`data_precision != 8` ⇒ 非基线 ⇒ 发 SOF1，`-baseline` 压不住）。故先前 §218 那张 `g12_16x12.jpg`（**SOF0+P=12**）是非规格形状（libjpeg 能解但**永远不会编**），而 BS 侧当时又把 `J_SOF1` 与算术/无损/分层一并 rc=-1 明拒 ⇒ **真 12-bit 文件一律解不出**。**现 SOF1 转放行**（与 SOF0/SOF2 走同一条管道：帧结构相同，差别只有「允许 P=12」与「允许 16-bit 量化表项」）；★**独立裁判打通**：§218/§223 都写着「libjpeg 是 8-bit 编译故无独立裁判」——**那句前提是错的**，`apt-get source libjpeg-turbo` + **`-DWITH_12BIT=1`** 即可编出真 IJG 的 12-bit cjpeg/djpeg（发行版二进制是 8-bit 编译，`djpeg` 报 `Unsupported JPEG data precision 12` 才是被误读成「不支持」）；夹具链 `tests/tools/jpeg12_ref.py`：**IJG 编** → BS 解 → **IJG 解**金标（**金标不是原图**，原图不是金标、IJG 解码输出才是），6 张 `g12_grad/check/zigzag/ramp/noise/wide`，实测 BS-vs-IJG max|Δ| 最坏 **2**（`ramp` 恰 0，块内 AC 全零只走 DC 整数路径），容差 `TOL_IJG12=4`；另有 8-bit SOF1 正例 `sof1_8bit`（原 `rej_sof1` 那份字节**转正** —— 实测 djpeg 解出与 `rgb_444` 逐字节相同，继续钉成拒档等于把缺陷固化成规格）；反向注入两笔精确：撤 SOF1 放行 ⇒ 红集**恰** 6×`g12_*.decode` + `sof1_8bit.decode` + units 守线（SOF0 那条 `g12_16x12` 仍绿 ⇒ 两条路径各自承重）；篡改 `g12_noise.ref` **一个 u16** ⇒ 恰好 `maxdiff`+`over` 两格红；
；1 / 3 / **4 分量（CMYK / YCCK，按 APP14 的 transform 分流：0=CMYK、2=YCCK；报告的 CMYK = 255−存储值，YCCK 的 C/M/Y = 夹到 [0,255] 的 R'G'B'，再按 Pillow `convert('RGB')` 的 `(255-C)*(255-K)/255` 转 RGB）**；自定义量化表与哈夫曼表（**AC 表槽位是 `4+th`，class 分两段**）；DRI/RSTn；**13** 张明拒含 5 分量/采样因子 >4/量化表 ID 4/哈夫曼 class 4/分层/算术/截断/缺 EOI/**SOF1**（★SOF1 已于 2026-10-17 转放行，bug.md §224，故 14→13）/**每 MCU 块数 >10**（T.81 K.1，2026-10-16 bug.md §217：`rej_mcu` Y 3x3=11 块拒、压线正例 `samp42` 4x2=10 块放行 —— 因子逐个都在 1..4 里不代表组合合法）（**CMYK/YCCK 已于 2026-10-16 从拒档转放行**，bug.md §214）（★2026-10-16 修：此前三张拒档夹具的字节偏移**整体少 2**，实际改的是别的字段，等于没有门禁在测「采样因子越界」，bug.md §213）。**编码已收（2026-10-16，bug.md §212）**：`jpeg_encode` 基线（灰度 + 4:4:4/4:2:2/4:2:0/4:4:0/**4:1:1**，子采样由 `j_enc_ssm` 选）、`jpeg_encode_prog` 渐进（灰度 + **五档子采样全收**，2026-10-16 bug.md §217，由 `j_enc_pssm` 选；★此前记的「渐进仅 4:2:0」是**缺口**不是取舍，SOF2 采样字节曾硬编码 0x22）；**两者都可写重启标记 DRI/RSTn**（2026-10-16 bug.md §221，全局 `j_enc_dri` = 每多少个 **MCU** 一个，0=不发且与补口前逐字节相同；DRI 写在第一个 SOS 之前、每道扫描从 RST0 重数、末格重启抑制跟随 libjpeg、渐进的「重启单元」= 该扫描自己的 MCU 定义（交错 `h_max×v_max` 格、非交错**一块一格**，实测规则））；门禁 `jpeg` **1077 格**（TO_UNITS 绊线，2026-10-15 接上；§217 +119、§218 +80、§221 +217、§222 +150、§224 +61、§225 +45、§226 +45、**§227 +1**）（TO_UNITS 绊线，2026-10-15 接上；§217 +119、§218 +80、§221 +217、§222 +150、§224 +61、§225 +45、**§226 +45**），**金标是 Pillow 解回后入库的裸像素 `.ref`**（不是门禁现调 Pillow）；**编码侧另有一条外部裁判链**（2026-10-16，bug.md §217/§218）：`tests/probe/jpeg_enc_dump.bs` 把编码器五档 × {基线,渐进} × {16×16 整块, **20×20 半块**} 落盘 → `tests/tools/jpeg_enc_ref.py` 用 **libjpeg** 解回 `.ref` → 门禁 ⑥d/⑥e/⑥f 拿 **BS 的解码**与那份金标逐格比（**43 条**全被 libjpeg 认：16×16 十张 + 20×20 十张 + **20×20 带重启十张 `encr_*`** + **灰度 40×40 两张 `encg_*`**（单分量落笔路径首次被外部读，max|Δ| **1**）+ **EXIF 方向 11 张 `encx_*`**（八档 + 大端一张 + 渐进一张，金标 = Pillow 读**我们写的** APP1 后 `exif_transpose` 的裸像素；另有一张**无标签孪生** `encx_n`，referee 逐字节断言十一张带标签流的**存储序像素 == 孪生**），实测 max|Δ| **3~4**（`encx_*` 十一档同值 **3**），`TOL_SAMP=4`；`encr_*` 另由 referee 断言「流里真有标记」且与不带重启的孪生**逐字节同像素**）；★重启这一族**坏了也大概率还能解**，故判据有三件：结构（DRI 值/落点/**标记个数**）、恒等（同图 ri0-vs-riN 解码 max|Δ|=0）、两个方向（自己产的流交 libjpeg 读 8 张 + libjpeg 产的流自己读 8 张，含两张**手插扫描末尾 RST** 的 `rst_tail`/`rst_p420_mid`——libjpeg 从不发那种，没有它们「只认 RST0」这条坏法全绿）；反向注入 `tests/tools/inject_jpeg_restart.py` **9 条全承重**（bug.md §221）+ `inject_jpeg_exif.py` **9 条全承重**（bug.md §222：编码端 6 + 解码端 3 —— ★「大端字间序」那条 915 格里只红 **1 格**（`exifrt.be6.otag`），同档的孪生恒等那格**照绿**，这就是「自洽看不见元数据」的实测形状）——「BS 编 → BS 解 → 对源图」是**自洽**，编解码同错时永不为红（§209），换裁判当场炸出 §217 的交错扫描漏发虚拟块与 §218 的渐进 AC 精化 ZRL 校正位窗口，**两条都只在铺不满 MCU 的形状上触发**；★★改编码器后**必须重跑那两个工具**，门禁吃的是入库字节；像素判据是「越界格数 = 0 且 max|Δ| ≤ 档位上限」而**非逐字节相等**（IDCT Q12 定点 vs libjpeg islow 的舍入差，实测 1/3/5/3 四档、**4:1:1 档 3**（§213） —— 渐进档 §206 修掉 AC 精化五处形状错后由 38 降到 3、与基线同档，bug.md §132.2/§206）；**编码往返**（本仓编码器 → 本仓解码器比原图）实测饱和常量色 1、渐变 5~8、**4:1:1 档 13**（容差 4/12/**16**；4:1:1 的 13 是**编码侧固有损失** —— 同一码流 Pillow 解也是 12，而 BS 解 vs Pillow 解同一码流 max=3，故容差单列 `TOL_RGB_411=16`；旧 `TOL_RGB=20` 是照「色度常量砍半」这个坏读数开的口子，§212）；另加两条硬判据：**不依赖外部裁判**的「基线⇄渐进逐格一致 max|Δ|=0」不变量（专钉熵编码错位）+ **哈夫曼符号表逐项合规**（项数 162 + 符号合法性 + 位置校验和 —— 往返像素比对对「表被抄坏」**不敏感**，缺的符号在平滑图里不出现）；**EXIF 读写两侧已收（2026-10-16，bug.md §215 / §222）**：★「已收」这个词以前只覆盖**读**的一半（§222 的方法学第 1 条）—— **读**：APP1 IFD0 的 Orientation（`0x0112`）1..8 解码后**自动转正**（Pillow `ImageOps.exif_transpose` 的八种几何；全局 `j_dec_autorot=0` 回存储序，即 `Image.open` 那份），另有 `jpeg_exif_orientation` / `jpeg_exif_thumbnail` 两只入口（缩略图 = IFD1 的 `0x0201/0x0202`，交由**主解码器本身**解）；TIFF **大小端都收**（小端那一支只有手拼档覆盖得到 —— Pillow 的 `Image.Exif` 写出来是**大端**，恰好把一个「32 位字节序拼法写死」的缺陷藏住，bug.md §215）；**写**（§222）：`j_enc_orient` ∈ 1..8 时基线与渐进编码器都在 APP0 之后写一张**最小 Exif**（IFD0 单条 Orientation `0x0112`、next-IFD=0 即不带缩略图，段长 34；字节序由 `j_enc_exif_be` 选 `II`/`MM`），**像素一个字节都不动**（Orientation 声明存储序，转正归读侧 —— 与相机同一分工），`j_enc_orient=0` 整段不写；★大端那支落盘第一版坏在 32 位的**字间序**（偏移 8 写成 0x00080000），而「BS 编 → BS 解 → 对原图」**全绿** —— 读侧把它兜成「无 EXIF、不转」，两侧各错一半正好抵消，只有外部 EXIF 解析器读出 `None`（§222 方法学第 2 条：**元数据的验收必须换一个解析器**，像素判据替它作不了证）；**未收**：采样因子 **h/v > 4**（**3 已于 2026-10-16 收**，bug.md §216 —— 此前把它当非法是拿「libjpeg 编码器会产哪些」当「标准允许哪些」）、分层/算术/无损/JPEG-LS、**彩色 12-bit**（灰度 12-bit 已于 §218 收，**载体 SOF1 已于 §224 修对**）、ICC；**12-bit 渐进 SOF2 未验**（真 12-bit 必须是 SOF1/SOF2，SOF2+P=12 那条路仍无夹具）、**编码侧不产 12-bit**（`jpeg_encode`/`jpeg_encode_prog` 仍按 depth=8 编码，12-bit 仅解码）；**编码侧**不产 4 分量（CMYK/YCCK 只有解码，§214）；EXIF 只写**方向那一张标签**，不写缩略图 / Make·Model / Exif 子目录，且开关是**全局**（`HubImage` 没有元数据槽、`jpeg_codec()` 的签名带不进额外入参 —— 将来要多字段得先给元数据开一条真正的 API 面）（§222 记名）；**渐进 + 块数 > 4 已于 2026-10-15 收口**（bug.md §206：`prog32.jpg` 32×32/16 块 max|Δ|=3、`truth_ref_ac.jpg` 16 块 AC 精化 max|Δ|=1，门禁已覆盖），另有 21 条反向注入里 8 条在当前夹具集上证明不了（§132.4 逐条说明） |
| `audio/` | —— | **空目录**（占位）：尚无任何实现，在册格式清单里不算一支 |
| `codec_registry.bs` | `Codec` 视图 + `codec_create()` 登记 / `codec_find()` 查找 | **休眠的发现层**，当前零调用者；供 agent 侧探测编解码能力，文档管线运行时分派**不经过**它 |

`bson` 的读侧另有一组边界要单记（bug.md §76）：`b_cstring` 的键名上限 `B_KEY_MAX = 255`（原来分到一只 **128 字节**固定缓冲而下标一路加 —— 127 字节以上的键名就是一次**不崩的堆溢出写**；实测 200 字节的键解出 **129** 字长，129 = 128+1 本身就是证据），超长**判死不截断**（截断出来的键名是**另一个键**，查表会查到不相干的那一条）；`b_raw` 的边界判按「**还剩多少**」而不是「走过多少」（`B_POS + n` 真的绕：`B_POS=11`、`n=0x7FFFFFFF` → 和是 -2147483638）。**形状相同而病不同**：`b_parse_container` 那一处的 `B_POS + total - 5` **绕不回来**（那个 `-5` 把它压在 I32 范围内，实测 `4 + 2147483647 - 5 = 2147483646`）。门禁 `bson_neg` 七案 + `tests/mutate_bson_neg.py`。

根 kind 决定一支格式能跨族到达哪里：键值配置族 = `MAP`（json/yaml/toml/ini/xml 互通）、
文稿块族 = `DOC`（块语义看 `tag`，markdown/html 渲染与互转）、表格族 = `SEQ`-of-`MAP`
或 `MAP{columns,rows}`（csv/table_md 双向）。新增一支的三步落地见总纲 §11.1。

## 其他类别

| 目录 | 模块 | 说明 |
|---|---|---|
| `media/` | hub_color, hub_image, hub_render, hub_shape, hub_gpath, hub_gfx, hub_image_fx, hub_layer | 图像与绘图：颜色打包 → 像素载体 → 几何路径（1/256 定点）→ 扫描线栅格 → 图像滤波 → 图层合成。**尺寸上限 `HUB_IMAGE_MAX` = 64 MiB（`hub_image_pixel_bytes`，全库唯一出处）**：宽/高/通道/位深四个数都是入参，而它们的**积**的位宽比每个数都窄，于是「乘积绕回」在每个调用方那里长得都不一样（`2^31` → arena OOM **abort**；`2^32` → 零字节的「图」→ `png_encode` 越界写；`w=0` → 尺寸自相矛盾的图），而原先**没有一道在分配之前**。`create` 对「算不出来」与「没有像素」走**同一个出口**并交回规范化的 0×0（失败形状与成功形状同型，「用 width 判成败」是真的）；`hub_image_need_bytes` 不再自己乘；`png_encode` 在写第一个字节之前收掉空图与越限图（`HubImage` 是公开视图，调用方可以自己写 `width/height`，那一格**兜不住**）。门禁 `image_cap` 十二案 + `tests/mutate_image_cap.py`（详见 bug.md §73）|
| `document/` | hub_document, hub_kv | 文档与键值（KV 内嵌 L2 映射） |
| `font/` | hub_font, hub_font_bake, hub_font_draw, hub_truetype, hub_font_render, hub_text_wrap | 字体：字形登记（码点→记录，内嵌 L2 `hub_intmap`）+ 图集（内嵌图像结构）；`hub_font_bake` = 图集与记录的**唯一生产者**（把光栅出的覆盖度按架式排布搬进图集、并登记同一条度量 —— 量宽与画图从此同一只尺）；`hub_font_draw` = 图集覆盖度 → 目标像素的唯一落色处（读 `.r`、只经 `hub_font_mix` 混色、前进量取自同一条记录、缺字回 -251 不代绘豆腐块）；轮廓程序化给出，光栅化为超采样 + box 降采样的灰度覆盖度；`hub_text_wrap` = 断点求解（CJK 逐字断 / ASCII 按词断 / 行首行尾禁则 / 行尾空白悬挂），宽度只取整数 advance，输出行盒数组 |
| `database/` | hub_result_set | 查询结果集 |
| `compression/` | hub_zip | ZIP 归档 |
| `ai-ml/` | hub_tensor | 张量 |
| `system/` | hub_file, hub_datetime, hub_process, hub_thread, hub_random | 文件/时间/进程/线程/随机数 |
| `compiler/` | lexer / parser / sema / codegen（+ 四个 `*core.bs` 共享核心） | **自举编译器前端**：以 .bs 复刻 `bootcompiler/compiler.c` 各阶段，与 bscc 逐字节交叉。详见 [`compiler/README.md`](compiler/README.md) |
| `codec/` | 见上一节 | **编解码子域**：document / data / image / audio + 休眠发现层 `codec_registry.bs` |
| `gui/` | gui_widget, gui_frame, gui_surface, gui_text, gui_layout, gui_fontset, gui_theme（余见清单） | 界面控件的**领域能力**（控件 / 排版 / 主题 / 图标 / 后端）。`HUB_WIDGET = 1000` 起的 1001..1020 已在 `core.bs` 登记；已落地 `gui_widget.bs`（WIDGET_* 闭集 + `WidgetOps` 表 + 访问器）、`gui_frame.bs`（A2UI 帧 → 树 → Widget，外加帧里的 `l` → `gui_layout` 读的前序规格表）、`gui_surface.bs`（`GuiSurface` 1001：自有像素 + 本帧现场 + **前序**走树合成，未落地的 `draw` 只记 `skipped` 不中断，**不设脏标记**；已落地十一件自绘 `label`/`progress`/`button`/`pages`/`input_line`/`input_multi`/`list_rows`/`collapse`/`table_view`/`radio_group`/`check_group`：`pages` 是容器铺底（选页仍在这里之外，帧里没有那一格键），`list_rows` 是**容器不只铺底**（行分隔线的位置、长度、粗细与颜色四格全有产地；行高数组 / 滚动偏移 / 回收窗口没有产地，所以「可变高度」与「滚动」今天不画），`collapse` 是**容器画盒顶那一行标题**（可绘区收成 `s.line_px` 一行，父的字在上、子的墨在下；父不代子画一个字；展开位图没有产地，所以不画三角），`table_view` 是**第四件会画的容器、也是唯一一件二维的**（它多画的那件事是**列线**：位置取子盒 `box_x`、高取子盒自己的 `box_h`，两格都由布局写进控件；**只画列线、不画行线** —— 行线那条腿在 `list_rows`，表要行线就挂进一个 `list_rows`，两件各画一轴；列宽数组 / 滚动 / 表头没有产地，所以既不按子数等分也不贯通全表），`radio_group`/`check_group` 是**第五、第六件容器，也是第一次把「选项」接到产地**（接的是子链而不是新格键：选中态早有产地 = 帧里的 `v` → `Widget.value`，缺的只有选项文本，所以这一刀的产地侧改动就是容器表那两行；标记压在子盒左沿之外、右贴那条左边线，**序号跟文档序不跟可见序**，形状分岔只取 `kind` 不开布尔参数，位图只有 64 位 → 第 65 项出 -217 且判在铺脸之前），`input_line` 是**单行由绘制层兑现**（帧里没有那一格键）且不铺脸，`input_multi` 是**行数取 `s.rows` 与盒两把尺的小者**（样式赢不了盒，`rows==0` 出 -216 而不是漏成 -254））、`gui_text.bs`（`GuiTextLayout`：对齐 / 按框高裁行 / 省略号回退）、`gui_layout.bs`（`GuiLayout`：前序盒数组求解 + 后序绘制链）、`gui_fontset.bs`（`GuiFontSet` 1007：多字体回退链，同尺度收档 / 首中即止 / 占位不算覆盖 / `settle` 独占 -252）与 `gui_theme.bs`（`GuiTheme` 1002：主题文档装载 = 解全成才收 + 基线样式现铺 + 档位名与 `#RRGGBBAA` → 裸值的**唯一**解析点；装的是模型指针，不是第二份色值表）。形状权威在 `L6-app/gui/README.md`，其余模块按它的 §二 段位表与 §十二 模块清单建 |

## 网络公共层 (network/net_common.bs)

行协议模块的共享收发实现，新增协议模块应优先复用：

| 函数 | 能力 |
|---|---|
| `net_connect_tcp(host, port)` | TCP 连接建立（socket→解析→connect） |
| `net_close(sock)` | 连接关闭 |
| `net_send_all(sock, data, len)` | 完整发送循环（防短写） |
| `net_send_line(sock, cmd)` | 行发送（自动追加 CRLF） |
| `net_recv_line(sock, buf, cap)` | 行读取（自动剥离 CRLF、追加终止符） |
| `net_recv_all(sock, buf, len)` | 完整接收循环（读满或对端关闭，防短读） |

## 已知限制与后续方向

- `gui/` 已建起七支（`gui_widget` / `gui_frame` / `gui_surface` / `gui_text` / `gui_layout` / `gui_fontset` / `gui_theme`），排版的地基在下层：换行在 `font/hub_text_wrap.bs`，装进框（对齐/裁行/省略）在 `gui/gui_text.bs`，装进树（盒求解 + 绘制序）在 `gui/gui_layout.bs`，那张规格表的产地在 `gui/gui_frame.bs` §七（`gui_frame_specs`），一个码点归哪一档在 `gui/gui_fontset.bs`；「`s` 里那个 `text` 是什么颜色」只在 `gui/gui_theme.bs` 一处回答（`gui_theme_s_color`），出了它就只剩数；帧里那一格 `s` 已接到载体——`gui_frame.bs` 逐键问 `gui_theme` 那张 14 行词表（问不到 -227），在当前主题基线上覆盖出一份堆上 `GuiStyle`（没有当前主题就 -205，不拿全零当默认），归属记在 `Widget.reserved` 的 `WIDGET_STYLE_OWNED` 位上、由 `widget_free` 单点释放；把一棵算好盒的树画到一块像素上在 `gui/gui_surface.bs`（前序、未落地不中断），落色本身在 `font/hub_font_draw.bs`、图集与记录的生产者在 `font/hub_font_bake.bs`；图标、后端仍欠，把回退链接进换行与盒求解也还没动刀，形状与段位已定（`L6-app/gui/README.md`），都归本目录建。
- `codec/audio/` 是空占位目录；`codec_registry.bs` 零调用者（休眠发现层，勿当第二套分派路径启用）。
- `codec/data/` 与 `codec/document/` 下残留 15 个 `*.bs.bak-phaseIR` / `*.bs.bak-phase3` 迁移备份，不被 `*.bs` glob 扫到、也不进门禁，**属待清理工件**。
- MQTT/HTTP2/WebSocket 各自实现帧封包逻辑，可提取公共帧读写进一步收敛
- SSH 传输层引用的 AES-256-GCM 加解密原语尚未实现（既有幻影调用 8 处，见 `tests/scan.sh` 基线；密码学专项已按上节立项）
- SMTP 的 TLS 收发与明文收发双路径并存，可进一步统一为公共层带 TLS 参数的变体

## 验证方式

```bash
# 单文件检查
./bin/bscc L4-domain/network/hub_pop3.bs --check --quiet

# 全层扫描
cd /root/bshubit && bash tests/scan.sh "L4-domain"
```
