# dsh/ — bshubit 的 DeepSeek Harness 集成

这个目录是 bshubit 与 DeepSeek Harness（DSH）之间的全部集成代码；bshubit 本体（`L1-base` 到 `L6-app`、`bin`、`tests`、`docs`、`scripts` 等）仍保留在仓库原位置。

## 目录

| 路径 | 作用 | 状态 |
|---|---|---|
| `bshubit-mcp/` | 把 8 个本地 MCP 服务（图像、音频、视频、GUI、GIS、二进制、文档、统一 CAD）接入 DSH；按会话工作区动态注册 | 已安装 |
| `bshubit-workbench/` | B 语言工作台：`.bs` 预览/诊断/大纲/C 视图、测试浏览器、12 个 `bs_*` 工具、`/bs` 命令 | 已安装 |
| `marker-scan/` | 代码标记扫描：TODO/FIXME/HACK/XXX/NOTE/BUG，侧栏标签页 + `scan_markers` 工具 | 已安装 |
| `bin-inspect/` | 二进制检查器：PE/ELF/Mach-O/COFF/归档解析、11 个 `bin_*` 工具、资源和可视化 | 已安装 |
| `artifact-packer/` | 产物打包器：目录 → ZIP / BSFX 自解压可执行文件，`artifact_pack` / `artifact_info`、`/pack`、侧边栏面板 | 已安装 |
| `doc2canvas/` | Doc2Canvas：58 种文档格式 → 统一 IR → 无限画布位图 → PNG/JPEG/GIF/BMP/TIFF/PNM + PDF；字体/画布/边距/字号/行距/间距/配色可配，`doc2canvas_render`/`doc2canvas_pdf`/`doc2canvas_formats`、`/doc2canvas`、侧边栏高级设置 | 已安装 |
| `skills/bshubit-b/` | B 语言技能（语法、bshost/bslsp 命令、测试布局） | 已生效 |
| `models/` | CAD 示例模型（pedestal STEP/STL/PNG） | 资源 |

## 安装

每个目录都是独立的 DSH bundle，可直接用插件页「添加插件」指向该目录，或由智能体调用：

```js
plugin_manager({ action: 'install_bundle', target: '<bshubit-root>\\dsh\\bshubit-mcp' })
plugin_manager({ action: 'install_bundle', target: '<bshubit-root>\\dsh\\bshubit-workbench' })
plugin_manager({ action: 'install_bundle', target: '<bshubit-root>\\dsh\\marker-scan' })
plugin_manager({ action: 'install_bundle', target: '<bshubit-root>\\dsh\\bin-inspect' })
plugin_manager({ action: 'install_bundle', target: '<bshubit-root>\\dsh\\artifact-packer' })
plugin_manager({ action: 'install_bundle', target: '<bshubit-root>\\dsh\\doc2canvas' })
```

安装后 profile 的 `node_modules/@bshubit/` 下会出现指向这些目录的符号链接；修改 bundle 后调用 `plugin_manager({ action: 'set_plugin', target: 'include:<id>', enabled: true })` 重新加载。

所有 bundle 都不保存机器相关的绝对路径：默认从当前 Session 工作区解析项目根和可执行文件（`bin/`），可用 `projectRoot`（或 MCP 的 `BSHUBIT_ROOT`）覆盖；发布到其他 checkout 时不需要改插件源码。

## 技能发现

`dsh/skills/bshubit-b/SKILL.md` 是技能实体。DSH 的 skill-filesystem 默认扫描项目根下的 `.dsh/skills`，因此 `.dsh/skills/bshubit-b` 是指向 `dsh/skills/bshubit-b` 的目录 junction；`.dsh/` 已在 `.gitignore` 中忽略，避免把 junction 当成第二份技能提交。

## 发布前检查

1. 每个包在自身目录执行 `npm test`（`bin-inspect` 与 `artifact-packer` 在仓库运行完整夹具套件，发布包自动改跑合成夹具 smoke + client 套件；其他包使用 `.temp/dsh-*` 中的开发测试）。
2. `pnpm pack` 检查 tarball 包含 `index.js`/`client.js`/`lib/*.js`/`cordis.patch.yml`/`locale`/`docs`/`icon.svg`。
3. 用隔离 `DSH_HOME` 创建干净 profile，`dsh plugin --profile clean add <tgz>` 安装各包，`--dump-config` 确认对应行都在。
4. 用 `dsh-trust-check --dir` 复核能力与 red line；社区插件推荐前先审计。
5. 截图/视觉验收需要可用的浏览器控制；当前 CUA 授权受限时只记录未验证项。

## 不属于这个目录

- bshubit 源码、编译器、测试与文档：留在仓库原位置。
- `.temp/dsh-*`：插件开发与验证的临时脚本、夹具、报告，属于 scratch，不随 bundle 发布。
- `.agent/skills/`：bshubit 自己的 agent 技能，不是 DSH 插件。
- 项目根 `README.md`、`docs/`：bshubit 文档；各 bundle 的 `README.md` 与 `docs/DETAIL*.md` 描述 DSH 插件，完整使用指南见 `docs/GUIDE.md`。
