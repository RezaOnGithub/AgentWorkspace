"""bsx bridge: run Python inside a live Blender GUI session from outside.

Loaded with `blender --python bsx_bridge.py` (bsx does this for you). Listens on
the Unix socket named by $BSX_SOCK and runs each request on Blender's main
thread via bpy.app.timers, so bpy calls behave as they would from an operator.

Protocol: one request per connection. The client sends a JSON object
{"code": str, "filename": str} and shuts down its write side; the bridge
answers with {"ok": bool, "result": ..., "stdout": str, "stderr": str,
"error": traceback-or-absent}. Like a REPL, the value of a trailing expression
is returned as "result" (JSON if serializable, else repr). Globals persist
between requests.

Helpers available to evaluated code:
  bpy, C (bpy.context), D (bpy.data)
  in_area(type="VIEW_3D", region="WINDOW")  -> context manager (temp_override)
  ctx(type, region)                          -> the override dict itself
  ui()          windows/areas/regions with X11 screen rects [x, y, w, h]
  show_sidebar(type="VIEW_3D", show=True)  open/close an area's sidebar (N panel)
  show_tab(name, type="VIEW_3D")  switch an open sidebar to a tab; False if not drawn yet
  panels(space=None, region=None, category=None) registered Panel classes
  last_ops(n)   bl_idname of the last n registered (REGISTER) operators
"""

import ast
import contextlib
import io
import json
import os
import socket
import traceback

import bpy

SOCK = os.environ["BSX_SOCK"]
SCREEN_HEIGHT = int(os.environ["BSX_SCREEN_HEIGHT"])
POLL = 0.05


def ctx(area_type="VIEW_3D", region_type="WINDOW", window=None):
    """Context override dict for bpy.context.temp_override(**ctx())."""
    wins = [window] if window else list(bpy.context.window_manager.windows)
    for win in wins:
        for area in win.screen.areas:
            if area.type == area_type:
                region = next((r for r in area.regions if r.type == region_type), None)
                return dict(window=win, screen=win.screen, area=area, region=region)
    raise LookupError(f"no {area_type} area is open")


def in_area(area_type="VIEW_3D", region_type="WINDOW"):
    """`with in_area("VIEW_3D"): bpy.ops.view3d....()` for ops that need an area."""
    return bpy.context.temp_override(**ctx(area_type, region_type))


def _rect(win, item=None):
    # Blender measures from the bottom left: windows on the screen, areas and regions in
    # their window. X11 and xdotool measure from the top left of the screen.
    x, y, w, h = (item.x, item.y, item.width, item.height) if item else (0, 0, win.width, win.height)
    return [win.x + x, SCREEN_HEIGHT - (win.y + y + h), w, h]


def ui():
    """Describe every window, area and visible region, in screen pixels."""
    out = []
    for wi, win in enumerate(bpy.context.window_manager.windows):
        w = dict(index=wi, rect=_rect(win),
                 workspace=win.workspace.name, areas=[])
        for area in win.screen.areas:
            a = dict(type=area.type, ui_type=area.ui_type, rect=_rect(win, area), regions=[])
            for r in area.regions:
                if r.width <= 1 or r.height <= 1:
                    continue  # collapsed / hidden region
                d = dict(type=r.type, rect=_rect(win, r))
                tab = getattr(r, "active_panel_category", None)
                if tab and tab != "UNSUPPORTED":
                    d["tab"] = tab
                a["regions"].append(d)
            w["areas"].append(a)
        out.append(w)
    return out


def show_sidebar(area_type="VIEW_3D", show=True):
    """Open (or close) the sidebar (N panel) of the first `area_type` area.

    `bsx tab NAME` opens it and selects a tab.
    """
    area = ctx(area_type, "UI")["area"]
    area.spaces.active.show_region_ui = show
    area.tag_redraw()
    return show


