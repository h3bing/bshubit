#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
§236 反向注入：把 JPEG **顺序算术编码器（SOF9）** 的各一处语义改坏，
验证 `tests/cases/jpeg_arith_enc.bs` 的判线确实承重。

本批专打算术写侧与「解旧夹具」不共享的几条规则：
  ① QM 输出里待发零计数 zc 发完必须清零（不清零会重复发同一批 00，
     外部 djpeg 报 `extraneous bytes before marker 0xd9`）；
  ② 待发 0xFF 栈 sc 发完必须清零；
  ③ DC 幅值类别足够大时 dc_context 要 +8；
  ④ AC 幅值类别用 K（默认 5）分 189/217 两组上下文；
  ⑤ 块尾 EOB 决策不能省；
  ⑥ DAC 的 DC 上阈值 U 写错（默认 L=0/U=1）；
  ⑦ MPS 且 a>=0x8000 时不更新状态、不重归一化（IJG 的无条件返回）；
  ⑧ finish_pass 的最终溢出分支不能省；
  ⑨ 12-bit 的 SOF9 precision 字节必须写 12（写 8 会让外部 djpeg 按 8-bit
     解释同一批系数，门禁的 `.depth` / 像素 / `.sof9` 应同时变红）；
  ⑩~⑭ 算术档的**重启**（§238）：终止本段算术码 / 发 RSTn / 复位 QM 状态 /
     复位条件化统计 / 复位 DC 预测与 dc_context —— 五处少一处，码流就与
     解码器从那个重启点起分道扬镳（症状是「整张图错」而不是「报错」）。
  ⑮~⑱ 渐进**算术**（SOF10，§239）：DAC 必须在 SOS **之前** / 每道扫描都要
     重置 QM 状态 / 每道扫描末尾都要终止本段算术码 / AC 扫描走**真实网格**
     而不是补全网格。
  ⑲~㉒ 渐进算术的**逐次逼近精化**（§240，`j_enc_pal=1`）：DC 精化那一位 /
     AC 精化的「新非零」标志 / 首扫的**点变换** / DC 精化扫描**不该有 DAC**。
  ㉓~㉕ 渐进算术的**重启**（§241）：DRI 段的值 / 每道扫描**重置**重启计数 /
     DRI 段本身（缺了它，解码器按「无重启」解释，标记就落在错的地方）。

