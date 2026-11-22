#!/usr/bin/env python3
# ================================================================
# get_qr_ec_table.py —— 40×4 QR 分块表的**取数与校验**脚本（账本 T-IMG-QR）
#
# 为什么单独一个脚本：ISO/IEC 18004 Table 9 是 160 行 × 5 个整数的手抄高危区。
# 规矩（bug.md:769）：打表类常量一律由脚本打印后整段粘贴，人只核对长度。
# 本脚本干三件事：
#   ① 从公开镜像页（thonky 的 QR Code Tutorial，Table 9 的逐格转载）取回 160 行；
#   ② 用**页内没有的**恒等式校验每一行：
#        K == b1*d1 + b2*(d1+1)          （组2 每块比组1 多一个码字）
#        d2 == d1+1，块数 <= 数据码字数，四个字段都不越一个字节
#        同一版本四行的 T == K + (b1+b2)*ec **必须相同**（总码字数与校正级无关）
#      再加三个锚点：T(v1)=26、T(v2)=44、T(v40)=3706。
#   ③ 声明边界：①+② 只证明「160 行自相一致且取数没残缺」，**不证明**它与
#      ISO Table 9 相同。逐行的第三方裁判在 make_qr_fixtures.py 的**选版扫描**
#      里：每个 (v, ecl) 用 maxLen 与 maxLen+1 两侧夹住 qrencode 的版本选择
#      （`-8` 锁字节模式、`--strict-version` 关掉它的静默升版）⇒ K 错一行就红。
#      ★几何式（modules = side² - 定位 - 定时 - 格式 - 版本信息 - 校正图形）
#      本轮试过、**已从校验里删掉**：校正图形与定时线/版本信息区有重叠，
#      按 25 模块整块扣会少算，v40 差 7 个码字（3699 对 3706）—— 一条自己
#      就不严谨的式子放进校验里，只会制造假红并掩盖真错。
#
# 离线复算：取数需要网络；页改版时 ① 会直接报「行数不为 160」而不是静默给半张表。
# ================================================================
import re
import sys
import urllib.request

URL = "https://www.thonky.com/qr-code-tutorial/error-correction-table"
LE = {"L": 0, "M": 1, "Q": 2, "H": 3}
TAB = {}


def fetch(url=URL):
    with urllib.request.urlopen(url, timeout=25) as r:
        return r.read().decode("utf-8", "replace")


def num(s):
    s = re.sub(r"<[^>]+>", "", s)
    s = (s.replace("&nbsp;", " ")
           .replace("\\*", "*")
           .strip())
    m = re.match(r"^\s*(\d+)", s)
    return int(m.group(1)) if m else None


def parse(html):
    """返回 {(ver, ecl): (K, ec, b1, d1, b2, d2)}。"""
    tbl = re.search(r"<table[^>]*>.*?</table>", html, re.S)
    if not tbl:
        die("页面上找不到表格")
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", tbl.group(0), re.S)
    out = {}
    for tr in rows:
        tds = re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)
        if not tds:
            continue
        head = re.sub(r"<[^>]+>", "", tds[0]).strip()
        m = re.match(r"^(\d{1,2})-([LMQH])$", head)
        if not m:
            continue
        # 单元次序固定：tds[1]=K, [2]=ec, [3]=b1, [4]=d1, [5]=b2, [6]=d2；
        # tds[7] 是页面上那列 "(15*2) + (16*2) = 62" 的算式，**必须丢掉** ——
        # 它的第一个数字会被当成第 7 个值，把整行的列序挪歪。
        cells = [num(c) for c in (tds + [""] * 8)[1:7]]
        k, ec, b1, d1 = cells[0], cells[1], cells[2], cells[3]
        if None in (k, ec, b1, d1):
            die("行 %s 前两列读不全：%r" % (head, cells))
        b2, d2 = cells[4], cells[5]
        if b2 is None:
            b2, d2 = 0, d1 + 1
        elif d2 is None:
            die("行 %s 有组2 块数却没有组2 长度" % head)
        out[(int(m.group(1)), LE[m.group(2)])] = (k, ec, b1, d1, b2, d2)
    return out


def die(msg):
    sys.stderr.write("get_qr_ec_table: %s\n" % msg)
    sys.exit(2)


