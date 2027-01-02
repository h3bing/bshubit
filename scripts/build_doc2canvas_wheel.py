#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build the ``bshubit-doc2canvas`` wheel around a prebuilt Doc2Canvas engine.

Why a hand-rolled builder: the wheel carries a native engine binary plus the
bundled font, and must be buildable offline in CI without hatchling/setuptools
network resolution. Only the Python standard library is used.

Usage:
    python3 scripts/build_doc2canvas_wheel.py --platform linux --binary bin/docmcp --out dist
    python3 scripts/build_doc2canvas_wheel.py --platform windows --binary bin/docmcp.exe --out dist

Layout inside the wheel (engine resolves ``<exe>/../resource`` and mcp_common
probes ``resource/icons.json`` for that directory, so this layout is load-bearing):

    bshubit_doc2canvas/__init__.py
    bshubit_doc2canvas/cli.py
    bshubit_doc2canvas/bin/docmcp[.exe]
    bshubit_doc2canvas/resource/LXGWWenKai-Regular.ttf
    bshubit_doc2canvas/resource/OFL.txt
    bshubit_doc2canvas/resource/icons.json
"""

import argparse
import base64
import hashlib
import io
import os
import sys
import zipfile

VERSION = "0.2.0"
DIST_NAME = "bshubit-doc2canvas"
MODULE = "bshubit_doc2canvas"
SUMMARY = "Doc2Canvas: render 58 document formats onto an infinite-canvas long image / knowledge card (PNG/JPEG/GIF/BMP/TIFF/PNM + PDF) over MCP"
DESCRIPTION = """Doc2Canvas MCP server (stdio, JSON-RPC line-delimited).

