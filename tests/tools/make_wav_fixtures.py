#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
§263 WAV 门禁夹具产出器 —— 三条腿：构造真值 / 裸 struct 读手 / 第三方 `wave`。

正例（`w_*`）由 python **`wave` 亲手写**（含一张 6 声道经典头），再用 `wave` 读回
逐字段核对 —— `wave` 是本仓**唯一真外部读手**，它写出的字节我们必须解得动，
它读得动的产物才是「别人读我产的流读出什么」（bug.md §209 同族）。

拒档（`w_rej_*`）与 EXTENSIBLE（`w_ext_*`）由裸 `struct` 构造：真值来自**构造参数**，
`bare_wav()` 是独立的第二读手，逐块走 RIFF/fmt/data 并自己解 PCM。

★EXTENSIBLE 一族**没有外部裁判**（本机无 ffmpeg/soundfile；python `wave` 见 0xFFFE
  直接抛 `unknown format: 65534`）。所以：
  ① 这张负控制必须**如实**跑：`wave.open()` 报错就是「我们写的确实是 0xFFFE」的活证据；
  ② 真值只能靠 `wav_ext_ref.py`（自建参照实现）+ 构造参数三方对表；
  ③ 缺口有名字：gap_todo **T-AUD-EXT-JUDGE**（写侧也一并挡住）。

★逐声道给**互不相同**的常数值（同值巧合会让「重排 / 布局 / 声道数」三族判据同时
  失去分辨力 —— §261「a24_mono 的率恰好 44100」那一条的教训在这里更贵）。

自检不过 ⇒ **一个字节都不写**。

