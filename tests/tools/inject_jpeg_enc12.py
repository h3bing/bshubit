#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
§229 反向注入：把 JPEG **编码端**的 12-bit 那条路各改坏一次，验证
`tests/cases/jpeg.bs` 新加的 `enc12rt_*` / `enc8rt_*` / 恒等尺子 `same12_*` 判线
确实**承重**（⑧ 那条 2026-10-22 补：§217 的零容差尺子搬到 12-bit，见 bug.md §226 作废）。
规则与 inject_jpeg_dqt / inject_jpeg_restart / inject_jpeg_exif 同套：
基线必须绿，每条注入必须**在期望的那一格**红。

为什么这批值得单列（这是 §209「别把自洽当验收」的**另一半**）：
§228 把「12-bit 已收」写进了账本，但那全是**解码**侧 —— 本仓自己产的 12-bit 流
一个都没有。§229 打开 `j_enc_bps` 后新增了两类判据，它们钉的是**不同的事**：
  · 金标档 `enc12_*`（IJG 解我们产的流）⇒ 钉「别人能不能读」，但它比的是
    **同一条入库流两侧读数之差**，对**编码器回归不敏感**：编码器写坏了，
    只要两侧还能读出同样的数，它就照绿。实测（注入 ① 那一趟的完整输出）：
    **7 档金标一条没红**，`.maxdiff` 与干净时逐条相同
    （grad 2 / rgb 4 / p_grad 2 / check 2 / imp 1 / hsw 1 / c420 4），
    同时刻活体 `enc12rt_*` / `enc420rt_*` 红了 8 条；
  · 活体档 `enc12rt_*`（门禁里**现编**、对原图）⇒ 才对编码器敏感。
所以本工具的**每一条注入都不重 dump 夹具** —— 若某条注入把金标档也弄红，
那说明判据建错了方向，得回头查。

