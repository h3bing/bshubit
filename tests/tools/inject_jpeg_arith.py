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

判定口径：期望格**逐条**核对（漏红 = 不承重），族外新红算「意外附带」也判失败。

@usage: python3 tests/tools/inject_jpeg_arith.py            # 跑注入
@usage: python3 tests/tools/inject_jpeg_arith.py --probe    # 只报红集（首次标定期用）
@related: tests/cases/jpeg.bs, L4-domain/codec/image/jpeg.bs,
          tests/tools/jpeg_arith_ref.py（造夹具与金标）
"""
import os
import subprocess
import sys

ROOT = '/root/bshubit'
SRC = os.path.join(ROOT, 'L4-domain/codec/image/jpeg.bs')
BASE = os.path.join(ROOT, 'tests/data/jpeg_inject_base.bs')
GATE = os.path.join(ROOT, 'tests/cases/jpeg.bs')
GBASE = os.path.join(ROOT, 'tests/data/jpeg_gate_inject_base.bs')

# 每条注入的红格族：算术档的 5 张夹具（`arith_*`）。
# ④ 只有 32×24 的 4:2:0 档有虚拟块，故只红 `arith_grad`。
ARITH = ['arith_gray.jpg', 'arith_grad.jpg', 'arith_check.jpg',
         'arith_noise.jpg', 'arith_flat.jpg']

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
     cells(ARITH, 'decode') + UNITS_LINES),

    # ② DC 符号扩展去掉（-183 当成 65353）
    ('arith_dc_signed',
     "    let dcv: I32 = ptr_read_i32(dlast)\n"
     "    when dcv > 32767:\n"
     "        dcv = dcv - 65536",
     "    let dcv: I32 = ptr_read_i32(dlast)",
     cells(ARITH, 'maxdiff') + cells(ARITH, 'over')),

    # ③ 忽略 DAC：把 DC 条件化阈值写死成 L=16/U=16（真 IJG 档给的是 0/1）
    ('arith_dac_ignore',
     "                    j_xs(x, X_ARITH_L + idx, val & 15)\n"
     "                    j_xs(x, X_ARITH_U + idx, val >> 4)",
     "                    j_xs(x, X_ARITH_L + idx, 16)\n"
     "                    j_xs(x, X_ARITH_U + idx, 16)",
     cells(ARITH, 'maxdiff') + cells(ARITH, 'over')),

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
     cells(['arith_grad.jpg'], 'decode') + UNITS_LINES),

    # ⑤ 算术读器 ct 初值 -16 → 0（死循环）
    ('arith_ct_init',
     "    ptr_write_i32(hub_ptr_add(b, JAB_AR + JAA_CT), -16)",
     "    ptr_write_i32(hub_ptr_add(b, JAB_AR + JAA_CT), 0)",
     []),
]


# 门禁正常跑只要 ~3s（§230 实测 2.8s）；180s 是 60 倍余量。
# 注入⑤是**故意**的死循环 ⇒ 那一条本来就要等满这个超时。
def run_gate(timeout=180):
    try:
        r = subprocess.run(['./bin/bshost', GATE, '--run'], cwd=ROOT,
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
        os.remove(BAK)


def _on_signal(signum, frame):
    _restore()
    sys.exit(130)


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
            open(SRC, 'w', encoding='utf-8').write(cur.replace(old, new, 1))
            st, red = run_gate()
            open(SRC, 'w', encoding='utf-8').write(cur)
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
        open(SRC, 'w', encoding='utf-8').write(cur)
    if probe:
        return 0
    print('\n注入 %d 条：承重 %d，不承重 %d，未命中 %d'
          % (len(INJECTIONS), ok, bad, nomatch))
    return 0 if bad == 0 and nomatch == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
