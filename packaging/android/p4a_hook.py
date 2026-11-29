"""python-for-android hook: ChromeOS-friendly manifest (touchscreen not required, resizable)."""
import os, re

FEATURES = """
    <uses-feature android:name="android.hardware.touchscreen" android:required="false" />
    <uses-feature android:name="android.hardware.touchscreen.multitouch" android:required="false" />
    <uses-feature android:name="android.hardware.telephony" android:required="false" />
    <uses-feature android:name="android.hardware.bluetooth" android:required="false" />
    <uses-feature android:name="android.hardware.bluetooth_le" android:required="false" />
    <uses-feature android:name="android.hardware.gamepad" android:required="false" />
    <uses-feature android:name="android.hardware.wifi" android:required="false" />
"""

ACTIVITY_ATTRS = {
    "android:resizeableActivity": "true",
    "android:screenOrientation": "fullSensor",
    "android:configChanges": "orientation|keyboard|keyboardHidden|screenSize|smallestScreenSize|screenLayout|uiMode|navigation|density",
}

APP_ATTRS = {
    "android:resizeableActivity": "true",
    "android:isGame": "true",
}

META = """
        <meta-data android:name="WindowManagerPreference:FreeformWindowSize" android:value="tablet" />
        <meta-data android:name="WindowManagerPreference:FreeformWindowOrientation" android:value="landscape" />
"""


def _patch_file(path):
    if not path or not os.path.isfile(path):
        return False
    txt = open(path, encoding="utf-8").read()
    orig = txt
    if "android.hardware.touchscreen" not in txt:
        txt = txt.replace("<application", FEATURES + "    <application", 1)
        if FEATURES.strip() not in txt and "<manifest" in txt:
            txt = txt.replace("</manifest>", FEATURES + "</manifest>", 1)
    for k, v in APP_ATTRS.items():
        if re.search(k + r'\s*=', txt) is None:
            txt = re.sub(r"<application\b", "<application " + k + '="' + v + '"', txt, count=1)
        else:
            txt = re.sub(k + r'="[^"]*"', k + '="' + v + '"', txt)
    for k, v in ACTIVITY_ATTRS.items():
        if k == "android:configChanges" and "android:configChanges" in txt:
            # merge our tokens into existing configChanges on the launch activity
            def _merge(m):
                have = set(m.group(1).split("|"))
                want = set(v.split("|"))
                return 'android:configChanges="' + "|".join(sorted(have | want)) + '"'
            txt = re.sub(r'android:configChanges="([^"]*)"', _merge, txt, count=1)
        elif k == "android:screenOrientation" and "android:screenOrientation" in txt:
            # p4a writes a single orientation first; replace it with fullSensor
            txt = re.sub(r'android:screenOrientation="[^"]*"', k + '="' + v + '"', txt, count=1)
        elif k not in txt.split("<activity", 1)[-1] if "<activity" in txt else True:
            txt = re.sub(r"<activity\b", "<activity " + k + '="' + v + '"', txt, count=1)
    if "WindowManagerPreference:FreeformWindowSize" not in txt:
        txt = txt.replace("</application>", META + "    </application>", 1)
    # buildozer's extra_manifest_application_arguments can leave \ " in the file
    txt = txt.replace('\\"', '"').replace('\"', '"')
    if txt != orig:
        try:
            import xml.etree.ElementTree as ET
            ET.fromstring(txt)
        except Exception as e:
            print("p4a_hook: refusing to write invalid XML to", path, ":", e)
            return False
        open(path, "w", encoding="utf-8").write(txt)
        return True
    return False


def _find_manifests(root):
    found = []
    if not root or not os.path.isdir(root):
        return found
    for dirpath, _, files in os.walk(root):
        for n in files:
            if n == "AndroidManifest.xml":
                path = os.path.join(dirpath, n)
                low = path.replace("\\", "/").lower()
                # skip third-party / test manifests inside SDL and image libs
                if any(s in low for s in (
                    "/androidtest/", "/external/", "/libavif/", "/src/androidtest",
                    "/build/intermediates/", "/packaged_manifests/", "/merged_manifest",
                    "/merged_manifests/",
                )):
                    continue
                found.append(path)
    return found