八条注入（形状全是当场量出来的，期望格照读数定，不是反过来；
每条末尾那行「期望格红 N、总红 M、族外附带 K」也是量出来的，K≠0 就说明期望集写漏）：
  ①`enc_fdct_overflow` 把 §229 修掉的那条 I64 溢出改回去
     （`((acc2>>12)*cu2)>>38` → `(acc2*cu2)>>50`）⇒ 红 **8** 条 `.maxdiff`：
     grad 2848 / check 3952 / hsw 2049 / rgb 2862 / pgrad 2848 / prgb 2862，
     加 4:2:0 那两对的 `.b12` 腿各 **2156**（界 240）。
     ★**不含** `enc12rt_imp`：实测它注入前后都是 **38**（容差 64）——
       满量程单脉冲的偏差由量化主导、与 FDCT 那条乘积无关，这条夹具对**本类**
       缺陷不敏感。它留着另有用途（钉「极端系数不越标准哈夫曼表」，见 §229
       「标准表覆盖度」），但别把它算进这条注入的覆盖面。
     ★**8-bit 一条不红**：`enc8rt_rgb` **28**、`enc420rt_*.b8` **13** 全绿，
       且修复前后 43 条入库 `enc_*.jpg` **逐字节相同** —— 8-bit 时同样的乘积
       小 16 倍，从不越界。这条注入的附带边界本身就是「该缺陷只在 12-bit
       路径露头」的证据。
  ②`enc_chroma_ignore_bps` 色度读侧退回按 u8 读 u16 平面（4 处一起退）
     ⇒ 红 **4** 条：`enc12rt_rgb` / `enc12rt_prgb` 各 **2757**，
       `enc420rt_rgb.b12` / `enc420rt_prgb.b12` 各 **2696**（界 240）。
       ★同一趟里 `enc8rt_rgb` 仍 **28**、两条 `.b8` 腿仍 **13** 全绿 ——
       「按 bps 读」这件事**只在 12-bit 路径露头**。
  ③`enc_prog_guard_8bit` 渐进入口守卫退回 `img.depth != 8`（§229 之前那一行）
     ⇒ 渐进 12-bit 整条路变**死码**：红 **24** 条 = 3 个渐进格（`enc12rt_pgrad`、
       `enc12rt_prgb`、`enc420rt_prgb.b12`）的 encode/sof/prec/decode 12 条
       + 恒等尺子那 10 条 `same12_*.decode`（`jpeg_encode_prog` 退成 1 字节空片
       ⇒ 渐进侧解不出，两侧一比就没法比）
       + **判线绊线** 2 条：`!! 判线数 1308 != 1324` + `jpeg.units` ——
       helper 在 decode 失败处提前返回，每张跳过 `.depth`/`.maxdiff` 两格
       ⇒ 3 张少 6 格，加上 10 条 `same12_*.base-vs-prog` 少跑 ⇒ 共少 16 格。
       这正是「判线数」存在的理由：**少跑一格不会静悄悄**。
  ④`enc_sof0_for_12bit` 基线 12-bit 也发 SOF0（T.81 不允许；IJG 会直接拒）
     ⇒ 红 **6** 条基线 `.sof`（5 张 4:4:4 + `enc420rt_rgb.b12`），**像素一格不红**
       —— 证明 `.sof` 这条**结构直钉**不是往返比画的陪跑：往返档对「发了哪种
       SOF」是**瞎**的。
       ★渐进那张**不在此列**：渐进走另一个写入点（恒发 SOF2，见 ⑦），
         这条注入只够得着基线；把渐进也算进期望格就是瞎猜。
  ⑤`enc_prec_8_for_12bit` 基线精度字节写 8 而其余按 12-bit 编
     ⇒ **28** 条：18 = 6 `.prec` + **同一处缺陷必然带出的** 6 `.depth`（解出 8-bit 图）
       + 6 `.maxdiff`（量程差 16 倍），三族同源于一个字节；再加恒等尺子 10 条
       `same12_*.base-vs-prog`（基线侧出 8-bit 图、渐进侧仍 12-bit ⇒ 两侧**不同量程**
       直接比，实测灰度 65535 / 彩色 65265~65086 —— 读数是错的，但**必须红**。
       判线数**不绊**：这一条注入里没有任何格子被跳过。
  ⑥`enc_prog_prec_8_for_12bit` 渐进精度字节写 8 —— 与 ⑤ 是**另一个写入点**
     （`jpeg_encode_prog` 里那一处，与 ⑤ 的 `jpeg_encode` 分开）。⑤/⑥ 分开才证明
     两处 12-bit 精度各自被钉住，合成一条会漏掉「只改坏其中一处」。
     红 **19** 条 = 3 prec + 3 depth + 3 maxdiff + 同样那 10 条 `same12_*.base-vs-prog`
     （这回是**渐进**侧变 8-bit）。★那 10 条的读数与 ⑤ **逐条相同**（65535/65265/…）
     —— 恒等尺子只说「两侧不一致」，说不出是哪一侧；分清 ⑤/⑥ 靠各自那 9/18 条。
  ⑦`enc_prog_sof1_for_prog` 渐进标记整 byte 换成 SOF1 ⇒ 目标格是 4 条渐进腿
     （`enc12rt_pgrad`、`enc12rt_prgb`、`enc420rt_prgb.b8`、`enc420rt_prgb.b12`）
     的 `.sof` + `.decode` 8 条，再加 10 条 `same12_*.decode`（渐进侧整体解不出）
     = 期望 **18** 条；★这条附带**很大**（实测总红 **49**，族外附带 **0**）：
     SOF2 那个写入点**所有**渐进流共用、不分 bps，于是 8-bit 渐进族
     （`rtp*`/`prtp*`/`psamp*`/`rst.*`/`exifrt.p6`）跟着红 31 条，
     判线数也绊响（`!! 判线数 1266 != 1324` ⇒ 渐进族整体解码失败、少跑 58 格）。
     族按前缀**声明**在 `allow` 里，族外再冒红就记「意外附带」算失败 ——
     不接受开放式 collateral。
  ⑧`enc_prog_dc_ref_shift` 渐进 **DC 精化取错位**（`(dc >> al) & 1` →
     `(dc >> (al + 1)) & 1`）⇒ ★**这一条是十格 `same12_*` 存在的实测答案**：
     红 **20** 条几乎全是**零容差**那一族 —— 8-bit 七格 `rtp_same*`
     （2/4/8/8/9/4/13）+ 12-bit 十格 `same12_*`（一律 **2**），族外附带 **0**；
     另三条是**自己越过容差**的 8-bit 渐进档（`rtp_rgb.sat` / `prtp444` /
     `prtp411`），它们是确定读数，一并写进期望集而不是记作「意外附带」。
     ★而 12-bit 的**容差档**在这一条注入下**全绿**（实测 `enc12rt_pgrad` 26 /
       `enc12rt_prgb` 36 / `enc420rt_prgb.b12` 190，界 208 —— 都压在容差之下）：
       两侧同错、相减不出来，「对原图 + 有容差」那一档**结构性地**看不见这一族
       （§209）。⇒ 十格不是重复劳动，这条注入就是量出来的那笔账。

