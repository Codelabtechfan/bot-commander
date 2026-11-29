"""Window modes (Windowed / Full window / Fullscreen) + scaling of the fixed-size UI canvas to any window size."""
import json, os, sys
from compat import is_android

MODES = ["Windowed", "Full window", "Fullscreen"]
ANDROID_MODES = ["Windowed", "Fullscreen"]
BASE = (1180, 720)


def enable_dpi_awareness():
    """Stop Windows from blurry-stretching the window on high-DPI screens."""
    if os.name != "nt":
        return False
    try:
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            ctypes.windll.user32.SetProcessDPIAware()
        return True
    except Exception:
        return False


def fit(win, base=BASE):
    """Letterbox: returns (scale, (offset_x, offset_y), (scaled_w, scaled_h))."""
    w, h = max(1, int(win[0])), max(1, int(win[1]))
    s = min(w / base[0], h / base[1])
    sw, sh = int(base[0] * s), int(base[1] * s)
    return s, ((w - sw) // 2, (h - sh) // 2), (sw, sh)


def to_canvas(pos, win, base=BASE):
    s, (ox, oy), _ = fit(win, base)
    if s <= 0:
        return (0, 0)
    return (int((pos[0] - ox) / s), int((pos[1] - oy) / s))


def event_size(window, fallback=None):
    """The size mouse and finger events are measured in.

    On HiDPI, Android and ChromeOS the display *surface* can be 2x (or another
    scale) the SDL window. Pointer events are in window coordinates, so
    letterbox mapping must use the window size. Using the surface size makes
    the bottom-right of the UI unclickable.
    """
    try:
        import pygame
        ws = pygame.display.get_window_size()
        if ws and ws[0] > 0 and ws[1] > 0:
            return (int(ws[0]), int(ws[1]))
    except Exception:
        pass
    try:
        return tuple(window.get_size())
    except Exception:
        pass
    return tuple(fallback or BASE)


def map_finger(x, y, space, base=BASE):
    """Map SDL finger coords (0..1) onto the letterboxed canvas."""
    return to_canvas((float(x) * space[0], float(y) * space[1]), space, base)


def dedupe_clicks(clicks, radius=12):
    """Collapse MOUSE + FINGER duplicates from the same physical tap."""
    out = []
    r2 = radius * radius
    for c in clicks:
        if not any((c[0] - p[0]) ** 2 + (c[1] - p[1]) ** 2 <= r2 for p in out):
            out.append(c)
    return out


def pointer_hits(canvas_pos, rect):
    """rect is (x, y, w, h) or a pygame.Rect in canvas space."""
    x, y, w, h = rect[0], rect[1], rect[2], rect[3]
    return x <= canvas_pos[0] < x + w and y <= canvas_pos[1] < y + h


def modes_for(android=None):
    if android is None:
        android = is_android()
    return list(ANDROID_MODES if android else MODES)


def next_mode(cur, android=None):
    ms = modes_for(android)
    if cur not in ms:
        # A desktop "Full window" setting on Android becomes immersive fullscreen.
        if cur == "Full window" and "Fullscreen" in ms:
            return "Fullscreen"
        return ms[0]
    return ms[(ms.index(cur) + 1) % len(ms)]


class Settings:
    def __init__(self, path):
        self.path = path
        self.display = "Windowed"
        self.window_size = list(BASE)
        try:
            with open(path, encoding="utf-8") as f:
                d = json.load(f)
            if d.get("display") in MODES:
                self.display = d["display"]
            if is_android() and self.display == "Full window":
                self.display = "Fullscreen"
            ws = d.get("window_size")
            if isinstance(ws, list) and len(ws) == 2 and all(isinstance(v, int) and 320 <= v <= 10000 for v in ws):
                self.window_size = ws
        except Exception:
            pass

    def save(self):
        try:
            with open(self.path + ".tmp", "w", encoding="utf-8") as f:
                json.dump({"display": self.display, "window_size": self.window_size}, f)
            os.replace(self.path + ".tmp", self.path)
        except Exception:
            pass


def apply_mode(pygame, mode, window_size):
    """Create the window for a mode. The display subsystem is fully restarted first, because switching flags
    on an existing SDL window (esp. leaving fullscreen) can crash on Windows. Falls back to Windowed."""
    if is_android() and mode == "Full window":
        mode = "Fullscreen"
    try:
        return _apply(pygame, mode, window_size)
    except Exception:
        _log_exc("display mode %s failed" % mode)
        try:
            return _apply(pygame, "Windowed", list(BASE))
        except Exception:
            _log_exc("windowed fallback failed")
            pygame.display.init()
            return pygame.display.set_mode(BASE)


def _apply(pygame, mode, window_size):
    # Re-initialising the display can freeze or crash the SDL2 Android/ChromeOS
    # window; just resize the existing surface there.
    if is_android():
        if not pygame.display.get_init():
            pygame.display.init()
        try:
            desk = pygame.display.get_desktop_sizes()[0]
        except Exception:
            try:
                desk = pygame.display.get_window_size()
            except Exception:
                desk = tuple(window_size or BASE)
        flags = pygame.RESIZABLE
        if mode == "Fullscreen":
            # Exclusive SDL fullscreen is often ignored in a ChromeOS freeform
            # window; immersive system-bars are applied separately.
            flags = pygame.FULLSCREEN | pygame.RESIZABLE
        size = desk if mode != "Windowed" else (
            max(480, min((window_size or desk)[0], desk[0])),
            max(300, min((window_size or desk)[1], desk[1])),
        )
        if mode == "Windowed" and (size[0] < 480 or size[1] < 300):
            size = desk
        win = pygame.display.set_mode(size, flags)
        try:
            from droid_commander import APP, VERSION
            pygame.display.set_caption("%s %s" % (APP, VERSION))
        except Exception:
            pass
        set_immersive(mode == "Fullscreen")
        return win
    pygame.display.quit()
    for k in ("SDL_VIDEO_WINDOW_POS", "SDL_VIDEO_CENTERED"):
        os.environ.pop(k, None)
    if mode == "Full window":
        os.environ["SDL_VIDEO_WINDOW_POS"] = "0,0"
    elif mode == "Windowed":
        os.environ["SDL_VIDEO_CENTERED"] = "1"
    pygame.display.init()
    try:
        desk = pygame.display.get_desktop_sizes()[0]
    except Exception:
        desk = BASE
    if mode == "Fullscreen":
        win = pygame.display.set_mode(desk, pygame.FULLSCREEN)
    elif mode == "Full window":
        win = pygame.display.set_mode(desk, pygame.NOFRAME)
    else:
        size = (max(480, min(window_size[0], desk[0])), max(300, min(window_size[1], desk[1] - 60)))
        win = pygame.display.set_mode(size, pygame.RESIZABLE)
    try:
        from droid_commander import APP, VERSION
        pygame.display.set_caption("%s %s" % (APP, VERSION))
    except Exception:
        pass
    return win


def set_immersive(enabled):
    """Hide or show Android/ChromeOS system bars. Returns True if the request was sent."""
    if not is_android():
        return False
    try:
        from jnius import autoclass, PythonJavaClass, java_method
        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        activity = PythonActivity.mActivity
        if activity is None:
            return False

        def _apply_flags():
            window = activity.getWindow()
            # API 30+: WindowInsetsController. Older: SYSTEM_UI flags.
            try:
                controller = window.getInsetsController()
                if controller is not None:
                    WindowInsets = autoclass("android.view.WindowInsets")
                    typ = WindowInsets.Type.statusBars() | WindowInsets.Type.navigationBars()
                    WindowInsetsController = autoclass("android.view.WindowInsetsController")
                    if enabled:
                        controller.hide(typ)
                        controller.setSystemBarsBehavior(
                            WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
                        )
                    else:
                        controller.show(typ)
                    return
            except Exception:
                pass
            View = autoclass("android.view.View")
            decor = window.getDecorView()
            if enabled:
                flags = (
                    View.SYSTEM_UI_FLAG_FULLSCREEN
                    | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                    | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
                    | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                    | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
                    | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
                )
            else:
                flags = View.SYSTEM_UI_FLAG_VISIBLE
            decor.setSystemUiVisibility(flags)

        try:
            from android.runnable import run_on_ui_thread

            @run_on_ui_thread
            def _run():
                _apply_flags()

            _run()
            return True
        except Exception:
            class _R(PythonJavaClass):
                __javainterfaces__ = ["java/lang/Runnable"]

                def __init__(self, fn):
                    super(_R, self).__init__()
                    self.fn = fn

                @java_method("()V")
                def run(self):
                    self.fn()

            activity.runOnUiThread(_R(_apply_flags))
            return True
    except Exception:
        _log_exc("immersive mode")
        return False


def copy_text(text):
    """Copy text to the clipboard. Returns (ok, how_or_error)."""
    text = text if isinstance(text, str) else str(text)
    if is_android():
        try:
            from jnius import autoclass
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            Context = autoclass("android.content.Context")
            ClipData = autoclass("android.content.ClipData")
            activity = PythonActivity.mActivity
            cm = activity.getSystemService(Context.CLIPBOARD_SERVICE)
            cm.setPrimaryClip(ClipData.newPlainText("Bot Commander", text))
            return True, "clipboard"
        except Exception as e:
            return False, str(e)
    try:
        import pygame
        if hasattr(pygame, "scrap"):
            if not pygame.display.get_init():
                pygame.display.init()
            if not pygame.scrap.get_init():
                pygame.scrap.init()
            pygame.scrap.put(pygame.SCRAP_TEXT, text.encode("utf-8"))
            return True, "clipboard"
    except Exception:
        pass
    try:
        import tkinter
        r = tkinter.Tk(); r.withdraw()
        r.clipboard_clear(); r.clipboard_append(text); r.update(); r.destroy()
        return True, "clipboard"
    except Exception:
        pass
    for cmd in (
        ["wl-copy"],
        ["xclip", "-selection", "clipboard"],
        ["xsel", "--clipboard", "--input"],
        ["pbcopy"],
        ["clip"],
    ):
        try:
            import subprocess
            subprocess.run(cmd, input=text.encode("utf-8"), check=True, timeout=3)
            return True, cmd[0]
        except Exception:
            continue
    return False, "no clipboard"


def share_text(text, title="Bot Commander log"):
    """Open the Android share sheet. On desktop, falls back to copy_text."""
    text = text if isinstance(text, str) else str(text)
    if is_android():
        try:
            from jnius import autoclass
            Intent = autoclass("android.content.Intent")
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            intent = Intent(Intent.ACTION_SEND)
            intent.setType("text/plain")
            intent.putExtra(Intent.EXTRA_SUBJECT, title)
            intent.putExtra(Intent.EXTRA_TEXT, text)
            chooser = Intent.createChooser(intent, title)
            PythonActivity.mActivity.startActivity(chooser)
            return True, "share"
        except Exception as e:
            return False, str(e)
    return copy_text(text)


def _log_exc(msg):
    try:
        import traceback
        from droid_commander import log
        log(msg + ": " + traceback.format_exc())
    except Exception:
        pass
