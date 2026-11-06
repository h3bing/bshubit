#!/usr/bin/env python3
# 重新生成 tests/data/lz4/ 与 tests/data/bzip2/ 下的夹具。
# 与 make_gzip_fixtures.py 同一条理由：压缩输出随实现/版本变化，
# 门禁要能离线/异机复现——入库而非现生成。
#
# LZ4 夹具：python lz4.frame 预生成（level 0 与 high_compression 两档、
# content_checksum 与免校验两档头、空输入边界）。
# bzip2 夹具：python bz2 预生成（level 1/9、高重复、二进制、空输入）。
#
# ★本轮补的形状（bug.md §277）——上面主档**一律 store_size=False**，而
#   python lz4.frame 的**默认**是 store_size=True（FLG=0x68 带 C.Size、
#   B.Indep 置位）：现实里最常被喂进来的那一档，本仓一条都不测，于是
#   「解不开 python 默认产物」这个缺陷在门禁全绿的状态下一直存在。
#     size.lz4  python 默认档（C.Size 在场）—— 缺陷①的独占证人
#     two.lz4   两帧串联（帧循环：第二帧接着写、各自验自己的 C.Size）
#     skip.lz4  可跳过帧 + 真数据帧（规格要求**跳过**而不是报错）
#     bchk.lz4  块校验档（B.Checksum，校验算在**压缩后**的块字节上）
#   bzip2 侧补 two.bz2：两条流串联（多流：每流各自 "BZh"+级别，
#   combined CRC 归零重算）——旧解码器解完第一流就停，多出来的流**静默丢掉**。
import bz2
import lz4.frame as lzf
import os
import struct
import sys

CASES = {
    'text':  b'The quick brown fox jumps over the lazy dog. ' * 40,
    'rand':  bytes(range(256)) * 12,
    'rep':   b'ab' * 5000,
    'tiny':  b'x',
    'empty': b'',
}


def skippable(payload: bytes) -> bytes:
    """LZ4 Frame 规格 §3.1.2：魔数 0x184D2A50..0x184D2A5F + 4 字节小端长度 + 内容。
    解码器必须整帧跳过（长度字段不算内容），而不是当坏帧报错。"""
    return struct.pack('<II', 0x184D2A50, len(payload)) + payload


# ★外部裁判在多帧这一档的**边界要说清**：python lz4.frame.decompress 只解
#   **第一帧**（实测：喂两帧只回第一帧内容、不报错也不提示还剩数据），
#   所以「整条流」拿不到 python 读数。这里的判据因此是两条：
#     ① 每一帧都由 python 亲手产出并**单独**验过（帧内容是外部实现证的）；
#     ② 「帧与帧首尾相接、各自独立」由规格 §3 定义，不是 python 私有行为。
#   不在这里再写一份 python 分帧器：那等于让**被测方自己的另一份实现**当裁判。
def frame_ok(name: str, z: bytes, raw: bytes) -> str:
    got = lzf.decompress(z)
    return 'python 单帧解=%d' % len(got) if got == raw else '不符(raw=%d)' % len(raw)


