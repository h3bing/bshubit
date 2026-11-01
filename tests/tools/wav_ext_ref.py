#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
§263 WAV 夹具的**第三方读手 + 单缺陷审计**（与 `wav.bs`、与 `make_wav_fixtures.py`
一行代码都不共享 —— GUID 在这里重新抄一遍字面量，块表重新走一遍）。

为什么还要第三个读手：`make_wav_fixtures.py` 里那个 `bare_wav()` 与**写手同生同死**
（同一个文件、同一批常量、同一个作者的一次性推导）。写手把 mask 的偏移数错一格，
读手会跟着错得整整齐齐。bug.md §260 那条「真值不能由被测代码自己给」在这里的同型
就是「真值不能由写手自己确认」。

三条腿：
  ① **正例逐字段重解**：从原始字节重新解出 ch/sr/bps/frames/mask 与逐样本 f32 位型，
     与 `.wav.ref` 比对。位型比（`struct` 双向），不走十进制 ⇒ 没有打印精度问题。
  ② **拒档单缺陷审计**：逐张列出它违反的**全部**不变量，断言「违反集 == 这一档的
     期望那一条」。一张夹具同时坏两处 ⇒ 分不清是哪条守卫挡下的（gap_todo
     T-VID-GIF-BADIDX 那条纪律在 §261 用过，这里自动化）。
  ③ **负控制**：python `wave` 开不动 EXTENSIBLE（`unknown format: 65534`）—— 这句话
     既是「我们写的确实是 0xFFFE」的活证据，也是本族裁判边界的如实记录
     （缺口 T-AUD-EXT-JUDGE）。

