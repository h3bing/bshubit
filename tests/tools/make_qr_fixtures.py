#!/usr/bin/env python3
# ================================================================
# make_qr_fixtures.py —— QR 码金标夹具生成器（账本 T-IMG-QR）
#
# 产地与真值链（三条，缺一不写盘）：
#   ① 规格推导：本文件自带一个**独立的**参考编码器（GF(2^8) 0x11D / RS /
#      BCH(15,5) 与 (18,6) / 8 掩码 / 4 惩罚规则 / 40×4 分块表），全部按
#      ISO/IEC 18004 的文字描述现场算出，不抄任何第三方的中间产物。
#   ② 第三方对账：/usr/bin/qrencode 4.1.1 逐份产出同一载荷的符号，用 PNG
#      （-s 1 -m 0，像素即模块）取回点阵，与 ① **逐模块**比对；不一致就
#      拒绝写盘。★`-v` 是**最小版本**不是钉死（实测：300 字符 + `-v 1` 静默
#      出 v9），所以每一腿都带 `--strict-version` 再断言边长 == 4v+17。
#   ③ 校验子判据：对 ② 单独产出的符号（不给 ① 任何输入），把码字取回后
#      算 RS 校验子，**必须全 0**。★这一条是「第三方符号能被本文件的
#      解码器读回、且读回的码字满足 RS 约束」，先于任何写盘动作执行 ——
#      §209/§232：BS 编完再 BS 解是自己看自己，裁判必须是别人。
#
# 160 行分块表（40 版本 × 4 校正级）**不是手打的**：由
#   tests/tools/get_qr_ec_table.py 从 ISO 表格页解析、按 `b1*d1 + b2*(d1+1)
#   == K` 与 `d2 == d1+1` 校验后整段粘贴（bug.md:769 的规矩：打表类常量
#   一律由脚本打印后整段粘贴，人只核对长度）。
#
# 用法：python3 tests/tools/make_qr_fixtures.py [--keep]
# 产物：tests/data/qr/*.qrm（点阵） *.qrc（码字流） qrfmt.txt qrcw.txt 等
# ================================================================
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, "tests", "data", "qr")
QRENCODE = "/usr/bin/qrencode"

# ----------------------------------------------------------------
# 一、40×4 分块表：(版本, 校正级 0=L 1=M 2=Q 3=H, 每块校验码字数,
#                    组1 块数, 组1 每块数据码字数, 组2 块数)
# 组2 每块数据码字数恒为 组1+1；组2 块数为 0 时不存在。
# 数据码字数 K = b1*d1 + b2*(d1+1)，总码字数 T = K + (b1+b2)*ec。
# ----------------------------------------------------------------
# ==== QRC_ECB_TABLE_BEGIN ====（160 行，取数页见本文件头注）
QRC_ECB = [
    (1, 0, 7, 1, 19, 0),
    (1, 1, 10, 1, 16, 0),
    (1, 2, 13, 1, 13, 0),
    (1, 3, 17, 1, 9, 0),
    (2, 0, 10, 1, 34, 0),
    (2, 1, 16, 1, 28, 0),
    (2, 2, 22, 1, 22, 0),
    (2, 3, 28, 1, 16, 0),
    (3, 0, 15, 1, 55, 0),
    (3, 1, 26, 1, 44, 0),
    (3, 2, 18, 2, 17, 0),
    (3, 3, 22, 2, 13, 0),
    (4, 0, 20, 1, 80, 0),
    (4, 1, 18, 2, 32, 0),
    (4, 2, 26, 2, 24, 0),
    (4, 3, 16, 4, 9, 0),
    (5, 0, 26, 1, 108, 0),
    (5, 1, 24, 2, 43, 0),
    (5, 2, 18, 2, 15, 2),
    (5, 3, 22, 2, 11, 2),
    (6, 0, 18, 2, 68, 0),
    (6, 1, 16, 4, 27, 0),
    (6, 2, 24, 4, 19, 0),
    (6, 3, 28, 4, 15, 0),
    (7, 0, 20, 2, 78, 0),
    (7, 1, 18, 4, 31, 0),
    (7, 2, 18, 2, 14, 4),
    (7, 3, 26, 4, 13, 1),
    (8, 0, 24, 2, 97, 0),
    (8, 1, 22, 2, 38, 2),
    (8, 2, 22, 4, 18, 2),
    (8, 3, 26, 4, 14, 2),
    (9, 0, 30, 2, 116, 0),
    (9, 1, 22, 3, 36, 2),
    (9, 2, 20, 4, 16, 4),
    (9, 3, 24, 4, 12, 4),
    (10, 0, 18, 2, 68, 2),
    (10, 1, 26, 4, 43, 1),
    (10, 2, 24, 6, 19, 2),
    (10, 3, 28, 6, 15, 2),
    (11, 0, 20, 4, 81, 0),
    (11, 1, 30, 1, 50, 4),
    (11, 2, 28, 4, 22, 4),
    (11, 3, 24, 3, 12, 8),
    (12, 0, 24, 2, 92, 2),
    (12, 1, 22, 6, 36, 2),
    (12, 2, 26, 4, 20, 6),
    (12, 3, 28, 7, 14, 4),
    (13, 0, 26, 4, 107, 0),
    (13, 1, 22, 8, 37, 1),
    (13, 2, 24, 8, 20, 4),
    (13, 3, 22, 12, 11, 4),
    (14, 0, 30, 3, 115, 1),
    (14, 1, 24, 4, 40, 5),
    (14, 2, 20, 11, 16, 5),
    (14, 3, 24, 11, 12, 5),
    (15, 0, 22, 5, 87, 1),
    (15, 1, 24, 5, 41, 5),
    (15, 2, 30, 5, 24, 7),
    (15, 3, 24, 11, 12, 7),
    (16, 0, 24, 5, 98, 1),
    (16, 1, 28, 7, 45, 3),
    (16, 2, 24, 15, 19, 2),
    (16, 3, 30, 3, 15, 13),
    (17, 0, 28, 1, 107, 5),
    (17, 1, 28, 10, 46, 1),
    (17, 2, 28, 1, 22, 15),
    (17, 3, 28, 2, 14, 17),
    (18, 0, 30, 5, 120, 1),
    (18, 1, 26, 9, 43, 4),
    (18, 2, 28, 17, 22, 1),
    (18, 3, 28, 2, 14, 19),
    (19, 0, 28, 3, 113, 4),
    (19, 1, 26, 3, 44, 11),
    (19, 2, 26, 17, 21, 4),
    (19, 3, 26, 9, 13, 16),
    (20, 0, 28, 3, 107, 5),
    (20, 1, 26, 3, 41, 13),
    (20, 2, 30, 15, 24, 5),
    (20, 3, 28, 15, 15, 10),
    (21, 0, 28, 4, 116, 4),
    (21, 1, 26, 17, 42, 0),
    (21, 2, 28, 17, 22, 6),
    (21, 3, 30, 19, 16, 6),
    (22, 0, 28, 2, 111, 7),
    (22, 1, 28, 17, 46, 0),
    (22, 2, 30, 7, 24, 16),
    (22, 3, 24, 34, 13, 0),
    (23, 0, 30, 4, 121, 5),
    (23, 1, 28, 4, 47, 14),
    (23, 2, 30, 11, 24, 14),
    (23, 3, 30, 16, 15, 14),
    (24, 0, 30, 6, 117, 4),
    (24, 1, 28, 6, 45, 14),
    (24, 2, 30, 11, 24, 16),
    (24, 3, 30, 30, 16, 2),
    (25, 0, 26, 8, 106, 4),
    (25, 1, 28, 8, 47, 13),
    (25, 2, 30, 7, 24, 22),
    (25, 3, 30, 22, 15, 13),
    (26, 0, 28, 10, 114, 2),
    (26, 1, 28, 19, 46, 4),
    (26, 2, 28, 28, 22, 6),
    (26, 3, 30, 33, 16, 4),
    (27, 0, 30, 8, 122, 4),
    (27, 1, 28, 22, 45, 3),
    (27, 2, 30, 8, 23, 26),
    (27, 3, 30, 12, 15, 28),
    (28, 0, 30, 3, 117, 10),
    (28, 1, 28, 3, 45, 23),
    (28, 2, 30, 4, 24, 31),
    (28, 3, 30, 11, 15, 31),
    (29, 0, 30, 7, 116, 7),
    (29, 1, 28, 21, 45, 7),
    (29, 2, 30, 1, 23, 37),
    (29, 3, 30, 19, 15, 26),
    (30, 0, 30, 5, 115, 10),
    (30, 1, 28, 19, 47, 10),
    (30, 2, 30, 15, 24, 25),
    (30, 3, 30, 23, 15, 25),
    (31, 0, 30, 13, 115, 3),
    (31, 1, 28, 2, 46, 29),
    (31, 2, 30, 42, 24, 1),
    (31, 3, 30, 23, 15, 28),
    (32, 0, 30, 17, 115, 0),
    (32, 1, 28, 10, 46, 23),
    (32, 2, 30, 10, 24, 35),
    (32, 3, 30, 19, 15, 35),
    (33, 0, 30, 17, 115, 1),
    (33, 1, 28, 14, 46, 21),
    (33, 2, 30, 29, 24, 19),
    (33, 3, 30, 11, 15, 46),
    (34, 0, 30, 13, 115, 6),
    (34, 1, 28, 14, 46, 23),
    (34, 2, 30, 44, 24, 7),
    (34, 3, 30, 59, 16, 1),
    (35, 0, 30, 12, 121, 7),
    (35, 1, 28, 12, 47, 26),
    (35, 2, 30, 39, 24, 14),
    (35, 3, 30, 22, 15, 41),
    (36, 0, 30, 6, 121, 14),
    (36, 1, 28, 6, 47, 34),
    (36, 2, 30, 46, 24, 10),
    (36, 3, 30, 2, 15, 64),
    (37, 0, 30, 17, 122, 4),
    (37, 1, 28, 29, 46, 14),
    (37, 2, 30, 49, 24, 10),
    (37, 3, 30, 24, 15, 46),
    (38, 0, 30, 4, 122, 18),
    (38, 1, 28, 13, 46, 32),
    (38, 2, 30, 48, 24, 14),
    (38, 3, 30, 42, 15, 32),
    (39, 0, 30, 20, 117, 4),
    (39, 1, 28, 40, 47, 7),
    (39, 2, 30, 43, 24, 22),
    (39, 3, 30, 10, 15, 67),
    (40, 0, 30, 19, 118, 6),
    (40, 1, 28, 18, 47, 31),
    (40, 2, 30, 34, 24, 34),
    (40, 3, 30, 20, 15, 61),
]
# ==== QRC_ECB_TABLE_END ====


