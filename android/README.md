# Android development builds

The [Android preview workflow](../.github/workflows/android.yml) produces a signed ARM64 test APK
and its SHA-256 checksum. It runs on pull requests, relevant changes on `main` and manual dispatch.
The artifact expires after seven days. The job has read-only repository access and no release step.

## Test on a device

Use Android 9 or later and your own disc as an ISO or a CHD in local storage. The app takes
a disc when its boot program is one of those in [programs.hpp](programs.hpp), whatever the file is called. See [Disc editions](#disc-editions).
It reads the image in place on every run. Make a CHD with `chdman createdvd`; it needs about half the space.
Extracted folders and other revisions are not supported here.

1. Extract the `android-arm64-preview` artifact, run `sha256sum -c *.apk.sha256` in its folder,
   then install the APK. Each CI run uses a temporary test certificate. Use a disposable device
   profile: changing certificates requires uninstalling the previous preview, which deletes its data.
2. Choose **Vulkan** or uncheck it for software rendering. Select **Choose ISO or CHD**. Alternatively,
   place `Disc.iso` or `Disc.chd` in the app's external files directory and use **Play installed disc**.
   The app remembers the chosen file: the next start offers **Play** with its name.
3. Touch the screen to bring up the controls. **DRIVE** and **MENU** at the top left change between
   the race controls and the menu buttons; the pause button also brings up the menu buttons. In a race
   the round stick at the lower left steers, and brake and accelerator stand side by side at the lower right. Slide up a pedal
   for more pressure; a quick tap is full pressure. **Touch steering** on the start screen changes to tilt, with the brake on
   the left and the accelerator on the right, or to two buttons. On a long screen all of them stand beside the picture.
   **Buttons** on the start screen changes their look between icons (the default) and outlines; the app remembers it.
   Using a controller hides the controls. It defaults to classic L2/R2. **Racing triggers** sends
   analog LT/RT to Square/Cross while retaining the face buttons.
4. **Skip pictures to keep speed** leaves out whole pictures while the graphics chip is behind, so that
   the game and its sound keep their speed. Uncheck it to draw every picture. **Half the pictures** draws every
   second one, for less heat. It is on by default in TOCA Race Driver 3 and off in TOCA Race Driver 2; the app remembers a change. After [20 minutes
   of TOCA 3](https://github.com/PipeKnight/wrc-rally-evolved/blob/c8334c52428e43f1ce71bd555f2ed11640a3e692/android/toca-races-2026-12-24.md#heat)
   in a TEST build the phone's battery was at 39.5 °C with it and at 42.1 °C without it. In APKs built before
   26 December 2026, 14:52, neither option had any effect.
5. Press Back twice within three seconds to quit. The memory card, `files/card.ps2` inside this
   app's private storage, is written before the app closes. From version 1.1.0 a new installation starts with a card that is
   formatted already; an existing card is never replaced. If you leave while the game says that it is saving, it finishes first.
   While it still says that it is checking the card, nothing is written yet.
6. After a session the start screen offers **Test report**. It shows a plain text and lets you share it: the phone model and
   Android version, screen modes, the options, the graphics driver and its error messages, and one row every ten seconds with
   speed, longest field, sound gaps, left-out pictures, processor time, cores and clocks, interpreted calls and battery
   temperature. It has no account, file names, location or time of day, and nothing is sent by itself.

With **Vulkan** checked, a session now ends with a message when the graphics driver cannot start the renderer. Builds before
26 December 2026 went on with the software renderer without a word, at about three pictures a second.

The hosted ARM64 APK includes the ordered 1x Vulkan renderer and a separate render worker.
It still interprets EE and VU programs. Expect slow startup, low speed and audio gaps.
CI checks the pad protocol and package structure. A separate x86-64 build must start on Android 11,
survive an in-place reinstall, reject an invalid ISO selected through the Android file picker
and restart before the ARM64 artifact is built. These checks do not measure gameplay,
save reload, controller response in a race or continuous audio.

## Disc editions

The translated code belongs to one boot program. Several editions of the game can hold the same one, and the app runs them all. The library
has room for more programs than one: [programs.hpp](programs.hpp) says how to add one.

| Disc | Field rate | State |
|---|---|---|
| `SLUS-21182` 1.02, America | 60 Hz | the disc of the acceptance |
| `SLES-53087` 1.01, Europe | 50 Hz | the same boot program, byte for byte; not raced on a phone yet |
| `SLES-53088`, DTM Race Driver 3 | 50 Hz | a public list gives its program the same CRC, so it should start; not tried |
| `SLES-53089`, Australia; `SLPM-66881` and `SLPM-55046`, Japan | 50 Hz; 60 Hz | program unknown |

A disc with another program is refused with its serial number, version and the first eight digits of its program's SHA-256. Those are what a
request for another edition needs. The field rate comes from `VMODE` in `SYSTEM.CNF` ([edition.hpp](edition.hpp)). The game gets the
phone's language if it is English, French, German, Italian or Spanish, and English otherwise. The game keeps the saves of each edition
under a name of their own on the same memory card.

`c++ -std=c++20 android/edition_test.cpp -o edition-test && ./edition-test` checks the reading of `SYSTEM.CNF` and the table of programs. Packaging runs
[DiscTest.java](DiscTest.java), which also takes boot programs of your own as arguments.

## Local preparation

Use Ubuntu 24.04 x64 with clang-18, CMake, Ninja, Git, Python 3, curl, unzip, OpenSSL and JDK 17.
Set `ANDROID_HOME` to an Android SDK with command-line tools. In WSL, copy sources, dependencies
and your ISO to a private workspace under `$HOME` first. From the repository root:

```sh
sdkmanager 'platforms;android-35' 'build-tools;35.0.0' 'ndk;27.2.12479018'
export ANDROID_NDK_HOME="$ANDROID_HOME/ndk/27.2.12479018"
shared=../wrc-rally-evolved/android
CHECK_PAD=1 bash android/build.sh --shared "$shared"
bash android/build.sh --shared "$shared" --iso "$HOME/discs/game.iso"
```

The [shared Android sources](https://github.com/PipeKnight/wrc-rally-evolved/tree/android/toca-acceleration/android) hold the touch
controls. Take the revision pinned in the workflow. `--shared` defaults to the sibling folder above.

The `--iso` command builds a separate `personal` APK with offline EE translation. Unknown EE
entries and vector programs use the interpreter. No private captures or compiler on the phone
are required. Keep this APK local. Use `--emulator` for an x86-64 development build.
`JOBS` limits the parallel compiler count (default 4).

Outputs are under `local/android-build/<preview|personal>/<abi>/`. The package ID is the
`package` in `game.env` plus `.preview` or `.personal`. Keep the local `signing` directory
private and intact for in-place updates with `adb install -r`. The build removes its temporary
sources and objects on exit. Removing `local/android-build/cache` only removes downloads.

## Accelerated builds

Use the [shared Android sources](https://github.com/PipeKnight/wrc-rally-evolved/tree/b6f1e6d702fa727ef886973ed1eca2926cfca23e/android/interactive)
from the revision pinned in the workflow. With Python 3.11+ and the same toolchain:

```sh
renderer=../wrc-rally-evolved/android
bash android/build.sh --renderer "$renderer"                         # hosted preview
bash android/build.sh --renderer "$renderer" --iso "$HOME/discs/game.iso"  # local EE
source android/game.env
bash android/build.sh --renderer "$renderer" --translations "$HOME/toca-android/inputs/$package"
```

The last command checks the exact private EE and VU inputs listed in the shared sources
and produces a `personal` build. Unknown vector programs still use the interpreter.
The renderer and the vector programs belong to the game, not to the field rate: `FeedbackStack` for TOCA Race Driver 2, `TourStack` for TOCA Race Driver 3.

`RELEASE=1` with `--translations` makes the package for players: the plain package ID, `version` from `game.env`, no development
text. It publishes nothing. `NATIVE_ONLY=1` stops after `libdriver.so` and needs only the NDK, for a machine without the SDK or the key.

The `translated` Actions job runs only on an owner dispatch from `main` with repository
variable `TOCA_PRIVATE_RUNNER=enabled`. Use an isolated Linux x64 runner labeled `toca-android`
restricted to this trusted workflow, with the SDK above, local inputs and the existing
`key.p12` and `password` under `$HOME/toca-android/signing/$package.personal/`.
The verified APK and checksum stay under `$HOME/toca-android/builds/$package/$GITHUB_SHA/arm64-v8a/`
on the runner. No disc, game code or signing key is needed on GitHub-hosted machines.

## Acceptance before release

Version 1.1.0 of both games passed on 28 December 2026, on one Xiaomi 13 Ultra with Android 16; the [record](https://github.com/PipeKnight/wrc-rally-evolved/blob/android/toca-acceleration/android/toca-release-2026-12-26.md) has the races, the checks by touch and what was not tested.

The project owner allows an Android release APK to contain compiled translations of the
game's code. Players still provide their disc. Keep the original ELF, generated sources,
disc content and signing keys out of the package. Test the exact translated release builds
of **both** games before publishing either one. CI previews exercise the interpreter only.

- [ ] Check the packaged entry point, wrong-disc handling, restart, save reload and signed update.
- [ ] Test steering, partial brake and throttle with both controller layouts on ARM64.
- [ ] Pass three consecutive audible one-minute races before testing the long grid.
- [ ] Pass two 20-minute races, one from a cold phone and one from a warm one, at 99.9–100.1% overall speed,
      99–101% each minute, at most 0.1% clock drift, with no audio underruns, audible gaps
      or unexplained pauses over 100 ms. Keep evidence for the exact APK tested: its test report.
      (Owner's decision of 26 December 2026; before that, three cold and three warm races.)

## Credits

The touch controls use the gesture logic of [GT3 Revisited](https://github.com/matt-pulsipher/GT3-revisited)
v0.9.7 (`41e11aece21f`) by Matthew Pulsipher and the GT3 Revisited contributors, MIT licence. The
[shared sources](https://github.com/PipeKnight/wrc-rally-evolved/tree/android/toca-acceleration/android/touch) list what was changed.
The licence text is in the APK's notices.
