#!/usr/bin/env bash
# ================================================================
# @title: sfx 门禁 — 自解压可执行文件端到端
# @description:
#   用 bshost 编一个内层程序（读同目录 data.txt、转发 argv、可按参数返回 7），
#   用 bin/sfxpack 把它连同资源打进一个「原生 stub + ZIP + 128B trailer」的单文件，
#   再运行该产物：必须解包到临时目录、chdir 后 exec 内层程序，stdout/参数/退出码
#   都要对上，且资源文件确实落盘。另跑裸 stub 验「magic 不符」失败路径。
#   机制与格式见 docs/sfx.md；实现见 L6-app/sfx/sfx_stub.bs / sfx_pack.bs。
# @related: docs/sfx.md, L6-app/sfx/sfx_stub.bs, L6-app/sfx/sfx_pack.bs, L4-domain/binary/hub_sfx.bs
# @ai_keywords: sfx, 自解压, 门禁, zip, trailer, exec, 端到端
# @usage: bash tests/sfx_gate.sh
# @complexity: small
# ================================================================
source "$(dirname "$0")/paths.sh"
set -u
cd "$(dirname "$0")/.." || exit 1

BSH=${SFX_BSH:-bin/bshost}
EXE=""
case "$(uname -s 2>/dev/null || echo)" in
    MINGW*|MSYS*|CYGWIN*) EXE=".exe" ;;
esac

fail=0
u() { # u <tag> <0|1>
    if [ "$2" = "1" ]; then echo "sfx.$1 ok=1"; else echo "sfx.$1 ok=0"; fail=$((fail+1)); fi
}

# 交付件缺失就现编：门禁不该依赖人先 `make sfx`。
[ -x bin/sfxstub ] || "$BSH" L6-app/sfx/sfx_stub.bs -o bin/sfxstub >/dev/null 2>&1
[ -x bin/sfxpack ] || "$BSH" L6-app/sfx/sfx_pack.bs -o bin/sfxpack >/dev/null 2>&1
if [ ! -x bin/sfxstub ]; then echo "!! 无法构建 bin/sfxstub"; echo "RESULT: FAIL"; exit 1; fi
if [ ! -x bin/sfxpack ]; then echo "!! 无法构建 bin/sfxpack"; echo "RESULT: FAIL"; exit 1; fi

W=$(mktemp -d "$BSH_TEMP/bsfx.XXXXXX"); trap 'rm -rf "$W"' EXIT
mkdir -p "$W/payload" "$W/tmp"

cat > "$W/hello.bs" <<'EOF'
import "core.bs"

fn main() -> I32:
    let d: Ptr = hub_readfile("data.txt" as Ptr)
    hub_println(hub_format("SFXHELLO %s" as Ptr, d) as Ptr)
    let n: I32 = hub_argc()
    hub_println(hub_format("ARGC %d" as Ptr, n) as Ptr)
    let i: I32 = 1
    loop:
        when i >= n:
            break
        hub_println(hub_argv(i))
        when hub_str_eq(hub_argv(i), "seven" as Ptr) == true:
            return 7
        i = i + 1
    return 0
EOF

"$BSH" "$W/hello.bs" -o "$W/payload/hello$EXE" >/dev/null 2>&1
if [ -x "$W/payload/hello$EXE" ]; then u build 1; else u build 0; fi
printf 'bundle-data\n' > "$W/payload/data.txt"

bin/sfxpack bin/sfxstub "$W/payload" "$W/app$EXE" "hello$EXE" "gate demo" >"$W/pack.txt" 2>&1
if [ -s "$W/app$EXE" ]; then u pack 1; else u pack 0; fi
if [ "$(wc -c < "$W/app$EXE")" -gt "$(wc -c < bin/sfxstub)" ]; then u size 1; else u size 0; fi

"$W/app$EXE" --bsfx-info >"$W/info.txt" 2>&1
if grep -q 'entry=hello' "$W/info.txt" && grep -q 'desc=gate demo' "$W/info.txt"; then u info 1; else u info 0; fi

TMPDIR="$W/tmp" TEMP="$W/tmp" TMP="$W/tmp" "$W/app$EXE" alpha beta >"$W/run.out" 2>"$W/run.err"
rc=$?
if [ "$rc" -eq 0 ]; then u run_rc 1; else u run_rc 0; fi
if grep -q 'SFXHELLO bundle-data' "$W/run.out"; then u out_hello 1; else u out_hello 0; fi
if grep -q 'ARGC 3' "$W/run.out"; then u out_argc 1; else u out_argc 0; fi
if grep -q '^alpha$' "$W/run.out" && grep -q '^beta$' "$W/run.out"; then u out_argv 1; else u out_argv 0; fi
if [ -n "$(find "$W/tmp" -name data.txt 2>/dev/null)" ]; then u extracted 1; else u extracted 0; fi

