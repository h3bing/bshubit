#!/usr/bin/env python3
"""生成带对象流（/ObjStm）的 PDF 夹具：字体对象藏在压缩对象流里，
ToUnicode 仍是顶层流对象（PDF 规范不允许流对象进对象流）。"""
import sys
import zlib

PAGE = b"BT /F1 24 Tf 72 700 Td <0102030405> Tj ET\n"
TOU = b"""/CIDInit /ProcSet findresource begin
12 dict begin
begincmap
1 begincodespacerange
<00> <FF>
endcodespacerange
5 beginbfchar
<01> <8BBE>
<02> <8BA1>
<03> <98CE>
<04> <683C>
<05> <624B>
endbfchar
endcmap
CMapName currentdict /CMap defineresource pop
end
end
"""
FONT = (
    b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica "
    b"/Encoding /WinAnsiEncoding /ToUnicode 6 0 R >>"
)


def build() -> bytes:
    hdr = b"5 0 "
    payload = hdr + FONT
    objstm = zlib.compress(payload)
    objs = {}
    objs[1] = b"<< /Type /Catalog /Pages 2 0 R >>"
    objs[2] = b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>"
    objs[3] = (
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>"
    )
    objs[4] = b"<< /Length " + str(len(PAGE)).encode() + b" >>\nstream\n" + PAGE + b"endstream"
    objs[6] = b"<< /Length " + str(len(TOU)).encode() + b" >>\nstream\n" + TOU + b"endstream"
    objs[7] = b"<< /Title (ObjStm fixture) >>"
    objs[20] = (
        b"<< /Type /ObjStm /N 1 /First " + str(len(hdr)).encode()
        + b" /Length " + str(len(objstm)).encode()
        + b" /Filter /FlateDecode >>\nstream\n" + objstm + b"\nendstream"
    )
    out = bytearray(b"%PDF-1.5\n")
    offs = {}
    for num in sorted(objs):
        offs[num] = len(out)
        out += f"{num} 0 obj\n".encode() + objs[num] + b"\nendobj\n"
    xref = len(out)
    mx = max(objs)
    out += f"xref\n0 {mx + 1}\n".encode()
    out += b"0000000000 65535 f \n"
    for num in range(1, mx + 1):
        if num in offs:
            out += f"{offs[num]:010d} 00000 n \n".encode()
        else:
            out += b"0000000000 65535 f \n"
    out += (
        b"trailer\n<< /Size " + str(mx + 1).encode() + b" /Root 1 0 R /Info 7 0 R >>\n"
        b"startxref\n" + str(xref).encode() + b"\n%%EOF\n"
    )
    return bytes(out)


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else "tests/data/pdf/objstm.pdf"
    data = build()
    with open(path, "wb") as f:
        f.write(data)
    print(path, len(data))
