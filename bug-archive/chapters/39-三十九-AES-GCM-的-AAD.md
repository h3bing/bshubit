# 三十九、AES-GCM 的 AAD 布局：实现与考卷**同源**，于是二十格全绿地错着（2026-09-25 会话）

（只读归档副本；正本 bug.md）

发现时点不在门禁里，在 P2f-4 开工前的接缝勘查：要给 `hub_hs_seal/open` 接 `openssl s_server` 对拍，
先把「我们主张的 AAD 到底是什么」写下来，才发现这句话在两侧都只有我的复述、没有出处。

### 39.1 错的是两处，不是一处

`tls_handshake.bs` 判据 10 原文写的是「AAD = 5 字节记录头 || 8 字节显式 nonce」，
`hub_hs_seal` 就照这个抄 `ptr_memcpy(aad, out, REC_HDR_LEN + HS_EXP_IV)`，`hub_hs_open` 照这个
用收到的头重建。`tests/tls_gen.py` 的 `seal()` 写着一模一样的一行：

```python
    aad = hdr[:REC_HDR] + exp          # 出题的手抄答题的手
```

RFC 5246 §6.2.3.3 的原文是

```
      additional_data = seq_num + TLSCompressed.type +
                        TLSCompressed.version + TLSCompressed.length;
```

`seq_num` 在最前，而 `TLSCompressed.length` 是**明文**的长度。openssl 侧对得上：
`ssl/record/methods/tls1_meth.c::setup_record_header()` 按 `sequence(8) → type(1) → version(2) →
rec->length(2)` 拼；写路径里 `pad = EVP_CIPHER_CTX_ctrl(..., EVP_CTRL_AEAD_TLS1_AAD, ...)` 拿到
显式字段 + 标签的总长之后**才** `recs[ctr].length += pad` —— 也就是说进了 AAD 的那个数是明文长，
记录头里那个含 24 字节开销的数是加完 pad 之后的。两处偏差：

1. **顺序**：seq 该在最前，我们把头放最前、把显式字段（= seq）放最后。因为 13 字节里躺的是同一批
   字节（显式字段就是 seq，G6），这一处只是排列 —— 长度、值都「对」，只有布局错。
2. **长度**：AAD 里的 `length` 我们写的是 `plen = 8 + 明文 + 16`，多算了 24。
   记录头里那个字段本来就该是 `plen`（线的长度），这一处没错，错的是把它抄进 AAD。

`hub_hs_seal` 现在自己拼（`hs_w64(aad,0,seq)` + type + ver + 明文长），`hub_hs_open` 同形、
长度取 `clen = n - HS_EXP_IV - HS_TAG`。两处都不再碰记录头的字节。

### 39.2 「同源」是这件事的全部要害，也是它绿着的原因

`tls_flight` 的 209 格里有一整族比的就是密封记录的字节（`tf.ap-*` / `tf.ng-bad*` / `tf.hash-t3`），
它们**全部通过**。因为考卷的期望值由 `tls_gen.py` 算，而它与我们共用同一句错的复述。这不是考卷放水，
是考卷的结构决定的：一张考卷只能判出「两只手不一致」。凡期望值的来源是我对规范的理解、
实现又出自同一个理解，判据数量就是 0 —— 而输出上看起来跟真有判据一模一样。

同一条也解释了为什么 §38 那三条能被 `tls_flight` 抓到：那三条的期望值来自 python 侧**独立实现**的
密钥调度和 PRF（`cryptography` 的 AESGCM、hashlib），不是我复述的。

结论写进 P2f-4 的任务定义里：**对拍不是 TLS 栈的补充验收，它是这一层唯一有判定力的验收**。
在它跑通之前，「我们的记录在线上是对的」这句话没有证据。

### 39.3 一道格的含义被这次改动翻转过来（这是收获，不是代价）

`tf.ng-badiv` 原来主张「显式字段写了谎 → 必须解不开（`-85 / FIN / INIT`）」，而且它是绿的。
改完 AAD 它变成 rc=38、状态照旧 DONE —— 也就是**解得开**。查下来：旧的那格绿在 bug 上。
`hub_hs_open` 旧代码从 `pay` 里抄 8 字节显式字段进 AAD，所以字段一谎 AAD 就变、标签就对不上。
换句话说旧实现**信了线上那 8 个字节**（信的方式是把它当 AAD 的一部分），而 G6 主张的恰好相反：
nonce 与 AAD 只按本机期望的序号算，显式字段只用来定位载荷从哪开始。按规范重写之后，谎字段解得开
才是对的 —— 一个真去用线上显式字段当 nonce 的实现，会在这格红成 `-85`。

所以这格没被删、没被放松，是把方向改成了它本来该判的那件事，并补了 type / 明文内容 / 序号三行
（`cell3` 的 3 行换成 4 行 `u`，判线总数 209 不变）。BADVER 那一格不动，也不受这次影响：
它的破绽仍在 AAD 的版本字段里，新旧两套布局都判得出。

### 39.4 基线自报

- `L4-domain/crypto/tls_handshake.bs` —— 判据 10 文本、第六节头注释、`hub_hs_seal`、`hub_hs_open`、
  `HS_AAD_LEN` 的行尾注释。
- `tests/tls_gen.py` —— 新增 `aad()` 作为唯一的 AAD 出处，`seal()` / `seal_badver()` 改走它。
- `tests/tls_fx.bs` —— 重新生成（103 行 / 16584 字符，**字节全变**：每条密封记录的标签都重算了）。
- `tests/cases/tls_flight.bs` —— 39.3 那一格 + 第七节的分段注释 + 一个 `txt` 配平的 `ptr_free`。
- `tests/expected/tls_flight.out` —— **重录**：211 行、行数列不变，第 171–174 行按 39.3 换内容。
  录制前该次运行 `失败 0 项`，`BSCC=bin/bscc` 与之逐字节相同（`cmp` 空）。
- 其余 **82 份基线一格未动**。`tls_handshake.out` 照旧绿不是巧合：它只喂未加密的握手飞行，
  密封路径一张格都没有 —— 这正好是 39.2 的反面证据：那张考卷对 AAD 布局的判据数量也是 0。
- 全量：`PASS=83 FAIL=0`（`bshost`），`bscc`  differential 同轮跑。
