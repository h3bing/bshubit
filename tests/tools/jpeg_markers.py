#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ================================================================
# @title: JPEG 段流速览 —— 列出帧里的每个段（SOF/DQT/DHT/DAC/DRI/SOS…）
# @layer: tools
# @category: tool
# @description: 打印一个 JPEG 的段结构：标记名、长度、SOF 的精度/尺寸/分量与
#   采样因子、SOS 的 Ss/Se/Ah/Al 与每个分量的 Td/Ta、DAC 的条件化阈值。
#
#   ★**为什么要有它**：算术/渐进这两族的帧结构与普通 JPEG **很不一样**
#   （多道扫描、每道扫描前一个 **DAC**、SOF10 而非 SOF2），而
#   「这个文件到底是哪一档」是判断「我的实现走的是哪条路」的第一手依据。
#   调试算术解码时，靠它一眼看出「有几道扫描、每道的 Ss/Se/Ah/Al、熵数据里有没有
#   RSTn」比读代码快得多。
#
#   用法：
#     python3 tests/tools/jpeg_markers.py tests/data/jpeg/arithp_grad.jpg
# ================================================================
"""列出 JPEG 的段结构（调试算术/渐进档的帧结构用）。"""

import sys

NAMES = {
    0xC0: 'SOF0 基线', 0xC1: 'SOF1 扩展顺序', 0xC2: 'SOF2 渐进',
    0xC3: 'SOF3 无损', 0xC9: 'SOF9 顺序算术', 0xCA: 'SOF10 渐进算术',
    0xCB: 'SOF11 无损算术', 0xCD: 'SOF13 分层',
    0xDB: 'DQT', 0xC4: 'DHT', 0xCC: 'DAC', 0xDA: 'SOS', 0xDD: 'DRI',
    0xFE: 'COM',
}


def main():
    for path in sys.argv[1:]:
        d = open(path, 'rb').read()
        print('=== %s (%d B) ===' % (path, len(d)))
        p = 2
        while p + 3 < len(d):
            if d[p] != 0xFF:
                p += 1
                continue
            m = d[p + 1]
            p += 2
            if m in (0xD8,) or 0xD0 <= m <= 0xD7 or m == 0x01:
                continue
            if m == 0xD9:
                print('  EOI')
                break
            ln = (d[p] << 8) | d[p + 1]
            b = p + 2
            name = NAMES.get(m, '未知')
            extra = ''
            if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
                nf = d[b + 5]
                comps = []
                for c in range(nf):
                    comps.append('id%d:%s' % (d[b + 6 + 3 * c], hex(d[b + 7 + 3 * c])))
                extra = ' P=%d %dx%d Nf=%d %s' % (d[b], (d[b + 1] << 8) | d[b + 2],
                                                (d[b + 3] << 8) | d[b + 4], nf, ','.join(comps))
            elif m == 0xDA:
                ns = d[b]
                tdta = []
                for c in range(ns):
                    tt = d[b + 2 + 2 * c]
                    tdta.append('Td=%d,Ta=%d' % (tt >> 4, tt & 15))
                ss = d[b + 1 + 2 * ns]
                se = d[b + 2 + 2 * ns]
                ahal = d[b + 3 + 2 * ns]
                extra = ' ns=%d Ss=%d Se=%d Ah=%d Al=%d [%s]' % (
                    ns, ss, se, ahal >> 4, ahal & 15, ' '.join(tdta))
            elif m == 0xCC:
                n = (ln - 2) // 2
                items = []
                for i in range(n):
                    idx = d[b + 2 * i]
                    val = d[b + 2 * i + 1]
                    if idx < 16:
                        items.append('DC%d(L=%d,U=%d)' % (idx, val & 15, val >> 4))
                    else:
                        items.append('AC%d(K=%d)' % (idx - 16, val))
                extra = ' ' + ' '.join(items)
            print('  0x%02X %-14s len=%-4d%s' % (m, name, ln, extra))
            if m == 0xDA:
                q = b + ln - 2
                n = 0
                while q + 1 < len(d):
                    if d[q] == 0xFF and d[q + 1] != 0x00 and 0xD0 <= d[q + 1] <= 0xD7:
                        n += 1
                        q += 2
                    else:
                        q += 1
                print('       熵数据 %d 字节，内含 RSTn %d 个' % (q - (b + ln - 2), n))
                p = q
                continue
            p += ln


if __name__ == '__main__':
    main()
