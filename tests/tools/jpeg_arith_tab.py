#!/usr/bin/env python3
# ================================================================
# @title: 从 IJG 源码抽出算术编码的 Qe 状态表，转成 BS 侧可用的填充函数
# @layer: tools
# @category: tool
# @description: JPEG 算术编码（SOF9/SOF10）用 QM-coder，其概率状态机表
#   `jpeg_aritab` 是**规范表**（T.81 Table D.2）。IJG 把它压成
#   `(Qe<<16)|(NM<<8)|(SW<<7)|NL` 的整数数组，本工具照搬**同样的压法**，
#   于是 BS 侧的解包代码与 IJG 的 `arith_decode` **逐位同构** ——
#   抄错的表会表现为「解出来是噪声」而不是报错，最难查，所以搬运后
#   必须由 `tests/tools/jpeg_arith_ref.py` 用**真 IJG 算术解码器**当裁判验。
#
#   本工具**只搬运与展开**，不重新推导表值。搬运时逐项校验打包口径自洽。
#
#   @usage: python3 tests/tools/jpeg_arith_tab.py > /tmp/arith_tab.bs
#   @env:   JPEG_SRC（libjpeg-turbo 源码目录，默认 /tmp/opencode/jt/libjpeg-turbo-2.1.2）
# ================================================================
"""抽取 IJG 的 jpeg_aritab，输出 BS 侧填充函数的函数体。"""

import os
import re
import sys

SRC = os.environ.get('JPEG_SRC', '/tmp/opencode/jt/libjpeg-turbo-2.1.2')
JARICOM = os.path.join(SRC, 'jaricom.c')

V_RE = re.compile(
    r'V\(\s*(\d+)\s*,\s*0x([0-9a-fA-F]+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)')


def main():
    if not os.path.exists(JARICOM):
        print('!! 找不到 %s（用 JPEG_SRC 指定 libjpeg-turbo 源码目录）' % JARICOM)
        return 1
    txt = open(JARICOM, encoding='utf-8', errors='replace').read()
    rows = []
    for m in V_RE.finditer(txt):
        idx, qe, nl, nm, sw = m.groups()
        rows.append((int(idx), int(qe, 16), int(nl), int(nm), int(sw)))
    if not rows:
        print('!! 没抽到表行（源文件格式变了？）')
        return 1
    rows.sort()
    for i, r in enumerate(rows):
        if r[0] != i:
            print('!! 索引不连续：第 %d 项是 %d' % (i, r[0]))
            return 1
    # 打包口径自洽校验：V(i,a,b,c,d) = (a<<16)|(c<<8)|(d<<7)|b
    packed = []
    for i, qe, nl, nm, sw in rows:
        p = (qe << 16) | (nm << 8) | (sw << 7) | nl
        assert (p & 0xFF) == ((sw << 7) | nl), (i, 'NL/SW 位域不符')
        assert ((p >> 8) & 0xFF) == nm, (i, 'NM 位域不符')
        assert (p >> 16) == qe, (i, 'Qe 位域不符')
        packed.append(p)
    # IJG 声明的是 `jpeg_aritab[113 + 1]` —— **114** 项（索引 0..113），
    # 末项是状态机的终止态（NL=NM=113）。状态字节 `sv & 0x7F` 理论上能取到 127，
    # 但 NL/NM 的最大生成值就是 113，故 114 项够用（与 IJG 同界）。
    assert len(packed) == 114, len(packed)

    print("# 算术编码 Qe 状态机表（T.81 Table D.2），%d 项，索引 0..%d。" % (len(packed), len(packed) - 1))
    print('# 由 tests/tools/jpeg_arith_tab.py 从 %s 搬运。' % JARICOM)
    print('# 压法与 IJG 的 `jpeg_aritab` **完全相同**：')
    print('#     packed = (Qe_Value<<16) | (Next_Index_MPS<<8) | (Switch_MPS<<7) | Next_Index_LPS')
    print('# 解包也照 IJG 的 `arith_decode` 逐位同构：')
    print('#     nl = packed & 0xFF ; nm = (packed>>8)&0xFF ; qe = packed>>16')
    print('fn j_arith_tab(t: Ptr) -> Void:')
    # ★★表项是 **I32（4 字节）**，所以字节偏移必须是 `i * 4`。
    #   本工具第一版写的是 `hub_ptr_add(t, i)`（**字节**偏移 i）⇒ 114 次写互相
    #   覆盖，表被压成「各表项首字节的序列」—— 运行期读到的 entry0 = 0x12100E81，
    #   而正确值是 0x5A1D0181。症状极难查：源码看着完全正常，只有把
    #   **运行期内存**与源码逐字节对拍才现形。
    for i, p in enumerate(packed):
        print('    ptr_write_i32(hub_ptr_add(t, %d), %d)' % (i * 4, p))
    print('    return')
    # 自检：模拟「按 i*4 写入」再逐项读回，必须与源表逐项相等。
    mem = bytearray(len(packed) * 4)
    for i, p in enumerate(packed):
        mem[i * 4:i * 4 + 4] = (p & 0xFFFFFFFF).to_bytes(4, 'little')
    for i, p in enumerate(packed):
        got = int.from_bytes(mem[i * 4:i * 4 + 4], 'little')
        assert got == p, (i, got, p)
    print('# 自检通过：%d 项按 i*4 写入后逐项读回与源表相等' % len(packed))
    return 0


if __name__ == '__main__':
    sys.exit(main())
