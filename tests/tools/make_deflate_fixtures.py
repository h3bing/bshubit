#!/usr/bin/env python3
# 重新生成 tests/data/deflate/ 下的夹具。
# **为什么入库而不是门禁现生成**：zlib 的压缩输出会随版本变化，而门禁要能在
# 离线/异机复现 —— 「用当下这台机器的 zlib 现压一份」会让金标随环境漂移。
# 需要更新夹具时显式跑本脚本，并把 diff 一起看（diff 里那串十六进制是正常的）。
#
# 后一半是**裸 deflate 流**（不经 zlib 容器）：多块形状与两条缺陷证人。
# 这些形状本仓解不出来过，而入库门禁的 zlib 档位（.z 那一族）**一条都不覆盖**
# —— bug.md §277 记的就是「门禁绿、外部实现解得开、本仓解不开」这一族。
import zlib, os, struct, sys

D = os.path.join(os.path.dirname(__file__), '..', 'data', 'deflate')
CASES = {
    'text':  b'The quick brown fox jumps over the lazy dog. ' * 40,
    # ★名字叫 `rand`，内容**不是随机数**而是「0..255 斜坡重复 12 遍」：
    #   实测 python `zlib.compress(…, 9)` 3072 → 305 字节（压掉十倍），
    #   所以它挡不住「压不动时界够不够」那一格（2026-10-31 量出，bug.md §281）。
    #   真正压不动的那份在下面单立为 `noise.raw`；这一份**留着不动** ——
    #   它是解码侧 A 段四档之一的既有夹具，改名会让金标整行漂移而没有收益。
    'rand':  bytes(range(256)) * 12,
    'rep':   b'ab' * 5000,
    'tiny':  b'x',
    'empty': b'',
}
# 编码侧专用的**压不动**输入（LCG，固定种子 ⇒ 逐字节可复现）。
# 立它只为一件事：`hub_zlib_encode` 的容量上界 `n + n/8 + 16` 是**按最坏情况**算的，
# 而上面那五份全都能压到原长的 1/10 —— 拿它们跑，界写宽一百倍也不会红。
# 本脚本自己先把它判一遍（见下面的 assert）：一份「名字叫压不动而实际压得动」的夹具
# 比没有夹具更坏（§118 账实不符那一族：名字是对调用方的承诺）。
NOISE = bytes(((i * 1103515245 + 12345 + i * i * 2654435761) >> ((i % 13) + 7)) & 255
              for i in range(4096))
# 26 字母周期：level 9 压 3000 字节给出 nlit=286 / ndist=10 ⇒ 码长总数 296，
# 越出 litlen 段（288 项）8 格 —— 动态码长表越界那条缺陷的**独占证人**
# （hub_deflate.bs 的 ★注释；越界只有 1 格的 rep.dyn 反而照旧解对）。
WIDE = (b'abcdefghijklmnopqrstuvwxyz' * 116)[:3000]
# Z_FULL_FLUSH 切段：动态块 ↔ 空 stored 块交替 —— stored 分支不推进读位那条
# 缺陷的证人（同一份数据单块压缩不触发，因为末尾单 stored 块本来就“看起来对”）。
P1 = b'The quick brown fox jumps over the lazy dog. ' * 20
P2 = bytes((i * 37 + 11) & 255 for i in range(1000))
P3 = b'zzz' * 400

# 编码侧的**真实源文**一档（缺口 T-CMP-DYNHUFF 的证人）：某份 `.bs` 源文的前 8192 字节。
# ★为什么取真文件而不现生成随机文本：这一格的实质读数就是「拿真实源文比 python
#   level9 差多少」—— 随机文本没有那种偏斜分布（注释是中文 UTF-8 三字节、代码是
#   ASCII 两簇），而**动态表赢就赢在偏斜分布上**，换成均匀随机读数就什么都不是了。
#   代价要说清：夹具是**入库**的，那个源文后来被改动时 `src.dyn.raw` 不会跟着变
#   （只有显式跑本脚本才重生成）⇒ 它代表的是**生成当日**的那份源文。这是入库夹具的
#   固有口径（与 §277 同源），不是缺陷；要更新就显式跑脚本、把金标 diff 一起看。
SRC_PATH = os.path.join(os.path.dirname(__file__), '..', '..', 'L1-base', 'hub_deflate.bs')
SRC_N = 8192


def raw_deflate(parts, high_flush=True) -> bytes:
    co = zlib.compressobj(9, zlib.DEFLATED, -15, 9, zlib.Z_DEFAULT_STRATEGY)
    out = b''
    for i, p in enumerate(parts):
        out += co.compress(p)
        if high_flush and i < len(parts) - 1:
            out += co.flush(zlib.Z_FULL_FLUSH)
    return out + co.flush()


def stored_prefix(n: int):
    """(块字节, 块内容)：BFINAL=0 / BTYPE=00，其后**字节对齐** LEN(2) NLEN(2) data(n)"""
    body = bytes((65 + i) % 251 for i in range(n))
    head = bytes([0]) + struct.pack('<HH', n, (~n) & 0xFFFF) + body
    return head, body


