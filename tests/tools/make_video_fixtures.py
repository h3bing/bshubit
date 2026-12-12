#!/usr/bin/env python3
# ================================================================
# @title: 视频夹具生成器 —— 动画 GIF / APNG 多帧夹具 + VREF 逐帧金标
# @layer: tests/tools
# @category: tool
# @description: 产出 `tests/data/video/` 下的**多帧**夹具与同名 `.ref` 金标，供门禁
#   `tests/cases/anim_gif.bs`、`tests/cases/apng.bs` 使用。四条分层纪律，缺一不可：
#
#   ① **像素真值由构造给出，不由裁判给出。** 每夹具的像素是一张公式表（见 `idx_small`
#      / `idx_big` / `rgb_bytes`），生成器先把「期望 RGBA」算出来，再看 Pillow 读回的是否
#      **逐格相等**；相等才入库。于是金标的产地是「**构造 + 一个独立实现的确认**」，
#      不是「拿 Pillow 的输出当答案」，更不是「BS 编 → BS 解 → 对原图」那种自洽（§209）。
#   ② **元数据有三个产地。** 循环次数/逐帧延时/帧尺寸与偏移各自从**构造参数**、
#      从**本文件的裸 struct 解析**（`gif_parse`/`png_parse`，独立于 Pillow 也独立于本仓
#      解码器，且逐 chunk 验 CRC）、以及从 **Pillow 的 `info`** 对表，一致才写 `.ref`。
#      Pillow 只给毫秒，精度低于金标的 µs，所以对延时它是**容差裁判**（±1ms），
#      精确那一条腿永远落在「裸字段 + 规范公式」上。
#   ③ **合成规则不追裁判。** 子矩形帧 + disposal 在 Pillow 里读回的是「块外填索引 0」，
#      既不是规范的快照栈也不是「保留上一帧」（2026-10-27 实测：6×4 画布、f0 全画幅索引 1、
#      f1 子矩形 (2,1)+2×2 索引 2 ⇒ f0 声明 disposal=0 时 f1 块外 20 格全是索引 0 的色，
#      f0 声明 disposal=3 时块外又变成 f0 的色）。**接受集因此只收「每帧覆盖整幅画布」**：
#      此时 decoded == stored 逐字节相等，与 disposal/背景色无关，裁判的每一格都落在
#      它能证明的地方。子矩形帧 ⇒ **明拒**（回空指针），不拼错图。
#      接受集里那张 `vg_4f_disp_4x4`（disposal 0/1/2/3 各一帧）就是这条推论的**实证**。
#      ★全画幅只保证**不透明像素**的 decoded == stored：GIF 的透明格在 disposal=0 时由
#      **上一帧的画布**决定，而本层交回「本格索引的颜色 + alpha=0」，两者都是合法读法但不
#      相同（T-VID-GIF-TRANSCOMP）。含透明的接受集因此只对**存储侧逐格读数**负责。
#   ④ **至少一张夹具由第三方写手产出**（`vp_2f_5x4_pil`：Pillow 的 PNG 写手），
#      否则「读得懂」这件事只在我自家写手的形状上验过。
#
#   `.ref` 格式（小端）：`"VREF"` + u32 w,h,n,ch,loop_count + 每帧
#   `u32 delay_us + w*h*4 的 RGBA`（ch<4 时 alpha 恒 255；门禁另按 ch 字段断言通道数）。
#   loop_count 用 **IR 语义**（0=无限播、N=共播 N 次、0xFFFFFFFF=格式没说）：
#   GIF 的 NETSCAPE 原值 V 是「**额外**重复次数」（0=无限、V>0 共播 V+1 次），
#   APNG 的 `num_plays` 原值就是总次数。换算只在解码器里发生一次，本文件按同一条规则
#   写金标，并把**原值**打在对表表里以便核对。
#
#   ★自检不过 ⇒ **一个字节都不写**（连夹具都不落盘）—— 半套夹具比没有夹具更坏：
#     门禁会吃旧夹具当真值。
#   拒档只写 `.gif`/`.png`，**不写 `.ref`**：它们只证明「读不懂的时候回 0」。
# @related: L4-domain/media/hub_video.bs, L4-domain/codec/video/anim_gif.bs,
#   L4-domain/codec/video/apng.bs, tests/tools/make_gif_fixtures.py, tests/cases/gif.bs
# @ai_keywords: 视频, 动画 GIF, APNG, 多帧, 夹具, 金标, Pillow, 裁判, fcTL, acTL, NETSCAPE
# @usage: python3 tests/tools/make_video_fixtures.py
# @complexity: high
# ================================================================
import os
import struct
import sys
import tempfile
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_gif_fixtures import (lzw, table_bits, pal_bytes,          # noqa: E402
                               storage_indices, subblocks)

D = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                  '..', 'data', 'video'))
LOOP_UNDECLARED = 0xFFFFFFFF
FIX = []       # 接受集：{'name','kind','data','exp','raw'}
REJ = []       # 拒档：  {'name','kind','data','why'}
ROWS = []      # 对表表：(fixture, field, 构造/裸解析, Pillow, 判据)


def note(fx, field, mine, judge, how):
    ROWS.append((fx, field, mine, judge, how))