@usage: python3 tests/tools/inject_jpeg_arith_enc.py --probe
@usage: python3 tests/tools/inject_jpeg_arith_enc.py
@related: tests/cases/jpeg_arith_enc.bs, L4-domain/codec/image/jpeg.bs
"""
import atexit
import os
import signal
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'L4-domain/codec/image/jpeg.bs')
BASE = os.path.join(ROOT, 'tests/data/jpeg_inject_base.bs')
GATE = os.path.join(ROOT, 'tests/cases/jpeg_arith_enc.bs')
GBASE = os.path.join(ROOT, 'tests/data/jpeg_arith_enc_gate_base.bs')

INJECTIONS = [
    # ① zc 发完不清零：每遇到一次 pending 零就又重发同一批 00。
    ('ae_zc_reset',
     "                                zc = 0\n"
     "                            j_ae_emit(out, buffer)",
     "                                zc = zc\n"
     "                            j_ae_emit(out, buffer)",
     ['ae.live.c23_s0', 'ae.live.c23_s1', 'ae.live.c23_s3',
      'ae.live.c23_s4', 'ae.live.checker', 'ae.live.g12_grad',
      'ae.live.rst_g12', 'ae.live.prog_g', 'ae.live.apal_c420',
      'ae.live.apal_c23', 'ae.live.rst_prog_c']),

    # ② sc 发完不清零：待发 0xFF 栈会重复输出。
    ('ae_sc_reset',
     "                        sc = 0\n"
     "                    buffer = (temp & 0xFF) as I32",
     "                        sc = sc\n"
     "                    buffer = (temp & 0xFF) as I32",
     ['ae.live.c23_s2', 'ae.live.c23_s3', 'ae.live.r16_s1',
      'ae.live.g31', 'ae.live.checker', 'ae.live.g12_grad',
      'ae.live.g12_check', 'ae.live.c12_s0', 'ae.live.c12_s1',
      'ae.live.c12_s2', 'ae.live.c12_s3', 'ae.live.c12_s4',
      'ae.live.rst_g', 'ae.live.rst_c', 'ae.live.rst_g12',
      'ae.live.prog_g12', 'ae.live.prog_c420', 'ae.live.prog_c422',
      'ae.live.prog_c444', 'ae.live.prog_c23', 'ae.live.apal_g12',
      'ae.live.apal_c23', 'ae.live.rst_prog_g', 'ae.live.rst_prog_c']),

    # ③ 大 DC 差分的 dc_context 不再升到 12/16。
    ('ae_dc_ctx_hi',
     "            when m > hi:\n"
     "                ptr_write_i32(ctxp, ptr_read_i32(ctxp) + 8)",
     "            when m > hi:\n"
     "                ptr_write_i32(ctxp, ptr_read_i32(ctxp) + 0)",
     ['ae.live.c23_s0', 'ae.live.c23_s1', 'ae.live.c23_s2',
      'ae.live.c23_s3', 'ae.live.c23_s4', 'ae.live.g16',
      'ae.live.g31', 'ae.live.prog_g', 'ae.live.prog_c23',
      'ae.live.apal_g', 'ae.live.apal_c23']),

    # ④ 无视 K，所有幅值类别都挤进 189 那组（注意：单纯把 `<=` 写成 `>` 只是
    #    交换两组的**标签**，两组初态相同 ⇒ 输出逐字节不变，是**对称操作**，
    #    不是承重注入；必须破坏「按 k 分组」这件事本身）。
    ('ae_ac_k_ignore',
     "                let ack: I32 = ptr_read_i32(hub_ptr_add(b, JAB_K + act * 4))\n"
     "                when k <= ack:\n"
     "                    st = hub_ptr_add(acst, 189)\n"
     "                else:\n"
     "                    st = hub_ptr_add(acst, 217)",
     "                let ack: I32 = ptr_read_i32(hub_ptr_add(b, JAB_K + act * 4))\n"
     "                when k <= 1000:\n"
     "                    st = hub_ptr_add(acst, 189)\n"
     "                else:\n"
     "                    st = hub_ptr_add(acst, 217)",
     ['ae.live.c23_s0', 'ae.live.c23_s1', 'ae.live.c23_s2',
      'ae.live.c23_s3', 'ae.live.c23_s4', 'ae.live.r16_s1',
      'ae.live.r16_s1b', 'ae.live.r16_s3', 'ae.live.g16',
      'ae.live.g31', 'ae.live.checker', 'ae.live.mix',
      'ae.live.g12_grad', 'ae.live.g12_check', 'ae.live.c12_s0',
      'ae.live.c12_s1', 'ae.live.c12_s2', 'ae.live.c12_s3',
      'ae.live.c12_s4', 'ae.live.rst_g', 'ae.live.rst_c',
      'ae.live.rst_g12', 'ae.live.prog_g', 'ae.live.prog_g12',
      'ae.live.prog_c420', 'ae.live.prog_c422', 'ae.live.prog_c444',
      'ae.live.prog_c23', 'ae.live.apal_g', 'ae.live.apal_g12',
      'ae.live.apal_c420', 'ae.live.apal_c23', 'ae.live.rst_prog_g',
      'ae.live.rst_prog_c', 'ae.live.rst_prog_p1']),

    # ⑤ 块尾 EOB 决策整条省掉（块尾全零时解码器会继续读幅度位）。
    # ★模式钉在 `j_ae_eob` 那**一处**出处上（§240：EOB 判据曾被写在两处 ——
    #   AC 段与 AC 精化段各一份 —— 模式便出现两次、这条注入被**静默跳过**；
    #   合并成一处后模式重新唯一，注入的语义不变）。
    ('ae_eob_skip',
     "    when k <= se:\n"
     "        let st2: Ptr = hub_ptr_add(acst, 3 * (k - 1))\n"
     "        j_ae_encode(b, out, tab, st2, 1)",
     "    when k <= 0:\n"
     "        let st2: Ptr = hub_ptr_add(acst, 3 * (k - 1))\n"
     "        j_ae_encode(b, out, tab, st2, 1)",
     ['ae.live.c23_s0', 'ae.live.c23_s1', 'ae.live.c23_s2',
      'ae.live.c23_s3', 'ae.live.c23_s4', 'ae.live.r16_s1',
      'ae.live.r16_s1b', 'ae.live.r16_s3', 'ae.live.g16',
      'ae.live.g31', 'ae.live.mix', 'ae.live.g12_grad',
      'ae.live.g12_check', 'ae.live.c12_s0', 'ae.live.c12_s1',
      'ae.live.c12_s2', 'ae.live.c12_s3', 'ae.live.c12_s4',
      'ae.live.rst_g', 'ae.live.rst_c', 'ae.live.rst_g12',
      'ae.live.prog_g', 'ae.live.prog_g12', 'ae.live.prog_c420',
      'ae.live.prog_c422', 'ae.live.prog_c444', 'ae.live.prog_c23',
      'ae.live.apal_g', 'ae.live.apal_g12', 'ae.live.apal_c420',
      'ae.live.apal_c23', 'ae.live.rst_prog_g', 'ae.live.rst_prog_c',
      'ae.live.rst_prog_p1']),

    # ⑥ DAC 的 DC 上阈值 U 由 1 写成 0（头与编码器上下文不再一致）。
    ('ae_dac_u',
     "        when nf == 1:\n"
     "            j_w16(out, 6)\n"
     "            slice_wbyte(out, 0x00)\n"
     "            slice_wbyte(out, 0x10)\n"
     "            slice_wbyte(out, 0x10)\n"
     "            slice_wbyte(out, 0x05)",
     "        when nf == 1:\n"
     "            j_w16(out, 6)\n"
     "            slice_wbyte(out, 0x00)\n"
     "            slice_wbyte(out, 0x00)\n"
     "            slice_wbyte(out, 0x10)\n"
     "            slice_wbyte(out, 0x05)",
     ['ae.live.g16.bytes', 'ae.live.g31.bytes', 'ae.live.checker.bytes',
      'ae.live.mix.bytes', 'ae.live.g12_grad', 'ae.live.g12_check',
      'ae.live.rst_g', 'ae.live.rst_g12']),

    # ⑦ MPS 且 a>=0x8000 的 IJG 无条件返回被拿掉：状态被更新、还多走重归一化。
    ('ae_mps_early',
     "        when a >= 0x8000:\n"
     "            ptr_write_i64(hub_ptr_add(b, JAB_AR + JAA_A), a)",
     "        when a >= 0x100000:\n"
     "            ptr_write_i64(hub_ptr_add(b, JAB_AR + JAA_A), a)",
     ['ae.live.c23_s0', 'ae.live.c23_s1', 'ae.live.c23_s2',
      'ae.live.c23_s3', 'ae.live.c23_s4', 'ae.live.r16_s1',
      'ae.live.r16_s1b', 'ae.live.r16_s3', 'ae.live.g16',
      'ae.live.g31', 'ae.live.checker', 'ae.live.mix',
      'ae.live.g12_grad', 'ae.live.g12_check', 'ae.live.c12_s0',
      'ae.live.c12_s1', 'ae.live.c12_s2', 'ae.live.c12_s3',
      'ae.live.c12_s4', 'ae.live.rst_g', 'ae.live.rst_c',
      'ae.live.rst_g12', 'ae.live.prog_g', 'ae.live.prog_g12',
      'ae.live.prog_c420', 'ae.live.prog_c422', 'ae.live.prog_c444',
      'ae.live.prog_c23', 'ae.live.apal_g', 'ae.live.apal_g12',
      'ae.live.apal_c420', 'ae.live.apal_c23', 'ae.live.rst_prog_g',
      'ae.live.rst_prog_c', 'ae.live.rst_prog_p1']),

    # ⑨ 12-bit 顺序算术的 SOF9 precision 写成 8：熵流仍按 12-bit 编，
    #    解码器却按 8-bit 解释 —— 只打 12-bit 档，8-bit 档不受影响。
    ('ae_sof_prec',
     "    when bps == 2:\n"
     "        slice_wbyte(out, 12)   # precision = 12",
     "    when bps == 2:\n"
     "        slice_wbyte(out, 8)    # precision = 12",
     ['ae.live.g12_grad.bytes', 'ae.live.g12_check.bytes', 'ae.live.c12_s0.bytes',
      'ae.live.c12_s1.bytes', 'ae.live.c12_s2.bytes', 'ae.live.c12_s3.bytes',
      'ae.live.c12_s4.bytes', 'ae.live.rst_g12']),

    # ㉓ DRI 段里写的间隔**不是**编码时用的那个数（解码器按 DRI 划区间，
    #     数值一错 ⇒ 标记与解码器的期望错开 ⇒ 从那一点起整条错位）。
    ('aprog_rst_dri_value',
     "    let dri: I32 = j_enc_dri\n"
     "    when dri < 0:\n"
     "        dri = 0\n"
     "    when dri > 0:\n"
     "        slice_wbyte(out, 0xFF)\n"
     "        slice_wbyte(out, J_DRI)\n"
     "        j_w16(out, 4)\n"
     "        j_w16(out, dri)",
     "    let dri: I32 = j_enc_dri\n"
     "    when dri < 0:\n"
     "        dri = 0\n"
     "    when dri > 0:\n"
     "        slice_wbyte(out, 0xFF)\n"
     "        slice_wbyte(out, J_DRI)\n"
     "        j_w16(out, 4)\n"
     "        j_w16(out, dri + 1)",
     ['ae.live.rst_prog_g', 'ae.live.rst_prog_c', 'ae.live.rst_prog_p1']),

    # ㉔ 每道扫描**不重置**重启计数（T.81 §B.1.2.2：每道扫描的标记编号从 RST0
    #     重来）—— 不重置则编号一路数到底、间隔也跨扫描累积。
    ('aprog_rst_no_scan_reset',
     "    j_ae_start(ae)\n    j_rst_scan()\n    let dmy: I32 = 0",
     "    j_ae_start(ae)\n    let dmy: I32 = 0",
     ['ae.live.rst_prog_g', 'ae.live.rst_prog_c', 'ae.live.rst_prog_p1']),

    # ㉕ **不写 DRI 段**（解码器按「无重启」解释 ⇒ 标记全落在错的地方）。
    # ★模式要**唯一**：「写 DRI 段」这件事在源里有**三处**（顺序基线 /
    #   哈夫曼渐进 / 算术渐进）—— 模式带上算术渐进那处的**上一行注释**
    #   才唯一（否则判「出现 3 次」而整条跳过）。
    ('aprog_rst_dri_missing',
     "    let dri: I32 = j_enc_dri\n"
     "    when dri < 0:\n"
     "        dri = 0\n"
     "    when dri > 0:\n"
     "        slice_wbyte(out, 0xFF)\n"
     "        slice_wbyte(out, J_DRI)\n"
     "        j_w16(out, 4)\n"
     "        j_w16(out, dri)",
     "    let dri: I32 = j_enc_dri\n"
     "    when dri < 0:\n"
     "        dri = 0\n"
     "    when dri > 0:\n"
     "        slice_wbyte(out, 0xFF)\n"
     "        slice_wbyte(out, 0xFF)",
     ['ae.live.rst_prog_g', 'ae.live.rst_prog_c', 'ae.live.rst_prog_p1']),

    # ⑲ DC 精化那一位发 0（IJG `encode_mcu_DC_refine`：发 DC 系数的 Al 那一位）。
    ('apal_dc_ref_bit',
     "    j_ae_encode(b, out, tab, fixed, (v >> al) & 1)",
     "    j_ae_encode(b, out, tab, fixed, 0)",
     ['ae.live.apal_g', 'ae.live.apal_g12', 'ae.live.apal_c420',
      'ae.live.apal_c23', 'ae.live.rst_prog_p1']),

    # ⑳ AC 精化的「新变成非零」标志发错（应是 1）。
    ('apal_ac_ref_newflag',
     "                    j_ae_encode(b, out, tab, hub_ptr_add(st, 1), 1)\n                    when v > 0:",
     "                    j_ae_encode(b, out, tab, hub_ptr_add(st, 1), 0)\n                    when v > 0:",
     ['ae.live.apal_g', 'ae.live.apal_g12', 'ae.live.apal_c420',
      'ae.live.apal_c23', 'ae.live.rst_prog_p1']),

    # ㉑ 首扫的**点变换**不做（DC 不 `>> al` ⇒ 首扫与精化对不上）。
    ('apal_dc_point_transform',
     "    let dcv: I32 = dc >> al\n",
     "    let dcv: I32 = dc\n",
     ['ae.live.apal_g', 'ae.live.apal_g12', 'ae.live.apal_c420',
      'ae.live.apal_c23', 'ae.live.rst_prog_p1']),

    # ㉒ DC 精化扫描**不该有 DAC**（IJG `emit_dac` 的规则）—— 给它加一份。
    ('apal_dc_refine_dac',
     "        when nf == 1:\n            j_w_sos_prog(out, 1, 1, 0, 0, 0, 0, 1, 0)",
     "        when nf == 1:\n"
     "            slice_wbyte(out, 0xFF)\n"
     "            slice_wbyte(out, J_DAC)\n"
     "            j_w16(out, 4)\n"
     "            slice_wbyte(out, 0x00)\n"
     "            slice_wbyte(out, 0x10)\n"
     "            j_w_sos_prog(out, 1, 1, 0, 0, 0, 0, 1, 0)",
     ['ae.live.apal_g', 'ae.live.apal_g12', 'ae.live.apal_c420',
      'ae.live.apal_c23', 'ae.live.rst_prog_p1']),

    # ⑮ DAC 写在 SOS **之后**（IJG `write_scan_header` 是先 emit_dac 再写 SOS）：
    #     条件化表是给**紧随其后那道扫描**用的，写在之后就串到下一道扫描去了。
    ('aprog_dac_after_sos',
     "        slice_wbyte(out, 0xFF)\n"
     "        slice_wbyte(out, J_DAC)\n"
     "        j_w16(out, 4)\n"
     "        slice_wbyte(out, 0x00)\n"
     "        slice_wbyte(out, 0x10)\n"
     "        j_w_sos_prog(out, 1, 1, 0, 0, 0, 0, 0, al1)",
     "        j_w_sos_prog(out, 1, 1, 0, 0, 0, 0, 0, al1)\n"
     "        slice_wbyte(out, 0xFF)\n"
     "        slice_wbyte(out, J_DAC)\n"
     "        j_w16(out, 4)\n"
     "        slice_wbyte(out, 0x00)\n"
     "        slice_wbyte(out, 0x10)",
     ['ae.live.prog_g', 'ae.live.prog_g12', 'ae.live.prog_c420',
      'ae.live.prog_c422', 'ae.live.prog_c444', 'ae.live.apal_g',
      'ae.live.apal_g12', 'ae.live.rst_prog_g', 'ae.live.rst_prog_p1']),

    # ⑯ AC 扫描**不重置** QM 状态（IJG `start_pass` 每道扫描都重置：
    #     扫描之间是**独立**的码段，不是同一条算术码流）。
    ('aprog_no_scan_reset',
     "            j_w_sos_prog(out, 1, 1, 0, 0, 1, 63, 0, al1)\n            j_ae_start(ae)\n",
     "            j_w_sos_prog(out, 1, 1, 0, 0, 1, 63, 0, al1)\n",
     ['ae.live.prog_g', 'ae.live.prog_g12', 'ae.live.prog_c420',
      'ae.live.prog_c422', 'ae.live.prog_c444', 'ae.live.prog_c23',
      'ae.live.apal_g', 'ae.live.apal_g12', 'ae.live.apal_c420',
      'ae.live.apal_c23', 'ae.live.rst_prog_g', 'ae.live.rst_prog_c',
      'ae.live.rst_prog_p1']),

    # ⑰ DC 扫描末尾**不终止**本段算术码（少一次 finish_pass ⇒ 下一道扫描
    #     的起点与解码器差好几个字节）。
    ('aprog_no_dc_finish',
     "        dmy = dmy + 1\n    j_ae_finish(ae, out)\n",
     "        dmy = dmy + 1\n",
     ['ae.live.prog_g', 'ae.live.prog_g12', 'ae.live.prog_c420',
      'ae.live.prog_c422', 'ae.live.prog_c444', 'ae.live.prog_c23',
      'ae.live.apal_g', 'ae.live.apal_g12', 'ae.live.apal_c420',
      'ae.live.apal_c23', 'ae.live.rst_prog_g', 'ae.live.rst_prog_c',
      'ae.live.rst_prog_p1']),

    # ⑱ AC 扫描走**补全网格**而不是真实网格（解码端 `j_scan` 的非交错扫描
    #     按组件**真实**块网格读，多读一块就整条错位）。
    ('aprog_ac_padded_grid',
     "            let ay: I32 = 0\n            loop:\n                when ay >= nbyh:",
     "            let ay: I32 = 0\n            loop:\n                when ay >= pbyh:",
     ['ae.live.prog_g', 'ae.live.prog_g12', 'ae.live.prog_c420',
      'ae.live.prog_c422', 'ae.live.prog_c444', 'ae.live.prog_c23',
      'ae.live.apal_c23', 'ae.live.rst_prog_c']),

    # ⑩ 重启时不终止本段算术码（少了 T.81 D.1.8 的「编码终止」）。
    ('ae_rst_no_finish',
     "    # \u2460 \u7ec8\u6b62\u672c\u6bb5\u7b97\u672f\u7801\n    j_ae_finish(ae, out)\n",
     "",
     ['ae.live.rst_g', 'ae.live.rst_c', 'ae.live.rst_g12',
      'ae.live.rst_prog_g', 'ae.live.rst_prog_c', 'ae.live.rst_prog_p1']),

    # \u246b \u91cd\u542f\u65f6\u4e0d\u53d1 RSTn \u6807\u8bb0\u3002
    ('ae_rst_no_marker',
     "    j_ae_emit(out, 0xFF)\n    j_ae_emit(out, J_RST0 + (j_rst_k % 8))\n",
     "",
     ['ae.live.rst_g', 'ae.live.rst_c', 'ae.live.rst_g12',
      'ae.live.rst_prog_g', 'ae.live.rst_prog_c', 'ae.live.rst_prog_p1']),

    # \u246c \u91cd\u542f\u65f6\u4e0d\u590d\u4f4d QM \u72b6\u6001\uff08a/c/ct\uff09\u3002
    ('ae_rst_no_qm_reset',
     "    ptr_write_i64(hub_ptr_add(ae, JAB_AR + JAA_A), 65536)\n"
     "    ptr_write_i64(hub_ptr_add(ae, JAB_AR + JAA_C), 0)\n"
     "    ptr_write_i32(hub_ptr_add(ae, JAB_AR + JAA_CT), 11)\n",
     "",
     ['ae.live.rst_g', 'ae.live.rst_c', 'ae.live.rst_g12',
      'ae.live.rst_prog_g', 'ae.live.rst_prog_c', 'ae.live.rst_prog_p1']),

    # \u246d \u91cd\u542f\u65f6\u4e0d\u6e05\u6761\u4ef6\u5316\u72b6\u6001\uff08DC/AC \u72b6\u6001\u8868\uff09\u3002
    ('ae_rst_no_stats',
     "    ptr_memset(hub_ptr_add(ae, JAB_DCST), 0, (16 * JA_STAT_DC) as U64)\n"
     "    ptr_memset(hub_ptr_add(ae, JAB_ACST), 0, (16 * JA_STAT_AC) as U64)\n",
     "",
     ['ae.live.rst_g', 'ae.live.rst_c', 'ae.live.rst_g12',
      'ae.live.rst_prog_g', 'ae.live.rst_prog_c', 'ae.live.rst_prog_p1']),

    # \u246e \u91cd\u542f\u65f6\u4e0d\u590d\u4f4d DC \u9884\u6d4b\u503c\u4e0e dc_context\u3002
    ('ae_rst_no_dcpred',
     "        ptr_write_i32(hub_ptr_add(ae, JAB_LAST + q * 4), 0)\n"
     "        ptr_write_i32(hub_ptr_add(ae, JAB_DCC + q * 4), 0)\n",
     "",
     ['ae.live.rst_g', 'ae.live.rst_c', 'ae.live.rst_g12',
      'ae.live.rst_prog_g', 'ae.live.rst_prog_c', 'ae.live.rst_prog_p1']),

    # \u2467 finish_pass \u7684\u6700\u7ec8\u6ea2\u51fa\u5206\u652f\u88ab\u7981\u7528\u3002
    ('ae_finish_overflow',
     "    when (c & 0xF8000000) != 0:",
     "    when (c & 0x0) != 0:",
     ['ae.live.c23_s2.bytes', 'ae.live.mix.bytes', 'ae.live.g12_check',
      'ae.live.apal_g', 'ae.live.apal_g12', 'ae.live.rst_prog_g',
      'ae.live.rst_prog_c', 'ae.live.rst_prog_p1']),
]

BAK = SRC + '.aeinj.bak'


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
