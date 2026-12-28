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
        timeout 10 adb logcat -d -s PickerActionHandler PickActivity Driver AndroidRuntime | tail -35 || true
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
await_ui() {
    # DocumentsUI returns asynchronously and rotates back to landscape.
    for attempt in {1..6}; do
        if snapshot && grep -Fiq "$1" "$ANDROID_AVD_HOME/ui.xml"; then return; fi
    done
    echo "Missing UI: $1" >&2
    return 1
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
    if (($# == 2)); then await_ui "$2"; fi
}
launch() {
    adb shell am start -W -n "$activity"
    await_ui 'Choose ISO or CHD'
    grep -Fq "${discs%%[ ,]*}" "$ANDROID_AVD_HOME/ui.xml"
    adb shell pidof "$app"
}
adb install "$apk"
launch
adb shell input keyevent BACK
launch
# The look of the touch buttons is kept between starts.
chosen() { grep -Eq "text=\"$1\"[^>]* checked=\"true\"" "$ANDROID_AVD_HOME/ui.xml"; }
chosen icons
tap outlines
snapshot
chosen outlines
adb shell am force-stop "$app"
adb install -r "$apk"
launch
chosen outlines
# Use the same scoped-storage picker as a player. The shell cannot populate
# another application's external files directory on stock Android 11.
echo "Not a DVD" > "$ANDROID_AVD_HOME/invalid.iso"
adb push "$ANDROID_AVD_HOME/invalid.iso" /sdcard/Download/invalid.iso
adb shell am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d file:///sdcard/Download/invalid.iso
tap "Choose ISO or CHD" "documentsui"
if ! grep -Fq 'invalid.iso' "$ANDROID_AVD_HOME/ui.xml"; then
    if ! grep -Fq 'text="Downloads"' "$ANDROID_AVD_HOME/ui.xml"; then tap "Show roots" 'text="Downloads"'; fi
    # A short viewport may expose just the preview description in grid view.
    tap "Downloads" "invalid.iso"
fi
if grep -Fiq 'content-desc="List view"' "$ANDROID_AVD_HOME/ui.xml"; then
    tap "List view" 'content-desc="Grid view"'
    await_ui 'text="invalid.iso"'
fi
# On API 30 a synthetic tap on the non-clickable title can leave the picker open.
# Activate only the focused document row, never the separate preview button.
adb shell input keyevent DPAD_DOWN
snapshot
python3 - "$ANDROID_AVD_HOME/ui.xml" <<'PY'
import sys, xml.etree.ElementTree as ET
row, = [n for n in ET.parse(sys.argv[1]).iter("node") if n.get("focused") == "true"]
if (row.get("resource-id") != "com.android.documentsui:id/item_root" or
        row.find(".//node[@text='invalid.iso']") is None):
    raise SystemExit("DocumentsUI did not focus the invalid disc")
PY
adb shell input keyevent ENTER
await_ui 'Cannot read the PS2 boot program'
adb shell pidof "$app"
# The report is there, has both halves (Java and native) and names no file.
tap "Test report" "Screen modes"
grep -Fq 'Page 4096 bytes' "$ANDROID_AVD_HOME/ui.xml"
if grep -Fq 'invalid.iso' "$ANDROID_AVD_HOME/ui.xml"; then exit 1; fi
tap Close 'Cannot read the PS2 boot program'
tap Close
timeout 20 adb shell "while pidof '$app' >/dev/null; do sleep 0.2; done"
launch
echo "Android 11: launch, Back, button look, reinstall, document picker, invalid ISO, test report and restart passed"
