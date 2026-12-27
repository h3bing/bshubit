#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
§261 AIFF 门禁夹具产出器 —— 样本**真值由构造给出**，裁判只负责「我编的它认」。

三条腿（缺一不进库，与 make_video_fixtures.py 同一套纪律）：
  ① **构造真值**：每张片子的样本是一张整数表（含满幅 / 满幅负 / ±1 / 普通值），
     期望的 f32 由 `raw / scale` 直接算出 —— 真值**不来自任何解析器**。
  ② **裸 struct 解析器**：本文件里 `bare_parse()` 逐块走 FORM/COMM/…/SSND，
     自己解 80-bit IEEE extended 采样率、自己按大端取样本。它是**元数据那一腿**的
     独立读数（与 ① 的构造参数对表），也是「奇数长度块补零字节」这条规则的**执行者**。
  ③ **第三方**：python stdlib `aifc`（`f.aiff()` 走非压缩 AIFF）。它**只当结构裁判**：
     它逐字节交回载荷、自己解 extended 采样率、认 COMM 的 ch/frames/bps —— 但它
     **从不解释样本值**（无符号转换、无端序转换），所以「8-bit 有没有符号」「24-bit
     是不是 packed」这两件事**不在它的判范围内**，只能靠 ① 的构造真值 + 文档参照。
     ★这一条边界是 2026-10-28 现场量的（`tests/cases/aiff.bs` 头注有全表）：早先这里
     写的是「它对 8-bit 给无符号原样」，那句话把「交回原始字节」误读成了「无符号」，
     而 8-bit 的口径就是从这里错进真值表的（bug.md §274）。
`a16_writ` 那张**由 aifc 写**（不是我写的字节），否则「读得懂」只在我自己写手的
形状上验过。`r_aifc` 是 aifc 的**缺省产物**（FORM/AIFC + FVER），本案当拒档钉住。

★一个踩过的坑，写在这里省别人的时间：`aifc` 的写手**缺省产 AIFF-C**，只有文件名以
`.aiff` 结尾或显式调 `f.aiff()` 才产非压缩 AIFF；而 `setcomptype('NONE', ...)` 传
**str** 会抛 `unsupported compression type`（它比的是 bytes）。

自检不过 ⇒ **一个字节都不写**（半套夹具比没有夹具更坏：门禁会吃旧夹具当真值）。

