#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
§244 「**明拒**」那一批的夹具生成器：把 `L4-domain/codec/image/jpeg.bs` 头注里
**逐条点名**的拒绝理由，各自做成一张**只改那一个字段**的流，交给门禁
`tests/cases/jpeg_reject.bs` 钉住。

★为什么这些夹具要**从真流上翻字段**而不是凭空拼字节：拼出来的流往往**同时**坏在
好几处（长度、CRC、表顺序），于是它被拒的**真**原因不是我要钉的那一条 ——
本仓已经为这个病根付过三次账（§227「拒档要改在真字段上」、§224 把 `rej_sof1`
从拒档**转正**、§242 把 `rej_sof3` 的真因改判成「无损扫描参数非法」）。
捐赠者是**已在门禁里的真流** `tests/data/jpeg/rgb_444.jpg`
（libjpeg 产的 16x12 4:4:4 基线：APP0 + DQT×2 + SOF0 + DHT×4 + SOS + EOI），
每张夹具只动**一个字段**、其余字节一字不变 ⇒ 「被拒的原因就是这一条」是可查的。

★「只动一个字段」仍然**不等于**「动的只有那一条」。本轮把这一点也做成判据：
每张夹具都由门禁的**反向注入**证明承重（把对应那道守卫拆掉，那张必须从 REJECT
变 ACCEPT 或产错图）—— 若拆掉守卫它**照样被拒**，说明这张夹具坏在别处，
钉的不是那条理由（§242 的「夹具形状结构性退化」同一族）。

九条（名字 = 输出文件 = 门禁里的判线前缀）：
  `sof5` / `sof6` / `sof14`  SOF 的**标记字节**换成 0xC5/0xC6/0xCE。
      ★T.81 表 1：0xC5 = 差分顺序 DCT（哈夫曼，过程 5）、0xC6 = 差分渐进 DCT（哈夫曼，
        过程 7）、0xCE = **差分渐进算术**（过程 35）—— 三个都是**差分**族，
        「分层(hierarchical)」在表 1 里没有自己的标记，它是**用差分帧搭出来的**，
        旧注释把 0xCE 写成「分层无损算术」是两处错（过程与编码方式都错）。
      ★libjpeg 编不出差分/分层 ⇒ 这三张只能翻标记；与 `rej_sof11`（无损算术，0xCB）、
        `rej_sof13`（差分顺序算术，0xCD）同族，此前**只有 0xCB/0xCD 有格**。
  `samp0`                   第 2 个分量的采样字节 `h<<4|v` 写 **0x00**（h=0,v=0）。
      ★T.81 合法范围 1..4；已有 `rej_samp5`（h=5）钉**上界**，**下界 0 没格**。
  `qtzero`                  DQT 载荷里一个**量化值**写成 0（规范禁 0：除零）。
  `comp2`                   SOF 的 Nf 3→**2**（并同步删 SOS 里第三个分量说明、
      两处长度各减相应字节）⇒ 唯一异常是**分量数 2**（无标准色彩空间）。
      ★不动 SOS 的话它会先撞上「SOS 分量不在 SOF 里」，钉的就不是这一条了。
  `sosdup`                  SOS 第 2 个分量说明的 **ID 抄成第 1 个**（本扫描内重复）。
  `sosunk`                  SOS 第 2 个分量说明的 ID 改成 **0x99**（不在 SOF 里）。
  `qtundef`                 第 1 个分量的 **Tq 写 3**（SOF 只定义了 Tq 0/1）。

