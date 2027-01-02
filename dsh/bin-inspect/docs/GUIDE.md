# 二进制检查器（PE / ELF / Mach-O / COFF）

只读检查 Windows PE、Linux ELF、macOS Mach-O、COFF 目标文件与 `.lib`/`.a` 归档：文件头、节区、导入/导出、符号、动态依赖、版本信息、图标、嵌入清单、字符串与十六进制转储。插件提供右侧查看器和 11 个 `bin_*` 模型工具；分析对象不执行、不联网。

> 关键词：PE、ELF、Mach-O、可执行文件、exe、dll、逆向、安全分析、导入表、导出表、IAT、符号表、节区、熵、版本信息、版本号、图标、ICO、清单、manifest、requestedExecutionLevel、字符串、strings、hexdump、十六进制、依赖、DT_NEEDED、RPATH、签名、覆盖区、overlay、Fat/Universal。

![节区布局](visuals/sections.png)

![熵热力图](visuals/entropy.png)

## 适合谁

- **逆向与安全分析**：快速看 PE 导入/导出、ELF 动态符号、Mach-O dylib、节区熵、嵌入清单权限。
- **交付与发布检查**：确认产物位数、依赖、签名是否存在、是否有额外覆盖区、版本号与图标是否符合预期。
- **交叉编译与故障定位**：在不安装 `dumpbin`、`objdump`、PE-bear、Ghidra 的机器上，先做一次结构级初检。
- **大模型协作**：把「这个 exe 依赖哪些 DLL、入口在哪、有没有清单、图标几层级」变成可读的工具结果，而不是让模型猜。

## 快速开始

1. 按 `Ctrl+Alt+B`（macOS `Command+Alt+B`），或在右侧边栏引导页选择「二进制检查器」。
2. 输入路径后点 **检查**，例如 `bin/bshost.exe`；也可以点 **扫描项目**，从列表里点一个文件。
3. 用顶部标签切换：概览、节区、导入、导出、符号、字符串、资源、异常、可视化、十六进制；概览页可一键「校验签名」（Windows，调用系统校验器）。
4. 点击节区行或字符串行，自动跳到对应文件偏移的十六进制视图。

## 功能对照

| 标签 | 内容 | 典型用途 |
|---|---|---|
| 概览 | 格式/位数/端序、类型、机器、入口 RVA/VA、镜像基址、SHA-256/MD5、时间戳、子系统、签名存在性与证书表摘要、覆盖区、PDB/build-id/UUID、依赖；平台/OSABI、校验和、安全特性、模块统计、.NET 类型/方法数、编译链；「校验签名」按钮 | 先判断「这是什么文件、依赖谁、平台/编译链是什么、有没有异常覆盖区」 |
| 节区 | 名称、地址、大小、文件偏移、熵、标志 | 找 `.text`/`.data`/`.rdata` 偏移，判断加壳或高熵节区 |
| 导入 | PE 模块、函数名/序号、IAT | 判断依赖的 DLL 与 API |
| 导出 | 名称、序号、RVA、转发器 | 确认 DLL 对外接口 |
| 符号 | ELF `.symtab`/`.dynsym`、Mach-O nlist、COFF 符号表；PE 无符号表时回退导入/导出 | 按名字查函数、按模块过滤导入 |
| 字符串 | ASCII 与 UTF-16LE，带文件偏移 | 找 URL、路径、错误文案、残留调试信息 |
| 资源 | PE 版本信息（多语言表）、图标组（ICO 预览）、嵌入清单与 XML、可筛选资源条目 | 核对版本号、公司、图标、UAC 级别、DPI、supportedOS |
| 资源条目 | 全部资源类型/名称/语言/大小；对话框、菜单（含 popup 子菜单）、加速键、字符串表 → JSON；图标/位图/游标/RC 数据可选 Base64 | 把 GUI 资源交给模型做结构化分析，而不是只看数量 |
| 异常 | `error`/`warn`/`info` 结构提示：校验和、时间戳、节区越界、可写可执行、高熵、可执行栈、未签名、覆盖区、.NET 等 | 快速发现“值得进一步看”的结构问题，不做漏洞判定 |
| 可视化 | 生成 PNG：节区布局图（颜色=代码/数据/只读/WX）、熵热力图、图标/位图预览 | 多模态模型可直接“看”二进制结构；也可保存后用 `read_image` 读取 |
| 十六进制 | 偏移/hex/ASCII 三列，可翻页与改长度 | 定位任意字节，验证节区/字符串偏移 |

