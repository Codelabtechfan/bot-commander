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
        elif k not in txt.split("<activity", 1)[-1] if "<activity" in txt else True:
            txt = re.sub(r"<activity\b", "<activity " + k + '="' + v + '"', txt, count=1)
    if "WindowManagerPreference:FreeformWindowSize" not in txt:
        txt = txt.replace("</application>", META + "    </application>", 1)
    if txt != orig:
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
                if any(s in low for s in ("/androidtest/", "/external/", "/libavif/", "/src/androidtest")):
                    continue
                found.append(path)
    return found


def before_apk_build(ctx):
    roots = []
    for attr in ("dist_dir", "build_dir", "apk_dir"):
        v = getattr(ctx, attr, None)
        if v:
            roots.append(v)
    # also search common p4a layout next to cwd
    for extra in (os.getcwd(), os.path.join(os.getcwd(), ".buildozer")):
        roots.append(extra)
    seen = set()
    for root in roots:
        for path in _find_manifests(root):
            if path not in seen:
                seen.add(path)
                try:
                    if _patch_file(path):
                        print("p4a_hook: patched", path)
                except Exception as e:
                    print("p4a_hook: failed", path, e)