# ================================================================
# 一、公式与调色板
# ================================================================
def pal16():
    """16 色：R=16*(i/4)、G=16*(i%4)、B=255-16*(i/4) —— 索引能从像素反推"""
    return [(16 * (i // 4), 16 * (i % 4), 255 - 16 * (i // 4)) for i in range(16)]


def pal4():
    return [(10, 20, 30), (40, 50, 60), (70, 80, 90), (100, 110, 120)]


def pal256():
    return [(i, (i * 7) % 256, 255 - i) for i in range(256)]


def idx_small(w, h, f, mod):
    return [(x + y * 3 + f * 5) % mod for y in range(h) for x in range(w)]


def idx_alt(w, h, f, mod):
    return [(x + y * 2 + f) % mod for y in range(h) for x in range(w)]


def idx_one(w, h, f, mod):
    return [f % mod]


def idx_big(w, h, f, mod):
    return [(x * 37 + y * 53 + f * 11) % mod for y in range(h) for x in range(w)]


def rgb_bytes(w, h, f, mode='rgb'):
    out = bytearray()
    for y in range(h):
        for x in range(w):
            r = (x * 7 + f * 13) % 256
            g = (y * 11 + f * 5) % 256
            b = (x + y + f * 3) % 256
            if mode == 'gray':
                out.append((x * 5 + y * 3 + f * 11) % 256)
            elif mode == 'rgba':
                out += bytes([r, g, b, 255 if (x + y + f) % 3 else 0])
            else:
                out += bytes([r, g, b])
    return bytes(out)


def rgba_of(buf, w, h, ch):
    out = []
    for i in range(w * h):
        if ch == 1:
            out.append((buf[i], buf[i], buf[i], 255))
        elif ch == 3:
            out.append((buf[i * 3], buf[i * 3 + 1], buf[i * 3 + 2], 255))
        else:
            out.append((buf[i * 4], buf[i * 4 + 1], buf[i * 4 + 2], buf[i * 4 + 3]))
    return out


def rgb16_bytes(w, h, f, mode):
    """位深 16 的样本串：每样本 2 字节**大端**。hi 来自与 8-bit 同款公式，lo = hi + delta
    （delta 由 (x, y, f) 决定 ∈ {-1, 0, 1}），使低字节也进了构造表 —— Pillow 只读高字节，
    低字节那一栏只能靠构造表钉死（bug.md §276：两个端都不能靠「读法自己」）。"""
    ch = {'gray': 1, 'rgb': 3, 'rgba': 4}[mode]
    out = bytearray()
    for y in range(h):
        for x in range(w):
            if mode == 'gray':
                hi = (x * 5 + y * 3 + f * 11) % 256
                vals = [hi]
            elif mode == 'rgb':
                hi = [(x * 7 + f * 13) % 256, (y * 11 + f * 5) % 256, (x + y + f * 3) % 256]
                vals = hi
            else:
                hi = [(x * 7 + f * 13) % 256, (y * 11 + f * 5) % 256, (x + y + f * 3) % 256,
                      255 if (x + y + f) % 3 else 0]
                vals = hi
            for v in vals:
                delta = ((x * 3 + y * 5 + f * 7) % 3) - 1
                lo = max(0, v + delta)
                out += bytes([v, lo & 255])
    return bytes(out)


def rgba16_of(buf, w, h, ch):
    """样本串（每样本 2 字节大端）→ RGBA 元组（样本值本身，16-bit）。"""
    out = []
    for i in range(w * h):
        px = []
        for c in range(ch):
            px.append((buf[2 * (i * ch + c)] << 8) | buf[2 * (i * ch + c) + 1])
        if ch == 1:
            out.append((px[0], px[0], px[0], 255))
        elif ch == 3:
            out.append((px[0], px[1], px[2], 255))
        else:
            out.append((px[0], px[1], px[2], px[3]))
    return out


def us_round(dn, dd):
    """APNG 规范：delay_den=0 按 100 处理；µs = round(dn*1e6/dd)（四舍五入）"""
    if dd == 0:
        dd = 100
    return (dn * 1000000 + dd // 2) // dd


# ================================================================
# 二、GIF 写手（多帧、全字段可控）
# ================================================================
def gif_frame(x, y, w, h, idxs, delay, disposal=0, trans=None, pal=None, interlace=False):
    """返回 (GCE+描述符+局部表, 该帧 mcs 或 None=随全局表, LZW 存储序索引)"""
    out = bytearray()
    gcp = 0x08 | ((disposal & 7) << 2)                 # 用户输入标志 + disposal
    ti = 0
    if trans is not None:
        gcp |= 0x01
        ti = trans
    out += bytes([0x21, 0xF9, 4, gcp, delay & 0xFF, (delay >> 8) & 0xFF, ti, 0])
    mcs = None
    packed = (0x40 if interlace else 0)
    if pal is not None:
        mcs = table_bits(len(pal))
        # 局部表的大小字段（2^(n+1) 项）必须一起写：只写 flag 的话，读的人按 2 项
        # 跳表，然后把表余下的字节当 LZW 子块走 —— 一路跑到缓冲外面
        packed |= 0x80 | ((mcs - 1) & 7)
    out += bytes([0x2C]) + struct.pack('<HHHH', x, y, w, h) + bytes([packed])
    if pal is not None:
        out += pal_bytes(pal, 1 << mcs)
    return out, mcs, storage_indices(idxs, w, h, interlace)


def gif_build(w, h, frames, gpal=None, loop=None, gbits_override=None,
              mcs_override=None):
    """frames = [(x,y,w,h,idxs,delay_cs,disposal,trans,pal,interlace)]

    `gbits_override` 只改**表大小字段**；`mcs_override` 只改帧的**LZW 最小码长**。
    两者分开是为了造一张「表 2 项、码长 2」的合法 GIF（GIF 规范允许码长大于表长的
    最小位宽，最小码长下界是 2）：这样「索引 2 越出 2 项调色板」才是唯一缺陷，
    不会再被 mcs=1 那条守卫替它挡下来（bug.md §259 记名的 T-VID-GIF-BADIDX）。"""
    out = bytearray(b'GIF89a')
    gbits = table_bits(len(gpal)) if gpal else 1
    if gbits_override is not None:
        gbits = gbits_override
    out += struct.pack('<HH', w, h) + bytes([((1 if gpal else 0) << 7) | (gbits - 1), 0, 0])
    if gpal:
        out += pal_bytes(gpal, 1 << gbits)
    if loop is not None:
        out += bytes([0x21, 0xFF, 11]) + b'NETSCAPE2.0'
        out += bytes([3, 1, loop & 0xFF, (loop >> 8) & 0xFF, 0])
    exp = []
    for (fx, fy, fw, fh, idxs, delay, disposal, trans, pal, ilv) in frames:
        chunk, mcs, stored = gif_frame(fx, fy, fw, fh, idxs, delay, disposal, trans, pal, ilv)
        use_mcs = gbits if mcs is None else mcs
        if mcs_override is not None and mcs is None:
            use_mcs = mcs_override
        out += chunk + bytes([use_mcs]) + subblocks(lzw(stored, use_mcs))
        exp.append({'tbl': pal if pal is not None else gpal, 'trans': trans, 'idx': idxs,
                    'x': fx, 'y': fy, 'w': fw, 'h': fh, 'delay': delay, 'disp': disposal,
                    'ilv': ilv, 'mcs': use_mcs})
    out += bytes([0x3B])
    return bytes(out), exp


def gif_expect(w, h, exp, loop):
    """构造侧真值：逐帧 RGBA + µs + IR 语义的 loop_count"""
    frames = []
    has_trans = False
    for e in exp:
        tbl = e['tbl']
        px = []
        for j in range(h):
            for i in range(w):
                inside = (e['x'] <= i < e['x'] + e['w']) and (e['y'] <= j < e['y'] + e['h'])
                if not inside:
                    px.append((0, 0, 0, 0))        # 接受集全为全画幅，走不到这一支
                    continue
                v = e['idx'][(j - e['y']) * e['w'] + (i - e['x'])]
                r, g, b = tbl[v]
                a = 255
                if e['trans'] is not None and v == e['trans']:
                    a = 0
                    has_trans = True
                px.append((r, g, b, a))
        frames.append({'delay_us': e['delay'] * 10000, 'px': px})
    lp = LOOP_UNDECLARED if loop is None else (0 if loop == 0 else loop + 1)
    return {'w': w, 'h': h, 'ch': 4 if has_trans else 3, 'loop': lp, 'frames': frames}


def gif_fix(name, w, h, mk, gpal, loop_raw, delays, trans=None, pals=None, ilv=None,
            disp=None):
    n = len(delays)
    trans = trans or [None] * n
    pals = pals or [None] * n
    ilv = ilv or [False] * n
    disp = disp or [0] * n
    frames = []
    for i in range(n):
        pal = pals[i]
        mod = len(pal) if pal is not None else (len(gpal) if gpal else 0)
        frames.append((0, 0, w, h, mk(w, h, i, mod), delays[i], disp[i], trans[i], pal, ilv[i]))
    data, exp = gif_build(w, h, frames, gpal=gpal, loop=loop_raw)
    FIX.append({'name': name, 'kind': 'gif', 'data': data,
                'exp': gif_expect(w, h, exp, loop_raw),
                'raw': {'frames': exp, 'loop_raw': loop_raw}})


# ================================================================
# 三、夹具自带的第二个读者：裸 struct 解析（不经 Pillow、不经本仓解码器）
# ================================================================
def gif_parse(data):
    """(画布宽高, NETSCAPE 原值或 None, [每帧字段]) —— 只读字段，不碰像素"""
    cw, chh, p = struct.unpack('<HHB', data[6:11])
    gbits = 1 << ((p & 7) + 1)
    # 逻辑屏幕描述符是 7 字节（宽2+高2+打包1+背景索引1+宽高比1），签名 6 字节 ⇒ 表从 13 起
    pos = 13 + ((gbits * 3) if (p >> 7) else 0)
    loop_raw, frames, pend = None, [], None
    while pos < len(data):
        b = data[pos]
        if b == 0x3B:
            break
        if b == 0x21:
            label = data[pos + 1]
            if label == 0xF9:
                gcp = data[pos + 3]
                pend = {'delay': struct.unpack('<H', data[pos + 4:pos + 6])[0],
                        'disposal': (gcp >> 2) & 7,
                        'trans': data[pos + 6] if (gcp & 1) else None}
                pos += 3 + data[pos + 2] + 1
                continue
            if label == 0xFF:
                assert data[pos + 3:pos + 14] == b'NETSCAPE2.0', data[pos + 3:pos + 14]
                assert data[pos + 14] == 3 and data[pos + 15] == 1
                loop_raw = struct.unpack('<H', data[pos + 16:pos + 18])[0]
                pos += 19
                continue
            pos += 2
            while data[pos] != 0:
                pos += 1 + data[pos]
            pos += 1
            continue
        if b == 0x2C:
            x, y, fw, fh, ip = struct.unpack('<HHHHB', data[pos + 1:pos + 10])
            pos += 10
            f = {'x': x, 'y': y, 'w': fw, 'h': fh, 'interlace': (ip >> 6) & 1,
                 'lct': (ip >> 7) & 1, 'gce': pend}
            if f['lct']:
                pos += (1 << ((ip & 7) + 1)) * 3
            f['mcs'] = data[pos]
            pos += 1
            while data[pos] != 0:
                pos += 1 + data[pos]
            pos += 1
            frames.append(f)
            pend = None
            continue
        raise AssertionError('块类型 %#x @%d' % (b, pos))
    return cw, chh, loop_raw, frames


# ================================================================
# 四、APNG 写手与第二个读者
# ================================================================
def png_chunk(tag, body):
    return (struct.pack('>I', len(body)) + tag + body
            + struct.pack('>I', zlib.crc32(tag + body) & 0xFFFFFFFF))


def apng_build(w, h, frames, colortype=2, bitdepth=8, num_plays=0, interlace=0,
               bad_seq=False, bad_count=False, no_actl=False, fclvl=6, den_zero=None,
               bad_fctl_seq=False, plte=None, trns=None):
    """frames = [(像素字节, delay_num, delay_den, dispose, blend, x, y, fw, fh)]
    首帧 fcTL+IDAT、后续 fcTL+fdAT —— 规范里「基图即第一帧」的唯一形态。

    `bad_seq` 让 **fdAT** 跳号；`bad_fctl_seq` 让**第二帧的 fcTL 自己**跳号
    （fdAT 仍然连续）—— 后者单独存在，才能证明 fcTL 的序号判据自己承重，
    而不是被 fdAT 那条腿代劳（bug.md §259 记名的 T-VID-APNG-GAPS）。"""
    chh = {0: 1, 2: 3, 6: 4, 3: 1, 4: 2}[colortype]
    out = bytearray(b'\x89PNG\r\n\x1a\n')
    out += png_chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, bitdepth, colortype, 0, 0, interlace))
    seq = 0
    if not no_actl:
        out += png_chunk(b'acTL', struct.pack('>II', len(frames) + (1 if bad_count else 0),
                                               num_plays))
    if plte is not None:
        out += png_chunk(b'PLTE', b''.join(bytes(c) for c in plte))
    if trns is not None:
        out += png_chunk(b'tRNS', bytes(trns))

    def fctl_for(i):
        nonlocal seq
        if bad_fctl_seq and i == 1:
            seq += 1                                 # fcTL 自己跳号，fdAT 仍连续
        _, dn, dd, disp, blend, x, y, fw, fh = frames[i]
        d = 0 if (den_zero is not None and i == den_zero) else dd
        body = (struct.pack('>IIIII', seq, fw, fh, x, y) + struct.pack('>HH', dn, d)
                + bytes([disp, blend]))
        seq += 1
        if bad_seq and i == 1:
            seq += 1                                 # 故意跳号：序号不连续
        return png_chunk(b'fcTL', body)

    comp = []
    for (data, _, _, _, _, _, _, fw, fh) in frames:
        row = fw * chh * (bitdepth // 8)
        raw = bytearray()
        for j in range(fh):
            raw += bytes([0]) + data[j * row:(j + 1) * row]
        co = zlib.compressobj(fclvl)
        comp.append(co.compress(bytes(raw)) + co.flush())
    out += fctl_for(0)
    out += png_chunk(b'IDAT', comp[0])
    for i in range(1, len(frames)):
        out += fctl_for(i)
        out += png_chunk(b'fdAT', struct.pack('>I', seq) + comp[i])
        seq += 1
    out += png_chunk(b'IEND', b'')
    return bytes(out)


def png_parse(data):
    """(IHDR, acTL 或 None, [fcTL 字段], [块序]) —— 每个 chunk 的 CRC 都验"""
    pos, ihdr, actl, fctls, order = 8, None, None, [], []
    while pos + 12 <= len(data):
        ln, tag = struct.unpack('>I4s', data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + ln]
        assert struct.unpack('>I', data[pos + 8 + ln:pos + 12 + ln])[0] == \
            zlib.crc32(tag + body) & 0xFFFFFFFF, ('crc', tag)
        order.append(tag.decode('ascii', 'replace'))
        if tag == b'IHDR':
            ihdr = dict(zip(('w', 'h', 'bitdepth', 'colortype', 'compression', 'filter',
                             'interlace'), struct.unpack('>IIBBBBB', body)))
        if tag == b'acTL':
            actl = {'num_frames': struct.unpack('>I', body[:4])[0],
                    'num_plays': struct.unpack('>I', body[4:8])[0]}
        if tag == b'fcTL':
            assert ln == 26, ('fcTL 长度', ln)
            v = struct.unpack('>IIIIIHH', body[:24])
            fctls.append(dict(zip(('seq', 'w', 'h', 'x', 'y', 'dn', 'dd'), v),
                              dispose=body[24], blend=body[25]))
        pos += 12 + ln
    return ihdr, actl, fctls, order


def pal_rgba(idx, w, h, pal, trns):
    """与 rgba_of 同形：每像素一个 (r,g,b,a) 元组。"""
    out = []
    for v in idx:
        r, g, b = pal[v]
        a = trns[v] if (trns is not None and v < len(trns)) else 255
        out.append((r, g, b, a))
    return out


def apng_fix(name, w, h, specs, mode='rgb', num_plays=0, bitdepth=8, pal=None, trns=None, **kw):
    if mode == 'pal':
        ch = 1                                  # 原始行宽 = 索引 1B
        ct = 3
        ir_ch = 4                               # IR 面按 RGBA 出
        bufs = [bytes(idx_small(w, h, i, len(pal))) for i in range(len(specs))]
    else:
        ch = {'gray': 1, 'rgb': 3, 'rgba': 4}[mode]
        ct = {'gray': 0, 'rgb': 2, 'rgba': 6}[mode]
        ir_ch = ch
    if mode == 'pal':
        pass
    elif bitdepth == 16:
        # 位深 16：样本是 2 字节**大端**；值 = hi*256 + lo，lo 由 (x,y,f) 钉死，
        # 使「高字节」与「低字节」都被构造表与 Pillow（只给高字节）共同钉住。
        bufs = [rgb16_bytes(w, h, i, mode) for i in range(len(specs))]
    else:
        bufs = [rgb_bytes(w, h, i, mode) for i in range(len(specs))]
    frames = [(bufs[i], s[0], s[1], s[2], s[3], 0, 0, w, h) for i, s in enumerate(specs)]
    FIX.append({'name': name, 'kind': 'png', 'bitdepth': bitdepth,
                'data': apng_build(w, h, frames, colortype=ct, num_plays=num_plays,
                                   bitdepth=bitdepth, plte=pal, trns=trns, **kw),
                'exp': {'w': w, 'h': h, 'ch': ir_ch, 'loop': num_plays, 'bitdepth': bitdepth,
                        'frames': [{'delay_us': us_round(s[0], s[1]),
                                    'px': (pal_rgba(bufs[i], w, h, pal, trns) if mode == 'pal'
                                           else (rgba16_of(bufs[i], w, h, ch) if bitdepth == 16
                                                 else rgba_of(bufs[i], w, h, ch)))}
                                   for i, s in enumerate(specs)]},
                'raw': {'specs': specs, 'num_plays': num_plays}})


# ================================================================
# 五、接受集
# ================================================================
gif_fix('vg_2f_4x3', 4, 3, idx_small, pal16(), 0, [10, 25])
gif_fix('vg_3f_2x2_loop2', 2, 2, idx_small, pal16(), 2, [1, 100, 3])
gif_fix('vg_2f_4x2_trans', 4, 2, idx_alt, pal4(), None, [15, 40], trans=[0, 0])
gif_fix('vg_2f_lct_3x2', 3, 2, idx_small, None, 1, [5, 60],
        pals=[pal4(), [(5, 6, 7), (8, 9, 10), (14, 15, 16)]])
gif_fix('vg_2f_ilv_8x8', 8, 8, idx_small, pal16(), 0, [20, 30], ilv=[True, True])
gif_fix('vg_4f_disp_4x4', 4, 4, idx_small, pal16(), 0, [7, 7, 7, 7], disp=[0, 1, 2, 3])
gif_fix('vg_1f_2x2', 2, 2, idx_small, pal4(), None, [50])
gif_fix('vg_5f_1x1', 1, 1, idx_one, pal16(), 0, [0, 1, 2, 3, 4])
gif_fix('vg_4f_64x64', 64, 64, idx_big, pal256(), 0, [4, 8, 16, 32])

apng_fix('vp_2f_4x3', 4, 3, [(1, 100, 0, 0), (3, 70, 1, 0)])                 # 10000 / 42857 µs
apng_fix('vp_3f_2x2_plays2', 2, 2, [(1, 1000, 0, 0), (1, 100, 1, 0), (2, 100, 0, 0)],
         mode='rgba', num_plays=2)
apng_fix('vp_1f_2x2', 2, 2, [(1, 10, 0, 0)])
apng_fix('vp_3f_8x8_rgba', 8, 8, [(1, 30, 0, 0), (1, 30, 1, 0), (1, 30, 0, 0)], mode='rgba')
apng_fix('vp_2f_4x3_pal', 4, 3, [(1, 100, 0, 0), (3, 70, 1, 0)], mode='pal', pal=pal4(), trns=bytes([0, 85, 170, 255]))
apng_fix('vp_2f_3x2_gray', 3, 2, [(1, 50, 0, 0), (1, 50, 1, 0)], mode='gray')
# delay_den=0 ⇒ 规范按 100 处理，金标存的就是 10000 µs
apng_fix('vp_2f_2x2_denden0', 2, 2, [(1, 100, 0, 0), (1, 0, 0, 0)], den_zero=1)
# 2/3 s = 666666.67 µs ⇒ 四舍五入 666667、截断 666666。小数部分 **> 0.5**，
# 于是「舍入方向」这一格第一次有夹具能分辨（旧夹具的余数全在向下那一半）。
apng_fix('vp_2f_2x2_round', 2, 2, [(1, 100, 0, 0), (2, 3, 0, 0)])
# ★位深 16 接受集（bug.md §276）：灰 / 彩档。样本是 2 字节大端，构造表钉死低字节，
# Pillow（只给高字节）钉死高字节 —— 两端一起，16-bit 的「真值」才有了裁判。
apng_fix('vp_2f_2x2_gray16', 2, 2, [(1, 100, 0, 0), (2, 100, 1, 0)], mode='gray', bitdepth=16)
apng_fix('vp_2f_4x3_rgb16', 4, 3, [(1, 100, 0, 0), (3, 70, 1, 0)], mode='rgb', bitdepth=16)
# ★RGBA 16-bit：四通道 × 2 字节 ⇒ bpp=8，是行宽/行距那一族里**最宽**的一档
#   （`y * (cw * bpp)` 一旦写成 `y * (cw * ch)` 只在这一档会歪，因为 ch=4 而 bpp=8）。
#   也是 §284 那两处堆越界的同族证人：灰/彩两档当年都过，缺的就是这一档。
apng_fix('vp_2f_2x2_rgba16', 2, 2, [(1, 100, 0, 0), (2, 100, 1, 0)], mode='rgba', bitdepth=16)


# ================================================================
# 六、拒档（只证明「读不懂的时候回 0」，不写 `.ref`）
# ================================================================
def gif_rej(name, why, data):
    REJ.append({'name': name, 'kind': 'gif', 'data': data, 'why': why})


def png_rej(name, why, data):
    REJ.append({'name': name, 'kind': 'png', 'data': data, 'why': why})


def build_rejects():
    w, h = 6, 4
    gif_rej('vg_rej_subrect', '第二帧是子矩形：合成规则没有可信裁判 ⇒ 明拒',
            gif_build(w, h, [(0, 0, w, h, [1] * 24, 10, 0, None, None, False),
                             (1, 1, 2, 2, [2, 2, 2, 2], 20, 0, None, None, False)],
                      gpal=pal4(), loop=0)[0])
    gif_rej('vg_rej_noframes', '只有表头与全局表、一个图像块也没有',
            bytes(bytearray(b'GIF89a' + struct.pack('<HH', 2, 2) + bytes([0x81, 0, 0])
                            + pal_bytes(pal4(), 2) + bytes([0x3B]))))
    d2 = gif_build(w, h, [(0, 0, w, h, [1] * 24, 10, 0, None, None, False),
                          (0, 0, w, h, [2] * 24, 20, 0, None, None, False)],
                   gpal=pal4(), loop=0)[0]
    gif_rej('vg_rej_trunc', '第二帧的 LZW 流被截掉尾', d2[:len(d2) - 8])
    fhdr, _, fst = gif_frame(0, 0, 0xFFFF, 0xFFFF, [0, 0], 10, 0, None, None, False)
    big = bytearray(b'GIF89a' + struct.pack('<HH', 0xFFFF, 0xFFFF) + bytes([0x81, 0, 0]))
    big += pal_bytes(pal4(), 2) + bytes([0x21, 0xF9, 4, 0x08, 10, 0, 0, 0])
    big += fhdr + bytes([2]) + subblocks(lzw(fst, 2)) + bytes([0x3B])
    gif_rej('vg_rej_bigdim', '画布 65535×65535：字段合法、字节数装不下 ⇒ 分配前叫停', bytes(big))
    # 只改索引：调色板 2 项、最小码长 2（合法下界），索引 2/3 越出表。
    # 旧版同时把 mcs 写成 1，于是「索引越界」这条守卫从未被单独验过。
    d3 = gif_build(2, 2, [(0, 0, 2, 2, [0, 1, 2, 3], 10, 0, None, None, False)],
                   gpal=[(1, 2, 3), (4, 5, 6)], mcs_override=2, loop=0)[0]
    gif_rej('vg_rej_badidx', '索引 2/3 越出 2 项的调色板（mcs=2 合法）', d3)
    # 1×1、索引只有 0：mcs=1 的码流本身是自洽的（没有字典增长），
    # 于是「mcs 不在 2..8」这条守卫是唯一拦截者。用 2×2 的 [0,1,0,1] 不行 ——
    # mcs=1 时字典会新增码 4，而 2 位装不下，码流自己就坏了（那是另一条判据）。
    d4 = gif_build(1, 1, [(0, 0, 1, 1, [0], 10, 0, None, None, False)],
                   gpal=pal4(), mcs_override=1, loop=0)[0]
    gif_rej('vg_rej_badmcs', '最小码长 1（不在 2..8），码流本身按 mcs=1 编', d4)
    d5 = gif_build(2, 2, [(0, 0, 2, 2, [0, 1, 0, 1], 10, 0, None, None, False)],
                   gpal=pal4(), loop=0)[0]
    gif_rej('vg_rej_empty', '空文件', b'')
    # 只改版本：其余字节是一份合法的 mcs=2 流，版本守卫是唯一拦截者。
    gif_rej('vg_rej_magic', '魔数 GIF85a（版本不在册）', b'GIF85a' + d5[6:])

    wp, hp = 4, 3
    buf = rgb_bytes(wp, hp, 0)
    one = [(buf, 1, 100, 0, 0, 0, 0, wp, hp)]
    two = one + [(buf, 1, 100, 0, 0, 0, 0, wp, hp)]
    png_rej('vp_rej_subrect', 'fcTL 偏移 (1,1) 且尺寸 2×2：非全画幅 ⇒ 明拒',
            apng_build(wp, hp, one + [(rgb_bytes(2, 2, 1), 1, 100, 0, 0, 1, 1, 2, 2)]))
    png_rej('vp_rej_blend1', 'blend_op=1：裁判的混合把 alpha 也当通道插值，与规范预乘 over 不同',
            apng_build(wp, hp, one + [(buf, 1, 100, 0, 1, 0, 0, wp, hp)]))
    png_rej('vp_rej_disp2', 'dispose_op=2：要快照栈，且第三方写手产不出这种帧 ⇒ 无从对表',
            apng_build(wp, hp, one + [(buf, 1, 100, 2, 0, 0, 0, wp, hp)]))
    png_rej('vp_rej_16bit_pal', '位深 16 与调色板色型 3：位深上限就是 8（bug.md §276）',
            apng_build(wp, hp, one, colortype=3, bitdepth=16))
    png_rej('vp_rej_ilv', '交织基图（Adam7）', apng_build(wp, hp, one, interlace=1))
    png_rej('vp_rej_noactl', '没有 acTL：这不是动画，本层不冒充单帧图像解码器',
            apng_build(wp, hp, one, no_actl=True))
    png_rej('vp_rej_seq', 'fcTL/fdAT 序号跳号', apng_build(wp, hp, two, bad_seq=True))
    # 只让 **fcTL 自己**跳号（fdAT 连续）：旧 vp_rej_seq 的跳号落在 fdAT 上，
    # fcTL 那条守卫因此从未被单独验过。
    png_rej('vp_rej_fctlseq', '仅 fcTL 序号跳号（fdAT 连续）',
            apng_build(wp, hp, two, bad_fctl_seq=True))
    # 65535/1 s = 65535000000 µs > U32：元数据换算不出诚实读数 ⇒ 明拒，不钳位。
    png_rej('vp_rej_delayover', 'fcTL 时长 65535/1 s 越 U32 微秒',
            apng_build(wp, hp, [(buf, 65535, 1, 0, 0, 0, 0, wp, hp)]))
    png_rej('vp_rej_count', 'acTL 声明 3 帧而流里只有 2 帧', apng_build(wp, hp, two, bad_count=True))
    png_rej('vp_rej_zerodim', 'fcTL 尺寸为 0', apng_build(wp, hp, [(b'', 1, 100, 0, 0, 0, 0, 0, 0)]))
    png_rej('vp_rej_magic', '魔数第 7 字节错', b'\x89PNG\r\n\x1b\n' + apng_build(wp, hp, one)[8:])


# ================================================================
# 七、Pillow（独立实现）
# ================================================================
def pil_read_bytes(data, suffix):
    from PIL import Image, ImageSequence
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tf:
        tf.write(data)
        p = tf.name
    try:
        im = Image.open(p)
        im.load()
        fr = []
        for f in ImageSequence.Iterator(im):
            if f.mode == 'I;16':
                # I;16 单样本一格：getdata 才是真值，convert 到 RGBA 在 Pillow 里不准
                fr.append({'px': [(v, v, v, 255) for v in f.getdata()],
                           'info': dict(f.info)})
            else:
                fr.append({'px': list(f.convert('RGBA').get_flattened_data()), 'info': dict(f.info)})
        return {'size': im.size, 'n': getattr(im, 'n_frames', 1), 'info': dict(im.info),
                'mode': im.mode, 'frames': fr}
    finally:
        os.unlink(p)


def pil_written_apng():
    """**第三方写手产的文件**：Pillow 的 PNG 写手。像素仍按同一张公式表对。"""
    from PIL import Image
    w, h, durs, plays = 5, 4, [100, 250], 1
    imgs = [Image.frombytes('RGB', (w, h), rgb_bytes(w, h, i)) for i in range(len(durs))]
    with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tf:
        p = tf.name
    try:
        imgs[0].save(p, save_all=True, append_images=imgs[1:], duration=durs, loop=plays,
                     disposal=[1, 1], blend=[0, 0])
        data = open(p, 'rb').read()
    finally:
        os.unlink(p)
    ihdr, actl, fctls, order = png_parse(data)
    assert ihdr['colortype'] == 2 and ihdr['bitdepth'] == 8 and ihdr['interlace'] == 0, (ihdr,)
    assert actl is not None and actl['num_frames'] == len(durs), (name_hint(), actl)
    for i, f in enumerate(fctls):
        assert (f['x'], f['y'], f['w'], f['h']) == (0, 0, w, h), ('Pillow 写了子矩形', i, f)
        assert f['blend'] == 0 and f['dispose'] in (0, 1), ('Pillow 写了本层拒档', i, f)
    FIX.append({'name': 'vp_2f_5x4_pil', 'kind': 'png', 'data': data,
                'exp': {'w': w, 'h': h, 'ch': 3, 'loop': actl['num_plays'],
                        'frames': [{'delay_us': us_round(f['dn'], f['dd']),
                                    'px': rgba_of(rgb_bytes(w, h, i), w, h, 3)}
                                   for i, f in enumerate(fctls)]},
                'raw': {'specs': [(f['dn'], f['dd'], f['dispose'], f['blend']) for f in fctls],
                        'num_plays': actl['num_plays'], 'pil_written': True}})


def name_hint():
    return 'vp_2f_5x4_pil'


# ================================================================
# 八、三方对表（不过 ⇒ 不落盘）
# ================================================================
def check_gif(f):
    name, exp, data = f['name'], f['exp'], f['data']
    w, h = exp['w'], exp['h']
    cw, chh, loop_raw, pfr = gif_parse(data)
    assert (cw, chh) == (w, h), (name, '裸解析画布', cw, chh)
    assert len(pfr) == len(exp['frames']), (name, '裸解析帧数', len(pfr))
    assert loop_raw == f['raw']['loop_raw'], (name, '裸解析 loop', loop_raw)
    for i, pf in enumerate(pfr):
        e = exp['frames'][i]
        assert (pf['x'], pf['y'], pf['w'], pf['h']) == (0, 0, w, h), \
            (name, i, '非全画幅却进了接受集', pf)
        assert pf['gce'] and pf['gce']['delay'] * 10000 == e['delay_us'], \
            (name, i, '裸解析延时', pf['gce'], e['delay_us'])
        assert pf['mcs'] >= 2, (name, i, 'mcs', pf['mcs'])
    res = pil_read_bytes(data, '.gif')
    assert res['size'] == (w, h), (name, 'Pillow 画布', res['size'])
    assert res['n'] == len(exp['frames']), (name, 'Pillow 帧数', res['n'])
    for i, pf in enumerate(res['frames']):
        assert pf['px'] == exp['frames'][i]['px'], (name, i, 'Pillow 像素与构造不符')
        ms = pf['info'].get('duration')
        want = exp['frames'][i]['delay_us'] // 1000
        assert ms == want, (name, i, 'Pillow 延时', ms, want)
        note(name, 'f%d.delay_ms' % i, want, ms, 'eq')
    pl = res['info'].get('loop')
    # 实测：没有 NETSCAPE 时 Pillow 的 `info` **根本没有 loop 这一项**（不是报 0），
    # 于是「格式没说」与「说了无限」在裁判这边也是两个值 —— 与 IR 的三态一致
    assert pl == loop_raw, (name, 'Pillow loop', pl, loop_raw)
    if loop_raw is None:
        note(name, 'loop', '未声明(无 NETSCAPE)', pl or '无此键', '三态一致')
    else:
        note(name, 'loop', 'IR %d' % exp['loop'], '原值 %d' % loop_raw, 'N+1 换算')


def check_png(f):
    name, exp, data = f['name'], f['exp'], f['data']
    w, h = exp['w'], exp['h']
    ihdr, actl, fctls, order = png_parse(data)
    assert (ihdr['w'], ihdr['h']) == (w, h), (name, '裸解析画布')
    # ch=4 有两个合法来源：RGBA(6) 与调色板(3，解码后展开成 RGBA)
    assert ihdr['colortype'] == {1: 0, 3: 2, 4: 6}[exp['ch']] or \
        (exp['ch'] == 4 and ihdr['colortype'] == 3), (name, 'colortype', ihdr)
    assert ihdr['bitdepth'] == exp.get('bitdepth', 8), (name, '接受集里的位深', ihdr)
    bd = exp.get('bitdepth', 8)
    if bd == 16:
        assert ihdr['interlace'] == 0, (name, '16-bit 接受集不该交织')
    else:
        assert ihdr['interlace'] == 0, (name, '接受集里不该交织')
    assert actl and actl['num_frames'] == len(fctls) == len(exp['frames']), \
        (name, 'acTL/fcTL 数不符', actl, len(fctls))
    assert actl['num_plays'] == exp['loop'], (name, 'num_plays', actl)
    # acTL 之后、首个 fcTL 之前允许 PLTE/tRNS（调色板动画）
    rest = [x for x in order[2:] if x not in ('PLTE', 'tRNS')]
    assert order[1] == 'acTL' and rest[0] == 'fcTL', (name, '块序', order)
    seq = 0
    for i, fc in enumerate(fctls):
        e = exp['frames'][i]
        assert (fc['x'], fc['y'], fc['w'], fc['h']) == (0, 0, w, h), \
            (name, i, '非全画幅却进了接受集', fc)
        assert fc['blend'] == 0 and fc['dispose'] in (0, 1), (name, i, '接受集外的档位', fc)
        assert us_round(fc['dn'], fc['dd']) == e['delay_us'], (name, i, 'µs 公式', fc)
        seq += 1
    res = pil_read_bytes(data, '.png')
    assert res['size'] == (w, h) and res['n'] == len(exp['frames']), (name, res['n'])
    for i, pf in enumerate(res['frames']):
        if exp.get('bitdepth', 8) == 16:
            # Pillow 只给 8-bit 高字节（灰度档是 I;16，单样本一格）；低字节由构造表钉死
            # （sample = hi*256 + lo），所以这里比较 hi，并把灰度的单样本展开成 RGBA。
            # ch=4 时 alpha 也是一个 16-bit 样本（Pillow 同样只给高字节）；ch=1/3 时
            # 表里的 alpha 是**造出来的 8-bit 常量 255**，不右移。
            ah = 256 if exp['ch'] == 4 else 1
            want = [(r >> 8, g >> 8, b >> 8, a // ah) for (r, g, b, a) in exp['frames'][i]['px']]
            got = pf['px']
            if res['mode'] == 'I;16':
                got = [(p[0] >> 8, p[0] >> 8, p[0] >> 8, p[3]) for p in got]
            assert got == want, (name, i, 'Pillow 像素与构造不符', got[:2], want[:2])
        else:
            assert pf['px'] == exp['frames'][i]['px'], (name, i, 'Pillow 像素与构造不符')
        ms = pf['info'].get('duration', pf['info'].get('delay'))
        want = exp['frames'][i]['delay_us']
        # Pillow 只给毫秒：它是**容差**裁判，精确那条腿在 us_round（裸字段 + 规范公式）
        assert ms is None or abs(ms * 1000 - want) <= 1000, (name, i, 'Pillow 延时', ms, want)
        note(name, 'f%d.delay_us' % i, want, ms, '±1ms' if ms is not None else '★无读数')
    note(name, 'loop', exp['loop'], res['info'].get('num_plays', res['info'].get('loop')), 'eq')


def check_all():
    for f in FIX:
        (check_gif if f['kind'] == 'gif' else check_png)(f)


def write_ref(name, exp, deep=0):
    magic = b'VREF16' if deep else b'VREF'
    b = bytearray(magic)
    b += struct.pack('<IIIII', exp['w'], exp['h'], len(exp['frames']), exp['ch'], exp['loop'])
    for fr in exp['frames']:
        b += struct.pack('<I', fr['delay_us'])
        for px in fr['px']:
            if deep:
                for c in range(exp['ch']):
                    b += struct.pack('<H', px[c])
            else:
                b += bytes(list(px[:4]))
    with open(os.path.join(D, name + '.ref'), 'wb') as fp:
        fp.write(bytes(b))
    return len(b)


def main():
    build_rejects()
    pil_written_apng()
    try:
        check_all()
    except AssertionError as e:
        print('!! 三方对表不过：%r' % (e,))
        print('   ⇒ 一个字节都没写。旧夹具与旧金标原样保留。')
        return 1
    os.makedirs(D, exist_ok=True)
    for f in FIX:
        ext = '.gif' if f['kind'] == 'gif' else '.png'
        with open(os.path.join(D, f['name'] + ext), 'wb') as fp:
            fp.write(f['data'])
        n = write_ref(f['name'], f['exp'], deep=1 if f.get('bitdepth', 8) == 16 else 0)
    for f in REJ:
        ext = '.gif' if f['kind'] == 'gif' else '.png'
        with open(os.path.join(D, f['name'] + ext), 'wb') as fp:
            fp.write(f['data'])
    print('%-22s %-18s %-14s %-14s %s' % ('夹具', '字段', '构造/裸解析', 'Pillow', '判据'))
    for (a, b, c, d, e) in ROWS:
        print('%-22s %-18s %-14s %-14s %s' % (a, b, c, d, e))
    print('接受集 %d（夹具 + .ref 各一份）、拒档 %d（只有文件）' % (len(FIX), len(REJ)))
    print('目录：%s' % D)
    return 0


if __name__ == '__main__':
    sys.exit(main())
