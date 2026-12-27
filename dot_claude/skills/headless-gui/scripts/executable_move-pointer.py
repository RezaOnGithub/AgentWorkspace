#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# ///
"""Move the pointer smoothly through screen points, as real input. For recordings and for programs that ignore
`xdotool mousemove`, which warps the pointer: no XInput2 raw motion event, so xeyes, for one, never notices.

Usage: move-pointer.py SECONDS X Y [X Y ...]     starts where the pointer is, slows down at each end
"""
import ctypes as C, os, sys, time

if len(sys.argv) < 4 or len(sys.argv) % 2:
    sys.exit(__doc__)
secs, xy = float(sys.argv[1]), [int(v) for v in sys.argv[2:]]
X, T = C.CDLL("libX11.so.6"), C.CDLL("libXtst.so.6")
# like env.sh: never the DISPLAY of a real desktop
X.XOpenDisplay.restype = C.c_void_p
X.XDefaultRootWindow.restype = C.c_ulong
dpy = X.XOpenDisplay((os.environ.get("HG_DISPLAY") or ":99").encode())
if not dpy:
    sys.exit("cannot open the display")
dpy = C.c_void_p(dpy)
i = [C.c_int() for _ in range(4)]; w = [C.c_ulong(), C.c_ulong()]; mask = C.c_uint()
X.XQueryPointer(dpy, C.c_ulong(X.XDefaultRootWindow(dpy)), *map(C.byref, w), *map(C.byref, i), C.byref(mask))
pts = [(i[0].value, i[1].value), *zip(xy[::2], xy[1::2])]
t0 = time.monotonic(); n = 0
while True:
    t = min((time.monotonic() - t0) / secs, 1) if secs > 0 else 1
    u = t * t * (3 - 2 * t) * (len(pts) - 1)               # smoothstep over the whole path
    k = min(int(u), len(pts) - 2); f = u - k
    (x0, y0), (x1, y1) = pts[k], pts[k + 1]
    T.XTestFakeMotionEvent(dpy, -1, round(x0 + (x1 - x0) * f), round(y0 + (y1 - y0) * f), C.c_ulong(0))
    X.XFlush(dpy)
    if t >= 1:
        break
    n += 1
    time.sleep(max(0, t0 + n / 240 - time.monotonic()))    # 240 a second, on a fixed clock
X.XCloseDisplay(dpy)
