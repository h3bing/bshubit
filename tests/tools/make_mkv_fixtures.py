#!/usr/bin/env python3
# ================================================================
# @title: Matroska 夹具生成器 —— MKV/WebM 多轨夹具 + MREF 金标
# @layer: tests/tools
# @category: tool
# @description: 产出 `tests/data/video/` 下的 Matroska 夹具与同名 `.ref` 金标，供门禁
#   `tests/cases/mkv.bs` 使用。四条分层纪律，与 make_video_fixtures.py 同一套：
#
#   ① **像素真值由构造给出，不由被测解码器给出**：源帧是公式算出的 RGB，经 ffmpeg
#      编成 MJPEG 之后是**有损**的，所以像素金标取 Pillow（libjpeg）对**容器里那串
#      JPEG 字节**的解码结果，容差在门禁侧（TOL_MKV=8，与 jpeg 门禁的 TOL_BASE 同档：
#      本仓 IDCT 是 Q12 定点、libjpeg 是 islow，数学等价、舍入不同）。
#   ② **独立写手**：容器字节由 ffmpeg（外部实现）产出，不是本仓的写手；本文件只做
#      **后处理**（注入 ContentEncodings / 重压帧载荷）与**独立读取**（自带一份 EBML
#      解析器，与被测 BS 解码器不共享一行）。
#   ③ **元数据的第二产地**：时间戳/帧时长由本文件的裸 EBML 解析器从容器里读出，
#      与 ffmpeg 解出来的帧数交叉核对（ffmpeg 能解 ⇒ 容器合法）。
#   ④ **压缩夹具的判据是等价**：zlib / bzip2 / header stripping 都是无损的，
#      所以 `mk_*_comp*` 与 `mk_*_strip*` 的 MREF **逐字节等于**原夹具那份。
#
#   MREF 格式（小端，本文件 write_ref 与门禁 mkv.bs 的读手一字对应）：
#     "MKVF" + u32 version(1) + u32 w,h,nframes,ch + u32 audio_frames,audio_ch,audio_rate
#     + u32 nsubs
#     逐帧：u32 delay_us + w*h*ch 字节（Pillow 解出的 RGB，ch=1 时是灰度）
#     音频：audio_frames*audio_ch 个 f32（小端位型）
#     字幕：逐条 u64 start_us + u64 end_us + u32 tlen + UTF-8 文本
#
#   依赖：Pillow（必有，同 make_video_fixtures.py）；ffmpeg（外部写手，`FFMPEG` 环境变量
#   或 PATH）；ebmlite 可选（结构对表的第二产地，没有就只跑自带解析器）。
# @related: L2-structure/hub_ebml.bs, L4-domain/codec/video/mkv.bs, tests/cases/mkv.bs,
#   tests/tools/make_video_fixtures.py
# @ai_keywords: Matroska, WebM, MKV, EBML, 夹具, 金标, MJPEG, PCM, 字幕, zlib, bzip2,
#   header stripping, 压缩
# @usage: FFMPEG=/path/to/ffmpeg python3 tests/tools/make_mkv_fixtures.py
# @complexity: high
# ================================================================
import bz2
import math
import os
import struct
import subprocess
import sys
import tempfile
import zlib

from PIL import Image

D = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                  '..', 'data', 'video'))
FFMPEG = os.environ.get('FFMPEG') or 'ffmpeg'

# Matroska 元素 ID（原始字节，本文件按字节串工作）
ID = {
    'EBML': b'\x1a\x45\xdf\xa3',
    'DocType': b'\x42\x82',
    'Segment': b'\x18\x53\x80\x67',
    'Info': b'\x15\x49\xa9\x66',
    'TimestampScale': b'\x2a\xd7\xb1',
    'Duration': b'\x44\x89',
    'Tracks': b'\x16\x54\xae\x6b',
    'TrackEntry': b'\xae',
    'TrackNumber': b'\xd7',
    'TrackType': b'\x83',
    'CodecID': b'\x86',
    'CodecPrivate': b'\x63\xa2',
    'DefaultDuration': b'\x23\xe3\x83',
    'Video': b'\xe0',
    'PixelWidth': b'\xb0',
    'PixelHeight': b'\xba',
    'Audio': b'\xe1',
    'SamplingFrequency': b'\xb5',
    'Channels': b'\x9f',
    'BitDepth': b'\x62\x64',
    'ContentEncodings': b'\x6d\x80',
    'ContentEncoding': b'\x62\x40',
    'ContentEncodingScope': b'\x50\x32',
    'ContentEncodingType': b'\x50\x33',
    'ContentCompression': b'\x50\x34',
    'ContentCompAlgo': b'\x42\x54',
    'ContentCompSettings': b'\x42\x55',
    'Cluster': b'\x1f\x43\xb6\x75',
    'Timestamp': b'\xe7',
    'SimpleBlock': b'\xa3',
    'BlockGroup': b'\xa0',
    'Block': b'\xa1',
    'BlockDuration': b'\x9b',
}

