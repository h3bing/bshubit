#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
§230 反向注入：把 JPEG **算术编码（SOF9）**那套实现各改坏一次，验证
`tests/cases/jpeg.bs` 的 `arith_*` 判线确实**承重**。规则与 inject_jpeg_dqt /
inject_jpeg_enc12 / inject_jpeg_exif 同套：基线必须绿，每条注入必须
**在期望的那一格**红。

为什么这批值得单列：算术解码是**另一整套**熵解码（QM-coder），与哈夫曼
**不共享任何一行**。而它最典型的失败形态是「**解出来是噪声且不报错**」——
那种错连「门禁红不红」都测不出来（红的是别的东西）。
本批注入专门打**四类最隐蔽的错**，每一条都对应本轮实际踩过的坑：

  ①`arith_tab_stride`  状态机表的**写入步长**从 i*4 退回 i（字节偏移）。
      每项是 I32（4 字节），按字节偏移写 ⇒ 114 次写**互相覆盖** ⇒ 表被压成
      「各表项首字节的序列」⇒ 状态机整个走错 ⇒ 解出噪声。
      ★这是本轮**最难查**的一条：**源码看着完全正常**，只有把运行期内存与
      源码逐字节对拍才现形（见 §230 三①）。
  ②`arith_dc_signed`  DC 的**符号扩展**去掉（把 -183 当 65353 用）⇒
      整幅图偏 1920 级。
  ③`arith_dac_ignore`  **忽略 DAC 段**、把条件化阈值写死成 L=16/U=16 ⇒
      DC 条件类别判反 ⇒ 状态选错 ⇒ 解出噪声。
      ★真 IJG 产的档 DAC 给的是 L=0/U=1（= IJG 默认值），但**读法**必须照
      IJG `jdmarker.c:get_dac`（每项 2 字节）—— 读错布局就得到 16/16。
  ④`arith_virtual_huff` 虚拟块（越出该组件真实网格的那些）退回走
      **哈夫曼** `j_blk_base` ⇒ 算术帧的虚拟块用哈夫曼码字去解 ⇒ 位流错位。
      ★只有 32×24 的 4:2:0 档有虚拟块，故期望红格只含 `arith_grad`。
  ⑤`arith_ct_init`     算术读器的 `ct` 初值从 -16 退回 0 ⇒ 归一化循环
      「a < 0x8000 就 a <<= 1」在 a=0 时**永远出不来** ⇒ 死循环（门禁超时）。

§231（渐进算术 SOF10）那一族的六条：

  ⑥`arith_seq_combined` 顺序算术（SOF9）的扫描**只解 DC 不解 AC**。
      ★★这条**专门守 §231 第四节那条教训**：顺序算术的**一道**扫描是
      **DC + AC 合解**的（IJG 顺序版 `decode_mcu` 一趟做完 DC 再做 AC），
      **不是**「DC first 扫描」；渐进算术的 DC 扫描才是 Ss=0 **Se=0**。
      第一版把 §230 **已验证**的顺序路径整体重写成「四路分派」时，
      顺序档的 AC 整段没解 ⇒ max|Δ| 从 1 变成 255（图像只剩 DC 那一层），
      而症状像「算术的 AC 路径没实现」，**极具误导性** ⇒ 本轮为此白查了
      一轮。判据必须**当场抓住**它。
  ⑦`arith_prog_al`   渐进算术的 `<< Al` 缩放去掉（系数不按逐次逼近的低位左移）。
  ⑧`arith_fixbin`    符号位的固定概率状态**逐扫描复位**（IJG 是**跨扫描存活**的：
      `jinit_arith_decoder` 里置一次，`start_pass_arith_decoder` 不复位它）。
  ⑨`arith_prog_disp`  SOF10 不再置 X_PROG（渐进算术的帧结构分支被摘掉）。
  ⑩`arith_dc_ref`    DC 精化（DC refine）改成空转。
  ⑪`arith_restart`   算术档的重启改用**哈夫曼**那个 `j_br_restart`
      （它复位的是**哈夫曼位读器**，对算术码流**无效**）。

判定口径：期望格**逐条**核对（漏红 = 不承重），族外新红算「意外附带」也判失败。

@usage: python3 tests/tools/inject_jpeg_arith.py            # 跑注入
@usage: python3 tests/tools/inject_jpeg_arith.py --probe    # 只报红集（首次标定期用）
@related: tests/cases/jpeg.bs, L4-domain/codec/image/jpeg.bs,
          tests/tools/jpeg_arith_ref.py（造夹具与金标）
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'L4-domain/codec/image/jpeg.bs')
BASE = os.path.join(ROOT, 'tests/data/jpeg_inject_base.bs')
GATE = os.path.join(ROOT, 'tests/cases/jpeg.bs')
GBASE = os.path.join(ROOT, 'tests/data/jpeg_gate_inject_base.bs')

