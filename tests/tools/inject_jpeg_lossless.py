#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
§234 反向注入：把 JPEG **无损（SOF3）** 解码/编码的各一处语义改坏，
验证 `tests/cases/jpeg_lossless.bs` 的判线确实承重。

本批专打无损与 DCT 档**不共享**的几条规则：
  ① 类别 16 的固定 +32768（不带附加位）—— 照普通 16 位读会把后续码字吃掉；
  ② 重启区间首行整行走 1-D 预测器（libjpeg `jpeg_undifference_first_row`）；
  ③ 编码器的重启间隔必须归一化到一行 MCU 的整数倍（libjpeg 解码器也校验）；
  ④ 输入样本必须落在声明精度内（否则「无损」是假的）；
  ⑤ RGB 必须发 APP14 transform=0（否则 libjpeg 按 YCbCr 解，颜色全错）；
  ⑥ 无损精度下限 2；
  ⑦ 无损采样因子必须 h=v=1；
  ⑧ 预测器 1 = 左邻（不是上邻）；
  ⑨ 点变换 Pt 在渲染时左移；
  ⑩ 编码 DHT 必须是 17 个符号（类别 0..16）。

@usage: python3 tests/tools/inject_jpeg_lossless.py --probe
@usage: python3 tests/tools/inject_jpeg_lossless.py
@related: tests/cases/jpeg_lossless.bs, L4-domain/codec/image/jpeg.bs
"""
import atexit
import os
import signal
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'L4-domain/codec/image/jpeg.bs')
BASE = os.path.join(ROOT, 'tests/data/jpeg_inject_base.bs')
GATE = os.path.join(ROOT, 'tests/cases/jpeg_lossless.bs')
GBASE = os.path.join(ROOT, 'tests/data/jpeg_lossless_gate_base.bs')


def cells(names, suffix):
    return ['%s.%s' % (n, suffix) for n in names]


# 期望红集在 --probe 首轮标定；每条只允许「被测语义」的那些格红。
INJECTIONS = [
    # ① 类别 16 改成普通 j_recv(16)：会多读 16 位，后续码字错位
    ('ll_dc16_special',
     "            when s == 16:\n"
     "                diff = 32768\n"
     "            else:\n"
     "                diff = j_recv(br, data, n, s)",
     "            diff = j_recv(br, data, n, s)",
     ['ll.dec.ll_g16p1.jpg','ll.dec.ll_c16p1.jpg','ll.dec.ll_c16rst_p7.jpg.maxdiff','ll.dec.ll_g16cat16.jpg','ll.dec.ll_c16cat16.jpg','ll.enc.g16','ll.enc.c16','ll.enc.cat16','ll.enc.badrange','ll.dec.llenc_g16p1.jpg','ll.dec.llenc_c16p7.jpg.maxdiff']),

    # ② 重启后不恢复「区间首行」标志（首行会用 2-D 预测器）
    ('ll_first_row_restart',
     "            since = 0\n"
     "            first = 1\n"
     "        since = since + 1\n"
     "        let px: I32 = bi % w\n"
     "        let py: I32 = bi / w\n"
     "        let k: I32 = 0",
     "            since = 0\n"
     "        since = since + 1\n"
     "        let px: I32 = bi % w\n"
     "        let py: I32 = bi / w\n"
     "        let k: I32 = 0",
     ['ll.dec.ll_c8rst_p7.jpg.maxdiff','ll.dec.ll_g12rst_p4.jpg.maxdiff','ll.dec.ll_c16rst_p7.jpg.maxdiff','ll.enc.c8rst.rtmaxdiff','ll.dec.llenc_c8rst.jpg.maxdiff']),

    # ③ 编码器不归一化重启间隔（外部 libjpeg 会拒收）
    ('ll_restart_norm',
     "    when ri > 0:\n"
     "        ri = (ri / w) * w\n"
     "        when ri <= 0:\n"
     "            ri = w",
     "    when ri > 0:\n"
     "        ri = ri",
     ['ll.enc.c8rst.dri','ll.enc.c8rst.rtnull']),

    # ④ 去掉输入精度校验（16-bit 值塞进 precision=4 仍被当无损）
    ('ll_range_guard',
     "                when j_ll_src(img, xv, yv, cv, ch, bps) > maxv:\n"
     "                    return slice_create(1, 0)",
     "                when j_ll_src(img, xv, yv, cv, ch, bps) > 999999:\n"
     "                    return slice_create(1, 0)",
     ['ll.enc.badrange']),

    # ⑤ RGB 也走 JFIF、不发 APP14（本仓自解仍对，外部按 YCbCr 解）
    ('ll_app14_omit',
     "    # 灰度走 JFIF，RGB 走 Adobe APP14 transform=0（见 j_w_app14_rgb 的说明）。\n"
     "    when ch == 1:",
     "    # 灰度走 JFIF，RGB 走 Adobe APP14 transform=0（见 j_w_app14_rgb 的说明）。\n"
     "    when ch >= 1:",
     ['ll.enc.c8p1.adobe0','ll.enc.c8rst.adobe0','ll.enc.c12.adobe0','ll.enc.c16.adobe0']),

    # ⑥ 无损精度下限 2 → 0
    ('ll_prec_min',
     "                when prec < 2 || prec > 16:",
     "                when prec < 0 || prec > 16:",
     ['ll.rej.rej_ll_prec1.jpg']),

    # ⑦ 无损采样因子必须 h=v=1 → 不再检查
    ('ll_subsamp_guard',
     "                when lossless == 1 && (hs != 1 || vs != 1):",
     "                when lossless == 2 && (hs != 1 || vs != 1):",
     ['ll.rej.rej_ll_subsamp.jpg']),

    # ⑨ 渲染时丢掉点变换左移
    ('ll_point_transform',
     "                let val: I32 = (raw << j_xg(x, X_LL_AL + ci)) & maxv",
     "                let val: I32 = raw & maxv",
     ['ll.dec.ll_g12pt2.jpg.maxdiff','ll.enc.g12pt2.rtmaxdiff','ll.dec.llenc_g12pt2.jpg.maxdiff']),

    # ⑩ 无损重启间隔必须是一行（宽）的整数倍
    ('ll_dri_multiple',
     "    when ri > 0 && ri % w != 0:\n"
     "        return -1",
     "    when ri > 0 && ri % w != 0 && w < 0:\n"
     "        return -1",
     ['ll.rej.rej_ll_dri.jpg']),

    # ⑪ DHT 只写 16 个符号（类别 16 缺席）
    ('ll_dht_17',
     "    j_w_dht(out, 0, 0, counts, syms, 17)",
     "    j_w_dht(out, 0, 0, counts, syms, 16)",
     cells(['g8p1','g8p2','g8p3','g8p4','g8p5','g8p6','g8p7','c8p1','c8rst','g12','c12','g16','c16','cat16','g12pt2'], 'rtnull')),
]

BAK = SRC + '.llinj.bak'


def _restore():
    if os.path.exists(BAK):
        with open(BAK, 'rb') as f:
            data = f.read()
        with open(SRC, 'wb') as f:
            f.write(data)
        if open(SRC, 'rb').read() != data:
            print('!! 还原失败：%s 字节与备份不一致，立刻停手' % SRC, flush=True)
            os._exit(3)
        os.remove(BAK)


def _on_signal(signum, frame):
    _restore()
    sys.exit(130)


def run_gate(timeout=120):
    try:
        r = subprocess.run(['./bin/bshost', os.path.relpath(GATE, ROOT), '--run'], cwd=ROOT,
                           capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 'kill', []
    out = (r.stdout + r.stderr).decode('utf-8', 'replace')
    if '编译错误' in out or '错误 (' in out:
        return 'compile', []
    red = [l.strip()[:90] for l in out.splitlines() if ' ok=0' in l]
    return ('red', red) if (red or r.returncode != 0) else ('ok', red)


def main():
    probe = '--probe' in sys.argv
    atexit.register(_restore)
    for sig in filter(None, (signal.SIGINT, signal.SIGTERM,
                             getattr(signal, 'SIGHUP', None))):
        try:
            signal.signal(sig, _on_signal)
        except (ValueError, OSError):
            pass
    if open(SRC, encoding='utf-8').read() != open(BASE, encoding='utf-8').read():
        print('!! 基线不一致（源文件被改过而基件未同步）')
        return 2
    if open(GATE, encoding='utf-8').read() != open(GBASE, encoding='utf-8').read():
        print('!! 门禁基件不一致')
        return 2
    st, red = run_gate()
    print('基线自检：状态=%s 红=%d' % (st, len(red)))
    if st != 'ok':
        print('!! 基线不绿：%s' % red[:3])
        return 2

    ok = bad = nomatch = 0
    cur = open(SRC, encoding='utf-8').read()
    with open(BAK, 'wb') as f:
        f.write(cur.encode('utf-8'))
    try:
        for name, old, new, expect in INJECTIONS:
            if cur.count(old) != 1:
                nomatch += 1
                print('  [模式未命中] %-28s 出现 %d 次' % (name, cur.count(old)))
                continue
            open(SRC, 'w', encoding='utf-8', newline='').write(cur.replace(old, new, 1))
            st, red = run_gate()
            open(SRC, 'w', encoding='utf-8', newline='').write(cur)
            if open(SRC, 'rb').read() != cur.encode('utf-8'):
                print('!! 还原失败：%s 与运行前内存原件字节不一致，立刻停手' % SRC, flush=True)
                raise SystemExit(3)
            if st in ('compile', 'kill'):
                nomatch += 1
                print('  [%s] %-28s 红=%d' % (st, name, len(red)))
                continue
            if probe:
                print('  [探测] %-28s 总红 %d 条' % (name, len(red)))
                for r in red:
                    print('        %s' % r)
                continue
            hit = [r for r in red if any(e in r for e in expect)]
            extra = [r for r in red if not any(e in r for e in expect)]
            if not red:
                bad += 1
                print('  [未变红] %s  ★判据不承重' % name)
            elif not hit:
                bad += 1
                print('  [红了但非期望格] %-22s %s' % (name, red[:3]))
            elif extra:
                bad += 1
                print('  [族外新红] %-22s %s' % (name, extra[:3]))
            else:
                ok += 1
                print('  [承重] %-28s 期望格红 %d 条（总红 %d）'
                      % (name, len(hit), len(red)))
    finally:
        open(SRC, 'w', encoding='utf-8', newline='').write(cur)
        if open(SRC, 'rb').read() != cur.encode('utf-8'):
            print('!! 还原失败：%s 与运行前内存原件字节不一致，立刻停手' % SRC, flush=True)
            raise SystemExit(3)
    if probe:
        return 0
    print('\n注入 %d 条：承重 %d，不承重 %d，未命中 %d'
          % (len(INJECTIONS), ok, bad, nomatch))
    return 0 if bad == 0 and nomatch == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