def block_total(ver, ecl):
    k, ec, b1, d1, b2, d2 = TAB[(ver, ecl)]
    return k + (b1 + b2) * ec


def verify(tab):
    """表内恒等式 + 三个锚点。★这一层**不是**最终裁判：它只能证明「160 行
    自相一致」，证不了「与 ISO Table 9 相同」。真正逐行的第三方裁判在
    make_qr_fixtures.py 的选版扫描里（每个 (v, ecl) 用 maxLen / maxLen+1
    两侧夹住 qrencode 的版本选择 ⇒ K 错一行就红）。"""
    errs = []
    for ver in range(1, 41):
        totals = set()
        for ecl in range(4):
            key = (ver, ecl)
            if key not in tab:
                errs.append("缺行 %d-%s" % (ver, "LMQH"[ecl]))
                continue
            k, ec, b1, d1, b2, d2 = tab[key]
            n = b1 + b2
            t = k + n * ec
            totals.add(t)
            if b1 * d1 + b2 * (d1 + 1) != k:
                errs.append("%d-%s K 求和 %d != %d" % (ver, "LMQH"[ecl], k, b1 * d1 + b2 * (d1 + 1)))
            if d2 != d1 + 1:
                errs.append("%d-%s d2 %d != d1+1 %d" % (ver, "LMQH"[ecl], d2, d1 + 1))
            if b2 and b2 * d2 != k - b1 * d1:
                errs.append("%d-%s 组2 拆分不自洽" % (ver, "LMQH"[ecl]))
            if n > k:
                errs.append("%d-%s 块数 %d > 数据码字 %d" % (ver, "LMQH"[ecl], n, k))
            for v in (ec, b1, d1, b2):
                if not (0 <= v <= 255):
                    errs.append("%d-%s 越字节界 %d" % (ver, "LMQH"[ecl], v))
        if len(totals) != 1:
            errs.append("版本 %d 四行总码字数不一致 %r" % (ver, sorted(totals)))
    # 三个锚点：v1 = 26、v2 = 44、v40 = 3706（这三格在多处独立文档里一致）
    for ver, want in ((1, 26), (2, 44), (40, 3706)):
        got = block_total(ver, 0)
        if got != want:
            errs.append("锚点 v%d T %d != %d" % (ver, got, want))
    return errs


def main():
    global TAB
    html = fetch()
    TAB = parse(html)
    if len(TAB) != 160:
        die("解析到 %d 行，不是 160 行（页面可能改版）" % len(TAB))
    errs = verify(TAB)
    if errs:
        for e in errs[:20]:
            sys.stderr.write("  ! %s\n" % e)
        die("校验未通过 %d 条" % len(errs))
    rows = []
    for ver in range(1, 41):
        for ecl in range(4):
            k, ec, b1, d1, b2, d2 = TAB[(ver, ecl)]
            rows.append((ver, ecl, ec, b1, d1, b2))
    print("# ==== QRC_ECB_TABLE_BEGIN ====（160 行，取数页见本文件头注）")
    print("QRC_ECB = [")
    for r in rows:
        print("    (%d, %d, %d, %d, %d, %d)," % r)
    print("]")
    print("# ==== QRC_ECB_TABLE_END ====")
    hexs = "".join("%02x%02x%02x%02x" % (r[2], r[3], r[4], r[5]) for r in rows)
    print()
    print("# BS 侧的表：每行 4 字节 (ec, b1, d1, b2)。K 与 T **不入表** ——")
    print("#   K = b1*d1 + b2*(d1+1)、T = K + (b1+b2)*ec 现场算，")
    print("#   这样「表与算式」谁被改错都会红（腿 A 的容量恒等式）。")
    print("const QRT_ECB_HEX: Ptr = \"%s\" as Ptr" % hexs)
    print("const QRT_ECB_BYTES = %d      # 160 行 × 4 字节" % (len(hexs) // 2))
    print("const QRT_ECB_HEXLEN = %d" % len(hexs))
    print()
    print("# 自检：十六进制串长度 %d ⇒ 解出 %d 字节 = 160 × 4" % (len(hexs), len(hexs) // 2))
    print("# 锚点：v1 T=%d  v2 T=%d  v40 T=%d" % (block_total(1, 0), block_total(2, 0), block_total(40, 0)))


if __name__ == "__main__":
    main()
