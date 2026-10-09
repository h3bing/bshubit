#!/usr/bin/env python3
# 生成 tests/data/pnm/ 下的 Netpbm 家族夹具（pnm 门禁用）。
# 为什么不现生成进那几条判据而是入库：与 png_palette 同一理由 —— 门禁要能
# 离线/异机复现，且这些字节要能扮演「外部工具产出的真实文件」，不是门禁自己
# 编给自己（编码侧另走 pnm_encode 的回环案）。
#
# 放行档（decode 必须解出且像素逐字节精确，期望值见 tests/cases/pnm.bs）：
#   ascii_p1_3x2.pbm      P1，含 '#' 注释，1=黑
#   ascii_p2_3x2.pgm      P2，maxval 15（验缩放）
#   ascii_p3_2x2.ppm      P3，maxval 255
#   bin_p4_5x2.pbm        P4，每行补齐到整字节、MSB 先行
#   bin_p5_3x2.pgm        P5，maxval 255（直拷档）
#   bin_p6_2x2.ppm        P6，maxval 255
#   bin_p5_16bit_3x1.pgm  P5，maxval 65535（每样本两字节大端 + 缩放）
#   bin_p6_16bit_1x1.ppm  P6，maxval 1000（两字节样本 + 缩放）
#   bin_p6_crlf_1x1.ppm   P6，maxval 后是 CRLF（分隔符兼容）
# 拒档（decode 必须回空指针）：
#   rej_p7_1x1.pgm        魔数 P7 不在册
#   rej_maxval0_1x1.pgm   maxval 0
#   rej_maxval_big_1x1.pgm maxval 65536 越界
#   rej_trunc_p6_2x2.ppm  二进制栅格截断
#   rej_p2_over_2x1.pgm   ASCII 样本 16 > maxval 15
#   rej_p1_two_2x1.pbm    PBM 出现 2（只认 0/1）
#   rej_wh0_1x1.pgm       宽 0
#   rej_magic_1x1.pgm     首字节不是 'P'
#   rej_ascii_nodata_2x2.pgm  ASCII 样本数不足
import os
import struct

D = os.path.join(os.path.dirname(__file__), '..', 'data', 'pnm')

FILES = {}

FILES['ascii_p1_3x2.pbm'] = b"P1\n# a comment line\n3 2\n1 0 1\n0 1 0\n"
FILES['ascii_p2_3x2.pgm'] = b"P2\n3 2\n15\n0 5 10\n15 7 3\n"
FILES['ascii_p3_2x2.ppm'] = b"P3\n2 2\n255\n1 2 3  4 5 6\n7 8 9  250 251 252\n"

# 行 0：1 0 1 0 1 -> 0b10101 -> 0xA8；行 1：0 1 1 0 0 -> 0x60
FILES['bin_p4_5x2.pbm'] = b"P4\n5 2\n" + bytes([0xA8, 0x60])
FILES['bin_p5_3x2.pgm'] = b"P5\n3 2\n255\n" + bytes([10, 20, 30, 40, 50, 60])
FILES['bin_p6_2x2.ppm'] = b"P6\n2 2\n255\n" + bytes([1, 2, 3, 4, 5, 6, 7, 8, 9, 250, 251, 252])
FILES['bin_p5_16bit_3x1.pgm'] = b"P5\n3 1\n65535\n" + struct.pack('>HHH', 0, 32768, 65535)
FILES['bin_p6_16bit_1x1.ppm'] = b"P6\n1 1\n1000\n" + struct.pack('>HHH', 1000, 0, 500)
FILES['bin_p6_crlf_1x1.ppm'] = b"P6\r\n1 1\r\n255\r\n" + bytes([9, 8, 7])

FILES['rej_p7_1x1.pgm'] = b"P7\n1 1\n255\n\x00"
FILES['rej_maxval0_1x1.pgm'] = b"P5\n1 1\n0\n\x00"
FILES['rej_maxval_big_1x1.pgm'] = b"P5\n1 1\n65536\n\x00"
FILES['rej_trunc_p6_2x2.ppm'] = b"P6\n2 2\n255\n" + bytes([1, 2, 3])
FILES['rej_p2_over_2x1.pgm'] = b"P2\n2 1\n15\n5 16\n"
FILES['rej_p1_two_2x1.pbm'] = b"P1\n2 1\n1 2\n"
FILES['rej_wh0_1x1.pgm'] = b"P2\n0 1\n15\n\n"
FILES['rej_magic_1x1.pgm'] = b"Q5\n1 1\n255\n\x00"
FILES['rej_ascii_nodata_2x2.pgm'] = b"P2\n2 2\n15\n1 2 3\n"


def main():
    os.makedirs(D, exist_ok=True)
    for name, data in sorted(FILES.items()):
        with open(os.path.join(D, name), 'wb') as f:
            f.write(data)
    print('wrote %d fixtures to %s' % (len(FILES), os.path.normpath(D)))


if __name__ == '__main__':
    main()
