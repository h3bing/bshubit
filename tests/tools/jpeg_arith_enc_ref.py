#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
外部裁判 —— 用 libjpeg-turbo 的 `djpeg` 解回**本仓算术编码器**（SOF9 顺序
与 SOF10 渐进）落盘的流，生成门禁吃得的 `.ref` 金标。

链路（与 §234 无损编码器同族）：
    bin/bshost tests/probe/jpeg_arith_enc_dump.bs   # 本仓编码器 → arenc_*.jpg
    python3 tests/tools/jpeg_arith_enc_ref.py       # 真 IJG djpeg → arenc_*.ref
    bash tests/run.sh jpeg_arith_enc                # BS 解码 vs 金标

为什么必须外部裁判：算术编码器最容易犯的错是「BS 编 → BS 解」自洽
（状态机写错、zc/sc 未清零都能被同一套错误解码器抵消）。这里让
**libjpeg-turbo 自己的 `djpeg`** 解我们产的流，`.ref` 是它吐出的裸样本；
门禁再拿本仓解码器对这些入库字节逐样本比。

★`djpeg` 的 stderr 必须为空：任何 `Corrupt JPEG data` / `extraneous bytes`
都算失败。那不是像素噪声，是熵流与解码器状态分叉的硬信号。
★默认路径是本机为 §236 编的 libjpeg-turbo 3.2.0：
    JPEG_ARITH_DJPEG=/path/to/djpeg python3 tests/tools/jpeg_arith_enc_ref.py
