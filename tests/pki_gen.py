#!/usr/bin/env python3
# ================================================================
# @title: pki_gen — X.509 门禁的取证脚本（造证书 + 独立报出字段走法）
# @layer: tests
# @category: fixture
# @description: 用固定的三把一次性测试密钥签出一组形状齐全的证书，再用**自己手搭的 DER 走法**把每个字段的偏移/长度报成 k=v 一行。tests/cases/crypto_x509*.bs 里的期望值一律从这里抄，一个字节都不手推
# @related: L4-domain/crypto/hub_x509.bs, tests/cases/crypto_asn1.bs
# @ai_keywords: x509, der, 证书, fixture, 取证, openssl, python, 门禁, tests
# @usage: python3 tests/pki_gen.py            # 全部；单个：python3 tests/pki_gen.py leaf；给对拍落 PEM：python3 tests/pki_gen.py --pem-out DIR
# @complexity: medium
# ================================================================
#
# 三件事写在这里，因为它们决定了门禁的证据强度：
#
# 1) **三把私钥是硬编码的一次性测试密钥**（1024 位、由本仓库自己生成、只签下面这几张证书，
#    不进任何 keystore、不接任何真实服务）。硬编码不是偷懒：随机密钥意味着每次重跑都换一批
#    DER，抄进 .bs 的期望值当场作废。现在重跑本脚本 = 校验「门禁里那串 hex 还是不是它造的」。
# 2) 走法**不用** cryptography 的访问器，而用本脚本自己手搭的 walk()（只用 Python 原生切片，
#    不 import 任何 ASN.1 库）。门禁要钉的是「第几字节到第几字节」，拿库解好的值当口径等于
#    让被测方自己报答案。main() 里再把这套 walk 与 `openssl asn1parse` 逐节点对一遍，
#    于是同一批字节有三条独立来源：本脚本、openssl、以及门禁里被测的 hub_x509。
# 3) 每张证书都为了钉住解析器的某一条分支（见 FIX 表），不是「随便找张证书」。
#
# fixture 表：
#   root     v3 自签 CA：BC critical pathlen:1 + KU + SKI           —— 常规形状
#   int      v3 CA：pathlen:0，由 root 签，带 AKI                   —— 中间 CA
#   leaf     SAN 四种 generalName + EKU critical + 一个非关键未知扩展（256 字节值 ⇒ 长形长度）
#            序列号 0xFF80 → 编成 00 FF 80：前导零在这里是**必需**的，
#            于是序列号绝不能走 hub_asn1_uint（它按最小编码判罪）—— 见 hub_x509 判据 4
#   plain    真 v1：零扩展**且** [0] 整段不存在（cryptography 逢证书必写 [0]，故手术后抹掉）
#   gtime    notAfter 2051 ⇒ GeneralizedTime（15 字节）；notBefore 仍是 UTCTime —— 一张证书里两种时间
#   unk      一个**关键**未知扩展：本层只报 critical 位，拒不拒是 §17（链验证）的活
#   uid      leaf 的手术版：SPKI 之后插 [1]/[2] IMPLICIT BIT STRING —— 钉「v2/v3 可跳过」。
#            手术不改签名字节，所以这张**签名必然无效**：只给解析器用，别拿进链验证。
# ----------------------------------------------------------------

# —— 路径唯一真相：config/paths.conf（tests/paths.sh 的 py 侧镜像，2026-12-27 裁定）——
def _bsh_temp():
    from pathlib import Path
    p = Path(__file__).resolve().parent
    while not (p / "config" / "paths.conf").is_file():
        if p.parent == p:
            raise FileNotFoundError("bshubit root: config/paths.conf not found")
        p = p.parent
    d = ".temp"
    for ln in (p / "config" / "paths.conf").read_text(encoding="utf-8").splitlines():
        ln = ln.strip()
        if ln and not ln.startswith("#") and "=" in ln:
            k, _, v = ln.partition("=")
            if k.strip() == "TEMP_DIR":
                d = v.strip()
    t = p / d
    t.mkdir(parents=True, exist_ok=True)
    return t
_TEMP = _bsh_temp()
import ipaddress
import os
import re
import subprocess
import sys
import datetime as dt

from cryptography import x509
from cryptography.exceptions import UnsupportedAlgorithm
from cryptography.x509.oid import ExtensionOID, NameOID, ObjectIdentifier
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa

# ----------------------------------------------------------------
# 一、一次性测试私钥（PKCS#8 PEM）—— 见文件头判据 1
# ----------------------------------------------------------------

PEM = {
    "rk": """-----BEGIN PRIVATE KEY-----
MIICdgIBADANBgkqhkiG9w0BAQEFAASCAmAwggJcAgEAAoGBAMqYggLBlqGC5z/I
4A7ey6I0pyLKYVfoSOQ6Pv7CoeI13mKEo4HVZV5T2qRSdTLj6z8RafHSeckuvPnY
xEY+n3BMnc2y9ab+jIm/fQrlCsYwe+Gv8nS6qyIkF6CZiquCBAhHUkXC4RU3zZki
hnwdf8aZQsn9vkkCtb3D2Odt7WVrAgMBAAECgYAgu+V9xoOtEvaEQtOY83yZd8Jt
h5+U0Y49ef/Fr/LyFtwYtO+qQa2AQTI5jK0tDNBsv0aL8QMGc4vLHrAP3XxrIdGK
DhK268V5xpSe3JyfMwoBBggYpHHkCzp6try1BVhaoHUW7xmVQ1QRZcbv+Y00pBWv
zjyHKJ5hIlFarvwSWQJBAPa61aSr7aZ5SrzDBJtFHuq2koXAbxz/fnH4CHOgSFaI
67U36kzX6Bey70zeNfPs5HqbH2ynT9OrL+hwC2kWIW8CQQDSNSuoJlrHo1JyYtv5
eMc3n3Kz5jCKGWMFo5KbR7BEFUI3pKJ8VVJuYM4BdMj9wy6tn8Nr7FE6tIqyhCFG
aYXFAkEAt/bMzzCGTOcJK795EtCx4a3piCLYdlWmERIwMw5igWsr3H3pjAw7+Fep
h7XzooGSRjydbKU/pwJwAS5xw5QFrwJAPpPhmT9ByyjNxIu1nMDd3as0BGZEkPgZ
yHX3kQ54ZOxHODVkwcrMrVtYOIrBwvm2Da4ACULis61HlPlMxp9nWQJASoX+GMuD
lBq+tKSNJPcBumKsxexI6LA0G7OBSvbkIy+RqeBGMYTF+H7cWF23HJPBCWJd3Gd4
R003RaUme5RSbw==
-----END PRIVATE KEY-----""",
    "ik": """-----BEGIN PRIVATE KEY-----
MIICeAIBADANBgkqhkiG9w0BAQEFAASCAmIwggJeAgEAAoGBALlWGZylBwN7VZDI
fiprBqaI3LCkXe6+7zWnTygTlNM0syiGN/2Fw7uNGLGdqXXlf4qkWaJxTbWmKmHK
8ckAzvficPcSBJpLOiyufCtULbTdM8R91cY25N8uuSZZnaCB6cNsS4/jffxxzZnB
w2xwq4sTdL3/vQAi8nhuLcmS3eL5AgMBAAECgYEAhI+T1BmpUZE2m078BqT0ZcsA
Zou579i7Sdn4YQbYbNSFzFdr1raFUDFUVz4Yhg33UpfI0MpPtbw7FiVNGOKuJSA9
+kOAriovSfdTs/rl7hzvnPm8HujPLXroM6v05Ee5/6APBLETDQg2ElWrmZvGyi97
BiIu5pDeRzFJoUp+S4ECQQDsR0zG8P63tKR7nOat/cQ8YQtE4vc1jTZJLWcwNfux
n9Y32JJ/pHqjvKhT8t+xR9I1phJQQ2Cv9yRmdAQd11+RAkEAyM5J8+XLXn67Wga4
GptkQZybj1+gq/LTWN5/yDekkehsaPIJxTc3rUUzGPIleio7G1mU7rH/AHxaFtPF
AjVo6QJBAIlllNIDBjwRgayYOtRmwxxRWlo+mX68lRrMmjrAyZIq3kkvWVF8dgyN
Al1+2HGg0C5+WhvucmUhFDu3r0UjHuECQQCW7g7BxofMV78kFIbOYNvDQR3fbsYK
V/KpClvLNp94l9TcMIhNdopfrvKQHnky0IkqrnN10c3UJKNmIvgiB9j5AkBSgIXw
oOBQH+vhsQgs9eCAoACFQKScXVPhEhBvtoIIVrXz6HExwOdz6wfZj+M04ojDClqp
RFJbDBnrq/68ZzIA
-----END PRIVATE KEY-----""",
    "lk": """-----BEGIN PRIVATE KEY-----
MIICdgIBADANBgkqhkiG9w0BAQEFAASCAmAwggJcAgEAAoGBAJchxt6v0wG6S/s1
NFkqFhiicuEOZcXgWw0v0ukU9G53ZGA3zghgz6IbMA/YE3+UwBYcWyUt9bKKxQyB
DN1a7f3djgP0GwuZ1OI1yempNN50uk6tEepnmtIDqVDFR0jT6q2G98JcuP3LF/jF
FEyyTccb+NRMu0ohQGnfmJYHhnzPAgMBAAECgYBUPhSvfox88w51abPTW91TQAIP
J0pdoXC/if/jwrV5ef2ukIy9KNG0R7ljq4s623yzFn1L3TGOo0GxdaHpJU1xEJxQ
gSwB7Wh1hrGPDpBRASIUU3KNAicaTWe1xLEnSrU1iwNHt6NyGlVpMqKiFPki72pg
jHHLgxaLT3uRoeLhcQJBAMl8iR5aV8PPiSNWwMfILEzm0teRClXO7stdk1pkrOqZ
3q1qBkwZA+YMNXp/Z7DmDf+H3oCHXcWr062ztIXrI3kCQQDABY8QHBNnnj5Qv4SR
rkqc6v+eNMZjYT2RNcbDVme3+kSAVtoSm2GBe7jOsym56R1hjnS8u/xpzkWMr/GN
AwiHAkEArpwxTE+ovXXud+Snvrr3wVFMKSp11XU2tqEKoQycWdctBgXbHTmUilnM
QrOEzeYg/XDm32XwWu0UzfTtnhzvqQJAJvT5wVrw1OTV36v7SVMC8DL9CSvL0/22
b+9pE9hD0p+DpkX4mC3N6mcfZ1AR9xXEUDaGmIPLAexHT/OiHemvoQJAGpGxP8ik
FSK9cymVkL9ceB77RNp0vV80HcvpvtvtDJ9tn5Pvp+YcCQjGz/1iHON1HDnkPe5Z
w686dCgRO/nRyw==
-----END PRIVATE KEY-----""",
    # 第四把：sub 的签发键。三把旧键各绑一张证书不够用 —— 「拿错父键」这类缺陷只在
    # **每个 CA 的键都彼此不同**时才暴露（若 sub 复用 ik，验证器错拿 int 的键也照样验过）。
    # 叶子侧（leaf/deep）共用 lk 是安全的：叶子的公钥从不当作验证键用。
    "jk": """-----BEGIN PRIVATE KEY-----
MIICdgIBADANBgkqhkiG9w0BAQEFAASCAmAwggJcAgEAAoGBANnyICbWuHQMWSE9
/WJJTVWNelERHEsi2QldK1joZnJ3h9uCdBXMPPmVzMyqnAaBNH0O5tZhk9ioB9uX
4J0AiEccvJL5PckPhERNBNMkSXf60DSsSXub/ivt+a2XdKkxnWMAPFTo99cwhFKJ
atqsMPviQdsMp25cn6whHtMrk5W5AgMBAAECgYA0fYQQ1pYGHRM6Vlu4WD8v46sZ
6y0NS49KGg5ek1pZJ0CpNXoP5eipk9KHWG/LgULK+9PMviOFgrKhyKpoJcCsLbOu
HUJWUfnPpw3h4Gvt1oD+bT2n5twDxNHaySLw08KkXNkMMHUnkBv0EoI02DMOYOLf
P6p94ZbxhzjBayocAQJBAP/N2hR0h63GiMXRjeon45ik5yBh9i7cgebuD5MYBXYk
VgFT6+Vddh+uKX9a6sWuwk7lQyaeA1bvqf5y9UbAHokCQQDaHNoYSkzcGEXUUA9o
W7yRKH+Hjm2bx1B8P+nfjJ2nscAPsBTH5T7bD/YznFbBJE7KfGFcmgBM18qhqULo
JHGxAkEAoHPq2vHNOT9TA2JSdhHXPSQSpclMtlAyWzvwIP/sTRK1r9eIHDLnqS+B
cBUDNkRMNVixKkPrLFjgdG5/U4WmoQJATYcZ4q5uWYFrOMdoYqDRCwvJIOb4gPm8
2x1gxSxXUac17J2bFV6gE/+9dKTqlWaRdxn1BZRb7PR7OzFN7fQeUQJAItiYFKGe
cybxasEiiCUcrtZQ97K7hlj7AUKK0CPOLjl5AKJp7RmCNLX99g1l27C07FnQxstx
W1ueyKN+EtTttQ==
-----END PRIVATE KEY-----""",
    # 第五把：一张 **EC** 键，只为 `ecint` 服务（判据 2 第三挡：父键不是 rsaEncryption）。
    # 用真键而不是「把某张 RSA 证书的 SPKI 算法 OID 改掉」：改 OID 同时改掉了
    # TBSCertificate，那张证书自己的签名跟着失效，红字里就分不清「键型不对」与
    # 「签名不对」是哪一个在起作用了。
    "ek": """-----BEGIN PRIVATE KEY-----
MIGHAgEAMBMGByqGSM49AgEGCCqGSM49AwEHBG0wawIBAQQgtKbA7LCAHPJS6MqQ
JSsgltiQc9+z8dBfxrLeQwnvf42hRANCAASqbUA1zxUWnYSTic9M59IVHwhr5vc7
efDWAy0FE7Dok2W6b2ah85kr+4lUzt4ctaLjSDNn+e3wyLuIYReLJ4zx
-----END PRIVATE KEY-----""",
}


