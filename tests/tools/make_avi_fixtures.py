#!/usr/bin/env python3
# ================================================================
# @title: AVI 夹具生成器 —— RIFF/AVI 多流夹具 + MREF 金标
# @layer: tests/tools
# @category: tool
# @description: 产出 `tests/data/video/av_*`（AVI 容器）与同名 `.ref`（MREF，格式与
#   make_mkv_fixtures.py 共用同一个写手），供门禁 `tests/cases/avi.bs` 使用。
#   纪律与 MKV 工具同一套：
#   ① 容器字节由 **ffmpeg（外部写手）** 产出；本文件只做**独立读取**（自带 RIFF 解析器，
#      与被测 BS 解码器不共享一行）。
#   ② 像素金标 = Pillow 对容器里那串 JPEG 的解码结果（MJPEG 有损，门禁侧容差 8）。
#   ③ 音频金标 = 容器里的 PCM 按 hub_audio 的同一把尺子（v/2^(bits-1)）换成 f32。
#   ④ 帧时长 = strh 的 scale/rate（AVI 没有逐帧时间戳，只有标称帧率），末帧同值。
#   依赖：Pillow；ffmpeg（`FFMPEG` 环境变量或 PATH）。
# @related: L4-domain/codec/video/avi.bs, tests/cases/avi.bs, tests/tools/make_mkv_fixtures.py
# @ai_keywords: AVI, RIFF, MJPEG, PCM, 夹具, 金标, MREF
# @usage: FFMPEG=/path/to/ffmpeg python3 tests/tools/make_avi_fixtures.py
# @complexity: medium
# ================================================================
import os
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_mkv_fixtures import D, make_sources, write_mref   # noqa: E402

from PIL import Image                                    # noqa: E402
import io                                                 # noqa: E402

FFMPEG = os.environ.get('FFMPEG') or 'ffmpeg'


def ff(args):
    cmd = [FFMPEG, '-y', '-hide_banner', '-loglevel', 'error'] + args
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError('ffmpeg failed: %s\n%s' % (' '.join(cmd), r.stderr))


def make_avi(tmp, name, acodec='pcm_s16le', vcodec='mjpeg', with_audio=True):
    out = os.path.join(D, name)
    args = ['-framerate', '5', '-i', os.path.join(tmp, 'f', 'f%d.png')]
    if with_audio:
        args += ['-i', os.path.join(tmp, 'a.wav')]
    args += ['-map', '0:v']
    if with_audio:
        args += ['-map', '1:a']
    args += ['-c:v', vcodec, '-pix_fmt', 'yuvj444p']
    if with_audio:
        args += ['-c:a', acodec]
    args += ['-f', 'avi', out]
    ff(args)
    return out


# ================================================================
# 独立 RIFF 读手
# ================================================================
def chunks(buf, start, end):
    p = start
    while p + 8 <= end:
        cid = buf[p:p + 4]
        sz = struct.unpack('<I', buf[p + 4:p + 8])[0]
        body = p + 8
        yield cid, body, min(body + sz, end)
        p = body + sz + (sz & 1)


def parse_streams(buf):
    streams = []
    for cid, body, end in chunks(buf, 12, len(buf)):
        if cid != b'LIST' or buf[body:body + 4] != b'hdrl':
            continue
        for c2, b2, e2 in chunks(buf, body + 4, end):
            if c2 != b'LIST' or buf[b2:b2 + 4] != b'strl':
                continue
            st = {'type': b'', 'handler': b'', 'scale': 0, 'rate': 0, 'start': 0,
                  'length': 0, 'w': 0, 'h': 0, 'ch': 0, 'arate': 0, 'bits': 0,
                  'atag': 0, 'comp': b''}
            for c3, b3, e3 in chunks(buf, b2 + 4, e2):
                if c3 == b'strh':
                    st['type'] = buf[b3:b3 + 4]
                    st['handler'] = buf[b3 + 4:b3 + 8]
                    (st['scale'], st['rate'], st['start'],
                     st['length']) = struct.unpack('<IIII', buf[b3 + 20:b3 + 36])
                elif c3 == b'strf':
                    if buf[b3:b3 + 4] == b'\x28\x00\x00\x00':
                        st['w'], st['h'] = struct.unpack('<ii', buf[b3 + 4:b3 + 12])
                        st['comp'] = buf[b3 + 16:b3 + 20]
                    else:
                        (st['atag'], st['ch'], st['arate'], _br, _ba,
                         st['bits']) = struct.unpack('<HHIIHH', buf[b3:b3 + 16])
            streams.append(st)
    return streams


