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
| HUB_POP3_CONN | 402 | POP3 连接 | 76 字节 |
| HUB_FTP_CONN | 403 | FTP 连接 | 84 字节 |
| HUB_SMTP_CONN | 404 | SMTP 连接 | 88 字节 |
| HUB_IMAP_CONN | 405 | IMAP 连接 | 84 字节 |
| HUB_SSE_EVENT | 406 | SSE 事件 | 64 字节 |
| HUB_SSE_CLIENT | 407 | SSE 客户端 | 72 字节 |
| HUB_MQTT_CONN | 408 | MQTT 连接 | 76 字节 |
| HUB_WS_CONN | 409 | WebSocket 服务端连接 | 72 字节 |
| HUB_WS_FRAME | 410 | WebSocket 服务端帧 | 56 字节 |
| HUB_H2_CONN | 411 | HTTP/2 连接 | 96 字节 |
| HUB_SSH_CRYPTO | 412 | SSH 密码学状态 | 96 字节 |
| HUB_HTTP | 413 | HTTP 消息 | — |
| HUB_URL | 414 | URL | 80 字节 |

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
| `hub_rsa.bs` | RSA **公钥侧**：`m = x^e mod n`、EME-PKCS1-v1_5 加密（type 02）、EMSA-PKCS1-v1_5 验签（SHA-256/SHA-384 的 DigestInfo 定长表） | ✅ 真实现；2048 位真钥匙上 openssl / pycryptodome / cryptography 三口径同意的密文与签名各一组，外加「`encrypt` 输出 == 对同一 EM 直接做公钥运算」的构造恒等式与逐字节钉死的 EM（`tests/cases/crypto_rsa.bs`）。**没有私钥、没有 CRT、没有解密**；填充随机数由调用方给，PS 里出现 0x00 回 `-81` 而**不替换**；`sig >= n` 与「验不过」合并成同一个 `-85`（失败种类不外泄），`-81/-86` 只留给调用方自己递错东西；比较一律累加异或不提前退出；不做 OAEP/PSS |
| `hub_tls_session.bs` | TLS 会话对象（统一头部，803） | ✅ 结构已融合；无转录/随机数/密钥块/序列号字段 |
| `tls_session_ops.bs` | 会话状态管理与收发（替代裸指针访问器） | ✅ 导入路径全规范化；`recv` 把「对端关闭」与「出错」混为同一返回值 |
| `tls_handshake.bs` | TLS 握手（消息编解码） | 纯算法辅助；随机数为 LCG、Finished 为抄字节，**握手本身不可用于真 TLS** |
| `tls_consts.bs` | TLS 常量表 | 纯常量 |
| `hub_cert.bs` | X.509 证书（统一头部，802，DER 拷入切片） | 结构已融合；CN 提取为裸扫字节、主机名校验只看 CN |
| `hub_hash.bs` | 哈希（FNV/CRC）与密钥（统一头部，800/801） | ✅ 已融合；`digest` 为 U32，装不下 384 位摘要，定长摘要一律走 `hub_sha2` |
| `sha1.bs` | SHA-1 算法 | ✅ 真实现（只服务 WebSocket 握手与旧数据校验）；输出序列化曾漏掉末两字节，已由 `tests/cases/crypto_sha1.bs` 钉住 |

向量门禁的纪律：**期望值一律取自第三方工具（openssl / python `hmac` / `int` / pycryptodome / cryptography），不凭记忆手写**；两处独立实现（如 pycryptodome 与走 OpenSSL 后端的 cryptography）对不上时谁都不能当基准，只能再找第三个口径。门禁同时打印实算十六进制 —— 常量钉住「实现改了没察觉」，实算值摆出「哪一字节先错」。凭记忆写错的那一类已经踩实过三次（SHA-1 的 RFC 6455 握手样例记成了另一串、AES 轮密钥记错两个字，都是靠门禁红字才发现）。第四次要感谢门禁没红：**GCM 慢通道的一条标签「看着对不上」，实际是我复核时把 16 字节明文写成了 32 字节** —— 差点把正确的期望值改错。所以复核向量用的脚本也要打印明文长度，且必须与门禁里那一行的 `plen` 一字不差。第五、六例在大数层：`e.big` 的期望值是凭记忆编的（登记前换成 python 实算）、`V_DR3` 抄错一位（这一次门禁先红，python 复核证明该改的是常量）—— **门禁红字与复核脚本必须至少有一方打印完整输入与输出**，否则「是实现错还是期望错」根本判不了。新增的 `.bs` 门禁必须**在 bscc 与 bshost 两侧同时 `--check` 干净、`--run` 输出逐字节一致**才登记期望文件（`"\x00"` 那类只被一侧接受的写法已经踩过一次）。

第七例不在「记错常量」这一类里，而是**基准本身口径太宽**：`hub_asn1.bs` 的十六个畸形 DER 负例里，有六条本机 `openssl asn1parse -inform DER` 与 `openssl x509 -inform DER` 都返回 rc=0 —— 不定长 `3080…`、非最小编码 `308103`、长度前导零 `3083000003`、尾部多余字节、`308100` 零长形的长度、裸 `0000`。它是 BER 解析器，「openssl 能读」从来不是「合法 DER」的证据。这类坑的害处在双侧不对称：验签侧宽容、签发侧严格，两种读法看到的字节区间可以不一样，签名-内容分离攻击就长在缝上。处理方式是把这六条**逐个显式登记为本层独立主张的严格性**，并在门禁里加一条 `st.selfclaim n=6 want=6` 的绊线 —— 日后谁想以「openssl 也接受」为理由放宽判据，这条会先红。同理，凡第三方工具与判据的严格程度不一致，期望值就只能取自它「比自己更严」的那一侧。

