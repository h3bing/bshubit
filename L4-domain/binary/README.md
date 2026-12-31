# 二进制格式解析（Binary Format Parsing）

## 位置

`L4-domain/binary/` 是 L4 领域层下的子模块，提供 ELF、PE、Mach-O 等可执行文件格式的统一解析。

## 概述

统一根结构 `HubBinary` 通过 `format` 字段区分 ELF / PE / Mach-O，而不是每个格式各自一套根结构。

### 文件拆分

- `hub_binary.bs`：公共类型、常量、安全读取、生命周期、子对象构造/释放
- `hub_elf.bs`：ELF32/64、LE/BE、节/段/符号/导入导出
- `hub_pe.bs`：PE32/PE32+、DOS/PE/COFF/Optional Header、节、导入、导出
- `hub_macho.bs`：Mach-O 32/64 位 + 大小端（`MH_CIGAM`）+ FAT 首架构、`LC_SEGMENT`/`LC_SEGMENT_64` 段/节、`LC_SYMTAB` 符号与串表名、`LC_MAIN` 入口点
- `hub_binfmt.bs`：格式探测与统一入口，避免循环 import

### 统一入口

- `hub_elf_parse(data, n) -> Ptr`：ELF 解析器
- `hub_pe_parse(data, n) -> Ptr`：PE 解析器
- `hub_macho_parse(data, n) -> Ptr`：Mach-O 解析器（32/64 位 + FAT 首架构）
- `hub_binfmt_parse(data, n) -> Ptr`：格式探测与分派（失败一律回 0；读数走下一条）
- `hub_binfmt_detect(data, n) -> U8`：魔数探测
- `hub_binfmt_last_error() -> I32`：模块级失败原因（`G_BIN_LAST_ERROR`，hub_binary.bs §二·五；失败时填 `HUB_BIN_ERR_*`，成功保持 0）
- `hub_binary_free(b)`：释放整棵 HubBinary

### 字段偏移（已定）

**HubBinary 根结构**（偏移量已确定）：

| 字段 | 偏移 | 类型 | 说明 |
|------|------|------|------|
| `header` | @ 0 | HubHeader | 类型 = HUB_BINARY |
| `format` | @ 32 | U8 | HUB_BINFMT_* |
| `bits` | @ 33 | U8 | 32 / 64 |
| `endian` | @ 34 | U8 | HUB_BIN_LE / HUB_BIN_BE |
| `osabi` | @ 35 | U8 | ELF EI_OSABI；PE 为 0 |
| `kind` | @ 36 | U8 | HUB_BIN_KIND_* |
| `subsystem` | @ 37 | U8 | PE Subsystem；ELF 为 0 |
| `machine` | @ 40 | U16 | e_machine / COFF Machine |
| `entry` | @ 48 | U64 | 入口虚拟地址 |
| `image_base` | @ 56 | U64 | 映像基址 |
| `image_size` | @ 64 | U64 | 映像大小 |
| `header_size` | @ 72 | U32 | 文件头大小 |
| `flags` | @ 76 | U32 | e_flags / COFF Characteristics |
| `timestamp` | @ 80 | U64 | PE TimeDateStamp；ELF 为 0 |
| `segments` | @ 88 | HubSlice | HUB_BIN_SEGMENT* |
| `sections` | @ 144 | HubSlice | HUB_BIN_SECTION* |
| `symbols` | @ 200 | HubSlice | HUB_BIN_SYMBOL* |
| `imports` | @ 256 | HubSlice | HUB_BIN_IMPORT* |
| `exports` | @ 312 | HubSlice | HUB_BIN_EXPORT* |
| `last_error` | @ 368 | I32 | HUB_BIN_ERR_* |
| `source_size` | @ 372 | I32 | 输入字节数 |
| `deps` | @ 376 | HubSlice | HUB_BIN_DEP*（ELF DT_NEEDED/SONAME/RPATH/RUNPATH） |
| `dirs` | @ 432 | HubSlice | HUB_BIN_DIR*（PE 数据目录 0..15） |
| `notes` | @ 488 | HubSlice | HUB_BIN_NOTE*（ELF SHT_NOTE） |
| `build_id` | @ 544 | Ptr | ELF GNU build-id 十六进制字符串 |
| `comment` | @ 552 | Ptr | ELF `.comment` 首条字符串 |
| `pdb` | @ 560 | Ptr | PE CodeView 的 PDB 路径 |
| `resource_count` | @ 568 | I32 | PE 资源树叶节点数 |
| `reloc_blocks` | @ 572 | I32 | PE 重定位块数 |
| `debug_entries` | @ 576 | I32 | PE debug directory 项数 |
| `reserved3` | @ 580 | I32 | 保留，必须为 0 |
| `HUB_BINARY_SIZE` | = 584 | — | 根结构总大小 |