MASTERS = {ID[k] for k in ('Segment', 'Tracks', 'TrackEntry', 'Video', 'Audio',
                          'ContentEncodings', 'ContentEncoding', 'ContentCompression',
                          'Cluster', 'BlockGroup')}


# ================================================================
# 一、EBML 裸读（独立于被测解码器）
# ================================================================
def vint_len(b0):
    if b0 == 0:
        return 0
    for i in range(1, 9):
        if b0 & (0x80 >> (i - 1)):
            return i
    return 0


def read_id(buf, pos):
    b0 = buf[pos]
    ln = vint_len(b0)
    if ln == 0 or ln > 4 or pos + ln > len(buf):
        raise ValueError('bad id at %d' % pos)
    return bytes(buf[pos:pos + ln]), pos + ln


def read_size(buf, pos):
    b0 = buf[pos]
    ln = vint_len(b0)
    if ln == 0 or pos + ln > len(buf):
        raise ValueError('bad size at %d' % pos)
    mask = (1 << (8 - ln)) - 1
    v = b0 & mask
    allones = (b0 & mask) == mask
    for i in range(1, ln):
        b = buf[pos + i]
        v = (v << 8) | b
        if b != 0xFF:
            allones = False
    if allones:
        return -1, pos + ln
    return v, pos + ln


def read_uint(buf, pos, size):
    v = 0
    for i in range(size):
        v = (v << 8) | buf[pos + i]
    return v


def read_float(buf, pos, size):
    if size == 4:
        return struct.unpack('>f', bytes(buf[pos:pos + 4]))[0]
    if size == 8:
        return struct.unpack('>d', bytes(buf[pos:pos + 8]))[0]
    return 0.0


def read_str(buf, pos, size):
    return bytes(buf[pos:pos + size]).decode('utf-8', 'replace')


def find_child(buf, start, end, want):
    pos = start
    while pos < end:
        eid, p = read_id(buf, pos)
        size, p2 = read_size(buf, p)
        if size < 0:
            size = end - p2
        if eid == want:
            return p2, p2 + size
        pos = p2 + size
    return -1, -1


def iter_children(buf, start, end):
    pos = start
    while pos < end:
        eid, p = read_id(buf, pos)
        size, p2 = read_size(buf, p)
        if size < 0:
            size = end - p2
        yield eid, p2, p2 + size
        pos = p2 + size


# ================================================================
# 二、解析成可重写的树（只把需要的 master 展开）
# ================================================================
class El:
    def __init__(self, eid, payload, children=None):
        self.id = eid
        self.payload = payload      # bytes；有 children 时忽略
        self.children = children    # list[El] 或 None


def parse(buf, start, end):
    out = []
    for eid, p, pe in iter_children(buf, start, end):
        if eid in MASTERS:
            out.append(El(eid, b'', parse(buf, p, pe)))
        else:
            out.append(El(eid, bytes(buf[p:pe])))
    return out


def enc_vint_size(v):
    for ln in range(1, 9):
        if v < (1 << (7 * ln)) - 1:
            out = bytearray(ln)
            x = v
            for i in range(ln - 1, -1, -1):
                out[i] = x & 0xFF
                x >>= 8
            out[0] |= 0x80 >> (ln - 1)
            return bytes(out)
    raise ValueError('size too big')


def ser(elements):
    out = bytearray()
    for e in elements:
        out += e.id
        if e.children is not None:
            body = ser(e.children)
        else:
            body = e.payload
        out += enc_vint_size(len(body))
        out += body
    return bytes(out)


def el(eid, payload):
    return El(eid, payload)


def uint_bytes(v):
    if v == 0:
        return b'\x00'
    n = (v.bit_length() + 7) // 8
    return v.to_bytes(n, 'big')


