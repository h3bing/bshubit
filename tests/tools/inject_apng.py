#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
§259 反向注入：把 **APNG** 编解码的各一处语义改坏，验证
`tests/cases/apng.bs` 的判线确实承重。

已在 2026-10-28 补齐三条「缺口」并收口为**正常承重注入**（不再有 `expect == []`）：
  ① 延时舍入方向 —— 新增 `vp_2f_2x2_round`（2/3 s = 666666.67 µs）钉在四舍五入上；
  ② fcTL 自身序号跳号 —— 新增 `vp_rej_fctlseq`（fcTL 跳、fdAT 连）钉在 fcTL 守卫上；
  ③ 越 U32 微秒明拒 —— 新增 `vp_rej_delayover`（65535/1 s）钉在钳制守卫上。

选注入的规矩（与 inject_jpeg_arith_enc.py 同一套）：一条注入只破坏**一个**判据，
然后看哪些格变红。红了说明那一格替这个判据背书。

★**不红**分两种，都要写清楚而不是把注入删掉：
  (a) 这条判据被**别处**兜住了 —— 例如子矩形帧同时被「原点必须为 (0,0)」、
      「尺寸必须等于画布」和收尾的「解出来的字节数必须正好是 h*(w*bpp+1)」
      三道判据判死，拿掉任意一道，`apng.rej.vp_rej_subrect` 仍绿。这是**过度确定**，
      不是缺口，本脚本不收这种注入（收了就是把同一个事实数三遍）。
  (b) 这条判据在**本仓没有任何夹具**走到 —— 那是覆盖缺口，写成 `expect == []`
      的**声明式缺口**条目：注入必须**不红**，脚本记下它；哪天补了夹具把它
      转成正常注入。哪天它**自己红了**，说明别的格子顺带兜住了，脚本报错要求复核
      （缺口悄悄被补上而账本不知道，和账本悄悄过期是同族）。
      本批查出**三条**：四舍五入方向、fcTL 自身的序号跳号、越 U32 µs 的明拒。

本批覆盖（★=声明式缺口）：
  读侧（解）：
    ① den=0 按规范的 100 处理；
    ② fcTL 的 delay_num/delay_den 是两个大端 u16、按**秒的时长**读（不是帧率）；
    ③ µs 换算的四舍五入方向（2026-10-28 收口：新增 `vp_2f_2x2_round`，现在正常承重）；
    ④ fcTL 自身的序号连续性（2026-10-28 收口：新增 `vp_rej_fctlseq`，正常承重）；
    ⑤ fdAT 的序号连续性；
    ⑥ dispose_op 接受集（1=还原背景在集内，2/3 不在）；
    ⑦ blend_op 必须为 source；
    ⑧ 封口判据「看到的帧数 == 发出的帧数 == acTL 声明的帧数」；
    ⑨ acTL 的 num_plays 与 IR loop_count **同口径**（差一格就是 GIF 那个 +1 陷阱）；
    ⑩ 逐行搬像素时行首那个滤波标记的位置。
  写侧（编）：
    ⑪ Stern-Brocot 走查的**方向**（该收下界/上界的比较）；
    ⑫ 误差 0 早退时 (num, den) 的落位；
    ⑬ 撞界后 lo/hi 那一腿的 (num, den) 落位（写反就是一张贴倒的分数）；
    ⑭ 最优分数往返越 U32 的**判前先拒**；
    ⑮ num_plays 与 IR loop_count 的同口径（只有 UNDECLARED 才写 0）；
    ⑯ fcTL 与每个 fdAT **各占一个**序号；
    ⑰ 编码器自报的滤波标记（只发 None=0；发成 Sub 就是让解码器按另一套公式还原）。
  政策：
    ⑱ 越 U32 µs 的**明拒**而不是钳位（2026-10-28 收口：新增 `vp_rej_delayover`，正常承重）。

