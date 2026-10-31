# 二进制格式解析（Binary Format Parsing）

## 位置

`L4-domain/binary/` 是 L4 领域层下的子模块，提供 PE、ELF 等可执行文件格式的统一解析。

## 概述

统一根结构 `HubBinary` 通过 `format` 字段区分 ELF / PE / Mach-O，而不是每个格式各自一套根结构。

### 文件拆分

- `hub_binary.bs`：公共类型、常量、安全读取、生命周期、子对象构造/释放
- `hub_elf.bs`：ELF32/64、LE/BE、节/段/符号/导入导出
- `hub_pe.bs`：PE32/PE32+、DOS/PE/COFF/Optional Header、节、导入、导出
- `hub_binfmt.bs`：格式探测与统一入口，避免循环 import

### 统一入口

- `hub_elf_parse(data, n) -> Ptr`：ELF 解析器
- `hub_pe_parse(data, n) -> Ptr`：PE 解析器
- `hub_binfmt_parse(data, n) -> Ptr`：格式探测与分派
- `hub_binfmt_detect(data, n) -> U8`：魔数探测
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
| `HUB_BINARY_SIZE` | = 376 | — | 根结构总大小 |

**子结构尺寸**：

| 结构 | 尺寸 |
|------|------|
| HubBinSection | 120 字节 |
| HubBinSegment | 96 字节 |
| HubBinSymbol | 72 字节 |
| HubBinImport | 72 字节 |
| HubBinExport | 72 字节 |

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
| HUB_BINFMT_MACHO | 3 | Mach-O（预留） |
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

### 已验证格式

- **ELF32/ELF64、小端/大端**：通过 `/bin/ls` 实测成功，输出示例：`fmt=1 bits=64 endian=1 kind=2 machine=62 entry=27312`
- **PE32/PE32+**：通过自建夹具验证，导入 `ExitProcess`+序号 7，导出 `Demo`（PE32） / `Forwarded -> OTHER.Func`（PE64）

### 测试

- `tests/cases/binary_formats.bs`：六个夹具断言测试
- `tests/data/binary/`：ELF64/ELF64_ext/ELF32_LE/ELF32_BE/PE32/PE64 六个二进制夹具
- 金标输出 `tests/expected/binary_formats.out`：字段值与数量对拍
- 门禁：`tests/run.sh binary_formats`、`tests/scan.sh`、`tests/name_uniq.sh` 均通过

### 关键模块引用

- `core.bs`：1400 段常量注册、`hub_type_is_valid`/`hub_type_name` 区间
- `L1-base/hub_ptr.bs`：`ptr_*` 底层接口
- `L1-base/hub_header.bs`：`hub_header_create` / `hub_header_free`
- `L2-structure/hub_slice.bs`：`slice_create/push/get/free`
- `L4-domain/binary/hub_binary.bs`：公共根/子结构
- `L4-domain/binary/hub_elf.bs`：ELF 解析器
- `L4-domain/binary/hub_pe.bs`：PE 解析器
- `L4-domain/binary/hub_binfmt.bs`：格式探测与统一入口
