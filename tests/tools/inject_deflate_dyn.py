#!/usr/bin/env python3
"""T-CMP-DYNHUFF 的反向注入：把动态档与三档取最小逐格弄坏，看门禁会不会红。

缺口条原文的判据是「字面量/长度/距离三张直方图 → 两张码长表 → CL 压表头 →
与 fixed、stored 三档各算一遍取最小，改完必须拿外部裁判验」，本脚本逐条判
**这句话有没有牙**。格子的分工按 G 段那五条判据排（每条注明预期红在哪）：

  表头/程序那一族（A..F、E2、P）预期红在 **①外部裁判**（python 解不开就是红），
  因为本仓 inflate 与 inflate 是同一批人按同一份 RFC 写的 —— 表歪了两侧
  一起歪，闭环照绿而 python 当场拒（§277 那条口径）。
  选档那一族（G..J、L）预期红在 **②那条 min 断言 / ⑤可达性计数 / 金标读数**：
  ★其中 tie-break 与「最重配最短码」两格**案体是全绿的** —— 表合法、解得开、
    min 断言也成立，只是字节变多。那两格是**金标那一行数字**的证人，
    用来回答「压缩率掉了会不会没人知道」这一问（会，但红在金标不在案体）。
  §282 那一格（N）是本轮真实缺陷的复原：候选发进 `out` ⇒ 只有 ③「界外一字节」红。
  stored 档自身（O/P）判的是第九节那两行 RFC §3.2.4 的字面要求：
  ★O 预期只有自家裁判红，**实测 python 也校验 NLEN**（`fails=4`）——
    这条猜测被量正了：zlib 现在会拒 `len ^ nlen != 0xffff` 的 stored 块。
  两格实测**无牙**（案体与金标都不动）：E（CL 上限放宽到 8）与
  L（距离表不补齐成完备表）。前者是「7 层本来就装得下 19 个码字，放宽无从显现」，
  反方向 E2 才有读数（削成 4 之后 4 层仍装得下实测用到的那些 CL 符号 ⇒
  表照样合法，只有 dyn 字节变多 ⇒ 红在金标）；后者是「两张旁门叠在一起，
  把『表不完备』读成正常」（python 与自家 inflate 都放行单码表）。
  ★这两格必须写成**不可达**，不是已覆盖。

两道判据各读一次（§228/229「两道判据缺一不可」）：
  · 案体：stdout 里的 `deflate_roundtrip fails=N`（N>0 即红）
  · 金标：与 tests/expected/deflate_roundtrip.out 逐字节 cmp
★还原一律进 finally，且每次都印「已还原（cmp 一致）」（§278 末段）。
基线 `tests/data/hub_deflate_enc_inject_base.bs` 由 `tests/inject_base_sync.sh`
盯着与 TARGET 逐字节一致（基线落后时「还原」会变成「把本轮修复抹掉」）。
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
    ("A 表头 CL 码长按自然序发射",
     "        dflc_bits(dflc_pd(ar, DFLB_CLEN + dflc_clperm(j)), 3)",
     "        dflc_bits(dflc_pd(ar, DFLB_CLEN + j), 3)",
     "①（RFC §3.2.7 那张置换表读歪）"),
    ("B RLE 16 允许跟在码长 0 后",
     "            when last != v || z < 3:",
     "            when z < 3:",
     "①（发出一条指向 0 长度的 16）"),
    ("C HCLEN 多削一格（off-by-one）",
     "            hclen = j + 1",
     "            hclen = j",
     "①（声明没传而流里传了）"),
    ("D nlit 少算一格（off-by-one）",
     "            when s + 1 > nlit:\n                nlit = s + 1",
     "            when s + 1 > nlit:\n                nlit = s",
     "①（最后一个长度符号的码长没进表）"),
    ("E CL 码长上限 7 放宽成 8",
     "    when dflc_tab_lens(hub_ptr_add(ar, DFLB_CHIST * 4), 19, 7, hub_ptr_add(ar, DFLB_CLEN * 4)) < 0:",
     "    when dflc_tab_lens(hub_ptr_add(ar, DFLB_CHIST * 4), 19, 8, hub_ptr_add(ar, DFLB_CLEN * 4)) < 0:",
     "★实测无牙：CL 表本来就装得下 7 层，放宽读不出来（见 P 的反方向）"),
    ("E2 CL 码长上限削窄成 4",
     "    when dflc_tab_lens(hub_ptr_add(ar, DFLB_CHIST * 4), 19, 7, hub_ptr_add(ar, DFLB_CLEN * 4)) < 0:",
     "    when dflc_tab_lens(hub_ptr_add(ar, DFLB_CHIST * 4), 19, 4, hub_ptr_add(ar, DFLB_CLEN * 4)) < 0:",
     "★金标（实测：CL 表在 4 层里也装得下 ⇒ 表仍合法，只有 dyn 字节变多）"),
    ("F 码长表拼接索引差一格",
     "    when i < nlit:\n        return dflc_pd(DFLC_TMP, DFLB_LLIT + i)",
     "    when i <= nlit:\n        return dflc_pd(DFLC_TMP, DFLB_LLIT + i)",
     "①（§277⑩ 同族：dist 段第 0 格被当成 litlen 段最后一格）"),
    ("G 建树 tie-break 改成先取叶子",
     "    when dflc_pd(DFLC_AR, b) <= dflc_pd(DFLC_AR, a):",
     "    when dflc_pd(DFLC_AR, b) < dflc_pd(DFLC_AR, a):",
     "★金标（合法、解得开、min 也成立，只有 dyn 字节变多）"),
    ("H 「最重配最短码」配反",
     "            when dflc_pd(ar, j - 1) <= w:",
     "            when dflc_pd(ar, j - 1) >= w:",
     "★金标（同上：树还是那棵树，层分配整个歪）"),
    ("I 选档器选最大而不是最小",
     "    when ld >= 0 && (lw < 0 || ld < lw):",
     "    when ld >= 0 && (lw < 0 || ld > lw):",
     "②（best != 三档最小）"),
    ("J stored 档永不参与竞争",
     "    when n <= DEFL_ENC_STORED_MAX && n + DEFL_ENC_STORED_HDR <= out_cap:",
     "    when n <= DEFL_ENC_STORED_MAX && n + DEFL_ENC_STORED_HDR > out_cap:",
     "②+⑤（noise 那行 best 掉到 4148，stored 中选计数归零）"),
    ("K 动态档那道 320 上界改成恒不满足",
     "    when np > 320 || tl > 320:",
     "    when np >= 0:",
     "①+⑤（动态档一份都产不出 ⇒ 本档全部产出没进过流）"),
    ("L 距离表不再补齐成完备表",
     "    when ndist < 2:\n        ndist = 2",
     "    when ndist < 1:\n        ndist = 1",
     "★实测无牙：单码 Kraft 不满的表 python 与自家 inflate 都有旁门，读数还一样"),
    ("M 码号发射改成位反转（LSB 先）",
     "        dflc_put1((code >> k) & 1)",
     "        dflc_put1((code >> ((n - 1) - k)) & 1)",
     "①+闭环（共用位写入器：fixed 档跟着一起红，见 enc 第七节口径）"),
    ("N 候选发进 out 而不是草稿缓冲（§282 复原）",
     "    let lf: I32 = hub_deflate_fixed(data, n, tmp, out_cap)\n"
     "    let ld: I32 = hub_deflate_dynamic(data, n, tmp, out_cap)",
     "    let lf: I32 = hub_deflate_fixed(data, n, out, out_cap)\n"
     "    let ld: I32 = hub_deflate_dynamic(data, n, out, out_cap)",
     "③（只有「界外一字节」那一格看得见）"),
    ("O stored 的 NLEN 不取反",
     "    dflc_bits(65535 - n, 16)                 # NLEN = ~LEN（16 位取反，写成减法不用 ~）",
     "    dflc_bits(n, 16)                         # NLEN = ~LEN（16 位取反，写成减法不用 ~）",
     "①+闭环（实测 python **也**校验 NLEN：fails=4，两侧都不是好说话的那一方）"),
    ("P stored 的字节对齐删掉",
     "    dflc_align()                             # ★LEN/NLEN 必须从整字节起（§3.2.4）",
     "    dflc_bits(0, 0)                          # （对齐被删：块头挤在位流里）",
     "①（LEN 从前一字的残位起算 ⇒ python 读出天长的块）"),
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
    return fails, gold_same, (which[0][:60] if which else "-")


def main():
    orig = read(SRC)
    if not os.path.exists(BASE):
        # §421：写盘必须 newline=''（Windows 文本模式否则会把 \n 翻成 \r\n）
        with open(BASE, "w", encoding="utf-8", newline="") as f:
            f.write(orig)
        print("★基线不存在，已用当前 TARGET 立基线：", BASE)
    base = read(BASE)
    if base != orig:
        print("★基线与 TARGET 不一致 —— 本轮以 TARGET 为还原源，先跑 inject_base_sync.sh 再复跑")
        restore_src = orig
    else:
        restore_src = base
    fails, gold_same, why = run_case()
    print("基线：fails=%s 金标一致=%s" % (fails, gold_same))
    if fails != "0" or not gold_same:
        print("基线不绿，注入结果无意义（首条红因：%s）" % why)
        return 1
    red = 0
    for label, old, new, expect in INJ:
        assert orig.count(old) == 1, (label, orig.count(old))
        try:
            with open(SRC, "w", encoding="utf-8", newline="") as f:
                f.write(orig.replace(old, new))
            fails, gold_same, why = run_case()
            hit = (fails != "0") or (not gold_same)
            red += 1 if hit else 0
            print("%-32s fails=%-3s 金标红=%-2s 预期=%-16s 首条因=%s"
                  % (label, fails, "否" if gold_same else "是", expect.split("（")[0], why))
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
