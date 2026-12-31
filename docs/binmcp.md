# binmcp — 给工作台用的二进制结构查询 MCP

> 仓库：<https://gitee.com/h3bing/bshubit>
> 落点：`L6-app/agent/mcp/binmcp.bs`（stdio 入口）+ `binmcp_lib.bs`（协议与全部工具）
> 内核：`L4-domain/binary/hub_binary.bs` + `hub_binfmt.bs`
> 门禁：`tests/cases/binmcp.bs` → `tests/expected/binmcp.out`（`bash tests/run.sh =binmcp`，29 条判线）

一句话：**只读地“看”一个 ELF/PE/Mach-O 文件**——格式、位宽、依赖、符号、节表、导入导出、PDB/build-id。
不执行、不加载、不反汇编、不反编译、不验签。

---

## 一、怎么跑

```bash
make binmcp            # → bin/binmcp
bin/binmcp             # stdio，一行一条 JSON-RPC
bin/binmcp < req.jsonl
```

MCP 客户端配置：

```json
{ "mcpServers": { "binmcp": { "command": "<repo>/bin/binmcp" } } }
```

开发期也可以：

```bash
bin/bshost L6-app/agent/mcp/binmcp.bs --run
```

`BINMCP_LOG=1` 把每条请求的方法/工具/耗时打到 stderr。协议：MCP `2024-11-05`。

---

## 二、五个工具

| 工具 | 作用 | 参数 |
|---|---|---|
| `help` | 手册 | `topic?` |
| `info` | 容器/平台/依赖/符号计数 + build-id/comment/PDB/SFX 尾部 | `path` |
| `sections` | 节表 | `path`、`limit?`（默认 200）、`filter?`（节名子串） |
| `symbols` | 符号 / 导入 / 导出 / ELF 动态依赖 | `path`、`kind=all\|symbol\|import\|export\|dep`、`filter?`、`limit?` |
| `deps` | ELF 动态依赖 + PE 导入模块 | `path` |

所有工具只读；失败回 `isError:true` 与 `{"ok":false,"error":"..."}`。

---

## 三、`info` 回执

```json
{"ok":true,"path":"tests/data/binary/elf_detail.bin","source_size":688,
 "format":"ELF","bits":64,"endian":"LE","kind":"executable","machine":62,
 "entry":"0x0","image_base":"0x0","image_size":0,"header_size":64,
 "timestamp":0,"subsystem":0,
 "counts":{"segments":0,"sections":6,"symbols":0,"imports":0,"exports":0,
           "deps":4,"dirs":0,"notes":1,"resources":0,"reloc_blocks":0,
           "debug_entries":0},
 "build_id":"0102030405060708090a0b0c0d0e0f1011121314",
 "comment":"GCC: (test) 13.2.0","pdb":null,"sfx":null}
```

`counts` 是入口；`build_id` 只对 ELF GNU note 有值；`comment` 只对 ELF `.comment` 有值；
`pdb` 只对 PE CodeView 有值。PE 还会带 `resources` / `reloc_blocks` / `debug_entries`。

`sfx` 是自解压尾部（`L4-domain/binary/hub_sfx.bs`）：普通二进制为 `null`；自解压产物为

```json
"sfx":{"version":2,"method":1,"payload_off":145824,"payload_len":11227,
       "crc32":"9b4fcf59","desc":"portable demo","entry":"hello"}
```

`desc` / `entry` 来自 `sfxpack` 写入的 128 字节尾部，所以不必解包就能看出
「这是自解压包、入口是谁、描述是什么」。对应的 `--bsfx-info` 与 `strings | grep BSFX`
见 [`sfx.md`](sfx.md)。

---

## 四、`sections` 与 `symbols`

`sections` 返回：

```json
{"index":1,"name":".dynstr","type":3,"flags":0,"addr":"0x0",
 "offset":64,"size":43,"mem_size":43,"align":1,"link":0,"info":0}
```

`symbols` 返回统一数组的 `items`，每项带 `kind`：

- `symbol`：index/name/value/size/bind/visibility/defined/sym_kind/shndx
- `import`：index/module/name/by_ordinal/ordinal/hint/iat
- `export`：index/name/ordinal/rva/forwarder
- `dep`：index/name/dep_kind（1=NEEDED, 2=SONAME, 3=RPATH, 4=RUNPATH）

---

## 五、`deps`

```json
{"ok":true,
 "deps":[{"kind":"dep","index":0,"name":"libfoo.so","dep_kind":1},
         {"kind":"dep","index":1,"name":"libbar.so","dep_kind":1},
         {"kind":"dep","index":2,"name":"libdetail.so","dep_kind":2},
         {"kind":"dep","index":3,"name":"/opt/lib","dep_kind":4}],
 "modules":[]}
```

ELF 看 `deps`；PE 看 `modules`（导入 DLL 名）。Mach-O 目前两者都可能为空，
因为 `LC_LOAD_DYLIB` 尚未物化；段/节/符号仍可读。

---

## 五·一、真实读数

本仓自己的产物（`bin/binmcp` 实测，非夹具）：

```json
// info("bin/bshost")
{"ok":true,"path":"bin/bshost","source_size":643884,"format":"ELF","bits":64,
 "endian":"LE","kind":"executable","machine":62,"entry":"0x405d40",
 "image_base":"0x400000","image_size":2893704,"header_size":64,
 "counts":{"segments":5,"sections":30,"symbols":357,"imports":101,"exports":255,
           "deps":2,"dirs":0,"notes":0,"resources":0,"reloc_blocks":0,"debug_entries":0},
 "build_id":null,"comment":null,"pdb":null,"sfx":null}

// deps("bin/bshost") → libm.so.6 / libc.so.6（两个 DT_NEEDED）
```

仓库自带的 Windows 工具链（`tcc/tcc.exe`）：

```json
// info("tcc/tcc.exe")
{"ok":true,"path":"tcc/tcc.exe","source_size":23552,"format":"PE","bits":64,
 "endian":"LE","kind":"executable","machine":34404,"entry":"0x4015a0",
 "image_base":"0x400000","image_size":45056,"header_size":1024,
 "timestamp":1513499253,"subsystem":3,
 "counts":{"segments":0,"sections":7,"symbols":0,"imports":93,"exports":0,
           "deps":0,"dirs":16,"notes":0,"resources":0,"reloc_blocks":0,"debug_entries":0}}
```

`machine=62` 是 ELF 的 x86-64；`machine=34404`（0x8664）是 PE 的 x64。
`bshost` 的 `symbols=357 / imports=101 / exports=255` 说明 ELF 侧同时读到了
`.symtab` 与 `.dynsym`；`tcc.exe` 的 `imports=93 / dirs=16` 说明 PE 导入表
与 16 个数据目录都解出来了。

---

## 六、边界

- 不反汇编、不反编译、不加载执行、不验签、不展开资源内容（只数叶节点）。
- Mach-O 只解段/节/符号/entry；`LC_LOAD_DYLIB` 等动态依赖尚未接。
- 文件上限 256 MiB；超过回 `isError`，不 mmap、不流式。
- 路径由调用方给，不限制在工作区；权限由 MCP 客户端/宿主负责。
- 只读：不会修改、不会修补、不会写回二进制。

---

## 七、测试

```bash
bash tests/run.sh =binmcp
```

29 条判线覆盖：协议握手、工具 schema、help、ELF 依赖/note/build-id/comment、
ELF 符号 bind/visibility/defined、PE 16 目录/资源/重定位/debug/PDB、错误路径、
resources/prompts。夹具来自 `tests/data/binary/elf_detail.bin` 与 `pe_detail.exe`。
