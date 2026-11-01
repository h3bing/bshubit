#!/usr/bin/env python3
# ================================================================
# @title: tls_gen — TLS 1.2 客户端握手的取证脚本（密钥调度与整条飞行逐字节）
# @layer: tests
# @category: fixture
# @description: 把 TLS_RSA_WITH_AES_256_GCM_SHA384 这一档握手的**每一段字节**算出来 —— ClientHello、服务器第一飞行、ClientKeyExchange、两侧 verify_data、CCS 之后的密封记录 —— 写成 tests/tls_fx.bs 供 tests/cases/tls_flight.bs 逐字节对拍。tests/pki_gen.py 管「这张证书长什么样」，本脚本管「这条握手应该发出哪些字节」
# @related: L4-domain/crypto/tls_handshake.bs, tests/tls_gen.py, tests/pki_gen.py, tests/cases/tls_prf.bs
# @ai_keywords: tls, 握手, 密钥调度, prf, master secret, verify_data, aes-gcm, pkcs1, fixture, 取证, 门禁, tests
# @usage: python3 tests/tls_gen.py            # 人读报告；python3 tests/tls_gen.py --emit 写 tests/tls_fx.bs
# @complexity: medium
# ================================================================
#
# 六条决定证据强度的口径，写在这里而不是藏在代码里：
#
# G1) **PRF+ 只用 stdlib 的 hmac/hashlib，而且启动时先复现 tests/cases/tls_prf.bs 里已钉的
#     10 条常量**（P1..P5 / F1..F5）。那 10 条是 P2b 用另一段一次性 python 脚本算的。
#     两份实现互不通气，同时对上同一批字节，才允许本脚本给握手出题；对不上就当场拒绝出题，
#     而不是带着一个错位的密钥调度往下走。
# G2) **密钥材料不写进考卷**。master secret 与 key_block 只在人读报告里打印。核对它们的方式
#     是「用 fixture 的密钥密封的记录，我们逐字节解得开」以及「我们密封的记录与 fixture 逐
#     字节相同」—— 密文在给定 nonce 下由密钥唯一决定，所以这两条比把 72 字节抄进考卷更硬。
#     顺带一提：这条口径让「PRF 错 + GCM 同向错」这种自我抵消也无路可走，因为 GCM 那侧是
#     openssl 的 AESGCM（G5）。
# G3) **RSA 走教科书 pow**：自己搭 PKCS#1 v1.5 的 EM，再 `pow(m, e, n)`，不经任何密码库。
#     被测方是 hub_rsa 的大整数模幂 + 自己那份填充，两条实现只在「字节相同」处会合。
# G4) **第二飞行的两处随机（premaster 尾部与 PS）由同一条钉住的字节流供给**，实现侧的缝是
#     `hub_hs_pin_flight`。钉住随机不等于放宽判据：填充、模幂、PRF、AEAD 一个都没绕开，绕开
#     的只有「不可复现」这一件事 —— 而不可复现的字节根本进不了逐字节考卷。流里 PS 那一段不许
#     有 0 字节（hub_rsa 的判据），脚本先 assert 再出题。
# G5) **AES-GCM 用 cryptography 的 AESGCM**（= openssl EVP）。这一格不需要独立实现：被测方是
#     本仓库自写的 GHASH/GCM，两边同向的可能性远低于「同一份 C 代码」。
# G6) **显式字段的两个方向不对称**。发送侧那 8 字节填什么是本地选择（只要 nonce 全局不重复，
#     本层填该侧序号），但接收侧**必须拿线上收到的那 8 字节**当 nonce 的后半：RFC 5246 §6.1 把
#     显式字段交给发送方，openssl 就把它当随机数发（P2f-4 对拍实测：同一会话里两条记录的显式
#     字段是 …84d86b / …84d86d，与序号无关）。按序号重建 nonce 的实现只能解自己发出去的记录，
#     所以 fixture 出三条相关的记录：`APDRX` 的显式字段与序号无关、**必须照解**；`BADIV` 头部的
#     显式字段与加密时用的那 8 字节不符、必须解不开（这一条证明显式字段被标签覆盖了，对端改不
#     动）；`BADVER` 的 AAD 版本与记录头不符、必须解不开。
#
# 与 tests/pki_gen.py 的分工：leaf / int / root 三张证书的 DER 从**已生成的 tests/pki_fx.bs**
# 里读（不重造），所以本脚本与链验证考卷用的是同一批字节。重跑 `--emit` 之后
# `git diff tests/tls_fx.bs` 正常情况下恒为空；不为空只有两种可能 —— 本脚本被改过，或者有人
# 绕过脚本直接改了 fixture。两种都不该悄悄过去。
# ----------------------------------------------------------------