# ----------------------------------------------------------------
# 二、DER 最小工具：只用于造变体与走位，不做任何判定
# ----------------------------------------------------------------


def dl(n):
    """长形长度用**最少**的字节数。这条不是洁癖：第一版写成 ceil(n/8)，于是 445
    编成了 56 字节的长度域，造出来的 fixture 自己就不是合法 DER —— 非最小编码正是
    本层要判的罪，取证工具不能犯。"""
    if n < 128:
        return bytes([n])
    nb = (n.bit_length() + 7) // 8
    return bytes([0x80 | nb]) + n.to_bytes(nb, "big")


def tlv(tag, val):
    return bytes([tag]) + dl(len(val)) + val


def walk(buf, off):
    """→ (tag, hdr, voff, vlen, next)。hdr 含 tag 与长度两截。"""
    c = buf[off]
    p = off + 1
    if (c & 31) == 31:
        while buf[p] & 0x80:
            p += 1
        p += 1
    lb = buf[p]
    p += 1
    if lb < 128:
        n = lb
    else:
        nb = lb & 127
        n = int.from_bytes(buf[p:p + nb], "big")
        p += nb
    return c, p - off, p, n, p + n


def children(buf, voff, vend):
    out, p = [], voff
    while p < vend:
        node = walk(buf, p)
        out.append(node)
        p = node[4]
    return out


def noff(node):
    """节点起点（含头部）。walk() 不回 off，减回头部长度即是。"""
    return node[2] - node[1]


def val(buf, node):
    return buf[node[2]:node[2] + node[3]]


def span(buf, node):
    return buf[noff(node):node[4]]


def bit_body(buf, node):
    """BIT STRING 值域里跳过首字节（unused bits）再走孩子。
    直接 only() 会把那 0x00 当 tag 读，走出来的是一堆假节点 —— 本层判据 8 收的正是它。"""
    return children(buf, node[2] + 1, node[2] + node[3])


def only(buf, node):
    """constructed 节点的唯一孩子（AlgorithmIdentifier 里那个 OID 就是这么取的）。"""
    return children(buf, node[2], node[2] + node[3])[0]


def top_children(buf):
    """整张证书（外层 SEQUENCE）的直接孩子，并核对它们**恰好铺满**值域 —— 铺不满就是
    本脚本自己造的 fixture 有问题，往后所有偏移报告都不可信。"""
    tag, _, voff, vlen, nxt = walk(buf, 0)
    assert tag == 0x30 and nxt == len(buf), "外层不是恰好铺满的 SEQUENCE"
    kids = children(buf, voff, nxt)
    assert kids[-1][4] == nxt, "外层孩子没铺满值域"
    return kids


def rebuild(buf, ntbs):
    """换掉 TBSCertificate 必须**整张重编**：外层 SEQUENCE 的长度字段跟着变，
    只替换内容会造出一张自相矛盾的证书（长度说 416、实际 411）。"""
    top = top_children(buf)
    return tlv(0x30, ntbs + b"".join(span(buf, n) for n in top[1:]))


def without_version(buf):
    """抹掉 TBSCertificate 开头的 [0] EXPLICIT Version ⇒ 一张真 v1 证书。"""
    tbs = top_children(buf)[0]
    body = children(buf, tbs[2], tbs[2] + tbs[3])
    assert body[0][0] == 0xA0
    return rebuild(buf, tlv(0x30, b"".join(span(buf, n) for n in body[1:])))


def with_uids(buf):
    """在 SPKI 之后插入 issuerUniqueID[1] 与 subjectUniqueID[2]（IMPLICIT BIT STRING）。"""
    tbs = top_children(buf)[0]
    body = children(buf, tbs[2], tbs[2] + tbs[3])
    has_ver = body[0][0] == 0xA0
    spki_idx = 6 if has_ver else 5
    parts = []
    for node in body:
        parts.append(span(buf, node))
        if node is body[spki_idx]:
            parts.append(tlv(0x81, bytes([0x00]) + bytes([0xAB] * 8)))
            parts.append(tlv(0x82, bytes([0x07]) + bytes([0xCD] * 8)))
    return rebuild(buf, tlv(0x30, b"".join(parts)))


# ----------------------------------------------------------------
# 三、证书工厂
# ----------------------------------------------------------------


def sk(n):
    return serialization.load_pem_private_key(PEM[n].encode(), password=None)


def cn(*names):
    return x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, s) for s in names])


def utc(s):
    return dt.datetime.strptime(s, "%Y%m%d%H%M%SZ").replace(tzinfo=dt.timezone.utc)


BC_CA1 = (x509.BasicConstraints(ca=True, path_length=1), True)
BC_CA0 = (x509.BasicConstraints(ca=True, path_length=0), True)
BC_LEAF = (x509.BasicConstraints(ca=False, path_length=None), True)
KEY_CERT_SIGN = (x509.KeyUsage(digital_signature=False, content_commitment=False,
                               key_encipherment=False, data_encipherment=False,
                               key_agreement=False, key_cert_sign=True, crl_sign=True,
                               encipher_only=False, decipher_only=False), True)
EKU_SERVER = (x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.SERVER_AUTH]), True)
UNKNOWN_OID = ObjectIdentifier("1.3.6.1.4.1.99999.1.1")
UNKNOWN_EXT = (x509.UnrecognizedExtension(UNKNOWN_OID, bytes([0x82, 0x01]) + bytes(range(256))), False)
UNKNOWN_CRIT = (x509.UnrecognizedExtension(UNKNOWN_OID, bytes([0x05, 0x00])), True)


def cert(subject, issuer, nb, na, serial, signkey, exts, pub=None, algo=None):
    b = (x509.CertificateBuilder().subject_name(subject).issuer_name(issuer)
         .public_key(pub if pub is not None else signkey.public_key())
         .serial_number(serial).not_valid_before(utc(nb)).not_valid_after(utc(na)))
    for value, crit in exts:
        b = b.add_extension(value, critical=crit)
    return b.sign(signkey, algo if algo is not None else hashes.SHA256())


def der(c):
    return c.public_bytes(serialization.Encoding.DER)


