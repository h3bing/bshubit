#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
§221 反向注入：把 JPEG 的**重启机器**（DRI/RSTn）在编码端与解码端各改坏一次，
验证 `tests/cases/jpeg.bs` 的 ⑥f 那批判线确实**承重**。规则与 inject_csv /
inject_xml / inject_png_adam7 同套：基线必须绿，每条注入必须**在期望的那一格**红。

为什么这批注入值得单列：重启是**唯一一类「坏了也大概率还能解」**的 JPEG 机器 ——
少发一个标记、预测器没复位、落点偏一格，位流常常仍然合法。所以判据不能只有
「libjpeg 认不认」，得有**结构性**（DRI 值/落点/标记个数）与**语义恒等**
（ri0 流与 riN 流解出来必须逐格相同）两半，本脚本逐条按下去看哪一格真的红。

两个方向：编码端 6 条 + 解码端 3 条。
  编码端 ①复位只component0 ②间隔记成两倍 ③末格不抑制 ④hook 放在自增之后
        ⑤渐进不写 DRI 段 ⑨灰度渐进按补全网格数块
  解码端 ⑥段走查只认 RST0 ⑦重启不清位累加器 ⑧重启不复位预测器
（④ 就是本轮开发时**真的犯过**的那一条，⑨ 是本轮**量出来又修掉**的那一条，
 见 bug.md §221。）

@usage: python3 tests/tools/inject_jpeg_restart.py
@related: tests/cases/jpeg.bs, L4-domain/codec/image/jpeg.bs,
          tests/tools/jpeg_enc_ref.py, tests/tools/make_jpeg_fixtures.py
"""
import os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'L4-domain/codec/image/jpeg.bs')
BASE = os.path.join(ROOT, 'tests/data/jpeg_inject_base.bs')
GATE = os.path.join(ROOT, 'tests/cases/jpeg.bs')
GBASE = os.path.join(ROOT, 'tests/data/jpeg_gate_inject_base.bs')

INJECTIONS = [
    # ① 重启点只复位**第 0 个**分量的 DC 预测器（交错扫描有 3 个分量）
    ('enc_reset_only_comp0',
     "        when i >= nc:\n            break\n        j_xs(pred, i, 0)\n        i = i + 1",
     "        when i >= 1:\n            break\n        j_xs(pred, i, 0)\n        i = i + 1",
     ['rst.c4']),

    # ② 间隔计数器一次跳两格 ⇒ 标记落点全偏（libjpeg 数的 MCU 与我们数的不一样）
    ('enc_interval_double',
     "    j_rst_i = j_rst_i + 1",
     "    j_rst_i = j_rst_i + 2",
     ['dri.', 'rst.']),

    # ③ 末格不抑制：每个扫描末尾多一个 RST（T.81 允许、libjpeg 不发）——
    #   ★这一族**位流仍合法、两侧解码仍一致**，只有「标记个数」那条判线能作证
    ('enc_no_last_suppress',
     "    when last != 0:\n        return",
     "    when last < 0:\n        return",
     ['dri.']),

    # ④ ★本轮**真的犯过**的那条：hook 放在下标自增之后，
    #   `idx + 1 >= total` 于是把「倒数第二格」当成末格吞掉 ——
    #   只在 `总数 % 间隔 == 1` 的档上显形（6 MCU/ri=5、48×32 那一组）
    ('enc_hook_after_increment',
     "            j_pg_enc_ac_ref(bw, entropy_buf, qout, zt, 1, 63, 2, 1, ehc_ac, ehl_ac)\n"
     "            j_rst_unit(bw, entropy_buf, pred, 1, dri, bi4b, nblk)\n"
     "            bi4b = bi4b + 1",
     "            j_pg_enc_ac_ref(bw, entropy_buf, qout, zt, 1, 63, 2, 1, ehc_ac, ehl_ac)\n"
     "            bi4b = bi4b + 1\n"
     "            j_rst_unit(bw, entropy_buf, pred, 1, dri, bi4b, nblk)",
     ['dri.', 'rst.']),

    # ⑤ 渐进不写 DRI 段（标记照发）⇒ 读侧根本没有间隔，等于让标记落在数据里
    ('enc_dri_segment_missing',
     "    #   写在 SOS 之后那条扫描就读不到了）。一份 DRI 对其后所有扫描生效，故这里只写一次。\n    when dri > 0:",
     "    #   写在 SOS 之后那条扫描就读不到了）。一份 DRI 对其后所有扫描生效，故这里只写一次。\n    when dri < 0:",
     ['dri.g.p', 'dri.c.p', 'rst.']),

    # ⑥ 解码端段走查只认 RST0（bug.md §221 修掉的那个缺陷）
    ('dec_only_rst0',
     "        when mk >= J_RST0 && mk <= J_RST7:\n            continue",
     "        when mk == J_RST0:\n            continue",
     ['rst_b444', 'rst_b420', 'rst_p420', 'rst_gray', 'rst_half']),

    # ⑦ 解码端重启**不清位累加器**（旧写法「丢整字节、留余位」的等价坏法）
    ('dec_residual_bits',
     "    j_bs(br, BR_CNT, 0)\n    j_bs(br, BR_BUF, 0)",
     "    j_bs(br, BR_CNT, 3)\n    j_bs(br, BR_BUF, 0)",
     ['rst_b444', 'rst_b420', 'rst_p420', 'rst_gray', 'rst_half']),

    # ⑧ 解码端重启**不复位 DC 预测器 / EOB**
    ('dec_no_predictor_reset',
     "                    when z >= ns:\n                        break",
     "                    when z >= 0:\n                        break",
     ['rst_b444', 'rst_b420', 'rst_p420', 'rst_gray', 'rst_half']),

    # ⑨ ★编码端**灰度渐进按补全网格数块**（§221 本轮实测到的缺陷）：撤掉 `nf==1`
    #   那两行 ⇒ 每道扫描多发 11 个全零块（40×40：补全 36 格 vs 真网格 25 格）。
    #   位流仍然合法、`encg_p` 与 libjpeg 的像素差仍然是 1、ri0-vs-riN 仍然全绿
    #   —— **只有** `dri.g40.p` 那条「标记个数」判线会红（72 → 102，实测）。
    #   这条注入本身就是「只有个数能作证」那一族的又一次实测。
    ('enc_grey_padded_grid',
     "    let nblk: I32 = nblk_yp\n    when nf == 1:\n        nblk = nblk_y\n",
     "    let nblk: I32 = nblk_yp\n",
     ['dri.g40.p']),
]


def run_gate():
    try:
        r = subprocess.run(['./bin/bshost', os.path.relpath(GATE, ROOT), '--run'], cwd=ROOT,
                           capture_output=True, timeout=300)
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