**子结构尺寸**：

| 结构 | 尺寸 |
|------|------|
| HubBinSection | 120 字节 |
| HubBinSegment | 96 字节 |
| HubBinSymbol | 72 字节 |
| HubBinImport | 72 字节 |
| HubBinExport | 72 字节 |
| HubBinDep | 56 字节 |
| HubBinDir | 56 字节 |
| HubBinNote | 72 字节 |

### 资源上限

| 限制 | 值 |
|------|----|
| BIN_MAX_SECTIONS | 4096 |
| BIN_MAX_SEGMENTS | 1024 |
| BIN_MAX_SYMBOLS | 262144 |
| BIN_MAX_IMPORTS | 65536 |
| BIN_MAX_EXPORTS | 65536 |
| BIN_MAX_NAME | 4096 |

### 常量

| 常量 | 值 | 说明 |
|------|------|------|
| HUB_BINFMT_UNKNOWN | 0 | 未识别 |
| HUB_BINFMT_ELF | 1 | ELF32 / ELF64 |
| HUB_BINFMT_PE | 2 | PE32 / PE32+ |
| HUB_BINFMT_MACHO | 3 | Mach-O（32/64 位 + FAT 首架构） |
| HUB_BIN_BITS_32 | 32 | 32 位 |
| HUB_BIN_BITS_64 | 64 | 64 位 |
| HUB_BIN_LE | 1 | 小端 |
| HUB_BIN_BE | 2 | 大端 |
| HUB_BIN_KIND_UNKNOWN | 0 | 未知 |
| HUB_BIN_KIND_EXEC | 1 | 可执行文件 |
| HUB_BIN_KIND_SHARED | 2 | 共享对象 / PIE |
| HUB_BIN_KIND_REL | 3 | 可重定位目标文件 |
| HUB_BIN_KIND_CORE | 4 | core dump |
| HUB_BIN_KIND_DLL | 5 | Windows DLL |

类型段位（`core.bs`）：`HUB_BINARY=1400`、`HUB_BIN_SECTION=1401`、`HUB_BIN_SEGMENT=1402`、`HUB_BIN_SYMBOL=1403`、`HUB_BIN_IMPORT=1404`、`HUB_BIN_EXPORT=1405`、`HUB_BIN_DEP=1406`、`HUB_BIN_DIR=1407`、`HUB_BIN_NOTE=1408`。

### 错误码

| 错误码 | 值 | 说明 |
|--------|------|------|
| HUB_BIN_OK | 0 | 没有错 |
| HUB_BIN_ERR_ARG | -1 | 空参数 / 负长度 |
| HUB_BIN_ERR_MAGIC | -2 | 魔数不对 |
| HUB_BIN_ERR_TRUNC | -3 | 文件被截断 |
| HUB_BIN_ERR_RANGE | -4 | 偏移 / 长度越界 |
| HUB_BIN_ERR_UNSUPPORTED | -5 | 未支持的格式变体 |
| HUB_BIN_ERR_MEM | -6 | 分配失败 |
| HUB_BIN_ERR_TABLE | -7 | 表项结构非法 |
| HUB_BIN_ERR_LIMIT | -8 | 超过资源上限 |
| HUB_BIN_ERR_NAME | -9 | 名称越界 / 非法 |
| HUB_BIN_ERR_MISMATCH | -10 | 两处声明互相矛盾 |

失败路径统一「返回 0 = 拒」；拒解原因经模块级 `G_BIN_LAST_ERROR` → `hub_binfmt_last_error()` 读出并填 `HUB_BIN_ERR_*`（T-BIN-REJPOLICY，bug.md §307）。

### 已验证格式

- **ELF32/ELF64、小端/大端**：通过 `/bin/ls` 实测成功，输出示例：`fmt=1 bits=64 endian=1 kind=2 machine=62 entry=27312`
- **PE32/PE32+**：通过自建夹具验证，导入 `ExitProcess`+序号 7，导出 `Demo`（PE32） / `Forwarded -> OTHER.Func`（PE64）
- **细粒度字段真机/夹具读数（2026-12-30）**：`/bin/ls` 实测 `deps=2`（`libselinux.so.1`、`libc.so.6`）、
  `notes=3`、`build_id=897f49cafa98c11d63e619e7e40352f855249c13`、`symbols=123`；
  `tcc/libtcc.dll` 实测 `reloc_blocks=3`；自建 `pe_detail.exe` 实测
  `resource_count=1`、`reloc_blocks=1`、`debug_entries=1`、`pdb=C:\test\demo.pdb`。
  门禁 `tests/cases/binary_detail.bs`（34 格）逐项钉这些读数。
