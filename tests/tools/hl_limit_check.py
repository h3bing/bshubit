#!/usr/bin/env python3
"""限长码长生成器（`dflc_huff_lens`）的独立裁判：同一条算法在这里重写一遍，
用**暴力枚举**判两件事 —— 表合不合法（硬判据）、离最优差多少（记录）。

★为什么标题里**不**写「最优」：实测结论是「不总是最优」。
  算法 = 「两队列普通 Huffman 建树 → 超长叶子堆到第 L 层 → 按层做整数 Kraft
  配平」，配平那一步是启发式（zlib 的 blur_tree / build_tree 同族）。暴力对照
  读数印在最后那行 ok 里：**非法必须为 0**，「非最优 N 组」是**记录不是判据**。
  「非最优」不会让任何一格红：表合法、python 解得开、往返对得上账，只是别人
  压得比你好一点 —— 同 §277「清单与实现对不上」那族，会红的才叫判据，
  不会红的必须印出来。★若哪天换成真正最优的算法，那一列应当归零，
  这就是那次改动的回归判据。
  （备注：仓里第一版实现的是 package-merge，移植时把「选取」写成了按项数累加，
    暴力对照 1244/1500 组非法；换掉它的理由记在这儿，免得下次又照抄教科书。）

为什么裁判写在 python 而不是 BS 门禁里：
  「对所有合法长度分配」是全称命题，BS 侧要跑它就得再写一个枚举器，而
  **用被测实现自己的输出当真值**正是本仓反复拒绝的门禁形状。
  BS 侧那份表另有两条判据在守：`dflc_huff_lens` 末尾的整数 Kraft 自检，
  以及外部裁判 python zlib 读不读得进（表歪了它直接拒）。

判据（硬的，任一不符退出码非 0）：
  1. 生成的表全部 1 <= len <= L 且整数 Kraft Σ 2^(L-len) == 2^L；
  2. 成本 Σ w*len **不小于**暴力最优（小于只能是裁判或枚举写错了）。
★这里**没有**第三条「长度分配对不对」：那与生成器自己的「按权重降序配层」
  是同一条规则，两边同错照样绿 —— 恒真判据不写。

规模上限 n <= 6、L <= 5 是**算力**定的：暴力枚举是 L^n 阶，6^6 已经 4.6 万组，
  再大一档本文件就从「跑几秒」变成「跑几分钟」，进不了门禁名单。

两种跑法：
  `hl_limit_check.py [组数] [种子]`      —— 只判 python 自己那份镜像（开发期的算法自检）。
  `hl_limit_check.py --bs <records.bin> <summary.txt>` —— 判 **BS 侧实际产出的表**：案体把每组
      (n, L, rc, w[6], len[6]) 落成 64 字节定长记录，这里逐条读回来判。
      ★这一模式才是门禁要的那一层：上面镜像那半判的是「这条算法**设计**对不对」，
        它一行 BS 代码都没读过 —— 谁把 `dflc_huff_lens` 的配平循环改坏，镜像照旧全绿。
        BS 侧的记录才带来三条新判据（任一不符退出码非 0）：
        a. BS 给的表合法；b. BS 的成本不小于暴力最优；
        c. **镜像给得出而 BS 说给不出**（rc=BAD 而这条权重 python 能建成表）⇒ 红。
           反过来两边都失败是允许的（启发式配平本就可能不收敛），只记数。
      「与镜像不一致的组数」是**记录不是判据**：两侧同算法但不同语言，
      换层分布只要成本不变就不是缺陷，钉成硬判据会变成「改进一侧就得改裁判」。
      ★这一模式的**成功回执写在文件里**（第三个参数那条路径），stdout 保持安静：
        子进程与案体共用 stdout，裁判一打印就排在案体所有行之前 —— 金标的行序
        会变不可靠（`deflate_raw_check.py` 同一条约定）。案体读不到那个文件就按失败算，
        「没产出」与「产出对」是两回事。
"""
import itertools
import random
import struct
import sys


def kraft_full(lens, max_len):
    if any(L < 1 or L > max_len for L in lens):
        return False
    full = 1 << max_len
    return sum(full >> L for L in lens) == full


