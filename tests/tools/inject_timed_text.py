#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
§269/§271 反向注入：字幕两支 codec（`srt.bs` / `vtt.bs`）与它们**共用**的语法层
（`timed_text.bs`）。

为什么一支工具改三个源件：两支 codec 的全部差异只有三个参数（`VTT_SEP`/`SRT_SEP`、
`allow_short`、`reject_amp`），其余语法算术（时间戳分段、位数上限、箭头形状、换行归一、
毫秒↔微秒换算、写出侧）都住在 `timed_text.bs` 里。打在共用层上的退化必须**两支同时红**
—— 只有分别跑 srt 与 vtt 两案才量得出「共用层退化会把两家一起带坏」，也只有两案并跑
才分得清「只有这一家特有的那一格」。所以本工具每条注入**跑两支门禁**再把红集合并
（两案格名前缀不同：`srt.`/`tt.` 与 `vtt.`，合并不会互相顶包）。

规矩与 inject_wav.py / inject_subtitle.py 同一套：一条注入只破坏一处语义；`old` 必须
**恰好一次**命中；红集必须**恰好等于**登记集（族外新红算失败）；`expect == []` 是声明式
缺口，注入必须不红。`--probe` 只量不作结论。

★本轮实测把三处**判据盲区**补成了格子（每一条都是「撤掉守卫也全绿」量出来的）：
  · 箭头五字节形状只验了字符种类、没验**哪一个字节**算数，也没验**窗外的字节**
    （新增 `tt.arrow.onedash`、`tt.arrow.outofwindow`）；
  · `STYLE`/`REGION` 与头部元数据的明拒只在「后面还跟一个空行」的夹具上验过 ——
    那个空行让撤掉明拒的那条腿也走不到文本，两解同果（新增 `vtt.reject.stylenext`、
    `vtt.reject.regionnext`、`vtt.hdr.kindtight`）。
另有两条撤了**全绿**、且原理上不可能有读数差别（⑰ 第一趟是上界估计、⑱ IR 接住了
空文本），照实登记成 `[]` —— 见各自条注。