import hashlib
import hmac
import os
import re
import sys

from cryptography import x509
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

HERE = os.path.dirname(os.path.abspath(__file__))
PRF_BS = os.path.join(HERE, "cases", "tls_prf.bs")
PKI_BS = os.path.join(HERE, "pki_fx.bs")
FX_OUT = os.path.join(HERE, "tls_fx.bs")

# ----------------------------------------------------------------
# 一、协议里本层认领的那几个常量（与 tls_consts.bs 同名同号，两处各自写一遍是故意的：
#     对拍要的就是「同一件事由两只手各说一次」）
# ----------------------------------------------------------------
CT_CCS, CT_ALERT, CT_HS, CT_APP = 20, 21, 22, 23
HS_CLIENT_HELLO, HS_SERVER_HELLO, HS_CERT, HS_SHD, HS_CKE, HS_FINISHED = 1, 2, 11, 14, 16, 20
VER_TLS12 = 0x0303
VER_LEGACY = 0x0301
SUITE = 0x009D                       # TLS_RSA_WITH_AES_256_GCM_SHA384
SCSV = 0x00FF                        # TLS_FALLBACK_SCSV：不是套件，服务器不许选它
EXT_SNI, EXT_ALPN, EXT_RENEG = 0, 16, 0xFF01
EXT_SIGALG = 13                      # supported_signature_algorithms（RFC 5246 §7.4.1.4.1）
SIG_RSA_PKCS_256, SIG_RSA_PKCS_384 = 0x0401, 0x0501
HOST = b"www.example.com"            # 与门禁里的 TH_HOST 同一条主机名
ALPN = b"http/1.1"
RAND_LEN, PREM_LEN, HASH_LEN, FIN_LEN = 32, 48, 48, 12
KB_LEN = 32 + 32 + 4 + 4             # client_write_key || server_write_key || 两条 IV
EXP_IV, TAG_LEN, REC_HDR = 8, 16, 5
PIN_LEN = 256                        # 钉住的随机流：premaster 尾 46 + PS 上限
APPTXT = b"HTTP/1.1 200 OK\r\ncontent-length: 0\r\n\r\n"


def u8(v):
    return bytes([v])


def u16(v):
    return v.to_bytes(2, "big")


def u24(v):
    return v.to_bytes(3, "big")


def u64(v):
    return v.to_bytes(8, "big")


# ----------------------------------------------------------------
# 二、PRF+（RFC 5246 §5）—— 见 G1
# ----------------------------------------------------------------
def p_hash(secret, seed, olen):
    """A(0)=seed, A(i)=HMAC(secret,A(i-1))，输出块 = HMAC(secret, A(i)||seed)。"""
    out = b""
    a = hmac.new(secret, seed, hashlib.sha384).digest()      # A(1)
    while len(out) < olen:
        out += hmac.new(secret, a + seed, hashlib.sha384).digest()
        a = hmac.new(secret, a, hashlib.sha384).digest()
    return out[:olen]


def prf(secret, label, seed, olen):
    return p_hash(secret, label + seed, olen)


def sha384(b):
    return hashlib.sha384(b).digest()


