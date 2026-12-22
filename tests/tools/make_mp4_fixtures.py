#!/usr/bin/env python3
# ================================================================
# @title: MP4 夹具生成器 —— ISO BMFF（MP4/MOV）夹具 + MREF 金标
# @layer: tests/tools
# @category: tool
# @description: 产出 `tests/data/video/mp_*`（MP4 容器）与同名 `.ref`（MREF，写手与
#   make_mkv_fixtures.py 共用），供门禁 `tests/cases/mp4.bs` 使用。
#   纪律与 MKV/AVI 工具同一套：
#   ① 容器字节由 **ffmpeg（外部写手）** 产出；本文件只做**独立读取**（自带 ISO BMFF
#      盒子解析器，与被测 BS 解码器不共享一行）。
#   ② 像素金标 = Pillow 对容器里那串 JPEG 的解码结果（MJPEG 有损，门禁容差 8）。
#   ③ 音频金标 = `ipcm` 里的 PCM（小端由 `pcmC` 的 format_flags bit 8 声明）按
#      hub_audio 的同一把尺子换算；字幕金标 = `tx3g` 样本（u16 长度 + 文本），
#      非空样本各成一条 cue，时长取 stts。
#   ④ 时间轴 = stts（DTS）+ ctts（PTS 偏移），媒体时基到 µs 的换算只写一处；
#      前导空编辑（elst media_time=-1）是音轨起始时刻的来源。
#   ⑤ `cmov` 压缩档：把整个 moov 盒子用 zlib 压进 cmvd（dcom='zlib'），ffmpeg 读得回
#      ⇒ 夹具合法；它的金标与未压缩档同一份。
#   依赖：Pillow；ffmpeg（`FFMPEG` 环境变量或 PATH）。
# @related: L4-domain/codec/video/mp4.bs, tests/cases/mp4.bs, tests/tools/make_mkv_fixtures.py
# @ai_keywords: MP4, MOV, ISO BMFF, moov, trak, stbl, stsd, tx3g, ipcm, MJPEG, cmov, zlib
# @usage: FFMPEG=/path/to/ffmpeg python3 tests/tools/make_mp4_fixtures.py
# @complexity: high
# ================================================================
import io
import os
import struct
import subprocess
import sys
import tempfile
import zlib

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_mkv_fixtures import D, make_sources, write_mref   # noqa: E402

FFMPEG = os.environ.get('FFMPEG') or 'ffmpeg'


def ff(args):
    cmd = [FFMPEG, '-y', '-hide_banner', '-loglevel', 'error'] + args
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError('ffmpeg failed: %s\n%s' % (' '.join(cmd), r.stderr))


def make_mp4(tmp, name, vcodec='mjpeg', acodec='pcm_s16le', scodec='mov_text',
             with_sub=True, with_audio=True, extra=None, fmt='mp4'):
    out = os.path.join(D, name)
    args = ['-framerate', '5', '-i', os.path.join(tmp, 'f', 'f%d.png')]
    if with_audio:
        args += ['-itsoffset', '0.2', '-i', os.path.join(tmp, 'a.wav')]
    if with_sub:
        args += ['-i', os.path.join(tmp, 's.srt')]
    args += ['-map', '0:v']
    if with_audio:
        args += ['-map', '1:a']
    if with_sub:
        args += ['-map', '2:s']
    args += ['-c:v', vcodec, '-c:a', acodec]
    if with_sub:
        args += ['-c:s', scodec]
    if extra:
        args += extra
    args += ['-f', fmt, out]
    ff(args)
    return out


# ================================================================
# 独立 ISO BMFF 读手
# ================================================================
def boxes(buf, start, end):
    p = start
    while p + 8 <= end:
        sz, typ = struct.unpack('>I4s', buf[p:p + 8])
        hdr = 8
        if sz == 1:
            sz = struct.unpack('>Q', buf[p + 8:p + 16])[0]
            hdr = 16
        elif sz == 0:
            sz = end - p
        if sz < hdr or p + sz > end:
            raise ValueError('bad box at %d' % p)
        yield typ, p + hdr, p + sz, hdr
        p += sz


def find(buf, start, end, path):
    for typ, p, e, hdr in boxes(buf, start, end):
        if typ == path[0]:
            if len(path) == 1:
                return p, e
            return find(buf, p, e, path[1:])
    return -1, -1


def find_all(buf, start, end, want):
    return [(p, e) for typ, p, e, hdr in boxes(buf, start, end) if typ == want]