def _patch_all(ctx, when):
    """Patch every app manifest we can see. p4a writes src/main/AndroidManifest.xml
    during parse_args_and_make_package, which is AFTER before_apk_build, so
    after_apk_build / before_apk_assemble are the hooks that actually catch it.
    """
    roots = []
    for attr in ("dist_dir", "build_dir", "apk_dir"):
        v = getattr(ctx, attr, None)
        if v:
            roots.append(v)
    # cwd is the dist dir during apk packaging
    for extra in (os.getcwd(), os.path.join(os.getcwd(), "src", "main"),
                  os.path.join(os.getcwd(), ".buildozer")):
        roots.append(extra)
    # Prefer the gradle app manifest if it already exists
    preferred = [
        os.path.join(os.getcwd(), "src", "main", "AndroidManifest.xml"),
    ]
    dist = getattr(ctx, "dist_dir", None)
    if dist:
        preferred.append(os.path.join(dist, "src", "main", "AndroidManifest.xml"))
    seen = set()
    paths = list(preferred)
    for root in roots:
        paths.extend(_find_manifests(root))
    for path in paths:
        if not path or path in seen or not os.path.isfile(path):
            continue
        seen.add(path)
        try:
            if _patch_file(path):
                print("p4a_hook: patched (%s)" % when, path)
        except Exception as e:
            print("p4a_hook: failed (%s)" % when, path, e)



def _bleak_java_src():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "bleak-java")


BLEAK_JAVA_REL = os.path.join("com", "github", "hbldh", "bleak")
BLEAK_JAVA_FILES = ("PythonScanCallback.java", "PythonBluetoothGattCallback.java")


def _inject_bleak_java(ctx, when):
    """Copy bleak's p4android Java helpers into every Java source tree we can
    find, so they are compiled into classes.dex even if --add-source is dropped.
    """
    src_root = os.path.join(_bleak_java_src(), BLEAK_JAVA_REL)
    if not os.path.isdir(src_root):
        print("p4a_hook: bleak java helpers missing at", src_root)
        return
    dest_roots = []
    for attr in ("javaclass_dir", "dist_dir", "build_dir"):
        v = getattr(ctx, attr, None) if ctx is not None else None
        if v:
            dest_roots.append(v)
    dest_roots.extend((
        os.getcwd(),
        os.path.join(os.getcwd(), "src", "main", "java"),
        os.path.join(os.getcwd(), "src", "main"),
    ))
    dist = getattr(ctx, "dist_dir", None) if ctx is not None else None
    if dist:
        dest_roots.append(os.path.join(dist, "src", "main", "java"))
        dest_roots.append(os.path.join(dist, "src", "main"))
        dest_roots.append(getattr(ctx, "javaclass_dir", None))
    # Search for existing src/main/java trees
    for root in list(dest_roots):
        if root and os.path.isdir(root):
            for dirpath, dirnames, _ in os.walk(root):
                if dirpath.replace("\\", "/").endswith("/src/main/java"):
                    dest_roots.append(dirpath)
    copied = []
    seen = set()
    for root in dest_roots:
        if not root:
            continue
        # If this is already a .../java dir, use it; if it contains src/main, prefer that.
        candidates = [root]
        for c in (
            os.path.join(root, "src", "main", "java"),
            os.path.join(root, "java"),
        ):
            candidates.append(c)
        for base in candidates:
            # Only write into a tree that already looks like a java src root, or javaclass_dir
            looks_java = (
                base.replace("\\", "/").endswith("/java")
                or (ctx is not None and base == getattr(ctx, "javaclass_dir", None))
            )
            if not looks_java:
                continue
            dest = os.path.join(base, BLEAK_JAVA_REL)
            key = os.path.abspath(dest)
            if key in seen:
                continue
            seen.add(key)
            try:
                os.makedirs(dest, exist_ok=True)
                import shutil
                for name in BLEAK_JAVA_FILES:
                    shutil.copy2(os.path.join(src_root, name), os.path.join(dest, name))
                copied.append(dest)
            except Exception as e:
                print("p4a_hook: java copy failed (%s)" % when, dest, e)
    print("p4a_hook: bleak java helpers copied (%s) to" % when, copied or "(no dest found)")


def before_apk_build(ctx):
    _inject_bleak_java(ctx, "before_apk_build")
    _patch_all(ctx, "before_apk_build")


def after_apk_build(ctx):
    _inject_bleak_java(ctx, "after_apk_build")
    _patch_all(ctx, "after_apk_build")


def before_apk_assemble(ctx):
    _inject_bleak_java(ctx, "before_apk_assemble")
    _patch_all(ctx, "before_apk_assemble")