def bs_const(path, name):
    src = open(path).read()
    m = re.search(r'^const %s: Ptr = "([0-9a-fA-F]*)"' % re.escape(name), src, re.M)
    if not m:
        raise SystemExit("%s 里找不到 const %s —— 出题脚本与被测考卷脱钩了，先修这一处" % (path, name))
    return bytes.fromhex(m.group(1))


def bs_int(path, name):
    m = re.search(r'^const %s: I32 = (\d+)' % re.escape(name), open(path).read(), re.M)
    if not m:
        raise SystemExit("%s 里找不到 const %s" % (path, name))
    return int(m.group(1))


def anchor_prf():
    """把本脚本的 PRF+ 钉到 tests/cases/tls_prf.bs 已录的常量上（G1）。"""
    seq = lambda n: bytes(range(n))
    for name, olen in (("P1", 136), ("P2", 48), ("P3", 47), ("P4", 96), ("P5", 1)):
        got = p_hash(seq(48), seq(32), olen)
        want = bs_const(PRF_BS, name)
        if got != want:
            raise SystemExit("P_HASH 自锚失败 %s：olen=%d" % (name, olen))
    for name, sec, lab, olen in (("F1", seq(16), b"master secret", 48),
                                 ("F2", seq(48), b"key expansion", 136),
                                 ("F3", seq(16), b"extended master secret", 48)):
        if prf(sec, lab, seq(32), olen) != bs_const(PRF_BS, name):
            raise SystemExit("PRF 自锚失败 %s" % name)
    if p_hash(b"", b"x", 96) != bs_const(PRF_BS, "F4"):
        raise SystemExit("PRF 自锚失败 F4（空密钥）")
    if p_hash(seq(16), b"", 48) != bs_const(PRF_BS, "F5"):
        raise SystemExit("PRF 自锚失败 F5（空 seed）")


# ----------------------------------------------------------------
# 三、fixture 的输入：两侧 random、钉住的随机流、session id
#     全部由公式给出，重跑必得同一批字节（这是 --emit 之后 diff 恒为空的前提）。
# ----------------------------------------------------------------
def fixture_inputs():
    crand = bytes([(i * 7 + 3) % 256 for i in range(RAND_LEN)])
    srand = bytes([(i * 11 + 5) % 256 for i in range(RAND_LEN)])
    # 1..255 的一个置换，重复两遍：整条流不含 0 字节（PS 段的前提，见 G4）
    pin = bytes([((i * 37 + 11) % 255) + 1 for i in range(PIN_LEN)])
    sid = bytes([(i * 13 + 1) % 256 for i in range(16)])
    prem = u16(VER_TLS12) + pin[:PREM_LEN - 2]
    assert 0 not in pin, "钉住的随机流里有 0 字节：PS 段会被 hub_rsa 判死"
    assert len(prem) == PREM_LEN
    return crand, srand, prem, pin, sid


def load_pki():
    """证书 DER 从 pki_gen 已经生成好的 fixture 里读，本脚本不重造（见文件头分工）。"""
    der = {}
    for tag in ("LEAF", "INT", "ROOT"):
        hexv = bs_const(PKI_BS, "PKI_%s_HEX" % tag)
        if len(hexv) != bs_int(PKI_BS, "PKI_%s_N" % tag):
            raise SystemExit("PKI_%s 的 hex 长度与 N 不符：fixture 自己就不自洽" % tag)
        der[tag.lower()] = hexv
    return der


def rsa_pub(der_bytes):
    pub = x509.load_der_x509_certificate(der_bytes).public_key().public_numbers()
    k = (pub.n.bit_length() + 7) // 8
    return pub.n, pub.e, k


# ----------------------------------------------------------------
# 四、消息与记录的搭法（本脚本自己搭，不 import 任何 TLS 库）
# ----------------------------------------------------------------
def ext(typ, data):
    return u16(typ) + u16(len(data)) + data


def hsmesg(mtype, body):
    return u8(mtype) + u24(len(body)) + body


def record(ctype, ver, payload):
    return u8(ctype) + u16(ver) + u16(len(payload)) + payload


