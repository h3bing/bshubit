#!/usr/bin/env python3
"""生成重点二进制格式夹具（ELF32/64、大小端、PE32/PE32+）。

夹具是**手写字节**，不是用某个解析器反推出来的；生成脚本只负责布局与写入。
每个文件都带完整的节表/段表/符号表/导入表/导出表，供
`tests/cases/binary_formats.bs` 逐字段断言。

除六份「该解开的」之外还产 **16 份「该拒解的」**（`r_*`）：解析器的越界/上限/魔数
判据全在拒解那一侧，而案体过去只有接受档 ⇒ 那些守卫**一条都没被量过**。
每份 `r_*` 都由**好件改一处**得来，改动点写在名字与注释里；同一处改动另由
binutils（`readelf` / `objdump`）**独立判一次**：裁判说坏才算坏，自家判据不算证人。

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
        # 扩展节表：0 号节的 sh_size 放**条数**、sh_link 放 shstrndx；sh_info 留 0
        # （写 2 会被 readelf 判成「info 字段非法」的告警 —— 夹具自己要先把规范写对，
        #   否则「裁判有意见」这件事就永远分不清是它的毛病还是我们的毛病）。
        put(b, 0x2C0, "<IIQQQQIIQQ", 0, 0, 0, 0, 0, 5, 4, 0, 0, 0)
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
    return bytes(b)


def rejects(good):
    """从六份好件**各改一处**得到「该拒解」档；名字里就写着改的是哪一处。"""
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
    # ⑭/⑮ 数据目录的 RVA 落在任何节之外 ⇒ RVA→偏移换算失败。
    #     pe32 的目录表起点 = opt + 96 = 0x58 + 96 = **0xB8**（不是 0xF8：那是目录 7
    #     的槽位，本解析器不看它，改了等于没改 —— 写错偏移时「拒解档不拒」是当场露的）。
    DIR0 = 0x58 + 96
    bad("r_pe_impoob.bin", "pe32.exe", lambda b: put(b, DIR0 + 8, "<I", 0x9000))
    bad("r_pe_expobb.bin", "pe32.exe", lambda b: put(b, DIR0 + 0, "<I", 0x9000))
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
        cmd = (["readelf", "-h", "-S", path] if "elf" in name
               else ["objdump", "-x", path])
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
        "elf32_le.bin": elf32(False),
        "elf32_be.bin": elf32(True),
        "pe32.exe": pe32(),
        "pe64.exe": pe64(),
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
    for name, why, diag in binutils_thinks_broken(check_with_binutils(sorted(files))):
        nerr += 1
        print("!! 接受档 %s 被 binutils %s：%s ⇒ 我们与外部证人**反向**不一致"
              % (name, why, diag))
    for name, verdict, diag in check_with_binutils(sorted(r)):
        if verdict == "missing":
            nerr += 1
            print("!! 拒解档 %s 的裁判没跑成：%s" % (name, diag))
        if verdict == "silent":
            nsilent += 1
        print("%-20s %5d bytes  裁判=%-7s %s"
              % (name, len(r[name]), verdict, diag))
    print("接受档 %d 份 / 拒解档 %d 份（其中裁判一声不吭、只有自家判据的 %d 份）"
          "，反向不一致或裁判缺席 %d 份" % (len(files), len(r), nsilent, nerr))
    return 1 if nerr else 0


if __name__ == "__main__":
    raise SystemExit(main())
