#!/bin/bash
# Install the APK on an already-booted emulator, launch --scan-test, and fail
# if SCAN hits ClassNotFoundException / ImportError / a JVM class error.
# "Bluetooth unavailable/off" is an acceptable result (logged exactly).
set -euo pipefail

PKG="org.codelabtechfan.botcommander"
ACTIVITY="$PKG/org.kivy.android.PythonActivity"
TIMEOUT="${SCAN_TEST_TIMEOUT:-120}"

APK="${1:-}"
if [[ -z "$APK" ]]; then
    APK=$(ls dist/android/BotCommander-*.apk 2>/dev/null | grep -v debug | head -n1 || true)
    if [[ -z "$APK" ]]; then
        APK=$(ls dist/android/*.apk 2>/dev/null | head -n1 || true)
    fi
fi
if [[ -z "$APK" || ! -f "$APK" ]]; then
    echo "FAIL: no APK found to install (looked in dist/android)" >&2
    ls -la dist/android 2>/dev/null || true
    exit 1
fi
echo "Using APK: $APK ($(wc -c < "$APK") bytes)"

echo "Waiting for adb device..."
adb wait-for-device
# boot_completed can flip after wait-for-device; give it a real window.
for i in $(seq 1 90); do
    boot=$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')
    if [[ "$boot" == "1" ]]; then
        echo "Emulator booted (waited ${i}s after adb connect)"
        break
    fi
    sleep 2
    if [[ $i -eq 90 ]]; then
        echo "FAIL: emulator did not reach boot_completed" >&2
        adb devices -l || true
        exit 1
    fi
done
# A short settle so package manager is up
sleep 3
adb shell echo ok >/dev/null
adb shell input keyevent KEYCODE_WAKEUP >/dev/null 2>&1 || true
adb shell input keyevent KEYCODE_MENU >/dev/null 2>&1 || true

grant_perms() {
    echo "Granting Bluetooth / location permissions (ignore unsupported ones)"
    for perm in \
        android.permission.ACCESS_FINE_LOCATION \
        android.permission.ACCESS_COARSE_LOCATION \
        android.permission.ACCESS_BACKGROUND_LOCATION \
        android.permission.BLUETOOTH \
        android.permission.BLUETOOTH_ADMIN \
        android.permission.BLUETOOTH_SCAN \
        android.permission.BLUETOOTH_CONNECT \
        android.permission.INTERNET \
        android.permission.ACCESS_NETWORK_STATE
    do
        adb shell pm grant "$PKG" "$perm" 2>/dev/null || true
    done
    adb shell appops set "$PKG" ACCESS_FINE_LOCATION allow 2>/dev/null || true
    adb shell appops set "$PKG" ACCESS_COARSE_LOCATION allow 2>/dev/null || true
    adb shell appops set "$PKG" ACCESS_BACKGROUND_LOCATION allow 2>/dev/null || true
    adb shell svc bluetooth enable 2>/dev/null || true
    adb shell settings put global bluetooth_on 1 2>/dev/null || true
    adb shell cmd bluetooth_manager enable 2>/dev/null || true
}

# Bleak's p4android scanner waits forever on a permission callback.
# Tap Allow / "While using the app" if a system dialog is showing.
tap_permission_allow() {
    adb shell uiautomator dump /sdcard/uidump.xml >/dev/null 2>&1 || return 0
    adb pull /sdcard/uidump.xml uidump.xml >/dev/null 2>&1 || return 0
    python3 - <<'PY' || true
import re, pathlib, subprocess
p = pathlib.Path("uidump.xml")
if not p.exists():
    raise SystemExit(0)
xml = p.read_text(errors="replace")
labels = (
    "allow all the time",
    "while using the app",
    "allow only while using the app",
    "allow anyway",
    "allow",
)
best = None
for m in re.finditer(r"<node[^>]*/?>", xml):
    node = m.group(0)
    tm = re.search(r'\btext="([^"]*)"', node)
    bm = re.search(r'\bbounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', node)
    if not tm or not bm:
        continue
    text = tm.group(1).strip().lower()
    if not text:
        continue
    x1, y1, x2, y2 = map(int, bm.groups())
    for i, lab in enumerate(labels):
        if text == lab:
            cand = (i, (x1 + x2) // 2, (y1 + y2) // 2, tm.group(1))
            if best is None or cand[0] < best[0]:
                best = cand
            break
if best:
    print("Tapping permission button %r at %s,%s" % (best[3], best[1], best[2]))
    subprocess.run(["adb", "shell", "input", "tap", str(best[1]), str(best[2])], check=False)
PY
}

echo "Installing $APK"
# -g grants all runtime permissions declared in the manifest. Retry once if
# the package manager is briefly busy. Permissions MUST be granted after the
# package exists; granting beforehand is a no-op on a fresh emulator.
if ! adb install -r -t -g "$APK"; then
    sleep 5
    adb install -r -t -g "$APK"
fi
grant_perms

LOG=emu_scan_logcat.txt
: > "$LOG"
adb logcat -c || true
# Keep a full logcat running so we do not miss python / JNI lines.
adb logcat -v time > "$LOG" 2>/dev/null &
LOGCAT_PID=$!
trap 'kill $LOGCAT_PID >/dev/null 2>&1 || true' EXIT

echo "Starting scan-test activity"
adb shell am start -n "$ACTIVITY" --es scan_test 1 --es args "--scan-test"
# Re-grant immediately after launch in case the installer -g missed one,
# then dismiss a permission dialog if bleak still prompted.
grant_perms
tap_permission_allow

found=0
for i in $(seq 1 "$TIMEOUT"); do
    if grep -E 'SCAN_TEST( RESULT)?:' "$LOG" >/dev/null 2>&1; then
        found=1
        break
    fi
    # If the process crashed hard, don't wait the full timeout
    if grep -E 'ClassNotFoundException|FATAL EXCEPTION' "$LOG" >/dev/null 2>&1; then
        if ! grep -E 'SCAN_TEST( RESULT)?:' "$LOG" >/dev/null 2>&1; then
            # Give Python a couple of extra seconds to print SCAN_TEST FAIL
            sleep 3
        fi
        if grep -E 'SCAN_TEST( RESULT)?:' "$LOG" >/dev/null 2>&1; then
            found=1
        fi
        break
    fi
    # Retry grants / Allow taps early while bleak may be waiting on a dialog
    if [[ $i -le 25 && $((i % 2)) -eq 0 ]]; then
        adb shell pm grant "$PKG" android.permission.ACCESS_FINE_LOCATION 2>/dev/null || true
        adb shell pm grant "$PKG" android.permission.ACCESS_COARSE_LOCATION 2>/dev/null || true
        tap_permission_allow
    fi
    sleep 1
done

# Flush a last dump in case the background logcat is slightly behind
sleep 1
kill "$LOGCAT_PID" >/dev/null 2>&1 || true
wait "$LOGCAT_PID" 2>/dev/null || true
trap - EXIT
# Also merge a snapshot dump so we do not lose the last lines
adb logcat -d -v time >> "${LOG}.tail" 2>/dev/null || true
if [[ -s "${LOG}.tail" ]]; then
    cat "${LOG}.tail" >> "$LOG" || true
    rm -f "${LOG}.tail"
fi

echo "======= logcat (relevant) ======="
grep -E 'SCAN_TEST|BotCommander|ClassNotFound|ImportError|ModuleNotFound|JVM exception|PythonScanCallback|FATAL EXCEPTION|AndroidRuntime|python' "$LOG" | grep -v -E 'memtrack|wifi_forwarder|netmgr' | tail -n 120 || true
echo "======= end relevant logcat ======="

if ! grep -E 'SCAN_TEST( RESULT)?:' "$LOG" >/dev/null 2>&1; then
    echo "FAIL: app did not report a SCAN_TEST result within ${TIMEOUT}s" >&2
    if grep -E 'ClassNotFoundException|NoClassDefFoundError|ModuleNotFoundError|No module named' "$LOG" >/dev/null 2>&1; then
        echo "FAIL: ClassNotFoundException / ImportError in logcat" >&2
    fi
    echo "----- last 200 logcat lines -----"
    tail -n 200 "$LOG" || true
    exit 1
fi

# Collect every SCAN_TEST line for the release report
echo "======= SCAN_TEST lines ======="
grep -E 'SCAN_TEST' "$LOG" | tee emu_scan_result.txt
echo "======= end SCAN_TEST lines ======="

if grep -E 'SCAN_TEST FAIL|ClassNotFoundException|NoClassDefFoundError|ModuleNotFoundError' "$LOG" >/dev/null 2>&1; then
    echo "FAIL: scan test reported a missing class or import error" >&2
    exit 1
fi
if grep -E 'SCAN_TEST RESULT: FAIL' "$LOG" >/dev/null 2>&1; then
    echo "FAIL: SCAN_TEST RESULT: FAIL" >&2
    exit 1
fi
if ! grep -E 'SCAN_TEST OK|SCAN_TEST RESULT: OK' "$LOG" >/dev/null 2>&1; then
    echo "FAIL: SCAN_TEST did not report OK" >&2
    exit 1
fi
echo "EMU SCAN TEST PASSED"
exit 0
