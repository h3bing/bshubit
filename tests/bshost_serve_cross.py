#!/usr/bin/env python3
"""bshost --serve 协议交叉 + 长跑稳定性门禁。

盯住 CLI 门禁覆盖不到的两类缺陷：
  1) 帧协议/JSON 合法性：每条应答必须可解析（含诊断非空的应答——历史上
     diagnostics 元素未加引号，直接产出非法 JSON, 只有 --serve 路径会踩到）；
  2) 诊断内容对 bscc 逐条一致（--check 走同一语义核, 但经 JSON 通道再编码一次）；
  3) jit 在长驻进程内多次执行：常量折叠、退出码、字符串源都要稳；
  4) 逐轮 RSS 收敛（首轮为 glibc 高水位, 判据取末两轮差）。

用法: python3 tests/bshost_serve_cross.py [bin/bshost] [rounds]
"""
import json
import os
import re
import subprocess
import sys

BIN = sys.argv[1] if len(sys.argv) > 1 else "bin/bshost"
ROUNDS = int(sys.argv[2]) if len(sys.argv) > 2 else 4
ROOT = os.getcwd()

GOOD = ["core.bs", "L1-base/hub_ptr.bs", "L4-domain/compiler/semacore.bs",
        "L4-domain/compiler/codegencore.bs", "L5-pipe/compile_pipe.bs",
        "L5-pipe/lsp_pipe.bs", "L6-app/compiler/bs_host.bs",
        "L6-app/compiler/bs_lsp.bs", "tests/cases/arith.bs"]
BAD = ["tests/errors/null_view_arg.bs", "tests/errors/mutability.bs",
       "tests/errors/numeric_to_ptr.bs"]
# 字符串源：一条错误（E1017 非零整数转 Ptr）+ 一条 jit（折叠常量 = 7, 退出码 3）
# 注意 Ptr as I32 是合法转换, 不能当负例用
STR_BAD = ('import "core.bs"\nfn main() -> I32:\n'
           '    let p: Ptr = 7 as Ptr\n    return 0\n')
STR_JIT = 'import "core.bs"\nfn main() -> I32:\n    return 1 + 2 * 3\n'


def frame(obj):
    b = json.dumps(obj).encode()
    return b"Content-Length: " + str(len(b)).encode() + b"\r\n\r\n" + b


class BadFrame(Exception):
    pass


def read_msg(f):
    clen = None
    while True:
        line = f.readline()
        if not line:
            return None
        line = line.strip()
        if not line:
            break
        if line.lower().startswith(b"content-length:"):
            clen = int(line.split(b":")[1])
    if not clen:
        raise BadFrame(f"无 Content-Length: {line!r}")
    body = b""
    while len(body) < clen:
        chunk = f.read(clen - len(body))
        if not chunk:
            raise BadFrame(f"帧截断: got {len(body)}/{clen}")
        body += chunk
    try:
        return json.loads(body.decode("utf-8"))
    except Exception as e:
        # 帧长自洽, 流不脱序 → 记失败后可继续
        raise BadFrame(f"应答非合法 JSON: {body[:120]!r}") from e


def rss(pid):
    for ln in open(f"/proc/{pid}/status", encoding="utf-8"):
        if ln.startswith("VmRSS"):
            return int(ln.split()[1])
    return 0


