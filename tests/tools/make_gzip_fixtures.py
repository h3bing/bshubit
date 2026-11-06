#!/usr/bin/env python3
# 重新生成 tests/data/gzip/ 下的夹具。
# 与 make_deflate_fixtures.py 同一条理由：gzip 的压缩输出随实现/版本变化，
# 门禁要能在离线/异机复现——「用当下这台机器的 gzip 现压一份」会让金标
# 随环境漂移。需要更新夹具时显式跑本脚本，并把 diff 一起看。
#
# 覆盖面：
#   text/-9   常规文本（动态 Huffman 载荷，解压侧跨档）
#   rand/-9   不可压数据（载荷大概率 stored 块）
#   rep/-9    高重复（长距离匹配）
#   tiny/-1   level 1（固定 Huffman 载荷，跨压缩档）
#   empty/-9  空输入（零长载荷边界）
#   named/-9  手工构造 FNAME 头字段（FLG 跳读路径，gzip.compress 不产 FNAME）
import gzip, os, sys, zlib, struct

D = os.path.join(os.path.dirname(__file__), '..', 'data', 'gzip')
CASES = {
    'text':  (b'The quick brown fox jumps over the lazy dog. ' * 40, 9),
    'rand':  (bytes(range(256)) * 12, 9),
    'rep':   (b'ab' * 5000, 9),
    'tiny':  (b'x', 1),
    'empty': (b'', 9),
    'named': (b'hello gzip header fields', 9),
}

def main() -> int:
    os.makedirs(D, exist_ok=True)
    for name, (raw, lvl) in CASES.items():
        open(os.path.join(D, name + '.raw'), 'wb').write(raw)
        if name == 'named':
            # 手工构造带 FNAME 的 gzip 流：
            # 头 = 1f 8b 08 08 + MTIME(4,小端0) + XFL OS + 'named.txt' + NUL
            co = zlib.compressobj(lvl, zlib.DEFLATED, -15)
            payload = co.compress(raw) + co.flush()
            hdr = b'\x1f\x8b\x08\x08' + struct.pack('<I', 0) + b'\x00\xff' + b'named.txt\x00'
            crc = zlib.crc32(raw) & 0xffffffff
            out = hdr + payload + struct.pack('<II', crc, len(raw) & 0xffffffff)
            tag = 'FNAME'
        else:
            out = gzip.compress(raw, compresslevel=lvl, mtime=0)
            tag = 'level%d' % lvl
        open(os.path.join(D, name + '.gz'), 'wb').write(out)
        print('%s: raw=%d gz=%d %s' % (name, len(raw), len(out), tag))
    # ★多成员串联（RFC 1952 §2.3/§3）：一个 .gz 文件本来就是「成员流式串接」。
    #   旧解码器只解**第一个**成员就返回，后面的成员**静默丢掉**（回的长度看起来
    #   是个正数、内容也对，只有全长不对）—— 见 bug.md §277 缺陷⑤。
    #   外部裁判：python gzip 认串联流（下面断言实测，两个实现同一读数）。
    m1 = gzip.compress(CASES['text'][0], compresslevel=9, mtime=0)
    m2 = gzip.compress(CASES['rand'][0], compresslevel=0, mtime=0)   # 第二成员走 stored 载荷
    joined = m1 + m2
    expect = CASES['text'][0] + CASES['rand'][0]
    assert gzip.decompress(joined) == expect, 'python 不认这份串联流，夹具作废'
    open(os.path.join(D, 'multi.gz'), 'wb').write(joined)
    open(os.path.join(D, 'multi.raw'), 'wb').write(expect)
    print('multi: raw=%d gz=%d（%d + %d 两成员，python 外裁=%d 字节）' % (
        len(expect), len(joined), len(m1), len(m2), len(gzip.decompress(joined))))
    # 三成员档（成员数 3 才测得出「循环只走两轮」这一类 off-by-one）
    m3 = gzip.compress(CASES['tiny'][0], compresslevel=1, mtime=0)
    joined3 = m1 + m2 + m3
    expect3 = CASES['text'][0] + CASES['rand'][0] + CASES['tiny'][0]
    assert gzip.decompress(joined3) == expect3
    open(os.path.join(D, 'three.gz'), 'wb').write(joined3)
    open(os.path.join(D, 'three.raw'), 'wb').write(expect3)
    print('three: raw=%d gz=%d（三成员）' % (len(expect3), len(joined3)))
    return 0

if __name__ == '__main__':
    sys.exit(main())
