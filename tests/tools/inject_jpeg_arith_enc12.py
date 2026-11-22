#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
§243 那个**形状空洞**的反向注入：把「12-bit × 彩色 × 渐进 × 算术」（SOF10
precision=12）那套实现各改坏一次，验证 `tests/cases/jpeg_arith_enc12.bs`
的判线确实**承重**。规则与 inject_jpeg_enc12 / inject_jpeg_arith_enc 同套：
基线必须绿，每条注入必须**在期望的那一格**红；期望格**逐条**核对（漏红 =
不承重），族外新红算「意外附带」也判失败。

为什么这批要单列：门禁里 12-bit 的渐进档此前**只有灰度**（`aprog_g12`/`apal_g12`），
彩色的渐进档此前**只有 8-bit** —— 两半各自都被外部裁判钉过，**交叉那格没人钉**。
「彩色 + 12-bit」特有的失效模式（色度块取样按 8-bit 步长读 u16 平面、逐次逼近
的点变换在 12 位量程上多移一位）落在交叉格里，**既不犯灰度也不犯 8-bit**。

★期望格是**先量后定**的（`--probe` 跑一遍记下红集，再逐条写回本表），不是猜的。
十条**代码**注入，每条都只有一个**唯一**写入点（实测 count=1，防「模式出现两次 ⇒
工具静默跳过」，§237/§238/§239 已为同一病根付过三次账）。按**测出来的分工**分三族：

  【写侧 ①–⑥：只红 `live.*`（现编字节 vs 入库字节）】
  ①`a12e_prec_byte`     SOF10 的**精度字节**写 8 而不是 12 —— 流长一字不变，
      只有逐字节那条活体判据红 ⇒ 比「比长度」强。
  ②`a12e_dc_transform`  渐进 DC 首扫的**点变换**多移一位（`dc >> al` → `dc >> (al+1)`）。
      ★实测 **14 条全红**：渐进档 `pal=0` 的 al 也是 0，`>> (al+1)` 在 al=0 时**照样错**。
  ③`a12e_acref_shift`   AC **精化**的点变换多移一位（`av >> al` → `av >> (al+1)`）⇒ 只犯带精化那 7 条。
  ④`a12e_dac_on_refine` **DC 精化那道也发一份 DAC** —— 违反 IJG `emit_dac` 规则。
      ★实测只红 `.n`/`.bytes`：入库字节没动，故门禁里对**入库**流数 DAC 的 `.dac` **不红**；
      那条由下面的夹具注入 F1/F2 负责点。**「这条打结构判据」是当初的猜想，量出来不是。**
  ⑤`a12e_chr12_stride`  色度块的 12-bit 分支**按 8-bit 步长**读 u16（`off+2/+4` → `+1/+2`）。
      ★只有彩色 + 12-bit 才犯：灰度不走这条，8-bit 走 `else` 分支。
  ⑥`a12e_dc_refine_bit` DC **精化**发的位从 `(v>>al)&1` 写成常量 0（精化空转）。

  【读侧 ⑦–⑩：红 `.maxdiff`/`.over`（对**外部**金标）】——上面六条**一次也没点到**像素格，
  没点过的保护就是「存在但无效的保护」（§95.1 那一族），故必须各来一条。
  ⑦`a12d_dc_refine_bit`   DC 精化重组时置的位写 `2 << al` 而不是 `1 << al`。
  ⑧`a12d_ac_refine_sign`  AC 精化的负候选换成正候选（`m1` → `p1`）。
  ⑨`a12d_clamp_range_8bit` `j_maxs(2)` 返回 255 而不是 4095（12-bit 量程钳位）。
      ★期望集只写 11 条（`SMALL`）而不是 14：三条 23x19 的**源**是 SOF3 无损档，
      走 `j_render_ll` 出图（**不经过** `j_maxs`）⇒ 现编字节一字不变，只有「解入库
      渐进流」那一路（走 `j_render`）红。**同一缺陷在两条读出路径上表现不同。**
  ⑩`a1d_up_h_chroma_round` 色度三角滤波舍入项去掉 ⇒ 只有放大倍数为 2 的 4:2:0/4:2:2
      走到那一支，实测 5 条红；4:4:0/4:4:4/4:1:1 不红，**期望照实测写**。