# 每条注入的红格族：算术档的 5 张夹具（`arith_*`）。
# ④ 只有 32×24 的 4:2:0 档有虚拟块，故只红 `arith_grad`。
ARITH = ['arith_gray.jpg', 'arith_grad.jpg', 'arith_check.jpg',
         'arith_noise.jpg', 'arith_flat.jpg']
# §231 渐进算术族 + 带 DRI 的算术档
PROG = ['arithp_gray.jpg', 'arithp_grad.jpg', 'arithp_flat.jpg']
RST = ['arith_rst.jpg']

# 判线数守线（两条）：decode 失败 ⇒ 少跑格 ⇒ 绊线必红。
# 它们是**声明过**的附带（不是「族外新红」）。
UNITS_LINES = ['判线数', 'jpeg.units']


def cells(names, suffix):
    return ['%s.%s' % (n, suffix) for n in names]


INJECTIONS = [
    # ① 状态机表写入步长：i*4 → i（字节偏移）
    ('arith_tab_stride',
     "    ptr_write_i32(hub_ptr_add(t, 0), 1511850369)",
     "    ptr_write_i32(hub_ptr_add(t, 0), 1511850369)\n"
     "    ptr_write_i32(hub_ptr_add(t, 1), 629539342)",
     cells(ARITH, 'decode') + cells(PROG, 'decode') + cells(RST, 'decode') + UNITS_LINES),

    # ② DC 符号扩展去掉（-183 当成 65353）
    ('arith_dc_signed',
     "            ptr_write_i32(hub_ptr_add(blk, 0), j_s16((dcv << al) & 0xFFFF))",
     "            ptr_write_i32(hub_ptr_add(blk, 0), dcv)",
     cells(ARITH, 'maxdiff') + cells(ARITH, 'over')
     + cells(PROG, 'maxdiff') + cells(PROG, 'over')
     + cells(RST, 'maxdiff') + cells(RST, 'over')),

    # ③ 忽略 DAC：把 DC 条件化阈值写死成 L=16/U=16（真 IJG 档给的是 0/1）
    ('arith_dac_ignore',
     "                    j_xs(x, X_ARITH_L + idx, val & 15)\n"
     "                    j_xs(x, X_ARITH_U + idx, val >> 4)",
     "                    j_xs(x, X_ARITH_L + idx, 16)\n"
     "                    j_xs(x, X_ARITH_U + idx, 16)",
     cells(ARITH, 'maxdiff') + cells(ARITH, 'over')
     + cells(PROG, 'maxdiff') + cells(PROG, 'over')
     + cells(RST, 'maxdiff') + cells(RST, 'over')),

    # ④ 虚拟块退回走哈夫曼
    ('arith_virtual_huff',
     "                            ptr_memset(blk, 0, 256)\n"
     "                            rc = j_one_block(br, data, n, blk, zt, ptr_read_i32(hub_ptr_add(sdc, k * 4)), ptr_read_i32(hub_ptr_add(sac, k * 4)), pred, eob, ci, ss, se, ah, al, baseline, hminc, hmaxc, hvalp, hsym, ab)",
     "                            when baseline != 0:\n"
     "                                rc = j_blk_base(br, data, n, blk, zt, ptr_read_i32(hub_ptr_add(sdc, k * 4)), ptr_read_i32(hub_ptr_add(sac, k * 4)), pred, ci, hminc, hmaxc, hvalp, hsym)\n"
     "                                when rc != 0:\n"
     "                                    break\n"
     "                            else:\n"
     "                                ptr_memset(blk, 0, 256)\n"
     "                                rc = j_one_block(br, data, n, blk, zt, ptr_read_i32(hub_ptr_add(sdc, k * 4)), ptr_read_i32(hub_ptr_add(sac, k * 4)), pred, eob, ci, ss, se, ah, al, baseline, hminc, hmaxc, hvalp, hsym, ab)\n"
     "                                when rc != 0:\n"
     "                                    break",
     cells(['arith_grad.jpg', 'arith_rst.jpg'], 'decode') + UNITS_LINES),

    # ⑤ 算术读器 ct 初值 -16 → 0（死循环）
    ('arith_ct_init',
     "    #   （a=0 本身是对的：IJG 的 `entropy->a = 0; entropy->c = 0;` 就是这么起的。）\n"
     "    ptr_write_i32(hub_ptr_add(b, JAB_AR + JAA_CT), -16)",
     "    #   （a=0 本身是对的：IJG 的 `entropy->a = 0; entropy->c = 0;` 就是这么起的。）\n"
     "    ptr_write_i32(hub_ptr_add(b, JAB_AR + JAA_CT), 0)",
     []),

    # ⑥ 顺序算术（SOF9）的那一道扫描**只解 DC 不解 AC**
    #   （§231 第四节那条教训的守门注入）
    ('arith_seq_combined',
     "            when se > 0:\n"
     "                return j_aa_ac(bun, tab, hub_ptr_add(bun, JAB_ACST + actr * JA_STAT_AC), hub_ptr_add(bun, JAB_FIX), blk, zt, 1, se, ack, al, data, n)\n"
     "            return 0",
     "            return 0",
     cells(ARITH, 'maxdiff') + cells(ARITH, 'over')
     + cells(RST, 'maxdiff') + cells(RST, 'over')),

    # ⑦ 渐进算术的 << Al 缩放去掉
    ('arith_prog_al',
     "            ptr_write_i32(hub_ptr_add(blk, 0), j_s16((dcv << al) & 0xFFFF))",
     "            ptr_write_i32(hub_ptr_add(blk, 0), j_s16(dcv & 0xFFFF))",
     cells(PROG, 'maxdiff') + cells(PROG, 'over')),

    # ⑧ 符号位的固定概率状态**逐扫描复位**（IJG 是跨扫描存活的）
    ('arith_fixbin',
     "                ptr_write_u8(hub_ptr_add(ab, JAB_FIX), (j_xg(x, X_ARITH_FIX) & 255) as U8)",
     "                ptr_write_u8(hub_ptr_add(ab, JAB_FIX), 0 as U8)",
     cells(ARITH, 'maxdiff') + cells(ARITH, 'over')
     + cells(PROG, 'maxdiff') + cells(PROG, 'over') + cells(PROG, 'decode')
     + cells(RST, 'maxdiff') + cells(RST, 'over') + cells(RST, 'decode')
     + UNITS_LINES),

    # ⑨ SOF10 不再置 X_PROG（渐进算术的帧结构分支被摘掉）
    ('arith_prog_disp',
     "            when mk == J_SOF10:\n"
     "                j_xs(x, X_PROG, 1)\n"
     "                j_xs(x, X_ARITH, 1)",
     "            when mk == J_SOF10:\n"
     "                j_xs(x, X_ARITH, 1)",
     cells(PROG, 'decode') + UNITS_LINES),

    # ⑩ DC 精化（DC refine）改成空转
    ('arith_dc_ref',
     "    when j_aa_dec(bun, tab, fixed, data, n) != 0:\n"
     "        let cur: I32 = ptr_read_i32(hub_ptr_add(blk, 0))\n"
     "        ptr_write_i32(hub_ptr_add(blk, 0), j_s16(cur | (1 << al)))",
     "    let cur0: I32 = ptr_read_i32(hub_ptr_add(blk, 0))\n"
     "    ptr_write_i32(hub_ptr_add(blk, 0), j_s16(cur0 | (1 << (al + 8))))",
     cells(PROG, 'maxdiff') + cells(PROG, 'over')),

    # ⑪ 算术档的重启改用**哈夫曼**那个 j_br_restart（对算术码流无效）
    ('arith_restart',
     "                j_aa_restart(ab, data, n)",
     "                j_br_restart(br, data, n)",
     cells(RST, 'maxdiff') + cells(RST, 'over')),
]


