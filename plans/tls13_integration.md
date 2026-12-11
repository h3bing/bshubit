# TLS 1.3 接入主 HTTPS 通道 —— 实施计划（2026-12-11）

> 状态：**阶段 0、1 已落地（2026-12-11）**；阶段 2（并进 `hub_tls_con`）未做。
> 目标是把 `hub_tls_con` 的主通道从 TLS 1.2 + RSA 密钥交换升到 TLS 1.3。
> 判据：与 `openssl s_server -tls1_3` 端到端互通（真证书链 + 真 AEAD），而不是单元自证。

## 一、已有什么（逐个读过）

| 件 | 位置 | 覆盖 |
|---|---|---|
| ClientHello 构造 | `L4-domain/crypto/tls13_clienthello.bs` | SNI、supported_versions(0304)、key_share(x25519)、signature_algorithms；套件按 1301/1302/1303 顺序 |
| ServerHello 解析 | `tls13_serverhello.bs` | 校验 legacy_version、套件、supported_versions、key_share；交回服务端 x25519 公钥 |
| transcript + 密钥调度 | `tls13_handshake.bs` | SHA-256 流式 transcript、Extract/Derive-Secret 全链、hs/ap traffic、key/iv |
| Finished | `tls13_finished.bs` | verify_data 计算与恒时校验 |
| Certificate / CV 消息层 | `tls13_certverify.bs` | 证书链提取、CV 解析/TBS/验签（RSA-PSS-SHA256） |
| 记录层 | `tls13_record.bs` | AES-**256**-GCM 封装/解封（含 5B 头作 AAD） |
| 证书链 | `hub_chain.bs` + `hub_trust.bs` | 链验证、有效期、主机名、锚表 |
| 密钥交换 | `hub_ssh_crypto.bs` | `x25519_keypair`（64B：私钥‖公钥）、`x25519_scalarmult` |

## 二、三个硬前置（不是接线，先修才能互通）

1. **没有 AES-128。** `hub_aes.bs` 只有 AES-256（头注即写“AES-256 分块加密”）。
   而 ClientHello 首选 `TLS_AES_128_GCM_SHA256 (0x1301)`，`hub_tls13_traffic_keys`
   只派 16 字节 key，`hub_tls13_record_seal` 却按 32 字节 key 交给 `hub_gcm_new`
   ⇒ **一旦真按 0x1301 跑，就是一次 16 字节缓冲的越界读**。
   → **2026-12-11 已解决**：`hub_aes.bs` 的轮密钥编排参数化为 Nk/Nr，新增
   `hub_aes128_new/set_key`（FIPS 197 附录 B/C.1 + openssl 复核三向量）；
   `hub_gcm.bs` 新增 `hub_gcm_new128` / `hub_gcm_seal_bits` / `hub_gcm_open_bits`；
   `tls13_record.bs` 按 `key_len` 选 AES 宽度。所以 **0x1301 这条路现在能走**。
2. ~~密钥调度写死 SHA-256。~~ **不再需要 SHA-384**：既然 AEAD 宽度已补，阶段 1 就选
   `0x1301 (AES-128-GCM-SHA256)`，密钥调度与 transcript 的 SHA-256 形状原样可用。
   （另一条 `0x1302` 的路要重写 32B 布局，代价大，明确不做。）
3. **握手只到“结构判定”。** `tls13_handshake.bs` 头注明拒：EE/Cert/CV 字段级解析、
   X.509 链、签名数学、record 层加解密、HRR。这些零件在别处有，但没有接成一条客户端流。

## 三、阶段与验收

### 阶段 0（✅ 2026-12-11 完成）：AEAD 宽度
- `hub_aes` 参数化 Nk/Nr，新增 AES-128；`hub_gcm` 新增 128 位构造与便捷入口；
  `tls13_record` 按 key 长度选宽度。
- 判据：`crypto_aes` 新增三条 AES-128 KAT（FIPS 197 B/C.1 + 全零，openssl 复核）、
  `crypto_gcm` 新增一条 AES-128-GCM 向量（python cryptography 复核），旧向量全部不变。

### 阶段 1：独立 TLS 1.3 客户端（不接主通道）—— ✅ 2026-12-11 主体落地

- `L4-domain/network/hub_tls13_con.bs`：CH → SH → x25519 → 密钥调度 → 解服务端飞行 →
  链验证 → CV 验签 → 服务端 Finished → 客户端 Finished → 应用数据收发。
- 门禁 `tests/tls13_con_gate.sh`（第 41 道）：对 `openssl s_server -tls1_3` 正路握手 +
  应用数据，空信任锚 / 错主机名两负路必须回 -9。实测 PASS=3。
- 途中修掉 CH 构造器三处真错（此前金标是自洽的错字节）：key_share 向量长度 38→36、
  缺 supported_groups、supported_versions 的列表长度应是 1 字节（并连带版本偏移）、
  signature_algorithms 扩展长度 8→10。
- 仍未接进 `hub_tls_con`（阶段 2）；HRR（P-256）、ECDSA(P-256) 证书、以及**服务端请求
  客户端证书时回空 Certificate** 都已落地（门禁 9 臂）。真正的**客户端证书认证**仍未做
  —— 它需要 RSA 私钥运算与 PKCS#8 解析，是另一项工程。

