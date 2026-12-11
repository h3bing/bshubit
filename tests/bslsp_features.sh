#!/usr/bin/env bash
# ================================================================
# bslsp 能力门禁：definition / completion（2026-12-10 加，D3/S9.1 的补齐）
# ================================================================
# 判两件事，各自都有对照臂：
#   ① definition 把「使用点」指回「声明点」，行列逐格对；
#      对照：落在空白处的请求必须回 null（否则「永远回第一个声明」也会绿）。
#   ② completion 列出文档里的顶层声明并带 kind（fn=3 / let|const=6）；
#      对照：空文档必须回空 items（否则「永远回全仓名单」也会绿）。
# ★范围：只认行首顶层 `fn/let/const`；局部变量与 import 闭包外的符号不在本期能力内。
# ★交付件缺席按 FAIL 记（与 gui_selfplay_gate 同口径）：先 make bootstrap。
# 用法: bash tests/bslsp_features.sh
set -u
cd "$(dirname "$0")/.." || exit 1
[ -x bin/bslsp ] || { echo "!! 交付件缺席（bin/bslsp）—— 先 make bootstrap"; echo "RESULT: FAIL"; exit 1; }
python3 - <<'PY'
import json, os, subprocess, sys, tempfile

tmp = tempfile.mkdtemp(prefix='bslsp_feat_')
doc = os.path.join(tmp, 'main.bs')
uri = 'file://' + doc
src = ('fn alpha(x: I32) -> I32:\n'
       '    return x\n'
       '\n'
       'let beta: I32 = 7\n'
       '\n'
       'fn main() -> I32:\n'
       '    let y: I32 = alpha(1)\n'
       '    return y + beta\n'
       'fn usegamma() -> I32:\n'
       '    return gamma(1)\n'
       '# nosuchsym\n')
lib = os.path.join(tmp, 'lib.bs')
luri = 'file://' + lib
open(lib, 'w', newline='').write('fn gamma(x: I32) -> I32:\n    return x\n')
lib2 = os.path.join(tmp, 'lib2.bs')
l2uri = 'file://' + lib2
open(lib2, 'w', newline='').write('fn omega(x: I32) -> I32:\n    return x\n')
disk = os.path.join(tmp, 'disk.bs')
duri = 'file://' + disk
dsrc = 'import "lib2.bs"\nfn usedisk() -> I32:\n    return omega(1)\n'
open(disk, 'w', newline='').write(dsrc)
open(doc, 'w', newline='').write(src)
empty = os.path.join(tmp, 'empty.bs')
open(empty, 'w').close()
euri = 'file://' + empty


def frame(obj):
    b = json.dumps(obj).encode()
    return b'Content-Length: %d\r\n\r\n' % len(b) + b