- **Mach-O 32/64 位 + 大小端 + FAT 首架构 + `LC_MAIN` 入口点**（T-BIN-MACHO，`bug.md §308/§309/§315/§316`）：自建夹具验证，`LC_SEGMENT`/`LC_SEGMENT_64` 2 节 / `LC_SYMTAB` 2 符号 + 串表名 / 映像基址；入口 `entryoff` 相对 `__TEXT` 起点换算为绝对地址（`macholib` 的 `entry_point_command` 独立读出 0x100）；32 位节表 68 字节、`nlist` 12 字节，大端以 `MH_CIGAM` 开头、FAT 头与 `fat_arch` 按大端读；符号名偏移 `n_strx` 越出串表按 `NAME -9` 拒解（与 ELF/PE 同口径，§316）；独立裁判 `macholib` 1.16.4 对同字节逐字段吻合。`machine=7` 是 U16 槽位把 64-bit 架构标记 `0x01000000` 裁掉的诚实读数（schema 层固有上限）；FAT 切片的段/节/符号偏移已归一化为**整份文件**的绝对偏移

### 细粒度字段（2026-12-30）

- **ELF 动态依赖**：扫描 `SHT_DYNAMIC`（`sh_link` 指向字符串表），把
  `DT_NEEDED` / `DT_SONAME` / `DT_RPATH` / `DT_RUNPATH` 收进 `deps`
  （`HubBinDep.kind = 1/2/3/4`）。没有 `.dynamic` 时 `deps` 为空，不影响解析。
- **ELF note**：扫描 `SHT_NOTE`，逐条收 `HubBinNote`（owner、n_type、desc 偏移/长度）；
  `GNU` owner 的 type 3 额外把 desc 编码成十六进制写 `build_id`。
- **ELF 符号三格**：`HubBinSymbol` 新增 `bind`（STB_LOCAL/GLOBAL/WEAK）、
  `visibility`（st_other & 3）、`defined`（shndx != SHN_UNDEF）。
- **ELF .comment**：找到 `.comment` 节，取首条 NUL 结尾字符串写 `comment`。
- **PE 数据目录**：16 项全收进 `dirs`，每项带 index/rva/size/文件偏移/resolved；
  `hub_binary_dir_name(i)` 给 export/import/resource/... 名字。
- **PE 资源**：递归资源目录树，`resource_count` 只数叶节点（OffsetToData 无高位）。
- **PE 重定位**：按 PageRVA + BlockSize 走块，`reloc_blocks` 给块数。
- **PE debug / PDB**：解析 debug directory；CodeView（type 2）的 `RSDS` 记录把
  PDB 路径写进 `pdb`，`debug_entries` 给目录项数。

### 测试

- `tests/cases/binary_formats.bs`：十三份接受档 + 二十五份拒解档（`rej(..., want_err)` 逐档钉自家错码）
- `tests/cases/binary_detail.bs`：34 格细粒度门禁（ELF 依赖/note/build-id/符号三格 + PE 16 目录/资源/重定位/debug/PDB）
- `tests/data/binary/`：elf_detail / pe_detail / ELF64_le / ELF64_ext / ELF64_phnum / ELF32_le / ELF32_be / PE32 / PE64 / pe_dirs_short / macho_le / macho32_le / macho32_be / macho_fat / macho_main + 二十五份 `r_*.bin`（Mach-O 六份拒解档；其中 `r_macho_strx` 由**自家判据**钉住 —— `macholib` 不校验符号名，如实标为 silent）
- 金标 `tests/expected/binary_detail.out` 钉新增字段的逐项读数
- 金标输出 `tests/expected/binary_formats.out`：字段值与数量对拍 + `reject=1 err=-N` 拒错码行
- 门禁：`tests/run.sh binary_formats`、`tests/scan.sh`、`tests/name_uniq.sh` 均通过

### 关键模块引用

- `core.bs`：1400 段常量注册、`hub_type_is_valid`/`hub_type_name` 区间
- `L1-base/hub_ptr.bs`：`ptr_*` 底层接口
- `L1-base/hub_header.bs`：`hub_header_create` / `hub_header_free`
- `L2-structure/hub_slice.bs`：`slice_create/push/get/free`
- `L4-domain/binary/hub_binary.bs`：公共根/子结构
- `L4-domain/binary/hub_elf.bs`：ELF 解析器
- `L4-domain/binary/hub_pe.bs`：PE 解析器
- `L4-domain/binary/hub_macho.bs`：Mach-O 解析器
- `L4-domain/binary/hub_binfmt.bs`：格式探测与统一入口