两条**夹具字节**注入（F1/F2）：结构格读的是**入库字节**，改代码永远点不到它们；
它们是「**第二份描述**」——万一有人用形状不同的编码器重生成夹具并连带重 bless 金标，
`live.bytes` 会跟着新夹具一起绿，而 `.prec`/`.dri` 这类独立写死的规范事实会红。

★淘汰的一条：`when kex <= 0:` → `when kex < 0:` 实测 **0 红**（这两道扫描里 `blk[zt[0]]`
都非零 ⇒ 两种边界同值，夹具形状照不出来）。**留一条不承重的注入比不留更坏**（它让人
以为这个分支被守住了），故换成 ⑨。

@usage: python3 tests/tools/inject_jpeg_arith_enc12.py            # 跑注入
@usage: python3 tests/tools/inject_jpeg_arith_enc12.py --probe    # 只报红集（首次标定期用）
@related: tests/cases/jpeg_arith_enc12.bs, tests/probe/jpeg_arith_enc12_dump.bs,
          tests/tools/jpeg_arith_enc12_ref.py, L4-domain/codec/image/jpeg.bs
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'L4-domain/codec/image/jpeg.bs')
BASE = os.path.join(ROOT, 'tests/data/jpeg_inject_base.bs')
GATE = os.path.join(ROOT, 'tests/cases/jpeg_arith_enc12.bs')
GBASE = os.path.join(ROOT, 'tests/data/jpeg_arith_enc12_gate_base.bs')

P0 = ['a12p_s0', 'a12p_s1', 'a12p_s2', 'a12p_s3', 'a12p_s4', 'a12p_c23']
P1 = ['a12a_s0', 'a12a_s1', 'a12a_s2', 'a12a_s3', 'a12a_s4', 'a12a_c23']
RST = ['a12r_s0', 'a12r_c23']
ALL = P0 + P1 + RST
# 带**精化**的那七条（`pal=1`）：P1 六条 + 带重启的 `a12r_c23`。
REF = P1 + ['a12r_c23']
# 16x12 那十一条（三条 23x19 的源是**无损**档，读侧钳位碰不到它，见 ⑨）。
SMALL = [t for t in ALL if 'c23' not in t]
UNITS = ['!! 判线数', 'ae12.units']


def cells(tags, suffix):
    return ['ae12.%s.jpg.%s' % (t, suffix) for t in tags]


def live(tags, suffix):
    return ['ae12.live.%s.jpg.%s' % (t, suffix) for t in tags]


