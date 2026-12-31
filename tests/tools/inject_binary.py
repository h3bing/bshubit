#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
反向注入：把 **二进制格式解析**（ELF32/64 · 大小端 · PE32/PE32+ · Mach-O）的各一处语义改坏，
验证 `tests/cases/binary_formats.bs` 的判线确实承重。

★为什么要单独建这一支：`binary_formats` 这份案体在 2026-11-02 之前是**空转**的
（`g_buf` 从未被赋值，六次都拿空指针喂解析器，而金标那句「失败 0 项」是硬编码字面量），
它空转了整整三个版本而**没有任何一支工具能让它变红**（bug.md §287）。修好案体只解决
「现在有读数」，不解决「下次它再空转谁能发现」—— 后者只能靠注入。

判线形状与 apng/png 那一族**不同**：这份案子的金标主体是**读数行**，断言只在**不符**时
打一行 `!!`，并且 `main()` 把 `BAD` 当退出码交回。于是本脚本把「红」定义为
`!! ` 行（`ok=0` 那种逐格 rc/want 行在这里不存在）。一条注入合格的判据是：
**`!!` 行里出现声明过的标签**，且**没有声明外的 `!!` 行**（族外新红同样算账）。

选注入的规矩（与 inject_apng.py 同一套）：一条注入只破坏**一个**判据。
不红分两种，都要写清楚而不是把注入删掉：
  (a) **过度确定** —— 该判据被别处兜住（例如宽度读错会连带触发 `pe_rva_to_off` 的越界
      拒绝，于是红的是 REJECT 而不是那格字段）。本脚本不收这种注入的「零红」，收到就复核。
  (b) **覆盖缺口** —— 本批夹具走不到那条判据（只剩 Mach-O 分派这一条写成
      `expect == []` 的声明式条目：注入必须**不红**，脚本记下它；哪天补了夹具就
      转成正常注入）。★PN_XNUM / PE 短目录 / COFF 符号表 2026-10~11 转正常；★Mach-O
      2026-11-12 闭环后 `macho_dispatch_to_elf` 也转正常（见上）⇒ **本域声明式缺口清零**。

@usage: python3 tests/tools/inject_binary.py --probe   # 只打印每条注入红在哪些行
@usage: python3 tests/tools/inject_binary.py
@related: tests/cases/binary_formats.bs, L4-domain/binary/hub_elf.bs,
  L4-domain/binary/hub_pe.bs, L4-domain/binary/hub_binfmt.bs,
  tests/tools/make_binary_fixtures.py, plans/gap_todo.bs
