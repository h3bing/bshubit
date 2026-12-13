#!/usr/bin/env python3
"""生成 PDF 富夹具：多页 / Flate 内容流 / 间接 /Length / ToUnicode（中文）/
TJ 数组 / 十六进制串 / Info 元数据。只用标准库，输出确定性字节。"""
import sys
import zlib

PAGE1 = b"""BT /F1 24 Tf 72 700 Td <0102030405> Tj ET
BT /F1 10 Tf 72 650 Td (Hello PDF) Tj ET
0 0 0 rg 1 0 0 RG 2 w 10 10 m 100 10 l 100 50 l 10 50 l h B
q 1 0 0 1 100 50 cm /Fm1 Do Q
BT /F1 12 Tf 72 600 Td (NearForm) Tj ET
BT /F1 12 Tf 0 1 -1 0 300 100 Tm (Vertical) Tj ET
BT /F2 24 Tf 72 560 Td (Bold Heading) Tj ET
BT /F3 12 Tf 72 500 Td (\001\002\003) Tj ET
BT /F1 12 Tf 72 100 Td (Horizontal) Tj ET
/Span << /ActualText (Real Text) >> BDC
BT /F1 10 Tf 72 520 Td (fake) Tj ET
EMC
"""

PAGE2 = b"""BT /F1 12 Tf 72 700 Td [(Second) -300 (page)] TJ ET
BT /F1 12 Tf 72 680 Td <06> Tj ET
BT /F1 10 Tf 72 640 Td (tail) Tj ET
"""

# 简单字体 + ToUnicode：01-05 逐个映射，06-08 用 bfrange
TOUNICODE = b"""/CIDInit /ProcSet findresource begin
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
1 beginbfrange
<06> <08> <518C>
endbfrange
endcmap
CMapName currentdict /CMap defineresource pop
end
end
"""

# Info 的标题用 UTF-16BE（带 BOM）
TITLE = "\ufeffAPP UI 设计风格手册".encode("utf-16-be")


def stream_obj(dict_extra: bytes, data: bytes) -> bytes:
    return (
        b"<< /Length " + dict_extra + b" >>\nstream\n" + data + b"\nendstream"
    )