class BW:
    """定长码的位流写入：Huffman 码按 **MSB-first** 发射，整字节按 LSB-first 装。"""

    def __init__(self):
        self.bits = []

    def emit(self, code, n):
        for i in range(n - 1, -1, -1):
            self.bits.append((code >> i) & 1)

    def put(self, val, n):          # 额外位：LSB-first
        for i in range(n):
            self.bits.append((val >> i) & 1)

    def out(self) -> bytes:
        while len(self.bits) % 8:
            self.bits.append(0)
        b = bytearray()
        for i in range(0, len(self.bits), 8):
            v = 0
            for j in range(8):
                v |= self.bits[i + j] << j
            b.append(v)
        return bytes(b)


def fixed_dist_too_far() -> bytes:
    """合法帧 + **距离越过已写字节**的非法匹配：fixed 块里先写一个字面量，
    再发 dist 码 29（基址 24577、13 位额外）—— 已写只有 1 字节。
    判据：python zlib 对同一份字节报 'invalid distance too far back'（实测），
    本仓必回 INFLATE_ERR_DATA，而不是去读 out 缓冲之外的内存。"""
    bw = BW()
    bw.put(1, 1)                  # BFINAL=1
    bw.put(1, 2)                  # BTYPE=01 fixed
    bw.emit(0x41 + 48, 8)         # 字面量 'A'（fixed：0..143 → 8 位 = 值+48）
    bw.emit(258 - 256, 7)         # 长度 3（symbol 258，无额外位）
    bw.emit(29, 5)                # 距离码 29
    bw.put(0, 13)                 # 额外 0 ⇒ dist = 24577
    bw.emit(0, 7)                 # EOB（symbol 256）
    return bw.out()


def main() -> int:
    os.makedirs(D, exist_ok=True)
    # 夹具自证：`noise` 必须**真的压不动**，否则它挡不住最坏情况那一格。
    nz = zlib.compress(NOISE, 9)
    if len(nz) * 10 < len(NOISE) * 9:
        print(f'noise.raw 不合格：{len(NOISE)} → {len(nz)} 字节（压掉了，不是压不动）')
        return 1
    open(os.path.join(D, 'noise.raw'), 'wb').write(NOISE)
    print(f'noise.raw: raw={len(NOISE)} python zlib9={len(nz)}（编码侧最坏情况证人）')
    # 真实源文一档（见上面 SRC_PATH 那段注释）。★夹具**自证**：python level 9 在这份
    # 输入上必须真的选**动态块**（BTYPE=2）。不选就说明这份源文的字节分布不够偏斜，
    # 拿它当「动态档该赢的那一类输入」的证人是名实不符（§118 那一族：名字是对调用方的承诺）。
    with open(SRC_PATH, 'rb') as f:
        src = f.read()[:SRC_N]
    if len(src) < SRC_N:
        print(f'src.dyn.raw 不合格：{SRC_PATH} 只有 {len(src)} 字节，取不到 {SRC_N}')
        return 1
    c9 = zlib.compress(src, 9)
    btype = (c9[2] >> 1) & 3
    open(os.path.join(D, 'src.dyn.raw'), 'wb').write(src)
    print(f'src.dyn: raw={len(src)} python zlib9={len(c9)} BTYPE={btype}'
          f'（{"动态块，证人成立" if btype == 2 else "★不是动态块，这份夹具不能当偏斜分布的证人"}）')
    if btype != 2:
        return 1
    for name, raw in CASES.items():
        for lvl, tag in ((9, 'dyn'), (0, 'stored')):
            comp = zlib.compress(raw, lvl)
            btype = (comp[2] >> 1) & 3 if len(comp) > 2 else -1
            open(os.path.join(D, f'{name}.{tag}.z'), 'wb').write(comp)
            open(os.path.join(D, f'{name}.{tag}.raw'), 'wb').write(raw)
            print(f'{name}.{tag}: raw={len(raw)} z={len(comp)} BTYPE={btype}')
    # ---- 裸 deflate：多块 / 越界证人 ----
    # 单块动态（表越界证人）
    z = raw_deflate([WIDE], high_flush=False)
    open(os.path.join(D, 'wide.deflate'), 'wb').write(z)
    open(os.path.join(D, 'wide.deflate.raw'), 'wb').write(WIDE)
    print(f'wide.deflate: raw={len(WIDE)} z={len(z)}')
    # 多块混合（stored ↔ 动态交替）
    z = raw_deflate([P1, P2, P3])
    open(os.path.join(D, 'mb.deflate'), 'wb').write(z)
    open(os.path.join(D, 'mb.deflate.raw'), 'wb').write(P1 + P2 + P3)
    print(f'mb.deflate: raw={len(P1 + P2 + P3)} z={len(z)}')
    # stored 块**后面还有块**（stored 推进的独占证人）
    head, body = stored_prefix(2)
    tail = raw_deflate([WIDE], high_flush=False)
    open(os.path.join(D, 'sdy.deflate'), 'wb').write(head + tail)
    open(os.path.join(D, 'sdy.deflate.raw'), 'wb').write(body + WIDE)
    print(f'sdy.deflate: raw={len(body + WIDE)} z={len(head + tail)}')
    # 非法：距离越过已写字节（无 .raw —— 判据是**回专属错码**）
    bad = fixed_dist_too_far()
    open(os.path.join(D, 'rej_dist.deflate'), 'wb').write(bad)
    try:
        zlib.decompressobj(-15).decompress(bad)
        print('rej_dist.deflate: 外部裁判**没有**拒绝 ⇒ 这份夹具无效，别入库')
        return 1
    except Exception as exc:
        print(f'rej_dist.deflate: z={len(bad)} python 拒收（{exc}）')
    return 0


if __name__ == '__main__':
    sys.exit(main())