def rd32(buf, p):
    return struct.unpack('>I', buf[p:p + 4])[0]


def parse_track(buf, p, e, movie_ts):
    t = {'handler': b'', 'timescale': 0, 'entry': b'', 'w': 0, 'h': 0, 'tid': 0,
         'ch': 0, 'bits': 0, 'rate': 0, 'le': 0, 'tag': 0, 'objtype': 0,
         'lead_us': 0, 'stts': None, 'ctts': None, 'stsc': None, 'stsz': None,
         'stco': None, 'co64': False}
    q, qe = find(buf, p, e, [b'tkhd'])
    if q >= 0:
        ver = buf[q]
        if ver == 1:
            t['tid'] = rd32(buf, q + 20)
            t['w'] = rd32(buf, q + 88) >> 16
            t['h'] = rd32(buf, q + 92) >> 16
        else:
            t['tid'] = rd32(buf, q + 12)
            t['w'] = rd32(buf, q + 76) >> 16
            t['h'] = rd32(buf, q + 80) >> 16
    q, qe = find(buf, p, e, [b'edts', b'elst'])
    if q >= 0:
        ver = buf[q]
        cnt = rd32(buf, q + 4)
        lead = 0
        for i in range(cnt):
            if ver == 1:
                dur, mt = struct.unpack('>Qq', buf[q + 8 + i * 20:q + 24 + i * 20])
            else:
                dur, mt = struct.unpack('>Ii', buf[q + 8 + i * 12:q + 16 + i * 12])
            if mt == -1:
                lead += dur * 1000000 // movie_ts
            else:
                break
        t['lead_us'] = lead
    q, qe = find(buf, p, e, [b'mdia'])
    mdhd, mdhe = find(buf, q, qe, [b'mdhd'])
    if mdhd >= 0:
        ver = buf[mdhd]
        t['timescale'] = rd32(buf, mdhd + (20 if ver == 1 else 12))
    hdlr, hdle = find(buf, q, qe, [b'hdlr'])
    if hdlr >= 0:
        t['handler'] = bytes(buf[hdlr + 8:hdlr + 12])
    minf, minfe = find(buf, q, qe, [b'minf'])
    stbl, stble = find(buf, minf, minfe, [b'stbl'])
    if stbl < 0:
        return t
    stsd, stsde = find(buf, stbl, stble, [b'stsd'])
    if stsd >= 0:
        # stsd: version/flags(4) count(4) entries
        ep = stsd + 8
        esz, etyp = struct.unpack('>I4s', buf[ep:ep + 8])
        t['entry'] = etyp
        pl = ep + 8
        if etyp in (b'ipcm', b'sowt', b'twos', b'lpcm', b'in24', b'in32', b'fl32', b'fl64'):
            t['ch'] = struct.unpack('>H', buf[pl + 16:pl + 18])[0]
            t['bits'] = struct.unpack('>H', buf[pl + 18:pl + 20])[0]
            t['rate'] = rd32(buf, pl + 24) >> 16
            t['le'] = 1 if etyp in (b'sowt', b'ipcm') else 0
            t['tag'] = 1
            if etyp == b'ipcm':
                # pcmC 载荷 6 字节：version/flags(4) + format_flags(1) + PCM_sample_size(1)
                # sample entry 里的 sampleSize 恒 16，真正的位深在 pcmC 里
                pc = buf.find(b'pcmC', ep, ep + esz)
                if pc >= 0:
                    t['le'] = buf[pc + 8] & 1
                    if buf[pc + 9]:
                        t['bits'] = buf[pc + 9]
            if etyp in (b'fl32', b'fl64'):
                t['tag'] = 3
        elif etyp == b'mp4v':
            # esds → objectTypeIndication
            esds, esdse = find(buf, pl + 78, ep + esz, [b'esds'])
            if esds >= 0:
                k = esds + 4
                while k < esdse:
                    tag = buf[k]
                    k += 1
                    ln = 0
                    while k < esdse:
                        b = buf[k]
                        k += 1
                        ln = (ln << 7) | (b & 0x7F)
                        if not (b & 0x80):
                            break
                    if tag == 0x04:
                        t['objtype'] = buf[k]
                        break
                    k += ln
    for name, key in ((b'stts', 'stts'), (b'ctts', 'ctts'), (b'stsc', 'stsc'),
                      (b'stsz', 'stsz'), (b'stco', 'stco'), (b'co64', 'stco')):
        q2, e2 = find(buf, stbl, stble, [name])
        if q2 >= 0:
            t[key] = (q2, e2)
            if name == b'co64':
                t['co64'] = True
    return t