def hsrec(ver, msg):
    return record(CT_HS, ver, msg)


def build_ch(crand):
    sni = ext(EXT_SNI, u16(3 + len(HOST)) + u8(0) + u16(len(HOST)) + HOST)
    alpn = ext(EXT_ALPN, u16(1 + len(ALPN)) + u8(len(ALPN)) + ALPN)
    # 只要 offer 的套件里有需要数字签名的（这里唯一的 0x009D 就是），RFC 5246 §7.4.1.4.1
    # 把 supported_signature_algorithms 列为**必带**。只列本层真能验的那两种（rsa_pkcs1 +
    # sha256/sha384），顺序按哈希递增 —— openssl 的 s_server 也发这一扩展，两边逐字节对得上。
    sig = ext(EXT_SIGALG, u16(2 * 2) + u16(SIG_RSA_PKCS_256) + u16(SIG_RSA_PKCS_384))
    exts = sni + alpn + sig
    body = (u16(VER_TLS12) + crand + u8(0)
            + u16(2 * 2) + u16(SUITE) + u16(SCSV)
            + u8(1) + u8(0)
            + u16(len(exts)) + exts)
    return hsmesg(HS_CLIENT_HELLO, body)


def build_sh(srand, sid):
    reneg = ext(EXT_RENEG, u8(0))                  # 我们 offer 了 SCSV，服务器按 RFC 5746 回一条空的
    body = (u16(VER_TLS12) + srand + u8(len(sid)) + sid + u16(SUITE) + u8(0)
            + u16(len(reneg)) + reneg)
    return hsmesg(HS_SERVER_HELLO, body)


def build_cert(der_bytes_list):
    items = b"".join(u24(len(d)) + d for d in der_bytes_list)
    return hsmesg(HS_CERT, u24(len(items)) + items)


def build_cke(prem, ps, n, e, k):
    """CKE 消息 + 它线缆上的样子。EM 自己搭（G3），模幂只用 int。"""
    pslen = k - PREM_LEN - 3
    assert len(ps) == pslen, "PS 取了 %d 字节，密钥 %d 字节要 %d" % (len(ps), k, pslen)
    assert 0 not in ps and len(ps) >= 8
    em = u8(0) + u8(2) + ps + u8(0) + prem
    assert len(em) == k
    ct = pow(int.from_bytes(em, "big"), e, n).to_bytes(k, "big")
    return hsmesg(HS_CKE, u16(k) + ct), ct


def aad(seq, ctype, ver, plen):
    """RFC 5246 §6.2.3.3：additional_data = seq_num + type + version + TLSCompressed.length。
       最后那个数是**明文**长度，不是记录头里那个含显式字段与标签的数。"""
    return u64(seq) + u8(ctype) + u16(ver) + u16(plen)


def seal_exp(key, iv4, seq, exp, ctype, ver, plaintext):
    """一整条 AES-GCM 记录。**显式字段由调用方给**：它既是头里的 8 字节，也是加密用的 nonce 的
       后半（两者必须一致，否则就是 BADIV 那道题）。seq 只进 AAD，不参与 nonce。"""
    hdr = record(ctype, ver, exp + plaintext + b"\x00" * TAG_LEN)
    return hdr[:REC_HDR] + exp + AESGCM(key).encrypt(iv4 + exp, plaintext, aad(seq, ctype, ver, len(plaintext)))


def seal(key, iv4, seq, ctype, ver, plaintext):
    """显式字段 = 该侧序号的那条路：本层发送侧的选择，也是 `hub_hs_seal` 实际发出的形状，
       所以「我们密封的记录与 fixture 逐字节相同」那几格用的都是它（G6）。"""
    return seal_exp(key, iv4, seq, u64(seq), ctype, ver, plaintext)