## 给大模型的接口

### 工具选择

| 工具 | 什么时候用 | 关键参数 | 返回要点 |
|---|---|---|---|
| `bin_scan` | 不知道有哪些二进制，或要批量盘点 | `root`、`timeout_ms`、`output`（text/json/csv）、`include_unknown` | 每个文件 `path`/`size`/`label`/`format`/`bits`/`endian`/`machine`/`machine_name`/`kind`/`status`/`architectures`；顶层含 `count`/`scanned`/`recognized`/`unknown`/`total_bytes`/`by_format` |
| `bin_info` | 已有一个文件，需要整体画像 | `path` | 格式/平台/端序/机器/入口/校验和/安全特性/模块统计/节区与导入导出计数/版本/图标数/清单级别/签名/覆盖区/编译链/异常 |
| `bin_sections` | 需要节区表或文件偏移 | `path` | `index`、`name`、`addr`、`size`、`offset`、`entropy`、`flags_text` |
| `bin_symbols` | 按名字/模块找符号或导入导出 | `path`、`query`、`limit` | ELF/Mach-O 符号；PE 回退为导出 + 导入 |
| `bin_deps` | 只关心依赖 | `path` | PE 导入模块；ELF `DT_NEEDED`/`SONAME`/`RPATH`/`RUNPATH`；Mach-O dylib |
| `bin_strings` | 找 URL、路径、错误文案、调试残留 | `path`、`min_length`、`limit` | `{offset,text,encoding}`，`offset` 可直接用于 `bin_hexdump` |
| `bin_hexdump` | 看任意位置的真实字节 | `path`、`offset`、`length` | 每行 16 字节的 offset/hex/ASCII；`length` 上限 65536 |
| `bin_resources` | 列出并解码 GUI 资源 | `path`、`type`、`name`、`include_base64`、`max_bytes` | 对话框/菜单/加速键/字符串表 → JSON；二进制资源可选 Base64 |
| `bin_render` | 生成 PNG 可视化 | `path`、`mode`（sections/entropy/icon/bitmap）、`include_base64` | 保存到 `.temp/dsh-bin/render/<name>.png`，返回相对路径/尺寸/字节数 |
| `bin_disasm` | 需要入口附近的指令视图 | `path`、`limit`、`timeout_ms` | 流式调用外部 `objdump -d`，达到 `limit` 行后停止子进程；返回 `lines`/`count`/`truncated`/`elapsed_ms`，不返回完整输出；`objdump` 不在 PATH 时返回可读错误 |
| `bin_verify` | 需要 Windows Authenticode 校验结果 | `path`、`timeout_ms` | 调用 `Get-AuthenticodeSignature`，返回 `status`、签名者主题/签发者/到期时间/指纹、时间戳证书摘要（需 Windows） |

### 路径与单位

- `path` 是相对**配置的项目根**的路径（如 `bin/bshost.exe`），也可以是项目根内的绝对路径；项目根外的路径会被拒绝。
- `offset` 是 **0 起始的字节偏移**；`length` 是**字节数**，不是行数；`limit` 是**返回条数**。
- `bin_info` 的 `entry` 是可执行文件镜像中的虚拟地址（PE 为 `image_base + RVA`），同时给出 `entry_rva`。
- `bin_sections` 的 `offset` 是**文件偏移**，可直接传给 `bin_hexdump`；`addr` 是节区虚拟地址。
- `bin_symbols` 的 `value` 对 PE 导入是 IAT 虚拟地址，对 ELF/Mach-O 是符号值；`query` 不区分大小写，匹配名称或模块。
- 解析类工具只读：不会执行或加载样本、不会联网；`bin_render` 只向 `renderDir` 内写 PNG；`bin_disasm`/`bin_verify` 只调用外部 `objdump` 或 Windows 签名校验器读取文件。

