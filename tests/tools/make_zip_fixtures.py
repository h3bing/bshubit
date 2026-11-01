#!/usr/bin/env python3
"""生成 ZIP 门禁夹具：正例由 python zipfile 亲手写，拒档由正例定点改字节。

真值口径（与仓内其它容器门禁一致）：
  - 解码夹具（*.zip）由 **python zipfile** 产出 —— 它是本仓之外的独立写手；
  - 每个条目的解压后内容另存为 `<zip>.<序号>.raw`，BS 侧只比字节，
    不信任自己算出来的长度；
  - 拒档不是「随便截一段」，而是从合法件上**改动一个真字段**：
    EOCD 签名 / 截断 / 通用标志加密位 / 方法号 / stored 载荷字节（只有 CRC
    能挡）/ deflate 流首字节（载荷层先挡）/ ZIP64 哨兵。每条都能指名
    「哪一种解析错误会让它红」，且 BS 侧的 `z.last_error` 会把那一档**读出来**
    （2026-10-30 前这条读不出来，于是 5) 的名与实对不上也没人看得见）。
  - 目录条目（名字以 `/` 结尾、内容为空）单列一档：解出来的 is_dir
    必须为真，内容长度必须为 0。

用法：python3 tests/tools/make_zip_fixtures.py
可重复运行：输出只由本文件的常量决定（时间戳固定 1980-01-01）。
"""
import hashlib
import os
import struct
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "tests", "data", "zip")


def det_bytes(n, seed):
    """确定性伪随机：不依赖 uuid/os.urandom，重复生成逐字节相同。"""
    out = bytearray()
    i = 0
    while len(out) < n:
        out += hashlib.sha256(f"{seed}:{i}".encode()).digest()
        i += 1
    return bytes(out[:n])


def text_bytes():
    path = os.path.join(ROOT, "tests", "data", "lz4", "text.raw")
    with open(path, "rb") as f:
        return f.read()


# (zip 名, [(条目名, 内容, 方法, 是否目录), ...])
CASES = {
    "store.zip": [
        ("hello.txt", b"hello zip\n", zipfile.ZIP_STORED, False),
    ],
    "mixed.zip": [
        ("text.txt", text_bytes(), zipfile.ZIP_DEFLATED, False),
        ("empty.bin", b"", zipfile.ZIP_STORED, False),
        ("dir/", b"", zipfile.ZIP_STORED, True),
        ("dir/nested.txt", b"nested\n", zipfile.ZIP_DEFLATED, False),
        ("utf8/\u7a7a.txt", b"unicode\n", zipfile.ZIP_DEFLATED, False),
    ],
    "multi.zip": [
        ("a.txt", b"A" * 1000, zipfile.ZIP_STORED, False),
        ("b.txt", b"B" * 1000, zipfile.ZIP_DEFLATED, False),
        ("rand.bin", det_bytes(4096, "zip-rand"), zipfile.ZIP_DEFLATED, False),
    ],
    "empty.zip": [],
}


def build(zip_name, entries):
    path = os.path.join(OUT, zip_name)
    with zipfile.ZipFile(path, "w") as zf:
        for idx, (name, data, method, is_dir) in enumerate(entries):
            zi = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            zi.compress_type = method
            zi.create_system = 0
            zi.external_attr = (0o40755 if is_dir else 0o100644) << 16
            zf.writestr(zi, data)
            raw_path = os.path.join(OUT, f"{zip_name}.{idx}.raw")
            with open(raw_path, "wb") as f:
                f.write(data)
    return path


def find_local_offsets(path):
    """返回每个条目的本地头偏移（按中央目录顺序），供拒档定点改字节。"""
    with zipfile.ZipFile(path) as zf:
        return [zi.header_offset for zi in zf.infolist()]


def patch(path, out_name, mutations):
    with open(path, "rb") as f:
        data = bytearray(f.read())
    for off, old, new in mutations:
        assert data[off:off + len(old)] == old, (
            f"{out_name}: 偏移 {off} 的字节不是 {old.hex()}（实际 {data[off:off+len(old)].hex()}）")
        data[off:off + len(new)] = new
    with open(os.path.join(OUT, out_name), "wb") as f:
        f.write(data)


