allowed_tools: read,write,edit,compile,run,bash,api_lookup,api_detail
# 封闭系统规范（数据不出项目目录，配置用 JSON）

## 一句话
本项目是封闭系统：**所有持久数据 / 配置都在项目目录内**；**环境变量只做进程级传递，不做状态**；**配置优先 JSON 文件**。

## 四条铁律
1. **持久数据不出项目目录**：`user/<acct>/`、`.agent/`、`store/`、`config/`、`bin/*.json`；不要写 `~/.config`、`/var/lib`（部署单元除外）、系统注册表。
2. **环境变量不做状态**：不用 `hub_getenv` 读配置 / 状态；env 只用于**进程启动参数**与**密钥值**。配置一律 JSON。
3. **临时产物只落项目内 `.temp/`**：测试侧由 `config/paths.conf` 的 `TEMP_DIR=.temp` 统一；产品侧 `hub_path_tmpdir()` 只用于**用完即删**的临时文件，绝不做持久状态。
4. **密钥不落盘**：`config/providers.json` 只存**环境变量名**，值不落盘；`--auth` 会经 `ps` 泄露，优先用配置里的 env 名。

## 落点表
| 数据 | 位置 | 格式 |
|---|---|---|
| 编译器 / 宿主配置 | `bin/bshost.json`、`bin/bslsp.json` | JSON（与可执行同目录） |
| provider 列表 | `config/providers.json` | JSON；密钥只存 env 名 |
| 用户档案 | `user/<acct>/profile.json` | JSON |
| 会话 | `user/<acct>/sessions/*.json`、`<store>/<account>/<id>.json` | JSON |
| 记忆 | `.agent/memory/{bugs,facts,prefs}.json` | JSON |
| 模型画像 | `.agent/profiles/<provider>__<model>.json` | JSON |
| CKB 索引 | `.agent/ckb/index.json` | JSON |
| 遥测 | `.agent/telemetry/*.jsonl` | JSONL（追加） |
| 技能 | `.agent/skills/*.md` | Markdown |
| 主题 / 图标 | `resource/themes/*.json`、`resource/icons.json` | JSON |
| 临时产物 | `.temp/`（项目内） | 用完即删 |

## 判据
- **新增配置**：加 JSON 字段，不改 `hub_getenv`；缺键取内置默认。
- **新增状态**：落 `user/<acct>/` 或 `.agent/`，用 JSON；不要放 env、不要放 `/tmp`。
- **新增密钥**：在 JSON 里写 env 变量名（如 `"api_key_env": "MY_KEY"`），值由进程环境提供；不要把值写进 JSON。
- **新增临时文件**：用 `.temp/`（测试）或 `hub_path_tmpdir()`（产品，仅 scratch）；用完删。
- **跨平台路径**：内部一律 `/`；`hub_path_to_win/unix` 转原生；不硬编码 `C:\` / `/tmp`。

## 部署单元是显式例外
`deploy/bsagent.service` 的 `--store /var/lib/bshubit --ws /var/lib/bshubit/ws` 是**运维显式指定**的数据目录，不是产品默认。产品默认应落在项目内（`--store` / `--ws` / `--user-root` 指向项目目录）。不要把这条例外推广到普通代码。

## 反例
- `hub_getenv("HOME")` 拼 `~/.config/...`。
- 把配置写进环境变量（`export MY_CONFIG=...`）。
- 把持久状态写到 `/tmp`、`/var/tmp`、系统临时目录。
- 在 JSON 里写明文密钥。
- 用 `--auth <value>` 传密钥（`ps` 可见）。
- 在代码里硬编码绝对路径。
- 把 `.agent/` 或 `user/` 里的状态当「可重建缓存」随便删。

## 验证
- 配置读写：`bash tests/cli_gate.sh`（`--config` / `--auth` / `--user-root` / `--project`）。
- 路径真相：`config/paths.conf` + `tests/paths.sh`；`bash tests/scan.sh`（路径 / 依赖）。
- 跨平台：见 `cross-platform`。
- 发布：`make dist` 只打 `bin/` + `tcc/libtcc.dll`；数据目录不随包。