def seal_badiv(key, iv4, seq, lie, ctype, ver, plaintext):
    """头部显式字段写 lie、nonce 与 AAD 仍按 seq 算：这一条**必须解不开**。收侧照线上取 nonce
       就标签不符（G6）；反过来说，一个按序号重建 nonce 的实现会把它解开通 —— 那正是它的死法。"""
    rec = seal(key, iv4, seq, ctype, ver, plaintext)
    return rec[:REC_HDR] + u64(lie) + rec[REC_HDR + EXP_IV:]


def seal_badver(key, iv4, seq, ctype, aad_ver, wire_ver, plaintext):
    """AAD 里的版本号与记录头不一致：真实对端不会这么发，这一格测的是「我们按收到的原值
       重建 AAD」这条主张到底在不在（tls_handshake 判据 10）。方向是挑不出错的那一边：
       记录头写 legacy、AAD 用 0x0303。一个把 AAD 版本写死成 0x0303 的实现会把它**解开通**，
       而按收到的头重建的实现必须解不开 —— 反过来出这道题就两种实现都过，白出。
       帧长仍按真实载荷写，所以这条记录本身是良构的，唯一的破绽在标签里。"""
    exp = u64(seq)
    ct = AESGCM(key).encrypt(iv4 + exp, plaintext, aad(seq, ctype, aad_ver, len(plaintext)))
    return record(ctype, wire_ver, exp + ct)