def build(skip_sha1=False):
    rk, ik, lk = sk("rk"), sk("ik"), sk("lk")
    rn, inm, ln = cn("Bshu Test Root"), cn("Bshu Test Intermediate"), cn("Bshu Test Leaf")
    san = x509.SubjectAlternativeName([
        x509.DNSName("example.com"), x509.DNSName("*.example.org"),
        x509.DNSName("www.example.com"), x509.IPAddress(ipaddress.IPv4Address("127.0.0.1")),
        x509.RFC822Name("ops@example.com")])
    fx = {
        "root": der(cert(rn, rn, "20160101000000Z", "21260101000000Z", 1, rk,
                         [BC_CA1, KEY_CERT_SIGN,
                          (x509.SubjectKeyIdentifier.from_public_key(rk.public_key()), False)])),
        "int": der(cert(inm, rn, "20200101000000Z", "20360101000000Z", 2, rk,
                        [BC_CA0, KEY_CERT_SIGN,
                         (x509.SubjectKeyIdentifier.from_public_key(ik.public_key()), False),
                         (x509.AuthorityKeyIdentifier.from_issuer_public_key(rk.public_key()), False)],
                        pub=ik.public_key())),
        "leaf": der(cert(ln, inm, "20240229123456Z", "20350630235959Z", 0xFF80, ik,
                         [BC_LEAF, EKU_SERVER, (san, False), UNKNOWN_EXT,
                          (x509.SubjectKeyIdentifier.from_public_key(lk.public_key()), False),
                          (x509.AuthorityKeyIdentifier.from_issuer_public_key(ik.public_key()), False)],
                         pub=lk.public_key())),
        "plain": without_version(der(cert(cn("Bshu Plain"), cn("Bshu Plain"), "20240101000000Z",
                                                   "21240101000000Z", 3, lk, []))),
        "gtime": der(cert(cn("Bshu Long"), cn("Bshu Long"), "20240101000000Z",
                          "20510101000000Z", 4, lk, [BC_CA0])),
        "unk": der(cert(ln, inm, "20240101000000Z", "20350101000000Z", 5, ik,
                        [UNKNOWN_CRIT], pub=lk.public_key())),
        # 两个 CN 的同类型属性：hub_x509_name_attr 的 want_idx 只有在这种名字上才走得到
        "two": der(cert(cn("first.example.com", "second.example.com"), cn("Bshu Two"),
                        "20240101000000Z", "20350101000000Z", 6, lk, [BC_CA0])),
    }
    fx["uid"] = with_uids(fx["leaf"])
    # 前缀通配 + 尾随点的 dNSName：CA/B 不许这样发，openssl 却照收 —— #15 的差异考卷就长在这
    fx["wcpre"] = der(cert(ln, inm, "20240101000000Z", "20350101000000Z", 7, ik,
                           [BC_LEAF, EKU_SERVER,
                            (x509.SubjectAlternativeName([
                                x509.DNSName("*oo.example.org"),
                                x509.DNSName("trailing.example.net.")]), False)],
                           pub=lk.public_key()))
    # 通配符的三种非法形态 + 两条长度上限的**可判别对**。为什么要专门一张证书装这些：
    # 判据 2/3/4 里「`a*.example.com` 不合法」这类主张，光测「不匹配」是白测（ openssl 也
    # 说不匹配的那些格没有区分力）；`n253` 与 `n253+"x"` 这一对才钉得住「超限不截断」——
    # 任何截断实现都会在 254 那条上判成匹配，于是当场红。同理 `b*63` 与 `b*64`。
    n253 = n253_name()
    fx["hmm"] = der(cert(cn("Bshu Hmm"), inm, "20240101000000Z", "20350101000000Z", 8, ik,
                         [BC_LEAF,
                          (x509.SubjectAlternativeName([
                              x509.DNSName("a*.example.com"), x509.DNSName("example.*"),
                              x509.DNSName("*.*"), x509.DNSName("*example.com"),
                              x509.DNSName("_dmarc.example.com"),
                              x509.DNSName(n253),
                              x509.DNSName("b" * 63 + ".example.com"),
                              x509.IPAddress(ipaddress.IPv4Address("10.0.0.1"))]), False)],
                         pub=lk.public_key()))
    # ---- 链验证（#17 / hub_chain.bs）用的三级链与两个反例 ----
    # sub 的两个 deliberate 选择：① **不带 KeyUsage** —— 判据 6 主张「KU 缺失 = 不判」，
    #   这张就是那条主张的可判别格（把它当成「没置位」的实现会在这里判失败）；
    #   ② pathlen **不限**（BC 里没有那个 INTEGER）—— 判据 5 的缺省分支。
    # 有效期拉到 2124：过期场景一律由 now 挑动，不让 sub/deep 自己到期。
    sn, dn = cn("Bshu Test Sub"), cn("Bshu Test Deep")
    jk = sk("jk")
    fx["sub"] = der(cert(sn, inm, "20240101000000Z", "21240101000000Z", 9, ik,
                         [(x509.BasicConstraints(ca=True, path_length=None), True),
                          (x509.SubjectAlternativeName([x509.DNSName("sub.example.com")]), False),
                          (x509.SubjectKeyIdentifier.from_public_key(jk.public_key()), False),
                          (x509.AuthorityKeyIdentifier.from_issuer_public_key(ik.public_key()), False)],
                         pub=jk.public_key()))
    fx["deep"] = der(cert(dn, sn, "20240101000000Z", "21240101000000Z", 10, jk,
                          [BC_LEAF, EKU_SERVER,
                           (x509.SubjectAlternativeName([x509.DNSName("deep.example.com")]), False)],
                          pub=lk.public_key()))
    # ncint：**与 int 同名同键，但 cA=FALSE**，由 root 签。它是「链上第 2 张不是 CA」这一格
    # 的唯一构造方式：换一个名字的证书会在 link 那一步就拒掉，测不到 parent_ok 的 CA 分支。
    # 与 int 同键也让「拿父键验签」这条路径在两种 BC 取值下走的是同一段代码。
    fx["ncint"] = der(cert(inm, rn, "20200101000000Z", "20360101000000Z", 11, rk,
                           [BC_LEAF, KEY_CERT_SIGN], pub=ik.public_key()))
    # sha1leaf：与 leaf 同形状，但**签名用 SHA-1**。判据 2 主张「白名单之外回 -89，
    # 不与验签失败混档」。openssl 3.0 在默认安全级也拒 SHA-1 签名（理由不同：它按
    # 「不安全」判，我们按「本层不支持」判），所以这一格 pass/fail 与基准一致，
    # 只有返回码是本层主张。
    # ★cryptography ≥42（OpenSSL 3 策略）直接拒绝用 SHA-1 签证书
    #   （UnsupportedAlgorithm: Hash algorithm "sha1" not supported for signatures）。
    #   `--pem-out` 只落 root/int/leaf 给 openssl s_server 用，与本张无关，故允许
    #   跳过；其余用途（--emit / chain / report）必须照旧剖红 —— 静默少一张 fixture
    #   等于悄悄降掉 crypto_chain 的一格覆盖。
    try:
        fx["sha1leaf"] = der(cert(ln, inm, "20240101000000Z", "20350630235959Z", 12, ik,
                                  [BC_LEAF, EKU_SERVER,
                                   (x509.SubjectAlternativeName([x509.DNSName("example.com")]), False)],
                                  pub=lk.public_key(), algo=hashes.SHA1()))
    except UnsupportedAlgorithm:
        if not skip_sha1:
            raise
        print("WARN: 本机 cryptography 不支持 SHA-1 签名，--pem-out 跳过 sha1leaf",
              file=sys.stderr)
    # ecint：**与 int 同名**（issuer→leaf 的 link 那一步照样过）但公钥是 EC，仍由 root 正常
    # 签发。判据 2 的第三挡：两处算法标识一致且在白名单里，可父键不是 rsaEncryption ⇒
    # 拿不到 RSA 键，why=SPKI 而不是 SIG。为什么不用「把某张 RSA 证书的 SPKI OID 改掉」的
    # 办法造：改 OID 会连 TBSCertificate 一起改，那张证书自己的签名跟着失效，红字就分不清
    # 是键型挡还是验签挡在起作用。用真键（PEM["ek"]）签一张干净的，是唯一干净的构造。
    fx["ecint"] = der(cert(inm, rn, "20200101000000Z", "20360101000000Z", 13, rk,
                           [BC_CA0, KEY_CERT_SIGN],
                           pub=sk("ek").public_key()))
    # wrongint：**与 int 同名、形状全对（v3 + CA + keyCertSign），只是公钥换成了 sub 的那把**。
    # 于是链 [leaf, wrongint] 是唯一能钉住 CHAIN_WHY_SIG 的构造：link 过（名字 DER 全等）、
    # parent_ok 过、算法白名单过，只有「用父键验子证书签名」这一步必须红。若把它换成 EC 键
    # （ecint），同一格会在更早的「拿不到 RSA 键」处停下，验签那条分支反而永远走不到 ——
    # 这两张证书是一对**可判别**的反例，缺一个就有一段代码没人问过它。
    fx["wrongint"] = der(cert(inm, rn, "20200101000000Z", "20360101000000Z", 14, rk,
                              [BC_CA0, KEY_CERT_SIGN], pub=jk.public_key()))
    # noeku：leaf 去掉 EKU 的那一版（SAN、KU、BC 一律照旧）。判据 6 主张「EKU 缺失 = 不判」，
    # 于是整条链仍然通过；而 host 用 example.com，避开 hmm 那些带下划线/超长名字 ——
    # 那一格要钉的是 EKU 缺失，不是主机名，两件事不许混在同一行红字里。
    fx["noeku"] = der(cert(ln, inm, "20240229123456Z", "20350630235959Z", 15, ik,
                           [BC_LEAF,
                            (x509.SubjectAlternativeName([x509.DNSName("example.com")]), False)],
                           pub=lk.public_key()))
    return fx


def n253_name():
    """恰好 253 字符、每标签 ≤ 63 的 DNS 名字（判据 4 的上限本身要能取到匹配）。"""
    lab = "a" * 61
    for t in range(1, 62):
        s = ".".join([lab, lab, lab, "c" * t, "example.com"])
        if len(s) == 253:
            return s
    raise SystemExit("构造不出 253 字符的名字")


# ----------------------------------------------------------------
# 四、走法报告
# ----------------------------------------------------------------


def iso_epoch(s):
    """UTCTime(13) 与 GeneralizedTime(15) 都按 RFC 5280 的世纪规则折成 UTC 秒。"""
    if len(s) == 13:
        y2 = int(s[:2])
        y, rest = y2 + (1900 if y2 >= 50 else 2000), s[2:]
    else:
        y, rest = int(s[:4]), s[4:]
    mo, d, h, mi, se = (int(rest[i:i + 2]) for i in (0, 2, 4, 6, 8))
    return int(dt.datetime(y, mo, d, h, mi, se, tzinfo=dt.timezone.utc).timestamp())


def tbs_body(buf):
    """TBSCertificate 的直接孩子清单（三个表函数都要用它，走法只允许有一份）。"""
    tbs = top_children(buf)[0]
    return children(buf, tbs[2], tbs[2] + tbs[3])


def ext_seq(buf):
    """[3] EXPLICIT Extensions 里面那个 SEQUENCE 的**值域**；无扩展回 None。
    hub_x509 的 ext_off/ext_len 存的就是这里，两边必须同一口径。"""
    blk = [n for n in tbs_body(buf) if n[0] == 0xA3]
    if not blk:
        return None
    return only(buf, blk[0])


def ext_table(buf):
    """extensions 的逐条走法：`oid:critical:extnValue值域off,len`。
    off/len 是 #15/#17 的落点（它们要直接进那段字节里再走一层），只报长度不够。"""
    seq = ext_seq(buf)
    if seq is None:
        return "(空)"
    out = []
    for e in children(buf, seq[2], seq[2] + seq[3]):
        kids = children(buf, e[2], e[2] + e[3])
        oid = val(buf, kids[0]).hex()
        crit = 0
        if len(kids) > 1 and kids[1][0] == 0x01:
            # **原始字节**（0xFF / 0x00）：hub_x509_find_ext 把 DER 里那一位原样交回调用方，
            # 不归一。本层另外还主张「非 00/FF 即罪」（openssl 把 01 也当 true），
            # 那条严格性在 mbool01 的 rc 上钉，见门禁 selfclaim。
            crit = val(buf, kids[1])[0]
        out.append("%s:%d:%d,%d" % (oid, crit, kids[-1][2], kids[-1][3]))
    return ",".join(out)


OID_SAN = "551d11"
OID_RSAPUB = "2a864886f70d010101"     # 1.2.840.113549.1.1.1 = rsaEncryption，与 hub_x509 的 X509_OID_RSA 同一条


def gn_table(buf):
    """SAN 里的 generalName 逐条：`tag:长度:十六进制`。#15（主机名匹配）的期望值出处。"""
    seq = ext_seq(buf)
    if seq is None:
        return "(无)"
    for e in children(buf, seq[2], seq[2] + seq[3]):
        kids = children(buf, e[2], e[2] + e[3])
        if val(buf, kids[0]).hex() != OID_SAN:
            continue
        gns = only(buf, kids[-1])                    # extn OCTET STRING 里的 GeneralNames
        return ",".join("%d:%d:%s" % (n[0], n[3], val(buf, n).hex())
                        for n in children(buf, gns[2], gns[2] + gns[3]))
    return "(无)"


OID_CN = "550403"


def name_bytes(buf, node):
    """一个 Name 里所有 CN 属性值（按出现顺序），报成 `长度:十六进制`。
    hub_x509_name_attr 逐条取的就是这些字节。"""
    out = []
    for rdn in children(buf, node[2], node[2] + node[3]):
        for ava in children(buf, rdn[2], rdn[2] + rdn[3]):
            kids = children(buf, ava[2], ava[2] + ava[3])
            if val(buf, kids[0]).hex() != OID_CN:
                continue
            out.append("%d:%s" % (kids[1][3], val(buf, kids[1]).hex()))
    return ",".join(out) if out else "(无)"


def name_pair(buf):
    body = tbs_body(buf)
    i = 1 if body[0][0] == 0xA0 else 0
    return name_bytes(buf, body[i + 2]), name_bytes(buf, body[i + 4])


def name_table(buf):
    iss, sub = name_pair(buf)
    return "iss=%s sub=%s" % (iss, sub)


def rsa_pub_parts(buf):
    body = tbs_body(buf)
    i = 1 if body[0][0] == 0xA0 else 0
    spki = body[i + 5]
    kid = children(buf, spki[2], spki[2] + spki[3])
    inner = bit_body(buf, kid[1])[0]                 # BIT STRING 里的 RSAPublicKey
    ns = children(buf, inner[2], inner[2] + inner[3])
    n = int.from_bytes(val(buf, ns[0])[1:], "big")   # 去掉 INTEGER 的符号前导零
    return n, ns[0][3], ns[1][3], val(buf, ns[1])


def rsa_pub_table(buf):
    n, nlen, elen, e = rsa_pub_parts(buf)
    return "nbits=%d nlen=%d elen=%d e=%d" % (n.bit_length(), nlen, elen, int.from_bytes(e, "big"))


def spki_alg(buf):
    """SubjectPublicKeyInfo.AlgorithmIdentifier 的 OID **值域字节**（不认标签就等于没读）。
    回 None 表示这一层压根读不出来 —— 那是 DER 走法本身错了，不是「算法不认识」。"""
    body = tbs_body(buf)
    i = 1 if body[0][0] == 0xA0 else 0
    spki = body[i + 5]
    kid = children(buf, spki[2], spki[2] + spki[3])
    alg = children(buf, kid[0][2], kid[0][2] + kid[0][3])
    return val(buf, alg[0]).hex()


