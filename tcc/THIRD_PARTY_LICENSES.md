# 第三方组件许可证与义务

本目录（`tcc/`）及其被主项目引用的方式涉及三个第三方组件。
主项目自身为 MIT（见仓库根 `LICENSE`）；**以下组件不受 MIT 覆盖**。

---

## 1. TCC（Tiny C Compiler）— LGPL-2.1 ⚠️ 需履行义务

| 项 | 内容 |
|---|---|
| 版本 | 0.9.27 |
| 许可证 | **GNU Lesser General Public License v2.1**（LGPL-2.1） |
| 本仓包含的形态 | `tcc.exe`、`i386-win32-tcc.exe`、`libtcc.dll`、`libtcc/libtcc.a`（**导入库**，非静态库）、`libtcc/libtcc.def`、`include/`（编译期头）、`lib/`（`libtcc1-32.a`/`libtcc1-64.a`/`*.def`）、`doc/` |
| 上游 | <https://repo.or.cz/tinycc.git> · <https://savannah.nongnu.org/projects/tinycc> |
| 许可证全文 | <https://www.gnu.org/licenses/old-licenses/lgpl-2.1.txt> |

### 主项目如何使用它

1. **Linux**：动态链接系统 `libtcc`（`-ltcc`），主程序与 TCC 库在运行时分离。
2. **Windows**：链接 `tcc/libtcc/libtcc.a`。★该文件**是导入库**（反汇编为
   `jmp *__imp_tcc_new` 跳板），真正的实现在 `libtcc.dll` 里 —— 即
   **同样是动态链接**，不是静态链接。
3. `tcc/tcc.exe` 与 `i386-win32-tcc.exe` 仅作为外部编译器被调用（独立进程）。

### LGPL-2.1 要求的两项义务与当前状态

| 义务 | 状态 |
|---|---|
| ① 随分发提供许可证副本（`COPYING`） | ❌ **未完成** —— 本目录缺 `COPYING`。需要从上面的「许可证全文」URL 取回 LGPL-2.1 全文并保存为 `tcc/COPYING` |
| ② 提供源码获取途径 | ⚠️ **部分完成** —— 本文已给出上游地址，但仓库内**不含 TCC 源码**。建议在发布页同时提供「对应版本的 TCC 源码包」或明确的获取说明 |
| ③ 允许用户替换/重新链接该库 | ✅ 满足 —— 既然实为**动态链接**，用户可自行替换 `libtcc.dll` / 系统 `libtcc.so` |

> **发布前必须完成 ①**，否则「分发即违规」。
> 若将来改用 `tcc/libtcc/libtcc_static.a`（`Makefile` 支持该切换到真静态链接），
> 则额外触发 LGPL §6 的「提供可重新链接的目标文件」义务，成本显著上升 ——
> 届时应重新评估，或改为「不随仓分发 TCC，由用户自备」。

---

## 2. zlib — zlib License ✅

| 项 | 内容 |
|---|---|
| 版本 | 1.2.13 |
| 文件 | `tcc/include/zlib.h`、`tcc/include/zconf.h` |
| 许可证 | zlib License（**全文完整保留在 `zlib.h` 第 4–24 行**） |
| 来源说明 | 这两个头文件是为了让内嵌 libtcc 能找到 `#include <zlib.h>` 而补入的（见 `zconf.h` 中 configure 写死的 `#if 1 → Z_HAVE_UNISTD_H`）。zlib 许可证宽松、与本项目 MIT 兼容 |

---

## 3. LXGW WenKai 字体 — SIL OFL 1.1 ✅

| 项 | 内容 |
|---|---|
| 文件 | `resource/LXGWWenKai-Regular.ttf`（17.47 MB） |
| 许可证 | SIL Open Font License 1.1 |
| 许可证副本 | ✅ `resource/OFL.txt`（随件分发，满足 OFL 的随附要求） |

---

## 4. 其它

- 本仓**不含** stb 系列、FreeType 或其它单头库。GUI 的字体解析与光栅化
  （`L4-domain/font/`）是自研实现，见 `L6-app/gui/README.md` 的「不引入
  FreeType/stb」裁决。
- `tcc/include/tcc/tcc_libm.h` 采用 MIT（文本在文件内）。