# ----------------------------------------------------------------
# 五、整条握手的字节
# ----------------------------------------------------------------
def run():
    anchor_prf()
    crand, srand, prem, pin, sid = fixture_inputs()
    ders = load_pki()
    leaf = ders["leaf"]
    n, e, k = rsa_pub(leaf)

    ch = build_ch(crand)
    sh = build_sh(srand, sid)
    cert = build_cert([leaf, ders["int"]])
    shd = hsmesg(HS_SHD, b"")

    # 第二飞行的两处随机按消费顺序从同一条流里取（hs_fl_rand 的游标走法必须与这里一字不差）：
    # hub_hs_make_prem 先取 premaster 尾部 46 字节，hub_hs_flight2 再取 PS 的 k-48-3 字节。
    ps = pin[PREM_LEN - 2:PREM_LEN - 2 + (k - PREM_LEN - 3)]
    cke, ct_rsa = build_cke(prem, ps, n, e, k)

    master = prf(prem, b"master secret", crand + srand, HASH_LEN)
    kb = prf(master, b"key expansion", srand + crand, KB_LEN)
    ckey, skey, civ, siv = kb[:32], kb[32:64], kb[64:68], kb[68:72]

    t1 = ch + sh + cert + shd + cke
    cfin = hsmesg(HS_FINISHED, prf(master, b"client finished", sha384(t1), FIN_LEN))
    sfin = hsmesg(HS_FINISHED, prf(master, b"server finished", sha384(t1 + cfin), FIN_LEN))

    # 客户端第二飞行：CKE 在 CCS 之前，所以它仍是明文（版本按实现侧的 recver = 0x0303）
    cke_rec = hsrec(VER_TLS12, cke)
    ccs_rec = record(CT_CCS, VER_TLS12, b"\x01")
    cfin_rec = seal(ckey, civ, 0, CT_HS, VER_TLS12, cfin)

    # 服务器侧：CCS 之前一律明文 0x0301（真实实现常这么发，我们的读侧不该挑版本）
    sfin_rec = seal(skey, siv, 0, CT_HS, VER_TLS12, sfin)
    wire = hsrec(VER_LEGACY, ch) + cke_rec + ccs_rec + cfin_rec
    srv_stream = (hsrec(VER_LEGACY, sh) + hsrec(VER_LEGACY, cert) + hsrec(VER_LEGACY, shd)
                  + ccs_rec + sfin_rec)

    # DONE 之后的应用数据：两条粘在一起，序号必须往前走
    apd1 = seal(skey, siv, 1, CT_APP, VER_TLS12, APPTXT)
    apd2 = seal(skey, siv, 2, CT_APP, VER_TLS12, b"bye\r\n")
    # APD3 与 APD1 明文相同、序号不同：门禁用它单独投一条，才能把「一条一条送」与
    # 「粘包送」分开判 —— 复用 APD1 的话那一格同时测了两件事，而其中一件（重放旧序号）
    # 本来就该解不开。
    apd3 = seal(skey, siv, 3, CT_APP, VER_TLS12, APPTXT)
    # APDRX = 显式字段与序号无关（openssl 的形状：它把那 8 字节当随机数发）。这条**必须照解**：
    # 它与下面的 BADIV 是一对，缺一条就判不出发起方到底怎么用那 8 个字节 —— 只看 BADIV 的话，
    # 「照线上取」与「另编一套和加密时一致的数」两种写法都能过。
    apdrx = seal_exp(skey, siv, 1, bytes([0x0e, 0xa7, 0xc0, 0xde, 0x11, 0x22, 0x33, 0x44]),
                     CT_APP, VER_TLS12, APPTXT)
    badiv = seal_badiv(skey, siv, 1, 777, CT_APP, VER_TLS12, APPTXT)
    badver = seal_badver(skey, siv, 1, CT_APP, VER_TLS12, VER_LEGACY, APPTXT)
    # SFINT = 把服务器 Finished 的 verify_data 改掉一个字节。这一格与 BADIV/BADVER 的分工
    # 是**序号推进**：那两条过不了 AEAD，序号必须原地不动；这一条 AEAD 是好的，明文照旧交进
    # 消息层，只有 verify_data 的核对失败 —— 序号已经前进。一条把「作废」顺手写成「回拨序号」
    # 的实现会在这里红。
    tampered = bytearray(sfin)
    tampered[4] ^= 0x01
    sfint_rec = seal(skey, siv, 0, CT_HS, VER_TLS12, bytes(tampered))

    # DONE 之后的**告警**。CCS 之后连告警都是密封的（RFC 5246 §6.2.3.3），所以收侧必须
    # 「先开密封、再按明文判类型」。四条各判一件事，少一条就有一种写法能蒙混：
    #   ALRT = 密封的 close_notify(1,0)：必须读成「对端收尾」并把 closed 立起来。修之前它
    #          拿着密文长度 26 去问「是不是两字节」，一条好好收尾的连接读成 -87 DER。
    #   ALRF = 密封的 fatal(2,0)：必须读成「对面发了 fatal」，而不是结构坏了。
    #   ALRS = 密封后**只剩一个字节**的告警：真畸形，必须照旧判 -87 —— 改顺序不许顺手放过它。
    #   ALRP = **没密封**的 close_notify：CCS 之后的明文记录一律不信，必须死在开密封那一步。
    #          这一条是反向夹逼：若实现「长度对就当告警、不看 rxenc」，它会读成正常收尾。
    alrt = seal(skey, siv, 1, CT_ALERT, VER_TLS12, b"\x01\x00")
    alrf = seal(skey, siv, 1, CT_ALERT, VER_TLS12, b"\x02\x00")
    alrs = seal(skey, siv, 1, CT_ALERT, VER_TLS12, b"\x01")
    alrp = record(CT_ALERT, VER_TLS12, b"\x01\x00")

    # T1 = 折进 CKE 之后、折进客户端 Finished 之前的累积哈希；T2 = 再折进客户端 Finished
    # 之后；T3 = 再折进**已核对通过**的服务端 Finished 之后。T2 与 T3 都是门禁能直接核对的
    # 那两格（第二飞行之后、握手完成之后各读一次），T1 只进人读报告：它是客户端 verify_data
    # 的 PRF 输入，出错时用来定位差在哪一段。
    return {
        "inputs": (crand, srand, prem, pin, sid, k, len(ct_rsa)),
        "sched": (master, kb, ckey, skey, civ, siv, cfin, sfin),
        "t1": sha384(t1),
        "fx": [
            ("CRAND", crand), ("SRAND", srand), ("PREM", prem), ("PIN", pin), ("SID", sid),
            ("CHM", ch), ("CHR", hsrec(VER_LEGACY, ch)),
            ("SHM", sh), ("SHR", hsrec(VER_LEGACY, sh)),
            ("CERTM", cert), ("CERTR", hsrec(VER_LEGACY, cert)),
            ("SHDM", shd), ("SHDR", hsrec(VER_LEGACY, shd)),
            ("CKEM", cke), ("CKER", cke_rec),
            ("CCSR", ccs_rec),
            ("CFINM", cfin), ("CFINR", cfin_rec),
            ("SFINM", sfin), ("SFINR", sfin_rec),
            ("SFINT", tampered), ("SFINTR", sfint_rec),
            ("WIRE", wire), ("STREAM", srv_stream),
            ("APDPT", APPTXT), ("APD1", apd1), ("APD2", apd2), ("APDRS", apd1 + apd2),
            ("APD3", apd3), ("APD2PT", b"bye\r\n"), ("APDRX", apdrx),
            ("ALRT", alrt), ("ALRF", alrf), ("ALRS", alrs), ("ALRP", alrp),
            ("BADIV", badiv), ("BADVER", badver),
            ("T2", sha384(t1 + cfin)), ("T3", sha384(t1 + cfin + sfin)),
        ],
    }


