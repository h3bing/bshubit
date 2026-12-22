#!/usr/bin/env python3
"""生成 GGUF 变异样例（模糊测试用）。

用法: python3 tests/tools/gguf_fuzz_gen.py <seed.gguf> <outdir> <n>

每种样例都是对合法文件的一种破坏：截断、翻字节、写超大计数、清零区间、
把 8 字节窗口写成 0xFF。另有 1 个原样样例（必须被接受）和 1 个坏 magic
样例（必须被拒），用来验证被测读器与判据本身都没失灵。
"""

import os
import random
import struct
import sys


def main(argv):
    seed_path, outdir, n = argv[0], argv[1], int(argv[2])
    blob = bytearray(open(seed_path, "rb").read())
    os.makedirs(outdir, exist_ok=True)
    rnd = random.Random(12345)
    for i in range(n):
        b = bytearray(blob)
        kind = i % 6
        if kind == 0 and len(b) > 10:          # 截断
            b = b[:rnd.randrange(4, len(b) - 1)]
        elif kind == 1:                      # 翻若干字节
            for _ in range(rnd.randrange(1, 16)):
                p = rnd.randrange(len(b))
                b[p] = rnd.randrange(256)
        elif kind == 2:                      # 张量/元数据计数写超大值
            off = rnd.choice([8, 16])
            b[off:off + 8] = struct.pack("<Q", 0xFFFFFFFFFFFFFFF0)
        elif kind == 3:                      # 清零一段
            p = rnd.randrange(len(b))
            q = min(len(b), p + rnd.randrange(1, 128))
            b[p:q] = b"\0" * (q - p)
        elif kind == 4:                      # 8 字节窗口写成 0xFF
            p = rnd.randrange(max(1, len(b) - 8))
            b[p:p + 8] = b"\xff" * 8
        else:                                # 长度字段写超大值
            p = rnd.randrange(max(1, len(b) - 4))
            b[p:p + 4] = struct.pack("<I", 0x7FFFFFFF)
        with open(os.path.join(outdir, "mut_%03d.gguf" % i), "wb") as f:
            f.write(b)
    with open(os.path.join(outdir, "valid.gguf"), "wb") as f:
        f.write(blob)
    badmagic = bytearray(blob)
    badmagic[0:4] = b"GGUX"
    with open(os.path.join(outdir, "badmagic.gguf"), "wb") as f:
        f.write(badmagic)
    print("generated %d mutants + valid + badmagic in %s" % (n, outdir))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
