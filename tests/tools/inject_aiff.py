#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
§261 反向注入：把 AIFF 编解码器的**一处**语义改坏，验证 `tests/cases/aiff.bs`
的判线确实承重。

两个源文件（这是本案与往常不同的一处）：
  · `L4-domain/codec/audio/aiff.bs` —— 本案的实现；
  · `L4-domain/media/hub_audio.bs` —— `.slen` 那六格钉的是**构造层**的缺陷
    （`hub_audio_empty` 把样本切片 `len` 留成 0），它不归 aiff.bs 管。
    动 `hub_audio.bs` 会波及 `audio`（wav）等别的门禁 —— **本工具只跑 aiff 一案**，
    所以那一族的红集只看 aiff 的格子；跨案影响由收尾的全量 `run.sh` 负责（§13 收尾）。

规矩与 inject_video_ximg.py 同一套：一条注入只破坏一处语义；模式必须**恰好一次**
命中；红集必须**恰好等于**登记集（族外新红算失败）；`expect == []` 是**声明式缺口**
—— 注入必须不红，红了要求复核。

★`expect == []` 两条不是凑数：
  · `comm_size_min_relaxed` —— 把「COMM 至少 18 字节」放宽到 8 之后**仍然全绿**，
    因为 `r_commshort` 那张的率落在了 ANNO 块的字节上，**率守卫**把它二次兜住了。
    两条守卫指向同一张拒档 ⇒ 单靠这条注入不能证明前一条承重；照实记名，不假装承重。
  · `ext_rate_upper_clamp` —— 夹具集里没有任何一片的率 ≥ 2^21，所以上界从 30 收到
    20 量不出来（这一族的分辨力上限写在夹具集上，不是判据上）。

★★第一轮探针量出**门禁自己**少了一格：`form_len_off_by_five` 只红 `enc.live.stale`
一条（逐字节比对的聚合数），而 `enc.formlen` / `enc.aref.formlen` 纹丝不动 —— 那两格
读的是**入库金标文件**，判的是「金标自洽」，写手算错长度归它们不着。于是在 `enc_live8k`
补了两格活体具名读数（`enc8k.formlen` / `enc8k.ssndsize`，8k 那档不入库、只看现场），
判线数 204 → 206。聚合格与具名格不是重复：前者保证「现场==金标」，后者保证
「金标==真值」，两截合起来才把 FORM 长度这类**没有本地读手**的字段接上判线。