@usage: python3 tests/tools/wav_ext_ref.py            # 全量校验，失败即非零退出
@related: tests/tools/make_wav_fixtures.py, tests/cases/wav.bs, L4-domain/codec/audio/wav.bs
"""
import os
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
D = os.path.join(ROOT, 'tests/data', 'audio')

# 自己抄的字面量（不从写手 import）。★这里同样**从数值打包**，而且与 make_wav_fixtures.py
# 各写一遍：§263 量出的真实事故 —— 那份常量把 GUID 的 Data3 手抄成了大端（00 10），
# 而它自己的读手用同一份常量自我校验 ⇒ 一起错。独立推导才能把这种错逼出来。
#   ks.h: KSDATAFORMAT_SUBTYPE_PCM = {0x00000001,0x0000,0x0010,
#                                     {0x80,0x00,0x00,0xaa,0x00,0x38,0x9b,0x71}}
def guid_bytes(d1, d2, d3, tail_hex):
    out = struct.pack('<IHH', d1, d2, d3) + bytes.fromhex(tail_hex)
    assert len(out) == 16, len(out)
    return out


SUBTYPE_PCM = guid_bytes(0x00000001, 0x0000, 0x0010, '800000aa00389b71')
SUBTYPE_IEEE_FLOAT = guid_bytes(0x00000003, 0x0000, 0x0010, '800000aa00389b71')
# 逐字节证人（与上面那条打包式是两次独立陈述）
assert SUBTYPE_PCM == bytes([0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x10, 0x00,
                             0x80, 0x00, 0x00, 0xAA, 0x00, 0x38, 0x9B, 0x71])
PCM = 1
EXTENSIBLE = 0xFFFE


def le16(b, i):
    return struct.unpack('<H', b[i:i + 2])[0]


def le32(b, i):
    return struct.unpack('<I', b[i:i + 4])[0]


def f32bits(x):
    return struct.unpack('<I', struct.pack('<f', x))[0]


def parse(b):
    """返回 (字段 dict, 违反的不变量集合)。集合为空 == 这张文件在下列每一条上都自洽。

    ★不变量表**就是 `wav.bs` 解码器实际检查的那几条** —— 这里逐条重述而不是调用它，
      是为了让「期望」独立成立；两边口径若不一致，正例腿与拒档腿会分别报出来。
    """
    bad = set()
    f = {'ch': 0, 'bps': 0, 'sr': 0, 'frames': 0, 'mask': 0, 'samples': [],
         'riff_total': -1, 'code': 0, 'subtype': 'classic', 'guid': b'', 'tail': 0}
    if len(b) < 44:
        return f, {'tooshort'}
    if b[0:4] != b'RIFF':
        bad.add('riff')
    if b[8:12] != b'WAVE':
        bad.add('wave')
    if b[12:16] != b'fmt ':
        bad.add('fmt_tag')
    f['riff_total'] = le32(b, 4) + 8          # 只报不判（本仓信块表，不信容器自述总长）
    fmt_size = le32(b, 16)
    if fmt_size < 16:
        bad.add('fmt_size')
    if 20 + fmt_size > len(b):
        bad.add('fmt_bounds')
    code = le16(b, 20)
    ch = le16(b, 22)
    sr = le32(b, 24)
    byterate = le32(b, 28)
    blockalign = le16(b, 32)
    bps = le16(b, 34)
    f['code'] = code
    f['ch'], f['sr'], f['bps'] = ch, sr, bps
    if not (1 <= ch <= 64):
        bad.add('channels')
    if bps not in (8, 16, 24, 32):
        bad.add('bits')
    mask = 0
    if code == PCM:
        pass
    elif code == EXTENSIBLE:
        if fmt_size < 40:
            bad.add('ext_fmtsize')
        else:
            if le16(b, 36) < 22:
                bad.add('ext_cbsize')
            g = b[44:60]
            f['guid'] = g
            if g == SUBTYPE_PCM:
                f['subtype'] = 'PCM'
            elif g == SUBTYPE_IEEE_FLOAT:
                f['subtype'] = 'IEEE_FLOAT'
            else:
                f['subtype'] = g.hex()
            if g != SUBTYPE_PCM:
                bad.add('ext_guid')
            mask = le32(b, 40)
            if bin(mask).count('1') != ch:
                bad.add('ext_popcount')
    else:
        bad.add('audiofmt')
    f['mask'] = mask
    fsz = ch * (bps // 8)
    f['frame_size'] = fsz
    # fsz<=0 只可能是 ch==0（位深另有 `bits` 那条判据），那是 `channels` 的**算术后果**，
    # 不算第二个缺陷 ⇒ 这时连 blockalign/byterate 一起不判（无从判）。
    if fsz > 0:
        if blockalign != fsz:
            bad.add('blockalign')
        if byterate != sr * fsz:
            bad.add('byterate')
    # 块表走查
    off = 20 + fmt_size
    data_off = 0
    data_len = 0
    aborted = False
    while True:
        if off < 0 or off + 8 > len(b):
            bad.add('chunk_walk')
            aborted = True
            break
        tag = b[off:off + 4]
        csize = le32(b, off + 4)
        if tag == b'data':
            data_off = off + 8
            data_len = csize
            break
        if csize < 0 or off + 8 + csize > len(b):
            bad.add('chunk_over')
            aborted = True
            break
        off += 8 + csize + (csize & 1)
    # ★级联不算独立缺陷：走查一旦中断，后面的 `data` 本来就**到不了**；声道数为 0
    #   时帧大小也是 0，`frames` 自然为 0。把这些连带项记下来会让一张夹具看起来
    #   「坏了好几处」，而单缺陷审计要的正是「只有那一条根因」。
    if not aborted:
        if data_off == 0:
            bad.add('data_missing')
        elif data_len < 0 or data_off + data_len > len(b):
            bad.add('data_bounds')
    frames = 0
    if fsz > 0:
        frames = data_len // fsz
    if frames <= 0 and fsz > 0 and not aborted:
        bad.add('no_frames')
    f['frames'] = frames
    f['tail'] = data_len - frames * fsz
    # PCM → f32 位型（8-bit 无符号；其余有符号；分母是 2 的幂 ⇒ 除法在 f32 里就是舍入）
    scale = {8: 128, 16: 32768, 24: 8388608, 32: 2147483648}[bps] if bps in (8, 16, 24, 32) else 0
    raw = []
    if scale and data_off and 'data_bounds' not in bad:
        for i in range(frames * ch):
            j = data_off + i * (bps // 8)
            if bps == 8:
                raw.append(b[j] - 128)
            elif bps == 16:
                raw.append(struct.unpack('<h', b[j:j + 2])[0])
            elif bps == 24:
                u = int.from_bytes(b[j:j + 3], 'little')
                raw.append(u - (1 << 24) if u & (1 << 23) else u)
            else:
                raw.append(struct.unpack('<i', b[j:j + 4])[0])
        f['samples'] = [f32bits(v / scale) for v in raw]
    return f, bad


def ref_of(name):
    with open(os.path.join(D, name + '.wav.ref'), 'rb') as fh:
        r = fh.read()
    assert r[:4] == b'WVRF', 'ref magic'
    ch, bps, sr, frames, mask = struct.unpack('<IIIII', r[4:24])
    n = frames * ch
    bits = [struct.unpack('<I', r[24 + i * 4:28 + i * 4])[0] for i in range(n)]
    assert len(r) == 24 + 4 * n, 'ref length'
    return {'ch': ch, 'bps': bps, 'sr': sr, 'frames': frames, 'mask': mask, 'bits': bits}


POSITIVES = ['w8_mono', 'w16_mono', 'w16_st', 'w24_mono', 'w32_st', 'w16_ch6', 'w_ext6', 'w_tail']

# 每张拒档**期望且只期望**违反的那一条
REJECTS = [
    ('w_rej_liedata', 'data_bounds'),
    ('w_rej_trunc', 'data_bounds'),
    ('w_rej_chunkrun', 'chunk_over'),
    ('w_rej_blockalign', 'blockalign'),
    ('w_rej_byterate', 'byterate'),
    ('w_rej_chzero', 'channels'),
    ('w_rej_chmax', 'channels'),
    ('w_rej_extfloat', 'ext_guid'),
    ('w_rej_extcb', 'ext_cbsize'),
    ('w_rej_extmask', 'ext_popcount'),
]

# 经典头没有布局字段 ⇒ 落「规范缺省」；1/2 声道的位置是 RIFF 自己写死的，
# 3 声道以上文件没说，本仓不许猜（掩码留 0 = 未声明）。
DEFAULT_MASK = {1: 1, 2: 3}


def check_positive(name):
    with open(os.path.join(D, name + '.wav'), 'rb') as fh:
        b = fh.read()
    f, bad = parse(b)
    ref = ref_of(name)
    want_mask = f['mask'] if f['code'] == EXTENSIBLE else DEFAULT_MASK.get(f['ch'], 0)
    errs = []
    if bad:
        errs.append('违反不变量: %s' % ','.join(sorted(bad)))
    for k in ('ch', 'bps', 'sr', 'frames'):
        if f[k] != ref[k]:
            errs.append('%s %r != ref %r' % (k, f[k], ref[k]))
    if want_mask != ref['mask']:
        errs.append('mask %r != ref %r' % (want_mask, ref['mask']))
    if len(f['samples']) != len(ref['bits']):
        errs.append('样本数 %d != ref %d' % (len(f['samples']), len(ref['bits'])))
    else:
        diff = [i for i, v in enumerate(f['samples']) if v != ref['bits'][i]]
        if diff:
            errs.append('位型不符 %d 处，首格 #%d got %08x want %08x'
                        % (len(diff), diff[0], f['samples'][diff[0]], ref['bits'][diff[0]]))
    return f, errs


def check_reject(name, want):
    with open(os.path.join(D, name + '.wav'), 'rb') as fh:
        b = fh.read()
    f, bad = parse(b)
    if bad == {want}:
        return f, None
    return f, '违反集 %s != 期望的 {%s}' % (','.join(sorted(bad)) or '∅', want)


def negative_control():
    """`wave` 开不动 EXTENSIBLE —— 这句话是「我们写的确实是 0xFFFE」的活证据。"""
    import io
    import wave
    opened = 0
    with open(os.path.join(D, 'w_ext6.wav'), 'rb') as fh:
        blob = fh.read()
    try:
        wave.open(io.BytesIO(blob), 'rb')
        return 'wave 竟然读得动 EXTENSIBLE ⇒ 这张不是 0xFFFE，构造错了'
    except wave.Error as e:
        if 'unknown format: 65534' not in str(e):
            return 'wave 的报错变了（不再是 unknown format: 65534）: %s' % e
    for name in POSITIVES:
        if name == 'w_ext6':
            continue
        try:
            with wave.open(os.path.join(D, name + '.wav'), 'rb') as g:
                g.getnframes()
                opened += 1
        except wave.Error as e:
            return 'wave 开不动正例 %s: %s' % (name, e)
    return None if opened == len(POSITIVES) - 1 else 'wave 正例计数 %d != %d' % (opened, len(POSITIVES) - 1)


def bs_table_check():
    """把 `wav.bs` 里那张 GUID 表**当文本读回来**逐字节对表。

    ★这不是「调用被测代码」—— 读的是源文本，门禁那条判据（`w_ext6.ptr` 收下 /
      `wav.rej.extfloat` 拒掉）才是行为。两边各写一遍、又互不对表的话，§263 那次
      「python 常量把 Data3 抄成大端」的错就会变成：一门自洽的绿 + 一份错的表。
    """
    path = os.path.join(ROOT, 'L4-domain', 'codec', 'audio', 'wav.bs')
    with open(path, 'r', encoding='utf-8') as fh:
        src = fh.read()
    i = src.index('fn wav_subtype_pcm(')
    body = src[i:src.index('\nfn ', i + 1)]
    vals = []
    for line in body.splitlines():
        s = line.strip()
        if s.startswith('return '):
            vals.append(int(s[len('return '):], 16))
    if len(vals) != 16:
        return '表长 %d != 16' % len(vals)
    if bytes(vals) != SUBTYPE_PCM:
        return 'wav.bs 的表 %s != 规范 %s' % (bytes(vals).hex(), SUBTYPE_PCM.hex())
    return None


def main():
    fails = []
    err = bs_table_check()
    if err:
        fails.append('表对表: %s' % err)
        print('# 表对表 FAIL %s' % err)
    else:
        print('# 表对表 ok（wav.bs 的 16 个 return == 规范 PCM GUID %s）' % SUBTYPE_PCM.hex())
    print('# 正例（第三方读手 vs .wav.ref）')
    for name in POSITIVES:
        f, errs = check_positive(name)
        if errs:
            fails.append('%s: %s' % (name, '; '.join(errs)))
            print('  FAIL %-10s %s' % (name, '; '.join(errs)))
        else:
            print('  ok   %-10s ch=%d sr=%d bps=%d frames=%d mask=0x%02X tail=%d code=%d'
                  % (name, f['ch'], f['sr'], f['bps'], f['frames'], f['mask'], f['tail'], f['code']))
    print('# 拒档（单缺陷审计：违反集必须恰好等于期望那一条）')
    for name, want in REJECTS:
        f, err = check_reject(name, want)
        if err:
            fails.append('%s: %s' % (name, err))
            print('  FAIL %-18s %s' % (name, err))
        else:
            print('  ok   %-18s 唯一违反 = %s%s' % (name, want,
                  '' if f['code'] != EXTENSIBLE else '（子格式 %s）' % f['subtype']))
    err = negative_control()
    if err:
        fails.append('负控制: %s' % err)
        print('# 负控制 FAIL %s' % err)
    else:
        print('# 负控制 ok（wave 开不动 w_ext6，开得了其余 %d 张）' % (len(POSITIVES) - 1))
    if fails:
        print('RESULT: FAIL (%d)' % len(fails))
        return 1
    print('RESULT: PASS (%d 正例 + %d 拒档 + 负控制)' % (len(POSITIVES), len(REJECTS)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