@usage: python3 tests/tools/inject_apng.py --probe
@usage: python3 tests/tools/inject_apng.py
@related: tests/cases/apng.bs, L4-domain/codec/video/apng.bs, plans/gap_todo.bs
"""
import atexit
import os
import signal
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'L4-domain/codec/video/apng.bs')
BASE = os.path.join(ROOT, 'tests/data/apng_inject_base.bs')
GATE = os.path.join(ROOT, 'tests/cases/apng.bs')
GBASE = os.path.join(ROOT, 'tests/data/apng_gate_base.bs')

INJECTIONS = [
    # ① den=0 不再按 100 处理：规范明说「按 100 厘秒」，写成 1 就把 10 ms 读成 1 s。
    ('ad_den0',
     "    when d == 0:\n        d = 100",
     "    when d == 0:\n        d = 1",
     ['vp_2f_2x2_denden0.dly']),

    # ② 时长两个 u16 读反：1/100 s 变成 100/1 s = 100 s。
    #    §118 那一族：分子分母是一张贴倒的分数，每个读数都取倒数。
    ('ad_num_den_swap',
     "            let dn: I32 = apng_u16be(cdata, 20)\n"
     "            let dd: I32 = apng_u16be(cdata, 22)",
     "            let dn: I32 = apng_u16be(cdata, 22)\n"
     "            let dd: I32 = apng_u16be(cdata, 20)",
     ['vp_2f_4x3.dly', 'vp_3f_2x2_plays2.dly', 'vp_1f_2x2.dly',
      'vp_3f_8x8_rgba.dly', 'vp_2f_3x2_gray.dly', 'vp_2f_2x2_denden0.dly', 'vp_2f_4x3_pal.dly',
      'vp_2f_2x2_round.dly', 'vp_2f_5x4_pil.dly',
      'apng.rej.vp_rej_delayover',
      'vp_2f_4x3.rt.dly', 'vp_3f_2x2_plays2.rt.dly', 'vp_1f_2x2.rt.dly',
      'vp_3f_8x8_rgba.rt.dly', 'vp_2f_3x2_gray.rt.dly', 'vp_2f_5x4_pil.rt.dly',
      'vp_2f_2x2_gray16.dly', 'vp_2f_4x3_rgb16.dly', 'vp_2f_2x2_rgba16.dly',
      'apng.enc.exact.1000', 'apng.enc.exact.100000', 'apng.enc.quant.16667',
      'apng.enc.quant.33333', 'apng.enc.quant.42857',
      'apng.enc.rational.700000000', 'apng.enc.quant.655345000',
      'apng.enc.quant.655355000']),

    # ③ 四舍五入退化成截断：`vp_2f_2x2_round` 的 2/3 s = 666666.67 µs，截断读成
    #    666666（旧夹具的余数全在向下那一半，这一条当时零红）。
    ('ad_round_down',
     "    let us: I64 = ((num as I64) * 1000000 + (d as I64) / 2) / (d as I64)",
     "    let us: I64 = ((num as I64) * 1000000) / (d as I64)",
     ['vp_2f_2x2_round.dly', 'apng.enc.quant.655345000',
      'apng.enc.quant.655355000']),

    # ④ fcTL 的序号判据：`vp_rej_fctlseq` 只让第二帧 fcTL 跳号、fdAT 仍连续，
    #    于是这条守卫自己就是唯一的拦截者（旧 vp_rej_seq 的跳号在 fdAT 上）。
    ('aw_fctl_seq_off',
     "            when seq != apng_get(meta, APNG_M_SEQ):\n"
     "                return -1                       # 序号不连续 ⇒ 帧序不可信，整段不收",
     "            when seq == -2:\n"
     "                return -1                       # 序号不连续 ⇒ 帧序不可信，整段不收",
     ['apng.rej.vp_rej_fctlseq']),

    # ⑤ fdAT 的序号判据失效：这才是 vp_rej_seq 真正背后的那一条。
    ('aw_fdat_seq_off',
     "                    when fs != apng_get(meta, APNG_M_SEQ):\n                        return -1",
     "                    when fs == -2:\n                        return -1",
     ['apng.rej.vp_rej_seq']),

    # ⑥ dispose 接受集放宽到 2（要快照栈的那一档）。
    ('aw_disp_accept2',
     "            when disp != APNG_DISPOSE_NONE && disp != APNG_DISPOSE_BG:\n"
     "                return -1                       # 2=要快照栈、3=未定义：都不做",
     "            when disp == 3:\n"
     "                return -1                       # 2=要快照栈、3=未定义：都不做",
     ['apng.rej.vp_rej_disp2']),

    # ⑦ blend 判据失效：非预乘 over 混合的那一档被放行。
    ('aw_blend_off',
     "            when blend != APNG_BLEND_SOURCE:\n                return -1",
     "            when blend < 0:\n                return -1",
     ['apng.rej.vp_rej_blend1']),

    # ⑧ 封口判据整条拿掉（SEEN 与 EMIT 两条一起 —— 只拿一条会被另一条兜住，
    #    那是上面说的**过度确定**，不是缺口）。acTL 谎报 3 帧、流里只有 2 帧的文件
    #    被当成「一帧空白的三帧片」交出去。
    ('aw_seal_off',
     "    when apng_get(meta, APNG_M_SEEN) != apng_get(meta, APNG_M_NF):\n"
     "        return -1\n"
     "    when apng_get(meta, APNG_M_EMIT) != apng_get(meta, APNG_M_NF):\n"
     "        return -1",
     "    when apng_get(meta, APNG_M_SEEN) < 0:\n"
     "        return -1\n"
     "    when apng_get(meta, APNG_M_EMIT) < 0:\n"
     "        return -1",
     ['apng.rej.vp_rej_count']),

    # ⑨ num_plays 多读一格：APNG 的 num_plays **就是** IR 口径（总共播 N 次），
    #    而 GIF 的 NETSCAPE 字段是「**额外**重复 N-1 次」要 +1 —— 把 GIF 的换算
    #    顺手抄到 APNG 上，每一张有限播放的片子都多播一次。
    #    ★rt.loop **也**红：编码侧照抄 IR，解码侧多加一次 ⇒ 编出去再解回来时
    #    每一趟都长一格（这类「口径差」在单向比对里看不见，要往返才露出来）。
    ('ad_plays_offby1',
     "    v.loop_count = apng_get(meta, APNG_M_PLAYS) as U32",
     "    v.loop_count = (apng_get(meta, APNG_M_PLAYS) + 1) as U32",
     ['vp_2f_4x3.loop', 'vp_3f_2x2_plays2.loop', 'vp_1f_2x2.loop',
      'vp_3f_8x8_rgba.loop', 'vp_2f_3x2_gray.loop', 'vp_2f_2x2_denden0.loop',
      'vp_2f_2x2_round.loop', 'vp_2f_5x4_pil.loop', 'vp_2f_4x3_pal.loop', 'apng.enc.undecl.loop',
      'vp_2f_4x3.rt.loop', 'vp_3f_2x2_plays2.rt.loop', 'vp_1f_2x2.rt.loop',
      'vp_3f_8x8_rgba.rt.loop', 'vp_2f_3x2_gray.rt.loop',
      'vp_2f_5x4_pil.rt.loop', 'vp_2f_2x2_gray16.loop', 'vp_2f_4x3_rgb16.loop',
      'vp_2f_2x2_rgba16.loop']),

    # ⑩ 逐行搬像素时忘了跳过行首那个滤波标记：整帧左移一字节、行与行串位。
    #     （模式文本按 2026-10-29 之后的源码：行步长写作 `y * (cw * bpp)`，
    #     8-bit 与 16-bit 各一条分支 —— 基线刷新后这条一度**未命中**，
    #     这正是 inject_base_sync 要防的「源码改了而注入没人管」。）
    ('emit_row_marker',
     "                hub_memcpy(hub_ptr_add(base, y * (cw * bpp)), hub_ptr_add(raw, y * (cw * bpp + 1) + 1),\n"
     "                       (cw * bpp) as U64)",
     "                hub_memcpy(hub_ptr_add(base, y * (cw * bpp)), hub_ptr_add(raw, y * (cw * bpp + 1)),\n"
     "                       (cw * bpp) as U64)",
     ['vp_2f_4x3.px', 'vp_3f_2x2_plays2.px', 'vp_1f_2x2.px',
      'vp_3f_8x8_rgba.px', 'vp_2f_3x2_gray.px', 'vp_2f_2x2_denden0.px',
      'vp_2f_2x2_round.px', 'vp_2f_5x4_pil.px',
      'vp_2f_4x3.rt.px', 'vp_3f_2x2_plays2.rt.px', 'vp_1f_2x2.rt.px',
      'vp_3f_8x8_rgba.rt.px', 'vp_2f_3x2_gray.rt.px', 'vp_2f_5x4_pil.rt.px']),

    # ⑩b 位深 16 的接受档：把 16 挡回头闸 ⇒ 两张 16-bit 片子整组判线一起红
    #     （这一条是 2026-10-29 §276 那半落进金标后**才可能**写出来的：
    #     在那之前 apng 的 16-bit 一路连夹具都没有，撤掉守卫无人看得见）。
    ('depth16_rejected',
     "    when depth != 8 && depth != 16:",
     "    when depth != 8:",
     ['vp_2f_2x2_gray16.', 'vp_2f_4x3_rgb16.', 'vp_2f_2x2_rgba16.']),

    # ⑩c 16-bit 逐样本搬运时忘了跳过行首滤波标记（8-bit 那侧的同名注入是 ⑩）
    ('emit16_row_marker',
     "            let src: Ptr = hub_ptr_add(raw, y * (cw * bpp + 1) + 1)",
     "            let src: Ptr = hub_ptr_add(raw, y * (cw * bpp + 1))",
     ['vp_2f_2x2_gray16.px', 'vp_2f_4x3_rgb16.px', 'vp_2f_2x2_rgba16.px']),

    # ⑩d 16-bit 的行步长按**通道数**算而不是按字节数：样本数 ×2 那一半被吞掉，
    #     第一行对、往下的行全串位（8-bit 下 bpp == ch，所以这条只对 16-bit 有效）
    ('emit16_row_step_channels',
     "            let dst: Ptr = hub_ptr_add(base, y * (cw * bpp))",
     "            let dst: Ptr = hub_ptr_add(base, y * (cw * ch))",
     ['vp_2f_2x2_gray16.px', 'vp_2f_4x3_rgb16.px', 'vp_2f_2x2_rgba16.px']),

    # ⑩e 大端装配反了：PNG 是大端，写成 lo*256+hi 就是每个样本取倒数量级
    ('emit16_endian_swap',
     "                    hub_ptr_write_u16(hub_ptr_add(dx, cc * 2), ((hi * 256) + lo) as U16)",
     "                    hub_ptr_write_u16(hub_ptr_add(dx, cc * 2), ((lo * 256) + hi) as U16)",
     ['vp_2f_2x2_gray16.px', 'vp_2f_4x3_rgb16.px', 'vp_2f_2x2_rgba16.px']),

    # ⑪ 走查方向拧反：该收下界时收上界、该收上界时收下界 ⇒ 逼近的分数跑偏，
    #    连编出来的文件都读不回来 ⇒ 整组 rt 格与每个延时收据一起红。
    ('ae_sb_flip',
     "        when lhs < rhs:\n"
     "            ln = mn\n"
     "            ld = md\n"
     "        else:\n"
     "            hn = mn\n"
     "            hd = md",
     "        when lhs > rhs:\n"
     "            ln = mn\n"
     "            ld = md\n"
     "        else:\n"
     "            hn = mn\n"
     "            hd = md",
     ['.rt.', 'apng.enc.loop1', 'apng.enc.delay', 'apng.enc.undecl.bytes',
      'apng.enc.undecl.loop', 'apng.enc.exact.', 'apng.enc.quant.',
      'apng.enc.rational.']),

    # ⑫ 误差 0 早退时把分子分母**写反**（同一张贴倒的分数，这次在写侧）。
    ('ae_sb_exact_swap',
     "            ptr_write_i32(out, mn)\n"
     "            ptr_write_i32(hub_ptr_add(out, 4), md)\n"
     "            return 0",
     "            ptr_write_i32(out, md)\n"
     "            ptr_write_i32(hub_ptr_add(out, 4), mn)\n"
     "            return 0",
     ['vp_2f_4x3.rt.dly', 'vp_3f_2x2_plays2.rt.dly', 'vp_1f_2x2.rt.dly',
      'vp_2f_3x2_gray.rt.dly', 'vp_2f_5x4_pil.rt.dly',
      'apng.enc.exact.1000', 'apng.enc.exact.100000',
      'apng.enc.rational.700000000']),

    # ⑬ 撞界后收下的最优分数写反：走的是 lo/hi 那一腿（16667/33333/42857/两个上沿读数）。
    ('ae_sb_write_swap',
     "    ptr_write_i32(out, bn)\n"
     "    ptr_write_i32(hub_ptr_add(out, 4), bd)\n"
     "    return 0",
     "    ptr_write_i32(out, bd)\n"
     "    ptr_write_i32(hub_ptr_add(out, 4), bn)\n"
     "    return 0",
     ['vp_2f_4x3.rt.dly', 'vp_3f_8x8_rgba.rt.dly',
      'apng.enc.quant.16667', 'apng.enc.quant.33333', 'apng.enc.quant.42857',
      'apng.enc.quant.655345000', 'apng.enc.quant.655355000']),

    # ⑭ 最优分数的往返读数越 U32 时不再明拒：0xFFFFFFFF µs 会被写成 4295/1，
    #    产出一个自己读不回来的文件（读侧那条明拒是 §232 的同一族）。
    ('ae_sb_u32_guard',
     "    when rt > (4294967295 as I64):\n        return -1",
     "    when rt > (4295000000 as I64):\n        return -1",
     ['apng.enc.delay']),

    # ⑮ num_plays 一律写 0：APNG 的「播一次」与「无限」两格被并成一格。
    ('ae_plays_always0',
     "    let plays: I32 = 0\n    when v.loop_count != HUB_VIDEO_LOOP_UNDECLARED:\n        plays = v.loop_count as I32",
     "    let plays: I32 = 0\n    when v.loop_count == 4294967294:\n        plays = v.loop_count as I32",
     ['vp_3f_2x2_plays2.rt.loop', 'vp_2f_5x4_pil.rt.loop']),

    # ⑯ fcTL 占号后不推进：紧随其后的 fdAT 与它同号 ⇒ 解码器按序号判废整段。
    #    症状不是「报错」而是「编出来的文件自己读不回来」⇒ 整组 rt 格变红。
    ('ae_seqn_no_advance',
     "                png_put_u32be(fctl, 0, seqn as U32)\n                seqn = seqn + 1",
     "                png_put_u32be(fctl, 0, seqn as U32)\n                seqn = seqn + 0",
     ['.rt.']),

    # ⑰ 编码器自报滤波标记为 Sub 而数据按 None 写：解码器按另一套公式还原像素。
    #    ★这一条**只**在 rt.px 上红 —— 逐像素比对是拿两份「同一套错误公式」的读数
    #    互看，解档那侧看不见；能看见它的是「编出去再解回来」和外部裁判。
    ('enc_filter_marker_wrong',
     "            hub_ptr_write_u8(hub_ptr_add(raw, y * (w * ch + 1)), 0)\n"
     "            hub_memcpy(hub_ptr_add(raw, y * (w * ch + 1) + 1), px, (w * ch) as U64)",
     "            hub_ptr_write_u8(hub_ptr_add(raw, y * (w * ch + 1)), 2)\n"
     "            hub_memcpy(hub_ptr_add(raw, y * (w * ch + 1) + 1), px, (w * ch) as U64)",
     ['vp_2f_4x3.rt.px', 'vp_3f_2x2_plays2.rt.px', 'vp_1f_2x2.rt.px',
      'vp_3f_8x8_rgba.rt.px', 'vp_2f_3x2_gray.rt.px', 'vp_2f_5x4_pil.rt.px']),

    # ⑱ 越 U32 µs 从明拒改成钳位：`vp_rej_delayover` 的 65535/1 s 换算成
    #    65535000000 µs，钳位后元数据被悄悄改写、像素面却全对（§232 那一族）。
    ('ad_clamp_not_reject',
     "    when us > (4294967295 as I64):\n        return -1",
     "    when us > (4294967295 as I64):\n        return 2147483647",
     ['apng.rej.vp_rej_delayover']),
]

BAK = SRC + '.apnginj.bak'


def _restore():
    if os.path.exists(BAK):
        with open(BAK, 'rb') as f:
            data = f.read()
        with open(SRC, 'wb') as f:
            f.write(data)
        os.remove(BAK)


def _on_signal(signum, frame):
    _restore()
    sys.exit(130)


def run_gate(timeout=240):
    try:
        r = subprocess.run(['./bin/bshost', GATE, '--run'], cwd=ROOT,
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
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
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

    ok = bad = nomatch = gaps = 0
    cur = open(SRC, encoding='utf-8').read()
    with open(BAK, 'wb') as f:
        f.write(cur.encode('utf-8'))
    try:
        for name, old, new, expect in INJECTIONS:
            if cur.count(old) != 1:
                nomatch += 1
                print('  [模式未命中] %-28s 出现 %d 次' % (name, cur.count(old)))
                continue
            # §421：写盘必须 newline=''（Windows 文本模式否则会把 \n 翻成 \r\n）
            open(SRC, 'w', encoding='utf-8', newline='').write(cur.replace(old, new, 1))
            st, red = run_gate()
            open(SRC, 'w', encoding='utf-8', newline='').write(cur)
            if st in ('compile', 'kill'):
                nomatch += 1
                print('  [%s] %-28s 红=%d' % (st, name, len(red)))
                continue
            if probe:
                print('  [探测] %-28s 总红 %d 条' % (name, len(red)))
                for r in red[:30]:
                    print('        %s' % r)
                continue
            if not expect:
                # 声明式缺口：必须**不红**。红了就是有人替它补了背书 ⇒ 要求复核。
                if red:
                    bad += 1
                    print('  [缺口已闭合] %-22s ★请把这条转成正常注入：%s'
                          % (name, red[:2]))
                else:
                    gaps += 1
                    print('  [缺口] %-28s 无格子背书（账本已记）' % name)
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
    if probe:
        return 0
    print('\n注入 %d 条：承重 %d，声明式缺口 %d，不承重 %d，未命中 %d'
          % (len(INJECTIONS), ok, gaps, bad, nomatch))
    return 0 if bad == 0 and nomatch == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