def huff_tree(weights):
    """两队列普通 Huffman。平权重先取**内部节点**（队列 B）—— 树尽量浅，
    于是限长配平要动的格数少，比值掉得也少。返回 (排序位的深度, order)。"""
    n = len(weights)
    order = sorted(range(n), key=lambda k: (weights[k], k))
    nw = [weights[k] for k in order]
    c1 = [-1] * (2 * n)
    c2 = [-1] * (2 * n)
    aread, bread, qe = 0, n, n
    for i in range(n - 1):
        pick = []
        for _ in range(2):
            if aread >= n:
                pick.append(bread); bread += 1
            elif bread >= qe:
                pick.append(aread); aread += 1
            elif nw[bread] <= nw[aread]:
                pick.append(bread); bread += 1
            else:
                pick.append(aread); aread += 1
        nid = n + i
        nw.append(nw[pick[0]] + nw[pick[1]])
        c1[nid], c2[nid] = pick[0], pick[1]
        qe = nid + 1
    depth = [0] * (2 * n)
    d = 2 * n - 2                              # 根 = 最后建的那个内部节点
    while d >= 0:
        if c1[d] >= 0:
            depth[c1[d]] = depth[d] + 1
            depth[c2[d]] = depth[d] + 1
        d -= 1
    return [depth[i] for i in range(n)], order


def gen_lengths(weights, max_len):
    """与 BS 的 `dflc_huff_lens` 同一条算法的两次独立实现（那边是 arena 版）。
    返回按输入符号原序的码长表；配平不收敛回 None。"""
    n = len(weights)
    if n < 2:
        return None
    depths, order = huff_tree(weights)
    cnt = [0] * (max_len + 2)
    for i in range(n):
        cnt[min(depths[i], max_len)] += 1
    full = 1 << max_len
    tot = sum(cnt[j] * (full >> j) for j in range(1, max_len + 1))
    mv = 0
    while tot != full and mv < 2 * n + max_len:
        mv += 1
        if tot > full:                          # 超了：最深有货的那层挪一条下去
            j = max_len - 1
            while j >= 1 and cnt[j] == 0:
                j -= 1
            if j < 1:
                return None
            cnt[j] -= 1
            cnt[j + 1] += 1
            tot -= full >> (j + 1)
        else:                                   # 欠了：最深有货的那层挪一条上来
            j = max_len
            while j >= 2 and cnt[j] == 0:
                j -= 1
            if j < 2:
                return None
            cnt[j] -= 1
            cnt[j - 1] += 1
            tot += full >> j
    if tot != full:
        return None
    lens = [0] * n
    p = n - 1                                   # 最重的符号配最短的码（交换论证）
    for j in range(1, max_len + 1):
        for _ in range(cnt[j]):
            if p < 0:
                return None
            lens[order[p]] = j
            p -= 1
    if p != -1:
        return None
    return lens


def brute(weights, max_len):
    """枚举 [1..L]^n 里整数 Kraft 恰为 1 的全部长度分配，取 Σ w*len 最小。"""
    full = 1 << max_len
    best = None
    for lens in itertools.product(range(1, max_len + 1), repeat=len(weights)):
        if sum(full >> L for L in lens) != full:
            continue
        cost = sum(w * L for w, L in zip(weights, lens))
        if best is None or cost < best:
            best = cost
    return best


REC = struct.Struct("<4i6i6i")          # n, L, rc, pad | w[6] | len[6]


