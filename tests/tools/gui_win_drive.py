#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ================================================================
# gui_win_drive — 真窗口驱动小工具（Windows/Win32）
#
# 用途：给 tests/gui_real_click_gate.sh 这类门禁一个**稳定的 Win32 消息注入口**。
# 被测件是 bin/bsclient.exe 的真窗口（类名 ByteStreamWindow，标题 ByteStream Client）；
# 本工具只做「找窗 + 发消息 + 截图」，不解释读数 —— 判定在门禁脚本里。
#
# 子命令：
#   find                打印 hwnd（找不到回 1）
#   click X Y           鼠标 DOWN+UP（客户区坐标）
#   key VK              单键 DOWN+UP（虚拟键码，如 0x09 Tab / 0x0D Enter）
#   type TEXT           WM_CHAR 逐字符（UTF-16 码点）
#   shot OUT.PNG        按窗口矩形截屏
#   info                打印 hwnd / 客户区尺寸 / 矩形
#
# 注：SendMessage 直接进 WNDPROC（hub_win_message_loop 的 case 分支），
# 与真实硬件事件走的是同一条派发路径（xwin_dispatch）。
# ================================================================
import ctypes
import sys

u32 = ctypes.windll.user32
CLASS = b"ByteStreamWindow"
TITLE = b"ByteStream Client"

WM_LBUTTONDOWN = 0x0201
WM_LBUTTONUP = 0x0202
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_CHAR = 0x0102
MK_LBUTTON = 0x0001


def find():
    hwnd = u32.FindWindowA(CLASS, None)
    if hwnd:
        return hwnd
    # 类名兜底：按标题找（后端若换类名，门里会先红而不是静默错窗）
    return u32.FindWindowA(None, TITLE)


def lparam(x, y):
    return ((y & 0xFFFF) << 16) | (x & 0xFFFF)


def main():
    if len(sys.argv) < 2:
        print("usage: gui_win_drive.py find|info|click X Y|key VK|type TEXT|shot OUT", file=sys.stderr)
        return 2
    cmd = sys.argv[1]
    hwnd = find()
    if cmd == "find":
        if not hwnd:
            print("hwnd=0")
            return 1
        print("hwnd=%d" % hwnd)
        return 0
    if not hwnd:
        print("gui_win_drive: 找不到窗口（%s / %s）" % (CLASS.decode(), TITLE.decode()), file=sys.stderr)
        return 1
    if cmd == "origin":
        pt = ctypes.create_string_buffer(8)  # POINT(0,0)
        u32.ClientToScreen(hwnd, pt)
        ox, oy = ctypes.cast(pt, ctypes.POINTER(ctypes.c_long * 2)).contents
        print("hwnd=%d client_origin_screen=%d,%d" % (hwnd, ox, oy))
        return 0
    if cmd == "info":
        rect = ctypes.create_string_buffer(16)  # RECT
        u32.GetWindowRect(hwnd, rect)
        l, t, r, b = ctypes.cast(rect, ctypes.POINTER(ctypes.c_long * 4)).contents
        cli = ctypes.create_string_buffer(16)
        u32.GetClientRect(hwnd, cli)
        cl, ct, cr, cb = ctypes.cast(cli, ctypes.POINTER(ctypes.c_long * 4)).contents
        print("hwnd=%d rect=%d,%d,%d,%d client=%dx%d" % (hwnd, l, t, r, b, cr - cl, cb - ct))
        return 0
    if cmd == "click":
        x, y = int(sys.argv[2]), int(sys.argv[3])
        u32.SendMessageW(hwnd, WM_LBUTTONDOWN, MK_LBUTTON, lparam(x, y))
        u32.SendMessageW(hwnd, WM_LBUTTONUP, 0, lparam(x, y))
        return 0
    if cmd == "key":
        vk = int(sys.argv[2], 0)
        u32.SendMessageW(hwnd, WM_KEYDOWN, vk, 0)
        u32.SendMessageW(hwnd, WM_KEYUP, vk, 0)
        return 0
    if cmd == "type":
        for ch in sys.argv[2]:
            u32.SendMessageW(hwnd, WM_CHAR, ord(ch), 0)
        return 0
    if cmd == "diffcrop":
        # diffcrop X Y W H A.png B.png：两张截屏在**同一客户区矩形**内的异色像素数。
        # 用于「输入框里有没有出现/换掉字」这类行为断言 —— 不解释字形，只数变化。
        from PIL import Image, ImageChops
        x, y, w, h = (int(sys.argv[i]) for i in range(2, 6))
        a = Image.open(sys.argv[6]).convert("RGB")
        b = Image.open(sys.argv[7]).convert("RGB")
        rect = ctypes.create_string_buffer(16)
        u32.GetWindowRect(hwnd, rect)
        l, t, r, bt = ctypes.cast(rect, ctypes.POINTER(ctypes.c_long * 4)).contents
        pt = ctypes.create_string_buffer(8)
        u32.ClientToScreen(hwnd, pt)
        ox, oy = ctypes.cast(pt, ctypes.POINTER(ctypes.c_long * 2)).contents
        ax, ay = ox - l, oy - t          # 客户区原点在图像里的像素位
        box = (ax + x, ay + y, ax + x + w, ay + y + h)
        da = a.crop(box)
        db = b.crop(box)
        diff = ImageChops.difference(da, db)
        px = diff.load()
        cnt = 0
        for j in range(diff.size[1]):
            for i in range(diff.size[0]):
                if sum(px[i, j]) > 60:
                    cnt += 1
        print("diffcrop=%d" % cnt)
        return 0
    if cmd == "shot":
        from PIL import ImageGrab
        rect = ctypes.create_string_buffer(16)
        u32.GetWindowRect(hwnd, rect)
        l, t, r, b = ctypes.cast(rect, ctypes.POINTER(ctypes.c_long * 4)).contents
        img = ImageGrab.grab(bbox=(l, t, r, b))
        img.save(sys.argv[2])
        print("shot=%s %dx%d" % (sys.argv[2], r - l, b - t))
        return 0
    print("unknown cmd: %s" % cmd, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