# 门禁正常跑只要 ~3s（§230 实测 2.8s）；180s 是 60 倍余量。
# 注入⑤是**故意**的死循环 ⇒ 那一条本来就要等满这个超时。
def run_gate(timeout=180):
    try:
        r = subprocess.run(['./bin/bshost', os.path.relpath(GATE, ROOT), '--run'], cwd=ROOT,
                           capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 'kill', []
    out = (r.stdout + r.stderr).decode('utf-8', 'replace')
    if '编译错误' in out or '错误 (' in out:
        return 'compile', []
    red = [l.strip()[:70] for l in out.splitlines() if ' ok=0' in l or l.startswith('!! ')]
    return ('red', red) if (red or r.returncode != 0) else ('ok', red)


import atexit
import signal

# ★★**崩溃安全**：本工具会**就地改写** `jpeg.bs`。若中途被 kill（Ctrl-C /
#   超时 / OOM），`finally` 里的还原**不会执行** ⇒ 源文件就**带着注入的缺陷**
#   留在仓里 —— 本轮真踩过：`pkill` 掉工具后，`ct` 初值被留成了 `0`
#   （注入⑤的值），而注入⑤的期望恰恰是**死循环** ⇒ 之后每次跑门禁都挂，
#   症状与「算术功能坏了」一模一样，排查成本极高。
#   ⇒ 这里用「**先把原文件另存为备份**」+ `atexit` + 信号处理，三重保险：
#   无论怎么退出，退出时都会把原文件还原。
BAK = SRC + '.arithext.bak'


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
                # ⑤ 是**故意**的死循环 ⇒ 期望就是 kill
                if name == 'arith_ct_init' and st == 'kill':
                    ok += 1
                    print('  [承重] %-28s 期望：门禁超时（死循环）' % name)
                else:
                    nomatch += 1
                    print('  [%s] %s 红=%d' % (st, name, len(red)))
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
                print('  [承重] %-28s 期望格红 %d 条（总红 %d）' % (name, len(hit), len(red)))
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