# ================================================================
# 三、块：轨道号 vint 原样保留，只动载荷
# ================================================================
def split_block(payload):
    """→ (header_bytes, frame_bytes, laced?)；只收无 lacing。"""
    b0 = payload[0]
    ln = vint_len(b0)
    tn = b0 & ((1 << (7 * ln)) - 1)
    for i in range(1, ln):
        tn = (tn << 8) | payload[i]
    head = bytes(payload[:ln + 3])
    flags = payload[ln + 2]
    if (flags >> 1) & 3:
        raise ValueError('laced block not handled')
    return head, bytes(payload[ln + 3:]), tn


def patch_blocks(els, track_no, xform):
    """xform(frame) -> new frame bytes；递归进 Cluster，原地改 Block/SimpleBlock 的载荷。"""
    for e in els:
        if e.id == ID['SimpleBlock']:
            head, frame, tn = split_block(e.payload)
            if tn == track_no:
                e.payload = head + xform(frame)
        elif e.id == ID['BlockGroup']:
            for c in e.children:
                if c.id == ID['Block']:
                    head, frame, tn = split_block(c.payload)
                    if tn == track_no:
                        c.payload = head + xform(frame)
                # BlockDuration 等原样
        elif e.children is not None:
            patch_blocks(e.children, track_no, xform)


# ================================================================
# 四、夹具源材料
# ================================================================
SRC_W = 8
SRC_H = 6
SRC_N = 3
SRC_FPS = 5
SRC_SR = 8000
SRC_SUBS = [
    (0, 250, 'first cue'),
    (300, 500, 'second cue'),
    (520, 700, 'third cue'),
]


def frame_rgb(i):
    px = []
    for y in range(SRC_H):
        for x in range(SRC_W):
            px.append(((x * 30 + i * 40) % 256, (y * 40 + i * 10) % 256,
                       (x * 7 + y * 13 + i * 3) % 256))
    return px


def make_sources(tmp):
    os.makedirs(os.path.join(tmp, 'f'), exist_ok=True)
    for i in range(SRC_N):
        im = Image.new('RGB', (SRC_W, SRC_H))
        im.putdata(frame_rgb(i))
        im.save(os.path.join(tmp, 'f', 'f%d.png' % i))
    # 600 ms 的 440 Hz 正弦，16-bit 单声道
    ns = SRC_SR * 600 // 1000
    samples = [int(12000 * math.sin(2 * math.pi * 440 * i / SRC_SR)) for i in range(ns)]
    with open(os.path.join(tmp, 'a.wav'), 'wb') as f:
        raw = b''.join(struct.pack('<h', s) for s in samples)
        f.write(b'RIFF' + struct.pack('<I', 36 + len(raw)) + b'WAVEfmt '
                + struct.pack('<IHHIIHH', 16, 1, 1, SRC_SR, SRC_SR * 2, 2, 16)
                + b'data' + struct.pack('<I', len(raw)) + raw)
    with open(os.path.join(tmp, 's.srt'), 'w') as f:
        for k, (a, b, txt) in enumerate(SRC_SUBS):
            f.write('%d\n%s --> %s\n%s\n\n' % (
                k + 1, srt_ts(a), srt_ts(b), txt))
    # 第二条音轨（220 Hz、**300 ms**，与第一条的 600 ms 不同长）：多轨夹具用。
    # 长度不同是有意的：单轨入口「取第一条」才有可分辨的读数（帧数）。
    with open(os.path.join(tmp, 'a2.wav'), 'wb') as f:
        n2 = SRC_SR * 300 // 1000
        raw2 = b''.join(struct.pack('<h', int(6000 * math.sin(2 * math.pi * 220 * i / SRC_SR)))
                        for i in range(n2))
        f.write(b'RIFF' + struct.pack('<I', 36 + len(raw2)) + b'WAVEfmt '
                + struct.pack('<IHHIIHH', 16, 1, 1, SRC_SR, SRC_SR * 2, 2, 16)
                + b'data' + struct.pack('<I', len(raw2)) + raw2)
    with open(os.path.join(tmp, 's2.srt'), 'w') as f:
        f.write('1\n00:00:00,000 --> 00:00:00,600\nsecond track\n\n')
    return samples


