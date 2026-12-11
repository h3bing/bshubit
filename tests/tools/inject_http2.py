#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
§327 反向注入：把 HTTP/2 帧层（hub_http2.bs）的一处语义改坏，验证
`tests/cases/http2_frames.bs` 的判线确实承重。

规矩与 inject_aiff.py 同一套：一条注入只破坏一处语义；old 必须**恰好一次**
命中；红集必须**恰好等于**登记集（族外新红算失败）；还原后基线 0 红。
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
SRC = os.path.join(ROOT, 'L4-domain', 'network', 'hub_http2.bs')
HOST = os.path.join(ROOT, 'bin', 'bshost')
CASE = os.path.join(ROOT, 'tests', 'cases', 'http2_frames.bs')

GOAWAY_NEW = """        let gpay: Ptr = ptr_read_ptr(ptr_add(frame, 16 as I32))
        let glen: I32 = ptr_read_i32(frame)
        let last: I32 = 0
        when gpay != null && glen >= 4:
            last = ((ptr_read_u8(gpay) as I32) << 24) | ((ptr_read_u8(ptr_add(gpay, 1)) as I32) << 16) | ((ptr_read_u8(ptr_add(gpay, 2)) as I32) << 8) | (ptr_read_u8(ptr_add(gpay, 3)) as I32)"""

# (名字, old, new, expect_red)
INJECTS = [
    # ① GOAWAY 的 Last-Stream-ID 退回帧头流号（§327 修的就是这一格）
    ('goaway_last_from_hdr',
     GOAWAY_NEW,
     '        let last: I32 = stream_id',
     ['h2.goaway.lastrec']),
    # ② CONTINUATION 换流号不再判协议错误（-2 → 当作同流续）
    ('cont_xstream_allowed',
     "    # CONTINUATION 帧: 必须存在进行中的同流重组\n    when hub_h2_cont_stream < 0 || hub_h2_cont_stream != stream_id:\n        return -2",
     "    # CONTINUATION 帧: 必须存在进行中的同流重组\n    when hub_h2_cont_stream < 0:\n        return 0\n    when hub_h2_cont_stream != stream_id:\n        return -2",
     ['h2.cont.xstream']),
    # ③ parse_frame 丢失「声明长度越实」防线（多喂就解析出截断帧）
    ('parse_overclaim_ok',
     '    when buf_len < 9 + length: return null',
     '    when buf_len < 9: return null',
     ['h2.edge.overclaim']),
]


def run_case(tag):
    r = subprocess.run([HOST, CASE, '--run', '--quiet'], capture_output=True)
    out = r.stdout.decode('utf-8', 'replace')
    reds = set()
    for ln in out.split('\n'):
        if ' ok=0' in ln:
            reds.add(ln.split(' ')[0])
    return reds, out


def main():
    base = open(SRC, encoding='utf-8').read()
    reds0, _ = run_case('base')
    print('基线红:', sorted(reds0) or 0)
    fails = 0
    for name, old, new, expect in INJECTS:
        if base.count(old) != 1:
            print('[模式未命中] %-24s 出现 %d 次' % (name, base.count(old)))
            fails += 1
            continue
        # §421：写盘必须 newline=''（Windows 文本模式否则会把 \n 翻成 \r\n）
        open(SRC, 'w', encoding='utf-8', newline='').write(base.replace(old, new))
        try:
            reds, out = run_case(name)
        finally:
            open(SRC, 'w', encoding='utf-8', newline='').write(base)
        exp = set(expect)
        if reds == exp:
            print('[承重] %-24s 期望格红 %d 条（总红 %d）' % (name, len(exp), len(reds)))
        else:
            print('[不符] %-24s 期望 %r 实得 %r' % (name, sorted(exp), sorted(reds)))
            fails += 1
    if reds0:
        print('[基线非零] 还原后仍有红 %r' % sorted(reds0))
        fails += 1
    print('注入 %d 条：失败 %d' % (len(INJECTS), fails))
    print('RESULT: %s' % ('PASS' if fails == 0 else 'FAIL'))
    return 0 if fails == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
