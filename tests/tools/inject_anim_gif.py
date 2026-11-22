#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
§259 反向注入：把**动画 GIF** 编解码的各一处语义改坏，验证
`tests/cases/anim_gif.bs` 的判线确实承重。

规矩与 inject_apng.py 同一套（那里已写全）：一条注入只破坏一个判据；
`expect == []` 是**声明式缺口** —— 注入必须不红，红了要求复核；
被别处兜住的**过度确定**不收录（收了就是把同一个事实数两遍）。

本批覆盖（★=声明式缺口，注入必须**不红**）：
  读侧（解）：
    ① NETSCAPE 的环数字段是**首遍之外的重复次数**（IR 口径要 +1）；
    ② 环数 0 = 无限，不是「播一次」；
    ③ 图文控制的透明标志位；
    ④ 厘秒 → 微秒的 ×10000 精确换算；
    ⑤ 最小码长区间 2..8；
    ⑥★ 索引越出调色板 —— 这条在本仓**没有格子**（见注入处的说明）；
    ⑦ 全画幅判决（原点 + 尺寸两条一起）；
    ⑨ 交织行的行映射；
    ⑩ 版本号在册（87a / 9a，别的版本不收）；
    ⑪ 局部/全局调色板的项数 1<<(n+1)。
  写侧（编）：
    ⑫ 微秒 → 厘秒的四舍五入；
    ⑬ 厘秒上界 65535 的**判前先拒**；
    ⑭ 「没说」与「播一次」不互相冒充（UNDECLARED ⇒ 不写扩展）；
    ⑮ 环数 = 总遍数 − 1 的换算；
    ⑯ loop_count==1 明确拒；
    ⑰ 行步长判据。

★两条**收进来过又删掉**的注入，记在这里而不是装作没写过：
  · 零帧放行（`nf == 0` 那条腿）—— 拿掉后 `gif.rej.vg_rej_noframes` 仍绿：
    下游 `hub_video_create` 造不出「0 帧且落地成功」的视图，`frame_count != nf`
    那一句把它兜住了。这是**过度确定**（同一件事两处判），不是缺口。
  · 通道数与格式不符（`ch == 3 && format != RGB` 那条腿）—— 拿掉后
    `gif.enc.ch` 仍绿：夹具给的是「2 通道 + RGB」，由 `ch != 3 && ch != 4`
    那一条先拦。同上。

