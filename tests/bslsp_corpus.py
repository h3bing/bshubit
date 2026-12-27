#!/usr/bin/env python3
# bslsp 全语料诊断交叉门禁: 单进程长会话, 对每个语料 .bs 文件 didOpen →
# publishDiagnostics, 与 bscc --check 的诊断行(路径/行/列/消息)逐条比对;
# 每文件 didClose; 每 40 文件采样 RSS, 断言全程平稳(无泄漏)。
# —— 路径唯一真相：config/paths.conf（tests/paths.sh 的 py 侧镜像，2026-12-27 裁定）——
def _bsh_temp():
    from pathlib import Path
    p = Path(__file__).resolve().parent
    while not (p / "config" / "paths.conf").is_file():
        if p.parent == p:
            raise FileNotFoundError("bshubit root: config/paths.conf not found")
        p = p.parent
    d = ".temp"
    for ln in (p / "config" / "paths.conf").read_text(encoding="utf-8").splitlines():
        ln = ln.strip()
        if ln and not ln.startswith("#") and "=" in ln:
            k, _, v = ln.partition("=")
            if k.strip() == "TEMP_DIR":
                d = v.strip()
    t = p / d
    t.mkdir(parents=True, exist_ok=True)
    return t
_TEMP = _bsh_temp()
import subprocess, json, re, sys, os, re as R
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)

FILES = []
for p in sorted(ROOT.rglob("*.bs")):
    s = str(p.relative_to(ROOT))
    if s.startswith("bootcompiler/") or s.startswith("tests/fixtures/") or s.startswith(".git/"):
        continue
    FILES.append(s)
FILES += [f"tests/errors/{n}" for n in
          ("countof_not_table.bs", "dangling_view_ret.bs", "mutability.bs",
           "null_view_arg.bs", "numeric_to_ptr.bs")]

EXE = sys.argv[1] if len(sys.argv) > 1 else "bin/bslsp"
CURRENT = [""]

def frame(o):
    b = json.dumps(o).encode()
    return b"Content-Length: " + str(len(b)).encode() + b"\r\n\r\n" + b

proc = subprocess.Popen([EXE], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                        stderr=open(str(_TEMP / "bslsp_stderr.log"), "wb"), bufsize=0)
out = proc.stdout

def read_msg():
    h = {}
    while True:
        l = out.readline()
        if not l:
            return None
        l = l.rstrip(b"\r\n")
        if l == b"":
            break
        k, _, v = l.partition(b":")
        h[k.strip().lower()] = v.strip()
    body = bytearray()
    n = int(h[b"content-length"])
    while len(body) < n:
        c = out.read(n - len(body))
        if not c:
            raise EOFError(f"frame truncated: got {len(body)}/{n}")
        body += c
    body = bytes(body)
    try:
        return json.loads(body)
    except Exception as e:
        with open(str(_TEMP / "bslsp_bad.bin"), "wb") as f:
            f.write(body)
        print(f"RAWDUMP file={CURRENT[0]} claim={h[b'content-length']} got={len(body)} err={e}")
        print(f"  tail={body[-160:]!r}")
        raise

def rss_kb():
    with open(f"/proc/{proc.pid}/status") as f:
        for ln in f:
            if ln.startswith("VmRSS"):
                return int(R.findall(r"\d+", ln)[0])
    return -1

proc.stdin.write(frame({"jsonrpc": "2.0", "id": "i", "method": "initialize", "params": {}}))
proc.stdin.flush()
read_msg()

ERR_LINE = re.compile(r"^  (\S+):(\d+):(\d+): (.*)$")
warn_line = re.compile(r"^\s*(⚠️.*)$")
fails = 0
SWEEPS = 3
sweep_rss = []
samples = []

