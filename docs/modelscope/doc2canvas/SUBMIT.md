# Doc2Canvas — 魔搭 MCP 广场上架清单（可托管部署）

> 上架日期口径：2027-01-02。魔搭页面规则可能迭代，以创建页当日校验为准。
> 目标：先把 **Doc2Canvas（文档出图画布）** 作为无头服务器试水——走魔搭「可托管部署」，
> 用 `uvx bshubit-doc2canvas` 在无状态 Linux serverless 里跑通。

## 0. 当前检查（已在本机完成）

- `docmcp` 引擎已品牌化为 `doc2canvas` 0.2.0：`serverInfo.name=doc2canvas`、`protocolVersion`
  协商（2024-11-05 / 2025-03-26 / 2025-06-18）、`render` 增加 `preset`（doc/wechat/xhs/dark）、
  `formats` 增补 `image_formats/presets/pdf`；`DOCMCP_LOG=1` 与 `config/mcp.json` 两种日志开关都生效。
- 门禁：`bash tests/run.sh =docmcp` → PASS（29 条判线，含 preset 与协议协商）；
  `python3 tests/tools/mcp_smoke.py docmcp` → PASS。
- wheel 打包器：`scripts/build_doc2canvas_wheel.py`（仅标准库）；Windows 验证 wheel 已构建，
  安装后 `bshubit-doc2canvas` 在任意 cwd 通过 `tests/tools/doc2canvas_wheel_smoke.py`
  （initialize 协商 2025-03-26 → tools/list 5 工具 → formats → render preset=xhs → PNG）。
- Linux wheel 已在本机 Docker Desktop（Debian bullseye）实测：`make docmcp` → ELF，
  `bshubit_doc2canvas-0.2.0-py3-none-manylinux_2_31_x86_64.whl` 构建 + venv 安装 +
  任意 cwd 冒烟全通过；并据此修复了 `bullseye-security` apt 404 的 CI 隐患。
- 名称核对（2027-01-02）：PyPI `bshubit-doc2canvas` 未占用（`doc2canvas` 也未占用，但包名用
  `bshubit-` 前缀避免抢注/冲突）；魔搭检索 `doc2canvas`=0、`bshubit`=0。
- CI：`.github/workflows/ci.yml` 两处 Linux 依赖已补 `tcc`（README 注明缺它构建失败）；
  新增 `.github/workflows/doc2canvas-hosted.yml`（Debian bullseye 容器、glibc 2.31 →
  `py3-none-manylinux_2_31_x86_64` wheel，构建 + 冒烟 + artifact，可按 tag 或手工发布 PyPI）。

## 1. 发布 wheel 到 PyPI（需要你的账号）

1. 把本仓库推送到 GitHub（主仓 `h3bing/bshubit`，`master` 分支），确认 Actions 能跑新工作流。
2. GitHub → Settings → Secrets and variables → Actions 新建 `PYPI_API_TOKEN`
   （PyPI → Account settings → API tokens，Scope 选 Project: `bshubit-doc2canvas`，
   首次发布尚无项目时可先用「整个账户」token，首发后收紧为项目 token）。
3. 打 tag 触发自动发布（或进入 Actions → *Doc2Canvas hosted wheel* → Run workflow → `publish=true`）：

   ```bash
   git tag doc2canvas-v0.2.0 && git push origin doc2canvas-v0.2.0
   ```

   手工发布等价命令（在 Linux 构建机）：

   ```bash
   make docmcp
   python3 scripts/build_doc2canvas_wheel.py --platform linux --binary bin/docmcp --out dist
   python -m twine upload dist/bshubit_doc2canvas-*.whl
   ```

4. 发布后验证（任意机器，含 Windows）：

   ```bash
   python3 tests/tools/doc2canvas_wheel_smoke.py --cmd "uvx bshubit-doc2canvas"
   ```

   若 Linux 构建在 CI 失败：本机可用 Docker Desktop（Linux 容器）复现：先启动 Docker Desktop
   让 daemon 就绪，再运行（已实测通过；国内用阿里云归档源最快，海外可换成
   `archive.debian.org/debian` 与 `archive.debian.org/debian-security`）：

   ```bash
   docker run --rm -v "$PWD":/workspace -w /workspace debian:bullseye bash -lc '
     rm -f /etc/apt/sources.list.d/* &&
     printf "deb http://mirrors.aliyun.com/debian bullseye main\ndeb http://mirrors.aliyun.com/debian-archive/debian-security bullseye-security main\n" > /etc/apt/sources.list &&
     apt-get update &&
     apt-get install -y --no-install-recommends \
       git build-essential libtcc-dev tcc python3 python3-venv python3-pip ca-certificates &&
     rm -f bin/bscc bin/docmcp &&
     make docmcp &&
     python3 scripts/build_doc2canvas_wheel.py --platform linux --binary bin/docmcp --out /workspace/.temp &&
     python3 -m venv /tmp/venv-doc2canvas &&
     /tmp/venv-doc2canvas/bin/pip install --no-deps /workspace/.temp/bshubit_doc2canvas-*.whl &&
     cd /tmp &&
     /tmp/venv-doc2canvas/bin/python /workspace/tests/tools/doc2canvas_wheel_smoke.py \
       --cmd /tmp/venv-doc2canvas/bin/bshubit-doc2canvas
   '
   ```

   常见点：① `bullseye-security` 的 `.deb` 已从 `deb.debian.org` 下架，必须换归档源；
   ② Windows 工作区的 `bin/bscc`、`bin/docmcp` 是 PE，进 Linux 容器前须先 `rm -f` 让 make 重编，
   并在退出后恢复 Windows 产物；③ `tcc`（提供 `<stddef.h>`）与 `libtcc-dev` 两个包都要装。