# ----------------------------------------------------------------
# 六、出题
# ----------------------------------------------------------------
HEAD = '''# ================================================================
# @title: TLS 握手 fixture — 由 tests/tls_gen.py 生成，请勿手改
# @layer: tests
# @category: fixture
# @description: 一整条 TLS_RSA_WITH_AES_256_GCM_SHA384 握手的每一段字节（两侧 random、钉住的随机流、五个握手消息与它们的记录、第二飞行整段、服务器飞行整段、密封的应用数据、一条显式字段与序号无关但必须照解的记录、三条必须解不开或必须判死的畸形密封记录、DONE 之后的四条告警记录（密封的 close_notify / fatal / 只有一个字节的畸形告警、一条没密封的）、两个时刻的累积哈希）。期望值一律来自 tests/tls_gen.py，门禁里一个字节都不手推
# @related: tests/tls_gen.py, tests/cases/tls_flight.bs, L4-domain/crypto/tls_handshake.bs
# @ai_keywords: tls, 握手, fixture, 密钥调度, verify_data, aes-gcm, 门禁, tests
# @usage: import "tests/tls_fx.bs"
# @complexity: low
# ================================================================
#
# 这个文件由 `python3 tests/tls_gen.py --emit` 生成。重跑之后再 `git diff tests/tls_fx.bs`：
# 正常情况下恒为空（随机数由公式给出，证书从 pki_fx.bs 读）。不为空只有两种可能 —— 生成脚本
# 被改过（那就得回去核对脚本里那六条口径），或者有人绕过脚本直接改了这里。
#
# 命名口径：`*M` = 握手消息本体（含 4 字节头），`*R` = 线缆上的整条记录（含 5 字节头）。
# 两样都发一份，是因为门禁两头都要判：状态机吃的是记录，影子哈希折的是消息。
# `T2` / `T3` = 两个时刻的累积哈希读数（折进本机 Finished 之后 / 再折进已核对通过的服务端
# Finished 之后）：`hub_hs_hashof` 在这两个时刻各读一次，与它们逐字节比 —— 这条比中，
# 「哪些字节进了哈希」才算被另一只手核过，而不只是我们自己的影子对影子。
# `APD1` / `APD2` 粘成一包（`APDRS`）；`APD3` 是**下一个序号**上的同样明文，门禁用它单独投一条。
# 两者不是一条：拿 APD1 补投一次就成了一条旧序号的重放，而那正是必须解不开的东西。
# `ALRT` / `ALRF` / `ALRS` / `ALRP` 是 DONE 之后的四条**告警**记录（见 run() 里那段）：前三条
# 密封、第四条码在明文上。它们判的是分发顺序 —— 拿着密文长度去判「这是不是两字节的告警」，
# 一条正常的 close_notify 就会读成 -87 结构失败；反过来，若「长度凑巧是 2 就信」，那条没密封的
# `ALRP` 就会被当成对端收尾。两条方向相反，缺一就不是夹逼。
# `WIRE` = 客户端第二飞行之后待发段应该有的全部字节；`STREAM` = 服务器要发的全部字节。
# `APDRX` 的显式字段与序号无关（openssl 就这么发），**必须照解**；`BADIV` / `BADVER` / `SFINTR`
# 三条**必须解不开或必须判死**（tls_gen.py 的 G6）。APDRX 与 BADIV 是一对：缺一条就判不出发起
# 方到底怎么用那 8 个字节 —— 只判 BADIV 的话，「照线上取 nonce」与「按序号重建 nonce」两种写法
# 里后一种也能过，而后者跟真服务器一条都谈不成。`BADVER` 判「AAD 里的版本按收到的原值重建」，
# `SFINTR` 判 verify_data。前两条过不了 AEAD，第三条过得了 AEAD 而死在消息层 —— 三格都读
# `hub_hs_rxseq`，因为「认证没过的记录不许推进序号、认证过了的记录必须推进」只有配上序号读数
# 才判得出来。
# ----------------------------------------------------------------

import "core.bs"
'''