def make_rejects():
    src = os.path.join(OUT, "mixed.zip")
    with open(src, "rb") as f:
        raw = f.read()
    eocd = raw.rfind(b"PK\x05\x06")
    assert eocd >= 0
    offs = find_local_offsets(src)
    first = offs[0]

    # 1) EOCD 签名改坏：解析器扫不到目录尾
    patch(src, "rej_eocd.zip", [(eocd, b"PK\x05\x06", b"PK\x05\x07")])

    # 2) 截断 10 字节：EOCD 不完整
    with open(os.path.join(OUT, "rej_trunc.zip"), "wb") as f:
        f.write(raw[:-10])

    # 3) 通用标志加密位（本地头 +8、中央目录 +8）
    # 中央目录第一条紧跟在最后一个本地数据之后；从 EOCD 反查 cd_off。
    cd_off = struct.unpack_from("<I", raw, eocd + 16)[0]
    patch(src, "rej_encrypted.zip", [
        (first + 6, b"\x00\x00", b"\x01\x00"),
        (cd_off + 8, b"\x00\x00", b"\x01\x00"),
    ])

    # 4) 方法号改成 12（bzip2），本地头 +8、中央目录 +10
    patch(src, "rej_method.zip", [
        (first + 8, b"\x08\x00", b"\x0c\x00"),
        (cd_off + 10, b"\x08\x00", b"\x0c\x00"),
    ])

    # 5) **只**让 CRC 能挡住的一档：从 multi.zip 的 **stored** 条目（a.txt，
    #    1000 个 'A'，方法号 0）的载荷里翻一个字节。
    #    ★2026-10-30 前的这一格翻的是 mixed.zip 条目 0 的 **deflate 流首字节**
    #    —— 那一改让 inflate 自己就报错了（容器码 -2），根本走不到 CRC 那一步，
    #    于是「夹具名叫 rej_crc、实际测的是载荷层」：接上 `z.last_error` 通道后
    #    当场量出来（见 bug.md §279）。要「只有 CRC 能挡」，必须让载荷**不经解压**
    #    —— stored 条目是唯一干净的那条路（结构、长度、方法号全合法）。
    m_src = os.path.join(OUT, "multi.zip")
    with open(m_src, "rb") as f:
        mbytes = f.read()
    m_offs = find_local_offsets(m_src)
    m_name_len = struct.unpack_from("<H", mbytes, m_offs[0] + 26)[0]
    m_extra_len = struct.unpack_from("<H", mbytes, m_offs[0] + 28)[0]
    m_data_off = m_offs[0] + 30 + m_name_len + m_extra_len
    assert mbytes[m_data_off:m_data_off + 3] == b"AAA", "multi.zip 条目 0 不再是 stored 的 'A' 载荷"
    patch(m_src, "rej_crc.zip", [(m_data_off, b"A", b"B")])

    # 5b) deflate 流首字节翻坏：名字/长度/结构都合法，但 BTYPE 读歪 ——
    #     由**载荷层**先挡下（容器码 -2），走不到 CRC。留着这一档是为了让
    #     「谁先挡住」本身有一个可判的位置，而不是被 5) 的名字顺手盖掉。
    name_len = struct.unpack_from("<H", raw, first + 26)[0]
    extra_len = struct.unpack_from("<H", raw, first + 28)[0]
    data_off = first + 30 + name_len + extra_len
    patch(src, "rej_payload.zip", [(data_off, bytes([raw[data_off]]),
                                    bytes([raw[data_off] ^ 0x5A]))])

    # 6) ZIP64 哨兵：EOCD 总条目数写成 0xFFFF
    patch(src, "rej_zip64.zip", [
        (eocd + 8, struct.pack("<H", struct.unpack_from("<H", raw, eocd + 8)[0]),
         struct.pack("<H", 0xFFFF)),
        (eocd + 10, struct.pack("<H", struct.unpack_from("<H", raw, eocd + 10)[0]),
         struct.pack("<H", 0xFFFF)),
    ])


def main():
    os.makedirs(OUT, exist_ok=True)
    # 清掉上一轮产物，避免改名后留下孤儿文件
    for n in os.listdir(OUT):
        if n.endswith(".zip") or n.endswith(".raw"):
            os.remove(os.path.join(OUT, n))
    for name, entries in CASES.items():
        build(name, entries)
    make_rejects()
    print(f"zip fixtures -> {OUT}")
    for name in sorted(CASES):
        print(f"  {name}: {len(CASES[name])} entries")


if __name__ == "__main__":
    main()
