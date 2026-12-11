#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
bug.md §284 反向注入：把 `L4-domain/codec/image/png.bs` 的**位深 16** 那半改坏，
验证 `tests/cases/png_depth16.bs` 的判线确实承重。规则与 inject_png_adam7.py 同套。

为什么这一批注入必须存在：本轮修的两条缺陷（`hub_image_create` 被按位深 8 分配
而逐行按 2 字节/样本写 ⇒ 堆越界写；`pixels.len` 的 `depth/8` 写成 `depth/2` ⇒ 8-bit
的 len 是容量的 4 倍）**都是在全套金标绿色的情况下存在的** —— 缺的不是修复，是
「谁能让它变红」。所以这里第一条注入就是把修好的那行**改回修之前的样子**。

选注入的规矩（与 inject_apng.py 同）：一条只破坏一个判据，然后看哪些格变红。
★`expect == []` 是**声明式条目**：它**必须不红**，脚本记下它。本批有两条，都是
「过度确定」那一族 —— 撤掉守卫后夹具仍被别处兜住：
  · `d16_graya_2x2` / `d16_pal_2x2`：撤掉 16-bit 的色型准入，`bpp` 表里没有这两色型，
    于是 16-bit 的行宽对不上，收尾那句「解压字节数必须正好是 h×(行宽+1)」判死；
  · `d16_ilv_4x4`：撤掉 16 × Adam7 的明拒，同一句长度判据接住。
⇒ 这两格**不是**「撤了守卫就放行错图」，而是「两道守卫叠在同一张图上」。哪天长度
判据改了，这两条会自己变红并要求复核（缺口悄悄被补上与账本悄悄过期是同族）。

本批覆盖（★=声明式）：
  ① 像素区按**真实位深**分配（= 本轮那条堆越界写的原样复发）；
  ② `pixels.len` 不许按 `depth/2` 重算（= 本轮那条 4 倍 len 的原样复发）；
  ③ 16-bit 样本的大端装配（hi*256+lo ↔ lo*256+hi）；
  ④★ 16-bit 的色型准入（灰+alpha / 调色板必须明拒）—— 过度确定于长度判据；
  ⑤ 16-bit 的**接受**（把 16 也挡在位深闸外）；
  ⑥★ 16-bit × Adam7 的明拒 —— 过度确定于长度判据；
  ⑦ 16-bit 的 bpp 表（彩色的 bpp = 样本数×2，不是样本数）；
  ⑧ 16-bit 逐行拷贝的行步长（`w*bpp` 而不是 `w*fx`）。

@usage: python3 tests/tools/inject_png_depth16.py
@related: tests/cases/png_depth16.bs, L4-domain/codec/image/png.bs,
  tests/tools/make_png_depth16_fixtures.py, plans/gap_todo.bs
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'L4-domain/codec/image/png.bs')
BASE = os.path.join(ROOT, 'tests/data/png_depth16_inject_base.bs')
GATE = os.path.join(ROOT, 'tests/cases/png_depth16.bs')
GBASE = os.path.join(ROOT, 'tests/data/png_depth16_gate_base.bs')

INJECTIONS = [
    # ① 按位深 8 分配像素区（本轮真实缺陷的原样）：16-bit 每张图越界写一半
    ('create_depth_hardcoded_8',
     'let img: HubImage = hub_image_create(w as U32, h as U32, fx as U8, depth as U8, fmtx as U8)',
     'let img: HubImage = hub_image_create(w as U32, h as U32, fx as U8, 8 as U8, fmtx as U8)',
     ['pd16.gray.st', 'pd16.gray.dp', 'pd16.rgb.st', 'pd16.rgba.st']),

    # ② 把 len 按 depth/2 再算一遍（本轮真实缺陷的原样）：8-bit 的 len 也一起翻倍
    ('len_formula_duplicated',
     '''    hub_free(raw)
    hub_free(pal)
    hub_free(trns)
    # 将栈上 HubImage 拷贝到堆''',
     '''    img.pixels.len = (((w * h) * fx) * (depth / 2)) as U32
    hub_free(raw)
    hub_free(pal)
    hub_free(trns)
    # 将栈上 HubImage 拷贝到堆''',
     ['pd16.ctl8.len', 'pd16.gray.len', 'pd16.rgb.cap']),

    # ③ 大端装配反了：PNG 是大端，读成 lo*256+hi
    ('sample_endian_swapped',
     'hub_ptr_write_u16(hub_ptr_add(dx, cc * 2), ((hi * 256) + lo) as U16)',
     'hub_ptr_write_u16(hub_ptr_add(dx, cc * 2), ((lo * 256) + hi) as U16)',
     ['pd16.gray.px', 'pd16.rgb.px', 'pd16.rgba.px', 'pd16.sub.px']),

    # ④ 16-bit 的灰+alpha / 调色板不再明拒
    ('depth16_color_admit_widened',
     '''        when color == PNG_COLOR_GRAYA || color == PNG_COLOR_PAL:
            hub_free(idat)
            hub_free(pal)
            hub_free(trns)
            return 0 as Ptr''',
     '''        when color == 99:
            hub_free(idat)
            hub_free(pal)
            hub_free(trns)
            return 0 as Ptr''',
     []),

    # ⑤ 位深闸只留 8：16-bit 三张放行档一起变红
    ('depth16_rejected',
     'when bitd != 8 && bitd != 16:',
     'when bitd != 8:',
     ['pd16.gray.dec', 'pd16.rgb.dec', 'pd16.rgba.dec', 'pd16.sub.dec']),

    # ⑥ 16 × Adam7 的明拒撤掉
    ('depth16_interlace_admitted',
     'when depth == 16 && ilv != 0:',
     'when depth == 17 && ilv != 0:',
     []),

    # ⑦ 彩色的 bpp 按 8-bit 的样本数算（滤波与行宽都跟着错）
    ('bpp_table_uses_sample_count',
     '''        when color == PNG_COLOR_RGB:
            bpp = 6
            fx = 3''',
     '''        when color == PNG_COLOR_RGB:
            bpp = 3
            fx = 3''',
     ['pd16.rgb', 'pd16.sub']),

    # ⑧ 逐行拷贝的行步长按 fx 算（第一行对、往下的行全错位）
    ('row_stride_uses_fx_not_bpp',
     'let dst: Ptr = hub_ptr_add(img.pixels.data, yy * (w * bpp))',
     'let dst: Ptr = hub_ptr_add(img.pixels.data, yy * (w * fx))',
     ['pd16.gray.px', 'pd16.rgb.px', 'pd16.rgba.px']),
]


