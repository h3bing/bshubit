#!/usr/bin/env python3
# ================================================================
# @title: 12-bit 夹具的 BS-vs-IJG 偏离实测（探针，不进门禁）
# @layer: tools
# @category: tool
# @description: 在**写死容差之前**先测出「BS 的 12-bit 解码与真 IJG 差多少」。
#
#   容差必须来自**实测**，不是猜的。这支探针给出每个图案的 max|Δ| 与
#   越界格数，供 §224 选 TOL_IJG12。
#
#   **只转写、不发明**：BS 侧一律用 tests/cases/jpeg.bs 里已在用的调用
#   （`slurp` / `hub_format` / `hub_ptr_add` + `hub_ptr_read_u16`）。
#   首版探针在 BS 侧连错四处（`argv` 本仓无此 API；`hub_ptr_read_u16(p, off)`
#   应为 `hub_ptr_read_u16(hub_ptr_add(p, off))`；多行调用不允许；循环收尾是
#   `loop:` 带冒号）—— 探针自己编译不过就等于没测。
#
#   **一次编译跑全部夹具**：BS→C 编译耗时 ∝ 闭包行数²，逐夹具重编六次是
#   纯浪费；故把夹具名表内置成常量循环，编一次出六行读数。
#
#   @usage: python3 tests/tools/jpeg12_probe.py
#   @env:   PROBE_BIN（默认 bin/bshost）
# ================================================================

"""实测 BS 12-bit 解码 vs IJG 金标的偏离。"""

import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..', '..')
D = os.path.join(ROOT, 'tests', 'data', 'jpeg')
BSHOST = os.environ.get('PROBE_BIN', os.path.join(ROOT, 'bin', 'bshost'))

FIXTURES = [
    ('g12_grad', 16, 12),
    ('g12_check', 16, 12),
    ('g12_zigzag', 24, 16),
    ('g12_ramp', 32, 16),
    ('g12_noise', 16, 16),
    ('g12_wide', 40, 24),
    ('sof1_8bit', 16, 12),
]

# 深浅两档一起出：maxd 定上限，hist 看分布形态（若绝大多数落在 0-2、
# 只剩孤零零几格到 7，说明是定点舍入而非系统性偏差）。
BS_SRC = r'''
import "core.bs"
import "L1-base/hub_ptr.bs"
import "L2-structure/hub_slice.bs"
import "L4-domain/media/hub_image.bs"
import "L4-domain/codec/image/jpeg.bs"

let DDIR: Ptr = "@@DDIR@@"

let NAMES: Ptr = "@@NAMES@@"
let WID: Ptr = "@@WID@@"
let HGT: Ptr = "@@HGT@@"

fn slurp(name: Ptr, lenout: Ptr) -> Ptr:
    let p: Ptr = hub_format("%s/%s" as Ptr, DDIR, name)
    let n: I32 = hub_file_size(p) as I32
    when n <= 0:
        return 0 as Ptr
    let buf: Ptr = ptr_calloc(1, (n + 1) as U64)
    let f: Ptr = hub_fopen(p as Ptr, "rb" as Ptr)
    when f == 0:
        ptr_free(buf)
        return 0 as Ptr
    let got: I32 = hub_fread(buf, 1, n as U64, f) as I32
    hub_fclose(f)
    ptr_write_i32(lenout, got)
    return buf

# 解一张、比一张，打印 "name w h depth maxabs over8 n2 n4 n8"。
fn one(name: Ptr, wwant: I32, hwant: I32) -> I32:
    let lc: Ptr = ptr_calloc(4, 1)
    let buf: Ptr = slurp(hub_format("%s.jpg" as Ptr, name), lc)
    when buf == 0:
        hub_println(hub_format("%s OPENFAIL" as Ptr, name) as Ptr)
        return 2
    let img: Ptr = jpeg_decode(buf, ptr_read_i32(lc))
    when img == 0:
        hub_println(hub_format("%s DECFAIL" as Ptr, name) as Ptr)
        return 3
    let im: HubImage = *(img as *HubImage)
    let rl: Ptr = ptr_calloc(4, 1)
    let rf: Ptr = slurp(hub_format("%s.ref" as Ptr, name), rl)
    when rf == 0:
        hub_println(hub_format("%s REFFAIL" as Ptr, name) as Ptr)
        return 4
    let n: I32 = (im.width as I32) * (im.height as I32)
    let maxd: I32 = 0
    let over: I32 = 0
    let h2: I32 = 0
    let h4: I32 = 0
    let h8: I32 = 0
    let i: I32 = 0
    loop:
        when i >= n:
            break
        let a: I32 = 0
        let b: I32 = 0
        when im.depth as I32 == 16:
            a = hub_ptr_read_u16(hub_ptr_add(im.pixels.data, i * 2)) as I32
            b = hub_ptr_read_u16(hub_ptr_add(rf, i * 2)) as I32
        else:
            a = hub_ptr_read_u8(hub_ptr_add(im.pixels.data, i * 3)) as I32
            b = hub_ptr_read_u8(hub_ptr_add(rf, i * 3)) as I32
        let d: I32 = a - b
        when d < 0:
            d = 0 - d
        when d > maxd:
            maxd = d
        when d > 8:
            over = over + 1
        when d >= 2:
            h2 = h2 + 1
        when d >= 4:
            h4 = h4 + 1
        when d >= 8:
            h8 = h8 + 1
        i = i + 1
    loop:
    let gw: I32 = im.width as I32
    let gh: I32 = im.height as I32
    let dp: I32 = im.depth as I32
    let okn: I32 = 1
    when gw != wwant || gh != hwant:
        okn = 0
    hub_println(hub_format("%s %d %d %d %d %d %d %d %d %d" as Ptr, name, gw, gh, dp, maxd, over, h2, h4, h8, okn) as Ptr)
    return 0

fn main() -> I32:
    let i: I32 = 0
    loop:
        when i >= @@COUNT@@:
            break
        let nm: Ptr = nth(NAMES, i)
        let ww: I32 = nthi(WID, i)
        let hh: I32 = nthi(HGT, i)
        one(nm, ww, hh)
        i = i + 1
    loop:
    return 0

# 从 "a,b,c" 里取第 i 个（BS 无内建 split/atoi 的等价物，只能手搓一次）。
fn nth(csv: Ptr, i: I32) -> Ptr:
    let out: Ptr = ptr_calloc(32, 1)
    let r: Ptr = out
    let p: Ptr = csv
    let idx: I32 = 0
    loop:
        when hub_ptr_read_u8(p) == 0:
            break
        let ch: U8 = hub_ptr_read_u8(p)
        when ch == 44:
            idx = idx + 1
            when idx > i:
                break
        else:
            when idx == i:
                ptr_write_u8(r, ch)
                r = ptr_add(r, 1)
        p = ptr_add(p, 1)
    loop:
    ptr_write_u8(r, 0)
    return out

fn nthi(csv: Ptr, i: I32) -> I32:
    let s: Ptr = nth(csv, i)
    let v: I32 = 0
    let p: Ptr = s
    loop:
        when hub_ptr_read_u8(p) == 0:
            break
        let ch: U8 = hub_ptr_read_u8(p)
        when ch >= 48 && ch <= 57:
            v = v * 10 + (ch as I32) - 48
        p = ptr_add(p, 1)
    loop:
    return v
'''

