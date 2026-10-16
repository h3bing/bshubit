#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
渐进 JPEG **AC 精化扫描的编码器** —— 逐行照 libjpeg-turbo `src/jcphuff.c` 转写
（2026-10-15，bug.md §208）。

**为什么需要它**：bug.md §204/§206 留下的最后一件是「四扫描夹具（真值系数已知、
含精化）未入库」—— 因为**编码侧的形状从来没被独立验证过**：
`tests/tools/make_prog_truth.py` 里那个精化编码器是照
`jpeg_ref_pixels.py` 的 `dec_ac_ref`（一份**反推**的模型）反着写的，
而 §206 已经证明那份模型有四处形状错。**拿它造夹具、再拿夹具量它，就是循环。**

**本模块与配套的自检**：
    · 编码：`encode_ac_refine` —— 照 `encode_mcu_AC_refine` + `emit_eobrun`；
    · 解码：`tests/tools/jpeg_acref_consume.py: ac_refine_libjpeg`
      —— 照 `jdphuff.c`，是 §206 校准过的那一份；
    · 自检 `--selftest`：编码 → 解码 → **逐系数等于预期**，对多组
      （含 ZRL / 新非零 / EOB 游程 / 部分块全零）穷举。
    · **两者分别来自 libjpeg 的编码侧与解码侧**，故自检绿 = 两个方向**不是同源同错**。

**它仍然不是判据**：能编出合法档 ≠ libjpeg 认。判据是
`--selftest` 绿 **且** `make_prog_truth.py` 用它编出的档**被 Pillow 认**
（§204 写死的验收条件）。本模块只负责把「形状」这件事从反推换成照抄。

用法:
    python3 tests/tools/jpeg_acref_encode.py --selftest

@related: tests/tools/jpeg_acref_consume.py（解码侧，已校准）、
  tests/tools/make_prog_truth.py（夹具生成器）、L4-domain/codec/image/jpeg.bs、
  bug.md §206 / §208
