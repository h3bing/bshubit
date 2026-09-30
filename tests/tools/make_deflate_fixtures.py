#!/usr/bin/env python3
# 重新生成 tests/data/deflate/ 下的夹具。
# **为什么入库而不是门禁现生成**：zlib 的压缩输出会随版本变化，而门禁要能在
# 离线/异机复现 —— 「用当下这台机器的 zlib 现压一份」会让金标随环境漂移。
# 需要更新夹具时显式跑本脚本，并把 diff 一起看（diff 里那串十六进制是正常的）。
import zlib, os, sys

D = os.path.join(os.path.dirname(__file__), '..', 'data', 'deflate')
CASES = {
    'text':  b'The quick brown fox jumps over the lazy dog. ' * 40,
    'rand':  bytes(range(256)) * 12,
    'rep':   b'ab' * 5000,
    'tiny':  b'x',
    'empty': b'',
}

def main() -> int:
    os.makedirs(D, exist_ok=True)
    for name, raw in CASES.items():
        for lvl, tag in ((9, 'dyn'), (0, 'stored')):
            comp = zlib.compress(raw, lvl)
            btype = (comp[2] >> 1) & 3 if len(comp) > 2 else -1
            open(os.path.join(D, f'{name}.{tag}.z'), 'wb').write(comp)
            open(os.path.join(D, f'{name}.{tag}.raw'), 'wb').write(raw)
            print(f'{name}.{tag}: raw={len(raw)} z={len(comp)} BTYPE={btype}')
    return 0

if __name__ == '__main__':
    sys.exit(main())
