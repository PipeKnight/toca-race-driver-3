# TOCA Race Driver 3 PS2 recompilation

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

## Steering wheel and pedals

Choose **Wheel and pedals** under Controller layout or launch with
`--controller-layout wheel`. Press **F6** in windowed mode and follow the title bar.
See the [calibration guide](docs/wheel.md) for separate USB pedals, shared axes and testing.

## Controller layout

In RecompLauncher, choose **Controller layout → Racing triggers**, or launch with `--controller-layout racing-triggers`. The right trigger sends pressure to PS2 Cross and the left trigger sends pressure to PS2 Square. The original face buttons still work at full pressure. The game must use Cross and Square for acceleration and braking to use this preset. The classic layout maps the physical triggers to PS2 L2 and R2. With the racing layout, the keyboard can still send L2 and R2. This preset uses analog triggers on SDL-compatible controllers.