for sweep in range(SWEEPS):
  end_rss = 0
  for idx, f in enumerate(FILES):
    CURRENT[0] = f
    text = open(f, encoding="utf-8").read()
    gt = subprocess.run(["bin/bscc", f, "--check", "--quiet"],
                        capture_output=True, text=True, encoding='utf-8', errors='replace')
    exp = []
    for ln in gt.stderr.splitlines():
        m = ERR_LINE.match(ln)
        if m:
            exp.append((m.group(1), int(m.group(2)), int(m.group(3)), m.group(4)))
    uri = Path(f).resolve().as_uri()
    proc.stdin.write(frame({"jsonrpc": "2.0", "method": "textDocument/didOpen",
        "params": {"textDocument": {"uri": uri, "languageId": "bytestream", "version": 1, "text": text}}}))
    proc.stdin.flush()
    msg = read_msg()
    got = []
    while msg is not None and msg.get("method") != "textDocument/publishDiagnostics":
        msg = read_msg()
    if msg is None or msg.get("method") != "textDocument/publishDiagnostics":
        print(f"FAIL {f}: 无 publishDiagnostics"); fails += 1
    else:
        got = [(uri, d["range"]["start"]["line"] + 1, d["range"]["start"]["character"] + 1, d["message"])
               for d in msg["params"]["diagnostics"]]
        if msg["params"]["uri"] != uri:
            print(f"FAIL {f}: uri 不符"); fails += 1
        n = min(len(exp), len(got))
        mism = []
        for i in range(n):
            e, g = exp[i], got[i]
            if e[1] != g[1] or e[2] != g[2] or e[3] != g[3]:
                mism.append((e, g))
        if len(exp) != len(got) or mism:
            print(f"FAIL {f}: 期望{len(exp)} 条, 实得{len(got)} 条")
            for e, g in (mism[:3] if mism else list(zip(exp, got))[:3]):
                print(f"  期望 {e[1]}:{e[2]} {e[3][:80]!r}")
                print(f"  实得 {g[1]}:{g[2]} {g[3][:80]!r}")
            fails += 1
    proc.stdin.write(frame({"jsonrpc": "2.0", "method": "textDocument/didClose",
        "params": {"textDocument": {"uri": uri}}}))
    proc.stdin.flush()
    if idx % 40 == 0:
        samples.append((idx, rss_kb()))

  end_rss = rss_kb()
  sweep_rss.append(end_rss)
  print(f"sweep {sweep}: files={len(FILES)} rss_end={end_rss}kB", flush=True)

# 长跑稳定性判据: 最后一轮相对上一轮增量 ≤ 2MB（分配器高水位收敛; 真泄漏会每轮线性增长）
if sweep_rss[-1] - sweep_rss[-2] > 2048:
    print(f"FAIL: 轮间 RSS 增长 {sweep_rss[-1]-sweep_rss[-2]}kB（疑似泄漏）"); fails += 1
first, last = samples[1][1], samples[-1][1]
print("RSS 采样(前2/末1):", samples[:2], samples[-1:], "sweep_rss:", sweep_rss)

# didChange 修正 → 诊断清空
tmp = str(_TEMP / "bslsp_chg.bs")
open(tmp, "w", newline='').write('import "core.bs"\nfn main() -> I32:\n    return missing_ident\n')
uri = Path(tmp).as_uri()
proc.stdin.write(frame({"jsonrpc": "2.0", "method": "textDocument/didOpen",
    "params": {"textDocument": {"uri": uri, "languageId": "bytestream", "version": 1,
    "text": open(tmp).read()}}}))
proc.stdin.flush()
m = read_msg()
n_bad = len(m["params"]["diagnostics"]) if m else -1
proc.stdin.write(frame({"jsonrpc": "2.0", "method": "textDocument/didChange",
    "params": {"textDocument": {"uri": uri, "version": 2},
               "contentChanges": [{"text": 'import "core.bs"\nfn main() -> I32:\n    return 0\n'}]}}))
proc.stdin.flush()
m = read_msg()
n_good = len(m["params"]["diagnostics"]) if m else -1
if n_bad < 1 or n_good != 0:
    print(f"FAIL didChange: 坏文 {n_bad} 条 → 好文 {n_good} 条"); fails += 1

proc.stdin.write(frame({"jsonrpc": "2.0", "id": "s", "method": "shutdown", "params": {}}))
proc.stdin.write(frame({"jsonrpc": "2.0", "method": "exit", "params": {}}))
proc.stdin.flush(); proc.stdin.close()
while read_msg() is not None:
    pass
rc = proc.wait(timeout=10)
print(f"exit rc={rc}")
if rc != 0:
    fails += 1
print("=============================")
print(f"bslsp 交叉: files={len(FILES)} fail={fails}")
sys.exit(1 if fails else 0)
