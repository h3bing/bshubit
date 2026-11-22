# ================================================================
# **2026-11-17 本目录已清空**：X25519（fe_* 9 个 + 适配层）已实现于
# `L4-domain/network/ssh_crypto_adapt.bs`，`hub_ssh_crypto.bs` / `hub_ssh_proto.bs`
# 移回 `L4-domain/network/`，门禁 `tests/cases/ssh_x25519.bs`（16 格，RFC 7748
# 检验向量 + python cryptography 复核）。scan.sh 233/233 全绿。以下原文仅存档。
# ================================================================
# ================================================================
# @title: L4-domain/network/_unimplemented — 写下但**没写完**的一层
# @layer: L4-domain
# @category: fixture
# @description: 这个目录放**存在但通不过编译**的模块。放这里而不是留在
#   `L4-domain/network/` 里的理由只有一个：**留着的代价是「看不出它缺」**。
#
#   ## 缺口从哪儿露出来
#
#   `tests/scan.sh` 的基线长期是 `total_errors=48`，而那 48 个错**全部**来自本目录
#   （原先是 `network/hub_ssh_crypto.bs` 29 个 + `network/hub_ssh_proto.bs` 19 个），
#   报错全是 `[E1005] 未定义的函数 '…'：全项目无此声明`。
#
#   三个事实凑在一起才让这一层露出原形（本轮实测，bug.md §78.17）：
#
#   ① **它们引用的 13 个 API 全项目不存在**：
#      `fe_add` `fe_sub` `fe_mul` `fe_square` `fe_invert` `fe_zero` `fe_one`
#      `fe_from_bytes` `fe_pack`（有限域算术）·
#      `cryp_random_bytes` `cryp_aes_set_key`（密码原语）·
#      `gcm_ghash` `rng_crypaesencblk`（GCM 与 AES 块加密）
#   ② **没有任何模块 import 它们** —— 全库对这两个名字的引用只出现在它们自己身上。
#   ③ **`hub_ssh.bs` 不需要它们**：`bin/bshost L4-domain/network/hub_ssh.bs --check`
#      干净（rc=0），它只有 2 个 import。
#
#   也就是说：SSH 的主模块是齐的、能过检查的；缺的是一层**从没有接上的**加密原语。
#   而**真正的密码能力在别处** —— `L4-domain/crypto/` 23 个模块，
#   其中 12 个有门禁（`crypto_aes` / `crypto_gcm` / `crypto_bn` / `crypto_rsa` /
#   `crypto_x509` / `crypto_chain` / `crypto_trust` / `crypto_hmac` / `crypto_sha1` /
#   `crypto_sha2` / `crypto_asn1` / `crypto_host`）。
#
#   ## 为什么不是「删掉」
#
#   1,179 行是写过的，不该当没发生过。**保留 + 显式标注**比删除更诚实：
#   删了就没有任何地方记着「这一层曾经打算做什么、缺哪 13 个名字」。
#
#   ## 为什么**必须**挪走
#
#   留着的代价是：扫描基线变成「48 不增长」，而**「48」本身就成了一个正常值** ——
#   一个能力缺口被写成了一句**基线**。于是将来有人加新代码时，
#   判据是「别让 48 变大」而不是「别引入新错误」，
#   于是**任何真错误只要不超过 48 就不会被看见**。这是本仓库最贵的一种错法：
#   数字是真的，它指的那件事是假的（bug.md §77.2 同一族）。
#
#   挪走之后 `scan.sh` 的基线是 **0**，判据回到「一个都不许有」。
#
#   ## 什么算「补齐了」
#
#   ~~本目录的 13 个名字**全部落地**、这两个文件 `--check` 干净、且**有门禁在看**~~
#
#   **2026-10-13 修订（T-NET-07 方案 A）—— 上面那条补齐条件是错的，已作废。**
#   搬运时逐个核对那 13 个名字，发现**其中 4 个其实早就有了，只是叫法不同**：
#
#   | 幻影名 | 仓里真实存在 |
#   |--------|--------------|
#   | `cryp_random_bytes` | `hub_tls_rand`（`L4-domain/crypto/tls_entropy.bs`） |
#   | `hash_sha256` | `hub_sha2_oneshot` / `hub_sha2_new`（`hub_sha2.bs`） |
#   | `cryp_aes_set_key` | `hub_aes256_new` / `hub_aes256_encrypt_block`（`hub_aes.bs`） |
#   | `gcm_ghash` | `hub_gcm_*` 整套，含 `hub_gcm_seal` / `hub_gcm_open`（`hub_gcm.bs`） |
#
#   也就是说 **`hub_ssh_proto.bs` 头注释自陈的「AES-GCM 原语待实现」是过时读数** ——
#   AES-GCM 在本仓是齐的（§118 同族：前提错了）。**真正至今仍缺的只有一样**：
#   **X25519 / curve25519**（`x25519_keypair` / `x25519_scalarmult` 与它们依赖的
#   `fe_*` 有限域算术，共 9 个名字）。
#
#   本轮已做的拆分：
#     · **纯结构部分搬出去了** —— `negotiate_version` / `packet_build` / `packet_parse` /
#       `recv_packet` / `build_kexinit` 接到真 API，落在
#       `L4-domain/network/hub_ssh_transport.bs`（`--check` 干净，门禁 `ssh_transport` 35 格）。
#     · **本目录只剩两样**：X25519 域运算（`hub_ssh_crypto.bs` 全篇）与
#       依赖它的 KEX / 派生密钥 / AES-GCM 通道 / userauth / channel（`hub_ssh_proto.bs` 后半）。
#
#   **修订后的补齐条件**：实现 X25519（或改用别的 KEX）→ 这两个文件 `--check` 干净
#   → **且有门禁在看**（§78.10 那一族的读法：**不在门禁里的东西等于没有**）。
#   三条齐了才挪回 `L4-domain/network/`。
#
#   ⚠️ **不要把 13 这个数字当目标**。它把「4 个幻影其实存在」和「9 个真缺」混成了一个数，
#   照着它做会以为补 13 个名字就算完 —— 实际只有 9 个是欠的。
# @related: L4-domain/crypto/hub_aes.bs, L4-domain/crypto/hub_gcm.bs, L4-domain/network/hub_ssh_transport.bs, tests/scan.sh
# @ai_keywords: 未实现, 缺口, 幻影 API, 有限域, 密码原语, SSH, 扫描基线, 诚实记账
# @usage: 不被任何模块 import；tests/scan.sh 显式跳过本目录
# @complexity: low
# ================================================================
