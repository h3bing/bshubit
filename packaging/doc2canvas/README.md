# packaging/doc2canvas — 把 Doc2Canvas 装进 uvx wheel（魔搭托管部署用）

`bshubit-doc2canvas` 是一个**平台相关**的 Python wheel：里面带的是本仓编译出来的
`docmcp` 引擎二进制（`--no-arena` 交付件）+ 默认字体资源，Python 侧只有一层
stdio 透传的 console script。

```text
bshubit_doc2canvas/
  __init__.py
  cli.py                      # console entry: bshubit-doc2canvas / doc2canvas
  bin/docmcp                  # Linux x86_64 ELF（Windows wheel 为 bin/docmcp.exe）
  resource/LXGWWenKai-Regular.ttf + OFL.txt + icons.json
```

引擎按 `<exe>/../resource` 找资源（`mcp_res_dir` 用 `icons.json` 探测），所以
`bin/` 与 `resource/` 必须同级放在包内；不接受外部字体/磁盘路径，托管（无状态
serverless）下也能完整工作。

## 构建

```bash
# Linux（CI 容器 / Linux 主机）
python3 scripts/build_doc2canvas_wheel.py --platform linux --binary bin/docmcp --out dist

# Windows（本机验证用）
python scripts/build_doc2canvas_wheel.py --platform windows --binary bin/docmcp.exe --out dist
```

脚本只用标准库，不联网、不依赖 hatchling/setuptools；产物 wheel 的 tag 为
`py3-none-manylinux_2_31_x86_64`（Linux）或 `py3-none-win_amd64`（Windows）。

## 本机验证

```bash
python -m venv .temp/venv_doc2canvas
.temp/venv_doc2canvas/Scripts/python -m pip install --force-reinstall dist/bshubit_doc2canvas-0.2.0-py3-none-win_amd64.whl
python tests/tools/mcp_stdio_probe.py --cmd ".temp/venv_doc2canvas/Scripts/bshubit-doc2canvas.exe"
```

`uvx` 拉起时等价于 `uvx bshubit-doc2canvas`（或 `uvx --from dist/*.whl bshubit-doc2canvas`）。

## 托管配置（ModelScope 可托管部署）

```json
{ "mcpServers": { "doc2canvas": { "command": "uvx", "args": ["bshubit-doc2canvas"] } } }
```
