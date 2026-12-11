#!/usr/bin/env python3
"""T-CMP-ZLIBENC 的反向注入：把 `hub_zlib_encode` 逐格弄坏，看门禁会不会红。

缺口条原文写的判据是「python `zlib.compress` 读得进、`zlib.decompress` 逐字节回原」，
本脚本判的是**这句话有没有牙**：每格只改一处，改完立刻还原。

两道判据各读一次（§228/229「两道判据缺一不可」）：
  · 案体：stdout 里的 `deflate_roundtrip fails=N`（N>0 即红）
  · 金标：与 tests/expected/deflate_roundtrip.out 逐字节 cmp
★这两道覆盖的**方向不一样**（本轮实测，见 §281）：界写窄只有案体能红（`noise` 那档
  拿不到足够容量），界写宽只有金标能红（案体给缓冲用的是同一个函数，跟着一起宽）。
★还原一律进 finally，且每次都要印出「已还原（cmp 一致）」——
  看不到那一行就等于这次注入没跑完（§278 末段：脚本把树留在坏状态里过一次）。
基线 `tests/data/hub_deflate_enc_inject_base.bs` 由 `tests/inject_base_sync.sh` 盯着
与 `L1-base/hub_deflate_enc.bs` 逐字节一致 —— 基线落后于被验对象时，「还原」会变成
「把真实修复抹掉」，而注入结果仍可能全绿。
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "L1-base", "hub_deflate_enc.bs")
BASE = os.path.join(ROOT, "tests", "data", "hub_deflate_enc_inject_base.bs")
GATE = os.path.join(ROOT, "tests", "cases", "deflate_roundtrip.bs")
GOLD = os.path.join(ROOT, "tests", "expected", "deflate_roundtrip.out")

INJ = [
    ("①拆字节退回带符号（本轮真缺陷复原）",
     "let ad: U32 = hub_adler32(data, n) as U32",
     "let ad: I32 = hub_adler32(data, n)"),
    ("②Adler 尾改小端",
     """    ptr_write_u8(tail, ((ad / 16777216) & 255) as U8)
    ptr_write_u8(hub_ptr_add(tail, 1), ((ad / 65536) & 255) as U8)
    ptr_write_u8(hub_ptr_add(tail, 2), ((ad / 256) & 255) as U8)
    ptr_write_u8(hub_ptr_add(tail, 3), (ad & 255) as U8)""",
     """    ptr_write_u8(tail, (ad & 255) as U8)
    ptr_write_u8(hub_ptr_add(tail, 1), ((ad / 256) & 255) as U8)
    ptr_write_u8(hub_ptr_add(tail, 2), ((ad / 65536) & 255) as U8)
    ptr_write_u8(hub_ptr_add(tail, 3), ((ad / 16777216) & 255) as U8)"""),
    ("③FLG 的 FCHECK 补数错一位",
     "const DEFL_ENC_ZLIB_FLG = 0x9c",
     "const DEFL_ENC_ZLIB_FLG = 0x9d"),
    ("④CMF 两个半字节搞反",
     "const DEFL_ENC_ZLIB_CMF = 0x78",
     "const DEFL_ENC_ZLIB_CMF = 0x87"),
    ("⑤容量界删掉 n/8（算窄）",
     "    return 6 + n + n / 8 + 16",
     "    return 6 + n + 16"),
    ("⑥容量界加宽 200（算宽）",
     "    return 6 + n + n / 8 + 16",
     "    return 6 + n + n / 8 + 216"),
    ("⑦删掉「先报 CAP 再动手」的预筛",
     """    when out_cap < hub_zlib_enc_cap(n):
        return DEFL_ENC_ERR_CAP""",
     """    when out_cap < 0:
        return DEFL_ENC_ERR_CAP"""),
    ("⑧载荷失败时不透传、折成 CAP（撞名复原）",
     """    let zlen: I32 = hub_deflate_fixed(data, n, hub_ptr_add(out, 2), out_cap - 6)
    when zlen < 0:
        return zlen""",
     """    let zlen: I32 = hub_deflate_fixed(data, n, hub_ptr_add(out, 2), out_cap - 6)
    when zlen < 0:
        return DEFL_ENC_ERR_CAP"""),
]


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def run_case():
    """返回 (案体 fails, 金标是否逐字节一致, 第一条红因)。"""
    p = subprocess.run([os.path.join(ROOT, "bin", "bshost"), GATE, "--run", "--quiet"],
                       capture_output=True, text=True, timeout=900, cwd=ROOT)
    fails = "?"
    for line in p.stdout.splitlines():
        if line.startswith("deflate_roundtrip fails="):
            fails = line.split("=")[1]
    with open(GOLD, "rb") as f:
        gold_same = f.read() == p.stdout.encode()
    which = [l.strip() for l in p.stdout.splitlines() if l.startswith("!")]
    return fails, gold_same, (which[0][:56] if which else "-")


def main():
    orig = read(SRC)
    if not os.path.exists(BASE):
        # 首跑：把当前（已修好的）版本立成基线，然后**如实打印**这件事。
        # 静默创建基线=双份真相的另一半（inject_base_sync.sh 会一直绿，因为它比的是同一份）。
        # §421：写盘必须 newline=''（Windows 文本模式否则会把 \n 翻成 \r\n）
        with open(BASE, "w", encoding="utf-8", newline="") as f:
            f.write(orig)
        print("★基线不存在，已用当前 TARGET 立基线：", BASE)
    base = read(BASE)
    if base != orig:
        # 不停下来：先如实报，再**以 TARGET 为准**逐格跑（用旧基线还原会把本轮修复抹掉）
        print("★基线与 TARGET 不一致 —— 本轮以 TARGET 为还原源，先修 sync 再谈复跑")
        restore_src = orig
    else:
        restore_src = base
    fails, gold_same, why = run_case()
    print("基线：fails=%s 金标一致=%s" % (fails, gold_same))
    if fails != "0" or not gold_same:
        print("基线不绿，注入结果无意义（首条红因：%s）" % why)
        return 1
    red = 0
    for label, old, new in INJ:
        assert orig.count(old) == 1, (label, orig.count(old))
        try:
            with open(SRC, "w", encoding="utf-8", newline="") as f:
                f.write(orig.replace(old, new))
            fails, gold_same, why = run_case()
            hit = (fails != "0") or (not gold_same)
            red += 1 if hit else 0
            print("%-34s fails=%s 金标红=%s 首条因=%s"
                  % (label, fails, "否" if gold_same else "是", why))
        finally:
            with open(SRC, "w", encoding="utf-8", newline="") as f:
                f.write(restore_src)
            ok = open(SRC, "rb").read() == restore_src.encode()
            print("    已还原（cmp 一致）：%s" % ("是" if ok else "★否"))
            assert ok, label
    print("有牙 %d/%d；全绿的那几格必须在账本里写成**不可达**，不是已覆盖" % (red, len(INJ)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
