#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""STEP/CAD 几何内核基准测试台（配置驱动，跨平台，无 env）。

目标：把「逐特征多视角 + 退化输入 + 布尔矩阵 + STEP 语料 + roundtrip」
固化成一份可复核的基准，给后续改进提供回归红线与能力边界。

规则（与 config/paths.conf 一致）：
  - 项目根由本文件向上找 config/paths.conf；不使用环境变量；
  - 不硬编码绝对路径；输出落 config/paths.conf 的 TEMP_DIR（默认 .temp）；
  - 服务清单/语料/开关/视图来自 config/cad_suite.json（--config 可覆盖）；
  - 二进制后缀按 os.name 判定（Windows .exe，其它不加）。

用法：
  python3 tests/tools/cad_suite.py --fast                 # 只做 build/evaluate/STL 诊断
  python3 tests/tools/cad_suite.py --render               # 额外渲染多视角 PNG
  python3 tests/tools/cad_suite.py --only bool --render   # 只跑匹配的用例
  python3 tests/tools/cad_suite.py --update-baseline      # 重写 tests/data/cad_suite_baseline.json
  python3 tests/tools/cad_suite.py --gate                 # 与 baseline 比，回归判红

退出码：0 = 无回归；1 = 有回归/崩溃；2 = 配置或环境问题。
"""
import argparse
import glob
import json
import math
import os
import queue
import subprocess
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cad_mesh_diag  # noqa: E402


# ---------------------------------------------------------------- 基础定位
def project_root():
    d = os.path.dirname(os.path.abspath(__file__))
    while True:
        if os.path.isfile(os.path.join(d, "config", "paths.conf")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            raise SystemExit("!! 找不到 config/paths.conf")
        d = parent


ROOT = project_root()
EXE = ".exe" if os.name == "nt" else ""


def conf_value(key, default):
    """读 config/paths.conf 的 KEY=VALUE（不 export、不用 env）。"""
    try:
        with open(os.path.join(ROOT, "config", "paths.conf"), "r", encoding="utf-8") as f:
            for line in f:
                s = line.strip()
                if not s or s.startswith("#") or "=" not in s:
                    continue
                k, v = s.split("=", 1)
                if k.strip() == key:
                    return v.strip() or default
    except OSError:
        pass
    return default


TEMP_ROOT = os.path.join(ROOT, conf_value("TEMP_DIR", ".temp"))


# ---------------------------------------------------------------- MCP 客户端
class Mcp:
    def __init__(self, exe, cwd, config_rel):
        self.p = subprocess.Popen(
            [exe, "--config", config_rel], cwd=cwd,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
            errors="replace", bufsize=1)
        self.q = queue.Queue()
        self.rid = 0
        threading.Thread(target=self._reader, daemon=True).start()
        self.init()

    def _reader(self):
        try:
            for line in self.proc_stdout():
                self.q.put(line)
        finally:
            self.q.put(None)

    def proc_stdout(self):
        return self.p.stdout

    def recv(self, timeout):
        try:
            return self.q.get(timeout=timeout)
        except queue.Empty:
            return None

    def request(self, method, params, timeout=90):
        self.rid += 1
        rid = self.rid
        self.p.stdin.write(json.dumps(
            {"jsonrpc": "2.0", "id": rid, "method": method, "params": params},
            ensure_ascii=False) + "\n")
        self.p.stdin.flush()
        end = time.time() + timeout
        while time.time() < end:
            line = self.recv(max(0.1, end - time.time()))
            if line is None:
                raise RuntimeError("server closed stdout")
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r.get("id") == rid:
                return r
            # 非标准 JSON（如 Infinity）会让服务端回 id:null 的 parse error；
            # 它无法按 id 关联，按当前请求的失败回执处理，不要让调用方等到超时。
            if r.get("id") is None and "error" in r:
                return r
        raise RuntimeError("timeout %s" % method)

    def init(self):
        r = self.request("initialize", {}, 30)
        self.info = (r.get("result") or {})

    def tool(self, name, args, timeout=90):
        r = self.request("tools/call", {"name": name, "arguments": args}, timeout)
        if "result" not in r and r.get("error"):
            msg = str((r.get("error") or {}).get("message", ""))[:300]
            return {"ok": False, "error": "JSON-RPC error: " + msg}, True
        c = (r.get("result") or {})
        txt = "".join(b.get("text", "") for b in c.get("content", []))
        is_err = bool(c.get("isError"))
        try:
            obj = json.loads(txt)
        except Exception:
            obj = {"ok": False, "error": txt[:300]}
        return obj, is_err

    def alive(self):
        return self.p.poll() is None

    def close(self):
        try:
            self.p.kill()
        except Exception:
            pass


class Pool:
    """按服务名懒启动/重启；cad 与 step 用例都走 gbcadmcp（step_* 工具）。"""

    def __init__(self, cfg):
        self.cfg = cfg
        self.clients = {}
        self.started = set()
        self.restarts = 0

    def get(self, name):
        c = self.clients.get(name)
        if c is None or not c.alive():
            if name in self.started:
                self.restarts += 1
            exe = os.path.join(ROOT, self.cfg.get("binary_dir", "bin"), name + EXE)
            c = Mcp(exe, ROOT, self.cfg.get("mcp_config", "config/mcp.json"))
            self.clients[name] = c
            self.started.add(name)
        return c

    def close(self):
        for c in self.clients.values():
            c.close()


# ---------------------------------------------------------------- JSON 特征
def rect(x0, y0, x1, y1, z=0.0):
    return [[x0, y0, z], [x1, y0, z], [x1, y1, z], [x0, y1, z]]


def circle(cx, cy, r, n=32, z=0.0):
    return [[cx + r * math.cos(2 * math.pi * i / n),
             cy + r * math.sin(2 * math.pi * i / n), z] for i in range(n)]


def slot(cx, cy, L, W, n=16):
    """长圆孔（stadium）轮廓：左端走外侧半圆，右端走外侧半圆。"""
    r = W / 2.0
    pts = []
    for i in range(n):
        a = math.pi / 2 + math.pi * i / n
        pts.append([cx - L / 2 + r * math.cos(a), cy + r * math.sin(a), 0])
    for i in range(n):
        a = -math.pi / 2 + math.pi * i / n
        pts.append([cx + L / 2 + r * math.cos(a), cy + r * math.sin(a), 0])
    return pts


def xzrect(x0, z0, x1, z1, y=0.0):
    return [[x0, y, z0], [x1, y, z0], [x1, y, z1], [x0, y, z1]]


def ext(prof, dx=0.0, dy=0.0, dz=10.0, holes=None):
    f = {"type": "extrude", "profile": prof, "dz": dz}
    if dx:
        f["dx"] = dx
    if dy:
        f["dy"] = dy
    if holes:
        f["holes"] = holes
    return f


def rev(prof, axis="z", angle=None, seg=40):
    f = {"type": "revolve", "profile": prof, "axis": axis, "segments": seg}
    if angle is not None:
        f["angle"] = angle
    return f


def swp(prof, path):
    return {"type": "sweep", "profile": prof, "path": path}


def shell(t):
    return {"type": "shell", "thickness": t}


def cham(s):
    return {"type": "chamfer", "size": s}


def fil(s):
    return {"type": "fillet", "size": s}


def boolean(op, a=None, b=None, operands=None):
    f = {"type": "boolean", "op": op}
    if operands is not None:
        f["operands"] = operands
    else:
        f["a"] = a
        f["b"] = b
    return f


def tree(features, name="T", transform=None):
    body = {"name": "B", "features": features}
    part = {"name": "P", "bodies": [body]}
    if transform:
        part["transform"] = transform
    return {"name": name, "parts": [part]}


# ---------------------------------------------------------------- 用例生成
def build_cases(cfg):
    groups = cfg.get("groups", {})
    out = []

    def add(cid, kind, **kw):
        rec = {"id": cid, "kind": kind}
        rec.update(kw)
        out.append(rec)

    # 1) 挤出：凸/凹/圆/椭圆/剪切/退化
    if groups.get("extrude", True):
        profs = {
            "rect": rect(0, 0, 20, 12),
            "triangle": [[0, 0, 0], [20, 0, 0], [10, 14, 0]],
            "L": [[0, 0, 0], [20, 0, 0], [20, 6, 0], [8, 6, 0], [8, 12, 0], [0, 12, 0]],
            "U": [[0, 0, 0], [20, 0, 0], [20, 12, 0], [16, 12, 0], [16, 4, 0],
                  [4, 4, 0], [4, 12, 0], [0, 12, 0]],
            "star": [[10 + (10 if i % 2 == 0 else 4.5) * math.cos(-math.pi / 2 + i * math.pi / 5),
                      10 + (10 if i % 2 == 0 else 4.5) * math.sin(-math.pi / 2 + i * math.pi / 5), 0]
                     for i in range(10)],
            "circle32": circle(0, 0, 10, 32),
            "circle8": circle(0, 0, 10, 8),
            "ellipse": [[14 * math.cos(2 * math.pi * i / 40), 8 * math.sin(2 * math.pi * i / 40), 0]
                        for i in range(40)],
        }
        for pn, prof in profs.items():
            add("extrude.%s.dz8" % pn, "cad", tree=tree([ext(prof, dz=8)]), expect="ok")
        add("extrude.rect.shear", "cad", tree=tree([ext(rect(0, 0, 20, 12), dx=4, dy=3, dz=8)]), expect="ok")
        add("extrude.rect.dz0", "cad", tree=tree([ext(rect(0, 0, 20, 12), dz=0)]), expect="reject")
        add("extrude.rect.dzneg", "cad", tree=tree([ext(rect(0, 0, 20, 12), dz=-8)]), expect="ok")
        add("extrude.missing.profile", "cad", tree=tree([{"type": "extrude", "dz": 8}]), expect="reject")
        add("extrude.profile2pt", "cad", tree=tree([ext([[0, 0, 0], [1, 1, 0]], dz=8)]), expect="reject")
        add("extrude.circle.r0", "cad", tree=tree([ext(circle(0, 0, 0, 16), dz=8)]), expect="reject")
        add("extrude.circle.rneg", "cad", tree=tree([{"type": "extrude", "profile": {"type": "circle", "r": -5, "segments": 16}, "dz": 8}]), expect="reject")

    # 2) 旋转：整周/部分/轴/退化
    if groups.get("revolve", True):
        tube = xzrect(6, 0, 14, 10)
        solid = xzrect(0, 0, 10, 12)
        cone = [[0, 0, 0], [10, 0, 0], [0, 0, 14]]
        torus = [[8 + 2 * math.cos(2 * math.pi * i / 16), 0,
                  6 + 2 * math.sin(2 * math.pi * i / 16)] for i in range(16)]
        add("revolve.tube.full", "cad", tree=tree([rev(tube, seg=40)]), expect="ok")
        add("revolve.solid.full", "cad", tree=tree([rev(solid, seg=40)]), expect="ok")
        add("revolve.tube.half", "cad", tree=tree([rev(tube, angle=math.pi, seg=24)]), expect="ok")
        add("revolve.tube.quarter", "cad", tree=tree([rev(tube, angle=math.pi / 2, seg=16)]), expect="ok")
        add("revolve.tube.270", "cad", tree=tree([rev(tube, angle=math.pi * 1.5, seg=24)]), expect="ok")
        add("revolve.cone", "cad", tree=tree([rev(cone, seg=32)]), expect="ok")
        add("revolve.torus", "cad", tree=tree([rev(torus, seg=32)]), expect="ok")
        add("revolve.xaxis", "cad", tree=tree([rev(xzrect(2, 0, 6, 8), axis="x", seg=24)]), expect="ok")
        add("revolve.yaxis", "cad", tree=tree([rev([[0, 2, 0], [0, 6, 0], [0, 6, 8], [0, 2, 8]], axis="y", seg=24)]), expect="ok")
        add("revolve.seg3", "cad", tree=tree([rev(solid, seg=3)]), expect="ok")
        add("revolve.angle0", "cad", tree=tree([rev(tube, angle=0, seg=16)]), expect="reject")
        add("revolve.crossaxis", "cad", tree=tree([rev([[-5, 0, 0], [5, 0, 0], [5, 0, 10], [-5, 0, 10]], seg=16)]),
            expect="reject")
        add("revolve.flat.full", "cad", tree=tree([rev([[0, 0, 0], [10, 0, 0], [0, 10, 0]], seg=16)]),
            expect="reject")

    # 3) 扫掠：直/折/U/斜/螺旋/闭合/回折/凹轮廓
    if groups.get("sweep", True):
        sq = rect(-2, -2, 2, 2)
        lprof = [[0, 0, 0], [6, 0, 0], [6, 2, 0], [2, 2, 0], [2, 6, 0], [0, 6, 0]]
        add("sweep.straight", "cad", tree=tree([swp(sq, [[0, 0, 0], [0, 0, 11]])]), expect="ok")
        add("sweep.bent90", "cad", tree=tree([swp(sq, [[0, 0, 0], [0, 0, 8], [10, 0, 8]])]), expect="ok")
        add("sweep.bent45", "cad", tree=tree([swp(sq, [[0, 0, 0], [0, 0, 8], [7, 0, 15]])]), expect="ok")
        add("sweep.u", "cad", tree=tree([swp(sq, [[0, 0, 0], [0, 0, 10], [10, 0, 10], [10, 0, 0]])]), expect="ok")
        add("sweep.diag", "cad", tree=tree([swp(sq, [[0, 0, 0], [8, 6, 10]])]), expect="ok")
        add("sweep.spiral", "cad", tree=tree([swp(sq, [[0, 0, 0], [0, 0, 6], [5, 0, 9], [10, 0, 9], [12, 0, 4]])]),
            expect="ok")
        add("sweep.loop", "cad", tree=tree([swp(sq, [[0, 0, 0], [8, 0, 0], [8, 8, 0], [0, 8, 0], [0, 0, 0]])]),
            expect="ok")
        add("sweep.Lprofile", "cad", tree=tree([swp(lprof, [[0, 0, 0], [0, 0, 12]])]), expect="ok")
        add("sweep.reverse180", "cad", tree=tree([swp(sq, [[0, 0, 0], [0, 0, 8], [0, 0, 0]])]), expect="ok")
        add("sweep.path1pt", "cad", tree=tree([swp(sq, [[0, 0, 0]])]), expect="reject")
        add("sweep.dup.path", "cad", tree=tree([swp(sq, [[0, 0, 0], [0, 0, 0], [0, 0, 8]])]), expect="reject")

    # 4) 薄壁：盒/柱/L/圆角盒/过厚
    if groups.get("shell", True):
        add("shell.box.t1", "cad", tree=tree([ext(rect(0, 0, 20, 12), dz=8), shell(1)]), expect="ok")
        add("shell.box.t2", "cad", tree=tree([ext(rect(0, 0, 20, 12), dz=8), shell(2)]), expect="ok")
        add("shell.cyl.t1_5", "cad", tree=tree([ext(circle(0, 0, 10, 32), dz=20), shell(1.5)]), expect="ok")
        add("shell.L.t1", "cad", tree=tree([ext([[0, 0, 0], [20, 0, 0], [20, 6, 0], [8, 6, 0], [8, 12, 0], [0, 12, 0]], dz=8),
                                           shell(1)]), expect="ok")
        add("shell.filletbox.t1", "cad", tree=tree([ext(rect(0, 0, 20, 12), dz=8), fil(1.5), shell(1)]), expect="ok")
        add("shell.too_thick", "cad", tree=tree([ext(rect(0, 0, 20, 12), dz=8), shell(5)]), expect="reject")

    # 5) 倒角/圆角：盒 + 非盒（应明确拒绝）
    if groups.get("chamfer_fillet", True):
        add("chamfer.box.s1", "cad", tree=tree([ext(rect(0, 0, 20, 12), dz=8), cham(1)]), expect="ok")
        add("chamfer.box.s2", "cad", tree=tree([ext(rect(0, 0, 20, 12), dz=8), cham(2)]), expect="ok")
        add("chamfer.box.nearlimit", "cad", tree=tree([ext(rect(0, 0, 20, 12), dz=8), cham(3.9)]), expect="ok")
        add("fillet.box.s1", "cad", tree=tree([ext(rect(0, 0, 20, 12), dz=8), fil(1)]), expect="ok")
        add("fillet.box.s2", "cad", tree=tree([ext(rect(0, 0, 20, 12), dz=8), fil(2)]), expect="ok")
        add("fillet.cyl.reject", "cad", tree=tree([ext(circle(0, 0, 10, 32), dz=12), fil(1.5)]), expect="reject")
        add("chamfer.cyl.reject", "cad", tree=tree([ext(circle(0, 0, 10, 32), dz=12), cham(1.5)]), expect="reject")

    # 6) 布尔矩阵：4 个独立特征两两 × 3 算子
    if groups.get("boolean_matrix", True):
        feats = {
            "extrude": ext(rect(0, 0, 12, 10), dz=8),
            "revolve": rev(xzrect(5, 0.7, 9, 8.7), seg=16),
            "sweep": swp(rect(-3, -3, 3, 3), [[8, 5, 0.4], [8, 5, 10.4]]),
            "cylinder": ext(circle(0, 0, 8, 36), dz=10),
        }
        names = list(feats.keys())
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                for op in ("union", "difference", "intersection"):
                    add("bool.%s.%s.%s" % (names[i], names[j], op), "cad",
                        tree=tree([boolean(op, feats[names[i]], feats[names[j]])]), expect="ok")

    # 7) 布尔边界：不相交/共面/包含/嵌套/n 元/自布尔/曲面
    if groups.get("boolean_edges", True):
        a = ext(rect(0, 0, 10, 10), dz=10)
        b = ext(rect(4, 4, 14, 14), dz=10)
        add("edge.union.overlap", "cad", tree=tree([boolean("union", a, b)]), expect="ok")
        add("edge.diff.overlap", "cad", tree=tree([boolean("difference", a, b)]), expect="ok")
        add("edge.inter.overlap", "cad", tree=tree([boolean("intersection", a, b)]), expect="ok")
        add("edge.union.touch_face", "cad", tree=tree([boolean("union", ext(rect(0, 0, 10, 10), dz=10),
                                                              ext(rect(10, 0, 20, 10), dz=10))]), expect="ok")
        add("edge.union.touch_edge", "cad", tree=tree([boolean("union", ext(rect(0, 0, 10, 10), dz=10),
                                                              ext(rect(10, 10, 20, 20), dz=10))]), expect="ok")
        add("edge.union.disjoint", "cad", tree=tree([boolean("union", ext(rect(0, 0, 10, 10), dz=10),
                                                              ext(rect(30, 30, 40, 40), dz=10))]), expect="ok")
        add("edge.diff.contained", "cad", tree=tree([boolean("difference", ext(rect(4, 4, 6, 6), dz=4),
                                                              ext(rect(0, 0, 20, 20), dz=20))]), expect="reject")
        add("edge.nested", "cad", tree=tree([boolean("union",
                                                      boolean("difference", ext(rect(0, 0, 20, 12), dz=8),
                                                              ext(rect(8, 4, 12, 8), dz=10)),
                                                      ext(rect(9, 5, 11, 7), dz=14))]), expect="ok")
        add("edge.nary3", "cad", tree=tree([boolean("union", operands=[
            ext(rect(0, 0, 8, 8), dz=8), ext(rect(6, 0, 14, 8), dz=8),
            ext(rect(3, 6, 11, 14), dz=8)])]), expect="ok")
        add("edge.nary5", "cad", tree=tree([boolean("union", operands=[
            ext(rect(0, 0, 6, 6), dz=6), ext(rect(4, 0, 10, 6), dz=6),
            ext(rect(2, 4, 8, 10), dz=6), ext(rect(6, 6, 12, 12), dz=6),
            ext(rect(8, 2, 14, 8), dz=6)])]), expect="ok")
        add("edge.self.union", "cad", tree=tree([boolean("union", a, a)]), expect="ok")
        add("edge.self.inter", "cad", tree=tree([boolean("intersection", a, a)]), expect="ok")
        add("edge.self.diff", "cad", tree=tree([boolean("difference", a, a)]), expect="reject")

    # 8) 曲面布尔
    if groups.get("curved_boolean", True):
        cyl = ext(circle(0, 0, 10, 40), dz=12)
        box = ext(rect(-3, -3, 3, 3), dz=16)
        add("curved.cyl.diff.box", "cad", tree=tree([boolean("difference", cyl, box)]), expect="ok")
        add("curved.cyl.union.box", "cad", tree=tree([boolean("union", ext(circle(0, 0, 10, 40), dz=12),
                                                              ext(rect(6, -3, 16, 3), dz=8))]), expect="ok")
        add("curved.cyl.union.cyl", "cad", tree=tree([boolean("union", ext(circle(0, 0, 8, 36), dz=10),
                                                              ext(circle(10, 0, 8, 36), dz=10))]), expect="ok")
        add("curved.cyl.diff.cyl", "cad", tree=tree([boolean("difference", ext(circle(0, 0, 10, 40), dz=12),
                                                              ext(circle(6, 0, 5, 28), dz=14))]), expect="ok")
        add("curved.tube.union.box", "cad", tree=tree([boolean("union", rev(xzrect(5, 0, 11, 10), seg=40),
                                                              ext(rect(8, -3, 16, 3), dz=8))]), expect="ok")
        add("curved.coax.union", "cad", tree=tree([boolean("union", rev(xzrect(6, 6, 10, 28), seg=40),
                                                              rev(xzrect(0, 24, 13, 28), seg=40))]), expect="ok")

    # 9) 变换/装配
    if groups.get("transforms", True):
        add("transform.rot.z", "cad", tree=tree([ext(rect(0, 0, 20, 10), dz=6)], transform={"rotate": [0, 0, 0.5236]}),
            expect="ok")
        add("transform.rot.x90", "cad", tree=tree([ext(rect(0, 0, 20, 10), dz=6)], transform={"rotate": [1.5708, 0, 0]}),
            expect="ok")
        add("transform.rot.y180", "cad", tree=tree([ext(rect(0, 0, 20, 10), dz=6)], transform={"rotate": [0, 3.14159265, 0]}),
            expect="ok")
        add("transform.scale", "cad", tree=tree([ext(rect(0, 0, 10, 10), dz=10)], transform={"scale": [2, 1, 0.5]}),
            expect="ok")
        add("transform.negscale", "cad", tree=tree([ext(rect(0, 0, 10, 10), dz=10)], transform={"scale": [-1, 1, 1]}),
            expect="ok")
        add("transform.translate", "cad", tree=tree([ext(rect(0, 0, 10, 10), dz=10)], transform={"translate": [30, 0, 0]}),
            expect="ok")
        add("assembly.two", "cad", tree={"name": "Asm", "parts": [
            {"name": "P1", "bodies": [{"name": "B", "features": [ext(rect(0, 0, 10, 10), dz=10)]}]},
            {"name": "P2", "transform": {"translate": [20, 0, 0]},
             "bodies": [{"name": "B", "features": [ext(circle(0, 0, 5, 24), dz=14)]}]}]}, expect="ok")
        add("assembly.nested", "cad", tree={"name": "Root", "parts": [
            {"name": "P1", "bodies": [{"name": "B", "features": [ext(rect(0, 0, 10, 10), dz=10)]}]}],
            "assemblies": [{"name": "Sub", "parts": [
                {"name": "P2", "transform": {"translate": [20, 0, 0]},
                 "bodies": [{"name": "B", "features": [ext(circle(0, 0, 5, 24), dz=14)]}]}]}]}, expect="ok")

    # 10) 特征序列
    if groups.get("sequences", True):
        add("seq.extrude.fillet.shell", "cad", tree=tree([ext(rect(0, 0, 20, 12), dz=8), fil(1.5), shell(1)]),
            expect="ok")
        add("seq.extrude.shell.fillet", "cad", tree=tree([ext(rect(0, 0, 20, 12), dz=8), shell(1), fil(0.8)]),
            expect="reject")
        add("seq.extrude.chamfer.bool", "cad", tree=tree([ext(rect(0, 0, 24, 16), dz=10), cham(1.5)]), expect="ok")
        add("seq.bool.shell", "cad", tree=tree([boolean("difference", ext(rect(0, 0, 20, 12), dz=8),
                                                         ext(rect(8, 4, 12, 8), dz=10)), shell(1)]), expect="ok")

    # 11) 尺度（mm / m / µm）
    if groups.get("scale", True):
        for s in (0.001, 1.0, 1000.0):
            add("scale.%g.box" % s, "cad", tree=tree([ext(rect(0, 0, 10 * s, 10 * s), dz=10 * s)]), expect="ok")
            add("scale.%g.shell" % s, "cad", tree=tree([ext(rect(0, 0, 20 * s, 12 * s), dz=8 * s), shell(1 * s)]),
                expect="ok")
            add("scale.%g.bool" % s, "cad", tree=tree([boolean("difference", ext(rect(0, 0, 20 * s, 12 * s), dz=8 * s),
                                                               ext(rect(7 * s, 3 * s, 13 * s, 9 * s), dz=12 * s))]),
                expect="ok")

    # 12) 输入校验（应明确拒绝）
    if groups.get("validation", True):
        add("validate.unknown.feature", "cad", tree=tree([{"type": "bogus"}]), expect="reject")
        add("validate.missing.tree", "cad", tree={"name": "E", "parts": [{"features": []}]}, expect="reject")
        add("validate.nan.dz", "cad", tree=tree([{"type": "extrude", "profile": rect(0, 0, 10, 10), "dz": 1e999}]),
            expect="reject")
        add("validate.inf.r", "cad", tree=tree([{"type": "extrude", "profile": {"type": "circle", "r": 1e999}, "dz": 1}]),
            expect="reject")
        add("validate.bodies.empty", "cad",
            tree={"name": "E", "parts": [{"name": "P", "bodies": []}]}, expect="reject")
        add("validate.segments.huge", "cad", tree=tree([rev(xzrect(0, 0, 10, 10), seg=100000)]), expect="ok")

    # 12b) 常见规则机械零部件（优先单轮廓挤出/旋转，避免平面×柱面布尔）
    if groups.get("mechanical", True):
        add("mech.plate_holes", "cad", tree=tree([ext(rect(0, 0, 100, 60), dz=6, holes=[
            circle(10, 10, 3, 24), circle(90, 10, 3, 24), circle(10, 50, 3, 24),
            circle(90, 50, 3, 24), circle(50, 30, 10, 32)])]), expect="ok")
        add("mech.plate_slots", "cad", tree=tree([ext(rect(0, 0, 100, 60), dz=6, holes=[
            slot(30, 30, 30, 8), slot(70, 30, 30, 8)])]), expect="ok")
        add("mech.plate_rect_slots", "cad", tree=tree([ext(rect(0, 0, 100, 60), dz=6, holes=[
            [[15, 26, 0], [45, 26, 0], [45, 34, 0], [15, 34, 0]],
            [[55, 26, 0], [85, 26, 0], [85, 34, 0], [55, 34, 0]]])]), expect="ok")
        add("mech.l_bracket", "cad", tree=tree([ext([[0, 0, 0], [60, 0, 0], [60, 10, 0],
            [10, 10, 0], [10, 50, 0], [0, 50, 0]], dz=8, holes=[
            circle(30, 5, 3, 24), circle(5, 30, 3, 24)])]), expect="ok")
        add("mech.u_bracket", "cad", tree=tree([ext([[0, 0, 0], [60, 0, 0], [60, 50, 0],
            [50, 50, 0], [50, 10, 0], [10, 10, 0], [10, 50, 0], [0, 50, 0]], dz=8, holes=[
            circle(30, 5, 3, 24)])]), expect="ok")
        add("mech.flange_rev", "cad", tree=tree([rev([[5, 0, 0], [30, 0, 0], [30, 0, 4],
            [20, 0, 4], [20, 0, 14], [12, 0, 14], [12, 0, 8], [5, 0, 8]], seg=64)]), expect="ok")
        add("mech.washer", "cad", tree=tree([rev(xzrect(10, 0, 20, 3), seg=48)]), expect="ok")
        add("mech.spacer", "cad", tree=tree([rev(xzrect(8, 0, 12, 20), seg=48)]), expect="ok")
        add("mech.bushing_flange", "cad", tree=tree([rev([[8, 0, 0], [20, 0, 0], [20, 0, 3],
            [14, 0, 3], [14, 0, 20], [8, 0, 20]], seg=64)]), expect="ok")
        add("mech.pulley_v", "cad", tree=tree([rev([[10, 0, 0], [30, 0, 0], [30, 0, 4],
            [22, 0, 8], [30, 0, 12], [30, 0, 16], [10, 0, 16]], seg=64)]), expect="ok")
        add("mech.gear_hole", "cad", tree=tree([ext(
            [[30 * math.cos(2 * math.pi * i / 24), 30 * math.sin(2 * math.pi * i / 24), 0]
             if i % 2 == 0 else
             [25 * math.cos(2 * math.pi * i / 24), 25 * math.sin(2 * math.pi * i / 24), 0]
             for i in range(24)], dz=6, holes=[circle(0, 0, 8, 32)])]), expect="ok")
        add("mech.nut_hex", "cad", tree=tree([ext([[20, 0, 0], [10, 17.32, 0], [-10, 17.32, 0],
            [-20, 0, 0], [-10, -17.32, 0], [10, -17.32, 0]], dz=10, holes=[circle(0, 0, 8, 32)])]),
            expect="ok")
        add("mech.hex_bolt", "cad", tree=tree([boolean("union",
            ext([[10, 0, 0], [5, 8.66, 0], [-5, 8.66, 0], [-10, 0, 0], [-5, -8.66, 0], [5, -8.66, 0]], dz=8),
            rev(xzrect(0, 0, 4, 30), seg=32))]), expect="ok")
        add("mech.v_block", "cad", tree=tree([ext([[0, 0, 0], [60, 0, 0], [60, 30, 0],
            [35, 30, 0], [30, 15, 0], [25, 30, 0], [0, 30, 0]], dz=40)]), expect="ok")
        add("mech.t_slot_plate", "cad", tree=tree([ext([[0, 0, 0], [80, 0, 0], [80, 40, 0],
            [55, 40, 0], [55, 36, 0], [60, 36, 0], [60, 32, 0], [40, 32, 0], [40, 36, 0],
            [45, 36, 0], [45, 40, 0], [0, 40, 0]], dz=20)]), expect="ok")
        add("mech.disk_counterbore", "cad", tree=tree([rev([[8, 0, 0], [30, 0, 0], [30, 0, 10],
            [14, 0, 10], [14, 0, 6], [8, 0, 6]], seg=64)]), expect="ok")
        add("mech.hollow_elbow", "cad", tree=tree([swp(circle(0, 0, 10, 48),
            [[0, 0, 0], [0, 0, 20], [20, 0, 20]]) | {"holes": [circle(0, 0, 7, 48)]}]),
            expect="ok", watertight_mode="diag")

    # 13) STEP 语料（gbcadmcp step_measure）
    if groups.get("step_corpus", True):
        pat = cfg.get("step_glob", "tests/data/step/*.step")
        for p in sorted(glob.glob(os.path.join(ROOT, pat))):
            rel = os.path.relpath(p, ROOT).replace(os.sep, "/")
            base = os.path.basename(rel)[:-5]
            expect = "reject" if base.startswith("bad_") else "ok"
            add("step.%s" % base, "step", path=rel, expect=expect)

    # 14) 可编辑 STEP roundtrip
    if groups.get("roundtrip", True):
        add("rt.box.fillet", "roundtrip",
            tree=tree([ext(rect(0, 0, 20, 12), dz=8), fil(1)]), expect="ok")
        add("rt.nested.bool", "roundtrip",
            tree=tree([boolean("difference", ext(rect(0, 0, 20, 12), dz=8),
                               ext(rect(8, 4, 12, 8), dz=10))]), expect="ok")
        add("rt.transform", "roundtrip",
            tree=tree([ext(rect(0, 0, 10, 10), dz=10)], transform={"translate": [30, 0, 0]}), expect="ok")

    # 15) 材质（仅 render 模式检查渲染差异）
    if groups.get("materials", False):
        add("material.preset", "material", tree=tree([ext(rect(0, 0, 10, 10), dz=10)]), preset="copper",
            expect="ok")

    return out


# ---------------------------------------------------------------- 运行
def run_cad_case(mcp, case, work, cfg, render=False):
    tree_obj = case["tree"]
    rep = {"id": case["id"], "kind": "cad", "expect": case.get("expect", "ok")}
    try:
        b, _ = mcp.tool("build", {"tree": tree_obj}, 120)
    except Exception as e:
        rep.update({"status": "crash", "error": repr(e)})
        return rep
    rep["build"] = b
    if not b.get("ok"):
        if case.get("expect") == "reject":
            rep["status"] = "reject"
        else:
            rep["status"] = "fail"
        rep["flags"] = [str(b.get("error", ""))[:200]]
        return rep
    if case.get("expect") == "reject":
        rep["status"] = "fail"
        rep["flags"] = ["expected reject but build ok"]
        return rep
    e, _ = mcp.tool("evaluate", {}, 120)
    rep["eval"] = e
    stl = os.path.join(work, "stl", case["id"] + ".stl")
    os.makedirs(os.path.dirname(stl), exist_ok=True)
    x, _ = mcp.tool("export", {"out": stl, "format": "stl"}, 120)
    rep["export"] = x
    flags = []
    if not e.get("ok"):
        flags.append("evaluate failed")
    elif e.get("triangles", 0) <= 0:
        flags.append("no triangles")
    elif case.get("watertight_mode") != "diag" and not e.get("watertight"):
        flags.append("not watertight")
    if e.get("components", 0) <= 0:
        flags.append("components<=0")
    # 网格诊断
    try:
        tris = cad_mesh_diag.load_mesh(stl)
        d = cad_mesh_diag.analyze(tris, self_intersect=cfg.get("self_intersect", True),
                                  tri_limit=cfg.get("tri_limit", 1200))
        rep["diag"] = d
        for k in ("boundary_edges", "nonmanifold_edges", "flipped_edges",
                  "duplicate_tris", "degenerate_tris"):
            if d.get(k):
                flags.append("%s=%s" % (k, d[k]))
        for k in ("self_intersections", "coplanar_overlaps"):
            if isinstance(d.get(k), int) and d[k]:
                flags.append("%s=%s" % (k, d[k]))
    except Exception as ex:
        flags.append("diag error: %r" % (ex,))
    if flags:
        rep["status"] = "fail"
        joined = " ".join(flags)
        for kb in cfg.get("known_boundaries", []):
            if kb.get("id") == case["id"] and any(tok in joined for tok in kb.get("flags", [])):
                rep["status"] = "boundary"
                rep["boundary_note"] = kb.get("note", "")
                break
    else:
        rep["status"] = "pass"
    rep["flags"] = flags
    if render:
        views = cfg.get("views", [])
        for v in views:
            png = os.path.join(work, "renders", "%s_%s.png" % (case["id"], v["name"]))
            os.makedirs(os.path.dirname(png), exist_ok=True)
            rr, _ = mcp.tool("render", {"w": v.get("w", 320), "h": v.get("h", 240),
                                        "yaw": v.get("yaw", 0.6), "pitch": v.get("pitch", 0.4),
                                        "zoom": v.get("zoom", 1.18), "path": png}, 180)
            if not rr.get("ok"):
                rep.setdefault("render_fail", []).append(v["name"])
    return rep


def run_step_case(mcp, case, work, cfg):
    rep = {"id": case["id"], "kind": "step", "expect": case.get("expect", "ok")}
    try:
        ins, _ = mcp.tool("step_inspect", {"path": case["path"]}, 120)
        m, _ = mcp.tool("step_measure", {"path": case["path"]}, 120)
    except Exception as e:
        rep.update({"status": "crash", "error": repr(e)})
        return rep
    rep["inspect"] = ins
    rep["measure"] = m
    if not ins.get("ok"):
        if case.get("expect") == "reject":
            rep["status"] = "reject"
        else:
            rep["status"] = "fail"
            rep["flags"] = ["inspect failed: " + str(ins.get("error", ""))[:160]]
        return rep
    if case.get("expect") == "reject":
        rep["status"] = "fail"
        rep["flags"] = ["expected reject but inspect ok"]
        return rep
    declared_faces = ((ins.get("types") or {}).get("faces") or 0)
    if declared_faces <= 0:
        # 语料里只有曲面/曲线/样式、没有 ADVANCED_FACE：无面不是内核失败，记 empty。
        rep["status"] = "empty"
        rep["flags"] = []
        return rep
    if not m.get("ok"):
        rep["status"] = "fail"
        rep["flags"] = ["measure failed: " + str(m.get("error", ""))[:160]]
        return rep
    flags = []
    if m.get("faces_ok", 0) <= 0 or m.get("triangles", 0) <= 0:
        flags.append("faces declared=%s but faces_ok=%s" % (declared_faces, m.get("faces_ok")))
    if m.get("flipped_edges", 0):
        rep["flipped_edges"] = m["flipped_edges"]
    if m.get("degenerate_triangles", 0):
        rep["degenerate_triangles"] = m["degenerate_triangles"]
    rep["watertight"] = m.get("watertight")
    rep["components"] = m.get("components")
    if flags:
        rep["status"] = "fail"
    else:
        rep["status"] = "pass"
    rep["flags"] = flags
    return rep


def run_roundtrip_case(mcp, case, work, cfg):
    base = run_cad_case(mcp, case, work, cfg, render=False)
    if base.get("status") != "pass":
        return base
    out = os.path.join(work, "rt", case["id"] + ".step")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    x, _ = mcp.tool("export", {"out": out, "format": "step"}, 120)
    if not x.get("ok"):
        base["status"] = "fail"
        base["flags"] = list(base.get("flags", [])) + ["export step failed"]
        return base
    imp, _ = mcp.tool("tree_import", {"path": out}, 120)
    if not imp.get("ok"):
        base["status"] = "fail"
        base["flags"] = list(base.get("flags", [])) + ["tree_import failed: " + str(imp.get("error", ""))[:120]]
        return base
    e2, _ = mcp.tool("evaluate", {}, 120)
    base["roundtrip_eval"] = e2
    if not e2.get("ok") or not e2.get("watertight"):
        base["status"] = "fail"
        base["flags"] = list(base.get("flags", [])) + ["roundtrip not watertight"]
    # 体积/包围盒与导入前对比（容差 1%）
    v1 = (base.get("eval") or {}).get("volume_approx", 0)
    v2 = e2.get("volume_approx", 0)
    if v1 and abs(v2 - v1) > max(1e-3, abs(v1) * 0.01):
        base["status"] = "fail"
        base["flags"] = list(base.get("flags", [])) + ["roundtrip volume drift %.4g -> %.4g" % (v1, v2)]
    return base


def run_material_case(mcp, case, work, cfg):
    rep = run_cad_case(mcp, case, work, cfg, render=False)
    if rep.get("status") != "pass":
        return rep
    mid = (rep.get("eval") or {}).get("nodes", 0)
    ok, _ = mcp.tool("set_material", {"id": 0, "preset": case.get("preset", "copper")}, 60)
    if not ok.get("ok"):
        rep["status"] = "fail"
        rep["flags"] = list(rep.get("flags", [])) + ["set_material failed"]
    return rep


def run_case(pool, case, work, cfg, render):
    kind = case["kind"]
    mcp = pool.get("gbcadmcp")
    if kind == "step":
        return run_step_case(mcp, case, work, cfg)
    if kind == "cad":
        return run_cad_case(mcp, case, work, cfg, render)
    if kind == "roundtrip":
        return run_roundtrip_case(mcp, case, work, cfg)
    if kind == "material":
        return run_material_case(mcp, case, work, cfg)
    return {"id": case["id"], "status": "fail", "flags": ["unknown kind"]}


def write_baseline(results, path):
    base = {}
    for r in results:
        ev = r.get("eval") or r.get("measure") or {}
        base[r["id"]] = {
            "status": r["status"],
            "triangles": ev.get("triangles", ev.get("tris")),
            "volume": ev.get("volume_approx", ev.get("volume")),
            "surface_area": ev.get("surface_area"),
            "components": ev.get("components"),
            "watertight": ev.get("watertight"),
            "flipped_edges": ev.get("flipped_edges", r.get("flipped_edges", 0)),
            "degenerate_triangles": ev.get("degenerate_triangles", r.get("degenerate_triangles", 0)),
            "flags": r.get("flags", []),
        }
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"version": 1, "cases": base}, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config/cad_suite.json")
    ap.add_argument("--only", default="")
    ap.add_argument("--fast", action="store_true")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--gate", action="store_true")
    ap.add_argument("--update-baseline", action="store_true")
    ap.add_argument("--from-report", default="")
    a = ap.parse_args()
    cfg_path = a.config if os.path.isabs(a.config) else os.path.join(ROOT, a.config)
    with open(cfg_path, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    if a.update_baseline and a.from_report:
        rp = a.from_report if os.path.isabs(a.from_report) else os.path.join(ROOT, a.from_report)
        with open(rp, "r", encoding="utf-8") as f:
            rep = json.load(f)
        bp = os.path.join(ROOT, "tests", "data", "cad_suite_baseline.json")
        write_baseline(rep.get("cases", []), bp)
        print("baseline updated from report: %s" % os.path.relpath(bp, ROOT))
        return 0
    cases = build_cases(cfg)
    if a.only:
        pats = [x for x in a.only.split(",") if x]
        cases = [c for c in cases if any(p in c["id"] for p in pats)]
    if not cases:
        print("!! 没有匹配的用例")
        return 2
    work = os.path.join(TEMP_ROOT, cfg.get("temp_dir", "cad_suite"))
    os.makedirs(work, exist_ok=True)
    pool = Pool(cfg)
    rel = os.path.join(cfg.get("binary_dir", "bin"), "gbcadmcp" + EXE)
    if not os.path.exists(os.path.join(ROOT, rel)):
        print("!! 找不到服务：%s" % rel)
        pool.close()
        return 2
    results = []
    t0 = time.time()
    for i, case in enumerate(cases):
        try:
            r = run_case(pool, case, work, cfg, a.render and not a.fast)
        except Exception as e:
            r = {"id": case["id"], "status": "crash", "error": repr(e)}
        results.append(r)
        sys.stdout.write("\r%d/%d %s" % (i + 1, len(cases), r.get("status", "?")))
        sys.stdout.flush()
    print()
    pool.close()
    # 汇总
    status = {}
    for r in results:
        status[r["status"]] = status.get(r["status"], 0) + 1
    report = {"cases": results, "summary": status, "seconds": round(time.time() - t0, 2),
              "restarts": pool.restarts}
    rep_path = os.path.join(work, "report.json")
    with open(rep_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    lines = []
    for r in results:
        ev = r.get("eval") or r.get("measure") or {}
        lines.append("%-40s %-7s tris=%-5s vol=%-10s comp=%-2s wt=%-5s %s" % (
            r["id"], r["status"], ev.get("triangles", ev.get("tris", "")),
            ev.get("volume_approx", ev.get("volume", "")),
            ev.get("components", ""), ev.get("watertight", ""),
            "; ".join(r.get("flags", []))[:120]))
    summary_path = os.path.join(work, "summary.txt")
    with open(summary_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("summary: %s" % status)
    print("report : %s" % os.path.relpath(rep_path, ROOT))
    if a.update_baseline:
        bp = os.path.join(ROOT, "tests", "data", "cad_suite_baseline.json")
        write_baseline(results, bp)
        print("baseline updated: %s" % os.path.relpath(bp, ROOT))
        return 0
    if a.gate:
        bp = os.path.join(ROOT, "tests", "data", "cad_suite_baseline.json")
        if not os.path.exists(bp):
            print("!! baseline 不存在：%s（先 --update-baseline）" % os.path.relpath(bp, ROOT))
            return 2
        with open(bp, "r", encoding="utf-8") as f:
            base = json.load(f).get("cases", {})
        regress = []
        fixed = []
        drift = []
        for r in results:
            b = base.get(r["id"])
            if b is None:
                continue
            if b.get("status") == r["status"]:
                pass
            elif b.get("status") == "pass" and r["status"] != "pass":
                regress.append(r)
            elif b.get("status") != "pass" and r["status"] == "pass":
                fixed.append(r["id"])
            ev = r.get("eval") or r.get("measure") or {}
            v = ev.get("volume_approx", ev.get("volume"))
            bv = b.get("volume")
            if (b.get("status") == "pass" and r["status"] == "pass" and v and bv
                    and abs(v - bv) > max(1e-3, abs(bv) * 0.01)):
                drift.append((r["id"], bv, v))
            # STEP 语料：水密由 true 转 false、或翻转边从 0 变正 = 拓扑回归
            if b.get("status") == "pass" and r["status"] == "pass":
                if b.get("watertight") is True and ev.get("watertight") is False:
                    regress.append(dict(r, flags=list(r.get("flags", [])) + ["watertight true->false"]))
                bf = b.get("flipped_edges") or 0
                cf = ev.get("flipped_edges") or 0
                if bf == 0 and cf > 0:
                    regress.append(dict(r, flags=list(r.get("flags", [])) + ["flipped 0->%s" % cf]))
        for r in regress:
            print("REGRESS %-38s %s %s" % (r["id"], r["status"], "; ".join(r.get("flags", []))[:160]))
        for x in fixed:
            print("FIXED   %s" % x)
        for cid, bv, v in drift:
            print("DRIFT   %-38s %.6g -> %.6g" % (cid, bv, v))
        print("gate: regress=%d fixed=%d drift=%d restarts=%d" % (
            len(regress), len(fixed), len(drift), pool.restarts))
        # 崩溃若已在基线里（known boundary），不算新回归；只有状态相对基线变差才红。
        return 1 if regress else 0
    bad = [r for r in results if r["status"] in ("fail", "crash")]
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