TMPDIR="$W/tmp" TEMP="$W/tmp" TMP="$W/tmp" "$W/app$EXE" seven >/dev/null 2>&1
rc7=$?
if [ "$rc7" -eq 7 ]; then u exit_code 1; else u exit_code 0; fi

bin/sfxstub >/dev/null 2>"$W/stub.err"
rs=$?
if [ "$rs" -eq 1 ]; then u stub_reject 1; else u stub_reject 0; fi

# ---- 负例 1：伪造尾部（magic/version 合法，但 desc(64B)/entry(28B) 全无 NUL）----
# --bsfx-info 必须按字段上限截断而不是把裸指针当 C 串读越界（崩溃/退出码非 0 都算红）。
PY=""
command -v python3 >/dev/null 2>&1 && PY=python3
if [ -z "$PY" ] && command -v python >/dev/null 2>&1; then PY=python; fi
if [ -n "$PY" ]; then
    "$PY" - "$W/forged$EXE" <<'PYEOF'
import struct, sys
tr = bytearray(128)
tr[0:8] = b"BSSFX002"
struct.pack_into("<HH", tr, 8, 2, 1)
struct.pack_into("<Q", tr, 16, 0)
struct.pack_into("<I", tr, 24, 0)
tr[32:96] = b"A" * 64
tr[100:128] = b"B" * 28
open(sys.argv[1], "wb").write(open("bin/sfxstub", "rb").read() + b"FAKE\n" + bytes(tr))
PYEOF
    "$W/forged$EXE" --bsfx-info >"$W/forged_info.txt" 2>&1
    frc=$?
    if [ "$frc" -eq 0 ] && grep -q 'desc=AAAA' "$W/forged_info.txt" && grep -q 'entry=BBBB' "$W/forged_info.txt"; then
        u forged_info 1
    else
        u forged_info 0
    fi
else
    echo "sfx.forged_info SKIP (no python)"
    fail=$((fail + 1))
fi

# ---- 负例 2：合法 ZIP + 合法尾部，但 ZIP 条目名是 ../zipslip_evil.txt ----
# 解包必须拒绝（rc=4）。落盘负例只检查 $W/tmp_slip 子树（含实际解包根
# $W/tmp_slip/keep）内没有恶意文件名；不覆盖仓内其他位置、仓外位置或该子树父层。
if [ -n "$PY" ]; then
    "$PY" - "$W/slip$EXE" <<'PYEOF'
import io, struct, sys, zipfile, zlib
buf = io.BytesIO()
zf = zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED)
zf.writestr("../zipslip_evil.txt", "evil\n")
zf.close()
payload = buf.getvalue()
tr = bytearray(128)
tr[0:8] = b"BSSFX002"
struct.pack_into("<HH", tr, 8, 2, 1)
struct.pack_into("<Q", tr, 16, len(payload))
struct.pack_into("<I", tr, 24, zlib.crc32(payload) & 0xffffffff)
ent = b"hello.exe"
tr[96:100] = struct.pack("<I", len(ent))
tr[100:100 + len(ent)] = ent
with open(sys.argv[1], "wb") as f:
    f.write(open("bin/sfxstub", "rb").read())
    f.write(payload)
    f.write(bytes(tr))
PYEOF
    mkdir -p "$W/tmp_slip/keep"
    TMPDIR="$W/tmp_slip/keep" TEMP="$W/tmp_slip/keep" TMP="$W/tmp_slip/keep" "$W/slip$EXE" >"$W/slip.out" 2>"$W/slip.err"
    src=$?
    if [ "$src" -eq 4 ]; then u slip_reject 1; else u slip_reject 0; fi
    if [ -z "$(find "$W/tmp_slip" -name zipslip_evil.txt 2>/dev/null)" ]; then u slip_no_landing 1; else u slip_no_landing 0; fi
else
    echo "sfx.slip SKIP (no python)"
    fail=$((fail + 1))
fi

echo "SUMMARY fail=$fail"
if [ "$fail" -eq 0 ]; then
    echo "RESULT: PASS"
    exit 0
fi
echo "RESULT: FAIL"
exit 1
