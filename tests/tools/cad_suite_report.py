#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 cad_suite 的 report.json 汇总成按类别/状态的能力边界表。

用法：python3 tests/tools/cad_suite_report.py [report.json]
默认读项目内 $TEMP_DIR/cad_suite/report.json（由 config/paths.conf 决定）。
"""
import json
import os
import sys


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


def conf_value(key, default):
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


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        ROOT, conf_value("TEMP_DIR", ".temp"), "cad_suite", "report.json")
    with open(path, "r", encoding="utf-8") as f:
        rep = json.load(f)
    cases = rep.get("cases", [])
    groups = {}
    for c in cases:
        g = c["id"].split(".", 1)[0]
        groups.setdefault(g, []).append(c)
    total_bad = 0
    for g in sorted(groups):
        cs = groups[g]
        bad = [c for c in cs if c["status"] not in ("pass", "reject")]
        total_bad += len(bad)
        print("== %-16s %3d cases, %d non-ok" % (g, len(cs), len(bad)))
        for c in bad:
            ev = c.get("eval") or c.get("measure") or {}
            print("   %-40s %-6s tris=%-5s vol=%-10s comp=%-2s wt=%-5s %s" % (
                c["id"], c["status"], ev.get("triangles", ev.get("tris", "")),
                ev.get("volume_approx", ev.get("volume", "")),
                ev.get("components", ""), ev.get("watertight", ""),
                "; ".join(c.get("flags", []))[:160]))
    print("\nsummary: %s  non-ok=%d restarts=%s" % (
        rep.get("summary"), total_bad, rep.get("restarts")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
