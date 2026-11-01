#!/usr/bin/env python3
"""生成重点二进制格式夹具（ELF32/64、大小端、PE32/PE32+）。

夹具是**手写字节**，不是用某个解析器反推出来的；生成脚本只负责布局与写入。
每个文件都带完整的节表/段表/符号表/导入表/导出表，供
`tests/cases/binary_formats.bs` 逐字段断言。

用法: python3 tests/tools/make_binary_fixtures.py
输出: tests/data/binary/{elf64_le.bin,elf64_ext.bin,elf32_le.bin,elf32_be.bin,
                         pe32.exe,pe64.exe}
"""
import os
import struct

OUT = os.path.join(os.path.dirname(__file__), "..", "data", "binary")


def put(buf, off, fmt, *vals):
    struct.pack_into(fmt, buf, off, *vals)


def cstr(buf, off, s):
    b = s.encode("utf-8") + b"\x00"
    buf[off:off + len(b)] = b
    return len(b)


# ----------------------------------------------------------------
# ELF64（小端）
# ----------------------------------------------------------------
def elf64(extended=False):
    b = bytearray(0x400)
    # ELF header
    b[0:4] = b"\x7fELF"
    b[4] = 2        # ELFCLASS64
    b[5] = 1        # ELFDATA2LSB
    b[6] = 1        # EV_CURRENT
    b[7] = 0        # ELFOSABI_NONE
    put(b, 16, "<H", 3)          # ET_DYN
    put(b, 18, "<H", 62)         # EM_X86_64
    put(b, 20, "<I", 1)
    put(b, 24, "<Q", 0x401000)   # e_entry
    put(b, 32, "<Q", 64)         # e_phoff
    put(b, 40, "<Q", 0x2C0)      # e_shoff
    put(b, 48, "<I", 0)
    put(b, 52, "<H", 64)         # e_ehsize
    put(b, 54, "<H", 56)         # e_phentsize
    put(b, 56, "<H", 2)          # e_phnum
    put(b, 58, "<H", 64)         # e_shentsize
    put(b, 60, "<H", 5)          # e_shnum
    put(b, 62, "<H", 4)          # e_shstrndx
    # program headers
    put(b, 64, "<IIQQQQQQ", 1, 5, 0, 0x400000, 0x400000, 0x200, 0x200, 0x1000)
    put(b, 120, "<IIQQQQQQ", 1, 6, 0x200, 0x401000, 0x401000, 0x100, 0x100, 0x1000)
    # section data
    b[0x200:0x220] = b"\x90" * 0x20
    strtab = b"\x00puts\x00foo\x00"
    b[0x220:0x220 + len(strtab)] = strtab
    # dynsym: null / local foo / global undef puts / global def foo
    put(b, 0x240, "<IBBHQQ", 0, 0, 0, 0, 0, 0)
    put(b, 0x258, "<IBBHQQ", 6, 0x02, 0, 1, 0x401000, 0x10)
    put(b, 0x270, "<IBBHQQ", 1, 0x12, 0, 0, 0, 0)
    put(b, 0x288, "<IBBHQQ", 6, 0x12, 0, 1, 0x401000, 0x10)
    shstr = b"\x00.text\x00.dynsym\x00.dynstr\x00.shstrtab\x00"
    b[0x2A0:0x2A0 + len(shstr)] = shstr
    # section headers at 0x2C0
    # 0: null
    if extended:
        put(b, 0x2C0, "<IIQQQQIIQQ", 0, 0, 0, 0, 0, 5, 4, 2, 0, 0)
        put(b, 60, "<H", 0)          # e_shnum = 0 -> 扩展计数
        put(b, 62, "<H", 0xFFFF)     # e_shstrndx = SHN_XINDEX
    else:
        put(b, 0x2C0, "<IIQQQQIIQQ", 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
    # 1 .text
    put(b, 0x300, "<IIQQQQIIQQ", 1, 1, 6, 0x401000, 0x200, 0x20, 0, 0, 16, 0)
    # 2 .dynsym
    put(b, 0x340, "<IIQQQQIIQQ", 7, 11, 2, 0x400220, 0x240, 96, 3, 1, 8, 24)
    # 3 .dynstr
    put(b, 0x380, "<IIQQQQIIQQ", 15, 3, 2, 0x400220, 0x220, len(strtab), 0, 0, 1, 0)
    # 4 .shstrtab
    put(b, 0x3C0, "<IIQQQQIIQQ", 23, 3, 0, 0, 0x2A0, len(shstr), 0, 0, 1, 0)
    return bytes(b)


# ----------------------------------------------------------------
# ELF32（小端 / 大端）
# ----------------------------------------------------------------
def elf32(big=False):
    e = ">" if big else "<"
    b = bytearray(0x200)
    b[0:4] = b"\x7fELF"
    b[4] = 1
    b[5] = 2 if big else 1
    b[6] = 1
    b[7] = 0
    put(b, 16, e + "H", 2)         # ET_EXEC
    put(b, 18, e + "H", 8 if big else 3)
    put(b, 20, e + "I", 1)
    put(b, 24, e + "I", 0x400000 if big else 0x8048000)
    put(b, 28, e + "I", 52)        # e_phoff
    put(b, 32, e + "I", 0x140)     # e_shoff
    put(b, 36, e + "I", 0)
    put(b, 40, e + "H", 52)
    put(b, 42, e + "H", 32)
    put(b, 44, e + "H", 1)         # e_phnum
    put(b, 46, e + "H", 40)
    put(b, 48, e + "H", 3)         # e_shnum
    put(b, 50, e + "H", 2)
    # program header PT_LOAD
    base = 0x400000 if big else 0x8048000
    put(b, 52, e + "IIIIIIII", 1, 0, base, base, 0x200, 0x200, 5, 0x1000)
    b[0x100:0x110] = b"\x90" * 0x10
    shstr = b"\x00.text\x00.shstrtab\x00"
    b[0x110:0x110 + len(shstr)] = shstr
    # section headers at 0x140
    put(b, 0x140, e + "IIIIIIIIII", 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
    put(b, 0x168, e + "IIIIIIIIII", 1, 1, 6, base, 0x100, 0x10, 0, 0, 4, 0)
    put(b, 0x190, e + "IIIIIIIIII", 7, 3, 0, 0, 0x110, len(shstr), 0, 0, 1, 0)
    return bytes(b)


# ----------------------------------------------------------------
# PE 公共
# ----------------------------------------------------------------
def pe_common(b, pe64, nsec=3):
    put(b, 0, "<H", 0x5A4D)
    put(b, 0x3C, "<I", 0x40)
    put(b, 0x40, "<I", 0x00004550)
    put(b, 0x44, "<HHIIIHH",
        0x8664 if pe64 else 0x14C, nsec,
        0x22334455 if pe64 else 0x12345678,
        0, 0,
        0xF0 if pe64 else 0xE0,
        0x0022 if pe64 else 0x0102)
    opt = 0x58
    put(b, opt, "<H", 0x020B if pe64 else 0x010B)
    put(b, opt + 16, "<I", 0x1000)     # AddressOfEntryPoint
    put(b, opt + 20, "<I", 0x1000)     # BaseOfCode
    if pe64:
        put(b, opt + 24, "<Q", 0x140000000)
    else:
        put(b, opt + 24, "<I", 0x2000) # BaseOfData
        put(b, opt + 28, "<I", 0x400000)
    put(b, opt + 32, "<I", 0x1000)     # SectionAlignment
    put(b, opt + 36, "<I", 0x200)      # FileAlignment
    put(b, opt + 56, "<I", 0x4000)     # SizeOfImage
    put(b, opt + 60, "<I", 0x400)      # SizeOfHeaders
    put(b, opt + 68, "<H", 2 if pe64 else 3)
    if pe64:
        put(b, opt + 108, "<I", 16)
        dd = opt + 112
    else:
        put(b, opt + 92, "<I", 16)
        dd = opt + 96
    # data directories: export / import
    put(b, dd + 0 * 8, "<II", 0x2000, 0x200)
    put(b, dd + 1 * 8, "<II", 0x3000, 0x100)
    # section table
    st = opt + (0xF0 if pe64 else 0xE0)
    put(b, st + 0, "<8sIIIIIIHHI", b".text", 0x20, 0x1000, 0x200, 0x400, 0, 0, 0, 0, 0x60000020)
    put(b, st + 40, "<8sIIIIIIHHI", b".rdata", 0x200, 0x2000, 0x200, 0x600, 0, 0, 0, 0, 0x40000040)
    put(b, st + 80, "<8sIIIIIIHHI", b".idata", 0x200, 0x3000, 0x200, 0x800, 0, 0, 0, 0, 0xC0000040)
    return opt


def pe32():
    b = bytearray(0xA00)
    pe_common(b, False)
    # .text
    b[0x400:0x420] = b"\x90" * 0x20
    # export directory (RVA 0x2000 / file 0x600)
    put(b, 0x600, "<IIHHIIIIIII", 0, 0, 0, 0, 0x2100, 5, 1, 1, 0x2040, 0x2044, 0x2048)
    put(b, 0x640, "<I", 0x1000)
    put(b, 0x644, "<I", 0x2060)
    put(b, 0x648, "<H", 0)
    cstr(b, 0x660, "Demo")
    cstr(b, 0x700, "demo.dll")
    # import directory (RVA 0x3000 / file 0x800)
    put(b, 0x800, "<IIIII", 0x3020, 0, 0, 0x3060, 0x3040)
    put(b, 0x814, "<IIIII", 0, 0, 0, 0, 0)
    put(b, 0x820, "<I", 0x3080)
    put(b, 0x824, "<I", 0x80000007)
    put(b, 0x828, "<I", 0)
    put(b, 0x840, "<I", 0x3080)
    put(b, 0x844, "<I", 0x80000007)
    put(b, 0x848, "<I", 0)
    cstr(b, 0x860, "KERNEL32.dll")
    put(b, 0x880, "<H", 1)
    cstr(b, 0x882, "ExitProcess")
    return bytes(b)


def pe64():
    b = bytearray(0xA00)
    pe_common(b, True)
    b[0x400:0x420] = b"\x90" * 0x20
    # export directory: 2 named exports, second is a forwarder
    put(b, 0x600, "<IIHHIIIIIII", 0, 0, 0, 0, 0x2100, 1, 2, 2, 0x2040, 0x2048, 0x2050)
    put(b, 0x640, "<II", 0x1000, 0x2080)
    put(b, 0x648, "<II", 0x2060, 0x2068)
    put(b, 0x650, "<HH", 0, 1)
    cstr(b, 0x660, "Demo")
    cstr(b, 0x668, "Forwarded")
    cstr(b, 0x680, "OTHER.Func")
    cstr(b, 0x700, "demo64.dll")
    # import directory
    put(b, 0x800, "<IIIII", 0x3020, 0, 0, 0x3060, 0x3040)
    put(b, 0x814, "<IIIII", 0, 0, 0, 0, 0)
    put(b, 0x820, "<Q", 0x3080)
    put(b, 0x828, "<Q", 0x8000000000000007)
    put(b, 0x830, "<Q", 0)
    put(b, 0x840, "<Q", 0x3080)
    put(b, 0x848, "<Q", 0x8000000000000007)
    put(b, 0x850, "<Q", 0)
    cstr(b, 0x860, "KERNEL32.dll")
    put(b, 0x880, "<H", 1)
    cstr(b, 0x882, "ExitProcess")
    return bytes(b)


def main():
    os.makedirs(OUT, exist_ok=True)
    files = {
        "elf64_le.bin": elf64(False),
        "elf64_ext.bin": elf64(True),
        "elf32_le.bin": elf32(False),
        "elf32_be.bin": elf32(True),
        "pe32.exe": pe32(),
        "pe64.exe": pe64(),
    }
    for name, data in files.items():
        p = os.path.join(OUT, name)
        with open(p, "wb") as f:
            f.write(data)
        print("%-16s %5d bytes" % (name, len(data)))


if __name__ == "__main__":
    main()