三条与「拿别人口径当基准」同等级的坑，登记在此避免再撞：**① 除数为运行时表达式的 U64 `/` 与 `%` 在两侧都被编成有符号除法**（除零守卫把操作数降级成 `long long`），只有被除数 ≥ 2^63 才露馅，字面量除数则走正确的无符号通路 —— 详见 `bug.md §18.1`，本层大数用 `bn_divrem64` 规避，提单落实前**任何半个双字的算法都别直接写 `/`**。**② 钉死向量盖不住「只在一部分输入上错」的缺陷**：右移进位取错半边时，`bits == 0` 那一条除数恰好免疫，五条除法向量全绿而模幂仍错；补的是**恒等式扫描**（`q*d + r == a ∧ r < d`，240 组确定性伪随机）。扫描只需要口径自洽、不需要第三方基准，因此不违反上述纪律，且应当成为**每一个有除/移位/进位的模块的默认门禁形态**。**③ 自己验自己的恒等式，钉不住「两边同错」的构造**：RSA 的 EM 少写最前面那个 `0x00`，密文长度照常、`pow(c,d,n)` 往返照样"成功"（往返两端用的是同一条错 EM），抓它的是 cryptography 与 pycryptodome 同时拒绝解密。所以 `crypto_rsa.bs` 里**构造恒等式（`encrypt` == 对同一 EM 直接公钥运算）与第三方实算密文、逐字节钉死的 EM 三条并存**，少一条就留下一整块盲区。另记一条语言事实：`loop:` 只认 `break`，`loop: when i < n: …` 条件转假后并不退出而是原地转圈（详见 `bug.md §18.7`）。

认证链路：`tls_session_new → tls_session_connect → tls_send/tls_recv → tls_session_close`，证书与密钥挂接在会话对象上，全部走 Hub 生命周期管理。

### 密码学专项（2026-09-22 立项）钉死的最小子集

TLS **1.2** + `TLS_RSA_WITH_AES_256_GCM_SHA384`（0x009D，实测公网端点接受）+ `P_SHA384` PRF + ALPN `http/1.1` + 服务端 X.509 链验证（信任库 `/etc/ssl/certs`）。**明确不做**：TLS 1.3、会话恢复、客户端证书、重协商（遇即失败）、ECDHE/ECDSA、压缩。

新增原语落位与纪律：摘要与 AEAD 侧（SHA-256/384、HMAC、PRF、AES-256、GHASH/GCM）**已按此落位** —— 用 `HubSha2Ctx` / `HubHmacCtx` / `HubAesCtx` / `HubGcmCtx` 这类**定长上下文视图**，不往 `HubHashResult.alg` 里塞 id 冒充 4 字节摘要，且全程显式上下文、不留全局游标（GCM 的计数器也不带游标：第几组密钥流由已喂字节数现推，见 `hub_gcm.bs` 判断 3、4）。仍未做的：ASN.1/X.509 解析与链验证（`hub_rsa_verify` 已是它缺的那块拼图）、记录层与告警、CSPRNG（`tls_handshake.bs` 现在是 LCG；`hub_rsa_encrypt` 的 PS 也等它 —— 本层不自带 RNG，丢弃 0x00 重采的非零字节循环归调用方写）。类型 id 续 `core.bs` 的 8xx 段并补 `hub_is_*` 与名字表。剩余每一原语仍走**向量门禁先行**（官方向量、先红后绿），再与本机 `openssl s_server -tls1_2` 对拍，最后才公网冒烟。记录层真起来时 `hub_smtp.bs` 必须同批改接线（它现在拿 `hub_tls_send/recv` 当明文用），`net_pipe` 里 `"tls"` 还**不是一个已注册协议行**。

## 其他类别

| 目录 | 模块 | 说明 |
|---|---|---|
| `media/` | hub_color, hub_image, hub_render, hub_shape, hub_gpath, hub_gfx, hub_image_fx, hub_layer | 图像与绘图：颜色打包 → 像素载体 → 几何路径（1/256 定点）→ 扫描线栅格 → 图像滤波 → 图层合成 |
| `document/` | hub_document, hub_kv | 文档与键值（KV 内嵌 L2 映射） |
| `font/` | hub_font, hub_truetype, hub_font_render | 字体：字形登记（码点→记录，内嵌 L2 `hub_intmap`）+ 图集（内嵌图像结构）；轮廓程序化给出，光栅化为超采样 + box 降采样的灰度覆盖度 |
| `database/` | hub_result_set | 查询结果集 |
| `compression/` | hub_zip | ZIP 归档 |
| `ai-ml/` | hub_tensor | 张量 |
| `gui/` | hub_widget | 界面控件（子控件为指针切片） |
| `system/` | hub_file, hub_datetime, hub_process, hub_thread, hub_random | 文件/时间/进程/线程/随机数 |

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
