"""Make bleak's Android Java helpers resolvable off the Python main thread.

jnius uses JNI FindClass. A Python threading.Thread is a native thread that
pyjnius attaches to the JVM, so FindClass uses the system/boot ClassLoader and
cannot see APK classes such as com.github.hbldh.bleak.PythonScanCallback.

A Java Thread that enters Python through org.jnius.NativeInvocationHandler
(loaded by the app ClassLoader) makes FindClass use the app loader, so the
same classes resolve. The GUI SCAN button and connect paths must run bleak
work this way; calling find_toys on the activity thread is not enough.
"""
from __future__ import annotations

import threading
import traceback

from compat import is_android

_BLEAK_JAVA = (
    "com.github.hbldh.bleak.PythonScanCallback",
    "com.github.hbldh.bleak.PythonScanCallback$Interface",
    "com.github.hbldh.bleak.PythonBluetoothGattCallback",
    "com.github.hbldh.bleak.PythonBluetoothGattCallback$Interface",
)

_tls = threading.local()
_init_lock = threading.Lock()
_initialized = False
_python_main = None
_app_classloader = None
_FnRunnable = None
_live = []  # prevent Java Runnable / Thread from being GC'd mid-run


class _JavaThreadWrap:
    """Present a Python threading.Thread-like join(timeout_seconds) API."""

    def __init__(self, jt):
        self._jt = jt
        self.name = str(jt.getName()) if hasattr(jt, "getName") else "java-thread"
        self.daemon = True

    def join(self, timeout=None):
        if timeout is None:
            self._jt.join()
        else:
            self._jt.join(int(max(1, float(timeout) * 1000)))

    def is_alive(self):
        try:
            return bool(self._jt.isAlive())
        except Exception:
            return False


def _log(msg):
    try:
        from droid_commander import log
        log(msg)
    except Exception:
        try:
            print(msg)
        except Exception:
            pass


def _runnable_cls():
    global _FnRunnable
    if _FnRunnable is not None:
        return _FnRunnable
    from jnius import PythonJavaClass, java_method

    class FnRunnable(PythonJavaClass):
        # java.lang.Runnable is a framework type; the system loader can
        # resolve it even on a native-attached Python thread.
        __javainterfaces__ = ["java/lang/Runnable"]

        def __init__(self, cb):
            super().__init__()
            self._cb = cb

        @java_method("()V")
        def run(self):
            self._cb()

    _FnRunnable = FnRunnable
    return _FnRunnable


def init_android_bleak_jni():
    """Call once on the activity / Python main thread, before any worker scan."""
    global _initialized, _python_main, _app_classloader
    if not is_android():
        return False
    with _init_lock:
        if _initialized:
            return True
        from jnius import autoclass
        _python_main = threading.current_thread()
        activity = autoclass("org.kivy.android.PythonActivity").mActivity
        if activity is None:
            raise RuntimeError("PythonActivity.mActivity is not ready")
        loader = activity.getClassLoader()
        _app_classloader = loader
        autoclass("java.lang.Thread").currentThread().setContextClassLoader(loader)
        for name in _BLEAK_JAVA:
            cls = autoclass(name)
            _log("preload %s -> %s" % (name, cls))
        # Importing defs runs the same autoclass names bleak will use later.
        from bleak.backends.p4android import defs as _defs  # noqa: F401
        _initialized = True
        _log("android bleak JNI helpers preloaded on %s" % _python_main.name)
        return True


def _set_thread_loader():
    if _app_classloader is None:
        return
    try:
        from jnius import autoclass
        autoclass("java.lang.Thread").currentThread().setContextClassLoader(_app_classloader)
    except Exception:
        pass


def start_app_java_thread(target, name="botcommander-ble"):
    """Start a Java thread that runs the Python target with the app ClassLoader."""
    if not is_android():
        t = threading.Thread(target=target, name=name, daemon=True)
        t.start()
        return t
    init_android_bleak_jni()

    def body():
        _tls.on_app_java_thread = True
        _set_thread_loader()
        try:
            target()
        except Exception:
            traceback.print_exc()
        finally:
            _tls.on_app_java_thread = False

    runnable = _runnable_cls()(body)
    jt = autoclass_thread()(runnable, name)
    _live.append((runnable, jt))
    if len(_live) > 32:
        del _live[:-16]
    jt.start()
    return _JavaThreadWrap(jt)


def autoclass_thread():
    from jnius import autoclass
    return autoclass("java.lang.Thread")


def run_with_app_classloader(fn):
    """Run fn where JNI FindClass can see APK classes. No-op off Android."""
    if not is_android():
        return fn()
    init_android_bleak_jni()
    if getattr(_tls, "on_app_java_thread", False):
        _set_thread_loader()
        return fn()
    # Already on the activity thread: FindClass works here, but the GUI must
    # stay responsive, so callers typically hop from a worker. If the caller
    # is the main thread (startup checks), run inline.
    if _python_main is not None and threading.current_thread() is _python_main:
        _set_thread_loader()
        return fn()

    box = {}
    done = threading.Event()

    def body():
        _tls.on_app_java_thread = True
        _set_thread_loader()
        try:
            box["v"] = fn()
            box["ok"] = True
        except Exception as e:
            box["ok"] = False
            box["e"] = e
            box["tb"] = traceback.format_exc()
        finally:
            _tls.on_app_java_thread = False
            done.set()

    runnable = _runnable_cls()(body)
    jt = autoclass_thread()(runnable, "botcommander-ble-job")
    _live.append((runnable, jt))
    jt.start()
    if not done.wait(120):
        raise TimeoutError("app-classloader Java thread did not finish")
    if not box.get("ok"):
        err = box.get("e") or RuntimeError("app-classloader job failed")
        raise err
    return box.get("v")