def run_gate():
    try:
        r = subprocess.run(['./bin/bshost', GATE, '--run'], cwd=ROOT,
                           capture_output=True, timeout=180)
    except subprocess.TimeoutExpired:
        return 'kill', []
    out = (r.stdout + r.stderr).decode('utf-8', 'replace')
    if '编译错误' in out or '错误 (' in out:
        return 'compile', []
    if r.returncode < 0:
        # 崩溃是一等证据（§266）：它比「判红」更响，但**不能**当承重算
        return 'crash', [l for l in out.splitlines() if ' ok=0' in l]
    red = [l.strip()[:60] for l in out.splitlines() if ' ok=0' in l]
    return ('red', red) if (red or r.returncode != 0) else ('ok', red)


def main():
    cur = open(SRC, encoding='utf-8').read()
    gate_cur = open(GATE, encoding='utf-8').read()
    if cur != open(BASE, encoding='utf-8').read():
        print('!! 基线不一致（%s 落后于 %s）' % (BASE, SRC))
        return 2
    if gate_cur != open(GBASE, encoding='utf-8').read():
        print('!! 门禁基线不一致')
        return 2
    st, red = run_gate()
    print('基线自检：状态=%s 红=%d' % (st, len(red)))
    if st != 'ok':
        print('!! 基线不绿：%s' % (red[:3],))
        return 2

    load = ok = bad = nomatch = declared = 0
    try:
        for name, old, new, expect in INJECTIONS:
            if cur.count(old) != 1:
                nomatch += 1
                print('  [模式未命中] %-30s 出现 %d 次' % (name, cur.count(old)))
                continue
            # §421：写盘必须 newline=''（Windows 文本模式否则会把 \n 翻成 \r\n）
            open(SRC, 'w', encoding='utf-8', newline='').write(cur.replace(old, new, 1))
            st, red = run_gate()
            open(SRC, 'w', encoding='utf-8', newline='').write(cur)
            if st in ('compile', 'kill', 'crash'):
                nomatch += 1
                print('  [%s] %-28s 红=%d' % (st, name, len(red)))
                continue
            hit = [r for r in red if any(e in r for e in expect)]
            if expect == []:
                # 声明式条目：**必须不红**。红了说明守卫之间的关系变了，要求复核
                if red:
                    bad += 1
                    print('  [声明式条目变红，请复核] %-22s %s' % (name, red[:2]))
                else:
                    declared += 1
                    print('  [声明式·过度确定] %-24s 撤守卫仍不红' % name)
                load += 1
                continue
            if not red:
                bad += 1
                print('  [未变红] %s' % name)
            elif not hit:
                bad += 1
                print('  [红了但非期望] %-24s %s' % (name, red[:2]))
            else:
                ok += 1
                print('  [承重] %-32s 红 %d 条' % (name, len(hit)))
            load += 1
    finally:
        open(SRC, 'w', encoding='utf-8', newline='').write(cur)
    print('\n注入 %d 条：承重 %d，不承重 %d，未命中 %d；声明式（过度确定）%d' %
          (load, ok, bad, nomatch, declared))
    if ok + bad + declared + nomatch != len(INJECTIONS):
        print('!! 判据力读数不完整：跑起来的 %d + 未命中 %d != 总数 %d'
              % (ok + bad + declared, nomatch, len(INJECTIONS)))
    return 0 if bad == 0 and nomatch == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
