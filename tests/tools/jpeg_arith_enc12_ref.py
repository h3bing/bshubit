#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
外部裁判 —— 用 libjpeg-turbo 的 `djpeg` 解回**本仓 12-bit 彩色渐进算术编码器**
（SOF10 precision=12）落盘的流，生成门禁 `tests/cases/jpeg_arith_enc12.bs`
吃得的 `.ref` 金标。

链路（与 §234 无损 / §239 渐进算术同族）：
    bin/bshost tests/probe/jpeg_arith_enc12_dump.bs --run   # 本仓编码器 → a12*_*.jpg
    python3 tests/tools/jpeg_arith_enc12_ref.py             # 真 IJG djpeg → a12*_*.ref
    bash tests/run.sh jpeg_arith_enc12                      # BS 解码 vs 金标

为什么这批必须外部裁判（bug.md §209）：本洞的形状是「12-bit × 彩色 × 渐进 × 算术」
**四件事同时**成立的那条路径，此前只在「BS 编 → BS 解」里过过。precision=12 的
逐次逼近缩放（`<< Al`）、幅度上限、每分量网格这三处若写错，同一套错误读法
可以把偏差**抵消成 0** ⇒ 自洽证明不了任何事。

★`djpeg` 的 stderr 必须为空：任何 `Corrupt JPEG data` / `extraneous bytes`
都不是像素噪声，是熵流与解码器状态分叉的硬信号 ⇒ 直接判失败、不落金标。
★12-bit 的 PNM 是**大端** `>H`，而 `.ref` 入库按 **u16 小端** —— 与 BS 侧
  `hub_ptr_read_u16` 和既有 12-bit 金标同口径（`jpeg_arith_enc_ref.py` 同一条规则）。
★默认路径是本机为 §236 编的 libjpeg-turbo 3.2.0：
    JPEG_ARITH12_DJPEG=/path/to/djpeg python3 tests/tools/jpeg_arith_enc12_ref.py
@usage: python3 tests/tools/jpeg_arith_enc12_ref.py
@related: tests/probe/jpeg_arith_enc12_dump.bs, tests/cases/jpeg_arith_enc12.bs,
          tests/tools/jpeg_arith_enc_ref.py
"""
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, '..', 'data', 'jpeg')
DJPEG = os.environ.get('JPEG_ARITH12_DJPEG', '/tmp/opencode/jt3/build/djpeg')

# (文件名, 宽, 高, 通道, 每样本字节数)
CASES = [
    ('a12p_s0.jpg', 16, 12, 3, 2),
    ('a12p_s1.jpg', 16, 12, 3, 2),
    ('a12p_s2.jpg', 16, 12, 3, 2),
    ('a12p_s3.jpg', 16, 12, 3, 2),
    ('a12p_s4.jpg', 16, 12, 3, 2),
    ('a12p_c23.jpg', 23, 19, 3, 2),
    ('a12a_s0.jpg', 16, 12, 3, 2),
    ('a12a_s1.jpg', 16, 12, 3, 2),
    ('a12a_s2.jpg', 16, 12, 3, 2),
    ('a12a_s3.jpg', 16, 12, 3, 2),
    ('a12a_s4.jpg', 16, 12, 3, 2),
    ('a12a_c23.jpg', 23, 19, 3, 2),
    ('a12r_s0.jpg', 16, 12, 3, 2),
    ('a12r_c23.jpg', 23, 19, 3, 2),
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
        print('缺 djpeg: %s（设 JPEG_ARITH12_DJPEG）' % DJPEG)
        return 2
    bad = 0
    for name, w, h, ch, bps in CASES:
        jpg = os.path.join(D, name)
        if not os.path.exists(jpg):
            print('%-16s 缺文件 —— 先跑 tests/probe/jpeg_arith_enc12_dump.bs' % name)
            bad += 1
            continue
        with tempfile.NamedTemporaryFile(suffix='.ppm', delete=False) as t:
            out = t.name
        try:
            r = subprocess.run([DJPEG, '-outfile', out, jpg],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            err = r.stderr.decode('utf-8', 'replace').strip()
            if r.returncode != 0:
                print('%-16s djpeg 拒（rc=%d）：%s' % (name, r.returncode, err))
                bad += 1
                continue
            if err:
                print('%-16s djpeg 有警告，不落金标：%s' % (name, err))
                bad += 1
                continue
            gw, gh, gch, gbps, mx, vals = read_pnm(out)
            if (gw, gh, gch, gbps) != (w, h, ch, bps):
                print('%-16s 形状不符：got %dx%d ch=%d bps=%d' % (name, gw, gh, gch, gbps))
                bad += 1
                continue
            if mx != 4095:
                print('%-16s maxval=%d（期望 4095）' % (name, mx))
                bad += 1
                continue
            with open(os.path.join(D, name[:-4] + '.ref'), 'wb') as f:
                f.write(b''.join(struct.pack('<H', v) for v in vals))
            print('%-16s djpeg 解回 %dx%d ch=%d bps=%d maxval=%d -> .ref'
                  % (name, gw, gh, gch, gbps, mx))
        finally:
            try:
                os.unlink(out)
            except OSError:
                pass
    if bad:
        print('!! %d 条不通过' % bad)
        return 1
    print('全部 %d 条 12-bit 彩色渐进算术流被外部 libjpeg 解码，金标已入库' % len(CASES))
    return 0


if __name__ == '__main__':
    sys.exit(main())