@usage: python3 tests/tools/inject_timed_text.py --probe
@usage: python3 tests/tools/inject_timed_text.py
@related: L4-domain/codec/video/{timed_text,srt,vtt}.bs, tests/cases/{srt,vtt}.bs
"""
import atexit
import os
import signal
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'L4-domain/codec/video/srt.bs')
BASE = os.path.join(ROOT, 'tests/data/srt_inject_base.bs')
SRC2 = os.path.join(ROOT, 'L4-domain/codec/video/vtt.bs')
BASE2 = os.path.join(ROOT, 'tests/data/vtt_inject_base.bs')
SRC3 = os.path.join(ROOT, 'L4-domain/codec/video/timed_text.bs')
BASE3 = os.path.join(ROOT, 'tests/data/timed_text_inject_base.bs')
GATE = os.path.join(ROOT, 'tests/cases/srt.bs')
GBASE = os.path.join(ROOT, 'tests/data/srt_gate_base.bs')
GATE2 = os.path.join(ROOT, 'tests/cases/vtt.bs')
GBASE2 = os.path.join(ROOT, 'tests/data/vtt_gate_base.bs')

CRASH = '!crash'

INJECTIONS = [
    # ============================================================
    # 一、共用语法层（`timed_text.bs`）：打在它上面的退化应当**两支同时红**
    # ============================================================
    # ① µs 换算腿丢掉：读回来的时间轴整体缩小 1000 倍（毫秒当成微秒）
    ('ts_us_scale_dropped',
     "    ptr_write_i64(out_us, total_ms * (1000 as I64))",
     "    ptr_write_i64(out_us, total_ms)",
     [
      'srt.at.c1',
      'srt.rt.c0',
      'srt.rt.c1',
      'vtt.cr.c1',
      'tt.srt.end',
      'srt.c0.end',
      'srt.c1.end',
      'srt.at.mid',
      'srt.enc.eq',
      'vtt.at.mid',
      'srt.norm.eq',
      'tt.srt.start',
      'tt.vtt.start',
      'srt.c0.start',
      'srt.c1.start',
      'srt.at.start',
      'vtt.at.start',
      'vtt.enc.canon',
      'vtt.rt.c0.end',
      'srt.crlf.start',
      'vtt.crlf.start',
      'tt.vtt.short.ms',
      'vtt.good.c0.end',
      'vtt.good.c1.end',
      'vtt.rt.c0.start',
      'vtt.tt.dot.start',
      'vtt.tt.short.end',
      'vtt.good.c0.start',
      'vtt.good.c1.start',
      'vtt.note.tail.end',
      'vtt.tt.short.start',
      'vtt.note.leak.start',
      'vtt.enc.short.canon',
      'vtt.ident.seven.start',
      'vtt.at.c1'], SRC3),

    # ② 毫秒位数「恰好 3」松成「至少 3」
    ('ms_digits_min_not_exact',
     "    when (end - fp - 1) != 3:\n        return TT_E_FSEP",
     "    when (end - fp - 1) < 3:\n        return TT_E_FSEP",
     ['vtt.tt.ms4', 'tt.ms4digits', 'vtt.reject.ms4'], SRC3),

    # ③ 时段位数上限（1..2 位）撤掉
    ('group_allows_three_digits',
     "    when data == null || out == null || len < 1 || len > 2:\n        return TT_E_DIGIT",
     "    when data == null || out == null || len < 1:\n        return TT_E_DIGIT",
     ['tt.h3digits', 'vtt.reject.h3'], SRC3),

    # ④ 分/秒的 <60 判据松成 <=60
    ('range_allows_60',
     "        when m >= (60 as I64) || sec >= (60 as I64):\n            rc = TT_E_RANGE",
     "        when m > (60 as I64) || sec > (60 as I64):\n            rc = TT_E_RANGE",
     ['tt.min60', 'srt.reject.half'], SRC3),

    # ⑤ 箭头形状少验第二个连字符（`-X> ` 被当成 `-->`）
    ('arrow_middle_char_unchecked',
     "        when a0 == 32 && a1 == 45 && a2 == 45 && a3 == 62 && a4 == 32:",
     "        when a0 == 32 && a1 == 45 && a3 == 62 && a4 == 32:",
     ['tt.arrow.onedash'], SRC3),

    # ⑥ 箭头扫描窗口越出一字节：行窗外的空格也算进了箭头
    ('arrow_window_off_by_one',
     "        when (i + 4) >= end:",
     "        when (i + 4) > end:",
     ['tt.arrow.outofwindow'], SRC3),

    # ⑦ `<` 不再算明拒标记（T-SUB-STYLE 的「出现即拒」被改掉）
    ('mark_lt_not_rejected',
     "        when c == 60:\n            return TT_E_MARK",
     "        when c == 61:\n            return TT_E_MARK",
     ['tt.plain.lt', 'tt.plain.clean', 'srt.reject.tag', 'vtt.reject.tag'], SRC3),

    # ⑧ CRLF 只消费 CR：剩下的 LF 成一行「空行」⇒ 一块字幕被从中间劈成两块
    ('line_crlf_lf_left_behind',
     "                when (ptr_read_u8(hub_ptr_add(data, j + 1)) as I32) == 10:\n                    eol = 2",
     "                when (ptr_read_u8(hub_ptr_add(data, j + 1)) as I32) == 10:\n                    eol = 1",
     ['srt.norm', 'srt.crlf', 'vtt.crlf', 'tt.line.crlf', 'vtt.enc.crlf'], SRC3),

    # ⑨ 「谁可以省小时」这条方向写反：SRT 收短式、VTT 拒短式
    ('short_form_flag_inverted',
     "        when allow_short == false:\n            return TT_E_GROUPS",
     "        when allow_short != false:\n            return TT_E_GROUPS",
     ['vtt.tt.short', 'tt.vtt.short', 'vtt.enc.short', 'tt.srt.nochoosable'], SRC3),

    # ⑩ 写出侧毫秒进位而不是下取整（口径写在 timed_text.bs 的 §六 头注里）
    ('write_us_ceil_instead_of_floor',
     "    let total_ms: I64 = us / (1000 as I64)",
     "    let total_ms: I64 = (us + (999 as I64)) / (1000 as I64)",
     ['tt.w.max', 'srt.enc.edge', 'vtt.enc.edge'], SRC3),

    # ⑪ 写出侧可写范围上限撤掉
    ('write_us_range_gate_absent',
     "    when total_ms > TT_TS_MAX_MS:\n        return -1",
     "    when total_ms < (0 as I64):\n        return -1",
     ['tt.w.over'], SRC3),

    # ⑫ 写出侧分钟十位丢失（写成「看着合法」的错时刻）
    ('write_minute_tens_digit_lost',
     "    ptr_write_u8(hub_ptr_add(buf, 3), ((48 as I64) + (m / (10 as I64))) as U8)",
     "    ptr_write_u8(hub_ptr_add(buf, 3), (48 as I64) as U8)",
     ['vtt.w.max.eq', 'tt.w.maxbytes', 'srt.enc.edge.eq', 'vtt.enc.edge.eq'], SRC3),

    # ⑬ 序号行位数上限（1..10）撤掉
    ('digits_index_cap_ignored',
     "    when data == null || out == null || len < 1 || len > 10:\n        return TT_E_DIGIT",
     "    when data == null || out == null || len < 1:\n        return TT_E_DIGIT",
     ['tt.idx.11dig'], SRC3),

    # ============================================================
    # 二、SRT 特有
    # ============================================================
    # ⑭ 毫秒分隔符换成 `.`：SRT 从此读得动 VTT 的写法（自家 `,` 反而拒）
    ('srt_sep_becomes_dot',
     "const SRT_SEP: I32 = 44         # ',' —— 本层的毫秒分隔符，只有这一个",
     "const SRT_SEP: I32 = 46         # ',' —— 本层的毫秒分隔符，只有这一个",
     [
      'srt.c1',
      'srt.cr',
      'srt.utf8',
      'srt.norm',
      'srt.bom',
      'srt.amp',
      'srt.nonl',
      'srt.spaceLine',
      'srt.fmt',
      'srt.text',
      'srt.count',
      'srt.at.c1',
      'srt.c0.end',
      'srt.at.mid',
      'srt.enc.eq',
      'srt.c0.tlen',
      'srt.c0.toff',
      'srt.c0.text',
      'srt.noindex',
      'srt.enc.len',
      'srt.enc.cap',
      'srt.c0.start',
      'srt.c0.lines',
      'srt.c0.line0',
      'srt.c0.line1',
      'srt.at.start',
      'srt.leadzero',
      'srt.rt.count',
      'srt.reg.count',
      'srt.ok.nonnull',
      'srt.enc.edge.eq',
      'vtt.reject.comma.srtok',
      'srt.reject.dot'], SRC),

    # ⑮ 序号与块序的一致性检查整条撤掉
    ('srt_index_check_absent',
     "                when drc == TT_OK:\n"
     "                    when ptr_read_i64(hub_ptr_add(iv, 16)) != ((cue + 1) as I64):\n"
     "                        err = SR_E\n"
     "                        break\n"
     "                    stage = 1",
     "                when drc == TT_OK:\n                    stage = 1",
     ['srt.reject.idxskip'], SRC),

    # ⑯ 一致性检查基准 off-by-one：只有从 2 起编号的文件才读得回
    ('srt_index_check_off_by_one',
     "                    when ptr_read_i64(hub_ptr_add(iv, 16)) != ((cue + 1) as I64):",
     "                    when ptr_read_i64(hub_ptr_add(iv, 16)) != ((cue + 2) as I64):",
     [
      'srt.c1',
      'srt.cr',
      'srt.utf8',
      'srt.norm',
      'srt.bom',
      'srt.amp',
      'srt.nonl',
      'srt.spaceLine',
      'srt.fmt',
      'srt.text',
      'srt.count',
      'srt.at.c1',
      'srt.c0.end',
      'srt.at.mid',
      'srt.enc.eq',
      'srt.c0.tlen',
      'srt.c0.toff',
      'srt.c0.text',
      'srt.enc.len',
      'srt.enc.cap',
      'srt.c0.start',
      'srt.c0.lines',
      'srt.c0.line0',
      'srt.c0.line1',
      'srt.at.start',
      'srt.leadzero',
      'srt.rt.count',
      'srt.reg.count',
      'srt.ok.nonnull',
      'vtt.reject.comma.srtok'], SRC),

    # ⑰ 第一趟给每行少算 1 字节。★实测**全绿**：第一趟是**上界**估计 —— 序号行与时序行
    #    也各贡献一个 +1，而第二趟只在**文本行之间**补 LF ⇒ 撤掉这个上界仍在界内，
    #    对外没有任何读数差别。照实登记 `[]`，不假装修对了什么（§271）。
    ('srt_measure_drops_line_lf',
     "            tbytes = tbytes + clen + 1",
     "            tbytes = tbytes + clen",
     [], SRC),

    # ⑰b 第一趟「空行把块关掉」这一腿丢掉 ⇒ 整档只数出 1 块 ⇒ cue 容量不够，
    #     第二条 append 被 IR 按 E_CUE_FULL 拒：两趟解析分头长当场现形
    ('srt_measure_blank_not_reset',
     "        when clen == 0:\n            inblock = false",
     "        when clen == 0:\n            inblock = true",
     [
      'srt.c1',
      'srt.norm',
      'srt.fmt',
      'srt.text',
      'srt.count',
      'srt.at.c1',
      'srt.c0.end',
      'srt.at.mid',
      'srt.enc.eq',
      'srt.c0.tlen',
      'srt.c0.toff',
      'srt.c0.text',
      'srt.enc.len',
      'srt.enc.cap',
      'srt.c0.start',
      'srt.c0.lines',
      'srt.c0.line0',
      'srt.c0.line1',
      'srt.at.start',
      'srt.rt.count',
      'srt.ok.nonnull'], SRC),

    # ⑱ 「一块必须有文本行」松成「不为负」。★实测**全绿**：交 0 字节文本给
    #    `hub_subtitle_append` 会被 IR 按 `HUB_SUB_E_EMPTY_TEXT` 拒，两解都是 null ⇒
    #    API 边界上没有可判之别。这条登记的是**冗余纵深**，不是漏掉的判据（§271）。
    ('srt_empty_text_block_allowed',
     "    when tb <= 0:\n        return SR_E",
     "    when tb < 0:\n        return SR_E",
     [], SRC),

    # ⑲ SRT 也拒 `&`：把 VTT 的实体口径搬给 SRT（`A & B` 在 SRT 里是合法文本）
    ('srt_rejects_amp_too',
     "    when tt_plain(scratch, tb, false) != TT_OK:",
     "    when tt_plain(scratch, tb, true) != TT_OK:",
     ['srt.amp'], SRC),

    # ⑳ 文本行间补的 LF 无条件写 ⇒ 每条文本多一个前导换行
    ('srt_lf_written_before_first_line',
     "                    when tb > 0:\n                        ptr_write_u8(hub_ptr_add(scratch, tb), 10 as U8)",
     "                    when tb >= 0:\n                        ptr_write_u8(hub_ptr_add(scratch, tb), 10 as U8)",
     [
      'srt.rt',
      'srt.text',
      'srt.enc.eq',
      'srt.c0.tlen',
      'srt.c1.tlen',
      'srt.c1.toff',
      'srt.c0.text',
      'srt.enc.len',
      'srt.norm.eq',
      'srt.c0.lines',
      'srt.c1.lines',
      'srt.c0.line0',
      'srt.c0.line2',
      'srt.bom.tlen',
      'srt.utf8.cps',
      'srt.amp.tlen',
      'srt.norm.len',
      'srt.nonl.tlen',
      'srt.crlf.tlen',
      'srt.utf8.copy',
      'srt.utf8.bytes',
      'srt.norm.c1idx',
      'srt.spaceLine.tlen'], SRC),

    # ============================================================
    # 三、VTT 特有
    # ============================================================
    # ㉑ 毫秒分隔符换成 `,`
    ('vtt_sep_becomes_comma',
     "const VTT_SEP: I32 = 46         # '.' —— 本层的毫秒分隔符，只有这一个",
     "const VTT_SEP: I32 = 44         # '.' —— 本层的毫秒分隔符，只有这一个",
     [
      'vtt.cr',
      'vtt.good.c0',
      'vtt.good.c1',
      'vtt.note.leak',
      'vtt.ident',
      'vtt.space',
      'vtt.enc.crlf',
      'vtt.note.text',
      'vtt.note.tail',
      'vtt.enc.short',
      'vtt.w.sep',
      'vtt.at.mid',
      'vtt.rt.fmt',
      'vtt.hdr.fmt',
      'vtt.enc.len',
      'vtt.hdr.heap',
      'vtt.tt.comma',
      'vtt.w.max.eq',
      'vtt.w.dot.eq',
      'vtt.at.start',
      'vtt.note.cue',
      'vtt.note.fmt',
      'vtt.rt.count',
      'vtt.hdr.count',
      'vtt.tt.line50',
      'vtt.w.zero.eq',
      'vtt.bom.count',
      'vtt.good.text',
      'vtt.enc.canon',
      'vtt.good.count',
      'vtt.good.line1',
      'vtt.note.count',
      'vtt.tt.settings',
      'vtt.good.lines0',
      'vtt.good.lines1',
      'vtt.enc.edge.eq',
      'vtt.tt.short.end',
      'vtt.good.line0.1',
      'vtt.good.line0.0',
      'vtt.reg.rt.count',
      'vtt.tt.short.start',
      'srt.reject.dot.vttok',
      'vtt.reject.comma',
      'vtt.tt.dot',
      'vtt.tt.short',
      'vtt.at.c1',
      'vtt.reject.comma',
      'vtt.reg.count'], SRC2),

    # ㉒ VTT 不再允许省小时
    ('vtt_short_form_refused',
     "    return tt_timing_line(data, n, pos, len, VTT_SEP, true, iv, hub_ptr_add(iv, 8))",
     "    return tt_timing_line(data, n, pos, len, VTT_SEP, false, iv, hub_ptr_add(iv, 8))",
     ['vtt.enc.short'], SRC2),

    # ㉓ 文件标识只判前缀（`WEBVTTx` 也算过了）
    ('vtt_header_prefix_accepted',
     '    when tt_line_eq(hub_ptr_add(data, base), ptr_read_i32(ls), "WEBVTT" as Ptr) == false:',
     '    when tt_prefix(hub_ptr_add(data, base), ptr_read_i32(ls), "WEBVTT" as Ptr) == false:',
     ['vtt.hdr.trail', 'vtt.hdr.glued'], SRC2),

    # ㉔ NOTE 块不再跳过：注释正文被当成字幕文本收进 IR
    ('vtt_note_block_not_skipped',
     "                    when kind == TT_BLK_NOTE:\n                        skip = true",
     "                    when kind == TT_BLK_NOTE:\n                        skip = false",
     [
      'vtt.note.leak',
      'vtt.note.text',
      'vtt.note.tail',
      'vtt.note.cue',
      'vtt.note.fmt',
      'vtt.note.count'], SRC2),

    # ㉕ STYLE/REGION 不再明拒（只剩 X-TIMESTAMP-MAP 拒）
    ('vtt_style_region_accepted',
     "                        when kind != TT_BLK_CUE:\n"
     "                            err = VT_E    # STYLE / REGION / X-TIMESTAMP-MAP：明拒\n"
     "                            break",
     "                        when kind == TT_BLK_MAP:\n"
     "                            err = VT_E    # STYLE / REGION / X-TIMESTAMP-MAP：明拒\n"
     "                            break",
     ['vtt.reject.stylenext', 'vtt.reject.regionnext'], SRC2),

    # ㉖ 「WEBVTT 之后必须紧跟空行」松成永真
    ('vtt_header_blank_line_unchecked',
     "        when ptr_read_i32(ls) != 0:\n"
     "            ptr_free(ls)\n"
     "            ptr_free(caps)\n"
     "            ptr_free(iv)\n"
     "            return null",
     "        when ptr_read_i32(ls) < 0:\n"
     "            ptr_free(ls)\n"
     "            ptr_free(caps)\n"
     "            ptr_free(iv)\n"
     "            return null",
     ['vtt.hdr.kindtight'], SRC2),

    # ㉗ VTT 不再拒 `&`：字符实体原文进本体
    ('vtt_accepts_amp',
     "    when tt_plain(scratch, tb, true) != TT_OK:",
     "    when tt_plain(scratch, tb, false) != TT_OK:",
     ['vtt.reject.amp', 'vtt.reject.entity'], SRC2),
]

PAIRS = [(SRC, BASE), (SRC2, BASE2), (SRC3, BASE3), (GATE, GBASE), (GATE2, GBASE2)]
GATES = [GATE, GATE2]
BAKS = {}


def _restore():
    for path, data in BAKS.items():
        with open(path, 'wb') as f:
            f.write(data)
    _bad = [p for p, d in BAKS.items() if open(p, 'rb').read() != d]
    BAKS.clear()
    if _bad:
        print('!! 还原失败：%s 字节与备份不一致，立刻停手' % _bad, flush=True)
        os._exit(3)


def _on_signal(signum, frame):
    _restore()
    sys.exit(130)


def run_gate(gate, timeout=300):
    """单支门禁：状态 + 红集（红行带案名，两案合并后仍能分家）。"""
    try:
        r = subprocess.run(['./bin/bshost', os.path.relpath(gate, ROOT), '--run'],
                           cwd=ROOT, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 'crash', []
    out = (r.stdout + r.stderr).decode('utf-8', 'replace')
    if '编译错误' in out or '错误 (' in out:
        return 'compile', []
    red = [l.strip()[:90] for l in out.splitlines() if ' ok=0' in l]
    if r.returncode != 0 and not red:
        return 'crash', []
    return ('red', red) if red else ('ok', red)


def run_gates(timeout=300):
    """两案并跑。★合并红集而不是只取第一支：共用层退化必须两边都红。"""
    status = 'ok'
    red = []
    for gate in GATES:
        st, r = run_gate(gate, timeout)
        if st == 'compile':
            return 'compile', []
        if st == 'crash':
            status = 'crash'
        elif st == 'red' and status != 'crash':
            status = 'red'
        red.extend(r)
    return status, red


def main():
    probe = '--probe' in sys.argv
    atexit.register(_restore)
    for sig in filter(None, (signal.SIGINT, signal.SIGTERM,
                             getattr(signal, 'SIGHUP', None))):
        try:
            signal.signal(sig, _on_signal)
        except (ValueError, OSError):
            pass
    for path, base in PAIRS:
        if not os.path.exists(base):
            print('!! 缺基线件 %s' % base)
            return 2
        if open(path, encoding='utf-8').read() != open(base, encoding='utf-8').read():
            print('!! 基线不一致（%s 被改过而基件未同步）' % os.path.basename(path))
            return 2
    st, red = run_gates()
    print('基线自检：状态=%s 红=%d' % (st, len(red)))
    if st != 'ok':
        print('!! 基线不绿：%s' % red[:3])
        return 2

    ok = bad = nomatch = 0
    cur = {}
    for path, _ in PAIRS:
        cur[path] = open(path, encoding='utf-8').read()
        BAKS[path] = cur[path].encode('utf-8')
    try:
        for name, old, new, expect, target in INJECTIONS:
            path = target or SRC
            if cur[path].count(old) != 1:
                nomatch += 1
                print('  [模式未命中] %-32s 出现 %d 次' % (name, cur[path].count(old)))
                continue
            open(path, 'w', encoding='utf-8', newline='').write(cur[path].replace(old, new, 1))
            st, red = run_gates()
            open(path, 'w', encoding='utf-8', newline='').write(cur[path])
            if open(path, 'rb').read() != cur[path].encode('utf-8'):
                print('!! 还原失败：%s 与运行前内存原件字节不一致，立刻停手' % path, flush=True)
                raise SystemExit(3)
            if st == 'compile':
                nomatch += 1
                print('  [%s] %-32s 红=%d' % (st, name, len(red)))
                continue
            if st == 'crash':
                if CRASH in expect:
                    ok += 1
                    print('  [承重·崩溃] %-28s 进程没活到打完判线' % name)
                elif probe:
                    print('  [探测·崩溃] %-28s 进程死掉（期望集请填 %r）' % (name, CRASH))
                else:
                    bad += 1
                    print('  [崩溃未登记] %-26s 期望集里没有 %r' % (name, CRASH))
                continue
            if probe:
                print('  [探测] %-32s 总红 %d 条' % (name, len(red)))
                for r in red[:120]:
                    print('        %s' % r)
                continue
            if expect == []:
                if red:
                    bad += 1
                    print('  [声明缺口被打破] %-18s 红=%d %s' % (name, len(red), red[:3]))
                else:
                    ok += 1
                    print('  [声明缺口] %-32s 全绿（照实记名，不假装承重）' % name)
                continue
            hit = [r for r in red if any(e in r for e in expect)]
            extra = [r for r in red if not any(e in r for e in expect)]
            if not red:
                bad += 1
                print('  [未变红] %s  ★这一格不承重' % name)
            elif not hit:
                bad += 1
                print('  [红了但非期望格] %-22s %s' % (name, red[:3]))
            elif extra:
                bad += 1
                print('  [族外新红] %-22s %s' % (name, extra[:3]))
            else:
                ok += 1
                print('  [承重] %-32s 期望格红 %d 条（总红 %d）' % (name, len(hit), len(red)))
    finally:
        _restore()
    if probe:
        return 0
    print('\n注入 %d 条：承重/缺口 %d，不承重 %d，未命中 %d'
          % (len(INJECTIONS), ok, bad, nomatch))
    return 0 if bad == 0 and nomatch == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
