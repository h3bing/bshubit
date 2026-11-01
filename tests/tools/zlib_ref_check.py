#!/usr/bin/env python3
"""zlib 容器编码门禁的外部裁判：把 BS 产的 .z 交给 python `zlib` 解，逐字节比回原始件。

为什么必须有独立裁判（而不是「BS 自己编、BS 自己解」）：
  编解码共用同一套约定时，**两侧同错**是测不出来的。zlib 这一族最容易同错的
  三件事是 ① Adler-32 的字节序（大端；CRC-32 那族是小端，抄错方向就是同错）、
  ② CMF/FLG 的半字节分配（CM 在低 4 位）、③ FCHECK 的补数。BS 的
  `hub_zlib_inflate` 与 `hub_zlib_encode` 是本仓同一批人写的，两边都按同一份
  误解写就永远绿 —— 所以这里只认 python。

判据（三条都是**硬**的，任何一条不符退出码非 0）：
  1. `zlib.decompress(BS 产的流)` 与原始 `.raw` **逐字节相等**；
  2. BS 产的头两字节必须 `== 0x78 0x9c`，且 `(CMF<<8|FLG) % 31 == 0`
     —— 头单独钉是因为「能解开」挡不住 FDICT 被误置这类「别人多读一段」的错；
  3. 输入长度与解出长度相等。

★**不**判的一件事：BS 的产物与 python `zlib.compress(data)` **逐字节相同**。
  小输入时今天确实相同（本机实测：`hello!` 14 字节全等、空输入 8 字节全等，
  因为 zlib 对短输入也选固定 Huffman），但那是 zlib 版本相关的启发式，
  把它裱进金标就等于换台机器假红（同 §277「入库夹具而不是现生成」那条口径）。
  所以字节级相同只在账本里记为**当日观测**，门禁只认「python 解得开且解对」。

用法：python3 tests/tools/zlib_ref_check.py <bs.z> <original.raw>
"""
import sys
import zlib


def fail(msg):
    print("! " + msg)
    sys.exit(1)


def main():
    if len(sys.argv) != 3:
        fail("用法: zlib_ref_check.py <bs.z> <original.raw>")
    zpath, rpath = sys.argv[1], sys.argv[2]
    with open(zpath, "rb") as f:
        z = f.read()
    with open(rpath, "rb") as f:
        raw = f.read()
    if len(z) < 6:
        fail("BS 产物只有 %d 字节，连头尾都放不下" % len(z))
    cmf, flg = z[0], z[1]
    if (cmf, flg) != (0x78, 0x9C):
        fail("头两字节 = %02x %02x，期望 78 9c" % (cmf, flg))
    if (cmf * 256 + flg) % 31 != 0:
        fail("FCHECK 不过：(CMF<<8|FLG) %% 31 = %d" % ((cmf * 256 + flg) % 31))
    if flg & 0x20:
        fail("FDICT 被置位：头声称带预置字典，载荷里没有")
    try:
        back = zlib.decompress(z)
    except Exception as e:
        fail("python zlib 解不开 BS 产的流: %r" % (e,))
    if len(back) != len(raw):
        fail("解出长度 %d != 原始 %d" % (len(back), len(raw)))
    if back != raw:
        i = 0
        while i < len(raw) and back[i] == raw[i]:
            i += 1
        fail("第 %d 字节起不符（BS 产 %02x，原始 %02x）" % (i, back[i], raw[i]))
    ad = zlib.adler32(raw) & 0xFFFFFFFF
    tail_be = int.from_bytes(z[-4:], "big")
    if tail_be != ad:
        tail_le = int.from_bytes(z[-4:], "little")
        # ★把「等于小端」这件事单独说出来：它是本族最像“抄隔壁”的一次失误，
        #   读数只给「不符」的话，下一个人还得自己去猜是不是又搞反了方向。
        hint = "（且正好等于**小端**读法 —— Adler-32 是大端，与 CRC-32 相反）" \
            if tail_le == ad else ""
        fail("Adler-32 尾不符：流里 %08x，python 算 %08x%s" % (tail_be, ad, hint))
    # ★成功时**不打印**：与 tests/tools/zip_ref_check.py 同一口径。
    #   `proc_run` 的子进程与案体共用 stdout，金标是 `run.sh` 用
    #   `--run --quiet >file 2>&1` 收的 —— 裁判一打印就会排在案体所有行**之前**
    #   （案体自己缓冲、子进程直写），金标里凭空多出一段与判据无关的前缀。
    #   失败时 `fail()` 照样打印：那一行正是要进金标当红因的。
    return 0


if __name__ == "__main__":
    sys.exit(main())