### 推荐调用顺序

1. 路径未知：先 `bin_scan`，从结果里选一个 `path`。
2. 单文件画像：`bin_info`。
3. 需要节区偏移：`bin_sections`，再用 `bin_hexdump` 看指定偏移。
4. 需要导入/导出/符号：`bin_symbols` 加 `query`，或直接看 `bin_info` 的计数。
5. 需要字符串：`bin_strings`，对可疑偏移调用 `bin_hexdump`。
6. 需要解释清单权限：`bin_info` 的 `manifest: level=...` 行，或在查看器「资源」页看 XML。

### 输出约定

- 每个工具的文本结果第一行是固定摘要，例如 `bin_info · PE64 x64 executable · 389120 bytes`、`bin_deps · 4 dependency(ies) · bin/bshost.exe`。
- 后续每行是一条记录，缩进两格；字段用 `key=value` 或表格列，便于直接引用。
- 失败时抛出可读错误：路径越界、文件不存在、文件过大、格式不支持（`PE signature not found` / `ELF header truncated` / `unrecognized executable format`）。
- 结果可能截断：`bin_info`/`bin_symbols` 有 `limit`，`bin_scan` 有文件/时间上限，`bin_hexdump` 有 64 KiB 上限；截断时会明确提示。

### `bin_scan` 结构化输出

- `output: "json"`（默认 `text`）：返回对象字段 `ok`、`root`、`count`、`scanned`、`recognized`、`unknown`、`total_bytes`、`include_unknown`、`by_format`、`truncated`、`elapsed_ms`、`files`。
- `files[]` 字段：`path`、`size`、`label`、`format`、`family`、`bits`、`endian`、`machine`、`machine_name`、`kind`、`status`，fat Mach-O 额外带 `architectures`。
- `label` 用于展示和分组，例如 `PE64`、`ELF32`、`Mach-O64`、`Mach-O fat×3`、`COFF64`、`Archive`、`ELF [truncated]`。
- `status`：`ok` 表示头部探测通过（不等于完整解析通过）；`truncated` 表示魔数对但头部不完整；`invalid` 表示头部字段矛盾/非法；`unknown` 表示扩展名命中但魔数未识别。
- `include_unknown: false` 时只返回已识别文件，`unknown`/`scanned` 仍保留统计；`by_format` 按 `label` 汇总 `{count, bytes}`。
- `output: "csv"`：表头为 `path,label,format,bits,status,size,machine,machine_name,kind,endian,architectures`，路径按 RFC 4180 规则转义。
- COFF 目标文件只在 `.obj`/`.o`/`.coff` 扩展名下按头部探测，避免把普通数据误判为 COFF。

## 命令

| 命令 | 说明 |
|---|---|
| `/bin info <path>` | 整体画像，等价 `bin_info` |
| `/bin sections <path>` | 节区表 |
| `/bin symbols <path> [query]` | 符号/导入导出过滤 |
| `/bin deps <path>` | 依赖列表 |
| `/bin strings <path>` | 字符串与偏移 |
| `/bin hexdump <path>` | 十六进制转储 |
| `/bin resources <path> [type]` | 资源条目摘要 |
| `/bin render <path> [mode]` | 生成 PNG 并返回路径 |
| `/bin disasm <path> [limit]` | 调用 `objdump` 查看前若干行反汇编（可选外部能力） |
| `/bin verify <path>` | Windows Authenticode 校验状态 |
| `/bin scan [root]` | 扫描项目内二进制 |

## 配置