def parse_movi(buf):
    """→ [(stream_no, kind, frame_bytes)]，kind 是 'dc/db' 或 'wb'。"""
    out = []

    def walk(start, end):
        for cid, body, e in chunks(buf, start, end):
            if cid == b'LIST':
                walk(body + 4, e)
                continue
            if cid == b'JUNK':
                continue
            no = (cid[0] - 48) * 10 + (cid[1] - 48)
            kind = cid[2:4]
            out.append((no, kind, bytes(buf[body:e])))

    for cid, body, end in chunks(buf, 12, len(buf)):
        if cid == b'LIST' and buf[body:body + 4] == b'movi':
            walk(body + 4, end)
    return out


def pcm_to_float(raw, bits, tag):
    out = []
    if tag == 3:                       # WAVE_FORMAT_IEEE_FLOAT
        step = bits // 8
        for i in range(0, len(raw), step):
            if bits == 32:
                out.append(struct.unpack('<f', raw[i:i + 4])[0])
            else:
                out.append(struct.unpack('<d', raw[i:i + 8])[0])
        return out
    if bits == 8:
        for v in raw:
            out.append(((v - 256) if v >= 128 else v) / 128.0)
    elif bits == 16:
        for i in range(0, len(raw), 2):
            out.append(struct.unpack('<h', raw[i:i + 2])[0] / 32768.0)
    elif bits == 24:
        for i in range(0, len(raw), 3):
            v = raw[i] | (raw[i + 1] << 8) | (raw[i + 2] << 16)
            if v >= 0x800000:
                v -= 0x1000000
            out.append(v / 8388608.0)
    elif bits == 32:
        for i in range(0, len(raw), 4):
            out.append(struct.unpack('<i', raw[i:i + 4])[0] / 2147483648.0)
    return out