# (名字, 旧, 新, 出现次数, 期望红的判线名, 已解释的附带族)
INJECTIONS = [
    # ① 精度字节 12→8：整条流的**长度不变**（就一个字节换了值）⇒ 只有逐字节那条
    #    活体判据红，`.n` 不动 —— 这正是「活体字节比对」比「比长度」强的地方。
    ('a12e_prec_byte',
     "        slice_wbyte(out, 12)   # SOF10 的精度字节（12-bit 算术同样是 12）",
     "        slice_wbyte(out, 8)   # SOF10 的精度字节（12-bit 算术同样是 12）", 1,
     live(ALL, 'bytes'), []),
    # ② DC 首扫的点变换多移一位：`al=0` 的档位不受影响？—— 不受影响的是**顺序**档，
    #    渐进档 `pal=0` 的 al 也是 0，但 `>> (al+1)` 在 al=0 时**照样错**（多移一位），
    #    故 14 条全红。这条与 ③ 的分工：③ 只打 `al=1` 的 AC 精化 ⇒ 只 7 条。
    ('a12e_dc_transform',
     "let dcv: I32 = dc >> al",
     "let dcv: I32 = dc >> (al + 1)", 1,
     live(ALL, 'n') + live(ALL, 'bytes'), []),
    # ③ AC 精化的点变换（`av >> al`）：精化扫描 `al` 恒为 0 ⇒ 只犯 `pal=1` 那七条。
    ('a12e_acref_shift',
     "let vv: I32 = av >> al",
     "let vv: I32 = av >> (al + 1)", 1,
     live(REF, 'n') + live(REF, 'bytes'), []),
    # ④ DC 精化那道**多发一份 DAC**：纯**标记布局**缺陷（像素一位不差）。
    #    实测只红 `.n` 与 `.bytes` 两族 —— 入库字节没动，故门禁里那条
    #    `.dac`（对**入库**流数 DAC）**不红**；它由夹具注入 F1/F2 那一路负责点。
    ('a12e_dac_on_refine',
     "            j_w_sos_prog_multi(out, 3, 0, 0, 1, 0)\n        j_ae_start(ae)",
     "            slice_wbyte(out, 0xFF)\n            slice_wbyte(out, J_DAC)\n"
     "            j_w16(out, 6)\n            slice_wbyte(out, 0x00)\n"
     "            slice_wbyte(out, 0x10)\n            slice_wbyte(out, 0x01)\n"
     "            slice_wbyte(out, 0x10)\n"
     "            j_w_sos_prog_multi(out, 3, 0, 0, 1, 0)\n        j_ae_start(ae)", 1,
     live(REF, 'n') + live(REF, 'bytes'), []),
    ('a12e_chr12_stride',
     "                            g = hub_ptr_read_u16(hub_ptr_add(img.pixels.data, off + 2)) as I32\n"
     "                            b = hub_ptr_read_u16(hub_ptr_add(img.pixels.data, off + 4)) as I32\n"
     "                        else:\n"
     "                            r = hub_ptr_read_u8(hub_ptr_add(img.pixels.data, off)) as I32",
     "                            g = hub_ptr_read_u16(hub_ptr_add(img.pixels.data, off + 1)) as I32\n"
     "                            b = hub_ptr_read_u16(hub_ptr_add(img.pixels.data, off + 2)) as I32\n"
     "                        else:\n"
     "                            r = hub_ptr_read_u8(hub_ptr_add(img.pixels.data, off)) as I32", 1,
     live(ALL, 'n') + live(ALL, 'bytes'), []),
    ('a12e_dc_refine_bit',
     "j_ae_encode(b, out, tab, fixed, (v >> al) & 1)",
     "j_ae_encode(b, out, tab, fixed, 0)", 1,
     live(REF, 'bytes') + live(['a12a_s3', 'a12a_c23'], 'n'), []),

    # ===== 下面四条打的是**读侧**：证明 `.maxdiff`/`.over` 那些「对**外部**金标」的
    # 格子能红。上面六条只会红 `live.*`（它们比对的是现编字节 vs 入库字节），
    # 而入库字节不动 ⇒ 结构格与像素格**一次也没被点过** —— 没点过的保护
    # 就是「存在但无效的保护」（本仓 §95.1 那一族），故必须各来一条。
    ('a12d_dc_refine_bit',
     "j_s16(cur | (1 << al))",
     "j_s16(cur | (2 << al))", 1,
     cells(REF, 'maxdiff') + cells(['a12a_s2'], 'over'), []),
    ('a12d_ac_refine_sign',
     "ptr_write_i32(hub_ptr_add(blk, nat * 4), m1)",
     "ptr_write_i32(hub_ptr_add(blk, nat * 4), p1)", 1,
     cells(REF, 'maxdiff') + cells(REF, 'over'), []),
    # ★换掉的一条：原先这里放的是 `when kex <= 0:` → `when kex < 0:`，实测
    #   **0 红**（`--probe` 报「未变红」）—— kex 从 Se 往下找「上一道就非零」的系数，
    #   走到 0 时 `blk[zt[0]]` 是 DC，两道扫描里它都非零 ⇒ 两种边界**同值**，
    #   这条夹具形状照不出来。留一条不承重的注入比不留更坏（它让人以为这个分支被守住了），
    #   故换成 12-bit 量程钳位这一条。
    # ★`SMALL`（十一条）而不是全部十四条：三条 23x19 的**源**是 `ll_c12p1.jpg`，
    #   那是 SOF3 无损档，走 `j_render_ll` 出图（**不经过** `j_maxs` 的钳位）⇒
    #   现编的字节一字不变，只有「解入库的渐进流」那一路（走 `j_render`）红。
    #   同一处缺陷在两条读出路径上的**不同表现**，实测记在这里。
    ('a12d_clamp_range_8bit',
     "fn j_maxs(bps: I32) -> I32:\n    when bps == 2:\n        return 4095",
     "fn j_maxs(bps: I32) -> I32:\n    when bps == 2:\n        return 255", 1,
     cells(ALL, 'maxdiff') + cells(ALL, 'over') +
     live(SMALL, 'n') + live(SMALL, 'bytes'), []),
    # ⑩ 色度三角滤波的舍入项去掉（`(3a+lo+2)/4` → `(3a+lo)/4`）：只有**放大倍数
    #    为 2** 的 4:2:0/4:2:2 会走到那一支 ⇒ 实测只有 5 条红（s0/s1 两档 +
    #    带重启的 s0），4:4:0/4:4:4/4:1:1 那三条不红。**期望集就按这个实测写**，
    #    不写「所有彩色档」（那是猜的，且会把不红的那几条写进漏红的期望里）。
    ('a1d_up_h_chroma_round',
     "ptr_write_u16(hub_ptr_add(dst, (x * hh) * 2), ((3 * a + lo + 2) / 4) as U16)",
     "ptr_write_u16(hub_ptr_add(dst, (x * hh) * 2), ((3 * a + lo) / 4) as U16)", 1,
     cells(['a12p_s0', 'a12p_s1', 'a12a_s0', 'a12a_s1', 'a12r_s0'], 'maxdiff'), []),
]