def main() -> int:
    dl = os.path.join(os.path.dirname(__file__), '..', 'data', 'lz4')
    os.makedirs(dl, exist_ok=True)
    for name, raw in CASES.items():
        open(os.path.join(dl, name + '.raw'), 'wb').write(raw)
        # 主档带内容校验（decode 的 xxHash 路径与门禁 C 段篡改档都靠它）
        c = lzf.compress(raw, content_checksum=True, store_size=False)
        open(os.path.join(dl, name + '.lz4'), 'wb').write(c)
        print('lz4/%s: raw=%d z=%d' % (name, len(raw), len(c)))
    # 免内容校验档（FLG content_checksum=0）
    c2 = lzf.compress(CASES['text'], content_checksum=False, store_size=False)
    open(os.path.join(dl, 'text.nochk.lz4'), 'wb').write(c2)
    open(os.path.join(dl, 'text.nochk.raw'), 'wb').write(CASES['text'])
    print('lz4/text.nochk: z=%d no-checksum' % len(c2))
    # python 默认档：C.Size 在场 + B.Indep（FLG 实测 0x68）
    c3 = lzf.compress(CASES['text'])
    open(os.path.join(dl, 'size.lz4'), 'wb').write(c3)
    open(os.path.join(dl, 'size.raw'), 'wb').write(CASES['text'])
    print('lz4/size: z=%d FLG=0x%02x store_size 默认 [%s]' % (len(c3), c3[4], frame_ok('size', c3, CASES['text'])))
    # 两帧串联（第二帧的内容接在第一帧之后）
    fa, fb = lzf.compress(CASES['text']), lzf.compress(CASES['rep'])
    c4 = fa + fb
    open(os.path.join(dl, 'two.lz4'), 'wb').write(c4)
    open(os.path.join(dl, 'two.raw'), 'wb').write(CASES['text'] + CASES['rep'])
    print('lz4/two: z=%d 两帧 raw=%d [%s + %s]' % (
        len(c4), len(CASES['text'] + CASES['rep']), frame_ok('two#1', fa, CASES['text']), frame_ok('two#2', fb, CASES['rep'])))
    # 可跳过帧 + 真数据帧
    fc = lzf.compress(CASES['tiny'])
    c5 = skippable(b'whatever-metadata-not-a-frame') + fc
    open(os.path.join(dl, 'skip.lz4'), 'wb').write(c5)
    open(os.path.join(dl, 'skip.raw'), 'wb').write(CASES['tiny'])
    print('lz4/skip: z=%d 跳过帧+真帧 [%s]' % (len(c5), frame_ok('skip', fc, CASES['tiny'])))
    # 块校验档（B.Checksum：算在压缩后的块字节上）
    c6 = lzf.compress(CASES['text'], block_checksum=True, store_size=False)
    open(os.path.join(dl, 'bchk.lz4'), 'wb').write(c6)
    open(os.path.join(dl, 'bchk.raw'), 'wb').write(CASES['text'])
    print('lz4/bchk: z=%d FLG=0x%02x [%s]' % (len(c6), c6[4], frame_ok('bchk', c6, CASES['text'])))

    db = os.path.join(os.path.dirname(__file__), '..', 'data', 'bzip2')
    os.makedirs(db, exist_ok=True)
    bcases = dict(CASES)
    bcases['bin'] = bytes((i * 37 + 11) & 255 for i in range(60000))
    for name, raw in bcases.items():
        lvl = 1 if name == 'tiny' else 9
        open(os.path.join(db, name + '.raw'), 'wb').write(raw)
        c = bz2.compress(raw, compresslevel=lvl)
        open(os.path.join(db, name + '.bz2'), 'wb').write(c)
        print('bzip2/%s: raw=%d z=%d level=%d' % (name, len(raw), len(c), lvl))
    # 两条流串联：内容 = 两段的拼接；级别不同（1 与 9），块数也不同
    s1 = bz2.compress(bcases['text'], compresslevel=9)
    s2 = bz2.compress(bcases['rand'], compresslevel=1)
    open(os.path.join(db, 'two.bz2'), 'wb').write(s1 + s2)
    open(os.path.join(db, 'two.raw'), 'wb').write(bcases['text'] + bcases['rand'])
    # bzip2 这一族**有**外部多流裁判：python bz2.decompress 认拼接流
    # （实测 True）——与 lz4 侧「python 只解第一帧」正好相反，两条都要写在账上。
    print('bzip2/two: z=%d 两流 raw=%d [python bz2 多流裁判=%s]' % (
        len(s1 + s2), len(bcases['text'] + bcases['rand']),
        bz2.decompress(s1 + s2) == bcases['text'] + bcases['rand']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
