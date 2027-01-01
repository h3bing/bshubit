# sfx — 把目录打进一个自解压可执行文件

> 仓库：<https://gitee.com/h3bing/bshubit>
> 落点：`L6-app/sfx/sfx_stub.bs`（原生外壳）+ `sfx_pack.bs`（打包器）；
> 尾部格式与识别在 `L4-domain/binary/hub_sfx.bs`（`hub_binary` 直接复用）
> 内核：`L4-domain/compression/hub_zip.bs`（ZIP 双向）+ `L4-domain/system/hub_file.bs`
> 门禁：`tests/sfx_gate.sh`（`bash tests/all_gates.sh --gate=sfx_gate.sh`）

一句话：**一个文件，既是可执行程序，又是它自己的压缩包。** 运行它 → 解包到临时目录 →
`chdir` 进去 → `exec` 内层程序；内层程序读同目录的资源，参数和退出码原样透传。

不是加壳、不是虚拟机：外壳是普通 ELF/PE，载荷是标准 ZIP，尾部只是 128 字节的索引。
这 128 字节同时是**标识**：`binmcp info`、`--bsfx-info` 和 `strings` 都能看出
「这是一个自解压包、载荷多大、入口是谁、描述是什么」，不必解包。

---

## 一、怎么造

```bash
make sfx            # → bin/sfxstub + bin/sfxpack
# 或分开：make sfxstub / make sfxpack

# 1) 编内层程序（和普通 bshost 产物一样）
bin/bshost hello.bs -o payload/hello

# 2) 把「目录」打进 stub，入口是载荷内的相对路径；描述可选
bin/sfxpack bin/sfxstub payload app "portable demo" hello

# 3) 单文件运行
./app arg1 arg2

# 3b) 只看标识，不解包
./app --bsfx-info
```

`make sfx` 只是把两件工具编出来；打包是 `bin/sfxpack` 在构建/发布脚本里做的。

## 二、格式

```
[ stub：bshost 产出的原生 ELF/PE ][ payload：ZIP（各条目 deflate）][ trailer 128B ]
```

ELF/PE 加载器只按头部/程序头映射，文件尾部的 overlay 不参与加载——所以产物仍是合法
可执行文件（`file` 照常识别为 ELF/PE）。尾部 128 字节（小端）：

| 偏移 | 字段 | 类型 | 含义 |
|---:|---|---|---|
| 0 | magic | U64 | `"BSSFX002"` 的小端值 `0x3230305846535342` |
| 8 | version | U16 | 2 |
| 10 | method | U16 | 1 = ZIP 载荷 |
| 12 | flags | U32 | 保留，0 |
| 16 | payload_len | U64 | 载荷字节数（不含 trailer） |
| 24 | crc32 | U32 | 载荷 CRC32，同时用作解包缓存目录名 |
| 28 | desc_len | U32 | 描述长度（0..63） |
| 32 | desc[64] | bytes | 人类可读描述，NUL 补齐 |
| 96 | entry_len | U32 | 入口相对路径长度（0..27） |
| 100 | entry[28] | bytes | 入口相对路径，NUL 补齐 |

单一真值在 `hub_sfx.bs`：`sfx_pack` 写、`sfx_stub` 读、`hub_binary` 识别，三处共用同一组
常量与偏移。`hub_binary_sfx_probe` 在格式解析成功后调用一次，命中则把 `version/method/
payload_off/payload_len/crc/desc/entry` 落到 `HubBinary` 的 `sfx_*` 字段。

## 三、运行时流程（sfx_stub）

1. 找自身：Linux 用 `/proc/self/exe`（绝对、抗 PATH/软链），否则 `argv[0]`；
2. 读最后 128B，验 magic、version；取 `payload_len`；
3. `argv[1] == --bsfx-info` 时只打印标识/描述/入口，直接退出（不解包）；
4. `hub_zip_parse` 载荷；
5. 解到 `$TMPDIR/bsfx-<crc>-<pid>-<rnd>-<attempt>`（`TMPDIR`/`TEMP`/`TMP`/`/tmp` 依次回退；
   - 条目名过 `sfx_rel_ok`（拒绝对路径 / `..` / 反斜杠 / 盘符），防 zip-slip；
   - `hub_path_mkparents` 建父层，`hub_file_write_all` 落盘；
6. 从尾部读 `entry`，拼绝对路径，`chmod 0755`；
7. `chdir` 到解包根（内层程序用相对路径读同目录资源）；
8. `exec` 入口并转发自身 `argv[1..]`：
   - Linux：`execvp` 直接替换当前进程；
   - Windows：`hub_execvp` 起 `CreateProcess` 并等待，回传退出码。

## 四、打包流程（sfx_pack）

