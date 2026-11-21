# 十五、TLS/加密移植探测（P2a：先摸清坑位，再动手）（2026-09-22 会话）

（只读归档副本；正本 bug.md）

### 15.1 目标端点实测（`openssl s_client`，只测握手，不发消息）

- **端点**：`https://api.deepseek.com/v1`（`/root/ByteStream/.env` 的 `BYTESTREAM_API_URL`；本轮只读**键名**与 URL，`BYTESTREAM_API_KEY` 的值不外泄、不进代码、不进日志）
- **TLS 1.2 默认即成**：`ECDHE-RSA-AES256-GCM-SHA384`；`-tls1_3` 亦通（`TLS_AES_256_GCM_SHA384`，"No ALPN negotiated"）
- **关键**：`-tls1_2 -cipher AES256-GCM-SHA384` **成功** → 即 `TLS_RSA_WITH_AES_256_GCM_SHA384`（0x009D，G1 里唯一实现的套件）被服务端接受 —— 计划里「先做 RSA-KX，不做 ECDHE」的顺序成立
- `-alpn http/1.1` → `ALPN protocol: http/1.1`（**能协商**，故请求必须带 ALPN；现有 `hub_hs_build_client_hello` 不带）
- 证书链深度 3：leaf `CN=api.deepseek.com` → `TrustAsia DV TLS RSA CA 2025` → `DigiCert Global Root G2`；`Verify return code: 0`；`Secure Renegotiation IS supported`（⇒ 重协商必须**在代码里拒**，不能指望服务端关）

### 15.2 现有 `L4-domain/crypto/` 的真实成分（逐文件核对结论）

**一句话**：这是一副**只有形状的骨架** —— 视图、偏移、注册位齐全，能算的只有 SHA-1（且输出截断）与 FNV/CRC32（非密码学）。**P2 不是「移植 G1 的实现」，是从零建原语 + 复用现成的外壳**。

- **实**：`sha1.bs:14 hub_sha1_hash` 主体（填充/扩展/80 轮）完整 —— 但 `:128-131` 序列化只写到第 17 字节就 `return`，**第 18–19 字节是未初始化内存**（现成的 SHA-1 向量门禁会当场抓住它）；`hub_hash.bs` 的 FNV-1a/CRC32/`hub_key_eq`；`tls_handshake.bs:51 hub_hs_build_client_hello` 的 SNI/named_groups/sig_algs 编码正确；`:157 hub_hs_parse_server_hello`（但只回 `(version<<16)|suite`，`server_random`/`session_id` 丢弃）；`tls_session_ops.bs:98 hub_tls_recv_full` 是真累加读（但 `:106 when rn<=0: break` 把**关连接与出错混为一谈**）；`hub_cert.bs:92 hub_cert_verify_hostname`（**只看 CN**，精确 + 通配后缀）
- **假**（看着能用、算出来无意义）：`tls_handshake.bs:36-37` 随机数是 LCG（`*1103515245+12345`），**client_random 可预测**；`:194 hub_hs_build_finished` 注释即写「固定 12 字节，简化实现」—— 把调用方字节抄一遍；`:178 hub_hs_build_cke` 只 memcpy（**没有 RSA**）；`:190 hub_hs_build_ccs` 只发 1 个载荷字节（**没有 5 字节记录头**）；`hub_cert.bs:56 hub_cert_extract_cn` 在 DER 里裸扫 `85,4,3` 取**最后一次**命中（会命中扩展/属性里的同串字节）；`hub_tls_session.bs:55 hub_tls_session_free` 往**按值拷贝的视图**里写 `s.fd=-1`（改了个副本）
- **幻影**：`hub_ssh_crypto.bs:53 x25519_scalarmult` 阶梯本身完整，但它调的 `fe_*` 全无定义（`util/cryptoext.bs` 不存在）；`hub_ssh_proto.bs` 调 `cryp_aes_set_key`/`rng_crypaesencblk`/`gcm_ghash`/`hash_sha256`/`cryp_random_bytes` 共 8 处（= `tests/scan.sh` 现存的 8 条错，`bug.md:514` 已记）—— 即 **SSH 那条链从来没能编过真密码学**
- **缺**（一样没有，都得新写）：SHA-256/SHA-384、HMAC-SHA256/384、TLS1.2 PRF（`P_SHA384`）+ master_secret + key_block 拆分、AES-256 核心与密钥扩展、GHASH/GCM、RSA PKCS#1 v1.5 加密、大整数与 modexp、ASN.1/DER 解码、X.509 解析（有效期/SPKI/issuer/扩展）+ 签名验证 + 信任库 + 链走、Certificate 消息解析、记录层封包/拆包（AEAD、序列号 nonce、5 字节头读）、alert/close_notify、ALPN 扩展、CSPRNG、服务端 Finished 校验与握手转录哈希
- **网管接缝**：`net_pipe.bs` 有 `NetPipe.handshake_fn@64` / `use_tls@72` 与 `NetProtocolOps` 注册表，但 **`"tls"` 根本不是一个已注册行**；`hub_smtp.bs:64,77` 已经拿 `hub_tls_send/hub_tls_recv` 当**明文**用 → 记录层一旦真起来，SMTP 必须同时改接线，否则它是最先炸的那个

