# TOCA Race Driver 3 PS2 recompilation

## Quick play on Windows

On Windows, select **Skip this screen next time** to reuse the current disc when opening the portable EXE. Keep the disc image available. Hold **Shift** while opening the EXE to change settings or choose another disc. If the file moves, the picker opens again. Explicit launch arguments and managed launches keep their usual behavior.

## Changes in v1.1.5

[Release files](https://github.com/PipeKnight/toca-race-driver-3/releases/tag/v1.1.5)

**The car paint stays smooth.** Once the game had compiled its lighting program, hard light and dark triangles appeared on the paint. The compiled program went on with a sum that was one result too old. Setup and the game make such programs anew, so the old ones do not stay after the update.

**More CHD images work.** Setup refused disc images that chdman's `createcd` had made, with a message about 2048-byte sectors. It reads them now, as well as those made with `createdvd`. Any other CHD gets a message that says what it is and what to do.

**No more compiling while you drive.** The game moves its graphics work through many small programs. Until now many of them were compiled only when the game first needed them, often in the middle of a race. Setup now finds them on your disc and compiles them beforehand. That takes a few minutes more. If setup cannot prepare every program, it says so and goes on, and the game compiles the rest while you play.

**A failed preparation no longer holds up every start.** If the step that plays the start of the game unseen failed or was interrupted, the game tried it again before every start, for up to 20 minutes. Now it starts at once and compiles the rest while you play. Running the setup again repeats the step. Starts from RecompLauncher were not affected.

**Auto keeps its higher resolution through the first minutes.** While programs are being compiled, the game is slow for another reason than the graphics card. **Auto (2x to 1x)** took that for a slow card, went down to 1x and stayed there until you closed the game. Such moments no longer count.

**The log says what a slow second was spent on.** If the game still stutters, please send the log from the `logs` folder. It names the disc, the graphics card, the compiler or the processor for each slow second.

Setup builds the game once more after this update, so keep the disc image at hand. Your memory card, keys and settings stay.

This is a desktop update. [Android v1.1.0](https://github.com/PipeKnight/toca-race-driver-3/releases/tag/v1.1.0) is unchanged. It already has the smooth paint.

### Release v1.1.5

Published on 1 January 2027 from `2fb00dd`, built in [run 53146233160](https://github.com/PipeKnight/toca-race-driver-3/actions/runs/53146233160). The commits after it are not part of this version.

Checked with the finished files and the European disc `SLES-53087`, on Linux with an NVIDIA card (RTX 4000 SFF Ada):

- [x] Checksums, and the contents of the Linux and macOS packages and of the EXE against the commit.
- [x] Setup from an empty folder: 393 vector programs, no place left out. The update from the public v1.1.4: memory card and keys stayed as they were, and two starts after it.
- [x] The recorded race and a restart with the saved card: all 136 compared pictures and the whole sound are identical to v1.1.4. This run leaves out the setting with which the paint went wrong, so the paint has its own check below.
- [x] The car paint, in the race as players have it, after the update from v1.1.4: 74 pictures are exactly as the slow interpreter draws them, which always had the paint right. In a version before the repair only 37 of them were.
- [x] The same race with the new search for graphics programs: 3 were left to compile on the way, 38 in the version before. In the longer recorded race and the restart above, 5 were left.
- [x] A disc image made with chdman's `createcd`: it is read like the ISO, every byte of the whole disc, and the disc check names the same edition.
- [x] Auto, from a cold start: it stayed at 2x until the compiling was over, where the old version went down to 1x at once. Coming back up to 2x is not part of this version.
- [x] The sound of another scripted drive, twice with each version: it differs from the 29th second on between two runs of the same version, v1.1.4 included. One run of this version and one of v1.1.4 are the same byte for byte, so this is not a change in this version.
- [x] All 36 choices of the launcher settings on the graphics card, a quick save from v1.1.4, the preparation of the graphics card, and a second start while the game runs: it is refused, and the first game goes on.
- [x] F1 with real keys, the controller and wheel tests, and closing the game while it compiles: gone after 0.5 seconds on the graphics card, all compilers ended.
- [x] The finished EXE under Wine: its version, its disc check with the right disc and a wrong one, and the begin of the setup. A stand-in took the place of the game.
- [ ] A whole setup from a `createcd` image, and the other disc editions.
- [ ] The speed with a 4K screen. A player reported low speed on a fast Windows PC, and the cause is not known yet.
- [ ] A race driven to its end.
- [ ] The whole setup and the game on a real Windows PC, a Steam Deck and a Mac.
- [ ] AMD and Intel graphics cards, real controllers and wheels.

## Changes in v1.1.4

[Release files](https://github.com/PipeKnight/toca-race-driver-3/releases/tag/v1.1.4)

**Display settings in the game.** Press **F1** and choose **Display settings**: full screen, window size, VSync, less input lag and a line with the speed. Your choice is kept in `keys.ini`. A choice in RecompLauncher or on the command line wins, and its line in the menu is then locked. Less input lag needs a computer with some speed to spare.

**On Windows, setup says what it does with the build tools.** A player saw the window stand still at this step. It now shows the megabytes and the files done, and says when no data arrives. An interrupted download goes on where it stopped, also after you closed the window. The first setup says how long it usually takes.

**On Windows, setup works in folders with letters of other languages.** An example is a user name with "ł" or "ж" on an English Windows.

**On Linux, setup works in folders with square brackets,** such as `Games [PS2]`. It also deletes the old build tools once the new ones are in place. They used to stay, about 1.5 GB each time setup had to install them again.

**On Linux and macOS, closing the game now ends its compilers too.** The game translates some code while you play. If you closed it at such a moment, the compilers went on for a while and slowed down the computer.

Setup builds the game once more after this update, so keep the disc image at hand. Your memory card, keys and settings stay.

This is a desktop update. [Android v1.1.0](https://github.com/PipeKnight/toca-race-driver-3/releases/tag/v1.1.0) is unchanged.

### Release v1.1.4

Published on 31 December 2026 from `6cb24aa`, built in [run 52936351718](https://github.com/PipeKnight/toca-race-driver-3/actions/runs/52936351718). The commits after it are not part of this version.

Checked with the finished files and the European disc `SLES-53087`, on Linux with an NVIDIA card:

- [x] Checksums, and the contents of the packages against the commit.
- [x] The update from the published v1.1.3: it builds the game anew. Memory card and keys stayed as they were, a quick save from v1.1.3 still loads, and 6 of 6 pictures are the same as in v1.1.3.
- [x] Two starts after the update, the preparation of the graphics card and a start with each of the 36 choices of the launcher settings.
- [x] A new profile, the last lap at Oschersleben that starts the career, against 19 cars, and the save after it: 100 of 100 pictures and the sound are the same as in v1.1.3. The program only held the throttle and then retired from the race in the pause menu.
- [x] A restart with this card: 36 of 36 pictures and the sound are the same too, and the card stayed as it was.
- [x] The sound of another scripted drive differs from its 29th second on. It also differs between two runs of the same version, v1.1.3 included, so it is not a change in this version. The race above and 12 seconds of the main menu sound byte for byte the same in both versions.
- [x] A second start while the game runs: it is refused, the first game goes on and its memory card stays as it was.
- [x] Closing the game while it compiles, from the menu and by force: no compiler was left running.
- [x] The finished EXE under Wine: its version, its disc check with the right disc and a wrong one, and the begin of the setup with its downloads. A stand-in took the place of the game.
- [x] The files on the public page: all are the checked ones. The AppImage from there did the whole setup into an empty folder and started twice.
- [ ] Why the scripted drive differs from run to run at that moment.
- [ ] The speed with a 4K screen. A player reported low speed with v1.1.3 on a fast Windows PC, and the cause is not known yet.
- [ ] A race driven to its end.
- [ ] The whole setup and the game on a real Windows PC, a Steam Deck and a Mac.
- [ ] The other disc editions.
- [ ] AMD and Intel graphics cards, real controllers and wheels.

## Changes in v1.1.3

[Release files](https://github.com/PipeKnight/toca-race-driver-3/releases/tag/v1.1.3)

**An interrupted setup now recovers.** If setup was closed while it unpacked the graphics library, half of the library stayed behind. Every later setup took it for complete, and the game could not be built. Setup now unpacks each library into a temporary folder and moves it into place only when it is complete. It also replaces a half-unpacked library that an earlier version left behind. I tested this on a real Windows with my Tokyo Xtreme Racer Drift 2 port, which has the same setup.

**Setup shows what it is doing.** The progress used to stay at one number while the game was built. Now each library and the steps of the build have their own line. The first setup can still take long on a slow processor.

**Setup asks less of small computers.** It starts at most one compiler for each thread of the processor, and fewer when there is little memory. Set `PS2_JOBS` to choose the number yourself on Linux.

**Setup keeps the libraries it downloads,** so a later update does not load them again. It checks them each time before it uses them.

**The game starts without a usable sound driver.** It used to quit at once. Now it plays without sound and says so in the log. Without sound, the game keeps its own speed. Both parts come from my Battle Gear 3 port.

**An incomplete disc image** is now refused at the start of setup, for example after an interrupted copy.

**On Windows, setup prepares the introductory race again after an update when it has to.** An update can change how the game compiles parts of itself. What an older version had prepared is then of no use, and setup did not notice. Some steps of the setup also no longer depend on the input that a launcher hands on, which could stop them.

**On Linux with an NVIDIA card,** the game could suddenly drop to a few pictures a second and stay there until you closed it. It could also happen during setup, which then gave up preparing the opening. The game now notices this within a fraction of a second and goes on at its normal speed. This fix comes from my Battle Gear 3 port.

**Setup on a slow Windows PC** now has ten minutes to prepare a race instead of three. If that is not enough, setup finishes and the last line says so. The game then compiles that part while you play.

Setup builds the game once more after this update, so keep the disc image at hand. Your memory card, keys and settings stay.

This is a desktop update. [Android v1.1.0](https://github.com/PipeKnight/toca-race-driver-3/releases/tag/v1.1.0) is unchanged.

### Release v1.1.3

Published on 29 December 2026 from `78e6019`, built in [run 52527490195](https://github.com/PipeKnight/toca-race-driver-3/actions/runs/52527490195). The commits after it are not part of this version.

Checked with the finished files and the European disc `SLES-53087`, on Linux with an NVIDIA card:

- [x] Checksums, and the contents of the packages against the commit.
- [x] The update from the published v1.1.2: memory card and keys stayed as they were, and a quick save from v1.1.2 still loads.
- [x] The whole setup, two starts, the preparation of the graphics card and a start with each of the 36 choices of the launcher settings.
- [x] A new profile, the last lap at Oschersleben that starts the career, against 19 cars, and the save after it: 100 of 100 pictures, the sound and the memory card are the same as in v1.1.2. The program only held the throttle and then retired from the race in the pause menu.
- [x] A restart with this card: the game loads the profile and goes on after this race. 42 of 42 pictures and the sound are the same too.
- [x] The finished EXE under Wine: its disc check with the right disc and a wrong one, and the begin of the setup.
- [x] Why some sounds of another test drive started up to 44 ms earlier or later, with v1.1.2 too. It was my test, not the game. The test pressed the buttons in real time, so a press could reach the game one picture later. With each press set at an exact picture, no sound is off by 5 ms or more.
- [ ] Why a few sounds in the race of that drive still move by about 0.1 ms from run to run, with v1.1.2 too. The memory card makes no difference. The race above does not show it.
- [ ] A race driven to its end.
- [ ] The whole setup and the game on a real Windows PC, a Steam Deck and a Mac.
- [ ] The other disc editions.
- [ ] AMD and Intel graphics cards, real controllers and wheels.

## Changes in v1.1.2

On Windows, if Direct3D 12 falls back to the older FXC shader compiler, startup now skips shaders for unused resolutions. The first manual switch to a different scale can take longer. Auto keeps its fast return to 1×. DXC, Vulkan and Metal keep their existing behavior.

## Changes in v1.1.1

[Release files](https://github.com/PipeKnight/toca-race-driver-3/releases/tag/v1.1.1)

On Apple Silicon, the new macOS ZIP puts the RecompLauncher profile next to the app. It tells the launcher which app to open for setup and play, so it can find the memory cards in the managed data folder. The DMG remains available for standalone installs. Existing save filenames and locations are unchanged.

This build also updates how the recompiler handles VU0 arithmetic flags at the end of a block.

This is a desktop update. [Android v1.1.0](https://github.com/PipeKnight/toca-race-driver-3/releases/tag/v1.1.0) is unchanged.

## Changes in v1.1.0

[Release files](https://github.com/PipeKnight/toca-race-driver-3/releases/tag/v1.1.0) · [release notes](docs/RELEASE-1.1.0.md)

The keyboard is now made for driving. W and S are throttle and brake, A and D or the left and right arrow keys steer, and Space is the handbrake. The brake is no longer on the mouse. If you have changed any keys, yours stay; otherwise the new ones replace the old ones at the next start.

For five seconds at the start the game says **F1: menu and quit**.

Controllers that the game does not know by their model now work. Many get their button layout from the community's list. One that is not on the list joins when you press a button on it. If its buttons are in the wrong places, swap them under **F1 → Change keys → Gamepad buttons**.

A controller that comes back after an empty battery or a loose cable belongs to the same player as before. A message says whose controller is gone or back. The last line under Gamepad buttons, Controllers, lets the players swap.

On Linux without a window manager, full screen now fills the screen.

Setup now also lets the graphics driver compile the game's shaders, so the first start no longer waits for them behind a black window. Setup takes a little longer for it.

On a PC without a graphics card that supports Direct3D 12 or Vulkan, Windows offers only a stand-in driver of its own, and the start could crash in it. The game now leaves that driver alone: the processor draws the picture, and a note on the screen names the cause. That is usually too slow to play, so a card with Direct3D 12 or Vulkan (Metal on a Mac) is still needed.

When the game is too slow, the log now says how busy the processor was and how long the game waited for the graphics card.

Setup runs once more after this update. Your disc and saves stay in place.

## Changes in v1.0.28

[Release files](https://github.com/PipeKnight/toca-race-driver-3/releases/tag/v1.0.28)

**Linux:** If RecompLauncher stopped with "Linux tools are missing, outdated or damaged" after a complete setup, this update repairs the installation by itself during its setup, and your memory card stays as it is.

Setup on Linux now also works on systems without `ar` and the other binutils programs, such as SteamOS.

When RecompLauncher starts the game on Windows, no empty console window stays beside it any more. The console can still flash for a moment at the start. The launcher profile now also says that **Play** opens the game directly.

After a save, the copy of the memory card is prepared over several frames instead of all at once. This is meant to shorten the pause that can follow a save.

The Windows, Linux and macOS packages now carry the same icon as the Quiver page.

Setup runs once more after this update. Your disc and saves stay in place.

## Changes in v1.0.27

[Release files](https://github.com/PipeKnight/toca-race-driver-3/releases/tag/v1.0.27)

Windows now checks the installed build tools before use. If direct launch detects damage, run setup again to restore the affected tools from verified archives. The portable Linux SDK now checks installed files and compiler wrappers. Run `--prepare` once after updating to refresh an older SDK. Your disc and saves stay in place.

## Changes in v1.0.26

[Release files](https://github.com/PipeKnight/toca-race-driver-3/releases/tag/v1.0.26)

The optional **Soften engine cutouts** setting now recovers after longer periods at steady RPM. It remains off by default. Windows tests on PAL SLES-53087 revision 1.01 covered the final Clio Cup lap at Hockenheim and a simulated 25-second volume loss in the tutorial. See the [audio checks](https://github.com/PipeKnight/toca-race-driver-3/blob/v1.0.26/docs/scale-audio.md).

The audio queue can now keep playing through a brief stall even when the game is already below full speed. This reduces short gaps in the sound. Sustained slowdowns can still interrupt playback.

On Windows, choose **Skip this screen next time** in the portable disc picker. Hold **Shift** when opening the EXE to change settings or select another disc. If the image moves, the picker opens again.

## Changes in v1.0.25

[Release files](https://github.com/PipeKnight/toca-race-driver-3/releases/tag/v1.0.25)

Game preparation now includes the finish handler on matching PAL and US builds. In a PAL tutorial test this avoided a 35.7-second compilation pause when entering the pit scene.

The optional **Soften engine cutouts** setting follows the live engine layers through longer volume drops and short pitch holds. It stays off by default because it can also soften an intentional fade. It cannot restore stopped playback. [Tests and limits](https://github.com/PipeKnight/toca-race-driver-3/blob/v1.0.25/docs/scale-audio.md)

## Changes in v1.0.24

[Release files](https://github.com/PipeKnight/toca-race-driver-3/releases/tag/v1.0.24)

The optional **Soften engine cutouts** setting in the Windows disc picker follows the active engine loops as the car accelerates. If the game mutes their volumes but keeps updating RPM, it can mix in a quiet live engine sound while the engine pitch changes. After ten seconds, a second layer also has to keep changing pitch. The fallback fades out if those updates stop. It cannot restore stopped voices or fix audio starvation. This setting defaults to off. Other launch methods can opt in with `PS2_TOCA_ENGINE_BLEND=1`. See [sound checks](https://github.com/PipeKnight/toca-race-driver-3/blob/v1.0.24/docs/scale-audio.md) for limitations.

When Vulkan is selected at 1× or 2× and the last session had a display stall of at least one second, the Windows launcher can retry with an accelerated SDL window copy. Explicit presentation settings take priority.

Edge smoothing now accounts for the area covered by each output pixel when downscaling. The standalone Windows disc picker remembers your graphics API and render scale.

## Changes in v1.0.23

[Release files](https://github.com/PipeKnight/toca-race-driver-3/releases/tag/v1.0.23)

The runtime now handles common linear transfers and repeated row fills more efficiently. New optional audio diagnostics distinguish inactive voices from voices running at zero register volume. These changes do not guarantee higher frame rates. The standalone Windows disc picker now remembers fullscreen or windowed mode and the race camera, 16:9 request or original 4:3 setting. A standalone play launch with --disc uses these preferences, initially fullscreen with a wide race camera. Explicit display flags override the defaults. Managed and direct launches keep their own settings.

## Changes in v1.0.22

[Release files](https://github.com/PipeKnight/toca-race-driver-3/releases/tag/v1.0.22)

At 2× and higher, small indexed HUD sprites that shrink their source textures can keep fine strokes inside each pixel. This does not replace the original fonts. Native-scale GPU readback now shares a submission with preceding draws when possible. The desktop runtime also gains stereo voice diagnostics. The engine-only sound report remains under investigation. The new voice group monitor can detect short gaps even with other sounds playing.

## Changes in v1.0.21

[Release files](https://github.com/PipeKnight/toca-race-driver-3/releases/tag/v1.0.21)

Reduced clipping on bright paint and softened the Clio plate lighting. If both automatic Direct3D 12 and Vulkan presentation stall, the prepared Windows launcher tries accelerated SDL output on the next launch at 1× through 4×. This can prevent audio starvation during display stalls. Engine-only dropouts have not been independently reproduced. Tested on Windows with SLUS-21182. Other disc revisions remain unverified.

## Changes in v1.0.20

[Release files](https://github.com/PipeKnight/toca-race-driver-3/releases/tag/v1.0.20)

The Windows launcher tries Vulkan on the next start after a long display stall on automatic Direct3D 12. Fixed render scales now have extra audio reserve for short interruptions. Standard shader warm-up includes 3×. The built-in shader reduces blown highlights on the Clio. Set PS2_TOCA_SOFT_PAINT=0 to restore the previous blend. Some angular reflections remain. Long driver stalls and individual engine sound dropouts are still under investigation.

## Changes in v1.0.19

[Release files](https://github.com/PipeKnight/toca-race-driver-3/releases/tag/v1.0.19)

Choose 6× Ultra or 8× Extreme for higher internal resolution. The new road and mip filtering options help tune texture detail at a distance. The renderer checks GPU limits, warms up shaders and can return to 1× if a high scale fails. Windows setup also checks and repairs cached launcher files. Eligible 6× race scenes use a faster triangle renderer on discrete NVIDIA GPUs on Windows. An optional setting softens bright reflections on cars.

## Changes in v1.0.18

[Release files](https://github.com/PipeKnight/toca-race-driver-3/releases/tag/v1.0.18)

Windows launch reports now show brief drops in refresh rate and how long audio playback needed tempo correction. With optional hitch tracing enabled, the report separates event polling, graphics submission and presentation delays.

## Changes in v1.0.17

[Release files](https://github.com/PipeKnight/toca-race-driver-3/releases/tag/v1.0.17)

The Windows startup repair for libwinpthread-1.dll now retries brief file locks. Diagnostic logs capture graphics stalls and audio interruptions. Keep your existing data folder and saves when updating.

## Changes in v1.0.16

[Release files](https://github.com/PipeKnight/toca-race-driver-3/releases/tag/v1.0.16)

Windows setup now restores a missing or empty libwinpthread-1.dll next to the game runner from the bundled LLVM-MinGW toolchain, including when reusing an existing build. On all platforms the VU1 reflection timing check now runs on regional discs as well. It only changes timing when the lighting instructions match.

## Changes in v1.0.15

[Release files](https://github.com/PipeKnight/toca-race-driver-3/releases/tag/v1.0.15)

Press **F10** in the game window to sign in to RetroAchievements in Casual mode. **Shift+F10** signs out. Use an in-game memory card to continue. Loading a save state disables achievements until restart. The client is optional and requires a recognized disc and an active set. [Setup and limitations](https://github.com/PipeKnight/toca-race-driver-3/blob/v1.0.15/docs/retroachievements.md). No active achievement set was confirmed for this game.

Low Spec and state restores now finish mipmap shader compilation before the first frame to avoid an in-race stall. Startup can take longer.

## Changes in v1.0.14

[Release files](https://github.com/PipeKnight/toca-race-driver-3/releases/tag/v1.0.14)

The runtime compiler now receives the camera header when a new part of the game loads. This prevents a missing `ps2/wide.hpp` error that could stop a race even with the standard camera. A player hit this failure after the tutorial on the European SLES-53087 disc. Run setup again after updating to rebuild the runner. Keep your saves.

Open **F1 → Change keys → Gamepad buttons** to swap any two face buttons, shoulder buttons or stick clicks. The layout is saved across restarts. The quick menu keeps its original controls so you can always undo a swap. Classic and Racing Triggers both support the new layout. Analog pressure now rounds to the nearest byte. Full trigger travel now reaches 255 on the tested SDL controller.

## Changes in v1.0.13

[Release files](https://github.com/PipeKnight/toca-race-driver-3/releases/tag/v1.0.13)

Open **F1 → Change keys → Gamepad buttons** to swap any two face buttons, shoulder buttons or stick clicks. The layout is saved across restarts. The quick menu keeps its original controls so you can always undo a swap. Classic and Racing Triggers both support the new layout. Analog pressure now rounds to the nearest byte. Full trigger travel now reaches 255 on the tested SDL controller.

## Perspective texture filtering

Use Auto for dynamic scaling or Low Spec for reduced GPU load. For a fixed scale, choose 1× through 4×, **6× Ultra** (--render-scale 6) or **8× Extreme** (--render-scale 8). The last two are session-only in the F1 menu. They reserve 576 MiB and 1024 MiB respectively for scale-dependent buffers, in addition to normal graphics memory. If the device rejects that reservation, the game starts at 1× or keeps the previous scale during play. A successful allocation does not guarantee full speed. Try 4× if the game clock slows down.

Starting at 6× or 8× prepares both high-scale shader sets and a return to 1× when the device supports them. Set `PS2_PREWARM_ULTRA=0` to prepare only the selected scale for a shorter startup. Set `PS2_PREWARM_ULTRA=1` to prepare both high scales when starting at a fixed 1×–4×. Live switches can still pause during graphics memory transfers.

If the graphics driver rejects a built-in shader during validation, the game skips further attempts at that scale until you restart. A failed memory allocation can be retried in the same session.

In builds made from this checkout, try `--road-filter 2` or `--road-filter 4` to sample distant road textures along their projected major axis. Use `--road-filter off` to restore original sampling. These options work independently of internal resolution. They can affect other perspective textures and increase GPU load. The default is off.

Use `--mip-filter guest` for the game's own mip settings, `base` for level zero or `blend` to interpolate existing levels. The last option has no effect on a surface with only a base texture.

## Changes in v1.0.12

[Release files](https://github.com/PipeKnight/toca-race-driver-3/releases/tag/v1.0.12)

Choose **Low Spec (1x, fewer workers)** or **Low Spec (1x, single core)** under Internal resolution. On Windows and Linux you can also use `--render-scale low-spec` or `--render-scale low-spec-single`. Both limit background work and default to a 640 x 480 window unless you choose another size or fullscreen. Game effects and timing stay enabled. Compare with Native 1x on the same course. In a short Clio test Native 1x was faster than either preset. Try that first.

## Changes in v1.0.11

[Release files](https://github.com/PipeKnight/toca-race-driver-3/releases/tag/v1.0.11)

Download the Windows portable EXE or Easy Setup ZIP, Linux x64 AppImage or tarball, or the new macOS 15+ Apple Silicon DMG. Each package prepares the game from your own PS2 ISO.

Linux packages target x86-64. SteamOS gameplay is unverified. On macOS, install the Xcode command line tools and Homebrew under /opt/homebrew, then run `brew install bash coreutils gnu-sed cmake ninja sdl2 pkgconf python`. The app uses ad hoc signing without Apple notarization. CI checks the mounted app and launcher. A full race and save reload on a Mac still need testing.

## Changes in v1.0.10

The quick menu preserves buffered audio. The keyboard guide now shows the correct PS2 button labels. The updated PS2 runtime includes the shared display queue, interlaced frame transfer and exact vector math improvements. Auto Scale can now reduce internal resolution during a race. Allow time for setup to rebuild the local runtime and caches on the first launch after updating.

## Changes in v1.0.9

Double-click TocaRecomp-Windows-x64.exe to select an ISO or CHD. The standalone launcher remembers the image after a successful session and opens the picker again if the file moves. Command-line and Easy Setup launches keep their existing behavior.

The window title now shows the guest refresh target. Windows launcher reports group measured refresh rates by internal render size. A refresh can repeat an animation frame.

## Checking FPS and internal resolution

In windowed mode, compare fixed 1x and 2x on the same stretch of road.
The title shows the measured guest refresh rate and its 50 or 60 Hz target.
A refresh can repeat a picture. Use the rendered dimensions to check internal
resolution separately from the window size.

After a Windows session, look for a `[report]` line in the launcher output.
For example, `refresh-2x=1024x896/59.9of60Hz/n=12` means a median of 59.9
refreshes per second across 12 samples at that render size. Sampling skips
startup, the F1 menu and scale transitions. For long logs only the beginning
and end are read. Missing samples do not imply a zero frame rate.

## Wide race camera

Choose **Picture format → Wide race camera (fit window)** in RecompLauncher or run the EXE with `--wide-camera --fullscreen`. For a window try `--wide-camera --window-size 1680x720`. Run setup again before using `--direct`.

This option expands the horizontal field of view to fit the window up to 32:9. The original vertical framing is preserved. The HUD stays near the center. Render scale and frame timing are independent. The default 4:3 mode and the old `--widescreen` request are still available.

I compared a race camera at 21:9 with the same scene at 4:3 on Windows. Menus, replays, other cameras and other disc editions may differ. Objects near the edges can appear late if the game culls them. Use 4:3 to restore the original framing.

## Changes in v1.0.8

The runner now writes a snapshot of the memory card in the background after 50 quiet frames. Normal exit waits for pending saves. Existing card files and backups keep their format. Set `PS2_CARD_TIMING=1` to log validation, backup and replacement times.

Open **F1 → Reset picture filters** and confirm the reset to restore the default picture look and text filter. The picture look changes immediately. The text filter takes effect on restart. Launch overrides, resolution, fullscreen mode and controller bindings stay in place.

If loud sounds crackle, try **F1 → Mix headroom**. Start with 3 dB and raise it to 6, 9 or 12 dB if needed. Higher values make the whole mix quieter so peaks have more room before clipping. The change takes effect on resume and is saved as `mix_headroom_db` in `keys.ini`. Choose 0 dB for original volume. This setting cannot restore distortion in the original recording or prevent stalls.

## Changes in v1.0.7

If the picture freezes for seconds, try **Window presentation → SDL compatibility** in RecompLauncher or add `--presentation sdl` to the launch command. The GPU still renders the game. SDL copies the final image to the window in software, bypassing WebGPU presentation. This can add CPU load and limit image quality. Start at 1x and use windowed mode for comparison. Choose Standard or remove the flag to switch back. Changing this option requires a restart.

The audio player can slow down sooner when a frame blocks sound production. It shortens the search for matching audio samples when the buffer is nearly empty and reduces the extra latency after a stall. This helps with brief interruptions. A long graphics or disk stall can still cause silence.

In a standalone Windows build from this branch, the disc picker also remembers **Render scale** and **Graphics API**. Start with **Use game settings** and **Automatic**. If the race slows down and the sound stretches, lower the scale first. Compare graphics APIs at the same scale. The picker also saves these choices for standalone `--disc` launches. Explicit options or environment settings take precedence. RecompLauncher keeps its own settings.

If Direct3D 12 stalls on Windows, try **Graphics API → Vulkan** in RecompLauncher or pass `--graphics-api vulkan`. The Windows executable also accepts `--graphics-api dx12`. Choose Automatic to restore the usual platform behavior. A command-line choice of `--graphics-api auto` clears an inherited backend preference. The Linux launcher accepts `auto` and `vulkan`. Try the same car and track before comparing the two APIs.

## Changes in v1.0.6

Auto Scale starts at 2x and can switch to 1x during play. Each new Auto session starts at 2x.

## Changes in v1.0.5

Setup checks the cached libraries again after a failed repair, including empty files. A manual graphics backend choice also applies to the preparation run. Choose **Wheel and pedals** in the controller layout and press F6 to calibrate. To choose a window size independently of internal resolution, try `--window-size 2560x1440` or `--window-size 3440x1440`. The original aspect ratio is preserved on ultrawide monitors. Prepare once after upgrading to rebuild the local runner. Motor output remains off by default. Virtual input and command tracing do not verify physical feedback.

A static recompilation of the original PlayStation 2 release of TOCA Race Driver 3 for modern systems. The launcher translates the Emotion Engine executable from a player's own disc and reads game resources from that disc at runtime. It uses [ps2-native-recomp v0.0.5](https://github.com/exoteric33/ps2-native-recomp/releases/tag/v0.0.5).

The current test target is the North American PS2 release, `SLUS-21182` v1.02. The Windows 11 build has reached races, saved championship results, and restored progress after restarting. Full-game acceptance and additional platforms remain in progress.

- [Download the Windows 11 x64 EXE](https://github.com/PipeKnight/toca-race-driver-3/releases/latest/download/TocaRecomp-Windows-x64.exe) and follow the [first-run instructions](docs/windows-preview.md)
- [Developer build and verification](docs/native-recompilation.md)
- [Linux developer build](docs/linux-development.md)
- [Supported disc and archive research](docs/ps2-disc-and-archives.md)
- [PS2 track and car modding guide](docs/modding.md)
- [Import PS2 Race Driver 2 circuits and inspect donor cars](docs/race-driver-2-import.md)
- [Project plan](PLAN.md) and [acceptance checklist](docs/acceptance-checklist.md)

This repository contains project documentation, build tooling, and patches. Supply your own disc data when building and running the game. The [upstream license notice](patches/LICENSE) applies to upstream code in the patches.

## License and attribution

The original launcher code, build scripts, tests, patch contributions and documentation by PipeKnight are available under the [MIT License](LICENSE). I use AI coding tools to help implement and test the project.

Upstream code retains its [original notice](patches/LICENSE). Third-party libraries, tools and embedded notices retain their respective licenses. The project license grants no rights to the original game, its data, trademarks, artwork or code generated from a player's copy. Supply your own compatible disc image.

The button layouts of controllers that SDL does not know come from the community's [SDL_GameControllerDB](https://github.com/mdqinc/SDL_GameControllerDB) at commit `70f82c2cf9390c3f0add552eb36b60d360c4f91d`, unchanged, under the [zlib licence](third_party/gamecontrollerdb/LICENSE).

## Steering wheel and pedals

Choose **Wheel and pedals** under Controller layout or launch with
`--controller-layout wheel`. Press **F6** in windowed mode and follow the title bar.
See the [calibration guide](docs/wheel.md) for separate USB pedals, shared axes and testing.

## Controller layout

In RecompLauncher, choose **Controller layout → Racing triggers**, or launch with `--controller-layout racing-triggers`. The right trigger sends pressure to PS2 Cross and the left trigger sends pressure to PS2 Square. The original face buttons still work at full pressure. The game must use Cross and Square for acceleration and braking to use this preset. The classic layout maps the physical triggers to PS2 L2 and R2. With the racing layout, the keyboard can still send L2 and R2. This preset uses analog triggers on SDL-compatible controllers.

## Checking the render size

After rebuilding the Windows runner from this source, check the window title during gameplay. The GPU path shows the active multiplier and the size of the image it generates before fitting it to the window. For example, `2x 1024x896` means the game supplied a 512 by 448 picture. The title samples the renderer about once a second. A brief transition can occur between samples.

The window dimensions, the picture aspect ratio and the internal render scale are independent. Changing the output size alone cannot widen the camera view. When reporting a display issue, include the title reading, the scene and whether you used Auto. Remove personal paths before sharing logs.

## Auto Scale

Select **Auto (2x to 1x)** under Internal resolution or pass `--render-scale auto`. The renderer prepares 1x shaders at startup and can switch to 1x after sustained slow frames. Manual scales from 1x to 4x remain available. Your output size, aspect ratio and memory cards are independent of this setting. Older cache markers are ignored.

## Low Spec settings

See [Low Spec and single-core settings](docs/low-spec.md) for the two optional CPU profiles and a comparison procedure.

## Gamepad button swaps

Open **F1 → Change keys → Gamepad buttons**. On a controller, hold Select (Back) and press Start to open the quick menu. Use the D-pad to highlight a physical button, press the bottom face button to select it, then do the same for the second button. The two PS2 actions trade places. For example, swapping Bottom and Right moves Cross to the right face button and Circle to the bottom one.

The right face button or Esc cancels an unfinished swap. **Restore gamepad buttons** asks for confirmation. The quick menu always uses the original controls, even if you swap Cross and Circle. The game's own menus use your swapped buttons.

The four face buttons, both shoulders and both stick clicks share one layout across both ports. The game stores the layout as `pad_buttons` in `keys.ini`. Keyboard bindings, wheel calibration, analog triggers, Start, Select, D-pad and stick axes stay independent. The classic and racing trigger presets still work. With racing triggers, pressing the newly assigned Cross or Square overrides the corresponding partial trigger until you release the digital button.

[RetroAchievements sign-in and race startup](docs/retroachievements.md)

## Android

The [Android version](https://github.com/PipeKnight/toca-race-driver-3/releases/tag/v1.1.0) is for 64-bit ARM phones with Android 9 or later and Vulkan, and takes only SLUS-21182 v1.02. Version 1.1.0 passed its acceptance on 28 December 2026 on one phone, a Xiaomi 13 Ultra. Other phones are untested. [How it is built](android/README.md).

How the console finds the smaller levels of a texture (`mip-addresses`) was measured by TellowKrinkle, F0bes and refractionpcsx2 in [a PCSX2 discussion](https://github.com/PCSX2/pcsx2/discussions/5604). The patch follows their findings and contains no code from PCSX2.