判定口径：`missing`（期望格漏红）与族外 `extra`（意外附带）**都**算失败、退出码非 0。
期望格照本轮实测读数写；改了判线、容差或夹具就要重跑一遍重新定。

@usage: python3 tests/tools/inject_jpeg_enc12.py
@related: tests/cases/jpeg.bs, L4-domain/codec/image/jpeg.bs,
          tests/probe/jpeg12_enc_dump.bs, tests/tools/jpeg12_enc_ref.py
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'L4-domain/codec/image/jpeg.bs')
BASE = os.path.join(ROOT, 'tests/data/jpeg_inject_base.bs')
GATE = os.path.join(ROOT, 'tests/cases/jpeg.bs')
GBASE = os.path.join(ROOT, 'tests/data/jpeg_gate_inject_base.bs')

RT12 = ['enc12rt_grad', 'enc12rt_check', 'enc12rt_imp', 'enc12rt_hsw',
        'enc12rt_rgb', 'enc12rt_pgrad', 'enc12rt_prgb']
# ★4:2:0 那两条腿（`enc420_rt` 现场成对跑 8-bit 控制档 + 12-bit 标度档）：
#   只有 `.b12` 那条吃 12-bit 编码路径；`.b8` 走的是 8-bit 老路，只在 ⑦
#   （渐进标记整体换 byte，不分 bps）里才跟着红，故 ⑦ 单独把两腿都列进期望集。
RT420_12 = ['enc420rt_rgb.b12', 'enc420rt_prgb.b12']
# 基线（渐进的两处 SOF/精度是**另外的写入点**，见 ④/⑥/⑦）
BASE12 = RT12[:5] + RT420_12[:1]
PROG12 = RT12[5:] + RT420_12[1:]
# 所有**渐进**腿（⑦ 那个写入点不分 bps，两腿一起中招）
PROG_ALL = ['enc12rt_pgrad', 'enc12rt_prgb', 'enc420rt_prgb.b8', 'enc420rt_prgb.b12']
# base⇄prog **零容差**恒等尺子的两族：8-bit 七格（§217）+ 12-bit 十格（2026-10-22）。
# ⑧ 的存在理由就是这两族之差 —— 同一处缺陷 8-bit 那族早抓到了，12-bit 那族十年前还没有格子。
SAME8 = ['rtp_same.gray', 'rtp_same.rgb', 'rtp_same444', 'rtp_same422',
         'rtp_same440', 'rtp_same420', 'rtp_same411']
SAME12 = ['same12_' + k + s for k in ('gray', 'rgb')
          for s in ('420', '422', '440', '444', '411')]

# 判线数绊线：helper 提前返回 ⇒ 少跑格 ⇒ 这条**必须**跟着红，故列为期望内
UNITS = ['!! 判线数', 'jpeg.units']


def cells(tags, suffix):
    return ['%s.%s' % (t, suffix) for t in tags]

CHROMA_OLD = ("                                    let off: I32 = py * img.row_stride as I32 + px * 3 * bps\n"
              "                                    let r: I32 = 0\n"
              "                                    let g: I32 = 0\n"
              "                                    let b: I32 = 0\n"
              "                                    when bps == 2:\n"
              "                                        r = hub_ptr_read_u16(hub_ptr_add(img.pixels.data, off)) as I32\n"
              "                                        g = hub_ptr_read_u16(hub_ptr_add(img.pixels.data, off + 2)) as I32\n"
              "                                        b = hub_ptr_read_u16(hub_ptr_add(img.pixels.data, off + 4)) as I32\n"
              "                                    else:\n"
              "                                        r = hub_ptr_read_u8(hub_ptr_add(img.pixels.data, off)) as I32\n"
              "                                        g = hub_ptr_read_u8(hub_ptr_add(img.pixels.data, off + 1)) as I32\n"
              "                                        b = hub_ptr_read_u8(hub_ptr_add(img.pixels.data, off + 2)) as I32")
