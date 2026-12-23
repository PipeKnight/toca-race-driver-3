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
        tail -10 "$ANDROID_AVD_HOME/boot.log"
        if [[ -s $ANDROID_AVD_HOME/ui.xml ]]; then
            sed 's/></>\n</g' "$ANDROID_AVD_HOME/ui.xml" | grep -E 'text="[^"]+|content-desc="[^"]+' || true
        fi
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
snapshot() {
    adb shell rm -f /data/local/tmp/driver.xml
    adb shell uiautomator dump /data/local/tmp/driver.xml
    adb exec-out cat /data/local/tmp/driver.xml > "$ANDROID_AVD_HOME/ui.xml"
}
tap() {
    local x y
    read -r x y < <(python3 - "$ANDROID_AVD_HOME/ui.xml" "$1" <<'PY'
import re, sys, xml.etree.ElementTree as ET
node, = [n for n in ET.parse(sys.argv[1]).iter("node")
         if sys.argv[2].lower() in (n.get("text", "").lower(), n.get("content-desc", "").lower())]
x, y, right, bottom = map(int, re.findall(r"\d+", node.get("bounds")))
print((x+right)//2, (y+bottom)//2)
PY
)
    adb shell input tap "$x" "$y"
    if [[ $1 == Close ]]; then return; fi
    # DocumentsUI returns the result asynchronously and rotates back to landscape.
    # Only tap once; allow time for the destination window to become accessible.
    for attempt in {1..6}; do
        if snapshot && grep -Fiq "$2" "$ANDROID_AVD_HOME/ui.xml"; then return; fi
    done
    echo "Expected $2 after tapping $1" >&2
    return 1
}
launch() {
    adb shell am start -W -n "$activity"
    snapshot
    grep -Fq "$boot" "$ANDROID_AVD_HOME/ui.xml"
    grep -Fiq 'Choose ISO' "$ANDROID_AVD_HOME/ui.xml"
    adb shell pidof "$app"
}
adb install "$apk"
launch
adb shell input keyevent BACK
launch
adb install -r "$apk"
launch
# Use the same scoped-storage picker as a player. The shell cannot populate
# another application's external files directory on stock Android 11.
echo "Not a DVD" > "$ANDROID_AVD_HOME/invalid.iso"
adb push "$ANDROID_AVD_HOME/invalid.iso" /sdcard/Download/invalid.iso
adb shell am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d file:///sdcard/Download/invalid.iso
tap "Choose ISO" "documentsui"
if ! grep -Fq 'text="invalid.iso"' "$ANDROID_AVD_HOME/ui.xml"; then
    if ! grep -Fq 'text="Downloads"' "$ANDROID_AVD_HOME/ui.xml"; then tap "Show roots" 'text="Downloads"'; fi
    tap "Downloads" 'text="invalid.iso"'
fi
if grep -Fiq 'content-desc="List view"' "$ANDROID_AVD_HOME/ui.xml"; then
    tap "List view" 'content-desc="Grid view"'
fi
tap "invalid.iso" 'Cannot read the PS2 boot program'
adb shell pidof "$app"
tap Close
timeout 20 adb shell "while pidof '$app' >/dev/null; do sleep 0.2; done"
launch
echo "Android 11: launch, Back, reinstall, document picker, invalid ISO and restart passed"