@usage: python3 tests/tools/make_aiff_fixtures.py          # 全量重建
@usage: python3 tests/tools/make_aiff_fixtures.py --check  # 只自检不落盘
@related: tests/cases/aiff.bs, L4-domain/codec/audio/aiff.bs, plans/gap_todo.bs (T-AUD-AIFF)
"""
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
import os
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, 'tests/data/audio')

# ----------------------------------------------------------------
# 一、80-bit IEEE extended（AIFF 的采样率就是它）
# ----------------------------------------------------------------
def ext2f(b10):
    """解 80-bit extended：exp(16) + mantissa(64)，返回整数值（本案只喂整数采样率）。"""
    exp = (b10[0] << 8) | b10[1]
    hi = int.from_bytes(b10[2:6], 'big')
    lo = int.from_bytes(b10[6:10], 'big')
    s = (exp >> 15) & 1
    e = exp & 0x7FFF
    if e == 0 and hi == 0 and lo == 0:
        return 0
    p = e - 16383                       # 指数偏置
    if p < 0 or p > 31:                 # 本案不需要小数采样率
        raise ValueError('extended out of integer range: e=%d hi=%08x' % (e, hi))
    # 整数采样率的 mantissa 低位必为 0（见 aiff_encode 的写法），故只取高 32 位
    if lo != 0:
        raise ValueError('fractional sample rate: lo=%08x' % lo)
    v = hi >> (31 - p)
    return -v if s else v


def f2ext(rate):
    """写 80-bit extended（只支持正整数采样率，与本仓 IR 的 U32 sample_rate 同域）。"""
    if rate <= 0:
        return b'\x00' * 10
    p = rate.bit_length() - 1
    if p > 31:
        raise ValueError('sample rate too large: %d' % rate)
    exp = 16383 + p
    hi = rate << (31 - p) & 0xFFFFFFFF
    lo = 0
    return struct.pack('>H', exp) + struct.pack('>I', hi) + struct.pack('>I', lo)


# ----------------------------------------------------------------
# 二、写手：FORM/AIFF + COMM(18) [+ 附加块] + SSND
# ----------------------------------------------------------------
def chunk(tag, payload):
    pad = b'\x00' if (len(payload) & 1) else b''
    return tag + struct.pack('>I', len(payload)) + payload + pad


def lie_chunk(tag, size, payload):
    """块长度**说谎**的夹具：声明 size 字节，实际只放 payload（不补 pad）。
    ★§265 在 wav 侧量出的那族：上一条的 size 大到把 I32 游标加绕成负数 ⇒
      只判「游标 + 8 > 文件长」放行负偏移 ⇒ 在缓冲区**之前**取字节，实测 core dump。"""
    return tag + struct.pack('>I', size) + payload


def comm(ch, frames, bps, rate, extra=b''):
    return chunk(b'COMM', struct.pack('>HIH', ch, frames, bps) + f2ext(rate) + extra)


def aiff_form(formtype, chunks):
    body = formtype + b''.join(chunks)
    return b'FORM' + struct.pack('>I', len(body)) + body


def pack_samples(vals, bps):
    """按 AIFF 的样本编码把整数表打成大端字节：**四档全是二进制补码**。

    ★8-bit 也是补码（有符号 [−128,127]），与 WAV 的「8-bit 无符号、零点在 128」**相反**。
      Apple AIFF-1.3 的原话是每个采样点存为「linear, 2's complement value」1..32 位宽；
      本文件此前把 8-bit 当无符号打表、又用同一个假设算真值，于是读侧与夹具**两侧自洽**、
      没有任何一档能照出口径反了（bug.md §274）。改这一处必须连 `aiff.bs` 的读侧一起改。
    """
    out = bytearray()
    for v in vals:
        if bps == 8:
            if not (-128 <= v <= 127):
                raise ValueError('8-bit signed sample out of range: %d' % v)
            out.append(v & 0xFF)
        elif bps in (16, 24, 32):
            n = bps // 8
            lim = 1 << (bps - 1)
            if not (-lim <= v <= lim - 1):
                raise ValueError('%d-bit sample out of range: %d' % (bps, v))
            b = (v & ((1 << bps) - 1)).to_bytes(n, 'big')
            out += b
        else:
            raise ValueError('unsupported bps in writer: %d' % bps)
    return bytes(out)


def ssnd(vals, bps, ch, offset=0, blksize=0):
    data = pack_samples(vals, bps)
    return chunk(b'SSND', struct.pack('>II', offset, blksize) + data)


# ----------------------------------------------------------------
# 三、裸 struct 解析器（元数据那一腿的独立读数）
# ----------------------------------------------------------------
def bare_parse(b):
    """逐块走一遍；返回 (formtype, comm_dict, ssnd_bytes)；坏文件抛 ValueError。"""
    if b[0:4] != b'FORM':
        raise ValueError('not FORM')
    formtype = b[8:12]
    i = 12
    cd = None
    ss = None
    while i + 8 <= len(b):
        tag = b[i:i + 4]
        size = struct.unpack('>I', b[i + 4:i + 8])[0]
        payload = b[i + 8:i + 8 + size]
        if len(payload) != size:
            raise ValueError('chunk %r truncated (size %d, have %d)' % (tag, size, len(payload)))
        if tag == b'COMM':
            ch = struct.unpack('>H', payload[0:2])[0]
            frames = struct.unpack('>I', payload[2:6])[0]
            bps = struct.unpack('>H', payload[6:8])[0]
            rate = ext2f(payload[8:18])
            cd = dict(ch=ch, frames=frames, bps=bps, rate=rate, size=size)
        elif tag == b'SSND':
            ss = payload[8:]
        i += 8 + size + (size & 1)       # ★奇数长度块后面那一个补零字节
    if cd is None:
        raise ValueError('no COMM')
    return formtype, cd, ss


def unpack_samples(raw, bps, ch, frames):
    need = frames * ch * (bps // 8)
    if len(raw) < need:
        raise ValueError('SSND too short: %d < %d' % (len(raw), need))
    n = bps // 8
    vals = []
    for k in range(frames * ch):
        v = int.from_bytes(raw[k * n:(k + 1) * n], 'big')
        if bps == 8:
            vals.append(v - 256 if v >= 128 else v)   # 8-bit 是**有符号**补码（与 WAV 相反）
        else:
            vals.append(v - (1 << bps) if v >= (1 << (bps - 1)) else v)
    return vals


# ★32-bit 的满幅取 **2^31**（不是 2^32）—— 与本仓既有的 `wav.bs` 同口径，
#   两份解码器给同一个 HubAudio 时必须同一个数，否则「统一内部表示」是假的。
#   ★四档的**尺子**相同（满幅 2^(bits-1)）但**符号口径**只有 AIFF 一侧全档有符号：
#   WAV 的 8-bit 是无符号零点 128。这一对不是一处疏漏，是两个容器的定义如此。
SCALE = {8: 128.0, 16: 32768.0, 24: 8388608.0, 32: 2147483648.0}


def normalized(vals, bps):
    """期望的 f32：四档一律 `v / 2^(bits-1)`，v 是**有符号补码**读数。"""
    return [v / SCALE[bps] for v in vals]


# ----------------------------------------------------------------
# 四、夹具定义（真值 = 这张整数表，不是任何解析器的读数）
# ----------------------------------------------------------------
def V(ch, frames, per):
    """按 (帧, 声道) 展开一张整数表；per() 给的就是**有符号补码**值（四档同形）。"""
    out = []
    for i in range(frames):
        for c in range(ch):
            out.append(per(i, c))
    return out


FIX = []


def add(name, formtype, chunks, ch, bps, rate, frames, vals, thirdparty=False):
    FIX.append(dict(name=name, formtype=formtype, chunks=chunks, ch=ch, bps=bps,
                    rate=rate, frames=frames, vals=vals, thirdparty=thirdparty))


# —— 正例（六张）
# ★8-bit 那张的真值表是**有符号补码**档：满幅两端 −128 / +127（写成字节就是 0x80 / 0x7F，
#   正是符号位那一位翻转的两个值 ⇒ 口径反了它们必不相等）、零点 0、以及 ±1 这一对
#   （相邻互不相同，§146 的「同值巧合会让偏移类缺陷隐身」在这里同样成立）。
A8_1 = (-128, 127, 0, -1, 1, -43)
add('a8_mono', b'AIFF',
    [comm(1, 6, 8, 22050),
     ssnd(V(1, 6, lambda i, c: A8_1[i]), 8, 1)],
    1, 8, 22050, 6, V(1, 6, lambda i, c: A8_1[i]))

S16_2 = (32767, -32768, 1, -1, 12345, -23456, 1000, -9999,
         255, -256, 4096, -4097, 32766, -32767, 2, 0)
add('a16_stereo', b'AIFF',
    [comm(2, 8, 16, 48000),
     ssnd(V(2, 8, lambda i, c: S16_2[2 * i + c]), 16, 2)],
    2, 16, 48000, 8, V(2, 8, lambda i, c: S16_2[2 * i + c]))

# 多声道一张：4 声道 × 4 帧。AIFF **没有**声道布局字段 ⇒ 本案解出来 `layout` 恒
# 「未声明」，门禁那一格 `a16_ch4.lay rc=0` 钉的就是「能读通、但不编造声道身份」。
# 逐声道取值互不相同（同值巧合会让「列序错」这种缺陷在判据里隐身，§261/§263 同族）。
add('a16_ch4', b'AIFF',
    [comm(4, 4, 16, 22050),
     ssnd(V(4, 4, lambda i, c: S16_2[4 * i + c]), 16, 4)],
    4, 16, 22050, 4, V(4, 4, lambda i, c: S16_2[4 * i + c]))

add('a24_mono', b'AIFF',
    [comm(1, 7, 24, 44100),
     ssnd(V(1, 7, lambda i, c: [8388607, -8388608, 0, 1, -1, 65536, -65537][i]), 24, 1)],
    1, 24, 44100, 7, V(1, 7, lambda i, c: [8388607, -8388608, 0, 1, -1, 65536, -65537][i]))

# 32-bit 那张的取值全部是 **f32 精确可表示**的整数（≤24 位有效位，或 2 的幂），
# 否则「(v as F32)/2^31」与 python 的「round_f32(v/2^31)」会因**先取整再缩放**
# 差 1 LSB —— 金标就要么逐位相等要么别看 32-bit（bug.md §261）。
S32_2 = (1073741824, -1073741824, 65536, -65536, 2147483520,
         -2147483648, 256, -256, 1, 0)
add('a32_stereo', b'AIFF',
    [comm(2, 5, 32, 8000),
     ssnd(V(2, 5, lambda i, c: S32_2[2 * i + c]), 32, 2)],
    2, 32, 8000, 5, V(2, 5, lambda i, c: S32_2[2 * i + c]))

# 带**奇数长度附加块**的一张：NAME(5 字节) ⇒ 后面必须补一个零字节，否则 SSND 错位
add('a16_extra', b'AIFF',
    [comm(1, 6, 16, 11025),
     chunk(b'NAME', b'abcde'),                      # size=5 ⇒ 写手补一个 pad 字节
     chunk(b'TEXT', struct.pack('>I', 0)),           # 偶数长度块紧随其后
     ssnd(V(1, 6, lambda i, c: [0, 32767, -32768, 7, -7, 1][i]), 16, 1)],
    1, 16, 11025, 6, V(1, 6, lambda i, c: [0, 32767, -32768, 7, -7, 1][i]))

# SSND offset≠0 的一张（§324）：数据区 = 8 字节垫料 + 4 帧样本。规范（AIFF 1.3 /
# `p. 23`）说 soundData 内偏移 offset 处才是第一样本 ⇒ 真值 = 从 +8 起的平面。
# ★python `aifc` 不消费 offset（从 data[0] 读）⇒ 本张的真值是**规范手算**，
#   与 aifc 的读数**有意不一致**（裁判分歧已在 bug.md §324 记账），不是缺陷。
OFF8_PAD = bytes(range(8))
OFF8_V = (300, -300, 12345, -12345)
# ★不能用 ssnd()：它会对 vals 再跑一次 pack_samples；这里数据区自带 8 字节
#   垫料，手工拼块（offset=8, blksize=1）
add('a16_off8', b'AIFF',
    [comm(1, 4, 16, 32000),
     chunk(b'SSND', struct.pack('>II', 8, 1) + OFF8_PAD + pack_samples(OFF8_V, 16))],
    1, 16, 32000, 4, list(OFF8_V))

# —— 拒档（十张）：只写图、不写真值
#   ★每条都注了「为什么是坏文件」与「本仓解码器**现在**怎么处理它」——
#     后者由门禁量，不由这里声明。特别地：`r_biglie` / `r_trunc` 两条在修好
#     「帧数不对照 SSND 长度」之前**会让解码器越过缓冲区尾去读**，所以
#     pass-1 记录当前读数时门禁**不碰**它们（越界读出来的数不是读数，是噪声）；
#     修好后它们变成「分配之前就被拒」，此时才进判据。
REJ = []


def add_rej(name, formtype, chunks, ch, bps, rate, frames, vals=None, why=''):
    REJ.append(dict(name=name, formtype=formtype, chunks=chunks, ch=ch, bps=bps,
                    rate=rate, frames=frames, vals=vals, why=why))


add_rej('r_magic', b'AIFX',
        [comm(1, 4, 16, 44100), ssnd(V(1, 4, lambda i, c: i), 16, 1)], 1, 16, 44100, 4,
        why='FORM 子型是 AIFX（Apple 的**原生字节序**变体，样本是**小端**）—— 本案明拒')
add_rej('r_short', b'AIFF', [comm(1, 4, 16, 44100)], 1, 16, 44100, 4,
        why='只有 FORM+COMM，连 SSND 的头都放不下（< 54 字节的最短合法 AIFF）')
add_rej('r_nossnd', b'AIFF',
        [comm(1, 4, 16, 44100), chunk(b'NAME', b'music name here!!')], 1, 16, 44100, 4,
        why='全文件没有 SSND；NAME 载荷 16 字节 ⇒ 文件 62 字节，**越过** 54 那道长度闸，'
            '拒因是块扫描找不到 SSND 而不是「太短」')
add_rej('r_badbps', b'AIFF',
        [comm(1, 4, 12, 44100), ssnd(V(1, 4, lambda i, c: i), 16, 1)], 1, 12, 44100, 4,
        why='COMM 位深 12 —— AIFF 只有 8/16/24/32 整数档，12 位没有定义')
add_rej('r_chzero', b'AIFF',
        [comm(0, 4, 16, 44100), ssnd(V(1, 4, lambda i, c: i), 16, 1)], 0, 16, 44100, 4,
        why='声道数 0 ⇒ 帧大小为 0，帧数无从定义')
add_rej('r_chmax', b'AIFF',
        [comm(65, 1, 16, 44100), ssnd(V(65, 1, lambda i, c: c - 32), 16, 65)],
        65, 16, 44100, 1,
        why='声道数 65 —— 越 `HUB_AUDIO_MAX_CH`。★SSND **给足完整一帧**（65×2=130 字节），'
            '于是「帧数对不对得上样本区」那些判据全都过得去，拒因只剩那道上限'
            '（§265 在 wav 侧同一手法：一条守卫单独承重，不给第二条守卫顶包的机会）')
add_rej('r_chunkrun', b'AIFF',
        [comm(2, 4, 16, 44100), lie_chunk(b'LIST', 0x7FFFFFE0, b'INFOjunk'),
         ssnd(V(2, 4, lambda i, c: S16_2[2 * i + c]), 16, 2)],
        2, 16, 44100, 4,
        why='LIST 块自称 0x7FFFFFE0 字节 ⇒ 块游标在 I32 里**加绕成负数**。只判'
            '「游标 + 8 > 文件长」会放行负偏移，于是**在缓冲区之前**取字节。'
            '★修前实测：`aiff_decode` 直接 **core dump**（不是回空指针）。这与 §265 在 '
            'wav 侧量出的是同族缺陷 —— 同一族在第二支 codec 上**第二次复发**，'
            '因为 §261 那轮只修了 AIFF 的 SSND 边界，没人替它盘一遍块走查')
add_rej('r_commover', b'AIFF',
        [chunk(b'COMM', struct.pack('>HIH', 1, 4, 16) + f2ext(44100) + b'\x00' * 20),
         ssnd(V(1, 4, lambda i, c: i), 16, 1)], 1, 16, 44100, 4,
        vals=dict(comm_size=40),
        why='COMM 实际载荷 38 字节却**声明** 40 ⇒ 块扫描的游标比真实布局快 2 字节，'
            '后面每个块都错位')
add_rej('r_commshort', b'AIFF',
        [chunk(b'COMM', struct.pack('>HIH', 1, 4, 16)),
         chunk(b'ANNO', b'x' * 16),
         ssnd(V(1, 4, lambda i, c: i), 16, 1)], 1, 16, 44100, 4,
        why='COMM 只有 8 字节（ch/frames/bps，**没有** 80-bit 采样率）—— 那是 AIFF-C 的'
            '形状；非压缩 AIFF 的 COMM 至少 18 字节，读不到率就不能编一个出来')
add_rej('r_liessnd', b'AIFF',
        [comm(1, 8, 16, 44100),
         ssnd(V(1, 4, lambda i, c: [1, 2, 3, 4][i]), 16, 1),
         chunk(b'ANNO', b'\x00' * 8)], 1, 16, 44100, 8,
        vals=dict(truth_frames=4),
        why='COMM 声明 8 帧而 SSND 只有 4 帧的样本。★这条**故意不砍文件**：紧随其后放一个'
            '合法的 ANNO 块（载荷 8 个零字节），于是"多读的那 16 字节"**落在缓冲区内** —— '
            '读出来的样本是**下一个块的标签和长度**，数值确定、可入库；若直接截短，'
            '读的是堆外垃圾，金标写不出第二个一模一样的数')
add_rej('r_ssndoff', b'AIFF',
        [comm(1, 4, 16, 32000), ssnd(V(1, 6, lambda i, c: i + 1), 16, 1,
                                      offset=1000, blksize=2)], 1, 16, 32000, 4,
        why='SSND 的 offset=1000，**越出** SSND 数据区（载荷只有 12 字节）——'
            '「按规范平移」落点在缓冲区外 ⇒ 本仓**明拒**（§324 起：offset 非零'
            '本身已是**可解**的（a16_off8 那张按规范平移、真值手算入库），'
            '拒的只是越界那一档。实测 python `aifc` 不消费这个字段（offset=4 时'
            '照样从 data[0] 读，2026-10-27 量）⇒ 正例的对照读数只能规范手算，'
            '金标里已注明这是裁判分歧而非本仓缺陷（gap_todo：T-AUD-AIFF-OFFSET）')
add_rej('r_trunc', b'AIFF',
        [comm(2, 8, 16, 48000), ssnd(V(2, 8, lambda i, c: 100 + i), 16, 2)],
        2, 16, 48000, 8, vals=dict(cut=True),
        why='SSND **声明** 40 字节载荷，文件被砍掉尾上 10 字节 ⇒ 声明与实有不一致')
add_rej('r_biglie', b'AIFF',
        [comm(1, 100000, 16, 44100), ssnd(V(1, 4, lambda i, c: i), 16, 1)],
        1, 16, 44100, 100000, vals=dict(truth_frames=4),
        why='COMM 谎报 100000 帧而 SSND 只有 4 帧 —— 按 frames 分配就吃掉 400 KB、'
            '按 frames 读就越界 200 KB（本条是那一族的**后果**证据，与 r_liessnd 同根因）')


# ----------------------------------------------------------------
# 五、第三方写手那一张（aifc），以及 aifc 的缺省产物（AIFF-C，拒档）
# ----------------------------------------------------------------
def make_with_aifc(tmp):
    import aifc
    vals = [32767, -32768, 1234, -5678, 0, 1, -1, 30000]
    nch, rate = 2, 16000
    frames = len(vals) // nch
    path = os.path.join(tmp, 'a16_writ.aif')
    f = aifc.open(path, 'wb')
    f.aiff()                                  # ★不调就用 AIFF-C（aifc 的缺省）
    f.setnchannels(nch)
    f.setsampwidth(2)
    f.setframerate(rate)
    f.setcomptype(b'NONE', b'not compressed')  # ★bytes，不是 str
    f.writeframes(b''.join(struct.pack('>h', v) for v in vals))
    f.close()
    b = open(path, 'rb').read()
    # AIFF-C 那张（拒档）：同一份样本，走缺省写手
    cpath = os.path.join(tmp, 'r_aifc.aif')
    g = aifc.open(cpath, 'wb')
    g.setnchannels(nch)
    g.setsampwidth(2)
    g.setframerate(rate)
    g.setcomptype(b'NONE', b'not compressed')
    g.writeframes(b''.join(struct.pack('>h', v) for v in vals))
    g.close()
    return path, vals, nch, rate, frames, cpath


# ----------------------------------------------------------------
# 六、ref 文件：AREF + u32 ch + u32 bps + u32 rate + u32 frames + f32[frames*ch]
# ----------------------------------------------------------------
def ref_bytes(ch, bps, rate, frames, fvals):
    out = bytearray(b'AREF')
    out += struct.pack('<IIII', ch, bps, rate, frames)
    for v in fvals:
        out += struct.pack('<f', v)
    return bytes(out)


def build():
    """全部在内存里造好 + 自检；任何一条不过就抛异常，一个字节也不写。"""
    import aifc
    items = []
    for fx in FIX:
        b = aiff_form(fx['formtype'], fx['chunks'])
        ft, cd, ss = bare_parse(b)
        if ft != b'AIFF':
            raise AssertionError('%s: formtype %r' % (fx['name'], ft))
        for k, v in (('ch', fx['ch']), ('bps', fx['bps']), ('frames', fx['frames']),
                     ('rate', fx['rate'])):
            if cd[k] != v:
                raise AssertionError('%s: COMM %s=%r want %r' % (fx['name'], k, cd[k], v))
        raw_ss = ss
        if fx['name'] == 'a16_off8':
            # 规范：第一样本在 soundData 内偏移 offset 处（§324）；裸解析同样平移
            raw_ss = ss[8:]
        vals = unpack_samples(raw_ss, fx['bps'], fx['ch'], fx['frames'])
        if vals != fx['vals']:
            raise AssertionError('%s: 样本回读不等于构造真值\n  got %r\n want %r'
                                 % (fx['name'], vals[:8], fx['vals'][:8]))
        # 第三方裁判腿：把字节交给 aifc，参数与样本都必须一致
        path = str(_TEMP / 'referee_%s.aif' % fx['name'])
        open(path, 'wb').write(b)
        a = aifc.open(path, 'rb')
        p = a.getparams()
        raw = a.readframes(a.getnframes())
        a.close()
        if (p.nchannels, p.sampwidth, p.framerate, p.nframes) != \
                (fx['ch'], fx['bps'] // 8, fx['rate'], fx['frames']):
            raise AssertionError('%s: aifc 参数 %r 不等于构造参数' % (fx['name'], p))
        if p.comptype != b'NONE':
            raise AssertionError('%s: aifc comptype=%r' % (fx['name'], p.comptype))
        if fx['name'] == 'a16_off8':
            # aifc 不消费 SSND offset（从 data[0] 读）⇒ 读回的是垫料而非样本。
            # 这正是 §324 记账的裁判分歧：真值以规范手算为准，aifc 腿跳过字节比对。
            pass
        elif raw != ss:
            raise AssertionError('%s: aifc 读回的样本字节与裸解析器不一致' % fx['name'])
        fvals = normalized(fx['vals'], fx['bps'])
        items.append((fx['name'] + '.aif', b, ref_bytes(fx['ch'], fx['bps'], fx['rate'],
                                                       fx['frames'], fvals)))
        os.remove(path)

    # 拒档：只要求「是坏文件」这件事本身由裸解析器/构造说清，不写真值
    for rj in REJ:
        b = aiff_form(rj['formtype'], rj['chunks'])
        extra = rj['vals'] or {}
        if extra.get('cut'):
            b = b[:len(b) - 10]
        if extra.get('comm_size'):
            # 重写 COMM 的 size 字段（块扫描会按它跑到文件外）
            b = b[:16] + struct.pack('>I', extra['comm_size']) + b[20:]
        if rj['formtype'] != b'AIFF' and rj['name'] != 'r_magic':
            raise AssertionError(rj['name'])
        items.append((rj['name'] + '.aif', b, None))

    # aifc 自己写的正例 + 它的缺省产物（AIFF-C）当拒档
    tmp = str(_TEMP / ('aifc_%d' % os.getpid()))
    os.makedirs(tmp, exist_ok=True)
    path, vals, nch, rate, frames, cpath = make_with_aifc(tmp)
    b = open(path, 'rb').read()
    ft, cd, ss = bare_parse(b)
    if ft != b'AIFF':
        raise AssertionError('aifc 写手没产非压缩 AIFF：%r' % ft)
    got = unpack_samples(ss, 16, nch, frames)
    if got != vals:
        raise AssertionError('aifc 写手的样本不等于我给的表：%r vs %r' % (got, vals))
    items.append(('a16_writ.aif', b,
                  ref_bytes(nch, 16, rate, frames, normalized(vals, 16))))
    cb = open(cpath, 'rb').read()
    cft, ccd, _ = bare_parse(cb)
    if cft != b'AIFC':
        raise AssertionError('aifc 缺省产物应为 AIFC，实为 %r' % cft)
    items.append(('r_aifc.aif', cb, None))
    for p in (path, cpath):
        os.remove(p)
    os.rmdir(tmp)
    return items


def main():
    check = '--check' in sys.argv
    items = build()
    if not check:
        os.makedirs(OUT, exist_ok=True)
        for name, body, ref in items:
            open(os.path.join(OUT, name), 'wb').write(body)
            if ref is not None:
                open(os.path.join(OUT, name + '.ref'), 'wb').write(ref)
    pos = [n for n, _, r in items if r is not None]
    rej = [n for n, _, r in items if r is None]
    print('自检通过：%d 张正例（带 .ref）+ %d 张拒档' % (len(pos), len(rej)))
    print('  正例:', ' '.join(sorted(pos)))
    print('  拒档:', ' '.join(sorted(rej)))
    if check:
        print('  （--check：未落盘）')
    return 0


if __name__ == '__main__':
    sys.exit(main())
