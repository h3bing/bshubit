#!/usr/bin/env python3
# ================================================================
# 账本 T-DOC-04 夹具生成：用 **Google protobuf 运行时**（外部独立实现）按
# tests/data/proto/schema.proto 同构的描述符池，程序化构造消息并序列化 wire 字节，
# 落到 tests/data/proto/*.bin。bshubit 的 proto_schema_parse + protobuf_decode_with
# 是待验对象；这里只当「对面」的产生器（自己给自己打分不算数，见 bug.md §39）。
#
# 无 protoc：直接用 descriptor_pb2.FileDescriptorProto 手工建描述符池
# （与 schema.proto 同构），message_factory.GetMessageClass 造消息类再 SerializeToString。
# 生成时用同一份描述符 ParseFromString 回读并断言，避免「描述符写错而夹具照产出」。
#
# 用法: python3 tests/tools/make_proto_fixtures.py
# ================================================================
import os
import struct

from google.protobuf import descriptor_pb2, descriptor_pool, message_factory

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "data", "proto"))

# FieldDescriptorProto.Type / Label 常量
T_DOUBLE, T_FLOAT = 1, 2
T_INT64, T_UINT64, T_INT32, T_FIXED64, T_FIXED32 = 3, 4, 5, 6, 7
T_BOOL, T_STRING, T_GROUP, T_MESSAGE, T_BYTES = 8, 9, 10, 11, 12
T_UINT32, T_ENUM, T_SFIXED32, T_SFIXED64, T_SINT32, T_SINT64 = 13, 14, 15, 16, 17, 18
L_OPT, L_REQ, L_REP = 1, 2, 3


def fld(msg, name, number, typ, label=L_OPT, type_name=None):
    f = msg.field.add()
    f.name, f.number, f.type, f.label = name, number, typ, label
    if type_name:
        f.type_name = type_name


def build_file():
    fd = descriptor_pb2.FileDescriptorProto()
    fd.name = "schema.proto"
    fd.package = "demo"
    fd.syntax = "proto3"

    e = fd.enum_type.add()
    e.name = "Color"
    for n, v in [("RED", 0), ("GREEN", 1), ("BLUE", 2)]:
        ev = e.value.add(); ev.name = n; ev.number = v

    pt = fd.message_type.add(); pt.name = "Point"
    fld(pt, "x", 1, T_INT32)
    fld(pt, "y", 2, T_INT32)

    it = fd.message_type.add(); it.name = "Item"
    fld(it, "name", 1, T_STRING)
    fld(it, "id", 2, T_UINT32)
    fld(it, "tags", 3, T_INT32, L_REP)
    fld(it, "color", 4, T_ENUM, L_OPT, ".demo.Color")
    fld(it, "pos", 5, T_MESSAGE, L_OPT, ".demo.Point")
    fld(it, "blob", 6, T_BYTES)
    fld(it, "active", 7, T_BOOL)
    fld(it, "delta", 8, T_SINT32)
    fld(it, "f32", 9, T_FIXED32)
    fld(it, "f64", 10, T_FIXED64)
    fld(it, "ratio", 11, T_FLOAT)
    fld(it, "score", 12, T_DOUBLE)

    # 只给生成器用：Item 之外多一个 99 号字段，用来造「未知字段」夹具
    ie = fd.message_type.add(); ie.name = "ItemExtra"
    fld(ie, "name", 1, T_STRING)
    fld(ie, "id", 2, T_UINT32)
    fld(ie, "extra", 99, T_UINT32)

    bg = fd.message_type.add(); bg.name = "Bag"
    fld(bg, "items", 1, T_MESSAGE, L_REP, ".demo.Item")
    fld(bg, "labels", 2, T_STRING, L_REP)
    fld(bg, "nums", 3, T_INT32, L_REP)

    return fd


def write(name, data):
    path = os.path.join(OUT, name)
    with open(path, "wb") as f:
        f.write(data)
    print("wrote %-16s %3d bytes  %s" % (name, len(data), data.hex()))


def main():
    os.makedirs(OUT, exist_ok=True)
    pool = descriptor_pool.DescriptorPool()
    pool.Add(build_file())

    def cls(full):
        return message_factory.GetMessageClass(pool.FindMessageTypeByName(full))

    Point = cls("demo.Point")
    Item = cls("demo.Item")
    ItemExtra = cls("demo.ItemExtra")
    Bag = cls("demo.Bag")

    # point.bin
    p = Point(); p.x = 3; p.y = 4
    write("point.bin", p.SerializeToString())

    # item.bin：标量全集
    it = Item()
    it.name = "hello"
    it.id = 7
    it.tags.extend([10, 20, 300])
    it.color = 2  # BLUE
    it.pos.x = 3
    it.pos.y = 4
    it.blob = b"\x00\x01\xff"
    it.active = True
    it.delta = -5
    it.f32 = 42
    it.f64 = 1234567890123
    it.ratio = 0.5
    it.score = 2.25
    item_bytes = it.SerializeToString()
    write("item.bin", item_bytes)

    # bag.bin：repeated 消息 / 字符串 / packed 数字 + 第二个 Item 自身 repeated
    bg = Bag()
    a = bg.items.add(); a.name = "a"; a.id = 1; a.tags.extend([1, 2])
    b = bg.items.add(); b.name = "b"; b.id = 2
    bg.labels.extend(["x", "yy"])
    bg.nums.extend([1, 2, 300, -1])
    write("bag.bin", bg.SerializeToString())

    # unknown.bin：以 Item 描述符解 ItemExtra 字节 → 99 号字段应落成号键
    ie = ItemExtra(); ie.name = "u"; ie.id = 9; ie.extra = 999
    write("unknown.bin", ie.SerializeToString())

    # empty.bin
    write("empty.bin", Item().SerializeToString())

    # truncated.bin：截掉 item.bin 尾部若干字节，解码应判失败
    write("truncated.bin", item_bytes[: len(item_bytes) - 3])

    # —— 生成时独立回读断言（描述符/夹具写错时这里先炸）——
    p2 = Point(); p2.ParseFromString(open(os.path.join(OUT, "point.bin"), "rb").read())
    assert (p2.x, p2.y) == (3, 4), p2
    i2 = Item(); i2.ParseFromString(item_bytes)
    assert i2.name == "hello" and i2.id == 7, i2
    assert list(i2.tags) == [10, 20, 300], i2
    assert i2.color == 2 and (i2.pos.x, i2.pos.y) == (3, 4), i2
    assert i2.blob == b"\x00\x01\xff" and i2.active is True, i2
    assert i2.delta == -5 and i2.f32 == 42 and i2.f64 == 1234567890123, i2
    assert abs(i2.ratio - 0.5) < 1e-6 and abs(i2.score - 2.25) < 1e-12, i2
    b2 = Bag(); b2.ParseFromString(open(os.path.join(OUT, "bag.bin"), "rb").read())
    assert [x.name for x in b2.items] == ["a", "b"], b2
    assert list(b2.labels) == ["x", "yy"] and list(b2.nums) == [1, 2, 300, -1], b2
    print("verify: all fixtures parse back via google.protobuf  OK")


if __name__ == "__main__":
    main()