## 2. 魔搭 MCP 广场创建（自定义创建）

入口：<https://modelscope.cn/mcp/servers/create?template=customize>

| 字段 | 填写内容 |
|---|---|
| 创建方式 | 自定义创建（GitHub 快速创建解析根 README 会撞上 monorepo 的 8 个 `mcpServers`，不推荐） |
| 来源地址 / GitHub | `https://github.com/h3bing/bshubit`（若支持指定 README，填 `docs/modelscope/doc2canvas/README.zh.md` 的完整地址） |
| 英文名称 | `doc2canvas`（创建后不可改；被占则 `bshubit-doc2canvas`） |
| 中文名称 | `文档出图画布 Doc2Canvas` |
| 所有者 | 你的个人/组织 |
| 是否公开 | 公开（当前仅支持公开） |
| 托管类型 | **可托管部署** |
| 图标 | `docs/modelscope/doc2canvas/icon.png`（512×512 PNG） |
| 分类 | 开发者工具 + 文件系统 + 知识管理与记忆（最多 6 个） |
| 环境变量 | 不填（无常驻配置；`DOCMCP_LOG=1` 仅调试用） |
| 服务配置（Stdio） | 见下方 JSON |
| 服务描述（中文） | 把 PDF/Word/PPT/Excel/EPUB/Markdown/HTML/CSV/DXF/Mermaid 等 58 种文档直接渲染到无限画布长图，输出 PNG/JPEG/GIF/BMP/TIFF/PNM 或导出多页 PDF；离线单引擎，无浏览器、无 Office、无 API Key。 |
| 服务描述（英文） | Render 58 document/content formats onto an infinite-canvas long image or knowledge card (PNG/JPEG/GIF/BMP/TIFF/PNM) and export multi-page PDF. Fully offline single engine: no browser, no Office/LibreOffice, no API key. |
| README（中文） | 粘贴 `docs/modelscope/doc2canvas/README.zh.md` 全文 |
| README（英文） | 粘贴 `docs/modelscope/doc2canvas/README.en.md` 全文 |

服务配置（顶层必须是 `mcpServers`，JSON 不要写注释；`command` 必须是 `uvx`，`args` 只放包名）：

```json
{ "mcpServers": { "doc2canvas": { "command": "uvx", "args": ["bshubit-doc2canvas"] } } }
```

提交后平台会自动做托管检测（拉起 `uvx bshubit-doc2canvas` → `initialize` / `tools/list`，
可能还有 `list_tools` 工具测试）。通过后获得远程 MCP 地址与实验场「工具测试」。
若托管检测失败：服务会退化为「仅本地可用」，此时按页面提示看检测日志并修正后重新部署。

## 3. 提交后的验收（试水）

1. 在魔搭「MCP 实验场」选中 Doc2Canvas，依次验证：
   - 工具列表 5 个：`render`、`convert`、`extract`、`formats`、`help`；
   - 示例提示词：「把这段 markdown 渲染成小红书卡片：`# 标题\n- 要点一\n- 要点二`」；
   - 示例提示词：「把这份文档渲染成长图并导出 PDF」（模型传 `content_b64`）。
2. 观察远端 URL 是否可被 Cherry Studio / Cursor 接入（`type: sse` 或 `streamable_http` 由平台给出）。
3. 记录限制：大响应（> 8 MiB base64 或超大尺寸 PNG）是否被网关截断；若截断，把
   README/示例中的建议宽度收紧到 ≤ 1200 并避开 BMP/TIFF/PNM。

## 4. 已知风险 / 待办

- **Linux 构建已在本机 Docker 实测通过**（2027-01-02，Debian bullseye / glibc 2.31）：
  `make docmcp` 产出 ELF，`bshubit_doc2canvas-0.2.0-py3-none-manylinux_2_31_x86_64.whl`
  （11.9 MB，解压 19.0 MiB）构建成功，venv 安装后任意 cwd 冒烟
  `PASS doc2canvas wheel smoke: png=7118 bytes, tools=convert,extract,formats,help,render`。
  实测同时发现并修复了 CI 隐患：`bullseye-security` 的 `.deb` 已从 `deb.debian.org` 下架
  （apt 404），`.github/workflows/doc2canvas-hosted.yml` 已改为归档源。剩余只需在 GitHub
  首次运行工作流确认 PyPI 发布链路。
- **PyPI/PyPI 账号、魔搭登录** 均需你本人凭据；CI 不会自行提交魔搭。
- 同一 GitHub 地址若之后再上第二个 MCP，可能触发「该 Github 地址已对应多个重复公开 MCP」提示；
  届时给每个服务单独仓库或单独 README 路径。
- 文字编码：`content` 仅 UTF-8；`content_b64` 为 base64；单次解码后上限 32 MiB。
- 模型对工具名的猜测：`render` 已在描述中写明 "MAIN TOOL"，prompt `doc_review` 会引导流程。
