#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
§260 反向注入：把 **帧视图交接**（`hub_video_frame()` 交出的那只 `HubImage`）的
一处语义改坏，验证 `tests/cases/video_ximg.bs` 的判线确实承重。

为什么这个工具只动 `L4-domain/media/hub_video.bs` 一个源：
  本案判的是「视频 IR 把一帧交给六支图像编码器时，交接的那只手对不对」——
  帧指针、帧长、通道数、色型、像素切片的界。六支编码器**自己**那行 format 判据
  （`pnm.bs:283` / `tiff.bs:715` / `gif.bs`）不归本案：那条判据由 `pnm` / `tiff`
  / `gif` 三案各自钉着，本案只是**抄它作为 want 的来源**（所以想验「抄错」，
  动的应该是本案而不是实现，那属于金标 diff 的范围）。

规矩与 inject_video_enc.py 同一套：一条注入只破坏一处语义；模式必须**恰好一次**
命中；红集必须**恰好等于**登记集（族外新红算失败）；`expect == []` 是**声明式缺口**
—— 注入必须不红，红了要求复核。

★第一轮探针（门禁初版）实测 6 条里 **4 条 0 红**，其中两条不是「量不出来」而是
**本案的真值取错了地方**：`base` 当时取 `hub_video_frame_ptr()` 的读数，于是
「帧号不进偏移」与「帧长按宽相乘」变成视图与真值**一起错**，逐格比对自然全绿。
把真值改成 `v.frames.data + i × (行步长 × 高)`（本案自己算）之后两条各红 30 格。
另两条（`pixels.len` 放宽成整块面、`header.size` 少写 8 字节）之所以 0 红，是因为
六支编码器**没有一支**读入参的这两个字段 —— 加的两格自报字段判据不是替注入补红，
而是把「帧视图自称的界」这件事第一次变成有人读的东西。6/6 承重 ⇒ 无声明缺口。
（唯一**天然**分辨不出的档：方形片子 8×8 上「按宽相乘」与「按长相乘」同值，
 注入② 对 `prg` 整族不红 —— 这是 w==h 的定义空缺，判据集里非方形片子已把它钉住。）