LINE = re.compile(r'^(\S+) (\d+) (\d+) (\d+) (\d+) (\d+) (\d+) (\d+) (\d+) (\d+)$')


def build_src():
    os.makedirs(SCRATCH, exist_ok=True)
    src = os.path.join(SCRATCH, 'jpeg12_probe_all.bs')
    # ★BS 源里 `@@DDIR@@` 在**字符串字面量**里,反斜杠会被当转义 ⇒ 统一正斜杠;
    #   且必须是仓库内相对路径（PE 不认 WSL 绝对路径）。
    ddir = os.path.relpath(D, ROOT).replace('\\', '/')
    names = ','.join(f[0] for f in FIXTURES)
    wids = ','.join(str(f[1]) for f in FIXTURES)
    hgts = ','.join(str(f[2]) for f in FIXTURES)
    body = (BS_SRC.replace('@@DDIR@@', ddir).replace('@@NAMES@@', names)
            .replace('@@WID@@', wids).replace('@@HGT@@', hgts)
            .replace('@@COUNT@@', str(len(FIXTURES))))
    with open(src, 'w', newline='') as f:
        f.write(body)
    return src


def main():
    src = build_src()
    r = subprocess.run([BSHOST, os.path.relpath(src, ROOT), '--run'],
                       capture_output=True, cwd=ROOT)
    rows = {}
    for l in r.stdout.decode().splitlines():
        m = LINE.match(l.strip())
        if m:
            rows[m.group(1)] = [int(x) for x in m.groups()[1:]]
    if len(rows) != len(FIXTURES):
        print('probe did not produce %d rows (got %d):' % (len(FIXTURES), len(rows)))
        print(r.stdout.decode()[-2500:])
        print(r.stderr.decode()[-800:])
        return 1

    print('%-11s %4s %4s %5s %7s %7s | %6s %6s %6s %s'
          % ('fixture', 'w', 'h', 'depth', 'max|d|', 'over>8', '>=2', '>=4', '>=8', 'dims'))
    worst = 0
    for name, w, h in FIXTURES:
        gw, gh, dp, maxd, over, h2, h4, h8, okn = rows[name]
        worst = max(worst, maxd)
        print('%-11s %4d %4d %5d %7d %7d | %6d %6d %6d %s'
              % (name, gw, gh, dp, maxd, over, h2, h4, h8, 'ok' if okn else 'BAD'))
    print('\nworst max|d| = %d' % worst)
    return 0


if __name__ == '__main__':
    sys.exit(main())