def pub_gate(buf):
    """**考卷版**：只含 hub_x509_pubkey_rsa 之后公开接口报得出的两件事
    （hub_rsa_pub_bits 去前导零数位、hub_rsa_pub_k 拿存储字节数）。指数没有取值接口
    —— 本层不外露 e，考卷里自然也不出现，免得门禁为了对答案去私啃 DER 布局。

    非 RSA 的样本回 `norsa=<OID>`：链考卷里有一张 EC 中间证书（`ecint`，专门用来把
    「拿不到 RSA 键」与「验签失败」分成两档），而这张函数对**每个** fixture 都要跑一遍。
    让它在这里炸等于让一张新增的链样本弄坏整个 --emit；让它回空串则等于把「本层对外报
    null」这条主张悄悄写成一条谁都验不了的期望值。报出 OID 是唯一两者都不是的写法。

    nlen 取的是**量值长度**（⌈bits/8⌉），不是 DER 里那位的字节数：后者带 DER INTEGER 的
    符号前导零，1024 位模数会报 129。本层 `hub_rsa_pub_k` 的那个数同时是 PKCS#1 的 k，
    必须是 128 —— 见 hub_rsa.bs 判据 7。这两个长度以前在这张考卷上是同一个值，改开的
    那一刀就是这里。"""
    if spki_alg(buf) != OID_RSAPUB:
        return "norsa=%s" % spki_alg(buf)
    n, nlen, _, _ = rsa_pub_parts(buf)
    return "nbits=%d nlen=%d" % (n.bit_length(), (n.bit_length() + 7) // 8)


# hub_x509_find_ext 考卷的固定查询顺序：门禁与这里必须一模一样，改一处就要改另一处
KNOWNS = ["551d13", "551d0f", "551d11", "551d25", "551d23", "551d0e",
          "2b06010401868d1f0101"]


def fnd_gate(buf):
    """按 KNOWNS 顺序逐条 find_ext：命中报 `extnValue的off,len,crit原始字节`，未命中报 `-`。
    crit 与 EXT 表同口径（原样，不归一）。"""
    cells = []
    seq = ext_seq(buf)
    for oid in KNOWNS:
        hit = "-"
        if seq is not None:
            for e in children(buf, seq[2], seq[2] + seq[3]):
                kids = children(buf, e[2], e[2] + e[3])
                if val(buf, kids[0]).hex() != oid:
                    continue
                crit = 0
                for k in kids[1:-1]:
                    if k[0] == 0x01:
                        crit = val(buf, k)[0]
                hit = "%d,%d,%d" % (kids[-1][2], kids[-1][3], crit)
        cells.append(hit)
    return "|".join(cells)


# ----------------------------------------------------------------
# 四-b、主机名判决考卷（#15 / hub_host.bs）
#     基准 = `openssl x509 -checkhost`（X509_check_host 的命令行出口）。**默认全盘照抄它的
#     判决**，只有在 hub_host.bs 判据里明文主张不同之处才允许覆盖，且覆盖必须写理由 ——
#     脚本会反过来查：标了覆盖却和 openssl 一致，就是这张考卷在撒谎，当场炸。
#     于是三件事同时成立：考卷不是手抄的、差异是登记过的、差异缩不缩都由脚本说了算。
# ----------------------------------------------------------------
HN_HOSTS = ["example.com", "EXAMPLE.COM", "www.example.com", "a.b.example.com",
            "foo.example.org", "example.org", "*.example.org", "oo.example.org",
            "a.b.example.org", "o.example.org", "example.com.", "127.0.0.1",
            "10.0.0.1", "010.0.0.1", "::1", "ops@example.com", "not.example.com",
            "first.example.com", "trailing.example.net", "*oo.example.org"]

# hmm 专用：三种非法通配形态（`a*`、`example.*`、`*.*`、`*example.com`）各配一条
# 「按它的字面形态本会匹配」的参考身份；两对长度可判别格（253/254、63/64）钉「超限不截断」；
# 一条带下划线的名字钉「`_` 是合法字符」（openssl 侧同一个答案，才不算自说自话）；
# 两条 IPv4（`10.0.0.1` 与八进制的 `010.0.0.1`）钉 iPAddress 比对与前导零。
HN2_HOSTS = ["ax.example.com", "a.example.com", ".example.com", "example.com",
             "example.zz", "x.y", "x.*", "*.example.com", "b*.example.com",
             "_dmarc.example.com", "10.0.0.1", "010.0.0.1",
             n253_name(), n253_name() + "x",
             "b" * 63 + ".example.com", "b" * 64 + ".example.com"]

# key = "<证书>:<host>"，value = (本层判决, 判据出处)。**只允许登记与 openssl 判决确实不同
# 的那些**（相同的理由不同不算差异，脚本会当场炸掉那种假登记）。
HN_SPEC = {
    "leaf:*.example.org": (0, "判据2：参考身份里的 * 不当事名比"),
    "leaf:127.0.0.1": (1, "判据5：host 是 IP 字面量就比 iPAddress；openssl 的 -checkhost 压根不看 iPAddress（那是 -checkip）"),
    "leaf:example.com.": (1, "判据4：调用方递进来的根点剥掉再判（CA/B 签发的名字一律不带根点）"),
    "two:first.example.com": (0, "判据1：没有 SAN 就不匹配，绝不回落 CN"),
    "wcpre:foo.example.org": (0, "判据2：`*oo.example.org` 这种前缀通配 CA/B 不许发"),
    "wcpre:oo.example.org": (0, "判据2：同上"),
    "wcpre:*oo.example.org": (0, "判据2：参考身份里的 * 一律不匹配"),
    "hmm:ax.example.com": (0, "判据2：`a*.example.com` 是部分通配，CA/B 与 RFC 6125 都不认"),
    "hmm:a.example.com": (0, "判据2：同上，且 openssl 连 `*` 匹配零字符也放行"),
    "hmm:.example.com": (0, "判据3：前导点是空标签，参考身份直接判死"),
    "hmm:10.0.0.1": (1, "判据5：同 leaf:127.0.0.1，-checkhost 不看 iPAddress"),
}

# 只有这几张进主机名考卷：leaf 是形状齐全的正例、two 钉「无 SAN 也不回落 CN」、
# wcpre 钉「证书侧的畸形名字」、hmm 钉「非法通配形态与长度上限」、root 钉「无 SAN 且 CN 不是名字」。
# uid 与 leaf 同源（手术后 SAN 一模一样），再考一遍只会多七次 openssl 调用，不增加覆盖。
HN_MATRIX = (("hmm", HN2_HOSTS), ("leaf", HN_HOSTS), ("root", HN_HOSTS),
             ("two", HN_HOSTS), ("wcpre", HN_HOSTS))


def ossl_checkhost(buf, host):
    """openssl 的态度：1 匹配 / 0 不匹配。

    **判决不在退出码里** —— `openssl x509 -checkhost` 无论配不配都返回 0，只在 stdout 里
    写 `does match` / `does NOT match`（实测：两个分支的 rc 都是 0）。所以这里只认这两句
    原文，认不出来就炸：openssl 改了措辞会把考卷生成卡住，而不是悄悄把基准翻成一边倒。
    """
    open(str(_TEMP / "pki_hn.der"), "wb").write(buf)
    r = subprocess.run(["openssl", "x509", "-inform", "DER", "-noout",
                        "-checkhost", host, "-in", str(_TEMP / "pki_hn.der")],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode != 0:
        raise SystemExit("openssl -checkhost %s rc=%d: %s"
                         % (host, r.returncode, r.stderr.strip()[:160]))
    if "does NOT match certificate" in r.stdout:
        return 0
    if "does match certificate" in r.stdout:
        return 1
    raise SystemExit("openssl -checkhost %s 的 stdout 里没有可认的判决：%r / %r"
                     % (host, r.stdout[:160], r.stderr[:160]))


def hn_gate(tag, buf, hosts):
    """报成两串：`0101…`（与 hosts 同序的判决位）与 `i,i…`（被覆盖的下标）。"""
    bits, selfs, bogus = [], [], []
    for i, host in enumerate(hosts):
        ov = ossl_checkhost(buf, host)
        key = "%s:%s" % (tag, host)
        if key in HN_SPEC:
            want, _why = HN_SPEC[key]
            if want == ov:
                bogus.append(key)
                want = ov
            else:
                selfs.append(str(i))
        else:
            want = ov
        bits.append("1" if want else "0")
    if bogus:
        raise SystemExit("以下覆盖登记与 openssl 判决一致，是假登记（本层主张的差异并没有发生）："
                         + " ".join(bogus))
    return "".join(bits), ",".join(selfs)


def check_hn_spec():
    """HN_SPEC 里每一条都必须真的落在矩阵某一格里。写错证书名、或把 host 改了一个字母
    而忘了改登记，都会让那条差异**静默失效**（登记还在、判决位却再也不会被覆盖），
    所以在这里当场炸，而不是留给下次重跑。"""
    cells = set()
    for tag, hosts in HN_MATRIX:
        for h in hosts:
            cells.add("%s:%s" % (tag, h))
    dead = [k for k in sorted(HN_SPEC) if k not in cells]
    if dead:
        raise SystemExit("以下 HN_SPEC 登记指向矩阵里不存在的格子（拼错了或那张证书已不考这个 host）："
                         + " ".join(dead))


def fields(buf):
    """把一张证书走成 hub_x509 视图的**同序**字典。

    门禁与取证共用这一条字段顺序（`EXP` 行），于是「期望」是一整行字符串而不是十几个
    分散的相等判据：视图加字段、改字段时本脚本当场跟着变，不会出现「代码改了考卷没改」。
    """
    outer = top_children(buf)
    tbs, algtop, sigtop = outer[0], outer[1], outer[2]
    body = children(buf, tbs[2], tbs[2] + tbs[3])
    ver = 1
    i = 0
    if body[0][0] == 0xA0:
        ver = val(buf, only(buf, body[0]))[0] + 1
        i = 1
    ser, salg, iss, vald, sub, spki = body[i:i + 6]
    vd = children(buf, vald[2], vald[2] + vald[3])
    nb, na = val(buf, vd[0]).decode(), val(buf, vd[1]).decode()
    kid = children(buf, spki[2], spki[2] + spki[3])
    koid, kbits = only(buf, kid[0]), kid[1]
    ext = [n for n in body if n[0] == 0xA3]
    eoff, elen, en = -1, 0, 0
    if ext:
        seq = only(buf, ext[0])
        eoff, elen = seq[2], seq[3]
        en = len(children(buf, seq[2], seq[2] + seq[3]))
    aoid = only(buf, algtop)
    return {
        # tbs 是这张表里**唯一**含头的区间：RFC 5280 §4.1 的 signatureValue 签的是
        # TBSCertificate 的完整 DER 编码（tag + 长度 + 值），hub_x509 判据 12 因此把
        # tbs_off/tbs_len 定成 [节点起点, 兄弟起点)。别的字段仍是 (voff, vlen)。
        "tbs": (noff(tbs), tbs[4] - noff(tbs)), "ver": ver,
        "ser": (ser[2], ser[3]), "serhex": val(buf, ser).hex(),
        "salg": (only(buf, salg)[2], only(buf, salg)[3]),
        "salghex": val(buf, only(buf, salg)).hex(),
        "iss": (iss[2], iss[3]), "sub": (sub[2], sub[3]),
        "nb": (iso_epoch(nb), nb), "na": (iso_epoch(na), na),
        "spki": (spki[2], spki[3]),
        "kalg": (koid[2], koid[3]), "kalg_hex": val(buf, koid).hex(),
        "key": (kbits[2] + 1, kbits[3] - 1),
        "key_bits": (kbits[3] - 1) * 8 - buf[kbits[2]],
        "ext": (eoff, elen, en),
        "aalg": (aoid[2], aoid[3]), "aalg_hex": val(buf, aoid).hex(),
        "sig": (sigtop[2] + 1, sigtop[3] - 1),
        "n": len(buf),
    }


def exp_line(tag, buf):
    """视图字段的**单行**口径 —— 门禁里 `eq(tag, got, want)` 直接比这一整行。"""
    f = fields(buf)
    return ("%s|tbs=%d,%d|ver=%d|ser=%d,%d|salg=%d,%d|iss=%d,%d|sub=%d,%d|nb=%d|na=%d"
            "|spki=%d,%d|kalg=%d,%d|key=%d,%d,%d|ext=%d,%d,%d|aalg=%d,%d|sig=%d,%d|n=%d" % (
                tag,
                f["tbs"][0], f["tbs"][1], f["ver"],
                f["ser"][0], f["ser"][1],
                f["salg"][0], f["salg"][1],
                f["iss"][0], f["iss"][1], f["sub"][0], f["sub"][1],
                f["nb"][0], f["na"][0],
                f["spki"][0], f["spki"][1],
                f["kalg"][0], f["kalg"][1],
                f["key"][0], f["key"][1], f["key_bits"],
                f["ext"][0], f["ext"][1], f["ext"][2],
                f["aalg"][0], f["aalg"][1],
                f["sig"][0], f["sig"][1], f["n"]))


def report(tag, buf):
    """人读的那一行：字段顺序与 exp_line 一致，另外把 OID/序列号/时间的**原文**也报出来
    （视图里没有它们，但 #15/#17 要用，出问题时需要能一眼看出是哪张证书）。"""
    f = fields(buf)
    print(exp_line(tag, buf))
    print("%s RAW ser=%s salg=%s aalg=%s kalg=%s nb=%s na=%s" % (
        tag, f["serhex"], f["salghex"], f["aalg_hex"], f["kalg_hex"], f["nb"][1], f["na"][1]))
    print("EXT %s %s" % (tag, ext_table(buf)))
    print("GN %s %s" % (tag, gn_table(buf)))
    print("NAM %s %s" % (tag, name_table(buf)))
    print("PUB %s %s" % (tag, rsa_pub_table(buf)))


def verify_with_openssl(tag, buf):
    """把 report() 依赖的同一套 walk 与 `openssl asn1parse` 逐节点对偏移（文件头判据 2）。"""
    open(str(_TEMP / "pki_verify.der"), "wb").write(buf)
    r = subprocess.run(["openssl", "asn1parse", "-inform", "DER", "-in", str(_TEMP / "pki_verify.der")],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode != 0:
        raise SystemExit("%s: openssl 拒收这张 fixture：%s" % (tag, r.stderr.strip()[:200]))
    n = 0
    for line in r.stdout.splitlines():
        m = re.match(r"\s*(\d+):d=\d+\s+hl=\s*(\d+)\s+l=\s*(\d+)", line)
        if not m:
            continue
        off, hl, ln = (int(x) for x in m.groups())
        _, myh, _, myl, myn = walk(buf, off)
        if myh != hl or myl != ln or myn != off + hl + ln:
            raise SystemExit("%s: 第 %d 字节 openssl 说 hl=%d l=%d，本脚本说 hl=%d l=%d"
                             % (tag, off, hl, ln, myh, myl))
        n += 1
    if n < 5:
        raise SystemExit("%s: openssl 只走出 %d 个节点，fixture 可疑" % (tag, n))


# ----------------------------------------------------------------
# 五、破坏样本：钉「形状合法但本层不收」与「结构不合法」两类的分界
#     rc 是**我在 hub_x509 判据里写下的那个码**，不是本脚本算出来的：本脚本只负责把字节
#     改成那个形状，并顺手报出 openssl 的态度。ossl=accept 的那些就是本层**独立主张**的
#     严格性（同 crypto_asn1 的 selfclaim 口径）—— 将来有人想放宽，得先解释为什么 openssl
#     的宽松可以变成我们的正确。
# ----------------------------------------------------------------


def patch(buf, off, byte):
    b = bytearray(buf)
    b[off] = byte
    return bytes(b)


def ossl_verdict(buf):
    """openssl 收不收：accept / reject。只作证据标注，不参与判定。"""
    open(str(_TEMP / "pki_mut.der"), "wb").write(buf)
    r = subprocess.run(["openssl", "asn1parse", "-inform", "DER", "-in", str(_TEMP / "pki_mut.der")],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    return "accept" if r.returncode == 0 else "reject"


def ext_node_of(buf, oid_hex):
    seq = ext_seq(buf)
    for e in children(buf, seq[2], seq[2] + seq[3]):
        kids = children(buf, e[2], e[2] + e[3])
        if val(buf, kids[0]).hex() == oid_hex:
            return e, kids
    raise SystemExit("fixture 里没有扩展 %s，破坏样本无从下手" % oid_hex)


def outer_rebuild(buf, kids):
    return tlv(0x30, b"".join(kids))


def tbs_rebuild(buf, kids):
    tbs = top_children(buf)[0]
    return rebuild(buf, tlv(0x30, b"".join(kids)))


def san_rebuild(leaf, new_octet):
    """换掉 SAN 那条 Extension 的 extnValue，其余字节与顺序一律不动，再重编各层长度。
    只改这一处的意义：让「SAN 体坏了」成为**唯一**变量，parse 仍必须放行（判据 5：
    parse 不打开扩展体），于是拦住点必然落在 hub_host_verify。"""
    e, kids = ext_node_of(leaf, "551d11")
    new_ext = tlv(0x30, span(leaf, kids[0]) + new_octet)
    seq = ext_seq(leaf)
    parts = [new_ext if n[2] == e[2] else span(leaf, n)
             for n in children(leaf, seq[2], seq[2] + seq[3])]
    a3 = tlv(0xA3, tlv(0x30, b"".join(parts)))
    return tbs_rebuild(leaf, [a3 if n[0] == 0xA3 else span(leaf, n)
                              for n in tbs_body(leaf)])


def san_mutants(fx):
    """hub_host_verify 的两条 -87：畸形 SAN **即拒**，绝不当成「这张证书没有名字」。
    后者是这一层最坏的一种静默失败：把结构错误读成判决 0，等于让解析器报错变成放行。"""
    leaf = fx["leaf"]
    _e, kids = ext_node_of(leaf, "551d11")
    body = bytes(val(leaf, kids[-1]))
    return [
        ("msander", "GeneralNames 的 tag 改成 OCTET STRING（合法 DER，但不是一串名字）",
         patch(leaf, kids[-1][2], 0x04)),
        ("msantail", "GeneralNames 之后多一个字节（可延展性）",
         san_rebuild(leaf, tlv(0x04, body + b"\x00"))),
    ]


def mutations(fx):
    leaf, root, gtime = fx["leaf"], fx["root"], fx["gtime"]
    f = fields(leaf)
    out = []
    # --- 结构不合法：-87 ---
    out.append(("mtail", "合法证书后面多一个字节（外层不是恰好一个 TLV）", gtime + b"\x00", -87))
    out.append(("mtrunc", "截断到最后一条记录的中间", root[:len(root) - 30], -87))
    out.append(("mfourth", "外层出现第四段", outer_rebuild(
        root, [span(root, n) for n in top_children(root)] + [tlv(0x05, b"")]), -87))
    out.append(("mnotthree", "外层只有两段", outer_rebuild(
        leaf, [span(leaf, n) for n in top_children(leaf)[0:2]]), -87))
    out.append(("msigbits", "signatureValue 的 unused bits = 1（判据 8）",
                patch(root, top_children(root)[2][2], 0x01), -87))
    out.append(("mkeybits", "subjectPublicKey 的 unused bits = 3（判据 8）",
                patch(root, fields(root)["key"][0] - 1, 0x03), -87))
    ebc, kids = ext_node_of(leaf, "551d13")
    out.append(("mbool01", "关键扩展的 BOOLEAN = 0x01（判据 8：DER 只有 00/FF）",
                patch(leaf, kids[1][2], 0x01), -87))
    seq = ext_seq(leaf)
    out.append(("memptyext", "Extensions SEQUENCE 为空", tbs_rebuild(
        leaf, [tlv(0xA3, tlv(0x30, b"")) if n[0] == 0xA3 else span(leaf, n)
               for n in tbs_body(leaf)]), -87))
    out.append(("mdupext", "[3] 出现两次", tbs_rebuild(
        leaf, tbs_body_spans(leaf) + [tlv(0xA3, span(leaf, seq))]), -87))
    out.append(("mctx9", "SPKI 之后出现认不出的上下文 tag [5]", tbs_rebuild(
        leaf, tbs_body_spans(leaf) + [tlv(0x85, b"\x00\x00")]), -87))
    # --- 形状合法但本层不支持：-89 ---
    ver = ext_version_loc(leaf)
    out.append(("mver4", "version = 3（本层只认 v1/v2/v3）", patch(leaf, ver, 0x03), -89))
    out.append(("mv1ext", "v1 证书里带 extensions（RFC 5280 §4.1）", without_version(leaf), -89))
    out.append(("mv1uid", "v1 证书里带 uniqueID", without_version(with_uids(leaf)), -89))
    return out


# 拒绝点在哪一层。**默认 1 = hub_x509_parse 直接拦住**；2 = parse 放行、由
# hub_x509_find_ext 打开扩展体时才拦住（mbool01 就是这个：判据 5/10 明写 parse 不解析
# 扩展体，BOOLEAN 00/FF 那条严格性住在 find_ext，所以拿 parse 的返回值当唯一判据会把这个
# 样本误判成「严格性没落实」）。门禁按这个数分发探针，而不是各条各写一段。
REJ_AT = {"mbool01": 2}


# ================================================================
# 六、PEM 与信任库（hub_trust.bs 的考卷）
# ----------------------------------------------------------------
# 判据（与 hub_trust.bs 文件头同号；这里只记「取证侧怎么钉」的那一半）：
#
# P1) **法律样本的期望锚数由第三方读者算，不由本脚本手写**。把文本按证书块切开，逐块交
#     `cryptography.x509.load_pem_x509_certificate`（本机 3.4.8 没有复数版本，只能一块一问）解成
#     DER，期望锚数 = 这些 DER **去重之后的种数**。于是一条法律样本同时被两条独立来源检查：
#     解不开就是样本不成立（当场炸），块数与种数不等则说明必须写明它在测判据 6 的去重。
# P2) 每个畸形样本只动**一个**变量：换标签就只换标签，改正文就只改一个字符。同一份文本里
#     同时坏两处的样本，红字说不出是哪条判据在起作用。
# P3) 期望写成 (rc, why, 装完之后的锚数) 三元组。**只钉 rc 不够** —— 判据 1 与判据 4 都想
#     回 -89，靠 why 才分得开「标签不收」和「parse 不收」；只钉 rc+why 也不够 —— 判据 5 说
#     失败不改表，那条只能靠「装完之后 n 还是 0」来钉。
# P4) 余比特那半条（判据 3 末句）必须有一张 base64 真带填充的证书才能构造。脚本找不到就
#     当场炸，而不是悄悄少钉一条：少一条考卷和错一条考卷一样是洞。
# ================================================================

import base64

# 引导编译器的字符串字面量缓冲（compiler.h 的 MAX_STRING_LEN / MAX_TOKEN_LEN）。
# read_string 满了**不报错**，只是不再往后写 —— 所以考卷常量的长度必须在这里钉住，
# 见 guard_literals。
MAX_LIT = 4096

PEM_BUNDLE = "-----BEGIN CERTIFICATE-----"
PEM_END = "-----END CERTIFICATE-----"


def pem_of(buf):
    """法律样本走第三方编码器：cryptography 的 PEM 输出（64 字符一行 + 尾部换行）。"""
    return x509.load_der_x509_certificate(buf).public_bytes(serialization.Encoding.PEM)


def pem_wrap(b64body):
    """自己包的 PEM：只用于「正文不是 cryptography 印出来的」那几条（截断 DER、v1 破坏件）。"""
    lines = [b64body[i:i + 64] for i in range(0, len(b64body), 64)]
    return (PEM_BUNDLE + "\n" + "\n".join(lines) + "\n" + PEM_END + "\n").encode()


def pem_body(text):
    """把一段 PEM 文本拆成 (前缀含 BEGIN 行, 正文, 后缀含 END 行) —— 畸形样本只改正文。"""
    i = text.index("\n", text.index(PEM_BUNDLE)) + 1
    j = text.index(PEM_END)
    return text[:i], text[i:j], text[j:]


def pem_padded(fx):
    """挑一张 PEM **正文**以 `=` 收尾的证书（判据 P4）。没有就炸，别少钉。
    注意看的是正文那一串，不是整个 PEM —— 尾巴上还有 END 行。"""
    for tag in ("leaf", "int", "root", "two", "unk", "gtime", "plain", "wcpre", "hmm"):
        if tag in fx and pem_body(pem_of(fx[tag]).decode())[1].rstrip().endswith("=="):
            return tag
    for tag in sorted(fx):
        if pem_body(pem_of(fx[tag]).decode())[1].rstrip().endswith("="):
            return tag
    raise SystemExit("没有任何一张 fixture 的 PEM 正文带 padding，余比特那条判据无从构造")


def ossl_pem_verdict(data):
    """openssl 收不收这段 PEM（`x509 -inform PEM` 读第一张）。只作证据标注。"""
    open(str(_TEMP / "pki_trust.pem"), "wb").write(data)
    r = subprocess.run(["openssl", "x509", "-inform", "PEM", "-noout", "-in", str(_TEMP / "pki_trust.pem")],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    return 1 if r.returncode == 0 else 0


def py_blocks(data):
    """独立读者：把文本按 `BEGIN/END CERTIFICATE` 切成块，每块交给 cryptography 解一遍，
    回**解出来的 DER 字节列表**。切分只是文本分段，「这一串是不是一张证书」仍由第三方库判。

    本机的 cryptography 3.4.8 没有 `load_pem_x509_certificates`（复数），所以多证书条数只能这样
    逐块问。它报的是**块数**，与信任库的**锚数**在去重样本上天然不等 —— 那个差正是判据 6 要钉的，
    legal() 里当场核对说明有没有写清。任何一块解不开就抛，由调用方决定是「样本不成立」还是「基准也不收」。
    """
    text = data.decode("utf-8", "replace")
    pat = re.compile("%s.*?%s" % (re.escape(PEM_BUNDLE), re.escape(PEM_END)), re.S)
    out = []
    for m in pat.finditer(text):
        cert = x509.load_pem_x509_certificate(m.group(0).encode())
        out.append(cert.public_bytes(serialization.Encoding.DER))
    return out


def py_count(data):
    """独立读者报的**块数**；有一块解不开就回 -1。"""
    try:
        return len(py_blocks(data))
    except Exception:
        return -1


def pem_samples(fx):
    """(tag, 说明, 字节, 期望 rc, 期望 why, 期望锚数)。**期望锚数合法样本走 python**（P1）。"""
    root, leaf = fx["root"], fx["leaf"]
    proot, pleaf = pem_of(root), pem_of(leaf)
    pint = pem_of(fx["int"])
    pt = pem_padded(fx)
    ppad = pem_of(fx[pt])
    out = []

    def legal(tag, note, data):
        try:
            ders = py_blocks(data)
        except Exception as e:
            raise SystemExit("%s：独立读者解不开（%s: %s），这条法律样本不成立"
                             % (tag, type(e).__name__, e))
        if not ders:
            raise SystemExit("%s：独立读者一块证书也没解出来，这条法律样本不成立" % tag)
        an = len(set(ders))
        if an != len(ders) and "去重" not in note:
            raise SystemExit("%s：读者报了 %d 块、去重之后 %d 张，说明里必须写明这条在测判据 6 的去重"
                             % (tag, len(ders), an))
        out.append((tag, note, data, 0, 0, an))

    def bad(tag, note, data, rc, why):
        out.append((tag, note, data, rc, why, 0))

    legal("pem1", "一张证书，cryptography 的 PEM 编码器原样输出", pleaf)
    legal("pem2", "root + int 两张（真 CA bundle 的形状）", proot + pint)
    legal("pemdup", "root 两张：判据 6 的字节全等去重（块数 2 而锚数 1，这个差就是这条在测的东西）。"
                    "非相邻的那一半在门禁 store() 的 hs.dupmid 钉：三份证书文本会撑破引导编译器的"
                    "字面量上限（见 guard_literals），拼不成一条 PEM 样本",
          proot + proot)
    legal("pemjunk", "块前有一段注释（PEM 是容器格式，块外文本忽略）",
          ("# Debian CA bundle comment\n" + proot.decode()).encode())
    legal("pemafter", "END 之后还有尾巴文本（块外文本忽略的另一半）",
          (proot.decode() + "trailing junk that is not a certificate\n").encode())
    legal("pemcrlf", "全文换成 CRLF（换行是空白，判据 3）", proot.replace(b"\n", b"\r\n"))
    pre, body, post = pem_body(proot.decode())
    tabbed = "\n".join("\t" + ln for ln in body.split("\n") if ln)
    legal("pemtab", "每行正文前多一个 TAB（判据 3：空白只认空格、TAB、CR、LF 这四种）",
          (pre + tabbed + "\n" + post).encode())

    # --- 标签与块形状 ---
    bad("mpemend", "没有 END 行（块没闭合）",
        (pre + body).encode(), -87, 4)
    bad("mpemkey", "块是 PRIVATE KEY：信任库里塞私钥，判据 1 绝不跳过",
        PEM["rk"].encode() + b"\n", -89, 1)
    bad("mpemtrusted", "BEGIN TRUSTED CERTIFICATE（openssl 那套带信任位的格式，不是证书）",
        (pre.replace("BEGIN CERTIFICATE", "BEGIN TRUSTED CERTIFICATE") + body + post).encode(),
        -89, 1)
    bad("mpemlabel", "BEGIN 行的 `-----` 之后多一个可见字符（判据 2 的行尾）",
        (pre.replace("CERTIFICATE-----\n", "CERTIFICATE-----x\n") + body + post).encode(), -89, 1)
    bad("mpemnone", "整段文本一个块都没有：装载必须响，不能交回一张空表",
        b"# only a comment, no certificate here\n", -89, 5)
    bad("mpembody", "BEGIN 与 END 之间什么都没有：空正文不是一张证书",
        (pre + "\n" + post).encode(), -87, 6)

    # --- 正文（一次只动一个变量）---
    # 换字符的样本一律动**第一个正文字符**：位置写死在说明里，读考卷的人不用去数偏移，
    # 而且「插在第 20 格」这类写法一旦有人重排正文就悄悄变成两条破坏。
    at = next(i for i, ch in enumerate(body) if ch != "\n")

    def swap(ch):
        return (pre + body[:at] + ch + body[at + 1:] + post).encode()

    bad("mpemdash", "正文里插一段 `-----`：上一个块没闭合的形态（第 %d 格起）" % at,
        (pre + body[:at] + "-----\n" + body[at:] + post).encode(), -87, 2)
    bad("mpemstar", "正文第一个字符换成 `*`（字母表外）", swap("*"), -87, 2)
    bad("mpemunder", "正文第一个字符换成 `_`（url-safe 字母，不是 PEM）", swap("_"), -87, 2)
    bad("mpemmid", "正文第一个字符之前插一个 `=`（填充不许在中间）",
        (pre + body[:at] + "=" + body[at:] + post).encode(), -87, 3)
    pre2, body2, post2 = pem_body(ppad.decode())
    nopad = body2.replace("==\n", "\n") if "==\n" in body2 else body2.replace("=\n", "\n")
    if nopad == body2:
        raise SystemExit("mpemnopen 构造失败：%s 的 PEM 正文不以 = 收尾" % pt)
    bad("mpemnopen", "把末尾的填充去掉（%s，长度 %%4 不为 0）" % pt,
        (pre2 + nopad + post2).encode(), -87, 3)
    tail = body2.rstrip("\n")
    last = tail[-3]
    # 让「余下的那 4 个比特」非零：把倒数第二个字符换成值为 1 的 'B'（0x41 段的第一格）
    dirty = tail[:-3] + "B" + tail[-2:]
    bad("mpemtail", "填充位的余比特非零（`%s`，openssl 会照样解出来）" % last,
        (pre2 + dirty + "\n" + post2).encode(), -87, 3)
    mut = dict((t, buf) for t, why, buf, rc in mutations(fx))
    bad("mpemder", "PEM 合法、正文是截断的 DER：拦住点必须是 parse（判据 4）",
        pem_wrap(base64.b64encode(root[:len(root) - 30]).decode()), -87, 6)
    bad("mpemv1ext", "PEM 合法、正文是 mv1ext（v1 带扩展：parse 按 hub_x509 判据回 -89，两家基准都收）",
        pem_wrap(base64.b64encode(mut["mv1ext"]).decode()), -89, 6)
    # 判据 5 的可判别样本：**前两块能装、第三块坏**。只有一块就坏的样本，回退动作
    # 提交槽数为 0，等于没测 —— 期望锚数 0 才是这条判据的全部内容。
    # 第三块用最小坏正文：整张证书再抄一遍会让十六进制字面量越过引导编译器的
    # MAX_STRING_LEN（它**静默截断**，症状是「表里一块都没有」而不是「考卷太长」）。
    bad("mpemlast", "root + int 都合法，第三块正文只有一个 `*`：本次已提交的两槽必须退回",
        proot + pint + ("-----BEGIN CERTIFICATE-----\n*\n-----END CERTIFICATE-----\n").encode(),
        -87, 2)
    return out


def sm_gate(fx):
    """槽号考卷：bundle 装 root + int 两张，问「这些证书的签发者落在第几槽」。
    等号口径由 python 的 `Name.__eq__` 报（实测：大小写不同就不等），与本层的字节全等一致。"""
    bundle = ["root", "int"]
    subs = [x509.load_der_x509_certificate(fx[t]).subject for t in bundle]
    qs = ["leaf", "int", "root", "gtime", "unk"]
    slots = []
    for q in qs:
        iss = x509.load_der_x509_certificate(fx[q]).issuer
        hit = -1
        for i, s in enumerate(subs):
            if s == iss:
                hit = i
                break
        slots.append("%d" % hit)
    if "-1" not in slots or slots.count("-1") > 1:
        raise SystemExit("槽号考卷退化：既要有命中的槽，也要有落空的那条（现在是 %s）" % slots)
    return ["const PKI_SM_Q: Ptr = \"%s\"" % ",".join(qs),
            "const PKI_SM: Ptr = \"%s\"" % ",".join(slots),
            "const PKI_SM_N: I32 = %d" % len(qs)]


PEM_SPEC_NOTE = {
    "mpemv1ext": "python 与 openssl 都收，本层按 hub_x509 判据不收",
    "mpemtail": "openssl 与 python 都收（忽略填充位的余比特），本层不收",
}

# 「openssl 收得下这段文本」并不总等于「基准认我们断言的那件事」：`x509 -inform PEM`
# 只读**第一张**证书，所以多块样本里后面那块坏成什么样，它都照样回 0。把这种样本记成
# selfclaim 会虚增差异数（本层的差异是「整文件都要对」，不是「第一块比 openssl 严」），
# 所以在这里单独登记，并由 check_pem_spec 反查它真是多块样本 —— 拿它当藏差异的后门不行。
PEM_NA_FIRST = {
    "mpemlast": "断言的是「第三块坏了，前两块的提交要退回」，而 openssl 只看第一块",
}


def n_begin(data):
    return data.count(b"-----BEGIN ")


def check_pem_spec(samples):
    """反查假登记：标了「比基准严」的样本，openssl 或 python 至少一家必须真收得下；
    标了「基准只读第一块」的样本必须真是多块。"""
    for tag, note, data, rc, why, an in samples:
        if tag in PEM_NA_FIRST:
            if rc == 0:
                raise SystemExit("%s 登记了「基准只看第一块」却期望装载成功" % tag)
            if n_begin(data) < 2:
                raise SystemExit("%s 拿「只看第一块」当豁免，但这段文本只有 %d 个 BEGIN —— 豁免不成立"
                                 % (tag, n_begin(data)))
        if tag not in PEM_SPEC_NOTE:
            continue
        if rc == 0:
            raise SystemExit("%s 登记了差异却期望装载成功" % tag)
        if tag in PEM_NA_FIRST:
            raise SystemExit("%s 同时登记了「比基准严」与「基准只看第一块」，二者只能有一个" % tag)
        if ossl_pem_verdict(data) == 0 and py_count(data) <= 0:
            raise SystemExit("%s 标了「比基准严」，但 openssl 与 python 都不收它" % tag)


def unregistered_divergence(tags):
    raise SystemExit("以下 PEM 样本比 openssl 严却没有登记理由（往 PEM_SPEC_NOTE 里写一条）：%s"
                     % ",".join(sorted(tags)))


def emit_pem(out, samples, sm):
    out.append("")
    out.append("# ---- 信任库（hub_trust.bs）：PEM 样本按**文本字节**存十六进制（BS 字符串不许换行，")
    out.append("#      所以走 hex + hub_text_hex_to_bin，与上面的 DER 同一套读法）。")
    out.append("#      PRC/PWHY/PAN = 期望返回码 / 本机原因 / 装完之后表里的锚数（失败必为 0 = 判据 5）；")
    out.append("#      合法样本的 PAN = 第三方读者逐块解出的 DER 去重之后的种数（判据 P1 + P3），不是这里手写的。")
    out.append("#      PSC = openssl 收得下而我们拒（多块样本另走 pki_gen.py 的 PEM_NA_FIRST 口径）。----")
    out.append("const PKI_PEM_N: I32 = %d" % len(samples))
    nsc = 0
    loose = []
    for tag, note, data, rc, why, an in samples:
        u = tag.upper()
        sc = 1 if (rc != 0 and tag not in PEM_NA_FIRST and ossl_pem_verdict(data) == 1) else 0
        if sc == 1 and tag not in PEM_SPEC_NOTE:
            loose.append(tag)
        nsc += sc
        out.append("const PKI_%s_PHEX: Ptr = \"%s\"" % (u, data.hex()))
        out.append("const PKI_%s_PN: I32 = %d" % (u, len(data)))
        out.append("const PKI_%s_PRC: I32 = %d" % (u, rc))
        out.append("const PKI_%s_PWHY: I32 = %d" % (u, why))
        out.append("const PKI_%s_PAN: I32 = %d" % (u, an))
        out.append("const PKI_%s_PSC: I32 = %d" % (u, sc))
        out.append("const PKI_%s_PNOTE: Ptr = \"%s\"" % (u, want_bs(note, "%s.PNOTE" % tag)))
    if loose:
        unregistered_divergence(loose)
    out.append("const PKI_PEM_SELFCOUNT: I32 = %d" % nsc)
    out.append("")
    out.append("# ---- 槽号考卷：bundle = root + int 两张，SM 是 PKI_SM_Q 那几张证书的签发者在表里的槽号。")
    out.append("#      等号口径由 python 的 Name.__eq__ 报（大小写不同就不等），与本层的字节全等一致。----")
    for line in sm:
        out.append(line)



# ================================================================
# 七、证书链（hub_chain.bs 的考卷）
# ----------------------------------------------------------------
# 判据（与 hub_chain.bs 文件头同号；这里只记「取证侧怎么钉」的那一半）：
#
# C1) **基准只认 pass/fail**。`openssl verify` 的判决在退出码里（0 = 通过，2 = 不通过，理由
#     写在 stderr），而 stderr 那句 `error NN at D depth lookup` 的 NN 绑的是 openssl 内部的
#     X509_V_ERR_* 表 —— 把它映射到本层的 why 是**本层主张**，不是基准。所以每行钉两件事：
#     openssl 的 pass/fail，与本层的 (rc, why)；只有前者的位与本层判决相反的行才记 selfclaim，
#     且理由必须逐条写在 CHAIN_SPEC 里（脚本反查假登记，同 HN_SPEC 的口径）。
#     openssl 的理由**不写进考卷**：那条文本随版本变，写进去就等于把门禁和某个 openssl 的
#     措辞绑死；它只在 `python3 tests/pki_gen.py chain` 的人读输出里出现。
# C2) **oracle 的三个开关本身就是主张，逐个交代**（`ossl_verify`）：
#     - `-partial_chain`：默认判决**拒绝非自签的信任锚**（error 2 "unable to get issuer
#       certificate"），于是 `csole`/`csub` 这两行「锚 = int」的形状基准必然回不通过。本层
#       判据 4 明写「链末由某张锚签发即止」，锚自签不是它的前提，所以基准要按同一前提配平，
#       否则这两行的差异测的是锚形状而不是被测逻辑。
#     - `-auth_level 0`：openssl 的安全等级会因**键长/签名算法**直接拒（我们的 `jk` 是
#       RSA-1024，`sha1leaf` 是 SHA-1）。等级那一腿与本层无关 —— 本层没有「键不够长所以不
#       通」这一档，留着它等于让基准替我们多判一件事。
#     - `-check_ss_sig`：开了它，锚自签那一次验签**基准也做**，与判据 4「自签的那一次验签照做」
#       同口径；默认不开时两边的义务不同。
#     这三个开关都不改本层任何一行代码 —— 它们只是把基准摆到与本层**同一个前提**上，剩下的
#     差异才是值得登记的差异。
# C3) 顺序与锚形状：openssl **会自己搜索建链**，本层不搜索、不重排（判据 12），所以这两边的
#     pass/fail 天然不同。`cbadorder` 因此把链写成 `leaf,root,int` —— 一张**每一跳都签发错
#     对象**的链：任何一次搜索都能修好它，而按给定顺序走必须在第 0 跳的 issuer↔subject 上就
#     断。（写成 `int,leaf` 也能测，但那时还得替基准解释「它为什么肯重排」，不如错得彻底。）
#     这类行的登记理由不是「我们比基准严」，而是「本层故意不做那件事」。
#     `csha1` 是另一类：openssl 3.0.2 在这个配置下**收 SHA-1 签名**（等级那一腿已由 C2 关掉），
#     而本层白名单只有 sha256/sha384WithRSA，回 `-89`。登记理由与 cbadorder 不同：不是「不做
#     那件事」，而是「只做那两种」。总数由门禁侧的**字面量**钉死，改严格性必须同时改那条字面量。
# C4) host 一律交给 `-verify_hostname`：#15 已把 96 格主机名判决对过基准，这里让同一个
#     oracle 参与链判决只多不少。一条限制：`-verify_hostname` 判的是**目标证书**（链首那张），
#     换链首就等于换掉基准在量的东西 —— 各行刻意只动一个变量，也是这个原因。刻意避开「无 SAN
#     回落 CN」那一格：那会把两条主张混成一行红字（本层不回落，openssl 回落）。
# ================================================================

# (tag, 链, 锚, now, host, 本层 rc, 本层 why, 这一行在测什么)
# why 的取值与 hub_chain.bs 的 CHAIN_WHY_* 同号：
#   0 NONE / 2 PERIOD_NB / 3 PERIOD_NA / 4 ANCHOR / 5 LINK / 6 SIG / 7 NOTCA
#   8 PATHLEN / 9 KU / 10 EKU / 11 HOST / 13 VERSION / 14 SPKI / 16 UNSUP
CHAIN = [
    ("cok", ["leaf", "int"], ["root"], "20250601000000Z", "example.com", 0, 0,
     "常规两跳：链末由锚签发（锚不在链里，TLS 服务器的常见发法）"),
    ("cfull", ["leaf", "int", "root"], ["root"], "20250601000000Z", "example.com", 0, 0,
     "锚**就在链里**（判据 4 的第二种形状）：链末自签的那一次验签照做，不因为「它已经是锚」而跳过"),
    ("csole", ["leaf"], ["int"], "20250601000000Z", "example.com", 0, 0,
     "一张链：叶子的签发者直接是锚。n=1 时那个逐张走的 loop 一次都不进"),
    ("canchin", ["leaf", "int"], ["int"], "20250601000000Z", "example.com", 0, 0,
     "判据 4 的第三种形状：链末那张**本身在锚表里**（非自签的中间 CA 直接被信 = pinning）。"
     "它跳过那一次验签（拿 int 的公钥验 int 的签名只会得到 -85/6），但 pathlen 要按它在链上的"
     "真实位置算：int 的 pathLenConstraint=0，索引记成 n(=2) 就是 1>0 → 红成 -85/8"),
    ("csub", ["sub"], ["int"], "20250601000000Z", "sub.example.com", 0, 0,
     "拿一张 CA 形状的证书当叶子：它**没有 KeyUsage**（digitalSignature 那一挡不判）、"
     "BC 里**没有 pathLenConstraint**（缺省=不限）—— 判据 5/6 的两个缺省一起过"),
    ("cnoeku", ["noeku", "int"], ["root"], "20250601000000Z", "example.com", 0, 0,
     "叶子**没有 EKU**：判据 6 说不判。要求 EKU 必须存在的实现在这里红"),
    ("cbadorder", ["leaf", "root", "int"], ["root"], "20250601000000Z", "example.com", -85, 5,
     "每一跳都签发错对象：本层按调用方给的顺序走，第 0 跳的 issuer 不等于下一张的 subject（判据 12）"),
    ("cnotca", ["leaf", "ncint"], ["root"], "20250601000000Z", "example.com", -85, 7,
     "链上第 2 张 cA=FALSE（判据 5）：同名同键，只有 CA 位这一格变了"),
    ("cpathlen", ["deep", "sub", "int"], ["root"], "20250601000000Z", "deep.example.com", -85, 8,
     "int 的 pathlen=0 之上有 sub 这一张中间 CA（判据 5 的越界方向）"),
    ("cplpin", ["deep", "sub", "int"], ["int"], "20250601000000Z", "deep.example.com", -85, 8,
     "同一条链，但把 int 自己当锚（判据 4 的第三种形状）。为什么要多这一行：上面那行里 root "
     "的 pathlen=1 也会以 `n - 1 = 2 > 1` 独立拒掉，于是「把 pathlen==0 当成不限」这一类突变"
     "在 cpathlen 上照样红成 -85/8 —— **同一格被两条腿同时撑着，等于谁都没钉**。这一行里链末"
     "就是锚，root 那一腿不存在了，越界的只剩 int 自己"),
    ("cnoanchor", ["leaf", "int"], ["gtime"], "20250601000000Z", "example.com", -85, 4,
     "锚里根本没有签发它的那张（gtime 是另一套自签 CA）：判据 4 不接受「链到尽头就算可信」"),
    ("cwrongkey", ["leaf", "wrongint"], ["root"], "20250601000000Z", "example.com", -85, 6,
     "父证书同名、形状全对，但公钥是**另一把**：link/CA/算法三挡都过，只剩验签这一挡"),
    ("cnorsa", ["leaf", "ecint"], ["root"], "20250601000000Z", "example.com", -85, 14,
     "父证书同名同形，但 SPKI 是 EC：判据 2 第三挡「拿不到 RSA 键」，与验签失败分档"),
    ("cnotyet", ["leaf", "int"], ["root"], "20200601000000Z", "example.com", -85, 2,
     "叶子 2024-02-29 才生效，而 int（2020-01-01）与 root 都已生效：过期那一侧的反端"),
    ("cexpired", ["leaf", "int"], ["root"], "20351001000000Z", "example.com", -85, 3,
     "只有叶子过期（int 到 2036-01-01、root 到 2126 都还有效）：只查链末那张的实现这一行不红。"
     "与 canchorexp（只有锚过期）正好是这条扫描的两个端点"),
    ("canchorexp", ["sub"], ["int"], "20400601000000Z", "sub.example.com", -85, 3,
     "链上每张都有效，**只有锚过期**：判据 7 明写锚也判"),
    ("cwronghost", ["leaf", "int"], ["root"], "20250601000000Z", "not.example.com", -85, 11,
     "链全对、主机名不对：判据 11 主张与验签失败同一个 -85，细分只在 why"),
    ("csha1", ["sha1leaf", "int"], ["root"], "20250601000000Z", "example.com", -89, 16,
     "签名算法 sha1WithRSA 不在白名单：判据 2 主张 -89（本层不支持），不与 -85 混档"),
]

# 与 openssl 判决**相反**的那些行必须在这里登记理由。脚本反查两件事：登记了却没差异 = 假登记
# （悄悄放宽实现时最容易留下这种行）；有差异却没登记 = 当场拒出题。
CHAIN_SPEC = {
    "cbadorder": "判据 12：本层不做建链搜索，顺序由调用方给。leaf 由 int 签发、int 由 root 签发，"
                 "而这张链把 root 排在 int 前面：openssl 搜索得到正确次序所以判通过，本层按给定"
                 "次序在第 0 跳就断",
    "csha1": "判据 2 的白名单只有 sha256/sha384WithRSA：sha1WithRSA 回 -89（本层不支持），"
             "不与「验签失败」混档。openssl 3.0.2 在本机配置下收 SHA-1（等级那一腿已由 "
             "-auth_level 0 关掉），这是**算法覆盖面**的差异，不是判决口径的差异",
}


def ch_names():
    """场景表里出现的所有 fixture 名（去重排序）。门禁照着它写 tag→字节 的解析函数，
    多一个名字就必须在门禁里多一条 —— 漏了就是 null，红在**那一行**而不是整表过。"""
    s = set()
    for tag, chain, trust, now, host, rc, why, note in CHAIN:
        s.update(chain)
        s.update(trust)
    return sorted(s)


def ossl_verify(fx, chain, trust, attime, host):
    """openssl 的判决：0 = 通过 / 1 = 不通过。**只认退出码 0 与 2**，其它码是用法错或文件
    读不进去 —— 那意味着这条考卷本身不成立，当场炸，不能把它当成「基准说不通过」。"""
    open(str(_TEMP / "pki_ch_untr.pem"), "wb").write(b"".join(pem_of(fx[t]) for t in chain))
    open(str(_TEMP / "pki_ch_ca.pem"), "wb").write(b"".join(pem_of(fx[t]) for t in trust))
    tgt = str(_TEMP / "pki_ch_target.pem")
    open(tgt, "wb").write(pem_of(fx[chain[0]]))
    r = subprocess.run(["openssl", "verify", "-CAfile", str(_TEMP / "pki_ch_ca.pem"),
                        "-untrusted", str(_TEMP / "pki_ch_untr.pem"), "-attime", str(attime),
                        "-partial_chain", "-auth_level", "0", "-check_ss_sig",
                        "-verify_hostname", host, tgt],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode == 0:
        return 0, ""
    if r.returncode == 2:
        line = [l for l in r.stderr.splitlines() if "error" in l or "unable" in l or ":" in l]
        return 1, (line[0] if line else r.stderr.strip())[:120]
    raise SystemExit("openssl verify 回了退出码 %d（不是 0 也不是 2），这条考卷不成立：%s"
                     % (r.returncode, r.stderr.strip()[:200]))


def chain_gate(fx):
    """逐行走 oracle，回 (考卷行, 人读报告)。**先把全表走完，再判登记**：一条未登记的
    差异不该藏起其余各行的判决 —— 第一次对这张表时，看清基准的全部态度比逐条撞墙快。
    selfclaim 位 = 本层的 pass/fail 与 openssl 相反。"""
    rows, rep, missing, bogus = [], [], [], []
    for tag, chain, trust, now, host, rc, why, note in CHAIN:
        epoch = int(utc(now).timestamp())
        ov, omsg = ossl_verify(fx, chain, trust, epoch, host)
        ours = 0 if rc == 0 else 1
        sc = 1 if ours != ov else 0
        if sc and tag not in CHAIN_SPEC:
            missing.append("%s（openssl=%d 本层=%d：%s）" % (tag, ov, ours, note))
        if tag in CHAIN_SPEC and not sc:
            bogus.append(tag)
        u = tag.upper()
        rows.append("const PKI_%s_Q: Ptr = \"%s\"" % (u, ",".join(chain)))
        rows.append("const PKI_%s_T: Ptr = \"%s\"" % (u, ",".join(trust)))
        rows.append("const PKI_%s_QN: I32 = %d" % (u, len(chain)))
        rows.append("const PKI_%s_TN: I32 = %d" % (u, len(trust)))
        rows.append("const PKI_%s_NOW: I64 = %d" % (u, epoch))
        rows.append("const PKI_%s_HOST: Ptr = \"%s\"" % (u, want_bs(host, "%s.HOST" % tag)))
        rows.append("const PKI_%s_RC: I32 = %d" % (u, rc))
        rows.append("const PKI_%s_WHY: I32 = %d" % (u, why))
        rows.append("const PKI_%s_OSSL: I32 = %d" % (u, ov))
        rows.append("const PKI_%s_SC: I32 = %d" % (u, sc))
        rows.append("const PKI_%s_NOTE: Ptr = \"%s\"" % (u, want_bs(note, "%s.NOTE" % tag)))
        rep.append("%-11s ossl=%d ours=%d rc=%d why=%d  %s  # %s"
                   % (tag, ov, ours, rc, why, " ".join(chain) + " <- " + " ".join(trust),
                      omsg or note))
    head = ["const PKI_CHAIN_N: I32 = %d" % len(CHAIN),
            "const PKI_CHAIN_SELFCOUNT: I32 = %d" % sum(
                1 for r in rows if r.endswith("_SC: I32 = 1")),
            "const PKI_CHAIN_TAGS: Ptr = \"%s\"" % ",".join(ch_names())]
    return head + rows, rep, missing, bogus


def emit_chain(out, rows):
    out.append("")
    out.append("# ---- 链验证（hub_chain.bs）：Q/T = 链与锚的 fixture 名，**顺序就是本层要走的顺序**。")
    out.append("#      RC/WHY = 本层主张的返回码与本机原因；OSSL = openssl verify 的判决")
    out.append("#      （0 通过 / 1 不通过，只认退出码，理由不进考卷，见 pki_gen.py 判据 C1）；")
    out.append("#      SC = 本层与 openssl 相反的那几行，理由逐条登记在 CHAIN_SPEC。----")
    out.extend(rows)


def check_chain(missing, bogus):
    """登记检查放在**报告打印之后**：第一次对这张表时最该看清的是基准对每一行的态度，
    而不是被第一条未登记的差异打断。本层故意不搜索建链，所以差异是设计的一部分。"""
    if missing:
        raise SystemExit("以下链场景与 openssl 判决相反却没登记理由（往 CHAIN_SPEC 里写一条）："
                         + " ".join(missing))
    if bogus:
        raise SystemExit("以下行的差异登记已失效（本层与 openssl 判决一致了）：" + " ".join(bogus))
    return


def tbs_body_spans(buf):
    return [span(buf, n) for n in tbs_body(buf)]


def ext_version_loc(buf):
    body = tbs_body(buf)
    assert body[0][0] == 0xA0
    return only(buf, body[0])[2]                   # [0] EXPLICIT 里面那个 INTEGER 的值字节


HDR_FX = """# ================================================================
# @title: pki_fx — X.509 门禁的取证字节（**由 tests/pki_gen.py 生成，勿手改**）
# @layer: tests
# @category: fixture
# @description: tests/pki_gen.py 造出的证书 DER、其破坏样本与信任库 PEM 样本，编成十六进制常量供 tests/cases/crypto_x509*.bs / crypto_trust.bs 直接引用；**期望走法也在本文件里**（EXP/EXT/GN/FND/ISS/SUB/PUB/PRC/PWHY/PAN），门禁不再手抄任何一条
# @related: tests/pki_gen.py, L4-domain/crypto/hub_x509.bs, L4-domain/crypto/hub_trust.bs
# @ai_keywords: x509, fixture, der, 门禁, 取证, tests
# @usage: let b: Ptr = bin_of(PKI_LEAF_HEX, PKI_LEAF_N)
# @complexity: low
# ================================================================
#
# 重跑 `python3 tests/pki_gen.py --emit` 之后再 `git diff tests/pki_fx.bs`：
# 三把测试私钥是硬编码的，所以这个 diff **正常情况下恒为空**。它不为空只有两种可能 ——
# 脚本被改过（那取证字节和考卷是**同一只手**一起变的，得回去核对脚本里那条 walk 还对不对），
# 或者有人绕过脚本直接动了这个文件。两种都不该悄悄过去。
#
# 考卷（EXP/EXT/GN/FND/ISS/SUB/PUB）与字节同批生成，为的是让「改考卷」这条退路只剩一个
# 入口：门禁里没有任何一条期望值是手抄的，要改期望就得改脚本，而脚本的 walk 逐节点对过
# `openssl asn1parse`（见 pki_gen.py 的 verify_with_openssl）。
#
# 十六进制而不是 .der 文件：门禁要能在任何工作目录下跑，也不给「忘了生成 fixture」
# 留活口。代价是本文件有几十 KB，但它一次生成、只读不改，review 时看 diff 就够了。
"""


def none2empty(s):
    return "" if s in ("(空)", "(无)") else s


def want_bs(s, where):
    """考卷字符串只允许出现在 BS 双引号里的字符。含引号/换行就当场炸，
    别把一份语法都不对的考卷写进仓库。"""
    bad = '"' in s or "\n" in s or "\\" in s
    if bad:
        raise SystemExit("%s 里有不能进 BS 字符串的字符：%r" % (where, s))
    return s


def emit_fx(fx, muts, hmuts, pemfx, chrows):
    """把 fixture 与其**考卷**编成 tests/pki_fx.bs 的常量表。

    考卷也一起生成，理由和 EXP 行走同一套口径：门禁里那些 want 字符串一旦要手抄，
    「改考卷」的attack surface 就从一条 assert 变成三十行字面量。现在两样东西
    （取证字节 + 期望走法）都只可能来自这个脚本，而脚本的 walk 逐节点对过 openssl。
    """
    out = [HDR_FX]
    rows = [(t, buf) for t, buf in sorted(fx.items())] + \
           [(t, buf) for t, why, buf, rc in muts] + \
           [(t, buf) for t, why, buf in hmuts]
    for tag, buf in rows:
        out.append("const PKI_%s_HEX: Ptr = \"%s\"" % (tag.upper(), buf.hex()))
        out.append("const PKI_%s_N: I32 = %d" % (tag.upper(), len(buf)))
    out.append("")
    out.append("# ---- 考卷：由上面那套 walk 生成，而 walk 已逐节点对过 openssl asn1parse ----")
    for tag, buf in sorted(fx.items()):
        u = tag.upper()
        iss, sub = name_pair(buf)
        for name, val in (("EXP", exp_line(tag, buf)), ("EXT", none2empty(ext_table(buf))),
                          ("GN", none2empty(gn_table(buf))), ("FND", fnd_gate(buf)),
                          ("ISS", none2empty(iss)), ("SUB", none2empty(sub)),
                          ("PUB", pub_gate(buf))):
            out.append("const PKI_%s_%s: Ptr = \"%s\"" % (u, name, want_bs(val, "%s.%s" % (tag, name))))
    out.append("")
    out.append("# ---- 主机名判决考卷：HN = 与该证书那行 HOSTS 同序的判决位（基准默认是 openssl -checkhost），")
    out.append("#      HNS = 被本层登记覆盖的下标；差异必须逐条在 HN_SPEC 里写明理由，脚本还会反查假登记。----")
    for tag, hosts in HN_MATRIX:
        buf = fx[tag]
        u = tag.upper()
        hn, hns = hn_gate(tag, buf, hosts)
        for name, val in (("HOSTS", "|".join(hosts)), ("HN", hn), ("HNS", hns)):
            out.append("const PKI_%s_%s: Ptr = \"%s\"" % (u, name, want_bs(val, "%s.%s" % (tag, name))))
    out.append("")
    out.append("# ---- 破坏样本：期望返回码写在本脚本文件头的判据里；OSSL=1 表示 openssl 自己收得下，")
    out.append("#      即那一条是**本层独立主张**的严格性（同 crypto_asn1 的 selfclaim 口径）。----")
    nsc = 0
    for tag, why, buf, rc in muts:
        u = tag.upper()
        ossl = 1 if ossl_verdict(buf) == "accept" else 0
        nsc += ossl
        out.append("const PKI_%s_WHY: Ptr = \"%s\"" % (u, want_bs(why, "%s.WHY" % tag)))
        out.append("const PKI_%s_RC: I32 = %d" % (u, rc))
        out.append("const PKI_%s_OSSL: I32 = %d" % (u, ossl))
        out.append("const PKI_%s_AT: I32 = %d" % (u, REJ_AT.get(tag, 1)))
    out.append("const PKI_SELFCLAIM_N: I32 = %d" % nsc)
    out.append("")
    out.append("# ---- SAN 畸形样本：parse 必须放行（判据 5 不看扩展体），拦住点是 hub_host_verify，")
    out.append("#      期望码 -87 是本层主张「畸形即拒、绝不当成没有名字」。----")
    for tag, why, buf in hmuts:
        u = tag.upper()
        out.append("const PKI_%s_HWHY: Ptr = \"%s\"" % (u, want_bs(why, "%s.HWHY" % tag)))
        out.append("const PKI_%s_HRC: I32 = -87" % u)
    emit_pem(out, pemfx, sm_gate(fx))
    emit_chain(out, chrows)
    guard_literals(out)
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pki_fx.bs")
    open(path, "w", newline='').write("\n".join(out) + "\n")
    print("wrote %s (%d 个 fixture)" % (path, len(rows)))


def guard_literals(out):
    """引导编译器读字符串字面量时按 MAX_STRING_LEN **静默截断**（compiler.c 的 read_string，
    不报错、不警告）。一条被截断的考卷常量比一条写错的更难查：它解出来的字节少一截，
    于是「装载失败」看起来像在测判据，实际在测截断。这里把上限钉死，越界就 refuse 生成。"""
    for line in out:
        i = line.find(": Ptr = \"")
        if i < 0 or not line.endswith("\""):
            continue
        n = len(line) - i - len(": Ptr = \"") - 1
        if n + 1 > MAX_LIT:
            raise SystemExit("字面量太长，编译器会静默截断成 %d 字符（%s…）：%d 字符"
                             % (MAX_LIT, line[:i], n))


def pem_out(fx, d):
    """把 root/int/leaf 落成 PEM、叶子私钥落成 leaf.key，给 `openssl s_server` 用。
       只有 `tls_ossl`（与真服务器对拍的那张考卷）需要这些文件：门禁两侧的字节必须由
       同一个 openssl 认识，而 pki_fx.bs 里那串 hex 是给它读证书字段用的，不是线格式。
       私钥是文件头判据 1 里那把一次性测试密钥 —— 1024 位、只签这几张证书、不进 git。"""
    os.makedirs(d, exist_ok=True)
    for tag in ("root", "int", "leaf"):
        c = x509.load_der_x509_certificate(fx[tag])
        with open(os.path.join(d, tag + ".pem"), "wb") as f:
            f.write(c.public_bytes(serialization.Encoding.PEM))
    with open(os.path.join(d, "leaf.key"), "wb") as f:
        f.write(sk("lk").private_bytes(serialization.Encoding.PEM,
                                       serialization.PrivateFormat.PKCS8,
                                       serialization.NoEncryption()))
    print("pem-out %s root.pem int.pem leaf.pem leaf.key" % d)


def main():
    want = sys.argv[1] if len(sys.argv) > 1 else None
    if want == "--pem-out":
        pem_out(build(skip_sha1=True), sys.argv[2])
        return
    fx = build()
    muts = mutations(fx)
    hmuts = san_mutants(fx)
    pemfx = pem_samples(fx)
    chrows, chrep, chmissing, chbogus = chain_gate(fx)
    if want == "--emit":
        check_hn_spec()
        check_pem_spec(pemfx)
        check_chain(chmissing, chbogus)
        for tag in sorted(fx):
            verify_with_openssl(tag, fx[tag])
        emit_fx(fx, muts, hmuts, pemfx, chrows)
        return
    for line in chrep:
        print("CHAIN %s" % line)
    if want == "chain":
        check_chain(chmissing, chbogus)
        return
    for tag in sorted(fx):
        if want and want != tag:
            continue
        verify_with_openssl(tag, fx[tag])
        print("HEX %s %s" % (tag, fx[tag].hex()))
        report(tag, fx[tag])
    for tag, why, buf, rc in muts:
        if want and want != tag:
            continue
        print("MUT %s ossl=%s rc=%d  # %s" % (tag, ossl_verdict(buf), rc, why))
        print("HEX %s %s" % (tag, buf.hex()))


main()