def bscc_diags(path):
    """bscc --check --quiet 基准: 取缩进的诊断行（去两空格前缀）"""
    r = subprocess.run(["bin/bscc", path, "--check", "--quiet"],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    return [ln[2:] for ln in r.stderr.splitlines() if ln.startswith("  ")]


def bscc_text_diags(text):
    tmp = os.path.join(ROOT, ".serve_cross_tmp.bs")
    with open(tmp, "w", encoding="utf-8", newline='') as fh:
        fh.write(text)
    try:
        return bscc_diags(tmp)
    finally:
        os.unlink(tmp)


def loc(d):
    """诊断去路径前缀 → '行:列: 消息'（字符串源标注 <string>, 与临时文件路径不同源）"""
    return d.split(":", 1)[1] if ":" in d else d


fails = 0
notes = []
proc = subprocess.Popen([BIN, "--serve"], stdin=subprocess.PIPE,
                        stdout=subprocess.PIPE, bufsize=0)
f = proc.stdout
per_round = []


def ask(obj, label):
    """发一请求并取应答; 帧非法/截断记一次失败并返回 None"""
    global fails
    proc.stdin.write(frame(obj))
    proc.stdin.flush()
    try:
        return read_msg(f)
    except BadFrame as e:
        print(f"FAIL {label}: {e}")
        fails += 1
        return None


try:
    for r in range(ROUNDS):
        for src in GOOD + BAD:
            m = ask({"cmd": "check", "src": src}, f"check {src}")
            if m is None:
                continue
            for k in ("rc", "jitrc", "ok", "diagnostics"):
                if k not in m:
                    print(f"FAIL {src}: 应答缺键 {k}: {m}"); fails += 1
            exp = bscc_diags(src) if os.path.isfile(src) else []
            if m["diagnostics"] != exp:
                print(f"FAIL {src}: 诊断不一致 期望{len(exp)} 实得{len(m['diagnostics'])}")
                for a, b in list(zip(exp, m["diagnostics"]))[:2]:
                    print(f"  期望 {a[:90]!r}\n  实得 {b[:90]!r}")
                fails += 1
            want_ok = len(exp) == 0
            if bool(m["ok"]) != want_ok:
                print(f"FAIL {src}: ok={m['ok']} 与诊断条数不符({len(exp)})"); fails += 1
            if not want_ok and m["rc"] == 0:
                print(f"FAIL {src}: 有诊断但 rc=0"); fails += 1
            if r == 0 and len(exp):
                notes.append(f"{os.path.basename(src)}: {len(exp)} 条")
        # 字符串源检查（负例走 JSON 通道; 源标签必须是 <string>）
        m = ask({"cmd": "check", "src": "<string>", "text": STR_BAD}, "check <string>")
        exp = bscc_text_diags(STR_BAD)
        if m is None:
            pass
        elif m["ok"] or len(m["diagnostics"]) != len(exp) or len(exp) == 0:
            print(f"FAIL 字符串负例: {m} vs 期望 {exp}"); fails += 1
        else:
            if [loc(d) for d in m["diagnostics"]] != [loc(d) for d in exp]:
                print(f"FAIL 字符串负例内容: {m['diagnostics']} vs {exp}"); fails += 1
            if not m["diagnostics"][0].startswith("<string>:"):
                print(f"FAIL 字符串源未标注 <string>: {m['diagnostics'][0][:40]}"); fails += 1
        # jit: 折叠常量 + 退出码透传
        m = ask({"cmd": "jit", "src": "<string>", "text": STR_JIT}, "jit <string>")
        if m is None or m.get("jitrc") != 7 or not m.get("ok"):
            print(f"FAIL jit 折叠常量: {m}（期望 jitrc=7）"); fails += 1
        m = ask({"cmd": "jit", "src": "tests/cases/arith.bs"}, "jit arith")
        if m is None or m.get("jitrc") != 0 or not m.get("ok"):
            print(f"FAIL jit arith: {m}"); fails += 1
        per_round.append(rss(proc.pid))
finally:
    try:
        proc.stdin.write(frame({"cmd": "quit"}))
        proc.stdin.flush()
    except Exception:
        pass
    try:
        proc.wait(timeout=30)
    except Exception:
        proc.kill()

print("负例样本:", "; ".join(notes[:3]))
print("RSS 逐轮:", per_round)
if len(per_round) >= 2:
    tail = per_round[-1] - per_round[-2]
    print(f"末两轮差 {tail}kB | 总漂移 {per_round[-1] - per_round[0]}kB")
    if tail > 2048:
        print(f"FAIL 末轮增长 {tail}kB（疑似泄漏）")
        fails += 1
print("=============================")
print(f"bshost serve 交叉: fail={fails}")
sys.exit(1 if fails else 0)