### 阶段 1（原始计划）
- 新模块 `L4-domain/network/hub_tls13_con.bs`，内部状态用定长缓冲 + magic（照
  `tls13_handshake` 的 HS_CTX 先例，暂不新增公开类型码）。
- 流程：TCP → CH（**只报 0x1302 + 0x0804**）→ SH → x25519 → 密钥调度 →
  解服务端加密飞行 → 链验证 → CV 验签 → 服务端 Finished → 客户端 Finished →
  ap keys → 应用数据。
- 夹具：本地 `openssl s_server -tls1_3`，测试 CA 签发 RSA 证书；
  `hub_tls_trust_sys` 换成交测试 CA 的 trust。
- 判据：门禁 `tests/tls13_con_gate.sh`：握手成功、读回服务端一行、写一行被回显、
  坏场景（错 CA / 错主机名 / 篡改 Finished）必须拒。
- 负对照：把信任锚换成空表必须失败；把 CV 验签摘掉必须失败。

### 阶段 2：并进 `hub_tls_open_addr`（开关档已落地 2026-12-11）
- **已做**：`HubTlsCon` 增 `t13` 格；`BS_TLS13=1` 时 `hub_tls_adopt` 走 `hub_tls13_adopt`，
  send/read/close/suite/closed 按 `t13` 分派。门禁 `tls13_con_gate.sh` 同时验
  **直连 1.3** 与 **主通道 `hub_tls_open` + BS_TLS13=1** 两个入口（4/4）。
- **auto 回退已落地（2026-12-11）**：`BS_TLS13=auto` 时先试 1.3；**只有**服务端在
  ServerHello 阶段就不认 1.3（`hub_tls13_last_err() == T13C_ERR_SH`）才关闭重连走 1.2。
  证书链 / CV / Finished 失败一律不回退（否则真 1.3 失败会被洗成降级成功）。
  代价：回退多一次 TCP 连接；且 auto 档本质允许降级（1.2 仍验证书，丢的是前向保密）。
- **同连接协商已收（2026-12-11），默认已翻 auto**：
  `hub_hs_resume`（1.2 从已发 CH + 已读 SH 恢复）、`t13c_flight` / `hub_tls13_adopt_from`
  （1.3 同理）、`hub_tls_adopt_auto`（发双版本 CH → 精确读一条 SH → 按版本分派）。
  `BS_TLS13` 未设 = auto；`0` 仍可强制 1.2、`1` 强制 1.3。
  判据：整套 TLS 在 auto 下 **27/27**；全量回归 **307 PASS / 0 FAIL**。
  ★历史：两连接回退的 auto 曾被 `tls_net_con`（`-naccept 1`）打回，那正是改同连接的理由。
- **HRR 已收（2026-12-11）**：`hub_tls13_build_ch_ex`（任意 group / share 长度 / cookie
  回显），`supported_groups` 现列 x25519 + P-256（不列 P-256 服务端无法 HRR，只能放弃），
  `hub_tls13_parse_sh` 接受 P-256 的 65B share（大 share 落 `T13SH_PUB65`，旧 `T13SH_PUB`
  原样保留），驱动侧：HRR 识别 → 取 group/cookie → `MessageHash` 重置 transcript →
  P-256 keypair → CH2 → SH2 → P-256 ECDH。门禁第 8 臂用 `openssl s_server -groups P-256`。
  ★ECDSA(P-256) 已于 2026-12-11 补上（`hub_x509_pubkey_ec` + `hub_p256_ecdsa_verify` +
  CV 分派，门禁带 EC 证书服务端臂）。翻转默认前仍欠：客户端证书能力对齐、
  以及 auto 档「CV 阶段失败不回退」这一条对不支持算法的端点会是硬失败的设计决策。
- 判据（已过）：`bash tests/run.sh tls` 27/27（默认 1.2 无回归）；
  `tls13_con_gate.sh` 6 臂全过（含 auto 对 1.3 服务端与 1.2 服务端）。

### 阶段 3：收尾
- 更新 `README` 的能力边界与 `TLS 1.2 明确不做` 那一行；`T-NET-...` 相关账本条目收口。
- 删掉或降级只服务 1.2 的旧路径（放在阶段 2 的后半，不提前）。

## 四、风险（先写下来）

- **安全回归**：一条“能互联但不验链”的 1.3 路径比 1.2 更危险。阶段 1 的负对照必须先红。
- **金标面积**：SHA-384 参数化若动了默认路径的字节，全部 tls13 金标与注入基线一起变。
  阶段 0 的判据就是“默认路径一字不变”。
- **HRR**：服务端不认 x25519 时会发 HelloRetryRequest。一期明确：只报 x25519，
  遇到 HRR 就失败并给出可读原因（`tls13_hrr.bs` 已有识别层，接不接另定）。
- **套件顺序**：`tls13_clienthello.bs` 现在的 1301/1302/1303 顺序是既有金标的一部分，
  阶段 1 不改它（新模块自己拼 CH，或加参数），别为一期把旧金标全掀了。

## 五、第一步做什么

阶段 0 已完成。下一刀是阶段 1 的骨架：新模块里的 CH → SH → x25519 → 密钥调度 →
解密服务端飞行这一段，先与本地 `openssl s_server -tls1_3` 对上，再谈证书链与 CV。