@usage: python3 tests/tools/inject_aiff.py --probe
@usage: python3 tests/tools/inject_aiff.py
@related: tests/cases/aiff.bs, L4-domain/codec/audio/aiff.bs, L4-domain/media/hub_audio.bs
"""
import atexit
import os
import signal
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'L4-domain/codec/audio/aiff.bs')
BASE = os.path.join(ROOT, 'tests/data/aiff_inject_base.bs')
SRC2 = os.path.join(ROOT, 'L4-domain/media/hub_audio.bs')
BASE2 = os.path.join(ROOT, 'tests/data/hub_audio_inject_base.bs')
GATE = os.path.join(ROOT, 'tests/cases/aiff.bs')
GBASE = os.path.join(ROOT, 'tests/data/aiff_gate_base.bs')

# ★「崩溃」是这一族判据的**合法证据形式**：撤掉越界守卫之后，门禁不是「某个数读错」，
#   而是**进程当场段错误**（实测 exit 139 + core dumped，bug.md §265）。它在判线表上
#   表现为「一格都没打出来」——若把它记成「不承重」就说反了：那条守卫承的是**命**。
CRASH = '!crash'

INJECTIONS = [
    # ① 奇数长度块不补那个零字节：合法文件被读成坏文件（**假拒**，红整族 a16_extra）
    ('pad_skip_dropped',
     "        off = off + 8 + csize + (csize & 1)",
     "        off = off + 8 + csize",
     ['a16_extra.'], None),

    # ② 采样率写回硬编码：只有**率不等于 44100** 的片子才露形 ——
    #    a24_mono 的率恰好是 44100，它这一族天然不红（夹具取值刻意避开同值，见
    #    make_aiff_fixtures.py 的注释；这一格是「同值巧合」的活样本）。
    #    实测 8 条：七张正档里六张 + 两条活体解码读数。
    ('rate_hardcoded_44100',
     "    let a: HubAudio = hub_audio_empty(sr, ch, frames)",
     "    let a: HubAudio = hub_audio_empty(44100, ch, frames)",
     ['a8_mono.sr', 'a16_stereo.sr', 'a32_stereo.sr', 'a16_extra.sr', 'a16_writ.sr',
      'a16_ch4.sr', 'enc.rt.sr', 'enc8k.sr'], None),

    # ③ extended 解码时忘了剥 mantissa 的显式整数位 ⇒ 算术移位把负数当成正数读。
    #    比②更狠：率**全部**读出杂数（22050→5666 等，一半不到原值），八条率格齐红。
    ('ext_rate_keeps_sign_bit',
     "    let hib: I32 = hi & 2147483647",
     "    let hib: I32 = hi",
     ['a8_mono.sr', 'a16_stereo.sr', 'a24_mono.sr', 'a32_stereo.sr', 'a16_extra.sr',
      'a16_writ.sr', 'a16_ch4.sr', 'enc.rt.sr', 'enc8k.sr'], None),

    # ④ 8-bit 退回「无符号、零点在 128」的 WAV 口径（AIFF 的 8 位档是**有符号补码**）。
    #    ★2026-10-31：§274 把口径订正过来了，这条注入的**方向也跟着反了** —— 旧代码按
    #    `(v-128)/128` 读，注入是「去掉 -128」；现在代码自己补符号扩展（`when v8 >= 128`），
    #    注入改成「让补符号那一判永假」（u8 最大 255，判 `>= 256` 恒不成立）。
    #    名字按**缺陷方向**取，故由 `bps8_treated_signed` 改成 `_unsigned`：旧名描述的
    #    是订正前那条缺陷，留着会指向相反的事实。
    ('bps8_treated_unsigned',
     "            when v8 >= 128:",
     "            when v8 >= 256:",
     ['a8_mono.q', 'a8_mono.bits'], None),

    # ⑤ 24-bit 忘了二进制补码的符号扩展
    ('bps24_no_sign_extend',
     "                    when v24 >= 8388608:\n                        v24 = v24 - 16777216",
     "                    when v24 >= 8388608:\n                        v24 = v24",
     ['a24_mono.q', 'a24_mono.bits'], None),

    # ⑥ 帧数不对照 SSND 声明长度（r_liessnd 那条谎就无人管）—— 精确单例
    ('ssnd_length_unchecked',
     "    when needb > (ssnd_len as I64):",
     "    when needb > (ssnd_len as I64) * 4:",
     ['rej.liessnd'], None),

    # ⑦ 放宽 COMM 最小长度：被率守卫二次兜住 ⇒ 声明式缺口（见文件头 ★）
    ('comm_size_min_relaxed',
     "    when comm_size < 18:",
     "    when comm_size < 8:",
     [], None),

    # ⑧ 率的上界从 2^31 收到 2^21：夹具集没有那片领土 ⇒ 声明式缺口
    ('ext_rate_upper_clamp',
     "    when pw < 0 || pw > 30:",
     "    when pw < 0 || pw > 20:",
     [], None),

    # ⑨ FORM 长度字段写回 total-3：本仓自己的解手不读它（它读块表），所以照得出它的
    #    是**活体那两格**（8k 那档的具名读数 + 48k 那档的逐字节比对）。入库金标的
    #    `enc.formlen` 天然不动 —— 它判的是「金标自洽」，不判写手（见 §文件头 ★★）。
    ('form_len_off_by_five',
     "    aiff_w32be(hub_ptr_add(p, 4), total - 8)",
     "    aiff_w32be(hub_ptr_add(p, 4), total - 3)",
     ['enc.live.stale', 'enc8k.formlen', 'enc4.live.stale'], None),

    # ⑩ SSND 的 offset 字段不再校验：非零率的那张被静默接受
    ('ssnd_offset_ignored',
     "    when aiff_r32be(hub_ptr_add(data, ssnd_hdr + 8)) != 0:",
     "    when aiff_r32be(hub_ptr_add(data, ssnd_hdr + 8)) < 0:",
     ['rej.ssndoff'], None),

    # ⑪ 量化退回「×（满幅-1）后向零截断」：每个非零样本偏 1。
    #    ★2026-10-28（bug.md §263）这一族**搬到共享定义处**了：公式此前在 wav 与 aiff
    #    各写一遍、写成两个答案，故 mutation 现在打在 `hub_audio.bs` 上（SRC2）——
    #    一处改动同时影响两支编码器，这正是「收成一处」想要的效果。
    #    ★2026-10-31：口径合并后 `hub_audio_q16` 只剩一行委托，公式搬进
    #    `hub_audio_qscale`；且尺子已经参数化（`scale`），单改一行再也复现不出
    #    「×32767 + 截断」这个**历史上的合成形状** ⇒ 这里一次改一整块（尺子与取整方向），
    #    仍然是「一个缺陷形状、一条注入」，红集也照旧。
    ('quant_truncate_32767',
     "    let x: F64 = (fv as F64) * (scale as F64)\n"
     "    let sv: I64 = 0\n"
     "    when x >= 0.0:\n        sv = (x + 0.5) as I64\n    else:\n        sv = (x - 0.5) as I64",
     "    let x: F64 = (fv as F64) * ((scale - 1) as F64)\n"
     "    let sv: I64 = 0\n"
     "    when x >= 0.0:\n        sv = x as I64\n    else:\n        sv = x as I64",
     ['enc.live.stale', 'enc.rt.px', 'enc4.live.stale',
      'enc8k.s0', 'enc8k.s1', 'enc8k.s2', 'enc8k.s3', 'enc8k.s4',
      'enc8k.s5', 'enc8k.s6', 'enc8k.s7'], SRC2),

    # ⑫ 构造层：`hub_audio_empty` 不把样本区长度写进 len（本案 `.slen` 六格的目标）。
    #     实测 35 条 —— 六格 `.slen` 是**正面**证据，剩下 29 条是级联：编码侧的守卫
    #     `wneed > a.samples.len` 从此一律成立 ⇒ 现场编码交出空切片 ⇒ `enc.live.*`、
    #     `enc.rt.*`、`enc8k.*` 三族一起塌。「一个没人读的字段」原来撑着整条活体链。
    ('audio_samples_len_left_zero',
     "    sl.len = n as U32",
     "    sl.len = 0 as U32",
     ['.slen', 'enc.live', 'enc.rt.', 'enc8k.', 'enc4.live'], SRC2),

    # ⑬ 声道上限撤掉（只留下限）：r_chmax 那张被静默接受。
    #    ★SSND 给足完整一帧 ⇒ 「帧数对不上样本区」那条守卫**不会**替它顶包，
    #      所以这一族的红集只有 `rej.chmax` 一格（§265 在 wav 侧同一手法）。
    ('channels_cap_absent',
     "    when ch < 1 || ch > HUB_AUDIO_MAX_CH:\n        return null",
     "    when ch < 1:\n        return null",
     ['rej.chmax'], None),

    # ⑭ 块走查不判「游标为负」：修前实测 **core dump**（§265 同族缺陷在第二支 codec
    #    上第二次复发）。这一条的红集是「进程没活着」，不是某个数读错。
    #    ★它是这一族**唯一**的拦截者 —— 见下一条：块长度对照缓冲尾那半条守卫其实**冗余**。
    ('chunk_cursor_sign_unchecked',
     "        when off < 0 || off + 8 > n:\n            return null",
     "        when off + 8 > n:\n            return null",
     [CRASH], None),

    # ⑮ 块长度不再对照缓冲尾（只留「csize 为负」）。
    #    ★实测**全绿** —— 不是判据漏了，是这半条守卫**逻辑冗余**：正而不过界的 csize
    #      把 off 加出缓冲后，下一轮循环入口的 `off + 8 > n` 交出**同一个** null；
    #      大到把 I32 加绕的 csize 则先被 `csize < 0` 那半条拦下。两条路径的**结论**
    #      一模一样，撤掉它改变不了任何可见行为。照实登记为声明式缺口（expect=[]），
    #      不为了让它「承重」去造一张恰好绕过入口守卫的假 SSND 夹具 —— 那是在给
    #      一条不改变结果的守卫编造地位。它的真实价值是**纵深防御**：入口守卫若被
    #      后来的改动挪动，这条还站着。
    ('chunk_size_unchecked',
     "        when csize < 0 || off + 8 + csize > n:",
     "        when csize < 0:",
     [], None),
]

PAIRS = [(SRC, BASE), (SRC2, BASE2)]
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


def run_gate(timeout=300):
    try:
        r = subprocess.run(['./bin/bshost', os.path.relpath(GATE, ROOT), '--run'], cwd=ROOT,
                           capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 'crash', []
    out = (r.stdout + r.stderr).decode('utf-8', 'replace')
    if '编译错误' in out or '错误 (' in out:
        return 'compile', []
    red = [l.strip()[:90] for l in out.splitlines() if ' ok=0' in l]
    if r.returncode != 0 and not red:
        # 非零退出**且一条判线都没印出来** ⇒ 死在打表之前（段错误 / 核心转储）
        return 'crash', []
    return ('red', red) if red else ('ok', red)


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
    if open(GATE, encoding='utf-8').read() != open(GBASE, encoding='utf-8').read():
        print('!! 门禁基件不一致')
        return 2
    st, red = run_gate()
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
                print('  [模式未命中] %-28s 出现 %d 次' % (name, cur[path].count(old)))
                continue
            open(path, 'w', encoding='utf-8', newline='').write(cur[path].replace(old, new, 1))
            st, red = run_gate()
            open(path, 'w', encoding='utf-8', newline='').write(cur[path])
            if open(path, 'rb').read() != cur[path].encode('utf-8'):
                print('!! 还原失败：%s 与运行前内存原件字节不一致，立刻停手' % path, flush=True)
                raise SystemExit(3)
            if st == 'compile':
                nomatch += 1
                print('  [%s] %-28s 红=%d' % (st, name, len(red)))
                continue
            if st == 'crash':
                if CRASH in expect:
                    ok += 1
                    print('  [承重·崩溃] %-26s 撤掉守卫 ⇒ 进程**没活到打完判线**'
                          '（exit!=0 且零行输出）——这一条期望集登记的正是 CRASH' % name)
                elif probe:
                    print('  [探测·崩溃] %-26s 进程死掉（期望集请填 %r）' % (name, CRASH))
                else:
                    bad += 1
                    print('  [崩溃未登记] %-24s 期望集里没有 %r' % (name, CRASH))
                continue
            if probe:
                print('  [探测] %-28s 总红 %d 条' % (name, len(red)))
                for r in red[:60]:
                    print('        %s' % r)
                continue
            if expect == []:
                if red:
                    bad += 1
                    print('  [声明缺口被打破] %-14s 红=%d %s' % (name, len(red), red[:3]))
                else:
                    ok += 1
                    print('  [声明缺口] %-28s 全绿（本案照实记名，不假装承重）' % name)
                continue
            hit = [r for r in red if any(e in r for e in expect)]
            extra = [r for r in red if not any(e in r for e in expect)]
            if not red:
                bad += 1
                print('  [未变红] %s  ★这一格不承重' % name)
            elif not hit:
                bad += 1
                print('  [红了但非期望格] %-18s %s' % (name, red[:3]))
            elif extra:
                bad += 1
                print('  [族外新红] %-18s %s' % (name, extra[:3]))
            else:
                ok += 1
                print('  [承重] %-28s 期望格红 %d 条（总红 %d）'
                      % (name, len(hit), len(red)))
    finally:
        _restore()
    if probe:
        return 0
    print('\n注入 %d 条：承重/缺口 %d，不承重 %d，未命中 %d'
          % (len(INJECTIONS), ok, bad, nomatch))
    return 0 if bad == 0 and nomatch == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