def build() -> bytes:
    c1 = zlib.compress(PAGE1)
    c2 = PAGE2
    objs = {}
    xmp = (
        b'<?xpacket begin="" id="W5M0MpCehiHzreSzNTczkc9d"?>'
        b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
        b'<rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:pdf="http://ns.adobe.com/pdf/1.3/" xmlns:xmp="http://ns.adobe.com/xap/1.0/">'
        b'<dc:title><rdf:Alt><rdf:li xml:lang="x-default">XMP Title</rdf:li></rdf:Alt></dc:title>'
        b'<dc:creator><rdf:Seq><rdf:li>XMP Author</rdf:li></rdf:Seq></dc:creator>'
        b'<pdf:Keywords>xmp, keywords</pdf:Keywords>'
        b'<xmp:CreatorTool>XMP Tool</xmp:CreatorTool>'
        b'</rdf:Description></rdf:RDF></x:xmpmeta>'
        b'<?xpacket end="w"?>'
    )
    objs[17] = (
        b"<< /Type /Metadata /Subtype /XML /Length " + str(len(xmp)).encode() + b" >>\nstream\n" + xmp + b"\nendstream"
    )
    objs[1] = b"<< /Type /Catalog /Pages 2 0 R /Metadata 17 0 R >>"
    objs[2] = b"<< /Type /Pages /Kids [3 0 R 7 0 R] /Count 2 >>"
    objs[3] = (
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Resources << /Font << /F1 5 0 R /F2 16 0 R /F3 18 0 R >> /XObject << /Im1 12 0 R /Fm1 13 0 R /Im2 14 0 R /Im3 15 0 R >> >> /Contents 4 0 R >>"
    )
    # 间接 /Length：10 0 R（顺带测 endstream 回退）
    objs[4] = b"<< /Length 10 0 R /Filter /FlateDecode >>\nstream\n" + c1 + b"\nendstream"
    objs[5] = (
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica "
        b"/Encoding /WinAnsiEncoding /ToUnicode 6 0 R >>"
    )
    objs[6] = b"<< /Length " + str(len(TOUNICODE)).encode() + b" >>\nstream\n" + TOUNICODE + b"endstream"
    objs[7] = (
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Resources << /Font << /F1 5 0 R >> >> /Contents 8 0 R >>"
    )
    objs[8] = b"<< /Length " + str(len(c2)).encode() + b" >>\nstream\n" + c2 + b"endstream"
    objs[9] = b"<< /Title <" + TITLE.hex().encode() + b"> /Author (Fixture Author) /Subject (PDF rich fixture) >>"
    objs[10] = str(len(c1)).encode()
    objs[11] = b"<< /Type /3D /Subtype /U3D /Length 8 >>\nstream\nU3DDUMMY\nendstream"
    objs[16] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"
    objs[18] = (
        b"<< /Type /Font /Subtype /Type3 /FontBBox [0 0 1000 1000] "
        b"/FontMatrix [0.002 0 0 0.002 0 0] /CharProcs << /A 19 0 R /B 19 0 R /C 19 0 R >> "
        b"/Encoding << /Type /Encoding /Differences [1 /A /B /C] >> /FirstChar 1 /LastChar 3 "
        b"/Widths [500 500 500] /Resources << >> >>"
    )
    objs[19] = b"<< /Length 32 >>\nstream\n500 0 d0 0 0 500 700 re f\nendstream"
    # 2x2 RGB 图像：红/绿/蓝/白，Flate 压缩
    pixels = bytes([255, 0, 0, 0, 255, 0, 0, 0, 255, 255, 255, 255])
    img = zlib.compress(pixels)
    # Indexed 调色板 + 1 位样本：0/1 → 红/绿
    objs[14] = (
        b"<< /Type /XObject /Subtype /Image /Width 2 /Height 2 "
        b"/ColorSpace [/Indexed /DeviceRGB 1 <FF000000FF00>] "
        b"/BitsPerComponent 1 /Length 2 >>\nstream\n" + bytes([0x40, 0x80]) + b"\nendstream"
    )
    # 1 位灰度：0/255 交替
    objs[15] = (
        b"<< /Type /XObject /Subtype /Image /Width 2 /Height 2 "
        b"/ColorSpace /DeviceGray /BitsPerComponent 1 /Length 2 >>\nstream\n"
        + bytes([0x40, 0x80]) + b"\nendstream"
    )
    form = b"BT /F1 10 Tf 72 600 Td (Form text) Tj ET"
    objs[13] = (
        b"<< /Type /XObject /Subtype /Form /BBox [0 0 612 792] "
        b"/Resources << /Font << /F1 5 0 R >> >> /Length " + str(len(form)).encode() + b" >>\nstream\n" + form + b"\nendstream"
    )
    objs[12] = (
        b"<< /Type /XObject /Subtype /Image /Width 2 /Height 2 "
        b"/ColorSpace /DeviceRGB /BitsPerComponent 8 "
        b"/Filter /FlateDecode /Length " + str(len(img)).encode() + b" >>\nstream\n" + img + b"\nendstream"
    )

    out = bytearray(b"%PDF-1.4\n")
    offs = {}
    for num in sorted(objs):
        offs[num] = len(out)
        out += f"{num} 0 obj\n".encode() + objs[num] + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n".encode()
    out += b"0000000000 65535 f \n"
    for num in sorted(objs):
        out += f"{offs[num]:010d} 00000 n \n".encode()
    out += b"trailer\n<< /Size " + str(len(objs) + 1).encode() + b" /Root 1 0 R /Info 9 0 R >>\n"
    out += b"startxref\n" + str(xref).encode() + b"\n%%EOF\n"
    return bytes(out)


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else "tests/data/pdf/rich.pdf"
    data = build()
    with open(path, "wb") as f:
        f.write(data)
    print(path, len(data))
