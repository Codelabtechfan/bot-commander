#!/usr/bin/env python3
"""Fail the Android build if the packaged Python bundle is missing modules
needed to SCAN (import bleak / spherov2.scanner).

Unzips the APK, extracts libpybundle.so (a tarball) and assets/private.tar,
then checks that required pure-Python packages are present and that
importing them would not raise ModuleNotFoundError. Native Android
extensions (numpy, pygame, jnius) are only checked for presence — they
cannot be loaded on the CI host.
"""
from __future__ import annotations

import os
import sys
import tarfile
import tempfile
import traceback
import zipfile

# Pure-Python packages the SCAN path needs. typing_extensions is required
# by bleak 1.1.1 on CPython 3.11 (the p4a runtime). Buildozer does not
# install bleak's extras automatically, so it must be listed in requirements.
REQUIRED = (
    "typing_extensions",
    "bleak",
    "spherov2",
    "certifi",
    "transforms3d",
)

# Present in the bundle but ABI-specific; existence only.
NATIVE_OR_PROVIDED = (
    "numpy",
    "pygame",
    "jnius",
    "android",
    "pyjnius",
)



def _make_readable(path):
    """p4a tarballs often unpack dirs as 0o000, which blocks listdir on CI."""
    for root, dirs, files in os.walk(path, topdown=True):
        try:
            os.chmod(root, 0o755)
        except Exception:
            pass
        for name in files:
            try:
                os.chmod(os.path.join(root, name), 0o644)
            except Exception:
                pass


def _extract(apk, dest):
    z = zipfile.ZipFile(apk)
    pybundle = None
    for name in ("lib/x86_64/libpybundle.so", "lib/arm64-v8a/libpybundle.so"):
        if name in z.namelist():
            pybundle = name
            break
    if not pybundle:
        raise SystemExit("APK has no lib/*/libpybundle.so")
    bundle_path = os.path.join(dest, "libpybundle.so")
    with z.open(pybundle) as src, open(bundle_path, "wb") as out:
        out.write(src.read())
    with tarfile.open(bundle_path) as t:
        t.extractall(dest)
    _make_readable(dest)
    site = os.path.join(dest, "_python_bundle", "site-packages")
    stdlib = os.path.join(dest, "_python_bundle", "stdlib.zip")
    modules = os.path.join(dest, "_python_bundle", "modules")
    app = os.path.join(dest, "app")
    os.makedirs(app, exist_ok=True)
    if "assets/private.tar" in z.namelist():
        priv = os.path.join(dest, "private.tar")
        with z.open("assets/private.tar") as src, open(priv, "wb") as out:
            out.write(src.read())
        with tarfile.open(priv) as t:
            t.extractall(app)
        _make_readable(app)
    return site, stdlib, modules, app, pybundle


def _exists(roots, name):
    for root in roots:
        if not root or not os.path.exists(root):
            continue
        if root.endswith(".zip") and os.path.isfile(root):
            with zipfile.ZipFile(root) as z:
                prefix = name.replace(".", "/")
                if any(n == prefix + ".py" or n.startswith(prefix + "/") for n in z.namelist()):
                    return True
            continue
        cand = os.path.join(root, *name.split("."))
        if os.path.exists(cand) or os.path.exists(cand + ".py") or os.path.exists(cand + ".pyc"):
            return True
    return False


def main(argv):
    if len(argv) < 2:
        print("usage: check_apk_imports.py BotCommander-x.y.z.apk", file=sys.stderr)
        return 2
    apk = argv[1]
    if not os.path.isfile(apk):
        print("APK not found:", apk, file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory(prefix="apk-imports-") as tmp:
        site, stdlib, modules, app, which = _extract(apk, tmp)
        print("bundle:", which)
        print("site-packages:", sorted(os.listdir(site))[:80], "...")
        roots = [site, modules, app, stdlib]
        missing = [n for n in REQUIRED if not _exists(roots, n)]
        missing_native = [n for n in NATIVE_OR_PROVIDED if not _exists(roots, n)]
        if missing:
            print("MISSING required modules:", ", ".join(missing))
        if missing_native:
            print("MISSING native/provided modules (warning):", ", ".join(missing_native))
        # Import the pure-Python ones from the bundle on the host interpreter.
        sys.path[:0] = [p for p in (app, site, modules, stdlib) if p and os.path.exists(p)]
        failed = list(missing)
        for name in REQUIRED:
            if name in missing:
                continue
            try:
                __import__(name)
                print("import ok:", name)
            except ModuleNotFoundError as e:
                print("import FAILED:", name, e)
                failed.append(name)
            except Exception as e:
                # Native/ABI issues are acceptable; a missing module is not.
                print("import %s raised %s: %s (ignored if the package is present)" % (
                    name, type(e).__name__, e))
        # SCAN imports spherov2.scanner, which pulls bleak.
        try:
            import bleak  # noqa: F401
            print("import ok: bleak (full)")
        except ModuleNotFoundError as e:
            print("import bleak FAILED:", e)
            traceback.print_exc()
            failed.append("bleak")
        except Exception as e:
            print("import bleak raised %s: %s" % (type(e).__name__, e))
            # If the cause is a missing pure-Python dep, fail.
            msg = str(e)
            if "No module named" in msg or isinstance(e, ModuleNotFoundError):
                failed.append("bleak")

        if failed:
            print("FAIL APK Python bundle is missing:", ", ".join(sorted(set(failed))))
            return 1
        print("OK APK bundle has typing_extensions, bleak, spherov2, certifi, transforms3d")
        return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
