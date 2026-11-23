#!/bin/bash
# bshost 自举定点门禁（换主力的核心证明）:
#   [1] bshost(由 bscc 构建) 自编译 bs_host.bs → bshost2, bs_lsp.bs → bslsp2
#   [2] bshost2 产出 C ≡ bscc 产出 C（字节级, 编译器等价）
#   [3] bshost2 编译 bs_host.bs → bshost3; bshost3 编译 → bshost4; bshost3 ≡ bshost4（定点）
#   [4] bshost2/bslsp2 冒烟: check/emit-c/jit 各一
# 全部经内部 libtcc, 无外部预编译。
cd "$(dirname "$0")/.." || exit 1
# ★WSL→Windows 互操作（2026-11-08 定，§291）：产物落**仓库内相对路径**，
#   `$W` 本用 `/tmp/...` —— PE 写到宿主机 `E:\tmp\` 而 bash 读 WSL `/tmp`，
#   两侧各有一个空壳 ⇒ 本门禁 6 项全挂（FileNotFoundError / 编译产物缺失）。
#   `--root` 也要走 `wslpath -w`：PE 拿到 `/mnt/e/...` 判否 runtime.bs ⇒ E1005。
W=$(# ★2026-11-23（bug.md §412）：临时目录建在**仓库树内**是刻意的 ——
# bash 侧与 PE 侧必须看到同一个目录（`-o /tmp/...` 会落到 E:\tmp）。
# 但 `timeout` 杀进程时 EXIT trap 未必跑得成 ⇒ 被杀的那一遍会留下残壳，
# 而 `find . -name '*.bs'` 会把它当语料扫（实测 bshost_cross 语料里出现
# `tests/.gates_tmp.JdWB46/bsema.bs`）。⇒ 启动时先清旧残壳。
rm -rf tests/.gates_tmp.* 2>/dev/null || true
mktemp -d tests/.gates_tmp.XXXXXX); trap 'rm -rf "$W"' EXIT
R="$(pwd)"
if command -v wslpath >/dev/null 2>&1; then R="$(wslpath -w "$(pwd)")"; fi
ok=0; bad=0
chk() { # name cond...
  local name="$1"; shift
  if "$@" >/dev/null 2>&1; then echo "OK   $name"; ok=$((ok+1)); else echo "FAIL $name"; bad=$((bad+1)); fi
}

echo "[1] bshost 自举 → bshost2 / bslsp2"
# ★Windows 的 CreateProcess 对**无扩展名**文件会补 `.exe` 再查找：同一条
#   `bslsp2`  bash 自己能直接跑（MSYS 加载器看 PE 头），但 python 的
#   subprocess.CreateProcess 会去找 `bslsp2.exe` 而 FileNotFoundError。
#   产物名跟平台走：Windows 下加 `.exe` 后缀，两侧同一份脚本。
BSLSP_OUT="$W/bslsp2"
case "$(uname -s 2>/dev/null)" in MINGW*|MSYS*|CYGWIN*) BSLSP_OUT="$W/bslsp2.exe";; esac
bin/bshost --root "$R" L6-app/compiler/bs_host.bs -o "$W/bshost2" 2>"$W/e1"; r1=$?
bin/bshost --root "$R" L6-app/compiler/bs_lsp.bs -o "$BSLSP_OUT" 2>"$W/e2"; r2=$?
[ "$r1" -eq 0 ] && [ "$r2" -eq 0 ] && echo "OK   自举编译" || { echo "FAIL 自举编译 ($r1/$r2)"; cat "$W/e1" "$W/e2"; bad=$((bad+1)); }

echo "[2] bshost2 产出 C ≡ bscc 产出 C"
bin/bscc L6-app/compiler/bs_host.bs --emit-c "$W/c.bscc" >/dev/null 2>&1
"$W/bshost2" --root "$R" --emit-c -o "$W/c.bsh2" L6-app/compiler/bs_host.bs >/dev/null 2>&1
chk "字节等价" cmp -s "$W/c.bscc" "$W/c.bsh2"

echo "[3] 定点: bshost3 ≡ bshost4"
"$W/bshost2" --root "$R" L6-app/compiler/bs_host.bs -o "$W/bshost3" >/dev/null 2>&1
"$W/bshost3" --root "$R" L6-app/compiler/bs_host.bs -o "$W/bshost4" >/dev/null 2>&1
chk "定点字节一致" cmp -s "$W/bshost3" "$W/bshost4"

echo "[4] bshost2/bslsp2 冒烟"
chk "bshost2 check"  "$W/bshost2" --root "$R" --check L5-pipe/compile_pipe.bs
# --jit 以目标程序退出码退出: return 3 → 进程码必须是 3
"$W/bshost2" --root "$R" --jit --string "fn main() -> I32:
    return 3" >/dev/null 2>&1
if [ "$?" -eq 3 ]; then echo "OK   bshost2 jit(rc=3)"; ok=$((ok+1)); else echo "FAIL bshost2 jit(期望 rc=3)"; bad=$((bad+1)); fi
( python3 - "$BSLSP_OUT" "$R" <<'PY'
import subprocess, json, sys
ex, root = sys.argv[1], sys.argv[2]
def frame(o):
    b = json.dumps(o).encode(); return b"Content-Length: "+str(len(b)).encode()+b"\r\n\r\n"+b
p = subprocess.Popen([ex, "--root", root], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)
def rd():
    h = {}
    while True:
        l = p.stdout.readline().rstrip(b"\r\n")
        if l == b"": break
        k,_,v = l.partition(b":"); h[k.strip().lower()] = v.strip()
    return json.loads(p.stdout.read(int(h[b"content-length"])))
p.stdin.write(frame({"jsonrpc":"2.0","id":"1","method":"initialize","params":{}})); p.stdin.flush()
assert rd().get("id") == "1"
p.stdin.write(frame({"jsonrpc":"2.0","method":"textDocument/didOpen","params":{"textDocument":{"uri":"file:///tmp/fp1.bs","languageId":"bytestream","version":1,"text":"import \"core.bs\"\nfn main() -> I32:\n    return undefined_x\n"}}})); p.stdin.flush()
d = rd()
assert d["method"] == "textDocument/publishDiagnostics" and len(d["params"]["diagnostics"]) == 1, d
p.stdin.write(frame({"jsonrpc":"2.0","id":"2","method":"shutdown","params":{}})); p.stdin.flush()
assert rd().get("result") is None
p.stdin.write(frame({"jsonrpc":"2.0","method":"exit","params":{}})); p.stdin.flush(); p.stdin.close()
assert p.wait(timeout=10) == 0
print("bslsp2 冒烟 OK")
PY
) && { echo "OK   bslsp2 冒烟"; ok=$((ok+1)); } || { echo "FAIL bslsp2 冒烟"; bad=$((bad+1)); }

echo "============================="
echo "bshost 定点: ok=$ok fail=$bad"
if [ "$bad" -eq 0 ]; then echo "RESULT: PASS"; else echo "RESULT: FAIL"; fi
[ "$bad" -eq 0 ]
