#!/usr/bin/env python3
"""用 pypdf 从 rich.pdf 派生两份加密夹具：
  rich_rc4.pdf    空用户口令（RC4-128）→ 本仓解码器应能打开
  rich_locked.pdf 非空用户口令        → 无口令通道，应明确失败而不是吐密文
  rich_aes.pdf    空用户口令（AES-128）→ 同 RC4，走 AES-CBC 解密
  rich_aes256.pdf / rich_aes256r5.pdf  空口令（AES-256 R6 / R5）→ 走 2.B 派生
生成需要 pypdf；夹具本身已入仓，跑测试不需要它。"""
import sys
from pypdf import PdfReader, PdfWriter


def derive(src, out, user_password, algorithm="RC4-128"):
    r = PdfReader(src)
    w = PdfWriter()
    for page in r.pages:
        w.add_page(page)
    if r.metadata:
        w.add_metadata(dict(r.metadata))
    w.encrypt(user_password=user_password, owner_password="owner-secret", algorithm=algorithm)
    with open(out, "wb") as f:
        w.write(f)
    print(out)


if __name__ == "__main__":
    base = sys.argv[1] if len(sys.argv) > 1 else "tests/data/pdf"
    derive(f"{base}/rich.pdf", f"{base}/rich_rc4.pdf", "")
    derive(f"{base}/rich.pdf", f"{base}/rich_locked.pdf", "secret")
    derive(f"{base}/rich.pdf", f"{base}/rich_aes.pdf", "", "AES-128")
    derive(f"{base}/rich.pdf", f"{base}/rich_aes256.pdf", "", "AES-256")
    derive(f"{base}/rich.pdf", f"{base}/rich_aes256r5.pdf", "", "AES-256-R5")