@usage: python3 tests/tools/jpeg_rej_markers.py            # 重新生成九张
@usage: python3 tests/tools/jpeg_rej_markers.py --referee   # 顺带打印外部 djpeg 的判决
@related: tests/cases/jpeg_reject.bs, tests/tools/inject_jpeg_reject.py
"""
import os
import struct
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DONOR = os.path.join(ROOT, 'tests', 'data', 'jpeg', 'rgb_444.jpg')
# ★第 ⑪ 张的捐赠者：渐进 SOF2 的真流（它自己的第一道扫描就是 DC-only 交错扫描）
PROG = os.path.join(ROOT, 'tests', 'data', 'jpeg', 'prog.jpg')
OUT = os.path.join(ROOT, 'tests', 'data', 'jpeg')
DJPEG = os.environ.get('JPEG_ARITH12_DJPEG', '/tmp/opencode/jt3/build/djpeg')

STANDALONE = frozenset([0xD8, 0xD9, 0x01, 0x00] + list(range(0xD0, 0xD8)))


def walk(buf):
    """回 [(标记, 标记所在偏移, 段长)]，段长只对带长度的段有意义。"""
    i = 2
    out = []
    n = len(buf)
    while i + 1 < n:
        if buf[i] != 0xFF:
            i += 1
            continue
        m = buf[i + 1]
        if m in STANDALONE:
            out.append((m, i, None))
            i += 2
            continue
        ln = struct.unpack('>H', bytes(buf[i + 2:i + 4]))[0]
        out.append((m, i, ln))
        i += 2 + ln
    return out


def locate(buf, marker):
    for m, off, ln in walk(buf):
        if m == marker:
            return off, ln
    raise SystemExit('捐赠流里没有标记 %02X' % marker)


def defined_tables(buf):
    """回 (已定义的 DC 表号集合, 已定义的 AC 表号集合)。

    ★一个 DHT 段可以**串**好几张表，所以要从段首按「Tc|Th + 16 个计数 + 符号」逐张走，
      不能按段数算（按段数会把后面的表漏掉 —— 本工具翻的是「表号**未定义**」，
      集合算错就等于翻到一张其实已定义的表上，夹具钉的理由立刻换人）。
    """
    dc = set()
    ac = set()
    for m, off, ln in walk(buf):
        if m != 0xC4:
            continue
        p = off + 4                 # ★载荷从标记后**第 4 字节**起（FF、C4、Lhi、Llo）
        end = off + 2 + ln
        while p < end:
            tc = buf[p]
            total = sum(buf[p + 1:p + 17])
            if tc >> 4 == 0:
                dc.add(tc & 0xF)
            else:
                ac.add(tc & 0xF)
            p += 1 + 16 + total
        if p != end:
            raise SystemExit('DHT@%d 里的表长算不齐（走到 %d，段尾 %d）⇒ 集合不可信'
                             % (off, p, end))
    return dc, ac


def scans(buf):
    """回 [(SOS 偏移, Ns, [(ID, Td<<4|Ta)…], Ss, Se, Ah, Al)]，只收形状自洽的。"""
    out = []
    for m, off, ln in walk(buf):
        if m != 0xDA:
            continue
        if buf[off] != 0xFF or buf[off + 1] != 0xDA:
            continue
        ns = buf[off + 4]
        if ln != 6 + 2 * ns:
            continue          # ★熵数据里也会撞出「FF DA」形状的字节串，长度对不上就丢
        specs = [(buf[off + 5 + 2 * i], buf[off + 6 + 2 * i]) for i in range(ns)]
        base = off + 5 + 2 * ns
        ahal = buf[base + 2]
        out.append((off, ns, specs, buf[base], buf[base + 1], ahal >> 4, ahal & 15))
    return out


def put16(buf, off, val):
    buf[off] = (val >> 8) & 0xFF
    buf[off + 1] = val & 0xFF


def build():
    src = bytearray(open(DONOR, 'rb').read())
    sof, soflen = locate(src, 0xC0)
    sos, soslen = locate(src, 0xDA)
    dqt, _ = locate(src, 0xDB)
    # SOF 载荷：P(1) Y(2) X(2) Nf(1) 然后 Nf × (ID, h<<4|v, Tq)
    nf = src[sof + 9]
    comp = sof + 10
    # SOS 载荷：Ns(1) 然后 Ns × (ID, Td<<4|Ta) 然后 Ss, Se, Ah/Al
    ns = src[sos + 4]
    spec = sos + 5
    made = []

    def emit(name, buf, why):
        path = os.path.join(OUT, 'rej_%s.jpg' % name)
        open(path, 'wb').write(bytes(buf))
        made.append((name, path, why))

    # ①②③ 换 SOF 标记字节（T.81 表 1：C5=差分顺序哈夫曼、C6=差分渐进哈夫曼、
    #     CE=差分渐进**算术**；「分层」不是标记，是差分帧搭出来的）
    for mk, nm, why in [(0xC5, 'sof5', 'SOF 标记=0xC5（差分顺序 DCT·哈夫曼，过程 5，未收）'),
                        (0xC6, 'sof6', 'SOF 标记=0xC6（差分渐进 DCT·哈夫曼，过程 7，未收）'),
                        (0xCE, 'sof14', 'SOF 标记=0xCE（差分渐进 DCT·算术，过程 35，未收）')]:
        b = bytearray(src)
        b[sof + 1] = mk
        emit(nm, b, why)

    # ④ 采样字节 h<<4|v = 0（第 2 个分量）
    b = bytearray(src)
    b[comp + 3 + 1] = 0x00
    emit('samp0', b, '第 2 分量采样 h=0,v=0（T.81 合法 1..4，下界）')

    # ⑤ 量化值写 0（第一段 DQT 的第 7 个值；+4 是 Tq/P，值从 +5 起）
    b = bytearray(src)
    b[dqt + 5 + 6] = 0
    emit('qtzero', b, 'DQT 里一个量化值=0（规范禁 0，反量化要除它）')

    # ⑥ 分量数 2：Nf 3→2、删掉**最后**那个分量三元组、段长 −3；
    #    同步把 SOS 的 Ns 3→2、删掉第三对分量说明、Ss/Se/AhAl 往前挪、段长 −2。
    b = bytearray(src)
    b[sof + 9] = nf - 1
    del b[comp + 3 * (nf - 1):comp + 3 * nf]
    put16(b, sof + 2, soflen - 3)
    # 删了三元组之后 SOS 的位置往前挪了 3
    sos2 = sos - 3
    b[sos2 + 4] = ns - 1
    del b[sos2 + 5 + 2 * (ns - 1):sos2 + 5 + 2 * ns]
    put16(b, sos2 + 2, soslen - 2)
    emit('comp2', b, 'SOF 的 Nf=2（无标准色彩空间；SOS 同步只报 2 个分量）')

    # ⑦ SOS 内重复：第 2 对的 ID 抄第 1 对
    b = bytearray(src)
    b[spec + 2] = b[spec]
    emit('sosdup', b, 'SOS 第 2 个分量说明的 ID 与第 1 个相同（本扫描内重复）')

    # ⑧ SOS 引用不存在的分量：第 2 对 ID 写 0x99
    b = bytearray(src)
    b[spec + 2] = 0x99
    emit('sosunk', b, 'SOS 第 2 个分量说明的 ID=0x99（不在 SOF 的分量表里）')

    # ⑨ 引用未定义的量化表：第 1 个分量的 Tq 写 3（本流只定义了 Tq 0/1）
    b = bytearray(src)
    b[comp + 2] = 3
    emit('qtundef', b, '第 1 分量 Tq=3（SOF 里只有 Tq 0/1 被定义）')

    # ⑩ 引用未定义的**哈夫曼表**（★与 `qtundef` 同一条点名理由的**另一半**：
    #    头注写的是「引用未定义的表」，`rej_qt4` 钉的是 DQT 的**表号**上界、
    #    `rej_ht4` 钉的是 DHT 的**表号**上界，而「SOS 指向一张**从没定义过**的表」
    #    此前只有量化表那半有格 ⇒ 补哈夫曼这半。Td/Ta 那个字节的高半字节是 DC 表号，
    #    本流只定义了 DC 0/1 与 AC 0/1 ⇒ 写 Td=2 是「在范围内的**未定义**表号」，
    #    不会先撞上 `dct > 3` 那道上界检查（那已由 `rej_ht4` 钉住）。
    b = bytearray(src)
    b[spec + 3] = 0x21          # 第 2 对分量说明：Td 1→**2**（未定义）、Ta 保持 1
    emit('htundef', b, 'SOS 第 2 分量 Td=2（哈夫曼 DC 表 2 从未被 DHT 定义）')

    # ⑪ ★**不该拒**的那一张（同一条点名理由的**豁免**）：无损/渐进的 **DC-only 扫描**
    #    里 Ta 按 T.81 A.2.4「无意义」⇒ 解码器**不许**要求那张 AC 表已定义。
    #    捐赠者换成 `prog.jpg`（渐进 SOF2，857 字节）：**它自己第一道扫描就是
    #    DC-only 交错扫描**（Ss=0 Se=0 Ah=0 Al=1），而此刻文件里**只定义了
    #    DC0/DC1**（AC 表要到后面的 AC 扫描才定义）⇒ 这一族豁免**本来就在被真流
    #    踩着**，只是从没被单独钉过（§204 当年修的就是「无条件要求 AC 表」把渐进
    #    DC 扫描挡回去的缺陷 —— 修了没钉，回归只会以「prog.jpg 像素飘」的形式出现）。
    #    翻法：把第一个分量说明的 Ta 从 0 写成 **3**（在本流里同样未定义）⇒
    #    唯一异常是「Ta 指一张未定义的 AC 表」，解码必须**照收**且像素一位不差。
    psrc = bytearray(open(PROG, 'rb').read())
    psos, psoslen = locate(psrc, 0xDA)          # ★只看**第一道** SOS
    pns = psrc[psos + 4]
    ss = psrc[psos + 4 + 2 * pns + 1]           # Ss
    se = psrc[psos + 4 + 2 * pns + 2]           # Se
    ahal = psrc[psos + 4 + 2 * pns + 3]         # Ah<<4|Al
    if not (ss == 0 and se == 0 and (ahal >> 4) == 0):
        raise SystemExit('prog.jpg 的第一道扫描不是 DC-only（Ss=%d Se=%d Ah=%d）'
                         '⇒ 这张夹具钉不住 A.2.4 那一格，先看清形状再改'
                         % (ss, se, ahal >> 4))
    ta = psos + 6                               # 第一个分量说明的 Td<<4|Ta
    pb = bytearray(psrc)
    pb[ta] = (pb[ta] & 0xF0) | 0x03             # 只动低半字节：Ta 0→3（未定义）
    if sum(1 for i in range(len(psrc)) if psrc[i] != pb[i]) != 1:
        raise SystemExit('prog 侧夹具与捐赠者差的不止一个字节')
    path = os.path.join(OUT, 'dconly_taundef.jpg')
    open(path, 'wb').write(bytes(pb))
    made.append(('dconly_taundef', path,
                 '渐进 DC-only 扫描（Ss=0 Se=0 Ah=0 Al=%d）的 Ta=3（未定义）：'
                 'A.2.4 说无意义 ⇒ 必须放行' % (ahal & 15)))

    # ---------- ⑫⑬⑭ 「**按扫描形状决定要不要那张表**」三条（§245） ----------
    #  共同的根据是 T.81 A.2.4：Td/Ta 只在**本次扫描真的会用到的那张表**上才有意义。
    #  ★三条都由 `djpeg` 逐条量过（`--referee` 会重跑），判决与本工具写死的期望一致：
    #      ⑫ DC 逐次逼近扫描（Ss=0 Se=0 Ah>0）Td→未定义  ⇒ djpeg **收**，-ppm 与原件相同
    #      ⑬ AC 扫描（Ss>=1）Td→未定义                 ⇒ djpeg **收**，同样逐字节相同
    #      ⑭ 基线/顺序扫描（Ss=0 Se=63）Ta→未定义       ⇒ djpeg **拒**
    #         「Huffman table 0x02 was not defined」
    #  ⇒ 本仓此前 DC 侧**无条件**要求表已定义（⑫⑬ 被误拒，比规范严）、
    #    AC 侧只查 `Ss!=0`（⑭ 走的是「空表解码撞死」的暗拒，比规范松），两头都错。
    pdc, pac = defined_tables(psrc)
    ps = scans(psrc)

    def pick(pred, why, many_ok=False):
        hit = [s for s in ps if pred(s)]
        if not hit:
            raise SystemExit('prog.jpg 里没有符合「%s」的扫描 ⇒ 无从翻起' % why)
        if len(hit) != 1 and not many_ok:
            raise SystemExit('prog.jpg 里符合「%s」的扫描有 %d 道（要 1 道）'
                             '⇒ 翻哪一道说不清，先看清形状再改' % (why, len(hit)))
        return hit[0]

    # ⑫ DC 逼近扫描：Ss=0、Se=0、Ah>0
    s12 = pick(lambda s: s[3] == 0 and s[4] == 0 and s[5] > 0,
               'Ss=0,Se=0,Ah>0 的 DC 逼近扫描')
    o12, ns12, sp12, ss12, se12, ah12, al12 = s12
    b = bytearray(psrc)
    b[o12 + 6] = (sp12[0][1] & 0x0F) | 0x20      # Td 0→2（★2 不在已定义的 DC 表里）
    if 2 in pdc or 2 > 3:
        raise SystemExit('prog.jpg 的 DC 表 2 其实已定义/越界 ⇒ 这张夹具翻的不是「未定义」')
    assert_1diff(psrc, b, 'dcref_undefTd')
    path = os.path.join(OUT, 'dcref_undefTd.jpg')
    open(path, 'wb').write(bytes(b))
    made.append(('dcref_undefTd', path,
                 'DC 逼近扫描（Ss=0 Se=0 Ah=%d Al=%d，偏移 %d）的第 1 分量 Td=2'
                 '（未定义）：该扫描每块只读 1 位修正位、**不查哈夫曼表** ⇒ 必须放行'
                 % (ah12, al12, o12 + 6)))

    # ⑬ AC 扫描：Ss>=1 ⇒ 扫描里没有 DC 系数，Td 整个是「无意义」位。
    #    ★prog.jpg 里这样的扫描有九道 ⇒ 取**最早**那道（Ss=1 Se=5，只编 DC 之外的
    #    低频 AC），形状由断言钉住；多道时不报「说不清」，但每一道都必须满足
    #    「Ns=1 且 Td=0」，否则翻出来的偏移就不是我说的那一个。
    s13 = pick(lambda s: s[3] >= 1 and s[1] == 1 and (s[2][0][1] >> 4) == 0,
               'Ns=1、Td=0、Ss>=1 的 AC 扫描', many_ok=True)
    o13, ns13, sp13, ss13, se13, ah13, al13 = s13
    b = bytearray(psrc)
    b[o13 + 6] = (sp13[0][1] & 0x0F) | 0x20
    if 2 in pdc:
        raise SystemExit('prog.jpg 的 DC 表 2 其实已定义 ⇒ 这张夹具翻的不是「未定义」')
    assert_1diff(psrc, b, 'acscan_undefTd')
    path = os.path.join(OUT, 'acscan_undefTd.jpg')
    open(path, 'wb').write(bytes(b))
    made.append(('acscan_undefTd', path,
                 'AC 扫描（Ss=%d Se=%d Ah=%d，偏移 %d）的第 1 分量 Td=2（未定义）：'
                 '本扫描不含 DC ⇒ Td 无意义 ⇒ 必须放行' % (ss13, se13, ah13, o13 + 6)))

    # ⑭ 基线扫描（Ss=0 Se=63）里 Ta 指一张未定义的 **AC** 表 ⇒ 该表**必须**被用到，
    #    引用未定义就是一条明拒。捐赠者回到 8 位基线 `rgb_444.jpg`（它只定义了
    #    DC 0/1、AC 0/1）。★翻低半字节（Ta），不动 Td ⇒ 与 ⑩（翻 Td）成一对。
    bsrc = bytearray(open(DONOR, 'rb').read())
    dcs, acs = defined_tables(bsrc)
    bs = scans(bsrc)
    if len(bs) != 1:
        raise SystemExit('rgb_444.jpg 不止一道扫描（%d 道）⇒ 偏移要重算' % len(bs))
    o14, ns14, sp14, ss14, se14, ah14, al14 = bs[0]
    if not (ss14 == 0 and se14 == 63 and ah14 == 0):
        raise SystemExit('rgb_444.jpg 不是基线顺序扫描（Ss=%d Se=%d Ah=%d）'
                         % (ss14, se14, ah14))
    if 2 in acs or 2 in dcs:
        raise SystemExit('供体里表号 2 已定义 ⇒ 翻不出「未定义」')
    b = bytearray(bsrc)
    b[o14 + 6] = (sp14[0][1] & 0xF0) | 0x02      # 第 1 对分量说明：Ta 0→**2**（未定义）
    assert_1diff(bsrc, b, 'htundefac')
    path = os.path.join(OUT, 'rej_htundefac.jpg')
    open(path, 'wb').write(bytes(b))
    made.append(('htundefac', path,
                 '基线扫描（Ss=0 Se=63）第 1 分量 Ta=2（AC 表 2 从未定义）：'
                 'AC 系数在本扫描内 ⇒ 表**必须**已定义 ⇒ 必须拒'))

    return made


def assert_1diff(a, b, name):
    if sum(1 for i in range(len(a)) if a[i] != b[i]) != 1:
        raise SystemExit('%s 与捐赠者差的不止一个字节 ⇒ 「唯一异常」这条前提崩了' % name)


def referee(paths):
    for p in paths:
        r = subprocess.run([DJPEG, '-nosmooth', '-outfile', '/dev/null', p],
                           capture_output=True)
        err = (r.stderr or b'').decode('utf-8', 'replace').strip().splitlines()
        print('  djpeg rc=%-3s %s' % (r.returncode, err[-1] if err else ''))


def main():
    made = build()
    print('捐赠流 %s（%d 字节，Nf/SOS 已按段表定位）' % (os.path.relpath(DONOR, ROOT),
                                                  len(open(DONOR, 'rb').read())))
    for name, path, why in made:
        print('wrote %s  # %s' % (os.path.relpath(path, ROOT), why))
    if '--referee' in sys.argv:
        referee([p for _, p, _ in made])
    return 0


if __name__ == '__main__':
    sys.exit(main())