def emit(res):
    out = [HEAD]
    out.append("# 密钥长度（叶证书 1024 位 ⇒ PS 段 77 字节）。改了 PKI 就要一起改这里，\n"
               "# 所以它由脚本写：钉住的随机流比它短的话，门禁里那一格会红在纸上。")
    out.append("const TLS_K: I32 = %d" % res["inputs"][5])
    out.append("")
    for name, val in res["fx"]:
        out.append("const TLS_%s_HEX: Ptr = \"%s\"" % (name, val.hex()))
        out.append("const TLS_%s_N: I32 = %d" % (name, len(val)))
    body = "\n".join(out) + "\n"
    for line in body.splitlines():
        if len(line) > 8000:
            raise SystemExit("有一行 %d 字节，BS 的词法分析器不该受这份罪" % len(line))
    with open(FX_OUT, "w", newline='') as f:
        f.write(body)
    print("wrote %s (%d 行, %d 字节)" % (FX_OUT, body.count("\n"), len(body)))


def report(res):
    crand, srand, prem, pin, sid, k, cn = res["inputs"]
    master, kb, ckey, skey, civ, siv, cfin, sfin = res["sched"]
    fx = dict(res["fx"])
    print("叶证书模长 k=%d，CKE 密文 %d 字节，PS 段 %d 字节" % (k, cn, k - PREM_LEN - 3))
    print("client_random = %s" % crand.hex())
    print("server_random = %s" % srand.hex())
    print("premaster     = %s" % prem.hex())
    print("master secret = %s" % master.hex())
    print("key_block     = %s" % kb.hex())
    print("  client_write_key = %s" % ckey.hex())
    print("  server_write_key = %s" % skey.hex())
    print("  client_write_iv  = %s   server_write_iv = %s" % (civ.hex(), siv.hex()))
    print("client verify_data = %s" % cfin[4:].hex())
    print("server verify_data = %s" % sfin[4:].hex())
    print("Hash(折进客户端 Finished 之前) = %s" % res["t1"].hex())
    print("Hash(累积到第二飞行结束，= 门禁可核对的那一格) = %s" % fx["T2"].hex())
    print("Hash(握手完成，含服务端 Finished) = %s" % fx["T3"].hex())
    for name, val in res["fx"]:
        print("  %-7s %5d 字节" % (name, len(val)))


def main():
    res = run()
    if len(sys.argv) > 1 and sys.argv[1] == "--emit":
        emit(res)
        return
    report(res)
    if len(sys.argv) > 1:
        want = sys.argv[1]
        for name, val in res["fx"]:
            if name == want.upper():
                print("HEX %s %s" % (name, val.hex()))


main()
