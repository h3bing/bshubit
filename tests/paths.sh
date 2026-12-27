#!/bin/bash
# tests/paths.sh —— 跨平台路径库（唯一真相：config/paths.conf）
#
# 规则（2026-12-27 用户裁定，与 config/paths.conf 头部一致）：
#   1. 不使用环境变量传递路径（禁 TEMP/TMP/TMPDIR 垫片）；
#      ★例外（同日补充裁定）：原生 PE 子进程（bscc/bshost/MinGW gcc）在
#      Windows 上只能经环境变量拿临时目录（GetTempPath 只读 TEMP/TMP/TMPDIR，
#      bscc_runtime.h 又把 BS 程序的 /tmp 写映射到 %TEMP%）⇒ 入口脚本
#      （run.sh / all_gates.sh 等）仍需 export 这三个变量，但**值**一律取自
#      本库的 $BSH_TEMP / $BSH_TEMP_WIN（即 config/paths.conf），不写死、
#      不取环境原值。这不叫垫片 —— 垫片是偷换命令/看环境原值。
#   2. 不硬编码任何绝对路径（禁 /tmp、/e/bshubit、C:\Users）；
#   3. 路径真相在 config/paths.conf，值一律 Windows 表示（相对项目根）；
#   4. 一切临时产物只落项目内 .temp/；
#   5. POSIX 侧统一经本库转换；传给原生 PE 的参数一律用 *_WIN 形式。
#
# 用法（测试脚本头部）：
#   source "$(dirname "$0")/paths.sh"
#
# 产出变量（source 后直接可用，不 export、不污染环境）：
#   BSH_ROOT       项目根（POSIX 形式；Git Bash 下如 /e/bshubit，Linux 下如 /home/u/bshubit）
#   BSH_ROOT_WIN   项目根（Windows 形式，如 E:\bshubit；Linux 原生下与 BSH_ROOT 相同）
#   BSH_TEMP       临时目录（POSIX 形式，已确保存在）
#   BSH_TEMP_WIN   临时目录（Windows 形式；Linux 原生下同 BSH_TEMP）
#
# 函数：
#   bsh_pw <posix>   POSIX → Windows（MSYS 下 cygpath -w；Linux 原生下原样返回）
#   bsh_pp <win>     Windows → POSIX（MSYS 下 cygpath -u；Linux 原生下原样返回）
#   bsh_mktemp <t>   在 BSH_TEMP 下建临时文件（模板如 name.XXXXXX，不含路径）
#   bsh_mktemp_d <t> 在 BSH_TEMP 下建临时目录
#
# 附：python3 兼容 —— 本机 PATH 可能只有 python.exe（无 python3.exe），
#     此处以 shell 函数转发（非环境变量、非 PATH 注入），使 source 过本库的
#     脚本里 `python3 ...` 直接可用。

# ---- 项目根定位：从本库位置向上找 config/paths.conf（不依赖 cwd、不硬编码）----
_bsh_lib_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
_bsh_root="$_bsh_lib_dir"
while [ ! -f "$_bsh_root/config/paths.conf" ] && [ "$_bsh_root" != "/" ]; do
  _bsh_root="$(dirname "$_bsh_root")"
done
if [ ! -f "$_bsh_root/config/paths.conf" ]; then
  echo "!! paths.sh: 找不到 config/paths.conf（从 $_bsh_lib_dir 向上）" >&2
  return 1 2>/dev/null || exit 1
fi

# ---- 读配置（唯一解析器；key=value，忽略注释与空行）----
_bsh_conf="$_bsh_root/config/paths.conf"
_bsh_conf_get() {
  grep -E "^[[:space:]]*$1[[:space:]]*=" "$_bsh_conf" 2>/dev/null \
    | head -1 | cut -d= -f2- | tr -d ' \r'
}
_bsh_temp_dir="$(_bsh_conf_get TEMP_DIR)"
[ -z "$_bsh_temp_dir" ] && _bsh_temp_dir=".temp"

BSH_ROOT="$_bsh_root"
BSH_TEMP="$_bsh_root/$_bsh_temp_dir"
mkdir -p "$BSH_TEMP" 2>/dev/null

# ---- POSIX ↔ Windows 转换（MSYS 下用 cygpath；Linux 原生下原样）----
if command -v cygpath >/dev/null 2>&1; then
  bsh_pw() { cygpath -w "$1"; }
  bsh_pp() { cygpath -u "$1"; }
  BSH_ROOT_WIN="$(cygpath -w "$BSH_ROOT")"
  BSH_TEMP_WIN="$(cygpath -w "$BSH_TEMP")"
else
  bsh_pw() { printf '%s' "$1"; }
  bsh_pp() { printf '%s' "$1"; }
  BSH_ROOT_WIN="$BSH_ROOT"
  BSH_TEMP_WIN="$BSH_TEMP"
fi

# ---- 临时文件助手（模板不含路径，统一落 BSH_TEMP）----
bsh_mktemp()   { mktemp "$BSH_TEMP/$1"; }
bsh_mktemp_d() { mktemp -d "$BSH_TEMP/$1"; }

# ---- python3 兼容（本机可能只有 python.exe；shell 函数转发，非环境操作）----
if ! command -v python3 >/dev/null 2>&1 && command -v python >/dev/null 2>&1; then
  python3() { command python "$@"; }
fi

# 清理内部变量（不污染调用者命名空间）
unset -f _bsh_conf_get
unset _bsh_lib_dir _bsh_root _bsh_conf _bsh_temp_dir