"""
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, '..', 'data', 'jpeg')
DJPEG = os.environ.get('JPEG_ARITH_DJPEG', '/tmp/opencode/jt3/build/djpeg')

# (文件名, 宽, 高, 通道, 每样本字节数)
CASES = [
    ('arenc_c23_s0.jpg', 23, 19, 3, 1),
    ('arenc_c23_s1.jpg', 23, 19, 3, 1),
    ('arenc_c23_s2.jpg', 23, 19, 3, 1),
    ('arenc_c23_s3.jpg', 23, 19, 3, 1),
    ('arenc_c23_s4.jpg', 23, 19, 3, 1),
    ('arenc_r16_s1.jpg', 16, 12, 3, 1),
    ('arenc_r16_s1b.jpg', 16, 12, 3, 1),
    ('arenc_r16_s3.jpg', 16, 12, 3, 1),
    ('arenc_g16.jpg', 16, 12, 1, 1),
    ('arenc_g31.jpg', 31, 17, 1, 1),
    ('arenc_checker.jpg', 16, 16, 1, 1),
    ('arenc_mix.jpg', 16, 16, 1, 1),
    # 12-bit 顺序算术（SOF9 precision=12）：djpeg 吐 16-bit PGM/PPM。
    ('arenc_g12_grad.jpg', 16, 12, 1, 2),
    ('arenc_g12_check.jpg', 16, 12, 1, 2),
    ('arenc_c12_s0.jpg', 16, 12, 3, 2),
    ('arenc_c12_s1.jpg', 16, 12, 3, 2),
    ('arenc_c12_s2.jpg', 16, 12, 3, 2),
    ('arenc_c12_s3.jpg', 16, 12, 3, 2),
    ('arenc_c12_s4.jpg', 16, 12, 3, 2),
    # 带 DRI 的顺序算术（§238）：外部 djpeg 要能**带着 RSTn**解开。
    ('arenc_rst_g.jpg', 31, 17, 1, 1),
    ('arenc_rst_c.jpg', 23, 19, 3, 1),
    ('arenc_rst_g12.jpg', 16, 12, 1, 2),
    # 渐进算术（SOF10，§239）：外部 djpeg 要能解**多道扫描**的算术流。
    ('aprog_g.jpg', 16, 12, 1, 1),
    ('aprog_g12.jpg', 16, 12, 1, 2),
    ('aprog_c420.jpg', 16, 12, 3, 1),
    ('aprog_c422.jpg', 16, 12, 3, 1),
    ('aprog_c444.jpg', 16, 12, 3, 1),
    ('aprog_c23.jpg', 23, 19, 3, 1),
    # 渐进算术 **Al=1 + 精化**（§240）：4 道（灰度）/ 8 道（彩色）扫描。
    ('apal_g.jpg', 16, 12, 1, 1),
    ('apal_g12.jpg', 16, 12, 1, 2),
    ('apal_c420.jpg', 16, 12, 3, 1),
    ('apal_c23.jpg', 23, 19, 3, 1),
    # 带 DRI 的渐进算术（§241）：多道扫描 + 每道扫描各自的重启标记。
    ('aprog_rst_g.jpg', 31, 17, 1, 1),
    ('aprog_rst_c.jpg', 23, 19, 3, 1),
    ('aprog_rst_p1.jpg', 16, 12, 1, 1),
]


def read_pnm(path):
    d = open(path, 'rb').read()
    i = 0
    tok = []
    while len(tok) < 4:
        while d[i] in b' \t\r\n':
            i += 1
        j = i
        while d[j] not in b' \t\r\n':
            j += 1
        tok.append(d[i:j])
        i = j
    i += 1
    magic, w, h, mx = tok
    w, h, mx = int(w), int(h), int(mx)
    ch = 3 if magic == b'P6' else 1
    if mx < 256:
        vals = list(d[i:i + w * h * ch])
        bps = 1
    else:
        vals = [struct.unpack('>H', d[i + 2 * k:i + 2 * k + 2])[0]
                for k in range(w * h * ch)]
        bps = 2
    return w, h, ch, bps, mx, vals


def main():
    if not os.path.exists(DJPEG):
        print('缺 djpeg: %s（设 JPEG_ARITH_DJPEG）' % DJPEG)
        return 2
    bad = 0
    for case in CASES:
        name, w, h, ch = case[:4]
        bps = case[4] if len(case) > 4 else 1
        jpg = os.path.join(D, name)
        if not os.path.exists(jpg):
            print('%-20s 缺文件 —— 先跑 tests/probe/jpeg_arith_enc_dump.bs' % name)
            bad += 1
            continue
        with tempfile.NamedTemporaryFile(suffix='.ppm', delete=False) as t:
            out = t.name
        try:
            r = subprocess.run([DJPEG, '-outfile', out, jpg],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            err = r.stderr.decode('utf-8', 'replace').strip()
            if r.returncode != 0:
                print('%-20s djpeg 拒（rc=%d）：%s' % (name, r.returncode, err))
                bad += 1
                continue
            gw, gh, gch, gbps, mx, vals = read_pnm(out)
            if (gw, gh, gch, gbps) != (w, h, ch, bps):
                print('%-20s 形状不符：got %dx%d ch=%d bps=%d'
                      % (name, gw, gh, gch, gbps))
                bad += 1
                continue
            want_mx = 255 if bps == 1 else 4095
            if mx != want_mx:
                print('%-20s maxval=%d（期望 %d）' % (name, mx, want_mx))
                bad += 1
                continue
            refp = os.path.join(D, name[:-4] + '.ref')
            with open(refp, 'wb') as f:
                if bps == 1:
                    f.write(bytes(vals))
                else:
                    # 与 BS 侧 `hub_ptr_read_u16` / 既有 12-bit 金标同口径：
                    # 裸 u16 小端，不是 PNM 的大端。
                    f.write(b''.join(struct.pack('<H', v) for v in vals))
            print('%-20s djpeg 解回 %dx%d ch=%d bps=%d maxval=%d -> .ref%s'
                  % (name, gw, gh, gch, gbps, mx,
                     ('  警告: ' + err) if err else ''))
            if err:
                bad += 1
        finally:
            try:
                os.unlink(out)
            except OSError:
                pass
    if bad:
        print('!! %d 条不通过' % bad)
        return 1
    print('全部 %d 条算术流被外部 libjpeg 解码，金标已入库' % len(CASES))
    return 0


if __name__ == '__main__':
    sys.exit(main())