| 字段 | 默认 | 说明 |
|---|---|---|
| `projectRoot` | 当前 Session 工作区 | 可选的读取根覆盖；省略时使用会话工作目录 |
| `maxFileBytes` | `134217728` | 单文件上限（默认 128 MiB），超限直接拒绝 |
| `maxScanFiles` | `2000` | `bin_scan` 返回的文件数上限 |
| `renderDir` | `.temp/dsh-bin/render` | PNG 输出目录，必须位于 `projectRoot` 内 |
| `cacheEntries` | `4` | 解析缓存条目数（0 关闭；LRU：命中会刷新顺序，文件变更会清掉旧键） |
| `cacheMaxBytes` | `16777216` | 参与缓存的单文件上限（默认 16 MiB） |
| `objdump` | `objdump` | `bin_disasm` 使用的反汇编器可执行文件名/路径 |
| `signatureVerifier` | `powershell.exe` | `bin_verify` 使用的 PowerShell 可执行文件名/路径 |

修改后重新加载插件：`plugin_manager({ action: 'set_plugin', target: 'include:bshubit-bin-inspect', enabled: true })`。

## 边界

- **分析对象只读**：不执行、不加载样本、不联网；只有 `bin_render` 在 `renderDir` 内写 PNG。
- **`bin_info` 的 Authenticode 只解析不校验**：从证书表解析 PKCS#7 证书主体/签发者/序列号/有效期/签名算法，但不做证书链或吊销校验；需要系统校验结果用 `bin_verify`（Windows）。
- **反汇编是可选外部能力**：`bin_disasm` 调用本机 `objdump` 看入口附近指令，流式输出并在达到 `limit` 后提前停止，不是内置反汇编器，也不做反编译/源码还原；需要完整控制流分析请用专门工具。
- **签名校验是可选外部能力**：`bin_verify` 在 Windows 上调用系统 `Get-AuthenticodeSignature`；非 Windows 返回明确错误。
- **PE 资源**：版本信息、图标组、清单完整解析；对话框、菜单、加速键、字符串表解析为 JSON；图标、位图、游标、字体、RC 数据可选 Base64（默认关闭，单资源 64 KiB 上限）。
- **异常是启发式提示**，不是漏洞判定：校验和、时间戳、节区熵、可写可执行、可执行栈等只说明“值得进一步看”。
- **Fat Mach-O**：列出全部架构，并解析每个切片的细节字段。
- **COFF / 归档**：解析目标文件节区与符号表、`.lib`/`.a` 成员列表；不展开归档内每个成员的符号。
- **扫描范围**：跳过隐藏目录与常见依赖/产物目录（`.git`、`node_modules`、`dist`、`build`、`out`、`target`、`obj` 等），可通过 `root` 指定子目录；不会因为目录名是 `bin` 而跳过。
- **单次上限**：文件 128 MiB、扫描 2000 个文件、hexdump 64 KiB、符号/字符串返回条数可配。

## 常见问题

**为什么打不开 `C:\Windows\System32\notepad.exe`？**  
路径被限制在 `projectRoot` 内；把它复制到项目目录，或把 `projectRoot` 改成需要的根。

**签名显示「存在」，为什么还说不可信？**  
`bin_info` 只从安全目录解析证书表（主体/签发者/序列号/有效期），不做证书链、时间戳或吊销校验；需要系统校验结果请用 `bin_verify`（Windows）。

**支持 .NET / Go / Rust 吗？**  
支持解析它们的 PE/ELF/Mach-O 容器（节区、导入导出、版本、清单等），但不做元数据反编译或源码还原。

**为什么 `bin_scan` 没扫到某个文件？**  
它按魔数（`MZ`、`ELF`、Mach-O）和常见扩展名识别，并跳过隐藏/依赖/产物目录；用 `root` 指向具体目录再试。

**`bin_symbols` 对 PE 为什么返回导入/导出？**  
PE 通常没有静态符号表；工具回退到导出表 + 导入表，并在结果里标 `bind=export/import`。

## 联系与仓库

- 许可证：**MIT**（见包内 `LICENSE` 或仓库根 `LICENSE`）
- 联系邮箱：**h3bing@163.com**
- 主仓库（GitHub）：<https://github.com/h3bing/bshubit>
- 国内镜像（Gitee）：<https://gitee.com/h3bing/bshubit>

插件位于 bshubit 仓库的 `dsh/bin-inspect/` 目录。
