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

echo "Granting Bluetooth / location permissions (ignore unsupported ones)"
for perm in \
    android.permission.ACCESS_FINE_LOCATION \
    android.permission.ACCESS_COARSE_LOCATION \
    android.permission.BLUETOOTH \
    android.permission.BLUETOOTH_ADMIN \
    android.permission.BLUETOOTH_SCAN \
    android.permission.BLUETOOTH_CONNECT \
    android.permission.INTERNET \
    android.permission.ACCESS_NETWORK_STATE
do
    adb shell pm grant "$PKG" "$perm" 2>/dev/null || true
done
adb shell svc bluetooth enable 2>/dev/null || true
adb shell settings put global bluetooth_on 1 2>/dev/null || true
adb shell cmd bluetooth_manager enable 2>/dev/null || true

echo "Installing $APK"
# -t allows test installs; retry once if the package manager is briefly busy
if ! adb install -r -t "$APK"; then
    sleep 5
    adb install -r -t "$APK"
fi

adb logcat -c || true
echo "Starting scan-test activity"
adb shell am start -n "$ACTIVITY" --es scan_test 1 --es args "--scan-test"

LOG=emu_scan_logcat.txt
: > "$LOG"
found=0
for i in $(seq 1 "$TIMEOUT"); do
    adb logcat -d -v time 'BotCommander:I' 'python:I' 'python:E' 'PythonActivity:I' 'AndroidRuntime:E' '*:E' > "$LOG" 2>/dev/null || true
    if grep -E 'SCAN_TEST( RESULT)?:' "$LOG" >/dev/null 2>&1; then
        found=1
        break
    fi
    # If the process crashed hard, don't wait the full timeout
    if grep -E 'ClassNotFoundException|FATAL EXCEPTION' "$LOG" >/dev/null 2>&1; then
        # Give Python a couple of extra seconds to print SCAN_TEST FAIL
        sleep 3
        adb logcat -d -v time 'BotCommander:I' 'python:I' 'python:E' 'PythonActivity:I' 'AndroidRuntime:E' '*:E' > "$LOG" 2>/dev/null || true
        if grep -E 'SCAN_TEST( RESULT)?:' "$LOG" >/dev/null 2>&1; then
            found=1
        fi
        break
    fi
    sleep 1
done

echo "======= logcat (relevant) ======="
grep -E 'SCAN_TEST|BotCommander|ClassNotFound|ImportError|ModuleNotFound|JVM exception|PythonScanCallback|FATAL EXCEPTION|AndroidRuntime' "$LOG" || true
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
