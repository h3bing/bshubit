#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
§261 AIFF **编码侧**外部裁判 —— 用 stdlib `aifc` 读回本仓编码器落盘的字节。

方向与 `make_aiff_fixtures.py` 相反：
  · 夹具那腿是「**我编的它认**」（python 写 AIFF，本仓读，逐样本比构造真值）；
  · 这一腿是「**别人读不读得懂我产的**」（本仓写 AIFF，python 读，把读数写成金标）。
只有前一条会漏掉整族缺陷：写手把采样率写错、把 FORM 长度写歪、把字节序写反，
自己解自己的往返**全都看不出来**（两侧同一套错，差值恒为 0）。

`.aref` 布局（全小端）：
    "XARE" | u32 ch | u32 bps | u32 rate | u32 frames |
    u32 form_len | u32 comm_size | u32 ssnd_size | u32 nvals | i32[nvals] samples
前四个字段来自 `aifc.getparams()`（**它自己解 80-bit extended** 得到的采样率），
后三个是裸 struct 读 COMM/SSND 的 size 字段（`aifc` 不校验它们，所以这两条腿互补），
samples 是**大端有符号**原样解出的整数（不做归一化 —— 归一化是 BS 侧要做对的事，
这里再归一化一次就把「谁做的」糊掉了）。

★两条裁判读数必须**互相一致**才落盘：aifc 的 framerate 与本工具自己解 extended 的
结果不同 ⇒ 抛异常、不写金标（不一致意味着 either 我的读手错 or 写手产了半合法文件，
两种都不该被钉成「预期」）。

@usage: bin/bshost tests/probe/aiff_enc_dump.bs --run --quiet && python3 tests/tools/aiff_enc_ref.py
@related: tests/probe/aiff_enc_dump.bs, tests/cases/aiff.bs, tests/tools/make_aiff_fixtures.py, L4-domain/codec/audio/aiff.bs
"""
import os
import struct
import sys
import aifc

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
D = os.path.join(ROOT, 'tests', 'data', 'audio')

NAMES = ['enc_st48k.aif', 'enc_mo8k.aif', 'enc_zero.aif', 'enc_ch4.aif']


def chunks(b):
    """自己走一遍块表：返回 [(tag, size, payload)]，奇数长度块按规范跳过一个补字节。"""
    out = []
    i = 12
    while i + 8 <= len(b):
        tag = b[i:i + 4]
        size = struct.unpack('>I', b[i + 4:i + 8])[0]
        payload = b[i + 8:i + 8 + size]
        out.append((tag, size, payload))
        i += 8 + size + (size & 1)
    return out


def ext_to_int(b10):
    exp = struct.unpack('>H', b10[0:2])[0]
    hi = int.from_bytes(b10[2:6], 'big')
    lo = int.from_bytes(b10[6:10], 'big')
    s = (exp >> 15) & 1
    e = exp & 0x7FFF
    if e == 0 and hi == 0 and lo == 0:
        return 0
    p = e - 16383
    if p < 0 or p > 31 or lo != 0:
        raise ValueError('extended 不是整数采样率：e=%d hi=%08x lo=%08x' % (e, hi, lo))
    v = hi >> (31 - p)
    return -v if s else v


def read_one(path):
    b = open(path, 'rb').read()
    if len(b) < 12 or b[0:4] != b'FORM':
        raise ValueError('%s：不是 FORM（长度 %d）' % (os.path.basename(path), len(b)))
    form_len = struct.unpack('>I', b[4:8])[0]
    cs = chunks(b)
    comm = next((c for c in cs if c[0] == b'COMM'), None)
    ssnd = next((c for c in cs if c[0] == b'SSND'), None)
    if comm is None:
        raise ValueError('%s：没有 COMM' % os.path.basename(path))
    if ssnd is None:
        raise ValueError('%s：没有 SSND' % os.path.basename(path))
    ch, frames, bps = struct.unpack('>HIH', comm[2][0:8])
    rate_own = ext_to_int(comm[2][8:18])
    if ssnd[1] < 8:
        raise ValueError('%s：SSND size=%d 连 offset/blksize 都放不下'
                         % (os.path.basename(path), ssnd[1]))
    raw = ssnd[2][8:]
    n = bps // 8 if bps else 0
    if n == 0 or len(raw) < frames * n:
        raise ValueError('%s：SSND 数据 %d 字节不够 %d 帧 × %d 声道 × %d 字节'
                         % (os.path.basename(path), len(raw), frames, ch, n))
    vals = []
    for k in range(frames * ch):
        v = int.from_bytes(raw[k * n:(k + 1) * n], 'big')
        vals.append(v - (1 << bps) if v >= (1 << (bps - 1)) else v)
    # 外部裁判腿
    a = aifc.open(path, 'rb')
    p = a.getparams()
    got = a.readframes(p.nframes)
    a.close()
    if p.framerate != rate_own:
        raise ValueError('%s：aifc 解出 framerate=%d，本工具自解 extended=%d —— 两个读手不一致'
                         % (os.path.basename(path), p.framerate, rate_own))
    if (p.nchannels, p.sampwidth, p.nframes) != (ch, n, frames):
        raise ValueError('%s：aifc 参数 %r 与裸 struct 读数 (ch=%d,n=%d,frames=%d) 不一致'
                         % (os.path.basename(path), p, ch, n, frames))
    if got != raw[:len(got)]:
        raise ValueError('%s：aifc 读回的样本字节与 SSND 载荷不一致' % os.path.basename(path))
    return dict(ch=ch, bps=bps, rate=rate_own, frames=frames, form_len=form_len,
                comm_size=comm[1], ssnd_size=ssnd[1], vals=vals)


def aref_bytes(r):
    out = bytearray(b'XARE')
    out += struct.pack('<IIII', r['ch'], r['bps'], r['rate'], r['frames'])
    out += struct.pack('<III', r['form_len'], r['comm_size'], r['ssnd_size'])
    out += struct.pack('<I', len(r['vals']))
    for v in r['vals']:
        out += struct.pack('<i', v)
    return bytes(out)


def main():
    done = []
    for name in NAMES:
        path = os.path.join(D, name)
        if not os.path.exists(path):
            print('  -- %s 不存在（空编码？跳过金标）' % name)
            continue
        if os.path.getsize(path) == 0:
            print('  -- %s 零字节，跳过' % name)
            os.remove(path)
            continue
        r = read_one(path)
        ap = path + '.aref'
        with open(ap, 'wb') as f:
            f.write(aref_bytes(r))
        done.append((name, r))
        print('  ok %s: ch=%d bps=%d rate=%d frames=%d form_len=%d comm=%d ssnd=%d vals=%d'
              % (name, r['ch'], r['bps'], r['rate'], r['frames'], r['form_len'],
                 r['comm_size'], r['ssnd_size'], len(r['vals'])))
    print('裁判读数已写入 %d 份 .aref' % len(done))
    return 0


if __name__ == '__main__':
    sys.exit(main())
