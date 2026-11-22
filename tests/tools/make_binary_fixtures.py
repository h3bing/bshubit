#!/usr/bin/env python3
"""生成重点二进制格式夹具（ELF32/64、大小端、PE32/PE32+）。

夹具是**手写字节**，不是用某个解析器反推出来的；生成脚本只负责布局与写入。
每个文件都带完整的节表/段表/符号表/导入表/导出表，供
`tests/cases/binary_formats.bs` 逐字段断言。

除十三份「该解开的」之外还产 **25 份「该拒解的」**（`r_*`）：解析器的越界/上限/名字/魔数
判据全在拒解那一侧，而案体过去只有接受档 ⇒ 那些守卫**一条都没被量过**。
每份 `r_*` 都由**好件改一处**得来，改动点写在名字与注释里；同一处改动另由
binutils（`readelf` / `objdump`）**独立判一次**：裁判说坏才算坏，自家判据不算证人。

另有两份「边界扩展」接受档：`elf64_phnum.bin`（`e_phnum=PN_XNUM`，真条数放
0 号节 `sh_info`）与 `pe_dirs_short.exe`（`NumberOfRvaAndSizes=0`，optsz 给满），
各见证一条 clamp/扩展分支 —— 它们不是拒解档，是**让分支第一次被读到**的接受档。

用法: python3 tests/tools/make_binary_fixtures.py
输出: tests/data/binary/{elf64_le.bin,elf64_ext.bin,elf32_le.bin,elf32_be.bin,
                         pe32.exe,pe64.exe, r_*.bin}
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
def elf64(extended=False, phnum_xnum=False):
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
    put(b, 56, "<H", 0xFFFF if phnum_xnum else 2)   # e_phnum（PN_XNUM 档）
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
        # 扩展节表：0 号节的 sh_size 放**条数**、sh_link 放 shstrndx；sh_info 留 0
        # （写 2 会被 readelf 判成「info 字段非法」的告警 —— 夹具自己要先把规范写对，
        #   否则「裁判有意见」这件事就永远分不清是它的毛病还是我们的毛病）。
        put(b, 0x2C0, "<IIQQQQIIQQ", 0, 0, 0, 0, 0, 5, 4, 0, 0, 0)
        put(b, 60, "<H", 0)          # e_shnum = 0 -> 扩展计数
        put(b, 62, "<H", 0xFFFF)     # e_shstrndx = SHN_XINDEX
    else:
        put(b, 0x2C0, "<IIQQQQIIQQ", 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
        if phnum_xnum:
            # PN_XNUM 扩展档：e_phnum = 0xFFFF，真条数放在 0 号节的 sh_info（0x2C0+44）。
            # ★本夹具的 e_shnum 仍是普通小值（5）——它只见证 phnum 这一条扩展路，
            #   不把 e_shnum==0 / e_shstrndx==SHN_XINDEX 那两条已收的邻居混进来。
            put(b, 0x2C0 + 44, "<I", 2)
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


# COFF 符号记录：8 字节名 + Value + SectionNumber + Type + StorageClass + AuxCount
def put_coff_sym(b, off, name8, value, secnum, typ, storage, aux):
    put(b, off, "<8sIHHBB", name8, value, secnum & 0xFFFF, typ, storage, aux)


def put_coff_str(b, off, text):
    """写 COFF 字符串表：头 4 字节 = 含头在内的总长，随后是 NUL 结尾字符串。"""
    raw = text.encode("utf-8") + b"\x00"
    put(b, off, "<I", 4 + len(raw))
    b[off + 4:off + 4 + len(raw)] = raw
    return 4 + len(raw)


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
    # 导入目录（RVA 0x3000 / 文件 0x800）：两个描述子 —— 真的那个 + 全零 terminator。
    # ★ILT 必须排在 terminator **之后**：描述子每个 20 字节，第二个占 0x814..0x827，
    # 把 ILT 放在 0x820 就会盖掉它的 Name/FirstThunk 两格 ⇒ 那不再是全零 terminator，
    # 解析器按 `oft==0` 退回用 FirstThunk（此时是 ILT 的值 0x80000007）当 RVA 换算，
    # 当场 RANGE 失败，**整份 PE 被拒**（原样就是这样：pe32/pe64 两格一直空着）。
    put(b, 0x800, "<IIIII", 0x3030, 0, 0, 0x3060, 0x3040)
    put(b, 0x814, "<IIIII", 0, 0, 0, 0, 0)
    put(b, 0x830, "<I", 0x3080)
    put(b, 0x834, "<I", 0x80000007)
    put(b, 0x838, "<I", 0)
    put(b, 0x840, "<I", 0x3080)
    put(b, 0x844, "<I", 0x80000007)
    put(b, 0x848, "<I", 0)
    cstr(b, 0x860, "KERNEL32.dll")
    put(b, 0x880, "<H", 1)
    cstr(b, 0x882, "ExitProcess")
    # COFF 符号表（T-BIN-COFF）：PE 映像的 COFF 头里 psym/nsym 一直读出来却没人用。
    # 六条记录 = 四个真符号 + 两条辅助记录（`.file` / `.text` 各 1 条）；辅助记录
    # 不物化，但必须正确跳过，否则 `.text` 之后的下标会错位。
    #   [0] .file  StorageClass=103(FILE)   SectionNumber=-2(DEBUG) aux=1
    #   [2] .text  StorageClass=3(STATIC)   SectionNumber=1          aux=1
    #   [4] _main  StorageClass=2(EXTERNAL) SectionNumber=1  Type=0x20(函数)
    #   [5] 长名（前 4 字节 0 + 串表偏移 4）
    sym = 0x900
    put_coff_sym(b, sym + 0 * 18, b".file\x00\x00\x00", 0, -2, 0, 103, 1)
    # [1] 辅助记录留全零
    put_coff_sym(b, sym + 2 * 18, b".text\x00\x00\x00", 0, 1, 0, 3, 1)
    # [3] 辅助记录留全零
    put_coff_sym(b, sym + 4 * 18, b"_main\x00\x00\x00", 0x1000, 1, 0x20, 2, 0)
    put_coff_sym(b, sym + 5 * 18, b"\x00\x00\x00\x00\x04\x00\x00\x00", 0, 0, 0, 2, 0)
    put_coff_str(b, sym + 6 * 18, "long_symbol_name")
    put(b, 0x4C, "<I", sym)     # PointerToSymbolTable
    put(b, 0x50, "<I", 6)       # NumberOfSymbols（含两条辅助记录）
    return bytes(b)


def pe_dirs_short():
    """NumberOfRvaAndSizes=0 的短目录档（T-BIN-NRVA）。

    ★`ndir` 的 clamp 有两半：先夹 PE_DIR_MAX(16)、再按 optsz 反夹。四份 PE 夹具
      的 nrva 恰好 ≥16 ⇒ 两半都不进入，而「短目录只解前几档」这条路从未被读过。
      本档把 nrva 写成 0（optsz 给满 0xE0）：export(0)/import(1) 两档都不存在，
      于是 `imports`/`exports` 必须为空而文件**照解**。
    ★字节里的目录项原样保留（仍指向真数据）—— 这样 `ndir_no_clamp` 注入把 ndir
      强按 16 时会真解出导入/导出，红在 `imports`/`exports` 两格上。
    """
    b = bytearray(pe32())
    put(b, 0x58 + 92, "<I", 0)      # NumberOfRvaAndSizes
    return bytes(b)


def pe64():
    b = bytearray(0xA00)
    pe_common(b, True)
    b[0x400:0x420] = b"\x90" * 0x20
    # 导出目录：三条命名导出 —— ① 普通函数、② **转发**（func RVA 落在目录自己里面）、
    # ③ **RVA 在目录之外**（落在 .idata）的普通函数。
    # ★第三条是「转发判据的上界」唯一的证人：判据写成 `func_rva >= dir_rva` 而丢掉上界时，
    #   ①（0x1000 < 0x2000）照旧不受影响、②照旧是转发 ⇒ 只有③会被当成字符串去解引用，
    #   读出 .idata 里那 2 字节的 hint（0x01 0x00）当名字。两条导出的老夹具**量不到这一格**。
    #   布局：aof@0x2040 ×3、aon@0x2050 ×3、aoo@0x2060 ×3，名字表 0x670/0x678/0x688，
    #   转发字符串 0x690（= ②的 func RVA 0x2090），目录名 0x700。
    put(b, 0x600, "<IIHHIIIIIII", 0, 0, 0, 0, 0x2100, 1, 3, 3, 0x2040, 0x2050, 0x2060)
    put(b, 0x640, "<III", 0x1000, 0x2090, 0x3080)
    put(b, 0x650, "<III", 0x2070, 0x2078, 0x2088)
    put(b, 0x660, "<HHH", 0, 1, 2)
    cstr(b, 0x670, "Demo")
    cstr(b, 0x678, "Forwarded")
    cstr(b, 0x688, "Far")
    cstr(b, 0x690, "OTHER.Func")
    cstr(b, 0x700, "demo64.dll")
    # 导入目录：同 pe32 那一格 —— ILT 必须躲开 0x814..0x827 的全零 terminator。
    # 64 位下每个 thunk 8 字节，三个正好填 0x828..0x83F，紧邻 0x840 的 IAT。
    put(b, 0x800, "<IIIII", 0x3028, 0, 0, 0x3060, 0x3040)
    put(b, 0x814, "<IIIII", 0, 0, 0, 0, 0)
    put(b, 0x828, "<Q", 0x3080)
    put(b, 0x830, "<Q", 0x8000000000000007)
    put(b, 0x838, "<Q", 0)
    put(b, 0x840, "<Q", 0x3080)
    put(b, 0x848, "<Q", 0x8000000000000007)
    put(b, 0x850, "<Q", 0)
    cstr(b, 0x860, "KERNEL32.dll")
    put(b, 0x880, "<H", 1)
    cstr(b, 0x882, "ExitProcess")
    # COFF 符号表：两档记录，其中一条是长名（偏移 4），另一条带节号。
    sym = 0x900
    put_coff_sym(b, sym + 0 * 18, b"_start\x00\x00", 0x1000, 1, 0x20, 2, 0)
    put_coff_sym(b, sym + 1 * 18, b"\x00\x00\x00\x00\x04\x00\x00\x00", 0, 0, 0, 2, 0)
    put_coff_str(b, sym + 2 * 18, "pe64_long_symbol")
    put(b, 0x4C, "<I", sym)
    put(b, 0x50, "<I", 2)
    return bytes(b)


# ----------------------------------------------------------------
# Mach-O 64 位（小端）—— T-BIN-MACHO（§308）
# ----------------------------------------------------------------
def macho_le():
    """手工 Mach-O：MH_MAGIC_64 / x86_64 / MH_EXECUTE / LC_SEGMENT_64（2 节）+
    LC_SYMTAB（2 符号 + 串表）。★独立裁判 = `macholib`（见 `check_with_macholib`）；
    本函数是这份夹具的**唯一**出处，改字节请连裁判读数一起改。

    布局（全部小端）：
      0x00 mach_header_64（32 字节）
      0x20 LC_SEGMENT_64（cmd=0x19，cmdsize=72+2×80=232）
           0x28 segname[16] "__TEXT"；0x38 vmaddr/vmsize/fileoff/filesize；
           0x58 maxprot/initprot/nsects/flags；0x68 节表（每条 80 字节）
      0x108 LC_SYMTAB（cmd=2，cmdsize=24）
      0x120 nlist_64[2]（每条 16 字节）；0x140 串表（13 字节）
    """
    b = bytearray(0x2000)
    put(b, 0x00, "<I", 0xFEEDFACF)      # MH_MAGIC_64
    put(b, 0x04, "<I", 0x01000007)      # CPU_TYPE_X86_64（高 bit = 64-bit 架构标记）
    put(b, 0x08, "<I", 0x000004)        # CPU_SUBTYPE_X86_64
    put(b, 0x0C, "<I", 2)               # MH_EXECUTE
    put(b, 0x10, "<I", 2)               # ncmds
    put(b, 0x14, "<I", 256)             # sizeofcmds = 232 + 24
    put(b, 0x18, "<I", 0)               # flags
    put(b, 0x1C, "<I", 0)               # reserved
    put(b, 0x20, "<II", 0x19, 232)      # LC_SEGMENT_64
    cstr(b, 0x28, "__TEXT")
    put(b, 0x38, "<QQQQ", 0x100000000, 0x1000, 0, 0x1000)
    put(b, 0x58, "<IIII", 7, 7, 2, 1)

    def sect(base, name, seg, addr, size, off, align, flags):
        # section_64：sectname[16] + segname[16] + addr(8) + size(8) + offset(4)
        #   + align(4) + reloff(4) + nreloc(4) + flags(4) + reserved1/2/3(4×3) = 80
        cstr(b, base, name)
        cstr(b, base + 16, seg)
        put(b, base + 32, "<Q", addr)
        put(b, base + 40, "<Q", size)
        put(b, base + 48, "<I", off)
        put(b, base + 52, "<I", align)
        put(b, base + 56, "<I", 0)
        put(b, base + 60, "<I", 0)
        put(b, base + 64, "<I", flags)
        put(b, base + 68, "<I", 0)
        put(b, base + 72, "<I", 0)
        put(b, base + 76, "<I", 0)

    sect(0x68, "__text", "__TEXT", 0x100000000, 0x1000, 0, 0x1000, 1)
    sect(0xB8, "__data", "__DATA", 0x100001000, 0x200, 0x1000, 0x10, 0)
    # LC_SYMTAB @0x108：cmd/cmdsize + symoff/nsyms/stroff/strsize
    put(b, 0x108, "<IIIIII", 0x2, 24, 0x120, 2, 0x140, 13)
    # nlist_64：n_strx(4) + n_type(1) + n_sect(1) + n_desc(2) + n_value(8)
    put(b, 0x120, "<IBBHQ", 1, 0x0F, 1, 0, 0x100000000)
    put(b, 0x130, "<IBBHQ", 7, 0x0F, 2, 0, 0x100001000)
    # 串表（13 字节，含首字节 NUL）：索引 1 = "_main"、索引 7 = "_data"
    b[0x140:0x14D] = b"\x00_main\x00_data\x00"
    return bytes(b)


# ----------------------------------------------------------------
# Mach-O 32 位（小端 / 大端）—— §309
# ----------------------------------------------------------------
def macho32(be=False):
    """手工 32 位 Mach-O：MH_MAGIC 或 MH_CIGAM / x86 / MH_EXECUTE /
    LC_SEGMENT（2 节）+ LC_SYMTAB（2 符号 + 串表）。

    ★32 位与 64 位的差别全在**布局**：段头 56（不是 72）、节表 68（不是 80）、
    nlist 12（不是 16）、n_value 4 字节（不是 8）。be=True 时所有多字节字段按
    大端写（文件以 MH_CIGAM 开头），用同一份字节同时钉住端序分支。
    """
    E = ">" if be else "<"
    b = bytearray(0x1000)
    put(b, 0x00, E + "I", 0xFEEDFACE)   # MH_MAGIC（LE）/ MH_CIGAM（BE）
    put(b, 0x04, E + "I", 7)            # CPU_TYPE_X86
    put(b, 0x08, E + "I", 3)            # CPU_SUBTYPE_X86_ALL
    put(b, 0x0C, E + "I", 2)            # MH_EXECUTE
    put(b, 0x10, E + "I", 2)            # ncmds
    put(b, 0x14, E + "I", 192 + 24)     # sizeofcmds = (56+2×68) + 24
    put(b, 0x18, E + "I", 0)            # flags
    # LC_SEGMENT @0x1C，cmdsize = 56 + 2×68 = 192
    put(b, 0x1C, E + "II", 0x1, 192)
    cstr(b, 0x24, "__TEXT")
    put(b, 0x34, E + "IIII", 0x1000, 0x2000, 0, 0x1000)
    put(b, 0x44, E + "IIII", 7, 7, 2, 1)

    def sect(base, name, seg, addr, size, off, align, flags):
        # section（32）：sectname[16]+segname[16]+addr(4)+size(4)+offset(4)
        #   +align(4)+reloff(4)+nreloc(4)+flags(4)+reserved1/2(4×2) = 68
        cstr(b, base, name)
        cstr(b, base + 16, seg)
        put(b, base + 32, E + "I", addr)
        put(b, base + 36, E + "I", size)
        put(b, base + 40, E + "I", off)
        put(b, base + 44, E + "I", align)
        put(b, base + 48, E + "I", 0)      # reloff
        put(b, base + 52, E + "I", 0)      # nreloc
        put(b, base + 56, E + "I", flags)
        put(b, base + 60, E + "I", 0)      # reserved1
        put(b, base + 64, E + "I", 0)      # reserved2

    sect(0x54, "__text", "__TEXT", 0x1000, 0x1000, 0, 0x1000, 1)
    sect(0x98, "__data", "__DATA", 0x2000, 0x200, 0x1000, 0x10, 0)
    # LC_SYMTAB @0xDC
    put(b, 0xDC, E + "IIIIII", 0x2, 24, 0x100, 2, 0x118, 13)
    # nlist（32）：n_strx(4)+n_type(1)+n_sect(1)+n_desc(2)+n_value(4) = 12
    put(b, 0x100, E + "IBBHI", 1, 0x0F, 1, 0, 0x1000)
    put(b, 0x10C, E + "IBBHI", 7, 0x0F, 2, 0, 0x2000)
    b[0x118:0x118 + 13] = b"\x00_main\x00_data\x00"
    return bytes(b)


# ----------------------------------------------------------------
# Mach-O FAT 容器（首个架构 = 64 位小端切片）—— §309
# ----------------------------------------------------------------
def macho_fat():
    """手工 FAT：`fat_header` + 一条 `fat_arch`，负载区放 `macho_le()` 的字节。

    ★FAT 头与 `fat_arch` 表**按大端**写（苹果规范）；解析器此前两种 magic 都按
    小端读字段 —— 只因没有 FAT 夹具，这个错向一直没人量到（§309）。这里同时钉住
    「首架构的 offset 必须被真的用上」：切片放在 0x1000，不是 0。
    """
    inner = macho_le()
    b = bytearray(0x1000 + len(inner))
    put(b, 0, ">I", 0xCAFEBABE)          # FAT_MAGIC（大端）
    put(b, 4, ">I", 1)                   # nfat_arch
    put(b, 8, ">IIIII", 0x01000007, 3, 0x1000, len(inner), 12)
    b[0x1000:0x1000 + len(inner)] = inner
    return bytes(b)


# ----------------------------------------------------------------
# Mach-O 64 位 + LC_MAIN（入口点）—— §315
# ----------------------------------------------------------------
def macho_main():
    """手工 Mach-O：`LC_SEGMENT_64`（1 节）+ `LC_MAIN`（entryoff=0x100）+ `LC_SYMTAB`。

    ★`HubBinary.entry` 在 ELF/PE 侧都有真读数，Mach-O 侧此前恒 0：`LC_MAIN` 是
    `cmd=0x80000028` 的入口点命令，`entryoff` 相对 `__TEXT` 文件起点 ⇒ 绝对入口 =
    映像基址 + entryoff（本例 0x100000000 + 0x100 = 0x100000100）。独立裁判
    `macholib` 的 `entry_point_command.entryoff` 给出同一个 0x100（§209）。
    """
    b = bytearray(0x1000)
    # 头（32 字节）：3 条命令，sizeofcmds = 152 + 24 + 24 = 200
    put(b, 0x00, "<I", 0xFEEDFACF)
    put(b, 0x04, "<I", 0x01000007)      # CPU_TYPE_X86_64
    put(b, 0x08, "<I", 0x000003)        # CPU_SUBTYPE_X86_64_ALL
    put(b, 0x0C, "<I", 2)               # MH_EXECUTE
    put(b, 0x10, "<I", 3)               # ncmds
    put(b, 0x14, "<I", 152 + 24 + 24)   # sizeofcmds
    put(b, 0x18, "<I", 0)
    put(b, 0x1C, "<I", 0)
    # LC_SEGMENT_64 @0x20：72 + 1×80 = 152
    put(b, 0x20, "<II", 0x19, 152)
    cstr(b, 0x28, "__TEXT")
    put(b, 0x38, "<QQQQ", 0x100000000, 0x1000, 0, 0x1000)
    put(b, 0x58, "<IIII", 7, 7, 1, 0)
    # section_64 @0x68（__text，64 字节代码）
    cstr(b, 0x68, "__text")
    cstr(b, 0x78, "__TEXT")
    put(b, 0x88, "<Q", 0x100000000)     # addr
    put(b, 0x90, "<Q", 0x100)           # size
    put(b, 0x98, "<I", 0)               # offset（相对切片；非 FAT 即文件偏移）
    put(b, 0x9C, "<I", 4)               # align
    put(b, 0xA0, "<I", 0)               # reloff
    put(b, 0xA4, "<I", 0)               # nreloc
    put(b, 0xA8, "<I", 0x80000400)      # S_ATTR_PURE|SOME_INSTRUCTIONS
    put(b, 0xAC, "<I", 0)
    put(b, 0xB0, "<I", 0)
    put(b, 0xB4, "<I", 0)
    # LC_MAIN @0xB8：cmd/cmdsize + entryoff + stacksize
    put(b, 0xB8, "<IIQQ", 0x80000028, 24, 0x100, 0)
    # LC_SYMTAB @0xD0：symoff=0xE8 / nsyms=1 / stroff=0xF8 / strsize=7
    put(b, 0xD0, "<IIIIII", 0x2, 24, 0xE8, 1, 0xF8, 7)
    put(b, 0xE8, "<IBBHQ", 1, 0x0F, 1, 0, 0x100000100)   # nlist_64: _main
    b[0xF8:0xF8 + 7] = b"\x00_main\x00"
    return bytes(b)


def check_with_macholib(names, reject_names=()):
    """★Mach-O 的独立裁判（§209）：binutils 读不了 Mach-O ⇒ 用 python `macholib`。

    读数与 binutils 那套同形：**接受档**解析成功 = agree（有外部证人）、抛异常 =
    broken（硬失败，说明夹具和裁判反向不一致）；**拒解档**抛异常 = agree（裁判也说坏）、
    解析成功 = 那才是反向不一致。★没装 macholib 不硬失败 —— 它是 pip 依赖、不是门禁
    用具，但会当场印一行「本轮没有独立裁判读数」。
    """
    try:
        from macholib.MachO import MachO
        from macholib.SymbolTable import SymbolTable
    except Exception as e:
        print("   （macholib 未安装 ⇒ Mach-O 夹具本轮没有独立裁判读数：%s）" % e)
        return []
    rows = []
    for name in names:
        path = os.path.join(OUT, name)
        try:
            m = MachO(path)
        except Exception as e:
            if name in reject_names:
                rows.append((name, "agree", "macholib: %s" % e))
                print("   读数（macholib，拒解档判坏）: %-18s %s" % (name, e))
            else:
                rows.append((name, "broken", "macholib: %s" % e))
            continue
        rows.append((name, "ok", ""))
        print("   读数（macholib）: %-18s archs=%d" % (name, len(m.headers)))
        for h in m.headers:
            print("      HDR magic=%08x cputype=0x%x filetype=%d ncmds=%d" % (
                h.MH_MAGIC, h.header.cputype, h.header.filetype, h.header.ncmds))
            for c in h.commands:
                cmd = c[0]
                if cmd.cmd == 0x19 or cmd.cmd == 0x1:
                    s = c[1]
                    print("        SEG%d %s vmaddr=%x vmsize=%x fileoff=%x filesize=%x nsects=%d flags=%d" % (
                        64 if cmd.cmd == 0x19 else 32,
                        s.segname.strip(b"\x00").decode(), s.vmaddr, s.vmsize,
                        s.fileoff, s.filesize, s.nsects, s.flags))
                    for sec in c[2]:
                        print("          SEC %s %s addr=%x size=%x off=%x align=%x flags=%x" % (
                            sec.segname.strip(b"\x00").decode(),
                            sec.sectname.strip(b"\x00").decode(),
                            sec.addr, sec.size, sec.offset, sec.align, sec.flags))
                elif cmd.cmd == 0x2:
                    st = c[1]
                    print("        SYMTAB symoff=%x nsyms=%d stroff=%x strsize=%x" % (
                        st.symoff, st.nsyms, st.stroff, st.strsize))
                elif cmd.cmd == 0x80000028:
                    ep = c[1]
                    print("        MAIN entryoff=%x stacksize=%x" % (
                        ep.entryoff, ep.stacksize))
            # FAT 的负载在窗口内是偏移过的；SymbolTable 自己会按 header.offset 定位。
            try:
                for sym, nm in SymbolTable(m, h).nlists:
                    o = getattr(sym, "_objects_", {})
                    print("          SYM n_strx=%s n_type=0x%02x n_sect=%s n_value=%x name=%s" % (
                        o.get("n_un"), o.get("n_type"), o.get("n_sect"),
                        o.get("n_value"), nm.decode()))
            except Exception as e:
                print("          （macholib 符号表读数失败：%s）" % e)
    return rows


def rejects(good):
    """从好件**各改一处**得到「该拒解」档；名字里就写着改的是哪一处。"""
    r = {}

    def bad(name, src, fn):
        b = bytearray(good[src])
        fn(b)
        r[name] = bytes(b)

    # ---- ELF 侧 ----
    # ① 头不够长：ELF64 头是定长 64 字节，这里只留 56 —— 少的正是 `e_shstrndx`。
    #    ★这一格同时是 §288 那条「偏移当尺寸」缺陷的证人：把 40/52（那是
    #    `e_ehsize` **这个字段的偏移**）当头长读时，这份文件能过长度关。
    r["r_elf_trunchead.bin"] = good["elf64_le.bin"][:56]
    # ② EI_CLASS 非法（3 既不是 32 也不是 64）
    bad("r_elf_class.bin", "elf64_le.bin", lambda b: b.__setitem__(4, 3))
    # ③ EI_DATA 非法（9 既不是 LE 也不是 BE）
    bad("r_elf_data.bin", "elf64_le.bin", lambda b: b.__setitem__(5, 9))
    # ④ 魔数第三位改坏（0x7F 'E' 'X' 'F'）⇒ 连格式都认不出来
    bad("r_elf_magic.bin", "elf64_le.bin", lambda b: b.__setitem__(2, ord("X")))
    # ⑤ e_shnum 越政策上限（4096）：条数写成 5000
    bad("r_elf_shnum.bin", "elf64_le.bin", lambda b: put(b, 60, "<H", 5000))
    # ⑥ e_phnum 越政策上限（1024）：条数写成 2000
    bad("r_elf_phnum.bin", "elf64_le.bin", lambda b: put(b, 56, "<H", 2000))
    # ⑦ e_shstrndx 指到不是 SHT_STRTAB 的节上（.text 的 type=PROGBITS）
    bad("r_elf_shstrndx.bin", "elf64_le.bin", lambda b: put(b, 62, "<H", 1))
    # ⑧ 节表整体伸出文件外：e_shoff 写成 0x3F0（4 条 × 64 字节放不下）
    bad("r_elf_shoff.bin", "elf64_le.bin", lambda b: put(b, 40, "<Q", 0x3F0))
    # ⑧b 节表**尾端**伸出文件外：条数 5→6（0x2C0 + 6×64 = 0x440 > 0x400），
    #     起点合法、前 5 格合法，只有第 6 格在文件外 —— 这是「按条数算总长」那一族的
    #     标准形状（`r_elf_shoff` 是整张表搬出去，这一格是表太长）。readelf 也判错：
    #     "Reading 384 bytes extends past end of file for section headers" ⇒ 外部证人在场。
    bad("r_elf_shnum_partial.bin", "elf64_le.bin", lambda b: put(b, 60, "<H", 6))

    # ---- PE 侧 ----
    # ⑨ `PE\0\0` 签名第四字节改坏 ⇒ 探测阶段就当不是 PE
    bad("r_pe_sig.bin", "pe32.exe", lambda b: put(b, 0x40, "<I", 0x00004551))
    # ⑩ e_lfanew 指到文件外（0xF000 > 文件大小 0xA00）
    bad("r_pe_lfanew.bin", "pe32.exe", lambda b: put(b, 0x3C, "<I", 0xF000))
    # ⑪ SizeOfOptionalHeader 短于 72 ⇒ 连 magic 之外的必需字段都放不下
    bad("r_pe_optsz.bin", "pe32.exe", lambda b: put(b, 0x54, "<H", 71))
    # ⑫ NumberOfSections 越政策上限（4096）
    bad("r_pe_nsec.bin", "pe32.exe", lambda b: put(b, 0x46, "<H", 5000))
    # ⑬ 节表本身伸出文件外：nsec=100（在限内）但 138+100×40 越过 0xA00
    bad("r_pe_secoob.bin", "pe32.exe", lambda b: put(b, 0x46, "<H", 100))
    # ⑯ COFF 符号表整体伸出文件外：psym=0x9F0、nsym=64 ⇒ 0x9F0 + 1152 > 0xA00。
    bad("r_pe_symtab_oob.bin", "pe32.exe",
        lambda b: (put(b, 0x4C, "<I", 0x9F0), put(b, 0x50, "<I", 64)))
    # ⑰ COFF 字符串表长度字段撒谎：表头说 1 MiB，文件只剩 0xA00。
    #     ★这是「偏移当尺寸」家族在新落位上的守卫（串表头 4 字节是总长，不是偏移）。
    bad("r_pe_symstr_oob.bin", "pe32.exe",
        lambda b: put(b, 0x900 + 6 * 18, "<I", 0x100000))
    # ⑱ NumberOfSymbols 越过政策上限（BIN_MAX_SYMBOLS = 262144）。
    bad("r_pe_symlimit.bin", "pe32.exe", lambda b: put(b, 0x50, "<I", 300000))
    # ⑭/⑮ 数据目录的 RVA 落在任何节之外 ⇒ RVA→偏移换算失败。
    #     pe32 的目录表起点 = opt + 96 = 0x58 + 96 = **0xB8**（不是 0xF8：那是目录 7
    #     的槽位，本解析器不看它，改了等于没改 —— 写错偏移时「拒解档不拒」是当场露的）。
    DIR0 = 0x58 + 96
    bad("r_pe_impoob.bin", "pe32.exe", lambda b: put(b, DIR0 + 8, "<I", 0x9000))
    bad("r_pe_expobb.bin", "pe32.exe", lambda b: put(b, DIR0 + 0, "<I", 0x9000))

    # ---- Mach-O 侧 ----
    # ⑲ 头不够长：只留 8 字节（magic + cputype），64 位头要 32 字节 ⇒ TRUNC。
    r["r_macho_trunc.bin"] = good["macho_le.bin"][:8]
    # ⑳ FAT 的 nfat_arch 越政策上限（16）：写成 17 ⇒ LIMIT。
    bad("r_macho_fat_nfat.bin", "macho_fat.bin", lambda b: put(b, 4, ">I", 17))
    # ㉑ 32 位段命令的 cmdsize 小于命令头（4 < 8）⇒ TABLE（32 位分支自己的守卫）。
    bad("r_macho32_cmdsize.bin", "macho32_le.bin", lambda b: put(b, 0x20, "<I", 4))
    # ㉒ FAT 表被截断：头和半条 `fat_arch` 共 24 字节，而一条 `fat_arch` 要 20 字节、
    #     表从 +8 起 ⇒ 28 字节才够。★此前只查 +8 的 8 字节，随后从 +16/+20 读首片
    #     offset/size ⇒ 越界读；补整表守卫后这里是 TRUNC（不是 RANGE）。
    r["r_macho_fat_short.bin"] = good["macho_fat.bin"][:24]
    # ㉓ LC_MAIN 的 cmdsize 小于 24 ⇒ TABLE（入口点命令自己的长度守卫）。
    bad("r_macho_main_short.bin", "macho_main.bin", lambda b: put(b, 0xBC, "<I", 16))
    # ㉕ 符号的 `n_strx` 恰好等于 `strsize`（越界一格）⇒ NAME(-9)。★这一格此前是
    #    「静默回空名」：ELF/PE 都按名字越界拒解，Mach-O 却把坏 strx 读成「没名字」，
    #    坏档与无名符号在读出口上分不开（§316）。macholib 同样判坏（strx 索引越界）。
    bad("r_macho_strx.bin", "macho_main.bin", lambda b: put(b, 0xE8, "<I", 7))
    return r


def check_with_binutils(names):
    """★裁判必须是别人（§209）：每份档都让 binutils 独立读一遍。

    读数是**三档**而不是「同向/不同向」两档，因为 binutils 对坏件并不一律回非零：
      agree  —— 它自己就报错/警告（或退出码非零）⇒ 这一格的「坏」有外部证人；
      silent —— 它一声不吭（退出码 0、stderr 干净）⇒ 只有自家判据在拒，**这仍然值得
                入库**（政策上限、规范里的额外守卫本来就可能比 binutils 严），但证人
                缺位要当场数出来、记进账本，不能混在「全绿」里（§287 那一族）；
      missing—— 裁判没跑成（没装 / 超时 / 文件不存在）⇒ 硬失败：拿一个没发生的读数
                给自己背书，正是空转门禁的形状。
    接受档那一侧同向反过来读：binutils 报错而我们**接受**，才是真不一致 ⇒ 硬失败。
    """
    import re
    import subprocess
    rows = []
    for name in names:
        path = os.path.join(OUT, name)
        if name == "elf64_phnum.bin":
            # PN_XNUM 的裁判改用 objdump：GNU readelf 2.38 在 `-h` 里**同时**印出
            # 「Number of program headers: 65535 (2)」（扩展被它认了），但 `-h -S`
            # 仍按 raw 0xffff 报 Error ⇒ 拿它当接受档裁判会误判成反向不一致。
            # objdump -h 把同一份字节读得干干净净，故本档以 objdump 为裁判。
            cmd = ["objdump", "-h", path]
        elif "elf" in name:
            cmd = ["readelf", "-h", "-S", path]
        else:
            cmd = ["objdump", "-x", path]
        try:
            p = subprocess.run(cmd, capture_output=True, timeout=20)
        except Exception as e:
            rows.append((name, "missing", "judge missing: %s" % e))
            continue
        err = p.stderr.decode("utf-8", "replace")
        out = p.stdout.decode("utf-8", "replace")
        hit = re.search(r"(?i)\b(error|warning)\b[^\n]*", err)
        diag = hit.group(0).strip() if hit else ""
        if not diag and p.returncode != 0:
            diag = (err.strip().splitlines() or out.strip().splitlines() or [""])[0]
        if not diag and re.search(r"(?i)\b(error|warning)\b", out):
            diag = re.search(r"(?i).*(error|warning).*", out).group(0).strip()
        if "no such file" in diag.lower() or "not found" in diag.lower():
            rows.append((name, "missing", diag))
            continue
        verdict = "agree" if (p.returncode != 0 or diag) else "silent"
        rows.append((name, verdict, diag))
    # PN_XNUM 那一档的 readelf 双重印法单独记一条：`-h` 把扩展值放在括号里印出来，
    # 而 `-h -S` 仍按 raw 值报错 —— 两条读数来自同一个二进制、说的是同一份字节。
    ph = os.path.join(OUT, "elf64_phnum.bin")
    if os.path.exists(ph):
        try:
            q = subprocess.run(["readelf", "-h", ph], capture_output=True, timeout=20)
            txt = (q.stdout + q.stderr).decode("utf-8", "replace")
            for line in txt.splitlines():
                if "Number of program headers" in line:
                    print("   读数（PN_XNUM，readelf 2.38 双重印法）: %s" % line.strip())
                    break
        except Exception:
            pass
    return rows


def binutils_thinks_broken(rows):
    """接受档那一侧的判据比拒解侧**松一档**：只有「退出码非零」或裁判明说
    `Error` 才算反向不一致；`Warning` 打出来当读数，不当红 —— 否则 readelf 那些
    「风格性」告警会把门禁变成一个跟正确性无关的字段。"""
    import re
    bad = []
    for name, verdict, diag in rows:
        if verdict == "missing":
            bad.append((name, "裁判没跑成", diag))
        elif verdict == "agree" and (re.search(r"(?i)\berror\b", diag)
                                    or "not recognized" in diag.lower()):
            bad.append((name, "判成坏件", diag))
        elif verdict == "agree":
            print("   读数（接受档上的告警）: %-18s %s" % (name, diag))
    return bad


def main():
    os.makedirs(OUT, exist_ok=True)
    files = {
        "elf64_le.bin": elf64(False),
        "elf64_ext.bin": elf64(True),
        "elf64_phnum.bin": elf64(False, True),
        "elf32_le.bin": elf32(False),
        "elf32_be.bin": elf32(True),
        "pe32.exe": pe32(),
        "pe64.exe": pe64(),
        "pe_dirs_short.exe": pe_dirs_short(),
        "macho_le.bin": macho_le(),
        "macho32_le.bin": macho32(False),
        "macho32_be.bin": macho32(True),
        "macho_fat.bin": macho_fat(),
        "macho_main.bin": macho_main(),
    }
    for name, data in files.items():
        p = os.path.join(OUT, name)
        with open(p, "wb") as f:
            f.write(data)
        print("%-20s %5d bytes" % (name, len(data)))

    r = rejects(files)
    for name, data in r.items():
        with open(os.path.join(OUT, name), "wb") as f:
            f.write(data)
    nerr = 0
    nsilent = 0
    # binutils 读不了 Mach-O ⇒ Mach-O 档走 macholib 裁判（见 check_with_macholib）
    acc = [n for n in sorted(files) if "macho" not in n]
    rej = [n for n in sorted(r) if "macho" not in n]
    for name, why, diag in binutils_thinks_broken(check_with_binutils(acc)):
        nerr += 1
        print("!! 接受档 %s 被 binutils %s：%s ⇒ 我们与外部证人**反向**不一致"
              % (name, why, diag))
    for name, verdict, diag in check_with_binutils(rej):
        if verdict == "missing":
            nerr += 1
            print("!! 拒解档 %s 的裁判没跑成：%s" % (name, diag))
        if verdict == "silent":
            nsilent += 1
        print("%-20s %5d bytes  裁判=%-7s %s"
              % (name, len(r[name]), verdict, diag))
    for name, verdict, diag in check_with_macholib(
            [n for n in sorted(files) + sorted(r) if "macho" in n],
            reject_names=set(r)):
        if verdict == "broken":
            nerr += 1
            print("!! Mach-O 接受档 %s 被 macholib 判坏：%s" % (name, diag))
        # ★Mach-O 拒解档上「裁判读得下去」也要数进 silent：macholib 只读头/命令，
        #   对符号名越界（`n_strx >= strsize`）一律回空名、不判坏 ⇒ 这一格没有
        #   外部证人，只有自家判据（§316）。不能让它混在「有裁判」的读数里。
        if verdict == "ok" and name in r:
            nsilent += 1
            print("%-20s %5d bytes  裁判=silent（macholib 不校验符号名）" % (name, len(r[name])))
    print("接受档 %d 份 / 拒解档 %d 份（其中裁判一声不吭、只有自家判据的 %d 份）"
          "，反向不一致或裁判缺席 %d 份" % (len(files), len(r), nsilent, nerr))
    return 1 if nerr else 0


if __name__ == "__main__":
    raise SystemExit(main())
