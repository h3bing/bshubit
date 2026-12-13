#!/usr/bin/env python3
"""生成带 ODF draw:* 矢量形状的 ODT 夹具（rect / ellipse / path）。"""
import sys
import zipfile

CONTENT = '''<?xml version="1.0" encoding="UTF-8"?>
<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0" xmlns:xlink="http://www.w3.org/1999/xlink" xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0" office:version="1.2">
<office:automatic-styles><style:style style:name="T1" style:family="text"><style:text-properties fo:font-weight="bold" fo:font-style="italic"/></style:style><style:style style:name="T2" style:family="text"><style:text-properties style:text-underline-style="solid"/></style:style></office:automatic-styles>
<office:body><office:text>
<text:p>Hello ODT</text:p>
<draw:rect svg:x="1cm" svg:y="1cm" svg:width="4cm" svg:height="2cm" draw:fill-color="#00FF00" svg:stroke-color="#000000" svg:stroke-width="0.1cm"/>
<draw:ellipse svg:cx="8cm" svg:cy="2cm" svg:rx="2cm" svg:ry="1cm" draw:fill-color="#FF0000"/>
<draw:path svg:x="1cm" svg:y="5cm" svg:width="4cm" svg:height="4cm" svg:viewBox="0 0 100 100" svg:d="M 0 100 L 50 0 L 100 100 Z" draw:fill-color="#0000FF"/>
<text:p>After shapes</text:p>
<text:p>Plain <text:span text:style-name="T1">bold italic</text:span> and <text:span text:style-name="T2">underline</text:span> end</text:p>
<text:p>See <text:a xlink:href="https://example.com/">example</text:a> end</text:p>
</office:text></office:body></office:document-content>'''

MANIFEST = '''<?xml version="1.0" encoding="UTF-8"?>
<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.2"><manifest:file-entry manifest:full-path="/" manifest:media-type="application/vnd.oasis.opendocument.text"/><manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/></manifest:manifest>'''


def main(path):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("mimetype", "application/vnd.oasis.opendocument.text")
        z.writestr("META-INF/manifest.xml", MANIFEST)
        z.writestr("content.xml", CONTENT)
    print(path)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "tests/data/odt/shapes.odt")