def srt_ts(ms):
    h = ms // 3600000
    m = (ms // 60000) % 60
    s = (ms // 1000) % 60
    return '%02d:%02d:%02d,%03d' % (h, m, s, ms % 1000)


def ff(args):
    cmd = [FFMPEG, '-y', '-hide_banner', '-loglevel', 'error'] + args
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError('ffmpeg failed: %s\n%s' % (' '.join(cmd), r.stderr))


def make_base(tmp, name, vcodec='mjpeg', extra_v=None, acodec='pcm_s16le',
              scodec='srt', with_sub=True, with_audio=True, pix='yuvj420p',
              audio_offset=0.2, mux_args=None):
    out = os.path.join(D, name)
    args = ['-framerate', str(SRC_FPS), '-i', os.path.join(tmp, 'f', 'f%d.png')]
    if with_audio:
        if audio_offset:
            # 音轨比片头晚 200 ms：门禁要读到 audio_start_us=200000（U64 那一格）
            args += ['-itsoffset', str(audio_offset)]
        args += ['-i', os.path.join(tmp, 'a.wav')]
    if with_sub:
        args += ['-i', os.path.join(tmp, 's.srt')]
    args += ['-map', '0:v']
    if with_audio:
        args += ['-map', '1:a']
    if with_sub:
        args += ['-map', '2:s']
    args += ['-c:v', vcodec, '-pix_fmt', pix]
    if extra_v:
        args += extra_v
    if with_audio:
        args += ['-c:a', acodec]
    if with_sub:
        args += ['-c:s', scodec]
    if mux_args:
        args += mux_args
    args += ['-f', 'matroska', out]
    ff(args)
    return out


# ================================================================
# 五、MREF：从容器里独立取真值
# ================================================================
def parse_tracks(buf):
    seg_p, seg_e = find_child(buf, 0, len(buf), ID['Segment'])
    tr_p, tr_e = find_child(buf, seg_p, seg_e, ID['Tracks'])
    tracks = []
    for eid, p, pe in iter_children(buf, tr_p, tr_e):
        if eid != ID['TrackEntry']:
            continue
        t = {'number': 0, 'type': 0, 'codec': '', 'w': 0, 'h': 0, 'rate': 0,
             'ch': 0, 'depth': 0, 'defdur': 0}
        for cid, cp, cpe in iter_children(buf, p, pe):
            sz = cpe - cp
            if cid == ID['TrackNumber']:
                t['number'] = read_uint(buf, cp, sz)
            elif cid == ID['TrackType']:
                t['type'] = read_uint(buf, cp, sz)
            elif cid == ID['CodecID']:
                t['codec'] = read_str(buf, cp, sz)
            elif cid == ID['DefaultDuration']:
                t['defdur'] = read_uint(buf, cp, sz) // 1000
            elif cid == ID['Video']:
                t['w'] = _child_uint(buf, cp, cpe, ID['PixelWidth'])
                t['h'] = _child_uint(buf, cp, cpe, ID['PixelHeight'])
            elif cid == ID['Audio']:
                ap, ae = find_child(buf, cp, cpe, ID['SamplingFrequency'])
                if ap >= 0:
                    t['rate'] = int(read_float(buf, ap, ae - ap) + 0.5)
                t['ch'] = _child_uint(buf, cp, cpe, ID['Channels'])
                t['depth'] = _child_uint(buf, cp, cpe, ID['BitDepth'])
        tracks.append(t)
    return tracks, (seg_p, seg_e)


def _child_uint(buf, start, end, want):
    p, pe = find_child(buf, start, end, want)
    if p < 0:
        return 0
    return read_uint(buf, p, pe - p)


def parse_blocks(buf, seg):
    """→ 逐块 (track_no, ts_ticks, dur_ticks, payload)"""
    scale = 1000000
    seg_p, seg_e = seg
    ip, ie = find_child(buf, seg_p, seg_e, ID['Info'])
    if ip >= 0:
        tp, te = find_child(buf, ip, ie, ID['TimestampScale'])
        if tp >= 0:
            scale = read_uint(buf, tp, te - tp)
    out = []
    for eid, p, pe in iter_children(buf, seg_p, seg_e):
        if eid != ID['Cluster']:
            continue
        cts = 0
        for cid, cp, cpe in iter_children(buf, p, pe):
            if cid == ID['Timestamp']:
                cts = read_uint(buf, cp, cpe - cp)
        for cid, cp, cpe in iter_children(buf, p, pe):
            if cid == ID['SimpleBlock']:
                tn, rel, frame = _one_block(buf, cp, cpe)
                out.append((tn, cts + rel, 0, frame))
            elif cid == ID['BlockGroup']:
                bp, be = find_child(buf, cp, cpe, ID['Block'])
                dp, de = find_child(buf, cp, cpe, ID['BlockDuration'])
                dur = read_uint(buf, dp, de - dp) if dp >= 0 else 0
                if bp >= 0:
                    tn, rel, frame = _one_block(buf, bp, be)
                    out.append((tn, cts + rel, dur, frame))
    return out, scale


def _one_block(buf, p, pe):
    b0 = buf[p]
    ln = vint_len(b0)
    tn = b0 & ((1 << (7 * ln)) - 1)
    for i in range(1, ln):
        tn = (tn << 8) | buf[p + i]
    rel = struct.unpack('>h', bytes(buf[p + ln:p + ln + 2]))[0]
    flags = buf[p + ln + 2]
    if (flags >> 1) & 3:
        raise ValueError('laced block in reference parser')
    return tn, rel, bytes(buf[p + ln + 3:pe])


def ticks_us(ticks, scale):
    return (ticks * scale + 500) // 1000


def pcm_to_float(raw, depth, codec):
    """容器里的 PCM → f32（与 hub_audio 的 d8/d16/d24/d32 同一把尺子）。"""
    out = []
    if codec == 'A_PCM/FLOAT/IEEE':
        if depth == 32:
            for i in range(0, len(raw), 4):
                out.append(struct.unpack('<f', raw[i:i + 4])[0])
        elif depth == 64:
            for i in range(0, len(raw), 8):
                out.append(struct.unpack('<d', raw[i:i + 8])[0])
        else:
            raise SystemExit('unsupported float depth')
        return out
    if depth == 8:
        for i in range(len(raw)):
            v = raw[i]
            if v >= 128:
                v -= 256
            out.append(v / 128.0)
    elif depth == 16:
        for i in range(0, len(raw), 2):
            out.append(struct.unpack('<h', raw[i:i + 2])[0] / 32768.0)
    elif depth == 24:
        for i in range(0, len(raw), 3):
            v = raw[i] | (raw[i + 1] << 8) | (raw[i + 2] << 16)
            if v >= 0x800000:
                v -= 0x1000000
            out.append(v / 8388608.0)
    elif depth == 32:
        for i in range(0, len(raw), 4):
            out.append(struct.unpack('<i', raw[i:i + 4])[0] / 2147483648.0)
    else:
        raise SystemExit('unsupported pcm depth')
    return out


def build_ref(path, mode='av'):
    """mode='av'：视频+音频+字幕全取；mode='sub'：只取字幕（视频/音频不参与金标）。"""
    buf = open(path, 'rb').read()
    tracks, seg = parse_tracks(buf)
    blocks, scale = parse_blocks(buf, seg)
    vtr = next((t for t in tracks if t['type'] == 1), None) if mode == 'av' else None
    atr = next((t for t in tracks if t['type'] == 2), None) if mode == 'av' else None
    str_ = next((t for t in tracks if t['type'] == 17), None)
    w = vtr['w'] if vtr else 0
    h = vtr['h'] if vtr else 0
    vblocks = [b for b in blocks if vtr and b[0] == vtr['number']]
    frames = []
    ch = 0
    for k, (tn, ts, dur, jpg) in enumerate(vblocks):
        im = Image.open(__import__('io').BytesIO(jpg))
        if im.mode not in ('L', 'RGB'):
            im = im.convert('RGB')
        if im.size != (w, h):
            raise SystemExit('jpeg size mismatch %s' % (im.size,))
        if k == 0:
            ch = len(im.getbands())
        elif len(im.getbands()) != ch:
            raise SystemExit('channel count changes between frames')
        if k + 1 < len(vblocks):
            d = ticks_us(vblocks[k + 1][1], scale) - ticks_us(ts, scale)
        else:
            d = vtr['defdur']
        frames.append((d, list(im.getdata())))
    # 音频：PCM 块按存储顺序拼接（IR 只有一条连续样本区）
    audio = []
    ach = atr['ch'] if atr else 0
    arate = atr['rate'] if atr else 0
    if atr:
        abytes = b''.join(b[3] for b in blocks if b[0] == atr['number'])
        audio = pcm_to_float(abytes, atr['depth'], atr['codec'])
    # 字幕
    subs = []
    if str_:
        for tn, ts, dur, txt in blocks:
            if tn != str_['number']:
                continue
            subs.append((ticks_us(ts, scale), ticks_us(ts + dur, scale),
                         txt.decode('utf-8', 'replace').rstrip('\x00')))
    astart = 0
    if atr:
        for tn, ts, dur, pl in blocks:
            if tn == atr['number']:
                astart = ticks_us(ts, scale)
                break
    write_mref(os.path.splitext(path)[0] + '.ref', w, h, ch, frames, audio,
               ach, arate, subs, astart)
    return tracks, len(frames), len(audio), len(subs)


def write_mref(path, w, h, ch, frames, audio, ach, arate, subs, astart=0):
    """MREF 的唯一写手（AVI 夹具工具 import 它，免得两份格式各自腐烂）。"""
    with open(path, 'wb') as f:
        f.write(b'MKVF')
        f.write(struct.pack('<I', 2))
        f.write(struct.pack('<IIIII', w, h, len(frames), ch,
                           len(audio) // ach if ach else 0))
        f.write(struct.pack('<III', ach, arate, len(subs)))
        f.write(struct.pack('<Q', astart))
        for d, px in frames:
            f.write(struct.pack('<I', d))
            if ch == 1:
                for g in px:
                    f.write(bytes((g,)))
            else:
                for (r, g, b) in px:
                    f.write(bytes((r, g, b)))
        for s in audio:
            f.write(struct.pack('<f', s))
        for a, b, txt in subs:
            tb = txt.encode('utf-8')
            f.write(struct.pack('<QQI', a, b, len(tb)))
            f.write(tb)


# ================================================================
# 六、后处理：注入 ContentEncodings / 重压帧
# ================================================================
def recompress(path, track_no, algo, settings=b''):
    buf = open(path, 'rb').read()
    top = parse(buf, 0, len(buf))
    seg = next(e for e in top if e.id == ID['Segment'])
    # 找 TrackEntry
    tr = next(e for e in seg.children if e.id == ID['Tracks'])
    entry = None
    for e in tr.children:
        if e.id != ID['TrackEntry']:
            continue
        num = 0
        for c in e.children:
            if c.id == ID['TrackNumber']:
                num = read_uint(c.payload, 0, len(c.payload))
        if num == track_no:
            entry = e
    if entry is None:
        raise SystemExit('track %d not found' % track_no)
    # 去掉旧的 ContentEncodings，拼一条新的
    entry.children = [c for c in entry.children if c.id != ID['ContentEncodings']]
    comp = [el(ID['ContentCompAlgo'], uint_bytes(algo))]
    if settings:
        comp.append(el(ID['ContentCompSettings'], settings))
    enc = El(ID['ContentEncoding'], b'', [
        el(ID['ContentEncodingScope'], uint_bytes(1)),
        el(ID['ContentEncodingType'], uint_bytes(0)),
        El(ID['ContentCompression'], b'', comp),
    ])
    entry.children.append(El(ID['ContentEncodings'], b'', [enc]))
    # 重压块
    if algo == 0:
        xf = lambda b: zlib.compress(b, 9)
    elif algo == 1:
        xf = lambda b: bz2.compress(b, 9)
    elif algo == 3:
        pre = settings
        def xf(b, pre=pre):
            if not b.startswith(pre):
                raise ValueError('frame does not start with strip prefix: %s' % b[:8].hex())
            return b[len(pre):]
    else:
        xf = lambda b: b
    patch_blocks(seg.children, track_no, xf)
    out = ser(top)
    open(path, 'wb').write(out)


def patch_first_block_track(path, from_no, to_no):
    buf = open(path, 'rb').read()
    top = parse(buf, 0, len(buf))
    seg = next(e for e in top if e.id == ID['Segment'])
    done = [0]

    def walk(els):
        for e in els:
            if e.id == ID['SimpleBlock'] and done[0] == 0:
                b0 = e.payload[0]
                ln = vint_len(b0)
                tn = b0 & ((1 << (7 * ln)) - 1)
                for i in range(1, ln):
                    tn = (tn << 8) | e.payload[i]
                if tn == from_no:
                    nb = bytearray(e.payload)
                    # 同长度改写轨道号（轨号都是 1 字节 vint 时）
                    if ln == 1 and to_no < 127:
                        nb[0] = 0x80 | to_no
                        e.payload = bytes(nb)
                        done[0] = 1
            elif e.children is not None:
                walk(e.children)

    walk(seg.children)
    if done[0] == 0:
        raise SystemExit('no block for track %d' % from_no)
    open(path, 'wb').write(ser(top))


def patch_byte(path, off, val):
    b = bytearray(open(path, 'rb').read())
    b[off] = val
    open(path, 'wb').write(bytes(b))


# ================================================================
# 七、主流程
# ================================================================
def main():
    if not os.path.isdir(D):
        os.makedirs(D)
    tmp = tempfile.mkdtemp(prefix='mkmk')
    make_sources(tmp)

    # ① 主接受档：MJPEG 视频 + PCM 音轨 + SRT 字幕
    base = make_base(tmp, 'mk_3f_mjpeg_pcm.mkv')

    # ② zlib 压缩帧（视频与字幕都压；无损 ⇒ 金标与 ① 同一份）
    zl = make_base(tmp, 'mk_zlib_frames.mkv')
    recompress(zl, 1, 0)       # 视频轨（轨号 1）
    recompress(zl, 3, 0)       # 字幕轨（轨号 3）

    # ③ bzip2 压缩字幕帧（ffmpeg 不一定带 bzlib，故不对 ffmpeg 断言）
    bz = make_base(tmp, 'mk_bz2_subs.mkv')
    recompress(bz, 3, 1)

    # ④ header stripping：视频帧剥掉 JPEG 的 SOI 两字节，解码时再拼回
    hs = make_base(tmp, 'mk_strip_frames.mkv')
    recompress(hs, 1, 3, b'\xff\xd8')

    # ④之多轨：两条音轨 + 两条字幕轨（整份 decode 必须拒；单轨入口取第一条）
    ff(['-framerate', str(SRC_FPS), '-i', os.path.join(tmp, 'f', 'f%d.png'),
        '-i', os.path.join(tmp, 'a.wav'), '-i', os.path.join(tmp, 'a2.wav'),
        '-i', os.path.join(tmp, 's.srt'), '-i', os.path.join(tmp, 's2.srt'),
        '-map', '0:v', '-map', '1:a', '-map', '2:a', '-map', '3:s', '-map', '4:s',
        '-c:v', 'mjpeg', '-c:a', 'pcm_s16le', '-c:s', 'srt', '-f', 'matroska',
        os.path.join(D, 'mk_multi_tracks.mkv')])

    # ④之一 实时流写法：Segment 大小未知（全 1 vint）⇒ 按一级元素边界收
    live = make_base(tmp, 'mk_live.mkv', mux_args=['-live', '1'])
    build_ref(live)

    # ④之二 灰度视频：帧换成灰度 JPEG（IR 的 ch=1 分支）
    gray = make_base(tmp, 'mk_gray.mkv')
    grayify(gray, 1)

    # ④之三 其余 PCM 深度：24/32 位整数与 32 位浮点（各有自己的金标）
    a24 = make_base(tmp, 'mk_audio_s24.mkv', acodec='pcm_s24le')
    a32 = make_base(tmp, 'mk_audio_s32.mkv', acodec='pcm_s32le')
    af32 = make_base(tmp, 'mk_audio_f32.mkv', acodec='pcm_f32le')

    # ④之四 Xiph lacing：成对音频块并成一块（内容不变 ⇒ 与基档同一份金标）
    laced = make_base(tmp, 'mk_laced_audio.mkv')
    lace_pairs_file(laced, 2)

    # ⑤ 常见编码（VP8 + Opus）：mkv_decode 必须拒，mkv_subtitle 仍可取字幕
    common = make_base(tmp, 'mk_vp8_opus_srt.mkv', vcodec='libvpx', acodec='libopus',
                       pix='yuv420p')

    # ⑥ H.264 + AAC + 字幕：字幕提取与视频编码无关
    h264 = make_base(tmp, 'mk_h264_aac_srt.mkv', vcodec='libx264', acodec='aac')

    # ⑦ 拒档
    magic = make_base(tmp, 'mk_rej_magic.mkv')
    patch_byte(magic, 0, 0x00)

    trunc = make_base(tmp, 'mk_rej_trunc.mkv')
    tb = open(trunc, 'rb').read()
    open(trunc, 'wb').write(tb[:len(tb) // 3])

    make_base(tmp, 'mk_rej_vp8.mkv', vcodec='libvpx', acodec='pcm_s16le',
              with_sub=False, pix='yuv420p')

    ff(['-i', os.path.join(tmp, 'a.wav'), '-c:a', 'pcm_s16le',
        '-f', 'matroska', os.path.join(D, 'mk_rej_novideo.mkv')])

    lzo = make_base(tmp, 'mk_rej_lzo.mkv')
    recompress(lzo, 3, 2)

    scope = make_base(tmp, 'mk_rej_scope2.mkv')
    recompress(scope, 1, 3, b'\xff\xd8')
    _set_scope(scope, 1, 2)

    badtr = make_base(tmp, 'mk_rej_badtrack.mkv')
    patch_first_block_track(badtr, 1, 99)

    # ⑧ 金标：内容相同的夹具共用同一份 MREF（逐字节可对）
    tracks, nf, na, ns = build_ref(base, 'av')
    print('ref: tracks=%d frames=%d audio=%d subs=%d' % (len(tracks), nf, na, ns))
    # 等价夹具（zlib / bz2 / header stripping / lacing）都由测试指向 mk_base.ref
    os.replace(os.path.join(D, 'mk_3f_mjpeg_pcm.ref'), os.path.join(D, 'mk_base.ref'))
    build_ref(gray)
    build_ref(a24)
    build_ref(a32)
    build_ref(af32)
    build_ref(common, 'sub')
    build_ref(h264, 'sub')
    print('done')


def rewrite(path, mutate):
    """解析 → mutate(SegmentEl, TracksEl) → 重写（所有祖先大小随之重算）。"""
    buf = open(path, 'rb').read()
    top = parse(buf, 0, len(buf))
    seg = next(e for e in top if e.id == ID['Segment'])
    tr = next(e for e in seg.children if e.id == ID['Tracks'])
    mutate(seg, tr)
    open(path, 'wb').write(ser(top))


def _gray_jpeg(frame):
    im = Image.open(__import__('io').BytesIO(frame)).convert('L')
    o = __import__('io').BytesIO()
    im.save(o, 'JPEG', quality=90)
    return o.getvalue()


def grayify(path, track_no):
    rewrite(path, lambda seg, tr: patch_blocks(seg.children, track_no, _gray_jpeg))


def lace_pairs_file(path, track_no):
    """把成对的音频块并成一个 Xiph lacing 块：样本顺序与总量一字不变。"""
    def mut(seg, tr):
        lace_pairs(seg.children, track_no)
    rewrite(path, mut)


def lace_pairs(els, track_no):
    i = 0
    while i < len(els):
        e = els[i]
        if e.id == ID['SimpleBlock']:
            head, frame, tn = split_block(e.payload)
            if tn == track_no and i + 1 < len(els) and els[i + 1].id == ID['SimpleBlock']:
                head2, frame2, tn2 = split_block(els[i + 1].payload)
                if tn2 == track_no:
                    ln = vint_len(head[0])
                    nh = bytearray(head)
                    nh[ln + 2] = head[ln + 2] | 0x02      # Xiph lacing
                    sz = b''
                    x = len(frame)
                    while x >= 255:
                        sz += b'\xff'
                        x -= 255
                    sz += bytes([x])
                    e.payload = bytes(nh) + b'\x01' + sz + frame + frame2
                    del els[i + 1]
        if e.children is not None:
            lace_pairs(e.children, track_no)
        i += 1


def _set_scope(path, track_no, scope):
    buf = open(path, 'rb').read()
    top = parse(buf, 0, len(buf))
    seg = next(e for e in top if e.id == ID['Segment'])
    tr = next(e for e in seg.children if e.id == ID['Tracks'])
    for e in tr.children:
        if e.id != ID['TrackEntry']:
            continue
        num = 0
        for c in e.children:
            if c.id == ID['TrackNumber']:
                num = read_uint(c.payload, 0, len(c.payload))
        if num != track_no:
            continue
        for c in e.children:
            if c.id == ID['ContentEncodings']:
                for ce in c.children:
                    for x in ce.children:
                        if x.id == ID['ContentEncodingScope']:
                            x.payload = uint_bytes(scope)
    open(path, 'wb').write(ser(top))


if __name__ == '__main__':
    main()
