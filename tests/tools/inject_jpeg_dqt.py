#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
§228 反向注入：把 JPEG 解码端的 **PQ=1（16-bit 量化表）** 那条路各改坏一次，
验证 `tests/cases/jpeg.bs` 的 `g12_pq1_*` 判线确实**承重**。规则与
inject_jpeg_restart / inject_jpeg_exif / inject_csv 同套：基线必须绿，
每条注入必须**在期望的那一格**红。

为什么这批值得单列：§224–§227 把「12-bit 已收」写进了账本，而六张 `g12_*` 夹具
**全部**是 quality≥25 的档 —— 实测 IJG 12-bit cjpeg 只在 quality≤20 才切到 PQ=1，
于是那批夹具的量化表**恰好一张都不越过 255**。结果就是：DQT 解析里挂着一条
`val > 255 ⇒ 拒档` 的夹子、qtab 又是 u8 槽，而门禁**一格都不会红**；随便拿一张
低质量的真 12-bit 文件（q20/q10/q1）来，本仓解码器当场返回 NULL。
「能力没有夹具就等于没实现」在这里反过来说也成立：**夹具覆盖不到的规格，
绿灯会替它撒谎**。

三条注入（都是当场量出来的形状，不是推测）：
  ①`val > 255` 老夹子装回去 ⇒ 红 `g12_pq1_grad.decode` + `g12_pq1_noise.decode`
    （+ 判线数绊线，共 3 条）。这两张是**唯一**能被这条夹子打到的夹具。
  ②表值写入时截成低字节 ⇒ 红 `g12_pq1_*` 的 maxdiff/over **恰好 4 格**，
    别的夹具一张不红（PQ=0 档表值本来就 ≤255）。这是最干净的一条：
    它证明这两张夹具钉的是「表值进得去 u16 槽」这件事本身。
  ③`j_render` 的表基址退回 64 字节步长（即按 u8 布局算偏移）⇒ 全库红，
    其中必含 `g12_pq1_*`。 collateral 大，但它量的就是「槽宽与取表步长必须同源」。

@usage: python3 tests/tools/inject_jpeg_dqt.py
@related: tests/cases/jpeg.bs, L4-domain/codec/image/jpeg.bs,
          tests/tools/jpeg12_ref.py（PQ1_PATTERNS 造夹具与金标）
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'L4-domain/codec/image/jpeg.bs')
BASE = os.path.join(ROOT, 'tests/data/jpeg_inject_base.bs')
GATE = os.path.join(ROOT, 'tests/cases/jpeg.bs')
GBASE = os.path.join(ROOT, 'tests/data/jpeg_gate_inject_base.bs')

INJECTIONS = [
    # ① §228 修掉的那条夹子装回去：PQ=1 的表（实测表值 605 / 6050）一律拒解
    ('dec_dqt_clamp_255',
     "                    when val <= 0 || val > 65535:",
     "                    when val <= 0 || val > 255:",
     ['g12_pq1_grad.decode', 'g12_pq1_noise.decode']),

    # ② 表值写进 u16 槽时只留低字节 —— 只有表值 >255 的夹具才会受影响
    ('dec_dqt_truncate_low_byte',
     "                    ptr_write_u16(hub_ptr_add(qtab, (tqi * 64 + nat) * 2), val as U16)",
     "                    ptr_write_u16(hub_ptr_add(qtab, (tqi * 64 + nat) * 2), (val & 255) as U16)",
     ['g12_pq1_grad.maxdiff', 'g12_pq1_grad.over',
      'g12_pq1_noise.maxdiff', 'g12_pq1_noise.over']),

    # ③ 槽宽加了、取表的步长没跟着加（u8 布局的 64 字节步长）
    ('dec_idct_read_u8',
     "                let q: I32 = hub_ptr_read_u16(hub_ptr_add(qtab, (v * 8 + u) * 2)) as I32",
     "                let q: I32 = hub_ptr_read_u8(hub_ptr_add(qtab, v * 8 + u)) as I32",
     ['g12_pq1_grad.maxdiff', 'g12_pq1_grad.over',
      'g12_pq1_noise.maxdiff', 'g12_pq1_noise.over']),
]


def run_gate():
    try:
        r = subprocess.run(['./bin/bshost', os.path.relpath(GATE, ROOT), '--run'], cwd=ROOT,
                           capture_output=True, timeout=600)
    except subprocess.TimeoutExpired:
        return 'kill', []
    out = (r.stdout + r.stderr).decode('utf-8', 'replace')
    if '编译错误' in out or '错误 (' in out:
        return 'compile', []
    red = [l.strip()[:60] for l in out.splitlines() if ' ok=0' in l or l.startswith('!! ')]
    return ('red', red) if (red or r.returncode != 0) else ('ok', red)


def main():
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
                print('  [%s] %s 红=%d' % (st, name, len(red)))
                continue
            hit = [r for r in red if any(e in r for e in expect)]
            if not red:
                bad += 1
                print('  [未变红] %s  ★判据不承重' % name)
            elif not hit:
                bad += 1
                print('  [红了但非期望格] %-22s %s' % (name, red[:3]))
            else:
                ok += 1
                print('  [承重] %-28s 期望格红 %d 条（总红 %d）' % (name, len(hit), len(red)))
    finally:
        open(SRC, 'w', encoding='utf-8', newline='').write(cur)
        if open(SRC, 'rb').read() != cur.encode('utf-8'):
            print('!! 还原失败：%s 与运行前内存原件字节不一致，立刻停手' % SRC, flush=True)
            raise SystemExit(3)
    print('\n注入 %d 条：承重 %d，不承重 %d，未命中 %d'
          % (len(INJECTIONS), ok, bad, nomatch))
    return 0 if bad == 0 and nomatch == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