@usage: python3 tests/tools/inject_anim_gif.py --probe
@usage: python3 tests/tools/inject_anim_gif.py
@related: tests/cases/anim_gif.bs, L4-domain/codec/video/anim_gif.bs, tests/tools/inject_apng.py
"""
import atexit
import os
import signal
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'L4-domain/codec/video/anim_gif.bs')
BASE = os.path.join(ROOT, 'tests/data/anim_gif_inject_base.bs')
GATE = os.path.join(ROOT, 'tests/cases/anim_gif.bs')
GBASE = os.path.join(ROOT, 'tests/data/anim_gif_gate_base.bs')

INJECTIONS = [
    # ① 环数不再 +1：NETSCAPE 的字段被当成「总遍数」，播 3 遍的片子读成播 2 遍。
    ('ns_loop_offby1',
     "    when raw != 0:\n        agif_put(meta, AGIF_M_LOOP, raw + 1)",
     "    when raw != 0:\n        agif_put(meta, AGIF_M_LOOP, raw)",
     ['vg_3f_2x2_loop2.loop', 'vg_2f_lct_3x2.loop', 'vg_3f_2x2_loop2.rt.loop']),

    # ② 环数 0 被读成「播一次」：无限循环的片子全变单遍，而编码侧「播一次」那一格
    #    是明确拒 ⇒ 往返整组判据一起塌（这一条同时替 T-VID-GIF-LOOP1 那块政策背书）。
    ('ns_raw_zero_as_once',
     "    agif_put(meta, AGIF_M_LOOP, 0)\n    when raw != 0:",
     "    agif_put(meta, AGIF_M_LOOP, 0)\n    when raw >= 0:",
     ['vg_2f_4x3.loop', 'vg_2f_ilv_8x8.loop', 'vg_4f_disp_4x4.loop',
      'vg_5f_1x1.loop', 'vg_4f_64x64.loop',
      'vg_2f_4x3.rt.', 'vg_4f_64x64.rt.']),

    # ③ 透明标志位恒 0：声明了透明的片子被解成不透明 ⇒ 通道数从 4 掉到 3。
    #    ★只有 `.ch` 那一格红：像素面按 3 通道比，两边都是同一个色表读数，
    #    通道数是读数的一部分这件事必须由它自己的一格来说（§232 那一族）。
    ('gce_trans_off',
     "                gce_tr = gp & 1",
     "                gce_tr = 0",
     ['vg_2f_4x2_trans.ch']),

    # ④ 厘秒 → 微秒乘错倍数（少三个 0）：每一帧的时长都错，像素面全对。
    ('dly_scale',
     "        hub_video_set_delay(v, i as U32, (agif_get(fr, AGIF_F_DLY) * 10000) as U32)",
     "        hub_video_set_delay(v, i as U32, (agif_get(fr, AGIF_F_DLY) * 1000) as U32)",
     ['.dly', 'gif.enc.quant.33333', 'gif.enc.quant.40000',
      'gif.enc.round.35000', 'gif.enc.exact.655350000']),

    # ⑤ 最小码长判据整条拿掉（规范的合法区间是 2..8）。
    #    `vg_rej_badidx` 现在只坏索引、mcs=2 合法 ⇒ 这一条只应红在 badmcs 上。
    ('mcs_leg_off',
     "    when mcs < 2 || mcs > 8:",
     "    when mcs < 0:",
     ['gif.rej.vg_rej_badmcs']),

    # ⑥ 索引上界整条拿掉：`vg_rej_badidx` 是「表 2 项、mcs=2 合法、索引 2/3 越界」，
    #    于是这一条守卫是唯一拦截者（旧夹具的 mcs 也是 1，一直由 ⑤ 替它当证人）。
    ('idx_leg_off',
     "            when ix >= tn:                                # 索引越出调色板\n                return -1",
     "            when ix < 0:                                # 索引越出调色板\n                return -1",
     ['gif.rej.vg_rej_badidx']),

    # ⑦ 全画幅判决整条拿掉（原点 + 尺寸两条一起 —— 只拿一条会被另一条兜住，
    #    那是**过度确定**，不算格子不承重）。
    ('subrect_both_off',
     "        when agif_get(fr, AGIF_F_X) != 0 || agif_get(fr, AGIF_F_Y) != 0:\n"
     "            bad = 1\n"
     "            break\n"
     "        when agif_get(fr, AGIF_F_W) != cw || agif_get(fr, AGIF_F_H) != chh:\n"
     "            bad = 1\n"
     "            break",
     "        when agif_get(fr, AGIF_F_X) < 0:\n"
     "            bad = 1\n"
     "            break\n"
     "        when agif_get(fr, AGIF_F_W) < 0:\n"
     "            bad = 1\n"
     "            break",
     ['gif.rej.vg_rej_subrect']),

    # ⑨ 交织行的行映射退化成顺序行。
    ('ilv_rowmap_off',
     "    gif_rowmap(rowof, h, agif_get(fr, AGIF_F_ILV))",
     "    gif_rowmap(rowof, h, 0)",
     ['vg_2f_ilv_8x8.px']),

    # ⑩ 版本号 87a 换成 85a：不在册的版本被收下来，在册的那张反倒被拒。
    ('ver_register_wrong',
     "    when ver != 55 && ver != 57:",
     "    when ver != 53 && ver != 57:",
     ['gif.rej.vg_rej_magic']),

    # ⑪ 调色板项数少一半：1<<(n+1) 写成 1<<n ⇒ 局部表那张夹具整组读不回来。
    ('lct_bits_off',
     "    let ln: I32 = 1 << ((ip & 7) + 1)",
     "    let ln: I32 = 1 << (ip & 7)",
     ['vg_2f_lct_3x2.']),

    # ⑫ 微秒 → 厘秒退化成截断：35000 µs（3.5 厘秒）从 40000 掉到 30000。
    #    ★这一格是反向注入**逼出来**的：原先只有 33333（余数 .33，两种口径都往下）
    #    时，这条注入全卷不红。
    ('enc_cs_trunc',
     "        let cs: I32 = (us + 5000) / 10000",
     "        let cs: I32 = us / 10000",
     ['gif.enc.round.35000']),

    # ⑬ 厘秒上界让 65536 通过：边界外侧那一格（655360000 µs）本该拒，如今放行。
    #    ★同样是被逼出来的：原先夹具放在 700000000 µs，上界挪一格没人看得见。
    ('enc_cs_cap',
     "        when cs > 65535:                                  # u16 装不下 ⇒ 整段拒",
     "        when cs > 65536:                                  # u16 装不下 ⇒ 整段拒",
     ['gif.enc.delay']),

    # ⑭ 「没说」也写扩展：环数字段被写成 u16 截断后的 65534（= 65535 遍），
    #     与「没说」这一格并成一格。
    ('enc_loop_always_write',
     "    when v.loop_count != HUB_VIDEO_LOOP_UNDECLARED:",
     "    when v.loop_count != 4294967294:",
     ['vg_2f_4x2_trans.rt.loop', 'vg_1f_2x2.rt.loop']),

    # ⑮ 环数 = 总遍数 − 1 的换算少一格。
    ('enc_loop_minus1_off',
     "            raw = (v.loop_count as I32) - 1           # 首遍之外的重复次数",
     "            raw = (v.loop_count as I32) - 2           # 首遍之外的重复次数",
     ['vg_3f_2x2_loop2.rt.loop']),

    # ⑯ 「恰好播一次」那一格被填上：拿环数 0（=无限）冒充播一次。
    #    ★红的不是它自己那一格那么多：环数 0 是**无限**，读回来是 0，
    #    于是所有拿 loop_count=1 走往返的 rt 格一起塌。
    ('enc_loop1_accepted',
     "    when v.loop_count == 1:                               # 见上面那段 ★\n        return slice_create(1, 0)",
     "    when v.loop_count == 0:                               # 见上面那段 ★\n        return slice_create(1, 0)",
     ['gif.enc.loop1', 'vg_2f_4x3.rt.', 'vg_4f_64x64.rt.',
      'gif.enc.quant.', 'gif.enc.round.', 'gif.enc.exact.']),

    # ⑰ 行步长判据放宽成下界：步长偏大的视图会被按紧凑布局读，逐帧串位。
    ('enc_stride_off',
     "    when (v.row_stride as I32) != w * ch:",
     "    when (v.row_stride as I32) < w * ch:",
     ['gif.enc.stride']),
]

BAK = SRC + '.agifinj.bak'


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


def run_gate(timeout=240):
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
                for r in red[:30]:
                    print('        %s' % r)
                continue
            if not expect:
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
        if open(SRC, 'rb').read() != cur.encode('utf-8'):
            print('!! 还原失败：%s 与运行前内存原件字节不一致，立刻停手' % SRC, flush=True)
            raise SystemExit(3)
    if probe:
        return 0
    print('\n注入 %d 条：承重 %d，声明式缺口 %d，不承重 %d，未命中 %d'
          % (len(INJECTIONS), ok, gaps, bad, nomatch))
    return 0 if bad == 0 and nomatch == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
