#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成二进制细粒度解析用的 ELF64 小夹具（构建期可复现）。

只包含：.dynstr / .dynamic（4 条：2×NEEDED、SONAME、RUNPATH）/
.note.gnu.build-id / .comment / .shstrtab。程序头为空。
"""
import os
import struct

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                   "tests", "data", "binary", "elf_detail.bin")

DYNSTR = b"\0libfoo.so\0libbar.so\0libdetail.so\0/opt/lib\0"
# 2×NEEDED, SONAME, RUNPATH, NULL
DYNAMIC = struct.pack("<QQ", 1, 1) + struct.pack("<QQ", 1, 11) + \
          struct.pack("<QQ", 14, 21) + struct.pack("<QQ", 29, 34) + \
          struct.pack("<QQ", 0, 0)
BUILD_ID = bytes(range(1, 21))
COMMENT = b"GCC: (test) 13.2.0\0"
SHSTR = b"\0.dynstr\0.dynamic\0.note.gnu.build-id\0.comment\0.shstrtab\0"

def align(v, a):
    return (v + a - 1) // a * a

off = 64
dynstr_off = off; off += len(DYNSTR); off = align(off, 8)
dyn_off = off; off += len(DYNAMIC); off = align(off, 8)
note_off = off
note = struct.pack("<III", 4, len(BUILD_ID), 3) + b"GNU\0" + BUILD_ID
off += len(note); off = align(off, 4)
comment_off = off; off += len(COMMENT); off = align(off, 4)
shstr_off = off; off += len(SHSTR); off = align(off, 8)
shoff = off
shnum = 6
off += shnum * 64

sh = bytearray()
sh += b"\0" * 64
# .dynstr
sh += struct.pack("<IIQQQQIIQQ", SHSTR.index(b".dynstr"), 3, 0, 0, dynstr_off, len(DYNSTR), 0, 0, 1, 0)
# .dynamic
sh += struct.pack("<IIQQQQIIQQ", SHSTR.index(b".dynamic"), 6, 0, 0, dyn_off, len(DYNAMIC), 1, 0, 8, 16)
# .note.gnu.build-id
sh += struct.pack("<IIQQQQIIQQ", SHSTR.index(b".note.gnu.build-id"), 7, 0, 0, note_off, len(note), 0, 0, 4, 0)
# .comment
sh += struct.pack("<IIQQQQIIQQ", SHSTR.index(b".comment"), 1, 0, 0, comment_off, len(COMMENT), 0, 0, 1, 0)
# .shstrtab
sh += struct.pack("<IIQQQQIIQQ", SHSTR.index(b".shstrtab"), 3, 0, 0, shstr_off, len(SHSTR), 0, 0, 1, 0)

ident = b"\x7fELF" + bytes([2, 1, 1, 0]) + b"\0" * 8
eh = struct.pack("<16sHHIQQQIHHHHHH", ident, 2, 62, 1, 0, 0, shoff, 0, 64, 0, 0, 64, shnum, 5)
blob = bytearray(off)
blob[0:64] = eh
blob[dynstr_off:dynstr_off + len(DYNSTR)] = DYNSTR
blob[dyn_off:dyn_off + len(DYNAMIC)] = DYNAMIC
blob[note_off:note_off + len(note)] = note
blob[comment_off:comment_off + len(COMMENT)] = COMMENT
blob[shstr_off:shstr_off + len(SHSTR)] = SHSTR
blob[shoff:shoff + len(sh)] = sh
with open(OUT, "wb") as f:
    f.write(blob)
print("wrote", OUT, len(blob))

# ----------------------------------------------------------------
# PE32 细粒度夹具：1 个资源叶节点、1 个重定位块、1 条 CodeView/PDB
# ----------------------------------------------------------------
def pe_detail():
    b = bytearray(0xE00)

    def put(off, fmt, *vals):
        struct.pack_into(fmt, b, off, *vals)

    def cstr(off, s):
        raw = s.encode("utf-8") + b"\0"
        b[off:off + len(raw)] = raw

    put(0, "<H", 0x5A4D)
    put(0x3C, "<I", 0x40)
    put(0x40, "<I", 0x00004550)
    put(0x44, "<HHIIIHH", 0x14C, 5, 0x12345678, 0, 0, 0xE0, 0x0102)
    opt = 0x58
    put(opt, "<H", 0x010B)
    put(opt + 16, "<I", 0x1000)
    put(opt + 20, "<I", 0x1000)
    put(opt + 24, "<I", 0x2000)
    put(opt + 28, "<I", 0x400000)
    put(opt + 32, "<I", 0x1000)
    put(opt + 36, "<I", 0x200)
    put(opt + 56, "<I", 0x7000)
    put(opt + 60, "<I", 0x400)
    put(opt + 68, "<H", 3)
    put(opt + 92, "<I", 16)
    dd = opt + 96
    put(dd + 2 * 8, "<II", 0x4000, 0x100)   # resource
    put(dd + 5 * 8, "<II", 0x5000, 0x20)    # reloc
    put(dd + 6 * 8, "<II", 0x6000, 0x1C)    # debug

    st = opt + 0xE0
    put(st + 0, "<8sIIIIIIHHI", b".text", 0x20, 0x1000, 0x200, 0x400, 0, 0, 0, 0, 0x60000020)
    put(st + 40, "<8sIIIIIIHHI", b".rdata", 0x200, 0x2000, 0x200, 0x600, 0, 0, 0, 0, 0x40000040)
    put(st + 80, "<8sIIIIIIHHI", b".rsrc", 0x200, 0x4000, 0x200, 0x800, 0, 0, 0, 0, 0x40000040)
    put(st + 120, "<8sIIIIIIHHI", b".reloc", 0x200, 0x5000, 0x200, 0xA00, 0, 0, 0, 0, 0x42000040)
    put(st + 160, "<8sIIIIIIHHI", b".debug", 0x200, 0x6000, 0x200, 0xC00, 0, 0, 0, 0, 0x42000040)

    # resource tree: root -> subdir -> one leaf data entry
    put(0x800, "<IIHHHH", 0, 0, 0, 0, 0, 1)
    put(0x810, "<II", 1, 0x80000018)
    put(0x818, "<IIHHHH", 0, 0, 0, 0, 0, 1)
    put(0x828, "<II", 1, 0x40)
    put(0x840, "<IIII", 0x4010, 4, 0, 0)

    # one relocation block: PageRVA 0x1000, BlockSize 12, two entries
    put(0xA00, "<IIHH", 0x1000, 12, 0x3000, 0x3001)

    # CodeView debug entry
    pdb = b"C:\\test\\demo.pdb\0"
    dsz = 24 + len(pdb)
    put(0xC00, "<IIHHIIII", 0, 0, 0, 0, 2, dsz, 0x601C, 0xC1C)
    b[0xC1C:0xC1C + 4] = b"RSDS"
    b[0xC20:0xC20 + 16] = bytes(range(1, 17))
    put(0xC30, "<I", 1)
    b[0xC34:0xC34 + len(pdb)] = pdb
    return bytes(b)


out2 = os.path.join(os.path.dirname(OUT), "pe_detail.exe")
with open(out2, "wb") as f:
    f.write(pe_detail())
print("wrote", out2)