@usage: python3 tests/tools/inject_video_ximg.py --probe
@usage: python3 tests/tools/inject_video_ximg.py
@related: tests/cases/video_ximg.bs, L4-domain/media/hub_video.bs, tests/tools/inject_video_enc.py
"""
import atexit
import os
import signal
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'L4-domain/media/hub_video.bs')
BASE = os.path.join(ROOT, 'tests/data/hub_video_inject_base.bs')
GATE = os.path.join(ROOT, 'tests/cases/video_ximg.bs')
GBASE = os.path.join(ROOT, 'tests/data/video_ximg_gate_base.bs')

INJECTIONS = [
    # ① 帧号不进偏移：每一帧都指回第 0 帧。
    ('frame_index_dropped',
     "    return ptr_add(v.frames.data, (i as I32) * hub_video_frame_bytes(v))",
     "    return ptr_add(v.frames.data, 0)",
     ['.f1.', '.f2.']),

    # ② 帧长按宽相乘而不是按长相乘：帧起点整条错位（w != h 的片子才露形），
    #    而**帧长本身**在 i=0 就错了 ⇒ `.f0.flen` 也在红集里（方形片子 prg 整条不红，
    #    这是「w==h 时两条相乘同值」的定义空缺，不是判据失效）。
    ('frame_bytes_uses_width',
     "    return (v.row_stride as I32) * (v.height as I32)",
     "    return (v.row_stride as I32) * (v.width as I32)",
     ['.f0.flen', '.f1.']),

    # ③ 通道数写死 3：RGBA 帧的 alpha 在交接那一刻就没了。
    ('channels_hardcoded_3',
     "    img.channels = v.channels",
     "    img.channels = 3 as U8",
     ['.f0.', '.f1.', '.f2.', '.self', '.units']),

    # ④ 色型写死 RGB：pnm / tiff 的 format 判据从此拦不住 RGBA 帧。
    ('format_hardcoded_rgb',
     "    img.format = v.format",
     "    img.format = HUB_IMG_FMT_RGB as U8",
     ['.f0.', '.f1.', '.f2.', '.self', '.units']),

    # ⑤ 像素切片的界从「一帧」放宽到「整块像素面」。
    ('pixels_len_is_whole_plane',
     "    img.pixels.len = fb as U32",
     "    img.pixels.len = v.frames.len as U32",
     ['.flen']),

    # ⑥ 视图头部的**大小**字段少写 8 字节（类型码照旧）。
    ('header_size_short',
     "    img.header = hub_header_create(HUB_IMAGE as U16, HUB_IMAGE_SIZE as U32)\n    img.width = v.width",
     "    img.header = hub_header_create(HUB_IMAGE as U16, (HUB_IMAGE_SIZE - 8) as U32)\n    img.width = v.width",
     ['.sz']),
]

BAK = SRC + '.aximginj.bak'


def _restore():
    if os.path.exists(BAK):
        with open(BAK, 'rb') as f:
            data = f.read()
        with open(SRC, 'wb') as f:
            f.write(data)
        if open(SRC, 'rb').read() != data:
            print('!! 还原失败：%s 字节与备份不一致，立刻停手' % SRC, flush=True)
            os._exit(3)
        os.remove(BAK)


def _on_signal(signum, frame):
    _restore()
    sys.exit(130)


def run_gate(timeout=300):
    try:
        r = subprocess.run(['./bin/bshost', os.path.relpath(GATE, ROOT), '--run'], cwd=ROOT,
                           capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 'kill', []
    out = (r.stdout + r.stderr).decode('utf-8', 'replace')
    if '编译错误' in out or '错误 (' in out:
        return 'compile', []
    red = [l.strip()[:90] for l in out.splitlines() if ' ok=0' in l]
    return ('red', red) if (red or r.returncode != 0) else ('ok', red)


def main():
    probe = '--probe' in sys.argv
    atexit.register(_restore)
    for sig in filter(None, (signal.SIGINT, signal.SIGTERM,
                             getattr(signal, 'SIGHUP', None))):
        try:
            signal.signal(sig, _on_signal)
        except (ValueError, OSError):
            pass
    if open(SRC, encoding='utf-8').read() != open(BASE, encoding='utf-8').read():
        print('!! 基线不一致（源文件被改过而基件未同步）')
        return 2
    if open(GATE, encoding='utf-8').read() != open(GBASE, encoding='utf-8').read():
        print('!! 门禁基件不一致')
        return 2
    st, red = run_gate()
    print('基线自检：状态=%s 红=%d' % (st, len(red)))
    if st != 'ok':
        print('!! 基线不绿：%s' % red[:3])
        return 2

    ok = bad = nomatch = 0
    cur = open(SRC, encoding='utf-8').read()
    with open(BAK, 'wb') as f:
        f.write(cur.encode('utf-8'))
    try:
        for name, old, new, expect in INJECTIONS:
            if cur.count(old) != 1:
                nomatch += 1
                print('  [模式未命中] %-28s 出现 %d 次' % (name, cur.count(old)))
                continue
            open(SRC, 'w', encoding='utf-8', newline='').write(cur.replace(old, new, 1))
            st, red = run_gate()
            open(SRC, 'w', encoding='utf-8', newline='').write(cur)
            if open(SRC, 'rb').read() != cur.encode('utf-8'):
                print('!! 还原失败：%s 与运行前内存原件字节不一致，立刻停手' % SRC, flush=True)
                raise SystemExit(3)
            if st in ('compile', 'kill'):
                nomatch += 1
                print('  [%s] %-28s 红=%d' % (st, name, len(red)))
                continue
            if probe:
                print('  [探测] %-28s 总红 %d 条' % (name, len(red)))
                for r in red[:40]:
                    print('        %s' % r)
                continue
            if expect == []:
                # 声明式缺口：这一处按构造量不出来，注入**必须**不红
                if red:
                    bad += 1
                    print('  [声明缺口被打破] %-14s 红=%d %s' % (name, len(red), red[:3]))
                else:
                    ok += 1
                    print('  [声明缺口] %-28s 全绿（本案照实记名，不假装承重）' % name)
                continue
            hit = [r for r in red if any(e in r for e in expect)]
            extra = [r for r in red if not any(e in r for e in expect)]
            if not red:
                bad += 1
                print('  [未变红] %s  ★这一格不承重' % name)
            elif not hit:
                bad += 1
                print('  [红了但非期望格] %-18s %s' % (name, red[:3]))
            elif extra:
                bad += 1
                print('  [族外新红] %-18s %s' % (name, extra[:3]))
            else:
                ok += 1
                print('  [承重] %-28s 期望格红 %d 条（总红 %d）'
                      % (name, len(hit), len(red)))
    finally:
        open(SRC, 'w', encoding='utf-8', newline='').write(cur)
        if open(SRC, 'rb').read() != cur.encode('utf-8'):
            print('!! 还原失败：%s 与运行前内存原件字节不一致，立刻停手' % SRC, flush=True)
            raise SystemExit(3)
    if probe:
        return 0
    print('\n注入 %d 条：承重/缺口 %d，不承重 %d，未命中 %d'
          % (len(INJECTIONS), ok, bad, nomatch))
    return 0 if bad == 0 and nomatch == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