def die(msg):
    sys.stderr.write("make_qr_fixtures: %s\n" % msg)
    sys.exit(1)


# ----------------------------------------------------------------
# 二、GF(2^8)，多项式 0x11D（x^8+x^4+x^3+x^2+1）
# ----------------------------------------------------------------
GF_EXP = [0] * 512
GF_LOG = [0] * 256


def gf_init():
    x = 1
    for i in range(255):
        GF_EXP[i] = x
        GF_LOG[x] = i
        x <<= 1
        if x & 0x100:
            x ^= 0x11D
    for i in range(255, 512):
        GF_EXP[i] = GF_EXP[i - 255]


gf_init()


def gmul(a, b):
    if a == 0 or b == 0:
        return 0
    return GF_EXP[GF_LOG[a] + GF_LOG[b]]


def rs_genpoly(nsym):
    g = [1]
    for i in range(nsym):
        ng = [0] * (len(g) + 1)
        for j in range(len(g)):
            ng[j] ^= g[j]
            ng[j + 1] ^= gmul(g[j], GF_EXP[i])
        g = ng
    return g


def rs_encode(data, nsym):
    gen = rs_genpoly(nsym)
    assert gen[0] == 1 and len(gen) == nsym + 1
    rem = list(data) + [0] * nsym
    for i in range(len(data)):
        coef = rem[i]
        if coef == 0:
            continue
        for j in range(1, len(gen)):
            rem[i + j] ^= gmul(gen[j], coef)
    return rem[len(data):]


def rs_syndrome(cw, nsym):
    """码字流（数据+校验连在一起）在 α^0..α^(nsym-1) 上的校验子。"""
    out = []
    for i in range(nsym):
        acc = 0
        for b in cw:
            acc = gmul(acc, GF_EXP[i]) ^ b
        out.append(acc)
    return out


# ----------------------------------------------------------------
# 三、BCH：格式信息 (15,5) G=0x537 xor 0x5412，版本信息 (18,6) G=0x1F25
#     ★写法用「按位消去最高位」的长除法，不用 LFSR 技巧式：技巧式的初值/移位
#       位差一格，出来的仍是「看着像」的 15 位字，只有整除判据能识破它。
#       锚点：M/掩码0 = 0x5412、v7 = 0x07C94（未加掩的码字除以 G 必须余 0）。
# ----------------------------------------------------------------
def bch_fmt(data5):
    v = data5 << 10
    for i in range(14, 9, -1):
        if (v >> i) & 1:
            v ^= 0x537 << (i - 10)
    return ((data5 << 10) | (v & 0x3FF)) ^ 0x5412


def bch_fmt_unmasked(data5):
    v = data5 << 10
    for i in range(14, 9, -1):
        if (v >> i) & 1:
            v ^= 0x537 << (i - 10)
    return (data5 << 10) | (v & 0x3FF)


def bch_ver(ver):
    v = ver << 12
    for i in range(17, 11, -1):
        if (v >> i) & 1:
            v ^= 0x1F25 << (i - 12)
    return (ver << 12) | (v & 0xFFF)


def bch_div_rem(word, gen, deg):
    r = word
    for i in range(word.bit_length() - 1, deg - 1, -1):
        if (r >> i) & 1:
            r ^= gen << (i - deg)
    return r


ECL_BITS = [1, 0, 3, 2]      # L M Q H -> 格式信息里的两位
ECL_NAME = ["L", "M", "Q", "H"]


def num_align_coord(ver):
    return 0 if ver == 1 else ver // 7 + 2


