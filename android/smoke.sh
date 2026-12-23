#!/usr/bin/env bash
# Only use a new disposable emulator. Never select a connected user's device.
set -euo pipefail
cd "$(dirname "$0")/.."
source android/game.env
export PATH="$ANDROID_HOME/platform-tools:$ANDROID_HOME/cmdline-tools/latest/bin:$PATH"
export ANDROID_AVD_HOME
ANDROID_AVD_HOME=$(mktemp -d "$PWD/local/android-build/avd.XXXXXXXX")
export ANDROID_SERIAL=emulator-5586
adb start-server
if adb devices | grep -q "^$ANDROID_SERIAL[[:space:]]"; then exit 1; fi
avdmanager create avd --name driver --package 'system-images;android-30;default;x86_64' \
    --device pixel_2 <<<no
"$ANDROID_HOME/emulator/emulator" -avd driver -port 5586 -no-snapshot -no-boot-anim \
    -no-window -no-audio -no-metrics -gpu swiftshader_indirect > "$ANDROID_AVD_HOME/boot.log" 2>&1 &
pid=$!
cleanup() {
    if [[ $? != 0 ]]; then
        tail -40 "$ANDROID_AVD_HOME/boot.log"
        timeout 10 adb logcat -d -b crash | tail -50 || true
    fi
    kill "$pid" 2>/dev/null || true
    wait "$pid" || true
    rm -rf -- "$ANDROID_AVD_HOME"
}
trap cleanup EXIT
timeout 120 adb wait-for-device
timeout 180 adb shell 'until [ "$(getprop sys.boot_completed)" = 1 ]; do sleep 1; done'
kill -0 "$pid"
test "$(adb emu avd name | head -1 | tr -d '\r')" = driver
adb shell input keyevent KEYCODE_WAKEUP
adb shell wm dismiss-keyguard
apk=local/android-build/preview/x86_64/$name-Android-x86_64-preview.apk
app=$package.preview
activity=$app/org.pipeknight.mobile.Driver
launch() {
    adb shell am start -W -n "$activity"
    adb shell uiautomator dump /data/local/tmp/driver.xml
    adb exec-out cat /data/local/tmp/driver.xml > "$ANDROID_AVD_HOME/ui.xml"
    grep -Fq "$boot" "$ANDROID_AVD_HOME/ui.xml"
    grep -Fiq 'Choose ISO' "$ANDROID_AVD_HOME/ui.xml"
    adb shell pidof "$app"
}
adb install "$apk"
launch
adb shell am force-stop "$app"
disc="/sdcard/Android/data/$app/files/Disc.iso"
echo "Not a DVD" > "$ANDROID_AVD_HOME/invalid.iso"
adb push "$ANDROID_AVD_HOME/invalid.iso" "$disc"
adb install -r "$apk"
launch
read -r x y < <(python3 - "$ANDROID_AVD_HOME/ui.xml" <<'PY'
import re, sys, xml.etree.ElementTree as ET
button, = [n for n in ET.parse(sys.argv[1]).iter("node") if n.get("text", "").lower() == "play installed disc"]
x, y, right, bottom = map(int, re.findall(r"\d+", button.get("bounds")))
print((x+right)//2, (y+bottom)//2)
PY
)
adb shell input tap "$x" "$y"
adb shell uiautomator dump /data/local/tmp/driver.xml
adb exec-out cat /data/local/tmp/driver.xml > "$ANDROID_AVD_HOME/invalid.xml"
grep -Fq 'Cannot read the PS2 boot program' "$ANDROID_AVD_HOME/invalid.xml"
adb shell pidof "$app"
echo "Android 11: launch, in-place reinstall, retained file and invalid ISO passed"