1. 校验入口相对路径、确认它在载荷里存在；描述缺省为
   `"bsfx self-extracting zip payload"`；
2. 递归遍历目录（`hub_opendir`/`hub_readdir`），每个文件按相对路径 `hub_zip_add`
   （`HUB_ZIP_DEFLATE`）；名字副本挂在链表里，活到 `hub_zip_encode` 之后；
3. `hub_zip_encode` 出载荷，算 CRC32，`sfx_trailer_build(desc, entry)` 写 128B trailer；
4. 依次写出 `stub` + `zip` + `trailer`，`chmod 0755` 产物。

## 五、识别：不只是「能跑」

- **尾部 magic**：`binmcp info` 读到 `sfx` 对象（`is` / `version` / `method` /
  `payload_off` / `payload_len` / `crc32` / `desc` / `entry`）；非 SFX 时 `sfx` 为 `null`。
- **`strings`**：外壳里带稳定 banner `"BSFX self-extracting binary v2 (zip payload)"`，
  `strings app | grep BSFX` 可见。
- **`--bsfx-info`**：外壳直接打印同一份尾部信息，不进内层程序：
  ```text
  $ ./app --bsfx-info
  BSFX self-extracting binary v2 (zip payload)
  version=2 method=1 payload_len=11326 crc32=bd98bb63
  entry=hello
  desc=portable demo
  ```

## 六、真实读数

```text
$ bin/sfxpack bin/sfxstub /tmp/demo/payload /tmp/demo/app.sfx "portable demo" hello
sfxpack: /tmp/demo/app.sfx（shell 145824 + payload 11227）

$ file /tmp/demo/app.sfx
ELF 64-bit LSB executable, x86-64, ... stripped

$ TMPDIR=/tmp/demo/tmp ./app.sfx foo bar
HELLO from-inside-bundle
 argc=3
foo
bar
```

- `bin/sfxstub` ≈ 142 KiB；内层 `hello` ≈ 29 KiB；打成一个 ≈ 154 KiB 的单文件。
- 解包目录 `bsfx-<crc>-<pid>-<rnd>-<attempt>`（每次运行 mkdtemp 语义新建；已存在则换名重试，绝不复用/不沿预放目录写入；不自动删除）。
- 退出码透传：内层 `return 7` ⇒ 外层 `$? == 7`；Linux 上是 exec 替换、天然一致。
- 裸 `bin/sfxstub`（没有尾部）必须报 `不是自解压文件（magic 不符）` 并退出 1。

## 七、边界

- **适合**：把「一个程序 + 它要读的静态资源」交付成单文件；安装器/便携工具/
  把模型、字体、页面、子程序一起带走。
- **不适合**：想改载荷却不重新打包（尾部长度/CRC 是打包时写死的）；想完全不落盘
  （Linux 可用 `memfd_create`+`fexecve`，本版没接）；想用外层签名覆盖内层（签的是外层）。
- **杀软**：自解压 + 落地可执行是典型误报形态；分发前用真实杀软/签名流程验。
- **临时目录**：解包根每次运行唯一（`bsfx-<crc>-<pid>-<rnd>-<attempt>`），永不自动删除；需要清理就删 `$TMPDIR/bsfx-*`。
- **`--bsfx-info` 占位**：外壳会拦截第一个参数 `--bsfx-info`；内层程序若也要这个参数，
  用其他名字（或放进资源里）。
- **Windows**：`hub_execvp` 会等内层结束并回传退出码；落盘路径用 `TEMP`/`TMP`。
  本版只在 Linux 上跑了端到端门禁，Windows 路径如实标为未验。
- **不是「源码进、单文件出」**：内层仍是已编译的二进制；要「单文件自带编译器」
  见前几轮的字节码 VM 讨论，那是另一个量级。

## 八、门禁

```bash
bash tests/sfx_gate.sh
# 或
bash tests/all_gates.sh --gate=sfx_gate.sh
```

判线（`tests/sfx_gate.sh`）：编内层 → 打包 → 产物比 stub 大 → 运行输出
`SFXHELLO bundle-data` / `ARGC 3` / 转发 `alpha` `beta` → 解包目录里确有 `data.txt` →
`seven` 参数必须退出 7 → 裸 stub 必须退出 1 → `--bsfx-info` 必须含 `entry=hello` 与描述。

两个负例（伪造定长字段无 NUL 的 trailer、带 `../zipslip_evil.txt` 的 ZIP 条目）依赖
Python 生成夹具；没有 `python3`/`python` 时它们打印 `SKIP (no python)` 并**计入失败**
（最终 `RESULT: FAIL`），不会假绿。zip-slip 的落盘检查只覆盖 `$W/tmp_slip` 子树
（含实际解包根 `$W/tmp_slip/keep`），不代表检查了工作区内其他位置或仓外位置。