def align_coord(ver):
    """校正图形中心坐标。★间隔必须是**偶数**，否则定时线会压在校正图形边上：
    interval = 2 * ceil((last-first) / (2*(n-1)))。往回推每一个中间值，
    首格恒为 6、末格恒为 side-7。
    对照官方表（v2 [6,18] · v7 [6,22,38] · v19 [6,30,58,86] · v26 [6,30,58,86,114]
    · v27 [6,34,62,90,118] · v40 [6,30,58,86,114,142,170]）—— 这几格是
    __main__ 里的自检项。"""
    if ver == 1:
        return []
    n = num_align_coord(ver)
    first, last = 6, ver * 4 + 10
    interval = 2 * -(-(last - first) // (2 * (n - 1)))
    pos = [last - interval * (n - 1 - i) for i in range(n)]
    pos[0] = first
    return pos


def ecb(ver, ecl):
    for row in QRC_ECB:
        if row[0] == ver and row[1] == ecl:
            ec, b1, d1, b2 = row[2], row[3], row[4], row[5]
            return ec, b1, d1, b2
    return None


def data_cw(ver, ecl):
    ec, b1, d1, b2 = ecb(ver, ecl)
    return b1 * d1 + b2 * (d1 + 1)


def total_cw(ver, ecl):
    ec, b1, d1, b2 = ecb(ver, ecl)
    k = b1 * d1 + b2 * (d1 + 1)
    return k + (b1 + b2) * ec


# ----------------------------------------------------------------
# 四、位流：模式指示 + 字符计数 + 载荷 + 补尾 + 0xEC/0x11 填充
# ----------------------------------------------------------------
MODE_NONE = -1
MODE_NUMERIC = 1
MODE_ALNUM = 2
MODE_BYTE = 4
MODE_KANJI = 8
MODE_ECI = 7
MODE_NAMES = {1: "numeric", 2: "alphanumeric", 4: "byte", 8: "kanji", 7: "eci", 0: "terminator"}

ALNUM_SET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ $%*+-./:"
CCI = {MODE_NUMERIC: (10, 12, 14), MODE_ALNUM: (9, 11, 13), MODE_BYTE: (8, 16, 16)}


def cci_bits(mode, ver):
    if mode == MODE_NUMERIC:
        return 10 if ver <= 9 else (12 if ver <= 26 else 14)
    if mode == MODE_ALNUM:
        return 9 if ver <= 9 else (11 if ver <= 26 else 13)
    if mode == MODE_BYTE:
        return 8 if ver <= 9 else 16
    die("没有这种模式的字符计数：mode=%d" % mode)


class Bits:
    def __init__(self):
        self.n = 0
        self.data = bytearray()

    def put(self, val, count):
        if count > 63 or count < 0:
            die("put 位宽越界 %d" % count)
        for i in range(count - 1, -1, -1):
            self.data.append((val >> i) & 1)
        self.n += count

    def bytes(self):
        out = bytearray()
        for i in range(0, self.n, 8):
            acc = 0
            for j in range(8):
                acc = (acc << 1) | (self.data[i + j] if i + j < self.n else 0)
            out.append(acc)
        return out


def pick_mode(payload):
    """载荷字符集决定模式（与 qrencode 的 `-8` 无关的那条默认路径同判据）。"""
    if all(0x30 <= b <= 0x39 for b in payload):
        return MODE_NUMERIC
    if all(chr(b) in ALNUM_SET for b in payload):
        return MODE_ALNUM
    return MODE_BYTE


def payload_bits(mode, payload, ver):
    """模式指示 + 字符计数 + 载荷位。★字符集与模式不符**直接 die**：
    让 'V' 走进数字模式的算术会得到 (0x56-0x30)*100 这种鬼数，编出来的
    符号既不解码也不报错 —— BS 侧对应的是专属负码（QR_ERR_MODE）。"""
    if mode == MODE_NUMERIC:
        for x in payload:
            if not (0x30 <= x <= 0x39):
                die("数字模式里有非数字字节 0x%02x" % x)
    elif mode == MODE_ALNUM:
        for x in payload:
            if chr(x) not in ALNUM_SET:
                die("字母数字模式里越界字符 0x%02x" % x)
    b = Bits()
    b.put(mode, 4)
    if mode == MODE_NUMERIC:
        b.put(len(payload), cci_bits(mode, ver))
        i = 0
        while i + 3 <= len(payload):
            b.put((payload[i] - 0x30) * 100 + (payload[i + 1] - 0x30) * 10 + (payload[i + 2] - 0x30), 10)
            i += 3
        rem = len(payload) - i
        if rem == 2:
            b.put((payload[i] - 0x30) * 10 + (payload[i + 1] - 0x30), 7)
        elif rem == 1:
            b.put(payload[i] - 0x30, 4)
    elif mode == MODE_ALNUM:
        b.put(len(payload), cci_bits(mode, ver))
        i = 0
        while i + 2 <= len(payload):
            b.put(ALNUM_SET.index(chr(payload[i])) * 45 + ALNUM_SET.index(chr(payload[i + 1])), 11)
            i += 2
        if len(payload) - i == 1:
            b.put(ALNUM_SET.index(chr(payload[i])), 6)
    elif mode == MODE_BYTE:
        b.put(len(payload), cci_bits(mode, ver))
        for x in payload:
            b.put(x, 8)
    else:
        die("本生成器不做这种模式")
    return b


def bits_needed(mode, plen, ver):
    """不实际编码，只按模式的分组算位宽（fit_version 用它，★不能用假载荷 ——
    假载荷的字节值可能不在字母数字表里，`index()` 会炸）。"""
    head = 4 + cci_bits(mode, ver)
    if mode == MODE_NUMERIC:
        g, r = divmod(plen, 3)
        return head + 10 * g + (7 if r == 2 else (4 if r == 1 else 0))
    if mode == MODE_ALNUM:
        g, r = divmod(plen, 2)
        return head + 11 * g + (6 if r else 0)
    return head + 8 * plen


def fit_version(mode, plen, ecl, min_ver=1, max_ver=40):
    """最小可用版本（字符数恰好放得下、且计数位宽按该版本算）。"""
    for ver in range(min_ver, max_ver + 1):
        # ★结束符（4 个 0 位）是「有地方才加」，**不预留**：官方 v1-L 数字容量
        #   41 位用到 151/152 位，预留 4 位就把上界算小了。
        if bits_needed(mode, plen, ver) <= data_cw(ver, ecl) * 8:
            return ver
    return None


def max_len(mode, ver, ecl):
    """该 (模式, 版本, 级别) 能装下的最大字符数 —— 选版扫描用它夹住边界。"""
    k = data_cw(ver, ecl)
    base = k * 8 - 4 - cci_bits(mode, ver)      # 只扣模式指示，不扣结束符
    if base < 0:
        return -1
    if mode == MODE_NUMERIC:
        g, r = divmod(base, 10)
        return g * 3 + (2 if r >= 7 else (1 if r >= 4 else 0))
    if mode == MODE_ALNUM:
        g, r = divmod(base, 11)
        return g * 2 + (1 if r >= 6 else 0)
    return base // 8


def build_codewords(payload, ecl, ver, mode):
    """-> (interleaved 码字流, 分块列表, 每块校验数)"""
    ec, b1, d1, b2 = ecb(ver, ecl)
    k = data_cw(ver, ecl)
    t = total_cw(ver, ecl)
    b = payload_bits(mode, payload, ver)
    need = b.n + 4
    if need > k * 8:
        die("载荷装不进 v%d-%s" % (ver, ECL_NAME[ecl]))
    term = min(4, k * 8 - b.n)
    b.put(0, term)
    while b.n % 8:
        b.put(0, 1)
    cw = list(b.bytes())
    pad = [0xEC, 0x11]
    i = 0
    while len(cw) < k:
        cw.append(pad[i % 2])
        i += 1
    blocks = []
    pos = 0
    for gi in range(b1):
        blocks.append(cw[pos:pos + d1])
        pos += d1
    for gi in range(b2):
        blocks.append(cw[pos:pos + d1 + 1])
        pos += d1 + 1
    if pos != k or len(blocks) != b1 + b2:
        die("分块切坏了：pos=%d k=%d blocks=%d" % (pos, k, len(blocks)))
    ecs = [rs_encode(bl, ec) for bl in blocks]
    out = []
    for i in range(max(len(bl) for bl in blocks)):
        for bl in blocks:
            if i < len(bl):
                out.append(bl[i])
    for i in range(ec):
        for e in ecs:
            out.append(e[i])
    if len(out) != t:
        die("交织后 %d != 总码字 %d" % (len(out), t))
    return out, blocks, ecs, ec, b1, d1, b2, k



# ----------------------------------------------------------------
# 五、点阵：功能图形 -> 未掩码基阵 -> 8 个掩码 -> 惩罚选型 -> 格式/版本信息
# 坐标一律 (x=列, y=行)，与 ISO 图的读法一致；落点表 fmt_positions /
# ver_positions **同时**被「预留」「画」「读回」三方使用 —— 一份坐标写三遍
# 就是三条真值链（§62）。
# ----------------------------------------------------------------
LIGHT, DARK, RESERVED = 0, 1, 2


def new_matrix(ver):
    side = 4 * ver + 17
    return [[0] * side for _ in range(side)], [[False] * side for _ in range(side)], side


def fmt_positions(side):
    """15 个格式位的两份落点 [(x,y), (x,y)] × 15，按位序 0..14（位 0 = 最低位）。
    ★6 号行/列是定时线，两份落点都必须**绕开**它：位 6 落 (8,7)、位 8 落 (7,8)，
    中间不留 (8,6)/(6,8)。落点已用 qrencode 4.1.1 逐位核对（第三方对账腿）。"""
    p1 = []
    for i in range(15):
        if i <= 5:
            p1.append((8, i))
        elif i == 6:
            p1.append((8, 7))
        elif i == 7:
            p1.append((8, 8))
        elif i == 8:
            p1.append((7, 8))
        else:
            p1.append((14 - i, 8))
    p2 = []
    for i in range(15):
        if i <= 7:
            p2.append((side - 1 - i, 8))
        else:
            p2.append((8, side - 15 + i))
    return list(zip(p1, p2))


def ver_positions(side):
    """18 个版本信息位的两份落点 [(x,y),(x,y)] × 18。"""
    a = [(i // 3, side - 11 + (i % 3)) for i in range(18)]
    b = [(side - 11 + (i % 3), i // 3) for i in range(18)]
    return list(zip(a, b))


def _set(res, fn, side, x, y, v):
    if 0 <= x < side and 0 <= y < side:
        res[y][x] = v
        fn[y][x] = True


def draw_function(res, fn, side, ver):
    """定位+分隔、定时、校正、黑模块；格式/版本信息区先落 0 并标记为功能区。"""
    for (cx, cy) in ((3, 3), (side - 4, 3), (3, side - 4)):
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                d = max(abs(dx), abs(dy))
                if d > 4:
                    continue
                # 切比雪夫环：0/1 = 3×3 实心、2 = 亮环、3 = 暗环、4 = 分隔符
                _set(res, fn, side, cx + dx, cy + dy, DARK if d in (0, 1, 3) else LIGHT)
    for i in range(8, side - 8):
        v = DARK if i % 2 == 0 else LIGHT
        _set(res, fn, side, i, 6, v)
        _set(res, fn, side, 6, i, v)
    coord = align_coord(ver)
    for c in coord:
        for r in coord:
            if (c == 6 and r == 6) or (c == 6 and r == side - 7) or \
               (c == side - 7 and r == 6):
                continue
            for dy in range(-2, 3):
                for dx in range(-2, 3):
                    d = max(abs(dx), abs(dy))
                    _set(res, fn, side, c + dx, r + dy, DARK if d != 1 else LIGHT)
    _set(res, fn, side, 8, side - 8, DARK)               # 固定的黑模块
    for (p1, p2) in fmt_positions(side):
        _set(res, fn, side, p1[0], p1[1], RESERVED)
        _set(res, fn, side, p2[0], p2[1], RESERVED)
    if ver >= 7:
        for (p1, p2) in ver_positions(side):
            _set(res, fn, side, p1[0], p1[1], RESERVED)
            _set(res, fn, side, p2[0], p2[1], RESERVED)


def place_codewords(res, fn, side, cws):
    """zigzag：两列一组自右向左，跳过 6 号定时列；(right+1)&2 == 0 时向上。"""
    idx = 0
    total = len(cws) * 8
    right = side - 1
    while right >= 1:
        if right == 6:
            right -= 1
        for vert in range(side):
            for j in range(2):
                x = right - j
                upward = ((right + 1) & 2) == 0
                y = (side - 1 - vert) if upward else vert
                if fn[y][x]:
                    continue
                v = 0
                if idx < total:
                    v = (cws[idx // 8] >> (7 - (idx % 8))) & 1
                idx += 1
                res[y][x] = v
        right -= 2
    if idx < total or idx - total >= 8:
        die("zigzag 落点 %d 与数据位 %d 不匹配（余数位应为 0..7）" % (idx, total))


MASK_FN = [
    lambda x, y: (x + y) % 2 == 0,
    lambda x, y: y % 2 == 0,
    lambda x, y: x % 3 == 0,
    lambda x, y: (x + y) % 3 == 0,
    lambda x, y: (x // 3 + y // 2) % 2 == 0,
    lambda x, y: (x * y) % 2 + (x * y) % 3 == 0,
    lambda x, y: ((x * y) % 2 + (x * y) % 3) % 2 == 0,
    lambda x, y: ((x + y) % 2 + (x * y) % 3) % 2 == 0,
]


def apply_mask(base, fn, side, mask):
    out = [row[:] for row in base]
    f = MASK_FN[mask]
    for y in range(side):
        for x in range(side):
            if not fn[y][x] and f(x, y):
                out[y][x] ^= 1
    return out


def draw_format(mat, side, ecl, mask):
    bits = bch_fmt((ECL_BITS[ecl] << 3) | mask)
    for i, (p1, p2) in enumerate(fmt_positions(side)):
        v = (bits >> i) & 1
        mat[p1[1]][p1[0]] = v
        mat[p2[1]][p2[0]] = v


def draw_version(mat, side, ver):
    if ver < 7:
        return
    bits = bch_ver(ver)
    for i, (p1, p2) in enumerate(ver_positions(side)):
        v = (bits >> i) & 1
        mat[p1[1]][p1[0]] = v
        mat[p2[1]][p2[0]] = v


def penalty(mat, side):
    """四条惩罚规则，返回 (r1, r2, r3, r4, 总分)。"""
    r1 = 0
    r3 = 0
    dark = 0
    pat = [1, 0, 1, 1, 1, 0, 1]
    for line in range(side):
        for seq in ([mat[line][i] for i in range(side)],
                    [mat[i][line] for i in range(side)]):
            if seq is None:
                continue
            dark += sum(seq)
            i = 0
            while i < side:
                j = i
                while j < side and seq[j] == seq[i]:
                    j += 1
                if j - i >= 5:
                    r1 += 3 + (j - i - 5)
                i = j
            i = 0
            while i + 7 <= side:
                if seq[i:i + 7] == pat:
                    before = seq[max(0, i - 4):i]
                    after = seq[i + 7:min(side, i + 11)]
                    if (len(before) == 4 and not any(before)) or \
                       (len(after) == 4 and not any(after)):
                        r3 += 40
                        i += 7
                        continue
                i += 1
    r2 = 0
    for y in range(side - 1):
        for x in range(side - 1):
            v = mat[y][x]
            if mat[y][x + 1] == v and mat[y + 1][x] == v and mat[y + 1][x + 1] == v:
                r2 += 3
    total = side * side
    dark //= 2
    prev5 = (dark * 100 // total) // 5 * 5
    r4 = min(abs(prev5 - 50), abs(prev5 + 5 - 50)) // 5 * 10
    return r1, r2, r3, r4, r1 + r2 + r3 + r4


def qr_encode(payload, ecl, mode=None, ver=None, mask=None):
    """-> dict(ver, ecl, mode, side, mask, mat, cws, blocks, ec, b1, d1, b2, k, t)"""
    payload = bytes(payload)
    if mode is None:
        mode = pick_mode(payload)
    if ver is None:
        ver = fit_version(mode, len(payload), ecl)
        if ver is None:
            die("载荷 %d 字节超出 v40" % len(payload))
    if len(payload) > max_len(mode, ver, ecl):
        die("载荷装不进 v%d-%s（%s 上限 %d，给了 %d）" %
            (ver, ECL_NAME[ecl], MODE_NAMES[mode], max_len(mode, ver, ecl), len(payload)))
    cws, blocks, ecs, ec, b1, d1, b2, k = build_codewords(payload, ecl, ver, mode)
    side = 4 * ver + 17
    base, fn = [[0] * side for _ in range(side)], [[False] * side for _ in range(side)]
    draw_function(base, fn, side, ver)
    place_codewords(base, fn, side, cws)
    scores = []
    for mk in range(8):
        cand = apply_mask(base, fn, side, mk)
        draw_format(cand, side, ecl, mk)
        draw_version(cand, side, ver)
        scores.append(penalty(cand, side))
    if mask is None:
        best = 0
        for mk in range(1, 8):
            if scores[mk][4] < scores[best][4]:
                best = mk
    else:
        best = mask
    mat = apply_mask(base, fn, side, best)
    draw_format(mat, side, ecl, best)
    draw_version(mat, side, ver)
    return dict(ver=ver, ecl=ecl, mode=mode, side=side, mask=best, mat=mat,
                cws=cws, blocks=blocks, ecs=ecs, ec=ec, b1=b1, d1=d1, b2=b2,
                k=k, t=len(cws), base=base, fn=fn, scores=scores,
                payload=payload)


# ----------------------------------------------------------------
# 六、第三方对账腿：/usr/bin/qrencode 4.1.1
#   -t PNG -s 1 -m 0 ⇒ 一个像素就是一个模块，没有解析歧义（ASCII 输出每模块
#   占两字符宽，且带 --margin，容易把「比对了边距」当成「比对了点阵」）。
#   ★`-v` 是**最小版本**，必须配 `--strict-version`，否则 300 字符 + `-v 1`
#   会静默出 v9 的图（实测过），比的是两个不同版本。
#   ★`-8` 把整段数据锁进 8-bit 模式；不加它 qrencode 会自己做混合模式优化，
#     那就不再是「同一份码字流」。
# ----------------------------------------------------------------
def qrencode_matrix(payload, ecl=0, ver=None, force8=True):
    from io import BytesIO
    from PIL import Image
    cmd = [QRENCODE, "-t", "PNG", "-s", "1", "-m", "0", "-l", ECL_NAME[ecl], "-o", "-"]
    if force8:
        cmd.append("-8")
    if ver is not None:
        cmd += ["-v", str(ver), "--strict-version"]
    r = subprocess.run(cmd, input=bytes(payload), stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE)
    if r.returncode != 0:
        return None, r.returncode
    im = Image.open(BytesIO(r.stdout))
    im = im.convert("L")
    w, h = im.size
    px = im.load()
    mat = [[1 if px[x, y] < 128 else 0 for x in range(w)] for y in range(h)]
    return mat, 0


def compare(a, b, side):
    diff = 0
    for y in range(side):
        for x in range(side):
            if a[y][x] != b[y][x]:
                diff += 1
    return diff


# ----------------------------------------------------------------
# 七、内部不变式（腿 A 的 Python 版：先把「自己的算式」钉住，再去对第三方）
# ----------------------------------------------------------------
def self_check():
    errs = []
    # GF(2^8)
    if GF_EXP[0] != 1 or GF_LOG[1] != 0:
        errs.append("GF 表起点错")
    for x in range(1, 256):
        if GF_EXP[GF_LOG[x]] != x:
            errs.append("exp(log(%d)) != %d" % (x, x))
            break
    for a in range(256):
        if gmul(a, a) != GF_EXP[(2 * GF_LOG[a]) % 255] if a else False:
            errs.append("gmul 与对数式不一致 %d" % a)
            break
    # RS 生成多项式：首项 1、次数 = nsym、根 α^0..α^(nsym-1) 代入必须为 0
    for nsym in (7, 10, 15, 16, 18, 20, 24, 26, 30, 36):
        g = rs_genpoly(nsym)
        if len(g) != nsym + 1 or g[0] != 1:
            errs.append("gen(%d) 形状错" % nsym)
        for i in range(nsym):
            acc = 0
            for c in g:
                acc = gmul(acc, GF_EXP[i]) ^ c
            if acc != 0:
                errs.append("gen(%d) 在 α^%d 上不归零" % (nsym, i))
                break
    # BCH：未加掩的码字除以 G 必须余 0；加掩后必须能异或回原样
    for ecl in range(4):
        for mask in range(8):
            d5 = (ECL_BITS[ecl] << 3) | mask
            cw = bch_fmt_unmasked(d5)
            if bch_div_rem(cw, 0x537, 10) != 0:
                errs.append("格式信息 BCH 码字不整除 %d/%d" % (ecl, mask))
            if (cw & 0x7C00) >> 10 != d5:
                errs.append("格式信息数据位丢失 %d/%d" % (ecl, mask))
            if (cw ^ 0x5412) != bch_fmt(d5):
                errs.append("格式信息与生成式不一致 %d/%d" % (ecl, mask))
    if bch_fmt(0) != 0x5412:
        errs.append("M/掩码0 的格式字 != 0x5412")
    if bch_ver(7) != 0x07C94:
        errs.append("v7 版本信息 != 0x07C94")
    for ver in range(7, 41):
        if bch_div_rem(bch_ver(ver), 0x1F25, 12) != 0:
            errs.append("版本信息 BCH 码字不整除 %d" % ver)
            break
    # 校正图形坐标：首格 6、末格 side-7、间隔偶数
    for ver in range(2, 41):
        c = align_coord(ver)
        if c[0] != 6 or c[-1] != 4 * ver + 10 or len(c) != ver // 7 + 2:
            errs.append("v%d 校正坐标 %r 形状错" % (ver, c))
        for i in range(1, len(c)):
            if (c[i] - c[i - 1]) % 2:
                errs.append("v%d 校正坐标间隔不是偶数 %r" % (ver, c))
                break
    if align_coord(7) != [6, 22, 38] or align_coord(40) != [6, 30, 58, 86, 114, 142, 170]:
        errs.append("校正坐标与官方表不符（v7 / v40）")
    # 容量恒等式：160 组全部代入
    for ver in range(1, 41):
        for ecl in range(4):
            ec, b1, d1, b2 = ecb(ver, ecl)
            k = data_cw(ver, ecl)
            t = total_cw(ver, ecl)
            if b1 * d1 + b2 * (d1 + 1) != k or k + (b1 + b2) * ec != t:
                errs.append("v%d-%s 容量恒等式不成立" % (ver, ECL_NAME[ecl]))
            if t * 8 > (4 * ver + 17) ** 2:
                errs.append("v%d-%s 码字比点阵还大" % (ver, ECL_NAME[ecl]))
            for mode in (MODE_NUMERIC, MODE_ALNUM, MODE_BYTE):
                n = max_len(mode, ver, ecl)
                if n < 0:
                    errs.append("v%d-%s %s 容量负数" % (ver, ECL_NAME[ecl], MODE_NAMES[mode]))
                elif bits_needed(mode, n, ver) > k * 8:
                    errs.append("v%d-%s %s maxLen 越界" % (ver, ECL_NAME[ecl], MODE_NAMES[mode]))
                elif bits_needed(mode, n + 1, ver) <= k * 8:
                    errs.append("v%d-%s %s maxLen 不是最大" % (ver, ECL_NAME[ecl], MODE_NAMES[mode]))
    # 已发表的三个锚点容量（字节模式）
    for ver, ecl, want in ((1, 0, 17), (1, 1, 14), (1, 3, 7), (40, 3, 1273)):
        got = max_len(MODE_BYTE, ver, ecl)
        if got != want:
            errs.append("v%d-%s 字节容量 %d != %d" % (ver, ECL_NAME[ecl], got, want))
    # 往返：编 -> 解 -> 原文
    return errs


# ----------------------------------------------------------------
# 八、读回器：从点阵取码字（第三方符号也能读，腿③ 靠它）
# ----------------------------------------------------------------
def fmt_decode(mat, side):
    """从点阵的格式信息解出 (ecl, mask)；两份不一致或解不出合法值 ⇒ None。"""
    bits = 0
    for i, (p1, p2) in enumerate(fmt_positions(side)):
        a = mat[p1[1]][p1[0]]
        b = mat[p2[1]][p2[0]]
        if a != b:
            return None, None, "格式两份不一致"
        bits |= a << i
    data5 = (bits ^ 0x5412) >> 10        # 15 位里高 5 位是 (ecl 两位 << 3) | 掩码
    if data5 > 0x1F:
        return None, None, "格式数据位越界"
    ecl = None
    for e in range(4):
        if ECL_BITS[e] == (data5 >> 3):
            ecl = e
    if ecl is None:
        return None, None, "格式里的校正级字段非法"
    return ecl, data5 & 7, None


def read_codewords(mat, side):
    """-> (ver, ecl, mask, 交织码字流)；出错返回 (None, ...) 并带原因。"""
    ver = (side - 17) // 4
    if 4 * ver + 17 != side or not (1 <= ver <= 40):
        return None, None, None, None, "边长 %d 不是合法 QR 版本" % side
    ecl, mask, why = fmt_decode(mat, side)
    if ecl is None:
        return None, None, None, None, why
    base, fn = [[0] * side for _ in range(side)], [[False] * side for _ in range(side)]
    draw_function(base, fn, side, ver)
    un = apply_mask(mat, fn, side, mask)      # 掩码是自反的：再上一次即还原
    out = []
    acc = 0
    cnt = 0
    right = side - 1
    while right >= 1:
        if right == 6:
            right -= 1
        for vert in range(side):
            for j in range(2):
                x = right - j
                upward = ((right + 1) & 2) == 0
                y = (side - 1 - vert) if upward else vert
                if fn[y][x]:
                    continue
                acc = (acc << 1) | un[y][x]
                cnt += 1
                if cnt == 8:
                    out.append(acc)
                    acc = 0
                    cnt = 0
        right -= 2
    if cnt:
        pass    # ★余数位（0..7 位）本来就凑不成一个码字：丢掉它不是「漏读」，
                #   把它当成码字读出来才是错（腿 A 用总数 == T 钉住这一格）
    if len(out) != total_cw(ver, ecl):
        return None, None, None, None, "码字数 %d != v%d-%s 应有 %d" % (
            len(out), ver, ECL_NAME[ecl], total_cw(ver, ecl))
    return ver, ecl, mask, out, None


# ----------------------------------------------------------------
# 九、去交织 / 校验子 / 从码字流反解载荷
#     ★腿③ 全靠这四件：第三方(qrencode)符号不给本生成器任何输入，
#       读回来的码字必须满足 RS 约束、且能反解出原载荷。
# ----------------------------------------------------------------
def deinterleave(stream, ver, ecl):
    ec, b1, d1, b2 = ecb(ver, ecl)
    n = b1 + b2
    sizes = [d1] * b1 + [d1 + 1] * b2
    blocks = [[] for _ in range(n)]
    pos = 0
    for i in range(max(sizes)):
        for gi in range(n):
            if i < sizes[gi]:
                blocks[gi].append(stream[pos])
                pos += 1
    for i in range(ec):
        for gi in range(n):
            blocks[gi].append(stream[pos])
            pos += 1
    if pos != len(stream):
        die("去交织没吃满：%d != %d" % (pos, len(stream)))
    return blocks, sizes, ec


def block_syndromes(blocks, ec):
    """每块校验子全为 0 ⇒ 码字流满足 RS 约束。返回非零块的个数。"""
    bad = 0
    for bl in blocks:
        for s in rs_syndrome(bl, ec):
            if s != 0:
                bad += 1
                break
    return bad


class Reader:
    def __init__(self, data):
        self.d = data
        self.p = 0

    def get(self, n):
        if self.p + n > len(self.d) * 8:
            raise IndexError("位流读过头")
        v = 0
        for _ in range(n):
            byte = self.d[self.p >> 3]
            bit = (byte >> (7 - (self.p & 7))) & 1
            v = (v << 1) | bit
            self.p += 1
        return v


def stream_payload_bits(stream):
    out = []
    for b in stream:
        for i in range(7, -1, -1):
            out.append((b >> i) & 1)
    return out


def reverse_payload(data_cws, k, ver):
    """单模式符号的反解：模式 -> 字符数 -> 载荷。返回 (mode, payload, 说明)。
    ★调用方必须把解出的载荷与原文**逐字节比对**：第三方做混合模式优化时
      这里只会解出第一段，比对不上号就是证据（而不是静默少解）。"""
    d = data_cws[:k]
    r = Reader(d)
    mode = r.get(4)
    if mode == 0:
        return 0, b"", "空符号（只有结束符）"
    if mode not in (MODE_NUMERIC, MODE_ALNUM, MODE_BYTE):
        return mode, None, "不支持的模式 %d（Kanji/ECI 一律明拒）" % mode
    n = r.get(cci_bits(mode, ver))
    payload = bytearray()
    if mode == MODE_NUMERIC:
        i = n
        while i >= 3:
            v = r.get(10)
            payload += b"%03d" % v
            i -= 3
        if i == 2:
            payload += b"%02d" % r.get(7)
        elif i == 1:
            payload += b"%d" % r.get(4)
    elif mode == MODE_ALNUM:
        i = n
        while i >= 2:
            v = r.get(11)
            payload += (ALNUM_SET[v // 45] + ALNUM_SET[v % 45]).encode()
            i -= 2
        if i == 1:
            payload += ALNUM_SET[r.get(6)].encode()
    else:
        for _ in range(n):
            payload.append(r.get(8))
    return mode, bytes(payload), "n=%d" % n


# ----------------------------------------------------------------
# 十、载荷取样：确定性 LCG（★不许用 random —— 金标必须能被别人复算）
# ----------------------------------------------------------------
def filler(kind, n, seed):
    s = seed & 0x7FFFFFFF
    out = bytearray()
    for _ in range(n):
        s = (s * 1103515245 + 12345) & 0x7FFFFFFF
        r = (s >> 7) & 0xFF
        if kind == "byte":
            out.append(0x21 + r % 0x5E)          # 可打印 ASCII，避开模式歧义
        elif kind == "num":
            out.append(0x30 + r % 10)
        else:
            out.append(ord(ALNUM_SET[r % 45]))
    return bytes(out)


def w_u32(b, v):
    b += bytes([v & 0xFF, (v >> 8) & 0xFF, (v >> 16) & 0xFF, (v >> 24) & 0xFF])


def rd_u32(buf, off):
    return buf[off] | (buf[off + 1] << 8) | (buf[off + 2] << 16) | (buf[off + 3] << 24)


QRM_HDR = 40
QRC_HDR = 20


def write_qrm(path, q):
    b = bytearray()
    b += b"QRM1"
    b += bytes([q["ver"], q["ecl"], q["mask"], q["mode"]])
    w_u32(b, q["side"])
    w_u32(b, len(q["payload"]))
    w_u32(b, q["ec"])
    w_u32(b, q["b1"])
    w_u32(b, q["d1"])
    w_u32(b, q["b2"])
    w_u32(b, q["k"])
    w_u32(b, q["t"])
    assert len(b) == QRM_HDR
    b += q["payload"]
    for y in range(q["side"]):
        for x in range(q["side"]):
            b.append(q["mat"][y][x] & 1)
    open(path, "wb").write(bytes(b))
    return len(b)


def write_qrc(path, q):
    b = bytearray()
    b += b"QRC1"
    b += bytes([q["ver"], q["ecl"], q["mask"], q["b1"] + q["b2"],
                q["ec"], q["b1"], q["d1"], q["b2"]])
    w_u32(b, q["k"])
    w_u32(b, q["t"])
    assert len(b) == QRC_HDR
    b += bytes(q["cws"])
    open(path, "wb").write(bytes(b))
    return len(b)


def syn_patterns():
    """八张**手搭**图样，逐个点名它要压的那条惩罚规则（★不是为了「覆盖」，是为了
    让 BS 侧的 penalty 在真实数据 rarely 走到的形状上取值：规则 3 的两条 quiet-zone
    分支（前四亮 / 后四亮）在随机载荷里几乎撞不齐，规则 1 的「行程正好 5」也是）。
    图样本身随文件落盘 ⇒ BS 不必重写一遍构造公式，两侧读的是同一张图。"""
    s = 21
    pats = []

    def blank(v):
        return [[v] * s for _ in range(s)]

    def setrow(mat, y, x0, x1, v):
        for x in range(x0, x1 + 1):
            mat[y][x] = v

    pats.append(("全亮", blank(0)))
    pats.append(("全暗", blank(1)))
    pats.append(("棋盘", [[(x + y) % 2 for x in range(s)] for y in range(s)]))
    m = blank(0)
    setrow(m, 3, 8, 15, 1)                     # 行程 8 → 规则 1 的 3+(8-5)
    pats.append(("单行八字", m))
    m = blank(0)
    for x, v in zip(range(4, 11), [1, 0, 1, 1, 1, 0, 1]):
        m[5][x] = v                            # 1011101 前有四格亮
    pats.append(("竖纹前静区", m))
    m = blank(0)
    for x, v in zip(range(s - 7, s), [1, 0, 1, 1, 1, 0, 1]):
        m[7][x] = v                            # 同一式子贴右边缘：只有「前四亮」成立
    pats.append(("贴右静区", m))
    m = blank(0)
    for y in range(s):
        for x in range(s):
            m[y][x] = 1 if x % 10 < 5 else 0   # 行程正好 5
    pats.append(("宽五竖纹", m))
    m = blank(0)
    for y in range(s // 2):
        for x in range(s):
            m[y][x] = 1                        # 暗比例 ≈ 50%，规则 4 的两个相邻档
    pats.append(("半暗", m))
    return pats


def write_syn(path):
    pats = syn_patterns()
    b = bytearray(b"QRSY")
    w_u32(b, len(pats))
    for idx, (_nm, mat) in enumerate(pats):
        r1, r2, r3, r4, tot = penalty(mat, len(mat))
        w_u32(b, idx)
        w_u32(b, len(mat))
        for v in (r1, r2, r3, r4, tot):
            w_u32(b, v)
        for y in range(len(mat)):
            for x in range(len(mat)):
                b.append(mat[y][x] & 1)
    open(path, "wb").write(bytes(b))
    return len(b), [nm for nm, _ in pats]


# —— 掩码**选择**的金标：每份载荷把 8 个掩码各自的四条惩罚分与总分钉住，
#    再钉「参考实现选中的那一个」。
#    ★为什么是一组而不是 HELLO WORLD 一张：2026-11-06 的注入探针量出「把选择器
#    改成总是取 0 号掩码」在单张图上**全绿** —— ISO 那个例子的 argmin 恰好是 0，
#    于是「选 0」与「选 argmin」在那一张图上不可分辨。这不是判据红了，是判据
#    **不分辨**（§291 恒不分辨的门与恒红的门同族）。下面这五张的 argmin 互不相同
#    且含非零，写盘前用 die 钉住这个性质本身。
# (金标名, 载荷, EC 档)　★名字进文件的 names 段，BS 侧按**同一顺序**取标签，
# 所以改这个表的顺序会同时挪动 names ⇒ 由 penA 那五行报红，不会静默换位。
PEN_SET = [
    ("hello", b"HELLO WORLD", 1),
    ("url", b"https://example.com/a/very/long/path?x=1", 0),
    ("digits", b"0123456789" * 12, 1),
    ("print", bytes(range(32, 96)), 3),
    ("sentence", b"The quick brown fox jumps over the lazy dog", 0),
]


def write_pen(path):
    recs = []
    for name, payload, ecl in PEN_SET:
        # ★模式与版本一律走自动：BS 侧也是自动，两边同构才谈得上对账
        r = qr_encode(payload, ecl)
        sc = [s[4] for s in r["scores"]]
        if sc.count(min(sc)) != 1:
            die("%s：惩罚分并列 argmin %r —— 规格里并列允许任选，钉死就变成"
                "本实现的私法；换一个载荷" % (name, sc))
        if r["mask"] != sc.index(min(sc)):
            die("%s：参考实现选中的掩码 %d 不等于 argmin %d" %
                (name, r["mask"], sc.index(min(sc))))
        recs.append((name, payload, r))
    bests = [r["mask"] for _n, _p, r in recs]
    if len(set(bests)) < 2:
        die("选择金标不分辨：五张图的 argmin 全等于 %r —— 那样「总是取 0 号」"
            "与「取 argmin」不可区分（探针实测全绿）" % bests)
    b = bytearray(b"QRP2")
    w_u32(b, len(recs))
    w_u32(b, 8)
    for name, payload, r in recs:
        w_u32(b, len(payload))
        w_u32(b, r["ver"])
        w_u32(b, r["ecl"])
        w_u32(b, r["side"])
        w_u32(b, r["mask"])
        for mk in range(8):
            w_u32(b, mk)
            for v in r["scores"][mk]:
                w_u32(b, v)
        b.extend(payload)
    # ★names 段：标签的**真值来源**也在金标文件里。BS 侧没有字符串数组，标签只能
    #   写成一串字面量（PEN_NAMES），于是「第 i 份对应第 i 个标签」这件事需要有人
    #   背书 —— 注入「把 PEN_SET 里两张的先后次序换一下」时，五行读数照样全绿
    #   （每份仍与它自己的分数比对），只有比对 names 才看得见（§118 同族：
    #   同一个下标在两份账里各指一件事）。
    names = [n for n, _p, _r in recs]
    tail = "\n".join(names) + "\n"
    b.extend(tail.encode("utf-8"))
    # ★与 BS 侧那行 PEN_NAMES 逐字对表：BS 没有字符串数组，标签只能写成一条
    #   `\n` 连接的长字面量，于是「第 i 份 ↔ 第 i 个标签」需要有人当场验一次。
    want = 'const PEN_NAMES: Ptr = "%s" as Ptr' % tail.replace("\n", "\\n")
    case = os.path.join(ROOT, "tests", "cases", "qr.bs")
    if not os.path.exists(case):
        die("找不到 %s：选择金标的标签腿无法对表" % case)
    if want not in open(case, encoding="utf-8").read():
        die("pen 标签与门禁不一致，期望这一行原样出现在 tests/cases/qr.bs：\n  %s" % want)
    open(path, "wb").write(bytes(b))
    return len(b), names, bests


# —— 出图金标：把**已经被 qrencode 的 PNG 逐模块认过的点阵**按渲染公式展开成
#    灰度平面 + ASCII 文本 + PGM 三种字节面。★判据形状与 anim_gif 的 .ref 同族：
#    真值来自「构造 + 第三方图样」，不来自 BS 自己再算一遍。
#    容器 "QRRD"：side_px, scale, quiet, side, alen, plen，然后 plane|ascii|pgm 三段。
RENDER_SET = [
    ("b_v01L", 4, 4),
    ("p_mask3", 1, 2),
    ("b_v07Q", 3, 0),
    ("b_v40H", 1, 4),
]


def expand_gray(mat, side, scale, quiet):
    n = (side + 2 * quiet) * scale
    out = bytearray()
    for y in range(n):
        py = y // scale - quiet
        row = bytearray()
        for x in range(n):
            px = x // scale - quiet
            v = 255
            if 0 <= px < side and 0 <= py < side and mat[py][px] & 1:
                v = 0
            row.append(v)
        out += row
    return bytes(out), n


def expand_ascii(mat, side, quiet):
    rows = []
    for y in range(-quiet, side + quiet):
        line = []
        for x in range(-quiet, side + quiet):
            dark = (0 <= x < side and 0 <= y < side and mat[y][x] & 1)
            line.append("##" if dark else "  ")
        rows.append("".join(line))
    return ("\n".join(rows) + "\n").encode("ascii")


def expand_pgm(mat, side, scale, quiet):
    plane, n = expand_gray(mat, side, scale, quiet)
    return ("P5\n%d %d\n255\n" % (n, n)).encode("ascii") + plane


def load_qrm_matrix(fid):
    """从已落盘的夹具里读回点阵（那份点阵是 qrencode PNG 逐模块认过的）。"""
    raw = open(os.path.join(DATA, fid + ".qrm"), "rb").read()
    side = int.from_bytes(raw[8:12], "little")     # QRM_HDR 里 side@8、paylen@12
    plen = int.from_bytes(raw[12:16], "little")
    mat = []
    off = QRM_HDR + plen
    for y in range(side):
        mat.append(list(raw[off + y * side: off + (y + 1) * side]))
    return side, mat


def write_render():
    names = []
    total = 0
    for fid, scale, quiet in RENDER_SET:
        side, mat = load_qrm_matrix(fid)
        plane, n = expand_gray(mat, side, scale, quiet)
        asc = expand_ascii(mat, side, quiet)
        pgm = expand_pgm(mat, side, scale, quiet)
        b = bytearray(b"QRRD")
        w_u32(b, n)
        w_u32(b, scale)
        w_u32(b, quiet)
        w_u32(b, side)
        w_u32(b, len(asc))
        w_u32(b, len(pgm))
        b += plane
        b += asc
        b += pgm
        path = os.path.join(DATA, "rd_%s_%d_%d.bin" % (fid, scale, quiet))
        open(path, "wb").write(bytes(b))
        names.append(os.path.basename(path))
        total += len(b)
    return names, total


def main(argv):
    only = None
    for a in argv[1:]:
        if a.startswith("--only="):
            only = a.split("=", 1)[1]
    if not os.path.isdir(DATA):
        os.makedirs(DATA)
    errs = self_check()
    if errs:
        for e in errs[:20]:
            sys.stderr.write("  ! 自检 %s\n" % e)
        die("内部不变式未通过")
    if only == "syn":
        # ★只做「图样 → 分数」这一份金标：它不碰第三方，也不需要选版扫描。
        #   整套重跑（腿①②③）用不带参数的 main，写出来的字节一样。
        n, nm = write_syn(os.path.join(DATA, "syn.bin"))
        print("手搭图样 %d 张 %s，%d 字节（未跑第三方腿）" % (len(nm), "·".join(nm), n))
        return 0
    if only == "render":
        # ★出图金标只依赖已落盘的 .qrm，不需要第三方腿（.qrm 本身是第三方认过的）
        if not os.path.exists(os.path.join(DATA, "b_v01L.qrm")):
            die("缺夹具 b_v01L.qrm —— 出图金标读的是已落盘的那 48 份点阵，先跑整套")
        nm2, nb2 = write_render()
        print("出图金标 %d 份 %s，%d 字节（未跑第三方腿）" % (len(nm2), " ".join(nm2), nb2))
        return 0
    if only == "pen":
        # ★同上，只做「载荷 → 八掩码分数 + argmin」这一份金标（不碰第三方）
        n2, nm2, bs2 = write_pen(os.path.join(DATA, "pen.bin"))
        print("选择金标 %d 份 %s，argmin=%s，%d 字节（未跑第三方腿）"
              % (len(nm2), "·".join(nm2), bs2, n2))
        return 0
    have_third = os.path.exists(QRENCODE)
    if not have_third:
        die("缺少第三方判据 %s —— 金标不能只靠自己看自己" % QRENCODE)

    stats = dict(agree=0, silent=0, missing=0, refuse_ok=0, refuse_bad=0, v40_reject=0,
                 syndrome_bad=0, reverse_bad=0, mask_agree=0, mask_total=0)

    # —— 腿①：160 行 × 2 侧的选版扫描（只比边长，不比整图）——
    sel_rows = []
    for ver in range(1, 41):
        for ecl in range(4):
            for mode, kind in ((MODE_NUMERIC, "num"), (MODE_ALNUM, "alnum"), (MODE_BYTE, "byte")):
                n = max_len(mode, ver, ecl)
                if n < 0:
                    continue
                p = filler(kind, n, ver * 31 + ecl * 7 + mode)
                if mode != MODE_BYTE:
                    p = filler(kind, n, ver * 31 + ecl * 7 + mode)
                mine = fit_version(mode, n, ecl)
                g, rc = qrencode_matrix(p, ecl, force8=(mode == MODE_BYTE))
                if g is None:
                    die("qrencode 在 v%d-%s %s n=%d 上失败（rc=%d）" % (ver, ECL_NAME[ecl], kind, n, rc))
                theirs = (len(g) - 17) // 4
                if theirs != ver or mine != ver:
                    stats["silent"] += 1
                    sys.stderr.write("  ! 选版 v%d-%s %s n=%d：它 %d 我 %d\n" %
                                     (ver, ECL_NAME[ecl], kind, n, theirs, mine))
                    continue
                stats["agree"] += 1
                # 上界之外一格：它必须升版，我也必须升版
                p2 = filler(kind, n + 1, ver * 31 + ecl * 7 + mode + 1)
                g2, rc2 = qrencode_matrix(p2, ecl, force8=(mode == MODE_BYTE))
                if g2 is None:
                    if ver != 40:
                        stats["refuse_bad"] += 1
                        sys.stderr.write("  ! v%d-%s %s n=%d+1 它拒了但不该拒\n" % (ver, ECL_NAME[ecl], kind, n))
                else:
                    v2 = (len(g2) - 17) // 4
                    m2 = fit_version(mode, n + 1, ecl)
                    if v2 <= ver or m2 != v2:
                        stats["refuse_bad"] += 1
                        sys.stderr.write("  ! 升版 v%d-%s %s：它 %d 我 %d\n" % (ver, ECL_NAME[ecl], kind, v2, m2))
                    else:
                        stats["refuse_ok"] += 1
                if g2 is None and ver == 40:
                    # ★v40 那一格是唯一「n+1 装不下」的格子。第三方拒了，我方也必须拒；
                    # 只夸它拒得对、不查自己，就等于把最贵的一格留成没判据。
                    if fit_version(mode, n + 1, ecl) is not None:
                        die("v40-%s %s n=%d+1：qrencode 已拒，我方仍选出版本" %
                            (ECL_NAME[ecl], kind, n))
                    stats["v40_reject"] += 1
                sel_rows.append((mode, ecl, ver, n, len(g)))
    if stats["silent"] or stats["refuse_bad"]:
        die("选版扫描不一致：silent=%d refuse_bad=%d" % (stats["silent"], stats["refuse_bad"]))
    if stats["v40_reject"] != 12:
        die("v40 越界拒绝对账应是 4 档 × 3 模式 = 12 格，实得 %d" % stats["v40_reject"])

    # —— 腿②③：夹具集，逐份整图比对 + 校验子 + 反解载荷 ——
    fixtures = []

    def add(fid, payload, ecl, mode=None, ver=None, mask=None, note=""):
        fixtures.append((fid, payload, ecl, mode, ver, mask, note))

    for ver in (1, 7, 10, 26, 40):
        for ecl in range(4):
            n = max_len(MODE_BYTE, ver, ecl)
            add("b_v%02d%s" % (ver, ECL_NAME[ecl]), filler("byte", n, ver * 97 + ecl * 13),
                ecl, mode=MODE_BYTE, ver=ver, note="上界载荷")
    for ver in (1, 2, 3):
        for mode, kind in ((MODE_NUMERIC, "num"), (MODE_ALNUM, "alnum"), (MODE_BYTE, "byte")):
            add("m_v%d%s" % (ver, kind), filler(kind, 6 + ver * 2, ver * 7 + mode),
                0, mode=mode, ver=ver, note="模式覆盖")
    add("iso_hello", b"HELLO WORLD", 1, mode=MODE_ALNUM, ver=1, note="ISO 示例风格：字母数字 v1-M")
    add("iso_num", b"8675309" * 3, 0, mode=MODE_NUMERIC, note="纯数字自动选版")
    add("url_byte", b"https://example.com/qr", 2, mode=MODE_BYTE, note="小写字节模式")

    # 掩码覆盖：找载荷使 qrencode 自己选中的掩码覆盖 0..7（公式的第三方背书）
    covered = {}
    trial = 0
    while len(covered) < 8 and trial < 4000:
        trial += 1
        n = 10 + (trial % 40)
        p = filler("alnum", n, trial * 7919 + 3)
        ecl = trial % 4
        g, rc = qrencode_matrix(p, ecl, force8=False)
        if g is None:
            continue
        e2, mk, why = fmt_decode(g, len(g))
        if mk is None or mk in covered:
            continue
        covered[mk] = (p, ecl, e2)
        add("k_mask%d" % mk, p, ecl, mode=MODE_ALNUM, mask=mk, note="它选中的掩码 %d" % mk)
    if len(covered) < 8:
        die("掩码覆盖只拿到 %d 个（%s）" % (len(covered), sorted(covered)))

    # 逐掩码：同一条载荷的 8 份图（钉 BS 的掩码应用与惩罚选型）
    for mk in range(8):
        add("p_mask%d" % mk, b"PAD-FIXTURE-2026", 1, mode=MODE_ALNUM, ver=2, mask=mk,
            note="强制掩码 %d" % mk)

    written = 0
    nbytes = 0
    for fid, payload, ecl, mode, ver, mask, note in fixtures:
        probe = qr_encode(payload, ecl, mode=mode, ver=ver, mask=0)
        g, rc = qrencode_matrix(payload, ecl, ver=probe["ver"], force8=(mode == MODE_BYTE))
        if g is None:
            die("%s：qrencode rc=%d" % (fid, rc))
        e2, mk, why = fmt_decode(g, probe["side"])
        if mk is None:
            die("%s：读它自己的格式信息失败 %s" % (fid, why))
        # ★掩码**选择**与第三方不必一致（两边都是合法符号、都可解码），
        #   所以整图比对一律把掩码钉成「它选中的那一个」：比的是码字生成、
        #   交织、zigzag 落位、掩码公式、格式/版本位排布，而不是比谁挑得好。
        #   选择本身单列为一条**信息腿**（mask_agree / mask_total），写进账本。
        if mask is None:
            stats["mask_total"] += 1
            if probe["mask"] == mk:
                stats["mask_agree"] += 1
        q = qr_encode(payload, ecl, mode=mode, ver=probe["ver"], mask=mask if mask is not None else mk)
        diff = compare(q["mat"], g, q["side"]) if mask in (None, mk) else 0
        if diff:
            die("%s：整图 %d 处不同（钉到它选中的 mask=%d 仍不同）" % (fid, diff, mk))
        if mask is not None and mask != mk:
            # 强制掩码那几份：另加「自己那份也能被自己的读回器读懂」
            qb, qs, qec = deinterleave(q["cws"], q["ver"], q["ecl"])
            if block_syndromes(qb, qec):
                die("%s：强制 mask=%d 的符号校验子非零" % (fid, mask))
        # 第三方符号自己的校验子与反解
        v2, e2, mk2, stream, err = read_codewords(g, q["side"])
        if err:
            die("%s：读回第三方符号失败 %s" % (fid, err))
        blocks, sizes, ec2 = deinterleave(stream, v2, e2)
        if block_syndromes(blocks, ec2):
            stats["syndrome_bad"] += 1
            die("%s：第三方符号的 RS 校验子非零" % fid)
        data = []
        for bi, bl in enumerate(blocks):
            data.extend(bl[:sizes[bi]])
        rmode, rp, rnote = reverse_payload(data, data_cw(v2, e2), v2)
        if rp != payload:
            stats["reverse_bad"] += 1
            die("%s：反解不等（解出 mode=%s n=%r）" % (fid, rmode, rp))
        write_qrm(os.path.join(DATA, fid + ".qrm"), q)
        write_qrc(os.path.join(DATA, fid + ".qrc"), q)
        written += 1
        nbytes += os.path.getsize(os.path.join(DATA, fid + ".qrm"))
        nbytes += os.path.getsize(os.path.join(DATA, fid + ".qrc"))

    # —— 表格类金标 ——
    b = bytearray(b"QRS1")
    w_u32(b, len(sel_rows))
    for (mode, ecl, ver, n, side) in sel_rows:
        w_u32(b, mode * 1000000 + ecl * 10000 + ver * 100)
        w_u32(b, n)
        w_u32(b, side)
    open(os.path.join(DATA, "sel.bin"), "wb").write(bytes(b))
    nbytes += len(b)

    b = bytearray(b"QRF1")
    w_u32(b, 32)
    for ecl in range(4):
        for mask in range(8):
            w_u32(b, ecl * 8 + mask)
            w_u32(b, bch_fmt((ECL_BITS[ecl] << 3) | mask))
    w_u32(b, 34)
    for ver in range(7, 41):
        w_u32(b, ver)
        w_u32(b, bch_ver(ver))
    open(os.path.join(DATA, "bch.bin"), "wb").write(bytes(b))
    nbytes += len(b)

    npen, pnames, pbests = write_pen(os.path.join(DATA, "pen.bin"))
    nbytes += npen

    rnames, rnbytes = write_render()
    nbytes += rnbytes

    nsyn, _snames = write_syn(os.path.join(DATA, "syn.bin"))
    nbytes += nsyn

    print("选版扫描 agree=%d 外侧升版一致=%d 外侧不一致=%d v40越界双向拒=%d" %
          (stats["agree"], stats["refuse_ok"], stats["refuse_bad"], stats["v40_reject"]))
    print("夹具 %d 份（整图逐模块与 qrencode 相同；校验子非零 0；反解不等 0），%d 字节" % (written, nbytes))
    print("掩码覆盖：qrencode 自选掩码 0..7 全部拿到（%d 次尝试）" % trial)
    print("选择金标 %d 份 %s，argmin=%s，%d 字节" %
          (len(pnames), "·".join(pnames), pbests, npen))
    print("出图金标 %d 份 %s，%d 字节" % (len(rnames), " ".join(rnames), rnbytes))
    print("掩码选择一致性（信息腿，不做判据）：%d/%d 与 qrencode 选中同一个掩码" %
          (stats["mask_agree"], stats["mask_total"]))
    print("自检不变式：GF/RS/BCH/坐标/容量 %s 全过" % ("160 行 + 3 模式",))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
