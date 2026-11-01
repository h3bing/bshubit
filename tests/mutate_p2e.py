#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""P2 这条链（hub_asn1 → hub_x509 → hub_rsa → hub_chain → tls_record）的**突变表**跑子。

一条突变 = 把实现里的某一处判据改掉，看门禁里到底有没有格子因此变红。
红 = 那条判据真的被测着；不红 = 那一格只是我以为有覆盖（等价突变 / 零覆盖），
必须写进 bug.md 的「还欠的」而不是悄悄留着。`SILENT` 那一组是**明知造不出输入**的条目，
它不红不算通过，也不报警——但每次都要在报告里说清它是豁免，不是判点。

跑法：`python3 tests/mutate_p2e.py`（默认 bshost）。**它只改 L4 源码，且每条突变
跑完立刻按字节还原**；还原前后各比一次 sha256，对不上就当场炸停 —— 半套源码留在树里
比一份红的门禁危险得多。门禁本身（tests/cases/*.bs）一个字都不动。

表里的 old 串必须在文件里**唯一**出现：出现 0 次说明实现被重构过（这条突变失效，
该重写而不是删掉），出现多次说明改的不是我想改的那一处。
"""
import hashlib
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOST = ROOT / "bin" / "bshost"

# (编号, 一句话, 文件, 原文, 改成, 跑哪几份门禁)
MUTS = [
    ("MU1", "公钥不再剥 DER 符号前导零（判据 7 撤掉）→ 每一张真证书都验签失败",
     "L4-domain/crypto/hub_rsa.bs",
     """    let z: I32 = 0
    loop:
        when z >= nlen - 1:
            break
        when ptr_read_u8(ptr_add(n, z)) as I32 != 0:
            break
        z = z + 1
    when z > 0:
        n = ptr_add(n, z)
        nlen = nlen - z
""", "", ["crypto_chain", "crypto_x509", "crypto_rsa"]),
    ("MU2", "tbs 回到「值域」口径（判据 12 撤掉）→ 同样每一张都验签失败",
     "L4-domain/crypto/hub_x509.bs",
     """    c.tbs_off = hub_asn1_off(&node as Ptr)
    c.tbs_len = hub_asn1_next(&node as Ptr) - hub_asn1_off(&node as Ptr)""",
     """    c.tbs_off = hub_asn1_voff(&node as Ptr)
    c.tbs_len = hub_asn1_len(&node as Ptr)""",
     ["crypto_chain", "crypto_x509"]),
    ("MU3", "锚在链里时 pathlen 仍按 n 算（判据 4/5 的第二种形状索引退回）",
     "L4-domain/crypto/hub_chain.bs",
     """    let aidx: I32 = n
    when inchain == 1:
        aidx = n - 1""",
     """    let aidx: I32 = n
    when inchain == 1:
        aidx = n""",
     ["crypto_chain"]),
    ("MU4", "锚在链里时不再跳过那次自验签（判据 4 的第三种形状退回）",
     "L4-domain/crypto/hub_chain.bs",
     """    when inchain == 0:
        rc = chain_sig_ok(last, &ax as Ptr, why)
        when rc != 0:
            return rc""",
     """    rc = chain_sig_ok(last, &ax as Ptr, why)
    when rc != 0:
        return rc""",
     ["crypto_chain"]),
    ("MU5", "pathlen 多算一层（`idx - 1 > pl` 改成 `idx > pl`）→ 该放行的链被拒",
     "L4-domain/crypto/hub_chain.bs",
     """        when idx - 1 > pl:""", """        when idx > pl:""",
     ["crypto_chain"]),
    ("MU6", "反向：`idx - 1` 改成 `idx - 2`（少算一层，越界的那张被放过）",
     "L4-domain/crypto/hub_chain.bs",
     """        when idx - 1 > pl:""", """        when idx - 2 > pl:""",
     ["crypto_chain"]),
    ("MU7", "pathlen == 0 当成不限（`pl >= 0` 改成 `pl > 0`）",
     "L4-domain/crypto/hub_chain.bs",
     """    when pl >= 0:""", """    when pl > 0:""",
     ["crypto_chain"]),
    ("MU8", "锚不判有效期（判据 7「锚也判」撤掉）",
     "L4-domain/crypto/hub_chain.bs",
     """    rc = chain_period(&ax as Ptr, now, why)
    when rc != 0:
        return rc
    # 判据 4 的第二种形状""",
     """    # 判据 4 的第二种形状""",
     ["crypto_chain"]),
    ("MU9", "有效期只从第 1 张起判（叶子不判 —— 判据 7 的「链上每张」退一步）",
     "L4-domain/crypto/hub_chain.bs",
     """    let rc: I32 = 0
    let i: I32 = 0
    loop:
        when i >= n:
            break""",
     """    let rc: I32 = 0
    let i: I32 = 1
    loop:
        when i >= n:
            break""",
     ["crypto_chain"]),
    ("MU10", "主机名那一腿不判（判据 11 撤掉）",
     "L4-domain/crypto/hub_chain.bs",
     """    when ok != 1:
        return chain_why(why, CHAIN_WHY_HOST, CR_ERR_AUTH)""",
     """    when ok == 0 && ok == 1:
        return chain_why(why, CHAIN_WHY_HOST, CR_ERR_AUTH)""",
     ["crypto_chain", "crypto_host"]),
    ("MU11", "link 比较拿父证书的 issuer 当 subject（判据 3 的名字口径写反）",
     "L4-domain/crypto/hub_chain.bs",
     """        when hub_x509_bytes_eq(a.der, a.iss_off, a.iss_len, b.der, b.sub_off, b.sub_len) == 0:""",
     """        when hub_x509_bytes_eq(a.der, a.iss_off, a.iss_len, b.der, b.iss_off, b.iss_len) == 0:""",
     ["crypto_chain"]),
    ("MU12", "why 只在失败路径写（进门不重置）—— 第二次判决读到上一次的细分",
     "L4-domain/crypto/hub_chain.bs",
     """    when why != null:
        ptr_write_i32(why, CHAIN_WHY_NONE)
""", "",
     ["crypto_chain"]),
    ("MU13", "容量那一腿改档：越限从「装不下 -86」变成「不信任 -85」——调用方就没法决定是换锚重试还是断连",
     "L4-domain/crypto/hub_chain.bs",
     """        return chain_why(null, CHAIN_WHY_DEPTH, CR_ERR_SIZE)""",
     """        return chain_why(null, CHAIN_WHY_DEPTH, CR_ERR_AUTH)""",
     ["crypto_chain"]),
    # ---- P2f-1 记录层读环 ----
    ("MR1", "长度上限改到「等完字节」之后判（判据 2 撤掉）→ 一个对端就能把会话钉死",
     "L4-domain/crypto/tls_record.bs",
     """    when plen > REC_BODY_MAX:
        ptr_write_i32(ptr_add(r, 16), 0)
        ptr_write_i32(ptr_add(r, 20), CR_ERR_SIZE)
        return CR_ERR_SIZE                     # 判据 2：等字节之前先比上限
    when w < REC_HDR_LEN + plen:
        ptr_write_i32(ptr_add(r, 16), REC_HDR_LEN + plen - w)
        ptr_write_i32(ptr_add(r, 20), CR_ERR_END)
        return CR_ERR_END""",
     """    when w < REC_HDR_LEN + plen:
        ptr_write_i32(ptr_add(r, 16), REC_HDR_LEN + plen - w)
        ptr_write_i32(ptr_add(r, 20), CR_ERR_END)
        return CR_ERR_END
    when plen > REC_BODY_MAX:
        ptr_write_i32(ptr_add(r, 16), 0)
        ptr_write_i32(ptr_add(r, 20), CR_ERR_SIZE)
        return CR_ERR_SIZE                     # 判据 2：等字节之前先比上限""",
     ["tls_record"]),
    ("MR2", "「攒够一条才交」取消（判据 1 撤掉）→ 半条记录也被当成一条交出去",
     "L4-domain/crypto/tls_record.bs",
     """    when w < REC_HDR_LEN + plen:
        ptr_write_i32(ptr_add(r, 16), REC_HDR_LEN + plen - w)""",
     """    when w < REC_HDR_LEN + plen && w < 0:
        ptr_write_i32(ptr_add(r, 16), REC_HDR_LEN + plen - w)""",
     ["tls_record"]),
    ("MR3", "take 之后不把剩下的字节压回头部（判据 6 的腾挪撤掉）→ 粘包里的第二条永远读不到",
     "L4-domain/crypto/tls_record.bs",
     """    ptr_write_i32(ptr_add(r, 8), left)""",
     """    ptr_write_i32(ptr_add(r, 8), w)""",
     ["tls_record"]),
    ("MR4", "对端关闭当成「这次没读到」（判据 7 的 EOF 臂撤掉）→ 调用方以为再等就有",
     "L4-domain/crypto/tls_record.bs",
     """    when got == 0:
        return rec_seterr(r, CR_ERR_END)""",
     """    when got == 0:
        return rec_seterr(r, 0)""",
     ["tls_record"]),
    ("MR5", "发送只写一次就当「发完了」（判据 8 的循环撤掉）",
     "L4-domain/crypto/tls_record.bs",
     """        sent = sent + w""",
     """        sent = n""",
     ["tls_record"]),
]

# **预期不红的突变**：这一条不是「实现没问题」，是**这一格里我造不出那种输入**。
# 单线程的回环套接字上，16KB 一次 `send` 就会整条写完（内核两侧缓冲都够），所以
# 「短写之后还要继续写」这条循环从来没有真实执行过。要造短写只能把 SNDBUF 调小，
# 而那会让**正确**的实现也阻塞到超时——单线程没法一边写一边读。
# 所以这里把它记成零覆盖，不当判点；等有了并发读的一端再收回这条豁免。
SILENT = {"MR5"}


def run_gate(name):
    """→ (变红的 tag 列表, 备注)。

    **门禁的退出码就是「失败几项」**，所以非 0 不等于跑坏了：红格子要从 stdout 的
    `ok=0` 里数，只有「非 0 且 stdout 为空」才是编译错/崩溃，那种要单独点出来。
    """
    src = ROOT / "tests" / "cases" / (name + ".bs")
    try:
        p = subprocess.run([str(HOST), str(src), "--run", "--quiet"],
                           capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=120)
    except subprocess.TimeoutExpired:
        return [], "超时"
    if not p.stdout.strip():
        return [], "没输出 exit=%d %s" % (p.returncode, (p.stderr or "").strip().splitlines()[:1])
    red = [ln.split()[0] for ln in p.stdout.splitlines()
           if re.search(r"ok=0(?!\d)", ln)]
    return red, ""


def main():
    bad = 0
    # 先量一次「一动不动时红几格」：基线不绿的话，下面每一条「红」都不说明任何问题。
    base = sorted({g for m in MUTS for g in m[5]})
    for g in base:
        red, note = run_gate(g)
        print("基线 %-14s 红 %d%s" % (g, len(red), (" " + note) if note else ""))
        if red or note:
            bad += 1
    if bad:
        print("基线不干净，先修门禁再谈突变")
        return 1
    for mid, desc, rel, old, new, gates in MUTS:
        path = ROOT / rel
        raw = path.read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        text = raw.decode("utf-8")
        n = text.count(old)
        if n != 1:
            print("%-5s 表本身坏了：%s 在 %s 里出现 %d 次" % (mid, "old", rel, n))
            bad += 1
            continue
        try:
            path.write_bytes(text.replace(old, new, 1).encode("utf-8"))
            results = []
            for g in gates:
                red, note = run_gate(g)
                results.append("%s:%s%s" % (g, ("红(%d) " % len(red)) + ",".join(red[:6])
                                            if red else "-",
                                            ("(" + note + ")") if note else ""))
            any_red = any("红(" in r for r in results)
            if mid in SILENT:
                print("%-5s %s %s\n      %s" % (mid, "静默 ○（预期内：这一格造不出输入）"
                                                if not any_red else "红 ✓（豁免该收了）", desc,
                                                " | ".join(results)))
                continue
            print("%-5s %s %s\n      %s" % (mid, "红 ✓" if any_red else "不红 ✗", desc,
                                            " | ".join(results)))
            if not any_red:
                bad += 1
        finally:
            path.write_bytes(raw)
            if hashlib.sha256(path.read_bytes()).hexdigest() != sha:
                print("%-5s !! 还原失败，请手工核对 %s" % (mid, rel))
                bad += 1
    print("\n突变表 %d 条，%s" % (len(MUTS), "全部有判点" if bad == 0 else "%d 条要查" % bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