# ===== 夹具字节注入（打**结构格**）=====
# 结构格读的是**入库字节**，改代码永远点不到它们。它们的用处是「**第二份描述**」：
# 万一哪天有人用一套形状不同的编码器重新生成夹具**并连带重 bless 金标**，
# `live.bytes` 会跟着新夹具一起绿，而 `.prec`/`.dri` 这类**独立写死的规范事实**
# 会红 —— 与 `tests/cases/jpeg.bs` 里「结构一条、机器一条」同一个道理。
# 判据：只改那**一个字节**，跑完立刻按内存里的原件还原，并逐字节核对。
FIXTURES = [
    # (名字, 夹具, 偏移, 新字节, 期望红的判线名)
    # F1 SOF10 的 precision 字节 12→8：本仓解码器据此把 12-bit 平面当 8-bit 读
    #    ⇒ `.prec`(12→8)、`.depth`(16→8)、`.over`/`.maxdiff`(量程差 16 倍)、
    #    以及活体 `.bytes`（入库字节被改了）四族同红，实测 5 条。
    ('a12f_prec_byte', 'a12a_s0.jpg', 162, 8,
     cells(['a12a_s0'], 'prec') + cells(['a12a_s0'], 'depth') +
     cells(['a12a_s0'], 'over') + cells(['a12a_s0'], 'maxdiff') +
     live(['a12a_s0'], 'bytes')),
    # F2 DRI 的**值** 2→770（偏移 181 是段内**高位**那一字节：0x0002 → 0x0302，
    #    段长不变）：`.dri` 读到的间隔与编码时用的不再一致（770 > 本图 MCU 数
    #    ⇒ 解码侧**一次也不**复位，而编码侧复位了）⇒ `.over`/`.maxdiff` 也红（实测 4 条）。
    #    ★`RSTn` 的**个数**与**编号序列**那两条判据不红 —— 它数的是**字节里的标记**，
    #    不由 DRI 值决定；这正是「结构一条」要**分开数**的理由。
    ('a12f_dri_value', 'a12r_s0.jpg', 181, 3,
     cells(['a12r_s0'], 'dri') + cells(['a12r_s0'], 'over') +
     cells(['a12r_s0'], 'maxdiff') + live(['a12r_s0'], 'bytes')),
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
    red = [l.strip()[:70] for l in out.splitlines() if ' ok=0' in l or l.startswith('!! ')]
    return ('red', red) if (red or r.returncode != 0) else ('ok', red)


def main():
    probe = '--probe' in sys.argv
    if open(SRC, encoding='utf-8').read() != open(BASE, encoding='utf-8').read():
        print('!! 源与基线不一致（jpeg.bs 被改过而基件未同步）—— 先同步再跑，'
              '否则注入会把别人的在飞修复回滚')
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
                print('  [模式未命中] %-22s 出现 %d 次（期望 %d）' % (name, n, want_n))
                continue
            patched = cur.replace(old, new, want_n)
            open(SRC, 'w', encoding='utf-8', newline='').write(patched)
            st, red = run_gate()
            open(SRC, 'w', encoding='utf-8', newline='').write(cur)
            if open(SRC, encoding='utf-8').read() != cur:
                print('!! 还原失败：源与运行前不一致，立刻停手')
                return 3
            if probe:
                print('  %-22s 状态=%-7s 红=%d' % (name, st, len(red)))
                for r in red:
                    print('        %s' % r)
                continue
            if st in ('compile', 'kill'):
                nomatch += 1
                print('  [%s] %s 红=%d' % (st, name, len(red)))
                continue
            hit = [r for r in red if any(e in r for e in expect)]
            missing = [e for e in expect if not any(e in r for r in red)]
            extra = [r for r in red
                     if not any(e in r for e in expect) and not any(a in r for a in allow)]
            if not red:
                bad += 1
                print('  [未变红] %s  ★判据不承重' % name)
            elif not hit:
                bad += 1
                print('  [红了但非期望格] %-20s %s' % (name, red[:3]))
            elif missing:
                bad += 1
                print('  [期望格漏红] %-20s 漏 %d：%s' % (name, len(missing), missing[:6]))
            elif extra:
                bad += 1
                print('  [意外附带] %-20s 期望 %d 红，族外附带 %d：%s'
                      % (name, len(hit), len(extra), ' | '.join(extra[:6])))
            else:
                ok += 1
                print('  [承重] %-22s 期望格红 %d 条（总红 %d，声明族附带 %d）'
                      % (name, len(hit), len(red), len(red) - len(hit)))

        D = os.path.join(ROOT, 'tests', 'data', 'jpeg')
        for name, fx, off, nb, expect in FIXTURES:
            path = os.path.join(D, fx)
            raw = open(path, 'rb').read()
            if raw[off] == nb:
                nomatch += 1
                print('  [模式未命中] %-22s 偏移 %d 已经是 %d' % (name, off, nb))
                continue
            patched = bytearray(raw)
            patched[off] = nb
            try:
                open(path, 'wb').write(bytes(patched))
                st, red = run_gate()
            finally:
                open(path, 'wb').write(raw)
                if open(path, 'rb').read() != raw:
                    print('!! 夹具还原失败：%s' % fx)
                    return 3
            if probe:
                print('  %-22s 状态=%-7s 红=%d' % (name, st, len(red)))
                for r in red:
                    print('        %s' % r)
                continue
            if st in ('compile', 'kill'):
                nomatch += 1
                print('  [%s] %s 红=%d' % (st, name, len(red)))
                continue
            hit = [r for r in red if any(e in r for e in expect)]
            missing = [e for e in expect if not any(e in r for r in red)]
            extra = [r for r in red if not any(e in r for e in expect)]
            if not red:
                bad += 1
                print('  [未变红] %s  ★判据不承重' % name)
            elif not hit:
                bad += 1
                print('  [红了但非期望格] %-20s %s' % (name, red[:3]))
            elif missing:
                bad += 1
                print('  [期望格漏红] %-20s 漏 %d：%s' % (name, len(missing), missing[:6]))
            elif extra:
                bad += 1
                print('  [意外附带] %-20s 期望 %d 红，族外附带 %d：%s'
                      % (name, len(hit), len(extra), ' | '.join(extra[:6])))
            else:
                ok += 1
                print('  [承重] %-22s 期望格红 %d 条（总红 %d）' % (name, len(hit), len(red)))
    finally:
        open(SRC, 'w', encoding='utf-8', newline='').write(cur)
        if open(SRC, 'rb').read() != cur.encode('utf-8'):
            print('!! 还原失败：%s 与运行前内存原件字节不一致，立刻停手' % SRC, flush=True)
            raise SystemExit(3)
    if probe:
        return 0
    total = len(INJECTIONS) + len(FIXTURES)
    print('\n注入 %d 条：承重 %d，不承重 %d，未命中 %d'
          % (total, ok, bad, nomatch))
    return 0 if bad == 0 and nomatch == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
