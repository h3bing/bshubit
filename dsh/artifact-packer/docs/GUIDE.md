# 产物打包器（ZIP / 自解压）使用指南

把工作区里的一个目录打包成：

1. 标准 `.zip` 压缩包；
2. 原生自解压可执行文件（bshubit **BSFX v2**）：运行时解包到临时目录并启动入口程序。

插件本身不执行被分析的产物；打包时只读取源目录并写出目标文件。自解压包由用户运行后才会解包和执行入口。

## 快速开始

右侧边栏打开 **产物打包器**（或从引导页进入）：

1. 填写源目录，例如 `dist/site`；
2. 格式选择 `ZIP 压缩包` 或 `自解压可执行文件`；
3. 自解压模式填写入口程序，例如 `app.exe`；可选填写描述；
4. 输出文件留空时默认写到源目录同级（`dist/site.zip` / `dist/site.exe`）；
5. 点击 **打包**，完成后可点击 **查看产物** 读取条目、入口、描述、CRC32 和 SHA-256。

## 模型工具

| 工具 | 作用 | 参数 |
|---|---|---|
| `artifact_pack` | 目录 → ZIP 或 SFX | `path`、`format`、`output`、`entry`、`description`、`exclude`、`overwrite`、`timeout_ms` |
| `artifact_info` | 查看 ZIP/SFX 内容 | `path`、`limit` |

示例：

```js
artifact_pack({ path: 'dist/site', format: 'zip' })
artifact_pack({ path: 'dist/app', format: 'sfx', entry: 'app.exe', description: 'portable demo' })
artifact_info({ path: 'dist/app.exe', limit: 300 })
```

`artifact_info` 对 SFX 会返回：

- `version` / `method` / `payload_length` / `crc32`
- `entry`（入口相对路径）
- `description`（尾部描述）
- ZIP 载荷中的文件列表与总大小

不需要解包即可验证尾部信息；也可以直接运行产物 `--bsfx-info`。

## 人工命令

```text
/pack zip <dir> [output]
/pack sfx <dir> <entry> [output]
/pack info <file>
```

## 默认排除与限制

默认排除目录/文件：

```text
.git .hg .svn node_modules .temp .cache __pycache__ .venv venv .DS_Store Thumbs.db
```

`exclude` 可追加逗号分隔的名称或相对路径；符号链接默认跳过。输出文件自身不会被打进包。

| 限制 | 默认值 |
|---|---:|
| 单文件大小 `maxFileBytes` | 64 MiB |
| 源目录总大小 `maxTotalBytes` | 128 MiB |
| 文件数量 `maxEntries` | 2000 |
| 目录深度 `maxDepth` | 32 |
| `sfxpack` 超时 `timeoutMs` | 120000 ms |
| SFX 入口路径 | ≤ 27 UTF-8 字节 |
| SFX 描述 | ≤ 63 UTF-8 字节 |

输出必须位于 `projectRoot` 内；默认不覆盖已有文件，需显式 `overwrite: true`。写入采用临时文件 + rename。

## SFX 格式与运行行为

产物结构：

```text
[ bshubit sfxstub (PE/ELF) ][ ZIP payload (deflate/store) ][ 128B BSFX v2 trailer ]
```

运行时会：

1. 读取自身尾部 128 字节，校验 `BSSFX002` magic；
2. 把 ZIP 载荷解包到 `%TEMP%` / `TMPDIR` 下的唯一目录 `bsfx-<crc>-<pid>-<rnd>-<attempt>`；
3. `chdir` 到解包目录，执行 `entry`，透传参数和退出码。

注意：解包临时目录不会自动删除；自解压/落地可执行是杀毒软件常见误报形态，公开分发建议代码签名。

## 平台与依赖

- **ZIP 模式**：纯 JavaScript（Node 内置 zlib），跨平台。
- **SFX 模式**：Windows 默认使用包内 `tools/win32/sfxpack.exe` 与 `sfxstub.exe`（来自 bshubit 仓库，MIT）。Linux/macOS 可通过配置 `bshubitRoot` 或 `sfxPack` / `sfxStub` 指向对应平台构建。

## 配置

| 字段 | 默认 | 说明 |
|---|---|---|
| `projectRoot` | 当前 Session 工作区 | 可选的读写根覆盖 |
| `maxFileBytes` | `67108864` | 单文件上限 |
| `maxTotalBytes` | `134217728` | 源目录总大小上限 |
| `maxEntries` | `2000` | 文件条目上限 |
| `maxDepth` | `32` | 目录深度上限 |
| `timeoutMs` | `120000` | `sfxpack` 超时 |
| `bshubitRoot` | 未设置 | bshubit 检出目录（读取 `bin/sfxpack[.exe]`、`bin/sfxstub[.exe]`） |
| `sfxPack` / `sfxStub` | Windows 使用内置工具 | 显式指定 SFX 工具路径 |

## 联系与仓库

- 许可证：**MIT**（见包内 `LICENSE`）
- 仓库：<https://github.com/h3bing/bshubit/tree/master/dsh/artifact-packer>
- 联系邮箱：**h3bing@163.com**