def bs_mode(path, sum_path):
    """判 BS 侧 `dflc_huff_lens` 实际产出的表（记录由 deflate_roundtrip 的 G 段落盘）。"""
    try:
        with open(path, "rb") as f:
            blob = f.read()
    except Exception as e:
        print("! 读不到 BS 侧记录 %s: %r" % (path, e))
        return 1
    if len(blob) == 0:
        print("! BS 侧记录是空的（案体没产出，或落盘失败）—— 「没产出」不等于「产出对」")
        return 1
    if len(blob) % REC.size:
        print("! 记录长度 %d 不是 %d 的整数倍：案体写一条记录的长度变了"
              % (len(blob), REC.size))
        return 1
    bad = 0
    both_fail = 0
    drift = 0
    worse = 0
    gap_max = 0
    groups = 0
    for rec in REC.iter_unpack(blob):
        groups += 1
        n, max_len, rc = rec[0], rec[1], rec[2]
        ws = list(rec[4:4 + n]) if 2 <= n <= 6 else None
        got = list(rec[10:10 + n]) if ws else None
        if ws is None:
            print("! 记录非法：n=%d L=%d（案体的记录格式与裁判不同步）" % (n, max_len))
            bad += 1
            continue
        mir = gen_lengths(ws, max_len)
        if rc != 0:
            if mir is not None:
                print("! BS 回 BAD 而镜像建得出：w=%s L=%d" % (ws, max_len))
                bad += 1
            else:
                both_fail += 1
            continue
        if mir is None:
            print("! 镜像建不出而 BS 给了表：裁判与实现的规格不同步 w=%s L=%d" % (ws, max_len))
            bad += 1
            continue
        if not kraft_full(got, max_len):
            print("! BS 的表不合法：w=%s L=%d got=%s" % (ws, max_len, got))
            bad += 1
            continue
        cost = sum(w * L for w, L in zip(ws, got))
        opt = brute(ws, max_len)
        if cost < opt:
            print("! BS 的成本低于暴力最优（裁判或枚举写错了）：w=%s L=%d" % (ws, max_len))
            bad += 1
        elif cost != opt:
            worse += 1
            gap_max = max(gap_max, cost - opt)
        if got != mir:
            drift += 1
    if bad:
        print("hl_limit_check --bs FAIL：判 %d 组，红 %d" % (groups, bad))
        return 1
    line = ("判 %d 组全部合法且成本不小于暴力最优；非最优 %d 组（最大差 %d）、"
            "两侧都建不出 %d 组、与镜像分配不同 %d 组 —— 后三个数是记录不是判据"
            % (groups, worse, gap_max, both_fail, drift))
    try:
        # ★必须显式 UTF-8 + 原样换行：Windows 的默认文本编码是 CP936（GBK），写出来的
        #   中文小结与 UTF-8 金标对不上（deflate_roundtrip 在 Windows 上整行乱码，2026-12-20）。
        with open(sum_path, "w", encoding="utf-8", newline="") as f:
            f.write(line)          # ★不带结尾换行：案体那行是自己补换行的
    except Exception as e:
        print("! 小结写不出去 %s: %r" % (sum_path, e))
        return 1
    return 0


def main():
    if len(sys.argv) >= 2 and sys.argv[1] == "--bs":
        if len(sys.argv) != 4:
            print("! 用法: hl_limit_check.py --bs <records.bin> <summary.txt>")
            return 2
        return bs_mode(sys.argv[2], sys.argv[3])
    groups = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    rng = random.Random(int(sys.argv[2]) if len(sys.argv) > 2 else 20261031)
    invalid = 0
    worse = 0
    fired = 0
    gap_sum = 0
    gap_max = 0
    for _ in range(groups):
        n = rng.randint(2, 6)
        max_len = rng.randint(2, 5)
        while (1 << max_len) < n:               # L >= ceil(log2 n)，否则本来就无解
            max_len += 1
        weights = [rng.randint(1, 400) if rng.random() < .5 else rng.randint(1, 20)
                   for _ in range(n)]
        got = gen_lengths(weights, max_len)
        if got is None or not kraft_full(got, max_len):
            invalid += 1
            print("! 表不合法：w=%s L=%d got=%s" % (weights, max_len, got))
            continue
        depths, _ = huff_tree(weights)
        if max(depths) > max_len:
            fired += 1
        cost = sum(w * L for w, L in zip(weights, got))
        opt = brute(weights, max_len)
        if cost < opt:
            invalid += 1
            print("! 成本低于暴力最优（裁判或枚举写错了）：w=%s L=%d" % (weights, max_len))
        elif cost != opt:
            worse += 1
            gap_sum += cost - opt
            gap_max = max(gap_max, cost - opt)
    if invalid:
        print("hl_limit_check FAIL：判 %d 组，非法 %d" % (groups, invalid))
        return 1
    print("hl_limit_check ok：判 %d 组全部合法（超长触发 %d 组）；"
          "非最优 %d 组，累计差 %d，最大差 %d —— 后三个数是记录不是判据"
          % (groups, fired, worse, gap_sum, gap_max))
    return 0


if __name__ == "__main__":
    sys.exit(main())
