#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""STEP/CAD 三角网格诊断（纯标准库，无 numpy）。

判据与 L4-domain/cad/hub_step_mesh.bs 的 hub_step_mesh_check 对齐，并额外
提供重复面、共面重叠、自交（穿模）与连通分量：
  - boundary_edges：只被 1 个三角形用到的边 = 悬垂/开放边；
  - nonmanifold_edges：被 >2 个三角形用到的边；
  - flipped_edges：两个三角形同向经过同一条边 = 法向不一致；
  - duplicate_tris：顶点集合完全相同；
  - degenerate_tris：焊接后顶点索引重复（零面积）；
  - components：并查集连通分量；
  - self_intersections / coplanar_overlaps：空间哈希 + 三角形相交
    （严格内部穿越；共面重叠用 2D 多边形裁剪面积）。

所有函数只吃三角形列表（每个三角形 3 个 (x,y,z)），不依赖文件系统。
"""
import math
import struct
from collections import defaultdict


def load_stl(path):
    with open(path, "rb") as f:
        data = f.read()
    if len(data) >= 84:
        n = struct.unpack("<I", data[80:84])[0]
        if 84 + n * 50 == len(data):
            tris = []
            off = 84
            for _ in range(n):
                vals = struct.unpack("<12fH", data[off:off + 50])
                tris.append((tuple(vals[3:6]), tuple(vals[6:9]), tuple(vals[9:12])))
                off += 50
            return tris
    # ASCII
    tris = []
    cur = []
    for line in data.decode("utf-8", "replace").splitlines():
        s = line.strip().split()
        if len(s) == 4 and s[0] == "vertex":
            cur.append((float(s[1]), float(s[2]), float(s[3])))
            if len(cur) == 3:
                tris.append(tuple(cur))
                cur = []
    return tris


def load_obj(path):
    vs = []
    tris = []
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            s = line.split()
            if not s:
                continue
            if s[0] == "v" and len(s) >= 4:
                vs.append((float(s[1]), float(s[2]), float(s[3])))
            elif s[0] == "f" and len(s) >= 4:
                idx = [int(t.split("/")[0]) - 1 for t in s[1:4]]
                if min(idx) >= 0:
                    tris.append((vs[idx[0]], vs[idx[1]], vs[idx[2]]))
    return tris


def load_mesh(path):
    if path.lower().endswith(".obj"):
        return load_obj(path)
    return load_stl(path)


def weld(tris, decimals=5):
    """按坐标量化合并顶点，返回 (verts, faces)。"""
    q = round  # local alias
    keys = {}
    verts = []
    faces = []
    for t in tris:
        tri = []
        for p in t:
            key = (round(p[0], decimals), round(p[1], decimals), round(p[2], decimals))
            i = keys.get(key)
            if i is None:
                i = len(verts)
                keys[key] = i
                verts.append(p)
            tri.append(i)
        faces.append(tuple(tri))
    return verts, faces


def signed_volume(tris):
    v = 0.0
    for a, b, c in tris:
        v += (a[0] * (b[1] * c[2] - b[2] * c[1])
              - a[1] * (b[0] * c[2] - b[2] * c[0])
              + a[2] * (b[0] * c[1] - b[1] * c[0]))
    return v / 6.0


def _edge_key(a, b):
    return (a, b) if a < b else (b, a)


def _components(faces):
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for f in faces:
        union(f[0], f[1])
        union(f[1], f[2])
    roots = set()
    for v in parent:
        roots.add(find(v))
    return len(roots)


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _norm(a):
    return math.sqrt(_dot(a, a))


def _seg_tri_strict(a, b, t0, t1, t2, eps=1e-8):
    d = _sub(b, a)
    e1 = _sub(t1, t0)
    e2 = _sub(t2, t0)
    p = _cross(d, e2)
    det = _dot(e1, p)
    if abs(det) < eps:
        return False
    inv = 1.0 / det
    tv = _sub(a, t0)
    u = _dot(tv, p) * inv
    if u <= eps or u >= 1 - eps:
        return False
    q = _cross(tv, e1)
    v = _dot(d, q) * inv
    if v <= eps or u + v >= 1 - eps:
        return False
    t = _dot(e2, q) * inv
    return eps < t < 1 - eps


def _clip_poly(subject, clip):
    def inside(p, a, b):
        return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) >= -1e-9

    def inter(s, e, a, b):
        dc = (b[0] - a[0], b[1] - a[1])
        dp = (e[0] - s[0], e[1] - s[1])
        den = dp[0] * dc[1] - dp[1] * dc[0]
        if abs(den) < 1e-12:
            return s
        num = (a[0] - s[0]) * dc[1] - (a[1] - s[1]) * dc[0]
        t = num / den
        return (s[0] + t * dp[0], s[1] + t * dp[1])

    out = list(subject)
    for i in range(3):
        a = clip[i]
        b = clip[(i + 1) % 3]
        inp = out
        out = []
        if not inp:
            break
        s = inp[-1]
        for e in inp:
            if inside(e, a, b):
                if not inside(s, a, b):
                    out.append(inter(s, e, a, b))
                out.append(e)
            elif inside(s, a, b):
                out.append(inter(s, e, a, b))
            s = e
    return out


def _poly_area2(p):
    return abs(sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1]
                   for i in range(len(p)))) * 0.5


def _coplanar_area(t1, t2, n):
    ax = 0
    if abs(n[1]) > abs(n[ax]):
        ax = 1
    if abs(n[2]) > abs(n[ax]):
        ax = 2

    def proj(p):
        if ax == 0:
            return (p[1], p[2])
        if ax == 1:
            return (p[0], p[2])
        return (p[0], p[1])

    P = [proj(x) for x in t1]
    Q = [proj(x) for x in t2]
    if (Q[1][0] - Q[0][0]) * (Q[2][1] - Q[0][1]) - (Q[1][1] - Q[0][1]) * (Q[2][0] - Q[0][0]) < 0:
        Q = [Q[0], Q[2], Q[1]]
    poly = _clip_poly(P, Q)
    if len(poly) < 3:
        return 0.0
    return _poly_area2(poly)


def _tri_proper(t1, t2):
    """返回 (cross, coplanar_overlap_area)；顶点/边接触不算。"""
    p1, p2, p3 = t1
    q1, q2, q3 = t2
    n1 = _cross(_sub(p2, p1), _sub(p3, p1))
    n2 = _cross(_sub(q2, q1), _sub(q3, q1))
    l1 = _norm(n1)
    l2 = _norm(n2)
    if l1 < 1e-8 or l2 < 1e-8:
        return False, 0.0
    n1 = (n1[0] / l1, n1[1] / l1, n1[2] / l1)
    n2 = (n2[0] / l2, n2[1] / l2, n2[2] / l2)
    dq = [_dot(n1, _sub(q, p1)) for q in (q1, q2, q3)]
    dp = [_dot(n2, _sub(p, q1)) for p in (p1, p2, p3)]
    if all(x > 1e-8 for x in dq) or all(x < -1e-8 for x in dq):
        return False, 0.0
    if all(x > 1e-8 for x in dp) or all(x < -1e-8 for x in dp):
        return False, 0.0
    for a, b in ((p1, p2), (p2, p3), (p3, p1)):
        if _seg_tri_strict(a, b, q1, q2, q3):
            return True, 0.0
    for a, b in ((q1, q2), (q2, q3), (q3, q1)):
        if _seg_tri_strict(a, b, p1, p2, p3):
            return True, 0.0
    if abs(_dot(n1, n2)) > 1 - 1e-5 and abs(_dot(n1, _sub(q1, p1))) < 1e-6:
        area = _coplanar_area(t1, t2, n1)
        if area > 1e-7:
            return False, area
    return False, 0.0


def self_intersections(tris, limit=1200, max_hits=40):
    n = len(tris)
    if n > limit:
        return "skipped", []
    if n == 0:
        return 0, []
    lo = [min(p[0] for t in tris for p in t),
          min(p[1] for t in tris for p in t),
          min(p[2] for t in tris for p in t)]
    hi = [max(p[0] for t in tris for p in t),
          max(p[1] for t in tris for p in t),
          max(p[2] for t in tris for p in t)]
    size = max(hi[i] - lo[i] for i in range(3))
    if size < 1e-9:
        return 0, []
    cell = size / 24.0
    grid = defaultdict(list)
    for i, t in enumerate(tris):
        mn = [min(p[k] for p in t) for k in range(3)]
        mx = [max(p[k] for p in t) for k in range(3)]
        c0 = [int(math.floor((mn[k] - lo[k]) / cell)) for k in range(3)]
        c1 = [int(math.floor((mx[k] - lo[k]) / cell)) for k in range(3)]
        for x in range(c0[0], c1[0] + 1):
            for y in range(c0[1], c1[1] + 1):
                for z in range(c0[2], c1[2] + 1):
                    grid[(x, y, z)].append(i)
    # 预计算每三角形量化顶点集合，避免在 pair 循环里反复构造。
    vkeys = [set(tuple(round(c, 5) for c in p) for p in t) for t in tris]
    pairs = set()
    for ids in grid.values():
        for a in range(len(ids)):
            for b in range(a + 1, len(ids)):
                i, j = ids[a], ids[b]
                key = (i, j) if i < j else (j, i)
                if key in pairs:
                    continue
                if len(vkeys[i] & vkeys[j]) >= 2:
                    continue
                pairs.add(key)
    crosses = []
    overlaps = []
    for i, j in sorted(pairs):
        cross, area = _tri_proper(tris[i], tris[j])
        if cross:
            crosses.append([i, j])
        elif area > 0:
            overlaps.append([i, j, round(area, 6)])
        if len(crosses) >= max_hits or len(overlaps) >= max_hits:
            break
    return len(crosses), overlaps


def analyze(tris, weld_decimals=5, self_intersect=True, tri_limit=1200):
    verts, faces = weld(tris, weld_decimals)
    areas = []
    degenerate = 0
    for f in faces:
        if f[0] == f[1] or f[1] == f[2] or f[2] == f[0]:
            degenerate += 1
    edges = defaultdict(list)
    for ti, f in enumerate(faces):
        for k in range(3):
            a, b = f[k], f[(k + 1) % 3]
            if a == b:
                continue
            key = _edge_key(a, b)
            edges[key].append((ti, 1 if a < b else -1))
    boundary = 0
    nonmanifold = 0
    flipped = 0
    for inc in edges.values():
        if len(inc) == 1:
            boundary += 1
        elif len(inc) > 2:
            nonmanifold += 1
        elif len(inc) == 2:
            if inc[0][1] == inc[1][1]:
                flipped += 1
    seen = {}
    dup = 0
    for f in faces:
        key = tuple(sorted(f))
        if key in seen:
            dup += 1
        else:
            seen[key] = 1
    mn = [min(p[k] for t in tris for p in t) for k in range(3)]
    mx = [max(p[k] for t in tris for p in t) for k in range(3)]
    rep = {
        "triangles": len(tris),
        "verts": len(verts),
        "boundary_edges": boundary,
        "nonmanifold_edges": nonmanifold,
        "flipped_edges": flipped,
        "duplicate_tris": dup,
        "degenerate_tris": degenerate,
        "components": _components(faces) if faces else 0,
        "volume": signed_volume(tris),
        "bbox_min": [round(x, 6) for x in mn],
        "bbox_max": [round(x, 6) for x in mx],
        "self_intersections": 0,
        "coplanar_overlaps": 0,
    }
    if self_intersect:
        hits, overlaps = self_intersections(tris, limit=tri_limit)
        if hits == "skipped":
            rep["self_intersections"] = "skipped"
            rep["coplanar_overlaps"] = "skipped"
        else:
            rep["self_intersections"] = hits
            rep["coplanar_overlaps"] = len(overlaps)
            rep["overlap_sample"] = overlaps[:5]
    return rep
