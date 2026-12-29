#!/usr/bin/env python3
# ================================================================
# @title: lz4_ref — LZ4 帧的纯 Python 独立裁判
# @layer: tests
# @category: test
# @description:
#   lz4_bzip2_roundtrip 的 B 段：把本仓 BS LZ4 编码器的产物落盘，
#   交给**本脚本**（纯 Python，与本仓 BS 实现无关）解开，调用方逐字节比对。
#   2026-12-29：此前 B 段用 `python3 -c 'import lz4.frame ...'`，
#   依赖 pip 包 lz4；本脚本只覆盖 LZ4 Frame 的解压路径（BS 编码器产出的
#   单帧 / 压缩块 / 内容校验），不实现压缩侧，因此不替代 A 段的夹具生成。
#   A 段夹具由 make_lz4_bzip2_fixtures.py 用 lz4.frame 预生成并入库；
#   跑门禁不再需要 lz4 包，只有“重生成夹具”才需要。
# @usage: python3 tests/tools/lz4_ref.py <in.lz4> <out>
# @complexity: medium
# ================================================================
import sys

MAGIC = b"\x04\x22\x4d\x18"


def _read_len(src: bytes, pos: int, base: int) -> tuple[int, int]:
    """LZ4 长度扩展：base==15 时继续读 255 计数的扩展字节。"""
    if base != 15:
        return base, pos
    n = 0
    while True:
        if pos >= len(src):
            raise ValueError("length extension overrun")
        b = src[pos]
        pos += 1
        n += b
        if b != 255:
            break
    return 15 + n, pos


def lz4_block_decompress(src: bytes, out: bytearray) -> None:
    """把一个 LZ4 block 追加到 out（支持重叠匹配复制）。"""
    pos = 0
    n = len(src)
    while pos < n:
        token = src[pos]
        pos += 1
        lit_len, pos = _read_len(src, pos, token >> 4)
        if pos + lit_len > n:
            raise ValueError("literal overrun")
        out.extend(src[pos:pos + lit_len])
        pos += lit_len
        if pos >= n:
            break
        if pos + 2 > n:
            raise ValueError("offset overrun")
        offset = src[pos] | (src[pos + 1] << 8)
        pos += 2
        if offset == 0 or offset > len(out):
            raise ValueError("bad offset")
        match_len, pos = _read_len(src, pos, token & 0x0F)
        match_len += 4
        start = len(out) - offset
        # 逐字节复制：offset 可能小于 match_len（重叠），不能一次切片。
        for i in range(match_len):
            out.append(out[start + i])


def lz4_frame_decompress(data: bytes) -> bytes:
    if data[:4] != MAGIC:
        raise ValueError("bad LZ4 frame magic")
    pos = 4
    if pos + 2 > len(data):
        raise ValueError("truncated frame descriptor")
    flg = data[pos]
    pos += 1
    bd = data[pos]
    pos += 1
    if flg & 0x08:      # C.Size present
        pos += 8
    if flg & 0x01:      # DictID present
        pos += 4
    pos += 1            # HC (header checksum)
    out = bytearray()
    while True:
        if pos + 4 > len(data):
            raise ValueError("no block size")
        bs = int.from_bytes(data[pos:pos + 4], "little")
        pos += 4
        if bs == 0:
            break
        uncompressed = bool(bs & 0x80000000)
        bs &= 0x7FFFFFFF
        if pos + bs > len(data):
            raise ValueError("block overrun")
        block = data[pos:pos + bs]
        pos += bs
        if uncompressed:
            out.extend(block)
        else:
            lz4_block_decompress(block, out)
        if flg & 0x10:  # B.Checksum present
            pos += 4
    if flg & 0x04:      # C.Checksum present
        pos += 4
    return bytes(out)


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: lz4_ref.py <in.lz4> <out>", file=sys.stderr)
        return 2
    with open(sys.argv[1], "rb") as f:
        data = f.read()
    out = lz4_frame_decompress(data)
    with open(sys.argv[2], "wb") as f:
        f.write(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