def samples_of(buf, t):
    """→ [(file_off, size, dts_ticks, pts_ticks, dur_ticks)]"""
    stts_p, _ = t['stts']
    cnt = rd32(buf, stts_p + 4)
    stts = []
    for i in range(cnt):
        stts.append(struct.unpack('>II', buf[stts_p + 8 + i * 8:stts_p + 16 + i * 8]))
    ctts = []
    if t['ctts']:
        cp, _ = t['ctts']
        ver = buf[cp]
        cn = rd32(buf, cp + 4)
        for i in range(cn):
            a, b = struct.unpack('>Ii' if ver else '>II',
                                 buf[cp + 8 + i * 8:cp + 16 + i * 8])
            ctts.append((a, b))
    sp, _ = t['stsc']
    sn = rd32(buf, sp + 4)
    stsc = [struct.unpack('>III', buf[sp + 8 + i * 12:sp + 20 + i * 12])
            for i in range(sn)]
    zp, _ = t['stsz']
    const = rd32(buf, zp + 4)
    zc = rd32(buf, zp + 8)
    op, _ = t['stco']
    oc = rd32(buf, op + 4)
    chunks = []
    for i in range(oc):
        if t['co64']:
            chunks.append(struct.unpack('>Q', buf[op + 8 + i * 8:op + 16 + i * 8])[0])
        else:
            chunks.append(rd32(buf, op + 8 + i * 4))
    out = []
    si = 0
    dts = 0
    ti = 0
    tleft, tdelta = stts[0]
    ci = 0
    cleft, cdelta = (ctts[0] if ctts else (0, 0))
    for ci_chunk in range(oc):
        while ci + 1 < len(stsc) and stsc[ci + 1][0] <= ci_chunk + 1:
            ci += 1
        spc = stsc[ci][1]
        off = chunks[ci_chunk]
        for _ in range(spc):
            if si >= zc:
                break
            size = const if const else rd32(buf, zp + 12 + si * 4)
            cval = 0
            if ctts:
                if cleft == 0 and ci + 1 < len(ctts):
                    ci += 1
                    cleft, cdelta = ctts[ci]
                cval = cdelta
                cleft -= 1
            out.append((off, size, dts, dts + cval, tdelta))
            off += size
            si += 1
            dts += tdelta
            tleft -= 1
            if tleft == 0 and ti + 1 < len(stts):
                ti += 1
                tleft, tdelta = stts[ti]
    return out


def is_fragmented(buf):
    moov, moove = find(buf, 0, len(buf), [b'moov'])
    mx, _ = find(buf, moov, moove, [b'mvex'])
    return mx >= 0


def frag_samples(buf):
    """→ {track_id: [(off,size,dts,pts,dur)]}（moof/traf/tfhd/tfdt/trun）"""
    trex = {}
    moov, moove = find(buf, 0, len(buf), [b'moov'])
    mx, mxe = find(buf, moov, moove, [b'mvex'])
    if mx >= 0:
        for typ, p, e, hdr in boxes(buf, mx, mxe):
            if typ == b'trex':
                trex[rd32(buf, p + 4)] = (rd32(buf, p + 12), rd32(buf, p + 16))
    out = {}
    for typ, p, e, hdr in boxes(buf, 0, len(buf)):
        if typ != b'moof':
            continue
        moof_start = p - hdr
        for t2, q, qe, h2 in boxes(buf, p, e):
            if t2 != b'traf':
                continue
            tid = 0
            base = moof_start
            ddef = sdef = 0
            tf, tfe = find(buf, q, qe, [b'tfhd'])
            if tf >= 0:
                fl = rd32(buf, tf) & 0xFFFFFF
                tid = rd32(buf, tf + 4)
                r = tf + 8
                if fl & 1:
                    base = struct.unpack('>Q', buf[r:r + 8])[0]
                    r += 8
                if fl & 2:
                    r += 4
                if fl & 8:
                    ddef = rd32(buf, r)
                    r += 4
                if fl & 16:
                    sdef = rd32(buf, r)
                    r += 4
                if fl & 32:
                    r += 4
            if tid in trex:
                if ddef == 0:
                    ddef = trex[tid][0]
                if sdef == 0:
                    sdef = trex[tid][1]
            td, tde = find(buf, q, qe, [b'tfdt'])
            if td >= 0:
                if buf[td]:
                    dts = struct.unpack('>Q', buf[td + 4:td + 12])[0]
                else:
                    dts = rd32(buf, td + 4)
            else:
                dts = 0
            tr, tre = find(buf, q, qe, [b'trun'])
            if tr < 0:
                continue
            fl = rd32(buf, tr) & 0xFFFFFF
            ver = buf[tr]
            cnt = rd32(buf, tr + 4)
            r = tr + 8
            doff = 0
            if fl & 1:
                doff = struct.unpack('>i', buf[r:r + 4])[0]
                r += 4
            if fl & 4:
                r += 4
            pos = base + doff
            for k in range(cnt):
                dur = ddef
                sz = sdef
                cto = 0
                if fl & 0x100:
                    dur = rd32(buf, r)
                    r += 4
                if fl & 0x200:
                    sz = rd32(buf, r)
                    r += 4
                if fl & 0x400:
                    r += 4
                if fl & 0x800:
                    cto = struct.unpack('>i' if ver else '>I', buf[r:r + 4])[0]
                    r += 4
                out.setdefault(tid, []).append((pos, sz, dts, dts + cto, dur))
                pos += sz
                dts += dur
    return out