Render any of 58 document/content formats (pdf, docx, pptx, xlsx, epub,
markdown, html, csv, dxf, mermaid, svg, ...) onto a configurable
infinite-canvas long image and return PNG/JPEG/GIF/BMP/TIFF/PNM image
content, or convert formats and export multi-page PDF. Offline single engine:
no browser, no Office/LibreOffice, no API key.
"""
AUTHOR = "h3bing"
AUTHOR_EMAIL = "h3bing@163.com"
HOMEPAGE = "https://github.com/h3bing/bshubit"
REPO_URL = "https://github.com/h3bing/bshubit"
LICENSE = "MIT"
PY_REQUIRES = ">=3.8"
PLATFORM_TAGS = {
    "linux": ("py3-none-manylinux_2_31_x86_64", "docmcp"),
    "windows": ("py3-none-win_amd64", "docmcp.exe"),
}
ENTRY_POINTS = """[console_scripts]
bshubit-doc2canvas = bshubit_doc2canvas.cli:main
doc2canvas = bshubit_doc2canvas.cli:main
"""
RESOURCE_FILES = (
    ("resource/LXGWWenKai-Regular.ttf", "OFL"),
    ("resource/OFL.txt", "OFL"),
    ("resource/icons.json", "data"),
)


def repo_root():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def sha256_digest(data):
    return "sha256=" + base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode("ascii")


def check_binary_magic(data, platform):
    if platform == "linux":
        if data[:4] != b"\x7fELF":
            raise SystemExit("!! binary is not a Linux ELF file (platform=linux expects ELF)")
    else:
        if data[:2] != b"MZ":
            raise SystemExit("!! binary is not a Windows PE file (platform=windows expects MZ)")


def metadata_text(version):
    lines = [
        "Metadata-Version: 2.1",
        "Name: %s" % DIST_NAME,
        "Version: %s" % version,
        "Summary: %s" % SUMMARY,
        "Home-page: %s" % HOMEPAGE,
        "Author: %s" % AUTHOR,
        "Author-email: %s" % AUTHOR_EMAIL,
        "License: %s" % LICENSE,
        "Project-URL: Homepage, %s" % HOMEPAGE,
        "Project-URL: Repository, %s" % REPO_URL,
        "Project-URL: Issues, %s/issues" % REPO_URL,
        "Keywords: mcp,document,markdown,docx,pdf,canvas,image,render,png,jpeg,pdf-export,doc2canvas,offline",
        "Requires-Python: %s" % PY_REQUIRES,
        "Classifier: Programming Language :: Python :: 3",
        "Classifier: License :: OSI Approved :: MIT License",
        "Classifier: Environment :: Console",
        "Classifier: Topic :: Multimedia :: Graphics",
        "Description-Content-Type: text/markdown",
        "",
        DESCRIPTION,
    ]
    return "\n".join(lines) + "\n"


def collect_entries(root, platform, binary_path, version):
    tag, engine_name = PLATFORM_TAGS[platform]
    files = {}

    pkg_dir = os.path.join(root, "packaging", "doc2canvas", MODULE)
    for name in ("__init__.py", "cli.py"):
        src = os.path.join(pkg_dir, name)
        with open(src, "rb") as f:
            files["%s/%s" % (MODULE, name)] = f.read()

    with open(binary_path, "rb") as f:
        engine = f.read()
    check_binary_magic(engine, platform)
    files["%s/bin/%s" % (MODULE, engine_name)] = engine

    for rel, _kind in RESOURCE_FILES:
        src = os.path.join(root, rel.replace("/", os.sep))
        if not os.path.isfile(src):
            raise SystemExit("!! missing resource file: %s" % src)
        with open(src, "rb") as f:
            files["%s/%s" % (MODULE, rel)] = f.read()

    dist_info = "%s-%s.dist-info" % (MODULE, version)
    files["%s/METADATA" % dist_info] = metadata_text(version).encode("utf-8")
    wheel_meta = (
        "Wheel-Version: 1.0\n"
        "Generator: bshubit-build-doc2canvas-wheel\n"
        "Root-Is-Purelib: false\n"
        "Tag: %s\n" % tag
    )
    files["%s/WHEEL" % dist_info] = wheel_meta.encode("utf-8")
    files["%s/entry_points.txt" % dist_info] = ENTRY_POINTS.encode("utf-8")
    lic_path = os.path.join(root, "LICENSE")
    if os.path.isfile(lic_path):
        with open(lic_path, "rb") as f:
            files["%s/licenses/LICENSE" % dist_info] = f.read()
    ofl_path = os.path.join(root, "resource", "OFL.txt")
    if os.path.isfile(ofl_path):
        with open(ofl_path, "rb") as f:
            files["%s/licenses/OFL.txt" % dist_info] = f.read()
    return tag, files, dist_info


def build_wheel(files, dist_info, tag, version, out_dir):
    wheel_name = "%s-%s-%s.whl" % (DIST_NAME.replace("-", "_"), version, tag)
    os.makedirs(out_dir, exist_ok=True)
    wheel_path = os.path.join(out_dir, wheel_name)
    records = []
    tmp_path = wheel_path + ".tmp"
    with zipfile.ZipFile(tmp_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name in sorted(files):
            data = files[name]
            zi = zipfile.ZipInfo(name, date_time=(2027, 1, 1, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o755 << 16 if "/bin/" in name else 0o644 << 16
            zf.writestr(zi, data)
            records.append("%s,%s,%d" % (name, sha256_digest(data), len(data)))
        record_name = "%s/RECORD" % dist_info
        records.append("%s,," % record_name)
        zf.writestr(record_name, "\n".join(records) + "\n")
    os.replace(tmp_path, wheel_path)
    return wheel_path


def main():
    ap = argparse.ArgumentParser(description="Build bshubit-doc2canvas wheel")
    ap.add_argument("--platform", choices=sorted(PLATFORM_TAGS), default=None)
    ap.add_argument("--binary", default=None, help="engine binary path (default: bin/docmcp[.exe])")
    ap.add_argument("--out", default="dist", help="output directory (default: dist)")
    ap.add_argument("--version", default=VERSION)
    a = ap.parse_args()
    root = repo_root()
    platform = a.platform or ("windows" if os.name == "nt" else "linux")
    binary = a.binary
    if binary is None:
        binary = os.path.join(root, "bin", "docmcp.exe" if platform == "windows" else "docmcp")
    if not os.path.isabs(binary):
        binary = os.path.join(root, binary)
    if not os.path.isfile(binary):
        raise SystemExit("!! engine binary not found: %s" % binary)
    tag, files, dist_info = collect_entries(root, platform, binary, a.version)
    payload = sum(len(v) for v in files.values())
    out_dir = a.out if os.path.isabs(a.out) else os.path.join(root, a.out)
    wp = build_wheel(files, dist_info, tag, a.version, out_dir)
    print("[wheel] %s" % wp)
    print("[wheel] tag=%s files=%d uncompressed=%.1f MiB" % (tag, len(files) + 1, payload / (1024.0 * 1024.0)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