msgs = [
    {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
    {"jsonrpc": "2.0", "method": "textDocument/didOpen",
     "params": {"textDocument": {"uri": uri, "languageId": "bs", "version": 1, "text": src}}},
    {"jsonrpc": "2.0", "method": "textDocument/didOpen",
     "params": {"textDocument": {"uri": euri, "languageId": "bs", "version": 1, "text": ""}}},
    {"jsonrpc": "2.0", "method": "textDocument/didOpen",
     "params": {"textDocument": {"uri": luri, "languageId": "bs", "version": 1,
                                 "text": "fn gamma(x: I32) -> I32:\n    return x\n"}}},
    {"jsonrpc": "2.0", "method": "textDocument/didOpen",
     "params": {"textDocument": {"uri": duri, "languageId": "bs", "version": 1, "text": dsrc}}},
    {"jsonrpc": "2.0", "id": 2, "method": "textDocument/definition",
     "params": {"textDocument": {"uri": uri}, "position": {"line": 6, "character": 20}}},
    {"jsonrpc": "2.0", "id": 3, "method": "textDocument/definition",
     "params": {"textDocument": {"uri": uri}, "position": {"line": 2, "character": 0}}},
    {"jsonrpc": "2.0", "id": 4, "method": "textDocument/completion",
     "params": {"textDocument": {"uri": uri}, "position": {"line": 6, "character": 0}}},
    {"jsonrpc": "2.0", "id": 5, "method": "textDocument/completion",
     "params": {"textDocument": {"uri": euri}, "position": {"line": 0, "character": 0}}},
    {"jsonrpc": "2.0", "id": 6, "method": "textDocument/hover",
     "params": {"textDocument": {"uri": uri}, "position": {"line": 6, "character": 20}}},
    {"jsonrpc": "2.0", "id": 7, "method": "textDocument/hover",
     "params": {"textDocument": {"uri": uri}, "position": {"line": 2, "character": 0}}},
    {"jsonrpc": "2.0", "id": 8, "method": "textDocument/documentSymbol",
     "params": {"textDocument": {"uri": uri}}},
    {"jsonrpc": "2.0", "id": 9, "method": "textDocument/documentSymbol",
     "params": {"textDocument": {"uri": euri}}},
    {"jsonrpc": "2.0", "id": 11, "method": "textDocument/definition",
     "params": {"textDocument": {"uri": uri}, "position": {"line": 9, "character": 13}}},
    {"jsonrpc": "2.0", "id": 12, "method": "textDocument/definition",
     "params": {"textDocument": {"uri": uri}, "position": {"line": 10, "character": 4}}},
    {"jsonrpc": "2.0", "id": 13, "method": "textDocument/references",
     "params": {"textDocument": {"uri": uri}, "position": {"line": 9, "character": 13},
                "context": {"includeDeclaration": True}}},
    {"jsonrpc": "2.0", "id": 14, "method": "textDocument/references",
     "params": {"textDocument": {"uri": uri}, "position": {"line": 10, "character": 4},
                "context": {"includeDeclaration": True}}},
    {"jsonrpc": "2.0", "id": 15, "method": "workspace/symbol", "params": {"query": "GAM"}},
    {"jsonrpc": "2.0", "id": 16, "method": "workspace/symbol", "params": {"query": "zzz"}},
    {"jsonrpc": "2.0", "id": 17, "method": "workspace/symbol", "params": {"query": ""}},
    {"jsonrpc": "2.0", "id": 18, "method": "textDocument/rename",
     "params": {"textDocument": {"uri": uri}, "position": {"line": 9, "character": 13},
                "newName": "delta"}},
    {"jsonrpc": "2.0", "id": 19, "method": "textDocument/rename",
     "params": {"textDocument": {"uri": uri}, "position": {"line": 9, "character": 13},
                "newName": "1bad"}},
    {"jsonrpc": "2.0", "id": 20, "method": "textDocument/definition",
     "params": {"textDocument": {"uri": duri}, "position": {"line": 2, "character": 13}}},
    {"jsonrpc": "2.0", "id": 10, "method": "shutdown", "params": {}},
    {"jsonrpc": "2.0", "method": "exit"},
]
p = subprocess.run(['bin/bslsp'], input=b''.join(frame(m) for m in msgs),
                   capture_output=True, timeout=120)
out, resps = p.stdout, {}
while True:
    h = out.find(b'Content-Length:')
    if h < 0:
        break
    e = out.find(b'\r\n\r\n', h)
    n = int(out[h + 15:e].strip())
    body, out = out[e + 4:e + 4 + n], out[e + 4 + n:]
    try:
        msg = json.loads(body)
    except Exception:
        continue
    if 'id' in msg:
        resps[msg['id']] = msg

bad = 0


def ok(name, cond):
    global bad
    print(('PASS ' if cond else 'FAIL ') + name)
    if not cond:
        bad += 1


cap = resps.get(1, {}).get('result', {}).get('capabilities', {})
ok('initialize.definition', cap.get('definitionProvider') is True)
ok('initialize.completion', 'completionProvider' in cap)
ok('initialize.hover', cap.get('hoverProvider') is True)
ok('initialize.documentSymbol', cap.get('documentSymbolProvider') is True)
ok('initialize.version',
   resps.get(1, {}).get('result', {}).get('serverInfo', {}).get('version') == '0.1.0')

d = resps.get(2, {}).get('result')
ok('definition.hit',
   isinstance(d, dict)
   and d.get('range', {}).get('start') == {'line': 0, 'character': 3}
   and d.get('range', {}).get('end') == {'line': 0, 'character': 8})
ok('definition.miss', resps.get(3, {}).get('result', 'ABSENT') is None)

items = resps.get(4, {}).get('result', {}).get('items', [])
labels = {i.get('label'): i.get('kind') for i in items}
ok('completion.alpha', labels.get('alpha') == 3)
ok('completion.main', labels.get('main') == 3)
ok('completion.beta', labels.get('beta') == 6)
ok('completion.empty', resps.get(5, {}).get('result', {}).get('items') == [])

hv = resps.get(6, {}).get('result')
ok('hover.hit', isinstance(hv, dict)
   and 'fn alpha(x: I32) -> I32:' in hv.get('contents', {}).get('value', ''))
ok('hover.miss', resps.get(7, {}).get('result', 'ABSENT') is None)

syms = resps.get(8, {}).get('result', [])
sk = {s.get('name'): s.get('kind') for s in syms}
ok('symbols.alpha', sk.get('alpha') == 12)
ok('symbols.beta', sk.get('beta') == 13)
ok('symbols.main', sk.get('main') == 12)
ok('symbols.empty', resps.get(9, {}).get('result', 'ABSENT') == [])

dg = resps.get(11, {}).get('result')
ok('definition.cross_doc', isinstance(dg, dict) and dg.get('uri') == luri
   and dg.get('range', {}).get('start') == {'line': 0, 'character': 3})
ok('definition.unknown', resps.get(12, {}).get('result', 'ABSENT') is None)

refs = resps.get(13, {}).get('result', [])
loc = {(r.get('uri'), r.get('range', {}).get('start', {}).get('line'),
        r.get('range', {}).get('start', {}).get('character')) for r in refs}
ok('references.both_docs', len(refs) == 2 and (luri, 0, 3) in loc and (uri, 9, 11) in loc)
refs2 = resps.get(14, {}).get('result', [])
ok('references.whole_word', len(refs2) == 1 and refs2[0].get('range', {}).get('start', {}).get('line') == 10)

wsyms = resps.get(15, {}).get('result', [])
ok('workspace_symbol.filter', any(x.get('name') == 'gamma' and x.get('location', {}).get('uri') == luri for x in wsyms)
   and all('gam' in x.get('name', '').lower() for x in wsyms))
ok('workspace_symbol.miss', resps.get(16, {}).get('result', 'ABSENT') == [])
ok('workspace_symbol.all', len(resps.get(17, {}).get('result', [])) >= 5)

ren = resps.get(18, {}).get('result', {}).get('changes', {})
ok('rename.both_docs', set(ren.keys()) == {uri, luri}
   and all(e.get('newText') == 'delta' for v in ren.values() for e in v)
   and any(e.get('range', {}).get('start') == {'line': 0, 'character': 3} for e in ren.get(luri, []))
   and any(e.get('range', {}).get('start') == {'line': 9, 'character': 11} for e in ren.get(uri, [])))
ok('rename.bad_name', resps.get(19, {}).get('error', {}).get('code') == -32602)

dd = resps.get(20, {}).get('result')
ok('definition.disk_import', isinstance(dd, dict) and dd.get('uri') == l2uri
   and dd.get('range', {}).get('start') == {'line': 0, 'character': 3})

print('checks=26 fail=%d' % bad)
print('RESULT: PASS' if bad == 0 and p.returncode == 0 else 'RESULT: FAIL')
sys.exit(0 if bad == 0 and p.returncode == 0 else 1)
PY