### 15.3 复用的形状与要新增的位（不改已有偏移）

- 直接复用：`HubHeader`（`L1-base/hub_header.bs:28`，32B）、`HubSlice`（`L2-structure/hub_slice.bs:21`，56B）、`HubKey`（`hub_hash.bs:41`，120B，`bits@32 + material HubSlice@64` —— 天生就是 AES 轮密钥的载体）、`HubTlsSession`（`hub_tls_session.bs:27`，72B）、`HubCert`（`hub_cert.bs:19`，120B）
- 必须新增：`HubHashResult.digest` 是 **U32**，装不下 384 位 ⇒ SHA-2/HMAC/PRF 用**新视图**（定长摘要缓冲），不往 `alg` 里塞新 id 冒充 4 字节摘要
- 类型 id 续 `core.bs` 的 8xx 段（现 `HUB_HASH=800 … HUB_TLS_SESSION=803`），并补 `hub_is_*` 谓词与名字表 —— 只加不改
- `HubTlsSession` 没有转录哈希 / 双端随机数 / key_block / 序列号字段 ⇒ 扩在尾部并显式写偏移，SIZE 同步刷新（`ToolCtx` 80→88 的同法）

### 15.4 钉死的最小可行子集（P2 只做这些，多了算失控）

TLS **1.2** + `0x009D TLS_RSA_WITH_AES_256_GCM_SHA384` + `P_SHA384` PRF + ALPN `http/1.1` + 服务端 X.509 链验证（信任库 = `/etc/ssl/certs`）。
**明确不做**：TLS 1.3、会话恢复、客户端证书、重协商（遇到即失败）、ECDSA/ECDHE、压缩、记录层之外的任何扩展。

### 15.5 纪律（沿用 §九，加三条本专项专属）

1. **向量先行**：逐原语一条 `tests/cases/*.bs` + 逐字节 `.out`（NIST/RFC 官方向量），**先红后绿**，不许先写实现再补测试
2. **对拍在中段**：原语绿 → 与本机 `openssl s_server -tls1_2` 握手对拍（消息级可定位）→ 才允许公网冒烟
3. **止损阀**：真做不动就注册 `"relay"` 传输行（本地明文转发到 `openssl s_client`），**绝不为省事放宽 `tool_guard` 或期望文件**
4. 跨模块调用前**全项目检索签名**（幻影 API 是本项目历史第一大坑，§四 的 8 条 SSH 幻影即为此而留）
5. `LlmEndpoint.auth` 与 `Authorization` 值不得进任何诊断、日志、遥测（P1c 的判据在 TLS 层同样成立：握手失败信息里也不能带）

---