"""
import os
import sys

ZIG = [0, 1, 8, 16, 9, 2, 3, 10, 17, 24, 32, 25, 18, 11, 4, 5, 12, 19, 26, 33,
       40, 48, 41, 34, 27, 20, 13, 6, 7, 14, 21, 28, 35, 42, 49, 56, 57, 50,
       43, 36, 29, 22, 15, 23, 30, 37, 44, 51, 58, 59, 52, 45, 38, 31, 39,
       46, 53, 60, 61, 54, 47, 55, 62, 63]


def nbits_nonzero(x):
    """有效二进制位数（`JPEG_NBITS_NONZERO`）。`emit_eobrun` 的 nbits = 本值 − 1。"""
    n = 0
    while x:
        n += 1
        x >>= 1
    return n


class _W:
    """最小位写入器（与 make_prog_truth.BitWriter 同形：0xFF 后补 0x00、末尾补 1）。"""

    def __init__(self):
        self.bits = []

    def put(self, value, nbits):
        for i in range(nbits - 1, -1, -1):
            self.bits.append((value >> i) & 1)

    def put_code(self, code, nbits):
        # 别名：与 make_prog_truth.BitWriter 的 `.put(code, length)` 同形，
        # 于是同一个 `encode_ac_refine` 既能喂 `_W` 也能喂 `BitWriter`。
        self.put(code, nbits)


def _flush_acc(w, st):
    """冲**已累积**的校正位 —— libjpeg `emit_eobrun` 里
    `emit_buffered_bits(bit_buffer, BE)` 那一批（**本块之前**的块留下的）。"""
    for b in st['be_acc']:
        w.put(b, 1)
    st['be_acc'] = []


def _flush_cur(w, st):
    """冲**本块**已缓冲的校正位 —— libjpeg 每发一个符号后的
    `emit_buffered_bits(BR_buffer, BR)`。"""
    for b in st['be_cur']:
        w.put(b, 1)
    st['be_cur'] = []


def _emit_eobrun(w, st, code_of):
    """照 `jcphuff.c: emit_eobrun`。`st['eobrun']` = 游程总块数（**含当前块**）。

    ★2026-10-15（bug.md §210）：这里只冲 `be_acc`（**累积**位），
    **不冲** `be_cur`（本块缓冲位）。

    第一版把两者合成一个 `be` 全冲了 —— 于是「本块已有的校正位」被提前到
    EOB 符号**之前**写出；而 libjpeg 是它跟在**本块新非零符号**之后
    （`emit_buffered_bits(BR_buffer, BR)`）。**差一个位序。**
    自检那 10 条形状**没有一条**覆盖「游程未清 + 本块既有校正位又有新非零」
    这个组合，所以它没红；真值档 `truth_ref_ac.jpg`（块 1）才把这一格逼出来。
    """
    if st['eobrun'] > 0:
        nbits = nbits_nonzero(st['eobrun']) - 1
        if nbits > 14:
            raise ValueError('EOBRUN 溢出了 r<=14 的编码范围：%d' % st['eobrun'])
        code, ln = code_of(nbits << 4)
        w.put(code, ln)
        if nbits:
            w.put(st['eobrun'] & ((1 << nbits) - 1), nbits)
        st['eobrun'] = 0
        _flush_acc(w, st)          # emit_buffered_bits(bit_buffer, BE)


def encode_ac_refine(blocks, ss, se, al, code_of, w=None, st=None):
    """编一道 AC 精化扫描。

    `blocks`   每块一个 64 元素**自然序**数组，是**最终**量化系数
               （不是当前 Al 的状态 —— `temp = |coef| >> Al` 需要的正是最终值）。
    `ss/se/al` 扫描参数。
    `code_of`  符号 → (码, 码长) 的 AC 哈夫曼表。
    返回 (写出的比特列表, 结束时的 eobrun 计数)。

    逐行照 `jcphuff.c: encode_mcu_AC_refine`（`ENCODE_COEFS_AC_REFINE` 的可读版）：

        r = 0; BR = 0
        for k in ss..se:
            temp = |coef[k]| >> Al
            if temp == 0:  r += 1; continue
            while r > 15 and k <= EOB:  # EOB = 末个 temp==1 的位置
                emit_eobrun(); emit ZRL; r -= 16; flush BR
            if temp > 1:  BR.append(temp & 1); continue    # 已有幅值 ⇒ 只要校正位
            emit_eobrun()
            emit_symbol((r << 4) + 1)                     # ★s 恒为 1
            emit_bits(sign, 1)                            # ★只有 1 位
            flush BR; r = 0
        if r > 0 or BR:  EOBRUN += 1; BE += BR
    """
    if w is None:
        w = _W()
    if st is None:
        # ★libjpeg 的状态分四份，**分界必须照抄**，本模块第一版就是在这里错的：
        #   `EOBRUN`  跨块（扫描级）—— EOB 游程能跨块就是靠它
        #   `BE`/`be` 跨块（扫描级）—— 暂存的校正位，**直到某个符号/EOB 才写出**
        #   `r`       **逐块重置**（块级）—— 零游程长度
        #   `BR`      **逐块重置**（块级）—— 本块新增了几个暂存位
        # 我第一版把暂存位在块尾搬进了另一个列表，而 `_flush_be` 只写 `be`
        # 然后把那个列表清空 ⇒ **暂存校正位被静默丢弃** ⇒ 解码侧「位流读尽」。
        st = {'eobrun': 0, 'be_acc': [], 'be_cur': []}

    for blk in blocks:
        r = 0                                    # ★逐块重置
        # EOB = 最后一个 temp == 1 的位置（libjpeg 预扫描的 EOBPTR）
        eob = -1
        for k in range(ss, se + 1):
            if abs(blk[ZIG[k]]) >> al == 1:
                eob = k
        for k in range(ss, se + 1):
            coef = blk[ZIG[k]]
            temp = abs(coef) >> al
            if temp == 0:
                r += 1
                continue
            while r > 15 and k <= eob:
                _emit_eobrun(w, st, code_of)
                code, ln = code_of(0xF0)          # ZRL
                w.put(code, ln)
                r -= 16
                _flush_cur(w, st)
            if temp > 1:
                st['be_cur'].append(temp & 1)     # 校正位 = 下一位幅值（**本块**）
                continue
            _emit_eobrun(w, st, code_of)
            code, ln = code_of((r << 4) + 1)      # ★新非零：s 恒为 1
            w.put(code, ln)
            w.put(0 if coef < 0 else 1, 1)        # ★符号位：1 = 正
            _flush_cur(w, st)
            r = 0
        br = len(st['be_cur'])                    # ★BR：本块尚未冲出的缓冲位
        if r > 0 or br > 0:                       # libjpeg: if (r > 0 || BR > 0)
            st['eobrun'] += 1                     #   EOBRUN++   （跨块不清零）
            st['be_acc'].extend(st['be_cur'])     #   BE += BR
            st['be_cur'] = []
    # ★扫描末尾必须冲掉挂着的 EOBRUN（`finish_pass_phuff`）
    _emit_eobrun(w, st, code_of)
    return w, st


# ----------------------------------------------------------------
# 自检：编码（jcphuff.c）→ 解码（jdphuff.c）→ 逐系数等于预期
# ----------------------------------------------------------------
def _prev_state(final, ss, se, al):
    """**上一轮逼近结束时的系数**：最终值去掉「本轮新置的那一位」。

    这是本自检的核心前提（§203：比较的两端必须先核对覆盖范围）：
    精化扫描的输入不是「零块」而是**上一轮留下的状态**。
    · `|F| >> al >= 2` ⇒ Al 位在更早的扫描里**已经置上** ⇒ 状态里原样带着；
    · `|F| >> al == 1` ⇒ Al 位是**本轮**才置的（新非零）⇒ 状态里这一位必须是 0；
    · `|F| >> al == 0` ⇒ 本轮不动它 ⇒ 原样。
    """
    prev = list(final)
    for k in range(ss, se + 1):
        nat = ZIG[k]
        v = final[nat]
        if abs(v) >> al == 1:
            rest = abs(v) & ~(1 << al)
            prev[nat] = rest if v >= 0 else -rest
    return prev


def _Decoder(bits, dec):
    """一条位流 + 跨块状态（`eobrun`），逐块解；形状照 `jdphuff.c`。"""
    st = {'pos': 0, 'eobrun': 0}

    def bit():
        if st['pos'] >= len(bits):
            raise ValueError('位流读尽')
        v = bits[st['pos']]
        st['pos'] += 1
        return v

    def hdec():
        c = 0
        for ln in range(1, 17):
            c = (c << 1) | bit()
            got = dec.get((ln, c))
            if got is not None:
                return got
        raise ValueError('码表里没有的码')

    def one_block(blk, ss, se, al):
        p1 = 1 << al
        m1 = -1 << al
        k = ss
        if st['eobrun'] == 0:
            while k <= se:
                sym = hdec()
                r, sz = sym >> 4, sym & 15
                newnz = False
                s = 0
                if sz:
                    s = p1 if bit() else m1
                    newnz = True
                elif r != 15:
                    st['eobrun'] = 1 << r
                    if r:
                        st['eobrun'] += sum(bit() << i for i in range(r))
                    break
                while True:
                    if k > se:
                        break
                    nat = ZIG[k]
                    if blk[nat] != 0:
                        if bit() and (blk[nat] & p1) == 0:
                            blk[nat] += p1 if blk[nat] >= 0 else m1
                    else:
                        r -= 1
                        if r < 0:
                            break
                    k += 1
                if newnz:
                    if k > se:
                        raise ValueError('新非零写到带外')
                    blk[ZIG[k]] = s
                k += 1
        if st['eobrun'] > 0:
            while k <= se:
                nat = ZIG[k]
                if blk[nat] != 0:
                    if bit() and (blk[nat] & p1) == 0:
                        blk[nat] += p1 if blk[nat] >= 0 else m1
                k += 1
            st['eobrun'] -= 1

    return one_block, st


def _mk_table(syms):
    """造一张**等长**的合法 AC 哈夫曼表：符号升序 → 码升序。
    等长是规范允许的（`counts[L]` 全塞一个 L），且**编解码两侧共用同一张**，
    所以它不会给自检引入任何形状误差 —— 本自检要验的是**走位**，不是码表优化。"""
    syms = sorted(set(syms))
    n = len(syms)
    ln = max(1, (n - 1).bit_length())
    assert (1 << ln) >= n, (n, ln)
    enc = {s: (i, ln) for i, s in enumerate(syms)}
    dec = {(l, c): s for s, (c, l) in enc.items()}
    return enc, dec


def _cases():
    def blk(**kw):
        b = [0] * 64
        for z, v in kw.items():
            b[ZIG[int(z[1:])]] = v
        return b
    out = []
    out.append(('单块单非零', [blk(z1=3)], 1, 63, 0))
    out.append(('含新非零(负)', [blk(z1=3, z2=-1)], 1, 63, 0))
    out.append(('含新非零(正)', [blk(z1=3, z2=1, z3=1)], 1, 63, 0))
    out.append(('跨 ZRL', [blk(z1=5, z20=2)], 1, 63, 0))
    out.append(('校正位分支', [blk(z1=9, z3=6)], 1, 63, 0))
    out.append(('整块全零', [[0] * 64], 1, 63, 0))
    out.append(('EOB 游程吃两块', [blk(z1=4), [0] * 64, [0] * 64], 1, 63, 0))
    out.append(('游程吃三块', [blk(z1=2, z5=3), [0] * 64, [0] * 64, [0] * 64],
                1, 63, 0))
    out.append(('窄带 Ss=1,Se=5', [blk(z1=7, z4=1)], 1, 5, 0))
    out.append(('Al=1 精化', [blk(z1=6, z2=2)], 1, 63, 1))
    # ★2026-10-15（bug.md §210）：补上原来**漏掉**的那一格组合 ——
    #   第 0 块留下未清的 EOB 游程，第 1 块**既有**已存非零的校正位、
    #   **又有**精化新非零。位序错（把本块缓冲位提前到 EOB 符号之前）
    #   只有这个组合才现形；上面 10 条一条都没踩到。
    out.append(('游程未清+本块校正位与新非零',
                [blk(z1=3), blk(z1=5, z3=1)], 1, 63, 0))
    return out


def selftest(verbose=True):
    """编码（jcphuff.c）→ 解码（jdphuff.c）→ 逐系数回到预期。"""
    cases = _cases()
    ok, bad = 0, []
    for name, blocks, ss, se, al in cases:
        syms = {0xF0, 0x00}
        for r in range(0, 16):
            syms.add((r << 4) | 1)
            syms.add(r << 4)
        enc, dec = _mk_table(syms)
        try:
            w, st = encode_ac_refine([list(x) for x in blocks], ss, se, al,
                                     lambda s: enc[s])
            one_block, dst = _Decoder(w.bits, dec)
            for i, fin in enumerate(blocks):
                cur = _prev_state(fin, ss, se, al)
                one_block(cur, ss, se, al)
                if cur != fin:
                    diff = [(k, ZIG[k], cur[ZIG[k]], fin[ZIG[k]])
                            for k in range(ss, se + 1)
                            if cur[ZIG[k]] != fin[ZIG[k]]]
                    raise ValueError('第 %d 块系数不符 %s' % (i, diff[:4]))
        except Exception as e:                       # noqa: BLE001
            bad.append((name, repr(e)))
            if verbose:
                print('  [FAIL] %-18s %s' % (name, e))
            continue
        ok += 1
        if verbose:
            print('  [OK]   %-18s 比特 %3d，EOBRUN 终值 %d'
                  % (name, len(w.bits), st['eobrun']))
    print('== 自检通过 %d/%d ==' % (ok, len(cases)))
    return 0 if ok == len(cases) else 1


def main():
    if '--selftest' in sys.argv:
        return selftest()
    print(__doc__)
    return 0


if __name__ == '__main__':
    sys.exit(main())