def build_ref(path):
    buf = open(path, 'rb').read()
    streams = parse_streams(buf)
    chunks_ = parse_movi(buf)
    vtr = next((s for s in streams if s['type'] == b'vids'), None)
    atr = next((s for s in streams if s['type'] == b'auds'), None)
    w, h = vtr['w'], vtr['h']
    us = (1000000 * vtr['scale'] + vtr['rate'] // 2) // vtr['rate']
    frames = []
    for no, kind, payload in chunks_:
        if kind in (b'dc', b'db') and no == 0:
            im = Image.open(io.BytesIO(payload)).convert('RGB')
            if im.size != (w, h):
                raise SystemExit('jpeg size mismatch')
            frames.append((us, list(im.getdata())))
    ach = atr['ch'] if atr else 0
    arate = atr['arate'] if atr else 0
    audio = []
    if atr:
        raw = b''.join(p for no, kind, p in chunks_ if kind == b'wb' and no == 1)
        audio = pcm_to_float(raw, atr['bits'], atr['atag'])
    astart = 0
    if atr and atr['rate']:
        astart = (atr['start'] * atr['scale'] * 1000000 + atr['rate'] // 2) // atr['rate']
    write_mref(os.path.splitext(path)[0] + '.ref', w, h, 3, frames, audio,
               ach, arate, [], astart)
    return len(frames), len(audio)


def to_opendml(path):
    """把普通 AVI 拆成 `RIFF 'AVI '` + `RIFF 'AVIX'` 两段（OpenDML 的最小形状）。
    去掉 idx1（顺序解码不需要它）；ffmpeg 读得回才算合法。"""
    buf = open(path, 'rb').read()
    riff_end = struct.unpack('<I', buf[4:8])[0] + 8
    hdrl_raw = None
    movi_raw = []
    p = 12
    while p + 8 <= riff_end:
        cid = buf[p:p + 4]
        sz = struct.unpack('<I', buf[p + 4:p + 8])[0]
        body = p + 8
        pad = sz & 1
        if cid == b'LIST' and buf[body:body + 4] == b'hdrl':
            hdrl_raw = buf[p:body + sz + pad]
        elif cid == b'LIST' and buf[body:body + 4] == b'movi':
            q = body + 4
            while q + 8 <= body + sz:
                s2 = struct.unpack('<I', buf[q + 4:q + 8])[0]
                movi_raw.append(buf[q:q + 8 + s2 + (s2 & 1)])
                q = q + 8 + s2 + (s2 & 1)
        p = body + sz + pad
    if hdrl_raw is None or not movi_raw:
        raise SystemExit('no hdrl/movi')
    half = len(movi_raw) // 2

    def list_movi(items):
        d = b''.join(items)
        return b'LIST' + struct.pack('<I', 4 + len(d)) + b'movi' + d

    p1 = b'AVI ' + hdrl_raw + list_movi(movi_raw[:half])
    p2 = b'AVIX' + list_movi(movi_raw[half:])
    open(path, 'wb').write(b'RIFF' + struct.pack('<I', len(p1)) + p1
                          + b'RIFF' + struct.pack('<I', len(p2)) + p2)


def main():
    tmp = tempfile.mkdtemp(prefix='avmk')
    make_sources(tmp)
    made = []
    for name, kw in [
        ('av_3f_mjpeg_pcm.avi', {}),
        ('av_audio_s24.avi', {'acodec': 'pcm_s24le'}),
        ('av_audio_f32.avi', {'acodec': 'pcm_f32le'}),
    ]:
        p = make_avi(tmp, name, **kw)
        nf, na = build_ref(p)
        made.append((name, nf, na))
    # OpenDML：两段 RIFF，内容与基档同一份 ⇒ 金标同一份
    od = os.path.join(D, 'av_opendml.avi')
    open(od, 'wb').write(open(os.path.join(D, 'av_3f_mjpeg_pcm.avi'), 'rb').read())
    to_opendml(od)
    ff(['-i', od, '-f', 'null', '-'])
    # 多音轨（AVI 允许两条音频流）：整份 decode 明拒
    ff(['-framerate', '5', '-i', os.path.join(tmp, 'f', 'f%d.png'),
        '-i', os.path.join(tmp, 'a.wav'), '-i', os.path.join(tmp, 'a2.wav'),
        '-map', '0:v', '-map', '1:a', '-map', '2:a',
        '-c:v', 'mjpeg', '-c:a', 'pcm_s16le',
        '-f', 'avi', os.path.join(D, 'av_multi_streams.avi')])
    # 常见但不支持的编码：H.264 视频 / MP3 音频
    make_avi(tmp, 'av_rej_h264.avi', vcodec='libx264')
    make_avi(tmp, 'av_rej_mp3.avi', acodec='libmp3lame')
    # 拒档：坏魔数 / 截断
    p = make_avi(tmp, 'av_rej_magic.avi')
    b = bytearray(open(p, 'rb').read())
    b[0] = 0
    open(p, 'wb').write(bytes(b))
    p = make_avi(tmp, 'av_rej_trunc.avi')
    b = open(p, 'rb').read()
    open(p, 'wb').write(b[:len(b) // 3])
    for name, nf, na in made:
        print('%s: frames=%d samples=%d' % (name, nf, na))
    print('done')


if __name__ == '__main__':
    main()