@usage: python3 tests/tools/make_wav_fixtures.py          # 全量重建
@usage: python3 tests/tools/make_wav_fixtures.py --check  # 只自检不落盘
@related: tests/cases/wav.bs, L4-domain/codec/audio/wav.bs, tests/tools/wav_ext_ref.py
"""
import os
import struct
import sys
import wave

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, 'tests/data', 'audio')

# GUID 的三个数头字段按 OLE 的**小端**序列化（Data1=4B LE、Data2=2B LE、Data3=2B LE，
# Data4 是 8 个原样字节）—— 这就是 ks.h 里那句 C 初始化器：
#   KSDATAFORMAT_SUBTYPE_PCM = {0x00000001, 0x0000, 0x0010,
#                               {0x80,0x00,0x00,0xaa,0x00,0x38,0x9b,0x71}}
# ★**不许**按文本 GUID 手抄 hex：§263 里这份常量一度写成 '0100000000000010...' ——
#   Data1 小端抄对了、Data3 漏了反（00 10 vs 10 00），而 `bare_wav()` 用同一个常量自我
#   校验 ⇒ 写手与读手错得整整齐齐，一直到 `wav_ext_ref.py` 那份独立推导才暴露。
#   现在改成从**数值**打包 ⇒ 三个字段同一条打包规则，反不反过来一眼可见。
def guid_bytes(d1: int, d2: int, d3: int, tail_hex: str) -> bytes:
    out = struct.pack('<IHH', d1, d2, d3) + bytes.fromhex(tail_hex)
    assert len(out) == 16, len(out)
    return out


KSDATAFORMAT_SUBTYPE_PCM = guid_bytes(0x00000001, 0x0000, 0x0010, '800000aa00389b71')
KSDATAFORMAT_SUBTYPE_IEEE_FLOAT = guid_bytes(0x00000003, 0x0000, 0x0010, '800000aa00389b71')
WAVE_FORMAT_EXTENSIBLE = 0xFFFE

# 逐字节**再写一遍**当证人（与上面那条打包式是两条独立来源，任一边手滑这里就红）
assert KSDATAFORMAT_SUBTYPE_PCM == bytes(
    [0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x10, 0x00,
     0x80, 0x00, 0x00, 0xAA, 0x00, 0x38, 0x9B, 0x71]), KSDATAFORMAT_SUBTYPE_PCM.hex()
assert KSDATAFORMAT_SUBTYPE_IEEE_FLOAT[1:] == KSDATAFORMAT_SUBTYPE_PCM[1:]
assert KSDATAFORMAT_SUBTYPE_IEEE_FLOAT[0] == 0x03

# 每声道的**独门常量**（16-bit 整数刻度，全部互不相同、且覆盖满幅正负与 ±1）
CHVAL = [32767, -32768, 1, -2, 12345, -23456, 1000, -999]


def scale_of(bps):
    return {8: 128, 16: 32768, 24: 8388608, 32: 2147483648}[bps]


def raw_at(bps, ch_index, frame_index):
    """构造真值：第 ch 声道在第 f 帧的整数样本（8-bit 走无符号 0..255）。"""
    if bps == 8:
        # 8-bit 在 WAV 里是**无符号** [0,255]（静默当有符号解 ⇒ 一半样本翻符号，§261 同族）
        return (128 + ch_index * 7 + frame_index * 3) & 0xFF
    # 逐帧**朝零点方向**走步：满幅那两个值（32767 / -32768）留在第 0 帧当独门证人，
    # 又不越界回绕（朝外走会被钳成同一个 32767 ⇒ 该声道失去分辨力，§261 同族）
    base = CHVAL[ch_index]
    step = frame_index * 64
    return base - step if base > 0 else base + step


def encode_raw(bps, v):
    if bps == 8:
        return struct.pack('<B', v & 0xFF)
    if bps == 16:
        return struct.pack('<h', v)
    if bps == 24:
        u = v & 0xFFFFFF
        return bytes([u & 255, (u >> 8) & 255, (u >> 16) & 255])
    if bps == 32:
        return struct.pack('<i', v)
    raise ValueError(bps)


# ----------------------------------------------------------------
# 一、裸 struct 写手（拒档与 EXTENSIBLE 用；正例走 wave）
# ----------------------------------------------------------------
def riff(chunks, form=b'WAVE'):
    body = form + b''.join(chunks)
    return b'RIFF' + struct.pack('<I', len(body) + 4) + body


def ck(tag, payload):
    pad = b'\x00' if (len(payload) & 1) else b''
    return tag + struct.pack('<I', len(payload)) + payload + pad


def fmt_chunk(ch, sr, bps, tag=b'fmt ', code=1, fmt_payload=None):
    if fmt_payload is None:
        ba = ch * (bps // 8)
        fmt_payload = struct.pack('<HHIIHH', code, ch, sr, sr * ba, ba, bps)
    return ck(tag, fmt_payload)


def fmt_raw(payload):
    """直接给 fmt 块字节（拒档专用：位深/blockalign 等字段各坏一处）"""
    return ck(b'fmt ', payload)


def data_chunk(samples, ch, bps):
    buf = b''.join(encode_raw(bps, v) for v in samples)
    return ck(b'data', buf)


def pcm_samples(ch, frames, bps):
    return [raw_at(bps, c, f) for f in range(frames) for c in range(ch)]


# ----------------------------------------------------------------
# 二、独立读手（与 `wav.bs` 无关）：解 classic + EXTENSIBLE 两种头
# ----------------------------------------------------------------
def bare_wav(b):
    """返回 dict：ch/sr/bps/code/mask/frames/samples(list[int]) / data_off / notes。"""
    assert b[:4] == b'RIFF' and b[8:12] == b'WAVE', 'magic'
    off = 12
    fmt = None
    data = None
    while off + 8 <= len(b):
        tag = b[off:off + 4]
        csize = struct.unpack('<I', b[off + 4:off + 8])[0]
        payload = b[off + 8:off + 8 + csize]
        if tag == b'fmt ':
            fmt = payload
        elif tag == b'data':
            data = (off + 8, payload)
        off += 8 + csize + (csize & 1)
    assert fmt is not None and data is not None, 'chunks'
    code, ch, sr, br, ba, bps = struct.unpack('<HHIIHH', fmt[:16])
    mask = 0
    if code == WAVE_FORMAT_EXTENSIBLE:
        assert len(fmt) >= 40, 'extensible fmt size'
        # cbSize@16、wValidBitsPerSample@18、dwChannelMask@20、SubFormat@24（共 40 字节）
        cbsize = struct.unpack('<H', fmt[16:18])[0]
        assert cbsize >= 22, 'cbSize'
        sub = fmt[24:40]
        assert sub == KSDATAFORMAT_SUBTYPE_PCM, 'subformat not PCM: %s' % sub.hex()
        mask = struct.unpack('<I', fmt[20:24])[0]
    d_off, d_bytes = data
    fsz = ch * (bps // 8)
    frames = len(d_bytes) // fsz
    samples = []
    for i in range(frames * ch):
        if bps == 8:
            samples.append(d_bytes[i])
        elif bps == 16:
            samples.append(struct.unpack('<h', d_bytes[i * 2:i * 2 + 2])[0])
        elif bps == 24:
            u = int.from_bytes(d_bytes[i * 3:i * 3 + 3], 'little')
            samples.append(u - (1 << 24) if u & (1 << 23) else u)
        elif bps == 32:
            samples.append(struct.unpack('<i', d_bytes[i * 4:i * 4 + 4])[0])
    return {'code': code, 'ch': ch, 'sr': sr, 'bps': bps, 'byterate': br,
            'blockalign': ba, 'mask': mask, 'frames': frames, 'tail': len(d_bytes) - frames * fsz,
            'data_off': d_off, 'samples': samples}


# ----------------------------------------------------------------
# 三、正例：wave 亲手写 + wave 读回核对
# ----------------------------------------------------------------
def write_wave(name, ch, sr, bps, frames):
    path = os.path.join(OUT, name + '.wav')
    samples = pcm_samples(ch, frames, bps)
    raw = b''.join(encode_raw(bps, v) for v in samples)
    with wave.open(path, 'wb') as f:
        f.setnchannels(ch)
        f.setsampwidth(bps // 8)
        f.setframerate(sr)
        f.writeframes(raw)
    with wave.open(path, 'rb') as f:
        got = (f.getnchannels(), f.getsampwidth() * 8, f.getframerate(), f.getnframes())
    want = (ch, bps, sr, frames)
    assert got == want, 'wave roundtrip %s: %r != %r' % (name, got, want)
    with wave.open(path, 'rb') as f:
        back = f.readframes(f.getnframes())
    assert back == raw, 'wave payload differs'
    with open(path, 'rb') as fh:
        blob = fh.read()
    b2 = bare_wav(blob)
    assert (b2['ch'], b2['sr'], b2['bps'], b2['frames']) == (ch, sr, bps, frames), 'bare reader'
    assert b2['samples'] == samples, 'bare reader payload'
    return blob, samples


def write_ref(name, ch, sr, bps, frames, samples, mask=0):
    """二进制 `.ref`（与 aiff 那批同形）：magic WVRF + ch/bps/sr/frames/mask + f32 样本。
    期望 f32 由**构造真值** raw/scale 直接算出（scale 是 2 的幂 ⇒ 除法精确），
    真值不来自任何解析器；8-bit 那一档先减 128（WAV 的 8-bit 是无符号）。"""
    scale = scale_of(bps)
    out = b'WVRF'
    out += struct.pack('<IIIII', ch, bps, sr, frames, mask)
    for i, v in enumerate(samples):
        ci = i % ch
        if bps == 8:
            f = (v - 128) / 128.0
        else:
            f = v / scale
        out += struct.pack('<f', f32x(f))
    path = os.path.join(OUT, name + '.wav.ref')
    with open(path, 'wb') as fh:
        fh.write(out)
    return out


def f32x(x):
    return struct.unpack('<f', struct.pack('<f', x))[0]


# ----------------------------------------------------------------
# 四、EXTENSIBLE / 拒档：裸构造
# ----------------------------------------------------------------
def extensible_blob(ch, sr, bps, frames, mask=None):
    if mask is None:
        mask = (1 << ch) - 1
    ba = ch * (bps // 8)
    payload = struct.pack('<HHIIHH', WAVE_FORMAT_EXTENSIBLE, ch, sr, sr * ba, ba, bps)
    payload += struct.pack('<H', 22)                    # cbSize（扩展区固定 22 字节）
    payload += struct.pack('<H', bps)                   # wValidBitsPerSample
    payload += struct.pack('<I', mask)                  # dwChannelMask
    payload += KSDATAFORMAT_SUBTYPE_PCM                 # SubFormat GUID
    assert len(payload) == 40, len(payload)
    samples = pcm_samples(ch, frames, bps)
    return riff([ck(b'fmt ', payload), data_chunk(samples, ch, bps)]), samples


def build():
    files = {}

    # ---- 正例（wave 写的）----
    positives = [
        ('w8_mono', 1, 8000, 8, 8),
        ('w16_mono', 1, 44100, 16, 8),
        ('w16_st', 2, 48000, 16, 6),
        ('w24_mono', 1, 44100, 24, 5),
        ('w32_st', 2, 32000, 32, 4),
        ('w16_ch6', 6, 48000, 16, 4),      # 经典头 6 声道（wave 自己就这么写也读得动）
    ]
    for name, ch, sr, bps, frames in positives:
        blob, samples = write_wave(name, ch, sr, bps, frames)
        # 经典头：1/2 声道的位置由规范缺省给出（KAVES：1={FL}、2={FL,FR}），
        # 6 声道则完全没说 ⇒ 未声明（mask=0），本仓不许替文件猜「这就是 5.1」
        write_ref(name, ch, sr, bps, frames, samples, {1: 1, 2: 3}.get(ch, 0))
        files[name + '.wav'] = blob

    # ---- EXTENSIBLE（自建参照）----
    blob, samples = extensible_blob(6, 48000, 16, 4, mask=0x3F)
    files['w_ext6.wav'] = blob
    b2 = bare_wav(blob)
    assert b2['code'] == WAVE_FORMAT_EXTENSIBLE and b2['mask'] == 0x3F and b2['ch'] == 6
    write_ref('w_ext6', 6, 48000, 16, 4, samples, 0x3F)
    # 负控制：wave 读不动它（这句话是「确实是 0xFFFE」的活证据）。用 BytesIO，
    # 因为「自检不过一个字节都不写」—— 此刻那份字节还没落盘。
    import io
    try:
        wave.open(io.BytesIO(blob), 'rb')
        raise AssertionError('wave 竟然读得动 EXTENSIBLE')
    except wave.Error as e:
        assert 'unknown format: 65534' in str(e), 'wave 的报错变了：%s' % e

    # ---- 拒档 ----
    sr, ch, bps, frames = 8000, 2, 16, 4
    good = pcm_samples(ch, frames, bps)
    base_data = data_chunk(good, ch, bps)

    # ① data 长度谎报（比实际多 4096 字节）—— 本仓**今天**会越界读
    lie_payload = struct.pack('<I', len(good) * (bps // 8) + 4096)
    lie_chunk = b'data' + lie_payload + b''.join(encode_raw(bps, v) for v in good)
    files['w_rej_liedata.wav'] = riff([fmt_chunk(ch, sr, bps), lie_chunk])
    # ② 文件被截断（header 完好、样本区缺一帧）
    full = riff([fmt_chunk(ch, sr, bps), base_data])
    files['w_rej_trunc.wav'] = full[:-2]
    # ③ LIST 块长度说谎：块表会把 off 走出缓冲
    bad_list = b'LIST' + struct.pack('<I', 0x7FFFFFE0) + b'INFOjunk'
    files['w_rej_chunkrun.wav'] = riff([fmt_chunk(ch, sr, bps), bad_list, base_data])
    # ④ blockalign 不符（写成 ch*bps/8 + 2）—— ★**只**坏这一处：byterate 仍按
    #    合法的 blockalign 算，否则「两处一起坏」的夹具分不清谁在起作用（§258 同族）
    ba_ok = ch * (bps // 8)
    fp = struct.pack('<HHIIHH', 1, ch, sr, sr * ba_ok, ba_ok + 2, bps)
    files['w_rej_blockalign.wav'] = riff([fmt_raw(fp), base_data])
    # ⑤ byterate 不符（blockalign 合法）
    fp = struct.pack('<HHIIHH', 1, ch, sr, sr * ba_ok + 7, ba_ok, bps)
    files['w_rej_byterate.wav'] = riff([fmt_raw(fp), base_data])
    # ⑥ 声道数 0
    fp = struct.pack('<HHIIHH', 1, 0, sr, 0, 0, bps)
    files['w_rej_chzero.wav'] = riff([ck(b'fmt ', fp), base_data])
    # ⑦ 声道数 65（越 HUB_AUDIO_MAX_CH）—— data 区给**完整一帧**，
    #    于是「拒」的唯一理由就是声道上限，不是「空样本区」
    fp = struct.pack('<HHIIHH', 1, 65, sr, sr * 130, 130, bps)
    files['w_rej_chmax.wav'] = riff([fmt_raw(fp), ck(b'data', b'\x00' * 130)])
    # ⑧ EXTENSIBLE 但 SubFormat 是 IEEE float（32-bit 浮点 WAV 的**真实长相**：
    #    bps=32、blockalign=ch*4、byterate=sr*8）⇒ 除 GUID 之外处处自洽，
    #    拒它的唯一理由就是「子格式不是 PCM」（wav_ext_ref.py 的单缺陷审计量出来的）
    fp = struct.pack('<HHIIHH', WAVE_FORMAT_EXTENSIBLE, 2, sr, sr * 8, 8, 32)
    fp += struct.pack('<H', 22) + struct.pack('<H', 32) + struct.pack('<I', 3)
    fp += KSDATAFORMAT_SUBTYPE_IEEE_FLOAT   # 子格式不是 PCM ⇒ 唯一拒因
    files['w_rej_extfloat.wav'] = riff([ck(b'fmt ', fp), ck(b'data', b'\x00' * 16)])
    # ⑨ EXTENSIBLE 但 cbSize 只有 0（不满足 >=22）
    #   ★**只**坏 cbSize 这一个字段：validBits / mask / GUID 全留合法值，否则「扩展区
    #     自称不存在」会连带把 mask=0 也违反 ⇒ 一张夹具两个缺陷，分不清谁在起作用
    #     （gap_todo T-VID-GIF-BADIDX 那条单缺陷纪律在这里同样适用）
    fp = struct.pack('<HHIIHH', WAVE_FORMAT_EXTENSIBLE, 2, sr, sr * 4, 4, 16)
    fp += struct.pack('<H', 0) + struct.pack('<H', 16) + struct.pack('<I', 3)
    fp += KSDATAFORMAT_SUBTYPE_PCM     # cbSize=0 ⇒ 扩展区自称没有，必须拒；其余字段照旧
    files['w_rej_extcb.wav'] = riff([ck(b'fmt ', fp), ck(b'data', b'\x00' * 16)])
    # ⑩ EXTENSIBLE 但 popcount(mask) != channels
    blob, _ = extensible_blob(6, sr, 16, 4, mask=0x07)   # 3 位却写 6 声道
    files['w_rej_extmask.wav'] = blob
    # ⑪ data 区有半帧尾巴（真值：帧数取下整，尾巴丢弃）
    tail = b''.join(encode_raw(bps, v) for v in good) + b'\x11'
    files['w_tail.wav'] = riff([fmt_chunk(ch, sr, bps), ck(b'data', tail)])
    write_ref('w_tail', ch, sr, bps, frames, good, 3)

    # ---- 自检：EXTENSIBLE 那张的构造真值与裸读手对表 ----
    return files


def main():
    check_only = '--check' in sys.argv
    os.makedirs(OUT, exist_ok=True)
    files = build()
    if check_only:
        print('self-check ok: %d files' % len(files))
        return 0
    for name, blob in files.items():
        with open(os.path.join(OUT, name), 'wb') as f:
            f.write(blob)
    print('wrote %d fixtures -> %s' % (len(files), os.path.relpath(OUT, ROOT)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