CHROMA_NEW = ("                                    let off: I32 = py * img.row_stride as I32 + px * 3\n"
              "                                    let r: I32 = hub_ptr_read_u8(hub_ptr_add(img.pixels.data, off)) as I32\n"
              "                                    let g: I32 = hub_ptr_read_u8(hub_ptr_add(img.pixels.data, off + 1)) as I32\n"
              "                                    let b: I32 = hub_ptr_read_u8(hub_ptr_add(img.pixels.data, off + 2)) as I32")

PROG_OLD = ("    when img.depth != 8 && !(j_enc_bps == 2 && img.depth as I32 == 16):\n"
            "        return slice_create(1, 0)\n"
            "    when ch != 1 && ch != 3:\n"
            "        return slice_create(1, 0)\n"
            "    when ch == 1 && img.format as I32 != HUB_IMG_FMT_GRAY:")
PROG_NEW = ("    when img.depth != 8:\n"
            "        return slice_create(1, 0)\n"
            "    when ch != 1 && ch != 3:\n"
            "        return slice_create(1, 0)\n"
            "    when ch == 1 && img.format as I32 != HUB_IMG_FMT_GRAY:")

# (名字, 旧, 新, 出现次数, 期望红的判线名, 已解释的附带族)
INJECTIONS = [
    # ① 期望格**不含** enc12rt_imp：实测它在回绕后 maxdiff 仍是 38（正确码流也是 38，
    #    满量程单脉冲的偏差由量化主导，不是 FDCT），容差 64 之下 —— 这条夹具对
    #    FDCT 溢出**不敏感**。其余 12-bit 腿全红（含两条 4:2:0 的 `.b12`）。
    ('enc_fdct_overflow',
     "let val: I64 = ((acc2 >> 12) * (cu2 as I64)) >> 38",
     "let val: I64 = (acc2 * (cu2 as I64)) >> 50", 1,
     cells(['enc12rt_grad', 'enc12rt_check', 'enc12rt_hsw',
            'enc12rt_rgb', 'enc12rt_pgrad', 'enc12rt_prgb'] + RT420_12, 'maxdiff'), []),

    ('enc_chroma_ignore_bps', CHROMA_OLD, CHROMA_NEW, 4,
     ['enc12rt_rgb.maxdiff', 'enc12rt_prgb.maxdiff'] +
     cells(RT420_12, 'maxdiff'), []),

    ('enc_prog_guard_8bit', PROG_OLD, PROG_NEW, 1,
     cells(PROG12, 'encode') + cells(PROG12, 'sof') +
     cells(PROG12, 'prec') + cells(PROG12, 'decode') +
     cells(SAME12, 'decode') + UNITS, []),

    ('enc_sof0_for_12bit',
     "        slice_wbyte(out, J_SOF1)", "        slice_wbyte(out, J_SOF0)", 1,
     cells(BASE12, 'sof'), []),

    # ⑤ 精度写错的**必然**后果：解码端按 8-bit 出图 ⇒ .depth 红、量程差 16 倍
    #    ⇒ .maxdiff 红。三格同源于同一字节，都在期望内。
    ('enc_prec_8_for_12bit',
     "        slice_wbyte(out, 12)   # precision = 12",
     "        slice_wbyte(out, 8)    # precision = 12", 1,
     cells(BASE12, 'prec') + cells(BASE12, 'depth') + cells(BASE12, 'maxdiff') +
     cells(SAME12, 'base-vs-prog'), []),

    # ⑥ 渐进精度写入点 —— 与 ⑤ 是两处独立代码
    ('enc_prog_prec_8_for_12bit',
     "    when bps == 2:\n        slice_wbyte(out, 12)\n",
     "    when bps == 2:\n        slice_wbyte(out, 8)\n", 1,
     cells(PROG12, 'prec') + cells(PROG12, 'depth') + cells(PROG12, 'maxdiff') +
     cells(SAME12, 'base-vs-prog'), []),

    # ⑦ 渐进标记整 byte 换掉：这个写入点**所有**渐进流共用（不分 bps），
    #    故附带红必然铺满 8-bit 渐进族（rtp*/prtp*/psamp*/rst*/exifrt.p6 以及
    #    4:2:0 那对的 `.b8` 腿）并绊响判线数。族按前缀声明，多出来的红才算「意外」。
    ('enc_prog_sof1_for_prog',
     "    slice_wbyte(out, J_SOF2)", "    slice_wbyte(out, J_SOF1)", 1,
     cells(PROG_ALL, 'sof') + cells(PROG_ALL, 'decode') + cells(SAME12, 'decode'),
     ['rtp', 'prtp', 'psamp', 'rst.', 'exifrt.p6', 'enc420rt_prgb.b8'] + UNITS),

    # ⑧ 渐进 **DC 精化取错位**（`dc >> al` → `dc >> (al+1)`，整条精化链一致地错一位）：
    #   ★这一条是 12-bit 那十格 `same12_*.base-vs-prog` **为什么存在**的实测答案。
    #   同一处缺陷，容差档**全绿** —— `enc12rt_pgrad` 26 / `enc12rt_prgb` 36 /
    #   `enc420rt_prgb.b12` 190（界 208），偏差 ±2 埋在 `TOL_ENC12 = 64` 底下；
    #   而零容差的恒等尺子两侧同错**相减不出来**、照样显形：8-bit 七格 + 12-bit 十格
    #   共 17 格红（8-bit 2/4/8/8/9/4/13，12-bit 一律 **2**）。
    #   另三条 8-bit 渐进容差格（`rtp_rgb.sat` / `prtp444` / `prtp411`）也红，
    #   它们是**越过自己容差**的确定读数，一并列进期望集，不记作「意外附带」。
    ('enc_prog_dc_ref_shift',
     "let bit: I32 = (dc >> al) & 1",
     "let bit: I32 = (dc >> (al + 1)) & 1", 1,
     cells(SAME8 + SAME12, 'base-vs-prog') +
     ['rtp_rgb.sat.maxdiff', 'prtp444.maxdiff', 'prtp411.maxdiff'], []),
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
        print('!! 基线不一致（源文件被改过而基件未同步）—— cp 两处后重试')
        return 2
    if open(GATE, encoding='utf-8').read() != open(GBASE, encoding='utf-8').read():
        print('!! 门禁基件不一致 —— cp 两处后重试')
        return 2
    st, red = run_gate()
    print('基线自检：状态=%s 红=%d' % (st, len(red)))
    if st != 'ok':
        print('!! 基线不绿：%s' % red[:3])
        return 2

    ok = bad = nomatch = 0
    cur = open(SRC, encoding='utf-8').read()
    try:
        for name, old, new, want_n, expect, allow in INJECTIONS:
            n = cur.count(old)
            if n != want_n:
                nomatch += 1
                print('  [模式未命中] %-26s 出现 %d 次（期望 %d）' % (name, n, want_n))
                continue
            patched = cur
            for _ in range(want_n):
                patched = patched.replace(old, new, 1)
            open(SRC, 'w', encoding='utf-8', newline='').write(patched)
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
            # 期望格**逐条**核对：某一条没红就是判据不承重，不能只看「有没有红」
            missing = [e for e in expect if not any(e in r for r in red)]
            # 附带红要**先声明族**再算过：族外的红是「这条注入比想象中更宽」的信号，
            # 得回头把新暴露的格子写进期望，不接受开放式 collateral。
            extra = [r for r in red
                     if not any(e in r for e in expect) and not any(a in r for a in allow)]
            if not red:
                bad += 1
                print('  [未变红] %s  ★判据不承重' % name)
            elif not hit:
                bad += 1
                print('  [红了但非期望格] %-22s %s' % (name, red[:3]))
            elif missing:
                bad += 1
                print('  [期望格漏红] %-22s 漏 %d：%s' % (name, len(missing), missing))
            elif extra:
                bad += 1
                print('  [意外附带] %-22s 期望 %d 红，族外附带 %d：%s'
                      % (name, len(hit), len(extra), ' | '.join(extra)))
            else:
                ok += 1
                collateral = len(red) - len(hit)
                print('  [承重] %-26s 期望格红 %d 条（总红 %d，声明族附带 %d）'
                      % (name, len(hit), len(red), collateral))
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
