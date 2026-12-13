#!/usr/bin/env python3
"""生成带 draw:* 形状与 text:span 行内样式的 ODP 夹具。"""
import sys
import zipfile

CONTENT = '''<?xml version="1.0" encoding="UTF-8"?>
<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0" xmlns:xlink="http://www.w3.org/1999/xlink" xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0" office:version="1.2">
<office:automatic-styles><style:style style:name="T1" style:family="text"><style:text-properties fo:font-weight="bold"/></style:style></office:automatic-styles>
<office:body><office:presentation>
<draw:page draw:name="page1">
<text:p>Page one</text:p>
<draw:rect svg:x="1cm" svg:y="1cm" svg:width="3cm" svg:height="2cm" draw:fill-color="#00FF00"/>
<text:p>Plain <text:span text:style-name="T1">styled</text:span></text:p>
</draw:page>
<draw:page draw:name="page2">
<text:p>Page two</text:p>
<draw:ellipse svg:cx="5cm" svg:cy="2cm" svg:rx="1cm" svg:ry="1cm" draw:fill-color="#FF0000"/>
</draw:page>
</office:presentation></office:body></office:document-content>'''

MANIFEST = '''<?xml version="1.0" encoding="UTF-8"?>
<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.2"><manifest:file-entry manifest:full-path="/" manifest:media-type="application/vnd.oasis.opendocument.presentation"/><manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/></manifest:manifest>'''


def main(path):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("mimetype", "application/vnd.oasis.opendocument.presentation")
        z.writestr("META-INF/manifest.xml", MANIFEST)
        z.writestr("content.xml", CONTENT)
    print(path)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "tests/data/odp/shapes.odp")