def us(ticks, ts):
    return (ticks * 1000000 + ts // 2) // ts


def build_ref(path):
    buf = open(path, 'rb').read()
    moov, moove = find(buf, 0, len(buf), [b'moov'])
    mvhd, _ = find(buf, moov, moove, [b'mvhd'])
    movie_ts = rd32(buf, mvhd + (20 if buf[mvhd] == 1 else 12))
    tracks = []
    for p, e in find_all(buf, moov, moove, b'trak'):
        tracks.append(parse_track(buf, p, e, movie_ts))
    vtr = next((t for t in tracks if t['handler'] == b'vide'), None)
    atr = next((t for t in tracks if t['handler'] == b'soun'), None)
    str_ = next((t for t in tracks if t['handler'] in (b'sbtl', b'text', b'subt')), None)
    fsamp = frag_samples(buf) if is_fragmented(buf) else {}

    def samples(t):
        when_t = fsamp.get(t['tid']) if fsamp else None
        return when_t if when_t is not None else samples_of(buf, t)
    frames = []
    w = h = 0
    if vtr:
        w, h = vtr['w'], vtr['h']
        ss = samples(vtr)
        for k, (off, size, dts, pts, dur) in enumerate(ss):
            im = Image.open(io.BytesIO(buf[off:off + size])).convert('RGB')
            if im.size != (w, h):
                raise SystemExit('jpeg size mismatch')
            d = us(ss[k + 1][3] - pts, vtr['timescale']) if k + 1 < len(ss) else us(dur, vtr['timescale'])
            frames.append((d, list(im.getdata())))
    audio = []
    ach = atr['ch'] if atr else 0
    arate = atr['rate'] if atr else 0
    if atr:
        raw = b''.join(buf[o:o + z] for o, z, _d, _p, _u in samples(atr))
        step = atr['bits'] // 8
        for i in range(0, len(raw) - step + 1, step):
            if atr['tag'] == 3:
                audio.append(struct.unpack('<f' if atr['bits'] == 32 else '<d', raw[i:i + step])[0])
            elif atr['bits'] == 16:
                v = struct.unpack('<h' if atr['le'] else '>h', raw[i:i + 2])[0]
                audio.append(v / 32768.0)
            elif atr['bits'] == 24:
                if atr['le']:
                    v = raw[i] | (raw[i + 1] << 8) | (raw[i + 2] << 16)
                else:
                    v = (raw[i] << 16) | (raw[i + 1] << 8) | raw[i + 2]
                if v >= 0x800000:
                    v -= 0x1000000
                audio.append(v / 8388608.0)
            elif atr['bits'] == 32:
                v = struct.unpack('<i' if atr['le'] else '>i', raw[i:i + 4])[0]
                audio.append(v / 2147483648.0)
            else:
                raise SystemExit('unsupported pcm depth in ref')
    subs = []
    if str_:
        ts = str_['timescale']
        for off, size, dts, pts, dur in samples(str_):
            tlen = struct.unpack('>H', buf[off:off + 2])[0]
            if tlen == 0:
                continue
            txt = buf[off + 2:off + 2 + tlen].decode('utf-8', 'replace')
            subs.append((us(pts, ts), us(pts + dur, ts), txt))
    astart = 0
    if atr:
        ss = samples(atr)
        if ss:
            # 呈现起点 = 前导空编辑 + 首样本 PTS（编辑列表改的是呈现时刻，不是样本时刻）
            astart = atr['lead_us'] + us(ss[0][3], atr['timescale'])
    write_mref(os.path.splitext(path)[0] + '.ref', w, h, 3, frames, audio,
               ach, arate, subs, astart)
    return len(frames), len(audio), len(subs)


def to_cmov(path):
    """把 moov 整盒 zlib 压进 cmov（dcom='zlib'）；ffmpeg 读得回才算合法。"""
    buf = open(path, 'rb').read()
    i = buf.find(b'moov') - 4
    sz = struct.unpack('>I', buf[i:i + 4])[0]
    moov = buf[i:i + sz]
    comp = zlib.compress(moov, 9)
    cmvd = struct.pack('>I', len(moov)) + comp

    def box(t, p):
        return struct.pack('>I', 8 + len(p)) + t + p

    cmov = box(b'cmov', box(b'dcom', b'zlib') + box(b'cmvd', cmvd))
    open(path, 'wb').write(buf[:i] + cmov + buf[i + sz:])


def main():
    tmp = tempfile.mkdtemp(prefix='mpmk')
    make_sources(tmp)
    p = make_mp4(tmp, 'mp_3f_mjpeg_pcm.mp4')
    nf, na, ns = build_ref(p)
    print('mp_3f_mjpeg_pcm: frames=%d samples=%d subs=%d' % (nf, na, ns))
    # faststart：moov 挪到 mdat 之前（盒序无关），它自己的金标照常落
    fs = make_mp4(tmp, 'mp_faststart.mp4', extra=['-movflags', '+faststart'])
    build_ref(fs)
    # 24-bit PCM：ipcm 的另一档位深（8/16/24/32 的位深字节与换算各有一条判据）
    s24 = make_mp4(tmp, 'mp_audio_s24.mp4', acodec='pcm_s24le')
    build_ref(s24)
    # cmov：压缩 moov（整盒 zlib）。★必须拿 moov 在**末尾**的那份来压：
    #   替换 moov 会改变它之后所有块的偏移，而 stco 指向 mdat 的绝对偏移。
    cm = os.path.join(D, 'mp_cmov.mp4')
    open(cm, 'wb').write(open(p, 'rb').read())
    to_cmov(cm)
    ff(['-i', cm, '-f', 'null', '-'])
    # 多轨：两条音轨 + 两条字幕轨（整份 decode 拒；单轨入口取第一条）
    ff(['-framerate', '5', '-i', os.path.join(tmp, 'f', 'f%d.png'),
        '-i', os.path.join(tmp, 'a.wav'), '-i', os.path.join(tmp, 'a2.wav'),
        '-i', os.path.join(tmp, 's.srt'), '-i', os.path.join(tmp, 's2.srt'),
        '-map', '0:v', '-map', '1:a', '-map', '2:a', '-map', '3:s', '-map', '4:s',
        '-c:v', 'mjpeg', '-c:a', 'pcm_s16le', '-c:s', 'mov_text',
        '-f', 'mp4', os.path.join(D, 'mp_multi_tracks.mp4')])

    # MOV（QuickTime）：同一套盒子，样本条目名不同（jpeg / sowt / text）
    mv = make_mp4(tmp, 'mp_mov.mov', fmt='mov')
    build_ref(mv)
    # 大端 16-bit PCM（'twos'）：pcm 换算的另一条字节序分支
    be = make_mp4(tmp, 'mp_audio_be.mov', acodec='pcm_s16be', fmt='mov')
    build_ref(be)
    # 分片 MP4（moof/traf/trun）：同一批编码包，容器布局不同
    fr = make_mp4(tmp, 'mp_frag.mp4', extra=['-movflags', 'frag_keyframe+empty_moov'])
    build_ref(fr)
    # 拒档
    make_mp4(tmp, 'mp_rej_h264_aac.mp4', vcodec='libx264', acodec='aac')
    p = make_mp4(tmp, 'mp_rej_magic.mp4')
    b = bytearray(open(p, 'rb').read())
    b[4] = 0                       # 毁掉 ftyp 的四字符码（只改 size 会被 size=0 规则读成合法）
    open(p, 'wb').write(bytes(b))
    p = make_mp4(tmp, 'mp_rej_trunc.mp4')
    b = open(p, 'rb').read()
    open(p, 'wb').write(b[:len(b) // 3])
    print('done')


if __name__ == '__main__':
    main()
