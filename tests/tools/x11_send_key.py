#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""往一个真 X11 窗口注入一次 KeyPress（XSendEvent），给 `tests/gui_x11_key_gate.sh` 用。

用法：python3 tests/tools/x11_send_key.py <窗口标题> <keysym 名> [Shift] [Ctrl] [Alt]

为什么不引 xdotool：本机没有，也不该为一个探针添外部依赖。
ctypes 直接调 libX11：按标题找窗口（XQueryTree + XFetchName），
XStringToKeysym → XKeysymToKeycode，再构造 XKeyEvent 交给 XSendEvent。
事件走的是服务器投递路径，与真按键一样进客户端的 KeyPress 队列。
"""
import ctypes
import ctypes.util
import sys
import time

MODS = {"Shift": 1, "Ctrl": 4, "Alt": 8}   # X11 的 ShiftMask / ControlMask / Mod1Mask


class XKeyEvent(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_int),
        ("serial", ctypes.c_ulong),
        ("send_event", ctypes.c_int),
        ("display", ctypes.c_void_p),
        ("window", ctypes.c_ulong),
        ("root", ctypes.c_ulong),
        ("subwindow", ctypes.c_ulong),
        ("time", ctypes.c_ulong),
        ("x", ctypes.c_int),
        ("y", ctypes.c_int),
        ("x_root", ctypes.c_int),
        ("y_root", ctypes.c_int),
        ("state", ctypes.c_uint),
        ("keycode", ctypes.c_uint),
        ("same_screen", ctypes.c_int),
    ]


class XEvent(ctypes.Union):
    _fields_ = [("type", ctypes.c_int), ("xkey", XKeyEvent), ("pad", ctypes.c_char * 192)]


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    title = sys.argv[1].encode()
    ks_name = sys.argv[2].encode()
    mod = 0
    for name in sys.argv[3:]:
        mod |= MODS.get(name, 0)

    x = ctypes.CDLL(ctypes.util.find_library("X11") or "libX11.so.6")
    x.XOpenDisplay.restype = ctypes.c_void_p
    x.XOpenDisplay.argtypes = [ctypes.c_char_p]
    x.XDefaultRootWindow.restype = ctypes.c_ulong
    x.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
    x.XQueryTree.argtypes = [ctypes.c_void_p, ctypes.c_ulong,
                            ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_ulong),
                            ctypes.POINTER(ctypes.POINTER(ctypes.c_ulong)),
                            ctypes.POINTER(ctypes.c_uint)]
    x.XFetchName.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_char_p)]
    x.XStringToKeysym.restype = ctypes.c_ulong
    x.XStringToKeysym.argtypes = [ctypes.c_char_p]
    x.XKeysymToKeycode.restype = ctypes.c_ubyte
    x.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
    x.XSendEvent.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int,
                            ctypes.c_long, ctypes.POINTER(XEvent)]
    x.XFlush.argtypes = [ctypes.c_void_p]

    dpy = x.XOpenDisplay(None)
    if not dpy:
        print("x11_send_key: 打不开 DISPLAY", file=sys.stderr)
        return 1
    root = x.XDefaultRootWindow(dpy)

    # 等窗口出现（探针刚起时 X 连接/建窗可能还没完成），最多 10 秒。
    target = 0
    for _ in range(100):
        rr, par = ctypes.c_ulong(), ctypes.c_ulong()
        kids = ctypes.POINTER(ctypes.c_ulong)()
        n = ctypes.c_uint()
        if x.XQueryTree(dpy, root, ctypes.byref(rr), ctypes.byref(par),
                        ctypes.byref(kids), ctypes.byref(n)):
            for i in range(n.value):
                name = ctypes.c_char_p()
                if x.XFetchName(dpy, kids[i], ctypes.byref(name)) and name.value == title:
                    target = kids[i]
                    break
        if target:
            break
        time.sleep(0.1)
    if not target:
        print("x11_send_key: 找不到窗口 %r" % title.decode(), file=sys.stderr)
        return 1

    ks = x.XStringToKeysym(ks_name)
    kc = x.XKeysymToKeycode(dpy, ks)
    if not kc:
        print("x11_send_key: keysym 不在本键表 %r" % ks_name.decode(), file=sys.stderr)
        return 1

    ev = XEvent()
    ctypes.memset(ctypes.byref(ev), 0, ctypes.sizeof(ev))
    ev.xkey.type = 2            # KeyPress
    ev.xkey.display = dpy
    ev.xkey.window = target
    ev.xkey.root = root
    ev.xkey.subwindow = 0
    ev.xkey.time = 0
    ev.xkey.x = 10
    ev.xkey.y = 10
    ev.xkey.x_root = 10
    ev.xkey.y_root = 10
    ev.xkey.state = mod
    ev.xkey.keycode = kc
    ev.xkey.same_screen = 1
    x.XSendEvent(dpy, target, 1, 1 << 0, ctypes.byref(ev))   # propagate, KeyPressMask
    x.XFlush(dpy)
    return 0


if __name__ == "__main__":
    sys.exit(main())
