#!/usr/bin/env python3
"""生成一个最小 GLB（glTF 2.0 二进制）立方体夹具：8 个顶点、36 个 u16 索引，节点带 +2 的 x 平移。"""
import json
import struct
import sys

# 立方体 8 顶点
POS = [
    (-1.0, -1.0, -1.0), (1.0, -1.0, -1.0), (1.0, 1.0, -1.0), (-1.0, 1.0, -1.0),
    (-1.0, -1.0, 1.0), (1.0, -1.0, 1.0), (1.0, 1.0, 1.0), (-1.0, 1.0, 1.0),
]
# 六个面 × 两个三角形
IDX = [
    0, 1, 2, 0, 2, 3,  # back
    5, 4, 7, 5, 7, 6,  # front
    4, 0, 3, 4, 3, 7,  # left
    1, 5, 6, 1, 6, 2,  # right
    3, 2, 6, 3, 6, 7,  # top
    4, 5, 1, 4, 1, 0,  # bottom
]


def build() -> bytes:
    pos_bytes = b"".join(struct.pack("<3f", *p) for p in POS)
    idx_bytes = b"".join(struct.pack("<H", i) for i in IDX)
    bin_data = pos_bytes + idx_bytes
    assert len(pos_bytes) % 4 == 0 and len(idx_bytes) % 4 == 0
    doc = {
        "asset": {"version": "2.0", "generator": "bshubit-fixture"},
        "buffers": [{"byteLength": len(bin_data)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(pos_bytes)},
            {"buffer": 0, "byteOffset": len(pos_bytes), "byteLength": len(idx_bytes)},
        ],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": len(POS), "type": "VEC3"},
            {"bufferView": 1, "componentType": 5123, "count": len(IDX), "type": "SCALAR"},
        ],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1}]}],
        "nodes": [{"mesh": 0, "translation": [2.0, 0.0, 0.0]}],
        "scenes": [{"nodes": [0]}],
        "scene": 0,
    }
    jb = json.dumps(doc, separators=(",", ":")).encode()
    while len(jb) % 4:
        jb += b" "
    while len(bin_data) % 4:
        bin_data += b"\0"
    total = 12 + 8 + len(jb) + 8 + len(bin_data)
    out = struct.pack("<III", 0x46546C67, 2, total)
    out += struct.pack("<II", len(jb), 0x4E4F534A) + jb
    out += struct.pack("<II", len(bin_data), 0x004E4942) + bin_data
    return out


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else "tests/data/mesh/cube.glb"
    with open(path, "wb") as f:
        f.write(build())
    print(path)