"""
import atexit
import os
import signal
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'L4-domain/binary/hub_elf.bs')
BASE = os.path.join(ROOT, 'tests/data/hub_elf_inject_base.bs')
SRC2 = os.path.join(ROOT, 'L4-domain/binary/hub_pe.bs')
BASE2 = os.path.join(ROOT, 'tests/data/hub_pe_inject_base.bs')
SRC3 = os.path.join(ROOT, 'L4-domain/binary/hub_binfmt.bs')
BASE3 = os.path.join(ROOT, 'tests/data/hub_binfmt_inject_base.bs')
SRC4 = os.path.join(ROOT, 'L4-domain/binary/hub_macho.bs')
BASE4 = os.path.join(ROOT, 'tests/data/hub_macho_inject_base.bs')
GATE = os.path.join(ROOT, 'tests/cases/binary_formats.bs')
GBASE = os.path.join(ROOT, 'tests/data/binary_formats_gate_base.bs')

# (名字, 改哪一份源[0/1/2], 原文, 新文, 期望变红的判线标签)
INJECTIONS = [
    # ---------------- ELF：L4-domain/binary/hub_elf.bs ----------------
    # ① 「偏移当尺寸」：40/52 是 `e_ehsize` **这个字段**的偏移，不是整张头的长度
    #    （真值 52/64，readelf -h 的「Size of this header」）。§288 那条真缺陷。
    ('eh_size_from_offset', 0,
     "    let ehsize: I32 = 52\n    let shent_expect: I32 = 40\n"
     "    when bits == HUB_BIN_BITS_64:\n        ehsize = 64",
     "    let ehsize: I32 = 40\n    let shent_expect: I32 = 40\n"
     "    when bits == HUB_BIN_BITS_64:\n        ehsize = 52",
     ['header_size', 'r_elf_trunchead: 拒错码得到 -7']),

    # ② 字节序判据拿掉：大端那份夹具按小端读，整表读数一起歪。
    ('endian_always_le', 0,
     "    let big: Bool = false\n    when enc == ELF_DATA_BE:\n        big = true",
     "    let big: Bool = false",
     ['elf32_be.bin !! REJECT']),

    # ③ class 判据拿掉：ELFCLASS64 也按 32-bit 布局读 ⇒ 节表/程序头偏移全歪。
    ('class64_as_class32', 0,
     "fn elf_bits(cls: U8) -> U8:\n    when cls == ELF_CLASS64:\n        return HUB_BIN_BITS_64",
     "fn elf_bits(cls: U8) -> U8:\n    when cls == 255 as U8:\n        return HUB_BIN_BITS_64",
     ['elf64_le.bin !! REJECT', 'elf64_ext.bin !! REJECT',
      'elf64_phnum.bin !! REJECT', '拒错码得到 -7']),

    # ④ kind 的两档读反：ET_EXEC/ET_DYN 互换 ⇒ kind 一格、且 .so 与可执行分不开。
    ('kind_exec_dyn_swap', 0,
     "    when t == ELF_ET_EXEC:\n        return HUB_BIN_KIND_EXEC\n"
     "    when t == ELF_ET_DYN:\n        return HUB_BIN_KIND_SHARED",
     "    when t == ELF_ET_EXEC:\n        return HUB_BIN_KIND_SHARED\n"
     "    when t == ELF_ET_DYN:\n        return HUB_BIN_KIND_EXEC",
     ['kind']),

    # ⑤ 32-bit 的 e_entry 按 u64 读：多吃的 4 字节把 e_phoff 拼进高位 ⇒ 越界读数。
    ('entry32_wide_read', 0,
     "        entry = bin_u32(data, 24, big) as U64",
     "        entry = bin_u64(data, 24, big)",
     ['entry']),

    # ⑥ e_machine 的偏移挪到 e_type ⇒ 机器号读到类型号（六档里 ELF 那四档都歪）。
    ('machine_off_as_type', 0,
     "    let machine: U16 = bin_u16(data, 18, big)",
     "    let machine: U16 = bin_u16(data, 16, big)",
     ['machine']),

    # ⑦ 扩展节表（e_shnum==0 ⇒ 条数搬到 0 号节的 sh_size）整条拿掉。
    ('shnum_extended_off', 0,
     "        when shnum == 0:\n            let sz: U64 = elf_sh_size(data, shoff as I32, bits, big)",
     "        when shnum < 0:\n            let sz: U64 = elf_sh_size(data, shoff as I32, bits, big)",
     ['elf64_ext.bin !! REJECT']),

    # ⑧ 64-bit 节项 sh_link 的偏移挪到 sh_info ⇒ .dynsym 的 strtab 指错 ⇒ 符号名全空。
    ('sh_link_off_shift64', 0,
     "fn elf_sh_link(data: Ptr, off: I32, bits: U8, big: Bool) -> U32:\n"
     "    when bits == HUB_BIN_BITS_64:\n        return bin_u32(data, off + 40, big)",
     "fn elf_sh_link(data: Ptr, off: I32, bits: U8, big: Bool) -> U32:\n"
     "    when bits == HUB_BIN_BITS_64:\n        return bin_u32(data, off + 44, big)",
     ['elf64_le.bin !! REJECT', 'elf64_ext.bin !! REJECT',
      'elf64_phnum.bin !! REJECT']),

    # ⑨ 符号 info 的低四位（type）当 bind 用 ⇒ 导入/导出分类整族歪（Global 判定失效）。
    ('sym_bind_from_low_nibble', 0,
     "    let bind: U8 = ((info >> 4) & 15) as U8",
     "    let bind: U8 = (info & 15) as U8",
     ['exports']),

    # ⑩ 64-bit 符号项的 shndx 偏移挪到 info ⇒ 每个符号的节号都读成 info 字节。
    ('sym_shndx_off_shift64', 0,
     "        shndx = bin_u16(data, entry_off + 6, big) as U32\n        value = bin_u64(data, entry_off + 8, big)",
     "        shndx = bin_u16(data, entry_off + 4, big) as U32\n        value = bin_u64(data, entry_off + 8, big)",
     ['elf64_le sym[1].shndx', 'exports', 'imports', 'elf64_le exp[0].name']),

    # ⑪ ★曾经有一条 `table_fits_len_drop`（把 `off + entsize×count` 改成只比 `off`），
    #     复核后**删掉**：本批**没有任何读数能区分它与它的缺失**。理由不是「夹具没走到」，
    #     是**下游还有三道逐字段判据**（`elf_section_fits` 的节内容界、`nameoff < sh_size`
    #     的取名界、program header 的 `p_filesz ≤ n - p_off`）把同一份越界文件也拒了 ——
    #     实测（`--probe` 全绿 + 把条数 5→6 的 `r_elf_shnum_partial.bin` 单独喂进去照旧拒）。
    #     这条算术判据真正的职责是**别去解引用越界内存**（安全属性，不是读数属性）：
    #     它的「证人」是下游那些读数字段**压根不该被执行到**。过度确定的注入不收（§209）。

    # ---------------- PE：L4-domain/binary/hub_pe.bs ----------------
    # ⑫ PE32 的 ImageBase 在 opt+28；按 opt+24（那是 64-bit 的落位，PE32 处是 BaseOfData）读。
    ('imgbase_pe32_off', 1,
     "        image_base = bin_u32(data, opt + 28, false) as U64",
     "        image_base = bin_u32(data, opt + 24, false) as U64",
     ['entry', 'image_base', 'pe32 imp[0].iat']),

    # ⑬ 入口只交回 RVA、不叠 ImageBase ⇒ entry 与 img 同档时看不出，跨档一定歪。
    ('entry_no_imagebase', 1,
     "    (b as HubBinary).entry = image_base + entry_rva as U64",
     "    (b as HubBinary).entry = entry_rva as U64",
     ['entry']),

    # ⑭ SizeOfImage 与 SizeOfHeaders 的落位差 4 字节，读串档就是「映像大小=头大小」。
    ('imagesize_hdr_slot', 1,
     "    let image_size: U64 = bin_u32(data, opt + 56, false) as U64",
     "    let image_size: U64 = bin_u32(data, opt + 60, false) as U64",
     ['image_size']),

    # ⑮ Subsystem 的偏移挪两字节 ⇒ 读到 MinorLinkerVersion。
    ('subsystem_off_shift', 1,
     "    let subsystem: U16 = bin_u16(data, opt + 68, false)",
     "    let subsystem: U16 = bin_u16(data, opt + 66, false)",
     ['subsystem']),

    # ⑯ TimeDateStamp 的落位挪到 PointerToSymbolTable ⇒ 时间戳读到符号表指针（夹具为 0）。
    ('timestamp_off_shift', 1,
     "    let tds: U32 = bin_u32(data, coff + 4, false)",
     "    let tds: U32 = bin_u32(data, coff + 8, false)",
     ['timestamp']),

    # ⑰ Characteristics 挪到 SizeOfOptionalHeader ⇒ 可执行位/DTO 位全丢，kind 跟着歪。
    ('chars_off_shift', 1,
     "    let chars: U16 = bin_u16(data, coff + 18, false)",
     "    let chars: U16 = bin_u16(data, coff + 16, false)",
     ['flags', 'kind']),

    # ⑱ 节 VirtualAddress 不叠 ImageBase ⇒ 节的 VA 变成 RVA，`pe_rva_to_off` 那一侧一起失配。
    ('sec_addr_no_imagebase', 1,
     "        (sec as HubBinSection).addr = image_base + va as U64",
     "        (sec as HubBinSection).addr = va as U64",
     ['pe32.exe !! REJECT', 'pe64.exe !! REJECT', '拒错码得到 -4']),

    # ⑲ 按序号导入的最高位判据（32-bit 的 0x80000000）挪一位 ⇒ 序号项被当成 RVA 去解引用。
    ('imp_ordinal_flag32_shift', 1,
     "                when (v32 & 0x80000000 as U32) != 0 as U32:",
     "                when (v32 & 0x40000000 as U32) != 0 as U32:",
     ['pe32 imp[1].by_ordinal', 'pe32 imp[1].ordinal']),

    # ⑳ 64-bit thunk 的序号掩码取宽 ⇒ 序号 7 变成高位拼出来的大数。
    ('imp_ordinal_mask64_wide', 1,
     "                    ordv = (v64 & 65535 as U64) as U32",
     "                    ordv = (v64 & 0xFFFF00 as U64) as U32",
     ['pe64 imp[1].ordinal']),

    # 21. hintname 项里 hint 与名字同处一个 2 字节头：把 hint 读到名字里去 ⇒ 两格一起歪。
    ('imp_hint_off_into_name', 1,
     "                hint = bin_u16(data, noff, false)\n                name = bin_dup_range(data, n, noff + 2, BIN_MAX_NAME)",
     "                hint = bin_u16(data, noff + 2, false)\n                name = bin_dup_range(data, n, noff + 4, BIN_MAX_NAME)",
     ['pe32 imp[0].name', 'pe32 imp[0].hint']),

    # 22. IAT 地址少了 ImageBase ⇒ 交回的是 RVA（与 ⑬ 同族，但这一条钉的是导入项自己）。
    ('imp_iat_no_imagebase', 1,
     "            let iat: U64 = image_base + ft as U64 + (k as U64) * (thunk_sz as U64)",
     "            let iat: U64 = ft as U64 + (k as U64) * (thunk_sz as U64)",
     ['iat']),

    # 23. 导出序号 = Base + 索引；丢掉 Base 就只剩索引（pe32 的 Base=5 ⇒ 5 变 0）。
    ('exp_ordinal_base_drop', 1,
     "            (exp as HubBinExport).ordinal = base + ord_idx",
     "            (exp as HubBinExport).ordinal = ord_idx",
     ['ordinal']),

    # 24. 转发判据整条关掉 ⇒ 转发名不再解引用（`pe64 exp[1].forwarder` 那一格空）。
    ('exp_forwarder_off', 1,
     "            when func_rva >= dir_rva && (func_rva as U64) < (dir_rva as U64 + dir_size as U64):",
     "            when func_rva >= dir_rva && (func_rva as U64) < (dir_rva as U64 + dir_size as U64) && false:",
     ['pe64 exp[1].forwarder']),

    # 25. 转发判据丢掉上界 ⇒ 目录**之后**的普通函数也被当字符串解引用。
    #     ★证人 = pe64 第三条导出「Far」（func RVA 0x3080，落在 .idata、在导出目录之外）：
    #     老夹具只有 0x1000（目录之前）与 0x2090（目录之内）两条，上界拿掉后两条读数**一字
    #     不变** ⇒ 这条注入曾经零红（§288）。判据的两半现在各有一个证人。
    ('exp_forwarder_no_upper', 1,
     "            when func_rva >= dir_rva && (func_rva as U64) < (dir_rva as U64 + dir_size as U64):",
     "            when func_rva >= dir_rva:",
     ['pe64 exp[2].forwarder']),

    # 26. 数据目录计数上限判据改成「一律 16」⇒ NumberOfRvaAndSizes=0 的短目录档
    #     会把字节里保留的 import/export 目录项真解出来 ⇒ `imports`/`exports` 两格红。
    #     ★这一条曾经**没有证人**：四份 PE 夹具 nrva 都 ≥16 ⇒ clamp 两半都不进入。
    #     现在有 `pe_dirs_short.exe`（nrva=0、optsz 给满、目录字节保留）盯着它。
    ('ndir_no_clamp', 1,
     "    when ndir > PE_DIR_MAX:\n        ndir = PE_DIR_MAX",
     "    when ndir > PE_DIR_MAX:\n        ndir = PE_DIR_MAX\n    ndir = PE_DIR_MAX",
     ['imports', 'exports']),

    # ---------------- 分派：L4-domain/binary/hub_binfmt.bs ----------------
    # 27. PE 分派接到 ELF 解析器上 ⇒ 两份 .exe 一律 REJECT。
    ('dispatch_pe_to_elf', 2,
     "    else when fmt == HUB_BINFMT_PE:\n        b = hub_pe_parse(data, n)",
     "    else when fmt == HUB_BINFMT_PE:\n        b = hub_elf_parse(data, n)",
     ['pe32.exe !! REJECT', 'pe64.exe !! REJECT',
      'pe_dirs_short.exe !! REJECT', '拒错码得到 -2']),

    # ★曾经还有一条 `dispatch_no_pe_signature`（`e_lfanew` 处不看 `PE\0\0` 就当 PE 收），
    #   复核后**删掉**，也不留成声明式缺口：同一件事在两处各查一遍 —— 分派层
    #   `hub_binfmt.bs` 查一次，`hub_pe_parse` 进门再查一次（`r_pe_sig.bin` 就是证据：
    #   签名改坏后就算分派层放行，解析层照样拒 ⇒ 单点破坏另一处兜住）。
    #   过度确定的注入不收：收了等于给一条**结构上量不到**的判据记账，还记错了方向
    #   （它看起来像「功能没做」，其实功能做了两遍）。

    # ---------------- 声明式缺口（本批夹具走不到，注入必须**不红**）----------------
    # ★`elf_phnum_xnum_off` 与 `ndir_no_clamp` 原属本节；2026-11-10 各补一份夹具
    #   （`elf64_phnum.bin` / `pe_dirs_short.exe`）后**已转成正常注入**（见上）。
    # 28. e_phnum 的 PN_XNUM 扩展计数（>65535 个程序头）：注入把判据改成 0xFFFE ⇒
    #     `elf64_phnum.bin` 不再走扩展分支，phnum=65535 越 BIN_MAX_SEGMENTS 被拒。
    #     ★这一条曾经**没有证人**：夹具只有 1~2 条段。现在 `elf64_phnum.bin`
    #     （e_phnum=0xFFFF、真条数 2 放 0 号节 sh_info）盯着它。
    ('elf_phnum_xnum_off', 0,
     "    when phnum_raw == ELF_PN_XNUM:",
     "    when phnum_raw == 0xFFFE as U16:",
     ['elf64_phnum.bin !! REJECT']),

    # 29. COFF 符号表：2026-11-11 起**有消费者**（`pe_parse_coff_symbols`）。两份 .exe
    #     各带一段真符号表（含辅助记录与长名）⇒ 把 psym/nsym 归零后 `symbols` 从 4/2/4
    #     变成 0，`wi("symbols", …)` 当场红。★这一条此前是**声明式缺口**（读了不用），
    #     注入必须不红；本轮补夹具 + 实现后转成正常注入。
    ('pe_coff_symtab_off', 1,
     "    let psym: U32 = bin_u32(data, coff + 8, false)\n    let nsym: U32 = bin_u32(data, coff + 12, false)",
     "    let psym: U32 = 0 as U32\n    let nsym: U32 = 0 as U32",
     ['symbols',
      'r_pe_symtab_oob: 本该拒解而解开了',
      'r_pe_symstr_oob: 本该拒解而解开了',
      'r_pe_symlimit: 本该拒解而解开了']),

    # 30. COFF 辅助记录必须按 NumberOfAuxSymbols 跳过：不跳的话，`.file` 后面那条
    #     全零辅助记录会被当成符号，名字为空 ⇒ 整份 PE 被拒（三份带符号表的夹具全红）。
    ('coff_aux_skip_off', 1,
     "        i = i + 1 + aux",
     "        i = i + 1",
     ['pe32.exe !! REJECT', 'pe64.exe !! REJECT',
      'pe_dirs_short.exe !! REJECT']),

    # 31. Mach-O 闭环后的第一条正常注入：分派层把 `HUB_BINFMT_MACHO` 送进
    #     `hub_macho_parse` ⇒ 新接受档 `macho_le.bin` 照解并进金标（fmt=3 / bits=64 /
    #     sec=1 / seg=1 / sym=1），拒解档 `r_macho_trunc` 由同一分派兜掉 ⇒ 红在
    #     `macho_le.bin !! REJECT` 与 `macho_le: 拒错码得到 -2`。★这一条曾经是
    #     **声明式缺口**（`macho_detect_magic_wide`：`expect == []` —— 本批没有 Mach-O
    #     夹具，检测判据放宽也只在「有夹具才红」的土壤里长出根）。本轮补齐了 `macho_le.bin`
    #     夹具 + `hub_macho_parse` 实现 + 接受档 / 拒解档，缺口随之**填平** ⇒ 转正常注入。
    ('macho_dispatch_to_elf', 2,
     "    else when fmt == HUB_BINFMT_MACHO:\n        b = hub_macho_parse(data, n)",
     "    else when fmt == HUB_BINFMT_MACHO:\n        b = hub_elf_parse(data, n)",
     ['macho_le.bin !! REJECT', 'macho_le: 拒错码得到 -2',
      'macho32_le.bin !! REJECT', 'macho32_be.bin !! REJECT',
      'macho_fat.bin !! REJECT', 'macho_main.bin !! REJECT',
      'r_macho_fat_nfat: 拒错码得到 -2, 期望 -8',
      'r_macho32_cmdsize: 拒错码得到 -2, 期望 -7',
      'r_macho_fat_short: 拒错码得到 -2, 期望 -3',
      'r_macho_main_short: 拒错码得到 -2, 期望 -7',
      'r_macho_strx: 拒错码得到 -2, 期望 -9']),

    # 32. FAT 的 `fat_arch.offset` 读错位（把 cputype 当 offset）⇒ 切片定位失败、
    #     `macho_fat.bin` 被拒。★这一条此前**没有证人**：FAT 分支只有代码、没有夹具，
    #     端序/字段偏移写反也全绿；§309 补 FAT 夹具后转成正常注入。
    ('macho_fat_slice_off', 3,
     "        let aoff: U32 = bin_u32(data, 16, fat_be)",
     "        let aoff: U32 = bin_u32(data, 8, fat_be)",
     ['macho_fat.bin !! REJECT']),

    # 33. 32 位节表步长写回 64 位的 80（真实值 68）⇒ 第二节的读数错位。
    #     ★这与 §308 抓到的「1 节时步长错误完全隐形」同形：夹具必须 ≥2 节才量得到。
    ('macho32_section_step_off', 3,
     "            let secsz: I32 = SECTION32_SIZE",
     "            let secsz: I32 = SECTION64_SIZE",
     ['macho32_le.bin !! REJECT', 'macho32_be.bin !! REJECT']),

    # 34. 端序判据恒为 false ⇒ 大端切片（MH_CIGAM）的字段全读错、64 位头凑不齐 ⇒ 拒。
    #     ★这条钉的是 `be` 那一行本身：小端夹具全绿、只有 `macho32_be.bin` 会红。
    ('macho_be_flag_off', 3,
     "    let be: Bool = magic == MACH_CIGAM_32 || magic == MACH_CIGAM_64",
     "    let be: Bool = false",
     ['macho32_be.bin !! REJECT']),

    # 34. FAT 表守卫只查 8 字节（旧形状）⇒ 24 字节的「半条 fat_arch」不判 TRUNC，
    #     转而从 +16/+20 读首片、判成 RANGE。★这是补 FAT 夹具时同批查到的越界读：
    #     `nfat × 20` 的整表守卫此前不存在（§309）。
    ('macho_fat_table_short', 3,
     "        when bin_has(data, n, 8, ((nfat as I32) * 20)) == false:",
     "        when bin_has(data, n, 8, 8) == false:",
     ['r_macho_fat_short: 拒错码得到 -4, 期望 -3']),

    # 35. LC_MAIN 的 entryoff 从 +8 读成 +12（即 stacksize，本夹具为 0）⇒
    #     入口从 0x100000100 掉成映像基址 0x100000000。★这是 `entry` 字段在
    #     Mach-O 侧的**第一条**证人（此前恒 0，改不改都全绿，§315）。
    ('macho_main_entry_off', 3,
     "            entry_off = bin_u64(data, coff2 + 8, be)",
     "            entry_off = bin_u64(data, coff2 + 12, be)",
     ['!! entry: 得到 4294967296, 期望 4294967552']),

    # 36. 符号名偏移的边界从 `>=` 放宽成 `>` ⇒ `n_strx == strsize` 那一格被当成
    #     合法空名，坏档解开。★这一格此前**整段不存在**：越界 strx 静默落空名，
    #     与「符号本来没名字」在读出口上分不开（§316）。
    ('macho_sym_strx_guard', 3,
     "                    when (n_strx as I64) >= (strsize as I64):",
     "                    when (n_strx as I64) > (strsize as I64):",
     ['r_macho_strx: 本该拒解而解开了']),
]

# 占位标签：跑 --probe 时把真实红行贴回来，人读后写进 expect 列表。
SEE = '__SEE_PROBE__'
NONE = '__NONE__'

SOURCES = [SRC, SRC2, SRC3, SRC4]
BAKS = [s + '.bininj.bak' for s in SOURCES]
CUR = {}


def _restore():
    for path, bak in zip(SOURCES, BAKS):
        if os.path.exists(bak):
            with open(bak, 'rb') as f:
                data = f.read()
            with open(path, 'wb') as f:
                f.write(data)
            os.remove(bak)


def _on_signal(signum, frame):
    _restore()
    sys.exit(130)


def run_gate(timeout=180):
    try:
        r = subprocess.run(['./bin/bshost', GATE, '--run'], cwd=ROOT,
                           capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 'kill', []
    out = (r.stdout + r.stderr).decode('utf-8', 'replace')
    if '编译错误' in out or '语法错误' in out or '错误 (' in out:
        return 'compile', []
    # 判线 = `!!` 行（案体只在**不符**时打它们）。
    red = [l.strip()[:110] for l in out.splitlines() if '!!' in l]
    if not red and r.returncode != 0:
        # 退出码非零而**没有读数行**：崩溃/空转，不是一条判据（§209：崩溃不能当裁判）。
        return 'crash', []
    return ('red', red) if (red or r.returncode != 0) else ('ok', red)


def main():
    probe = '--probe' in sys.argv
    atexit.register(_restore)
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        try:
            signal.signal(sig, _on_signal)
        except (ValueError, OSError):
            pass
    for src, base in ((SRC, BASE), (SRC2, BASE2), (SRC3, BASE3), (SRC4, BASE4)):
        if open(src, encoding='utf-8').read() != open(base, encoding='utf-8').read():
            print('!! 基线不一致（%s 被改过而基件未同步）' % os.path.basename(src))
            return 2
    if open(GATE, encoding='utf-8').read() != open(GBASE, encoding='utf-8').read():
        print('!! 门禁基件不一致')
        return 2
    st, red = run_gate()
    print('基线自检：状态=%s 红=%d' % (st, len(red)))
    if st != 'ok':
        print('!! 基线不绿：%s' % red[:3])
        return 2

    for path in SOURCES:
        CUR[path] = open(path, encoding='utf-8').read()
    for path, bak in zip(SOURCES, BAKS):
        with open(bak, 'wb') as f:
            f.write(CUR[path].encode('utf-8'))

    ok = bad = nomatch = gaps = 0
    try:
        for name, si, old, new, expect in INJECTIONS:
            path = SOURCES[si]
            cur = CUR[path]
            if cur.count(old) != 1:
                nomatch += 1
                print('  [模式未命中] %-28s 出现 %d 次' % (name, cur.count(old)))
                continue
            # §421：写盘必须 newline=''（Windows 文本模式否则会把 \n 翻成 \r\n）
            open(path, 'w', encoding='utf-8', newline='').write(cur.replace(old, new, 1))
            st, red = run_gate()
            open(path, 'w', encoding='utf-8', newline='').write(cur)
            if st in ('compile', 'kill', 'crash'):
                nomatch += 1
                print('  [%s] %-28s 红=%d' % (st, name, len(red)))
                continue
            if probe:
                print('  [探测] %-28s 总红 %d 条' % (name, len(red)))
                for r in red[:30]:
                    print('        %s' % r)
                continue
            if SEE in expect or NONE in expect:
                nomatch += 1
                print('  [待填期望] %-26s 期望列表还是占位符（先 --probe 再核对）' % name)
                continue
            if not expect:
                if red:
                    bad += 1
                    print('  [缺口已闭合] %-22s ★请把这条转成正常注入：%s'
                          % (name, red[:2]))
                else:
                    gaps += 1
                    print('  [缺口] %-28s 无判线背书（账本已记）' % name)
                continue
            hit = [r for r in red if any(e in r for e in expect)]
            extra = [r for r in red if not any(e in r for e in expect)]
            if not red:
                bad += 1
                print('  [未变红] %s  ★判据不承重' % name)
            elif not hit:
                bad += 1
                print('  [红了但非期望格] %-22s %s' % (name, red[:3]))
            elif extra:
                bad += 1
                print('  [族外新红] %-22s %s' % (name, extra[:3]))
            else:
                ok += 1
                print('  [承重] %-28s 期望判线红 %d 条（总红 %d）'
                      % (name, len(hit), len(red)))
    finally:
        _restore()
    if probe:
        return 0
    print('\n注入 %d 条：承重 %d，声明式缺口 %d，不承重 %d，未命中 %d'
          % (len(INJECTIONS), ok, gaps, bad, nomatch))
    return 0 if bad == 0 and nomatch == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
