#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
外部裁判 —— 用 libjpeg-turbo ≥3.0 的 `djpeg` 解回**本仓无损编码器**（SOF3）
落盘的流，生成门禁吃得的 `.ref` 金标。

链路（与 §230/§231 的算术裁判同族）：
    bin/bshost tests/probe/jpeg_ll_enc_dump.bs   # 本仓编码器 → llenc_*.jpg
    python3 tests/tools/jpeg_ll_enc_ref.py       # 真 IJG djpeg → llenc_*.ref
    bash tests/run.sh jpeg_lossless              # BS 解码 vs 金标

为什么必须是 libjpeg-turbo ≥3.0：2.1.x 没有无损编解码器（`djpeg` 会报
`Unsupported JPEG process: SOF3`）。3.0 起才支持 SOF3。默认路径是本机
为 §234 编的那份：
    JPEG_LL_DJPEG=/path/to/djpeg python3 tests/tools/jpeg_ll_enc_ref.py

门槛与 `jpeg_enc_ref.py` 相同：**改了编码器必须重跑 dump → 本工具 → 门禁**。
门禁吃的是入库字节；只重 dump 不重出 `.ref` 会假红，只改编码器不重 dump
会假绿。
"""
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, '..', 'data', 'jpeg')
DJPEG = os.environ.get('JPEG_LL_DJPEG', '/tmp/opencode/jt3/build/djpeg')

# (文件名, 宽, 高, 通道, 每样本字节数)
CASES = [
    ('llenc_g8p1.jpg', 23, 19, 1, 1),
    ('llenc_c8p7.jpg', 23, 19, 3, 1),
    ('llenc_g12p4.jpg', 23, 19, 1, 2),
    ('llenc_c12p6.jpg', 23, 19, 3, 2),
    ('llenc_g16p1.jpg', 23, 19, 1, 2),
    ('llenc_c16p7.jpg', 23, 19, 3, 2),
    ('llenc_g12pt2.jpg', 23, 19, 1, 2),
    ('llenc_c8rst.jpg', 23, 19, 3, 1),
]


def read_ppm(path):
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
        print('缺 djpeg: %s（设 JPEG_LL_DJPEG）' % DJPEG)
        return 2
    bad = 0
    for name, w, h, ch, bps in CASES:
        jpg = os.path.join(D, name)
        if not os.path.exists(jpg):
            print('%-20s 缺文件 —— 先跑 tests/probe/jpeg_ll_enc_dump.bs' % name)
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
            gw, gh, gch, gbps, mx, vals = read_ppm(out)
            if (gw, gh, gch, gbps) != (w, h, ch, bps):
                print('%-20s 形状不符：got %dx%d ch=%d bps=%d' % (name, gw, gh, gch, gbps))
                bad += 1
                continue
            refp = os.path.join(D, name[:-4] + '.ref')
            with open(refp, 'wb') as f:
                if bps == 1:
                    f.write(bytes(vals))
                else:
                    for v in vals:
                        f.write(struct.pack('<H', v))
            warn = '  警告: ' + err if err else ''
            print('%-20s djpeg 解回 %dx%d ch=%d bps=%d maxval=%d -> .ref%s'
                  % (name, gw, gh, gch, gbps, mx, warn))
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
    print('全部 %d 条无损流被外部 libjpeg 解码，金标已入库' % len(CASES))
    return 0


if __name__ == '__main__':
    sys.exit(main())
