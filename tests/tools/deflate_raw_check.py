#!/usr/bin/env python3
"""裸 deflate（不经 zlib/gzip 容器）编码门禁的外部裁判。

与 `zlib_ref_check.py` 的分工：那一份判**容器**（头两字节 + Adler 尾都在它手上），
这一份判**载荷本身**。为什么要拆开：容器档里 python 只看到「一整段 zlib 流」，
它**不告诉**我们是哪一档（fixed / dynamic / stored）被选中了 —— 于是
「动态块建了但从没进过流」与「动态块进了流而表写歪」这两件事在容器档里
前者完全无痕、后者才会红。载荷档单独判，是因为编码侧三档取最小**每档都有一份产物**
要各自被读一遍（案体把 fixed 与 dynamic 的产物分别落盘喂进来）。

★为什么只能拿外部工具判而不能自家闭环：本仓 inflate 与 inflate 用的
  canonical 码号分配是同一批人按同一份 RFC 写的。码号**做不做位反转**这件事
  两侧同错时对得上账、python 当场拒 —— 而「两侧同错」正是本仓反复拒绝的那种门禁
  （§277）。所以这里只认 python。

判据（三条硬判据，任一不符退出码非 0）：
  1. `zlib.decompressobj(-15)`（**裸流**读法：不带 zlib/gzip 头）把 BS 产的流
     解出的字节与原始件**逐字节相等**；
  2. `d.eof` 为真 —— 解到**块结束符**才算完。少了这一条，「输入被截掉一截而
     前面恰好全对」也会被判绿，而那种流发出去别人会等下一块（本仓 inflate
     对同一份字节的读数正是 -3 TRUNC，见 deflate_roundtrip 的边界档）；
  3. 解完之后**没有残余字节**（`unconsumed_tail` 为空）：BS 声明的长度里
     不能藏着第二个块。

★**不**判压缩率。产物比 python 自己压的大还是小，是**金标那一行数字**的事
  （读数进金标 ⇒ 变好变坏都会红，红了去看数），不是这里的事 ——
  在这里写一个 `assert len(z) <= len(py9) * 1.1` 会变成「换台机器假红」的判据。

用法：python3 tests/tools/deflate_raw_check.py <bs.deflate> <original.raw>
"""
import sys
import zlib


def fail(msg):
    print("! " + msg)
    sys.exit(1)


def main():
    if len(sys.argv) != 3:
        fail("用法: deflate_raw_check.py <bs.deflate> <original.raw>")
    zpath, rpath = sys.argv[1], sys.argv[2]
    with open(zpath, "rb") as f:
        z = f.read()
    with open(rpath, "rb") as f:
        raw = f.read()
    if len(z) == 0:
        fail("BS 产物是空的（编码失败或落盘失败）")
    d = zlib.decompressobj(-15)
    try:
        back = d.decompress(z)
    except Exception as e:
        fail("python zlib 解不开 BS 产的裸 deflate 流: %r" % (e,))
    if len(back) != len(raw):
        fail("解出长度 %d != 原始 %d" % (len(back), len(raw)))
    if back != raw:
        i = 0
        while i < len(raw) and back[i] == raw[i]:
            i += 1
        fail("第 %d 字节起不符（解出 %02x，原始 %02x）" % (i, back[i], raw[i]))
    if not d.eof:
        fail("没读到块结束符（EOB）：流提前结束，别人会等下一块")
    if d.unconsumed_tail:
        fail("声明长度里还有 %d 字节没被消费：产物不止一个块？" % len(d.unconsumed_tail))
    # 成功时不打印 —— 与 zlib_ref_check.py / zip_ref_check.py 同一口径：
    # proc_run 的子进程与案体共用 stdout，裁判一打印就排在案体所有行之前。
    return 0


if __name__ == "__main__":
    sys.exit(main())
