#!/usr/bin/env python3
# ================================================================
# zip 门禁的**外部裁判**：用 python 标准库 zipfile 读回 BS 自己写出的 .zip，
# 把每个条目**解压后**的字节写到 <out_dir>/<i>，由案体再逐字节比对。
#
# 为什么要入库（bug.md §277）：这道判据原先靠 /tmp 里一份手搓的
# ref_check.py（284 字节、不在版本库里）。换机器 / 清 /tmp ⇒ 案体
# proc_run 拿到非零退出 ⇒ 判红，且红的原因**在仓库里查不到**。
# 「外部裁判」必须与夹具生成器一样是可复现的入库件，不是临时件。
#
# 判据口径：只信 python 的 zipfile（第三方实现），不回贴 BS 的解析器 ——
# 「自产自销两端同错」在这一档不成立。
#
# 用法：python3 tests/tools/zip_ref_check.py <zip> <out_dir> <期望条目数>
#   条目数不符 / 读不出来 ⇒ 非零退出并打印原因（案体据此判红）
# ================================================================
import sys
import zipfile


def main() -> int:
    if len(sys.argv) != 4:
        print("usage: zip_ref_check.py <zip> <out_dir> <n_entries>", file=sys.stderr)
        return 2
    zpath, out_dir, want = sys.argv[1], sys.argv[2], int(sys.argv[3])
    try:
        with zipfile.ZipFile(zpath) as z:
            names = z.namelist()
            if len(names) != want:
                print("entry count mismatch: got %d want %d" % (len(names), want), file=sys.stderr)
                return 1
            # testzip：CRC 由 zipfile 自己验一遍（BS 写的 CRC 字段对不对，
            # 只靠「能打开」看不出来）
            bad = z.testzip()
            if bad is not None:
                print("crc mismatch in entry %s" % bad, file=sys.stderr)
                return 1
            for i, name in enumerate(names):
                with open("%s/%d" % (out_dir, i), "wb") as f:
                    f.write(z.read(name))
    except Exception as exc:
        print("%s: %s" % (type(exc).__name__, exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