def show_tab(name, area_type="VIEW_3D"):
    """Switch an open sidebar to tab `name`. False if Blender has not drawn the sidebar yet:
    until then Region.active_panel_category has no tabs to choose from and is read-only."""
    c = ctx(area_type, "UI")
    try:
        c["region"].active_panel_category = name
    except AttributeError:
        return False
    except TypeError as e:  # the message lists the tabs that exist
        raise LookupError(f"no tab {name!r}: {e}") from None
    c["area"].tag_redraw()
    return True


def panels(space=None, region=None, category=None):
    """Registered panels, optionally filtered; handy to check registration."""
    res = []
    for cls in bpy.types.Panel.__subclasses__():
        sp, rg = getattr(cls, "bl_space_type", ""), getattr(cls, "bl_region_type", "")
        cat = getattr(cls, "bl_category", "")
        if (space in (None, sp)) and (region in (None, rg)) and (category in (None, cat)):
            res.append(dict(id=cls.__name__, label=getattr(cls, "bl_label", ""),
                            space=sp, region=rg, category=cat))
    return res


def last_ops(n=10):
    """Operators recently run with bl_options containing 'REGISTER'."""
    return [op.bl_idname for op in list(bpy.context.window_manager.operators)[-n:]]


NS = dict(bpy=bpy, C=bpy.context, D=bpy.data, ctx=ctx, in_area=in_area, ui=ui,
          show_sidebar=show_sidebar, show_tab=show_tab, panels=panels, last_ops=last_ops)


def _run(code, filename="<bsx>"):
    out, err = io.StringIO(), io.StringIO()
    res = dict(ok=True)
    try:
        tree = ast.parse(code, filename, "exec")
        tail = None
        if tree.body and isinstance(tree.body[-1], ast.Expr):
            tail = ast.Expression(tree.body.pop().value)
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            exec(compile(tree, filename, "exec"), NS)
            if tail is not None:
                val = eval(compile(tail, filename, "eval"), NS)
                if val is not None:
                    try:
                        json.dumps(val)
                        res["result"] = val
                    except (TypeError, ValueError):
                        res["result"] = repr(val)
    except BaseException:  # noqa: BLE001 - SystemExit from user code too
        res["ok"] = False
        res["error"] = traceback.format_exc()
    res["stdout"], res["stderr"] = out.getvalue(), err.getvalue()
    return res


_srv = None


def _serve_one(conn):
    with conn:
        try:
            conn.setblocking(True)
            conn.settimeout(10)
            buf = b""
            while chunk := conn.recv(65536):
                buf += chunk
            req = json.loads(buf or b"{}")
            resp = _run(req.get("code", ""), req.get("filename", "<bsx>"))
        except Exception:  # noqa: BLE001
            resp = dict(ok=False, error=traceback.format_exc())
        with contextlib.suppress(OSError):
            conn.sendall(json.dumps(resp, default=repr).encode())


def _poll():
    try:
        while True:
            try:
                conn, _ = _srv.accept()
            except BlockingIOError:
                break
            _serve_one(conn)
    except Exception:  # noqa: BLE001 - never let the timer die
        traceback.print_exc()
    return POLL


def _start():
    global _srv
    os.makedirs(os.path.dirname(SOCK), exist_ok=True)
    with contextlib.suppress(FileNotFoundError):
        os.unlink(SOCK)
    _srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    old = os.umask(0o177)  # socket readable/writable by this user only
    try:
        _srv.bind(SOCK)
    finally:
        os.umask(old)
    _srv.listen(8)
    _srv.setblocking(False)
    bpy.app.timers.register(_poll, first_interval=POLL, persistent=True)
    print(f"[bsx] bridge listening on {SOCK}", flush=True)


# The splash screen swallows the first click and covers the UI. "keep" leaves the preference alone.
if os.environ.get("BSX_SPLASH", "hide") != "keep":
    bpy.context.preferences.view.show_splash = os.environ.get("BSX_SPLASH") == "show"

_start()
