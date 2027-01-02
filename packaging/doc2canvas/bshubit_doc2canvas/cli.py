"""Console entry point for the Doc2Canvas MCP server.

Stays transparent to MCP clients: stdin/stdout are inherited untouched and
only the bundled engine speaks JSON-RPC on stdout. Diagnostics go to stderr.
"""

import os
import subprocess
import sys


def binary_path():
    base = os.path.dirname(os.path.abspath(__file__))
    names = ("docmcp.exe", "docmcp") if os.name == "nt" else ("docmcp", "docmcp.exe")
    for name in names:
        candidate = os.path.join(base, "bin", name)
        if os.path.isfile(candidate):
            return candidate
    return os.path.join(base, "bin", "docmcp.exe" if os.name == "nt" else "docmcp")


def main(argv=None):
    exe = binary_path()
    if not os.path.isfile(exe):
        sys.stderr.write("bshubit-doc2canvas: bundled engine not found: %s\n" % exe)
        sys.stderr.flush()
        return 1
    if os.name != "nt" and not os.access(exe, os.X_OK):
        try:
            os.chmod(exe, 0o755)
        except OSError:
            pass
    args = [exe] + list(sys.argv[1:] if argv is None else argv)
    if os.name != "nt":
        os.execv(exe, args)
    return subprocess.call(args)


if __name__ == "__main__":
    sys.exit(main())
