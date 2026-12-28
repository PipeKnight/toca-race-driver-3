# RecompLauncher submission

Prepare the `v1.0.0` release from this checkout. Players supply their retail PlayStation 2 ISO or DVD CHD. The release contains the launcher, source archives and patches. Setup generates the runner locally, and Play continues to read the player's disc.

## Disc compatibility

The normal launcher reads `SYSTEM.CNF`, validates the retail PS2 serial and the `RDH` archive files, and checks that `BOOT2` names a MIPS ELF. It uses `VMODE` for PAL or NTSC and derives the default from the serial when the field is absent. The runner and live code caches are keyed by executable content and the backend patch set. The launcher accepts revisions without a full-image size or checksum allowlist.

The recognized retail serials are `SLES-53087`, `SLES-53088`, `SLES-53089`, `SLUS-21182`, `SLPM-66881`, `SLPM-55046`. This list follows the [PCSX2 game index](https://raw.githubusercontent.com/PCSX2/pcsx2/master/bin/resources/GameIndex.yaml). Disc recognition is separate from gameplay verification. The local gameplay reference is `SLUS-21182` v1.02. Record the title, serial, revision, boot, race finish, autosave and cold reload for each other retail build before advertising it as tested. The TOCA 3 extracted-folder reader, Road America pack and DTM overlays still require the US reference executable and archive layout. Other discs use the generic backend without reference-specific mod hooks.

Saves are named after the disc's serial. The reference keeps its existing `toca-slus-21182.ps2` name. Regional saves stay in separate cards, and changing the disc format keeps the card for that serial.

## Windows candidate

Keep the Windows download as one portable executable. Run the package build from the repository root in PowerShell.

```powershell
.\scripts\New-WindowsPreview.ps1 -CatalogAsset -Destination build\catalog\windows `
    -ArchiveCache 'C:\Downloads\recomp-sources'
```

Upload `TocaRecomp-Windows-x64.exe` for direct downloads and `TocaRecomp-v*-Windows-x64.zip` for RecompLauncher. Publish the corresponding `.sha256` files. The ZIP contains the same portable EXE and `recomplauncher.json` at its root. Use the ZIP as the Windows asset in the catalog and use the staged folder for the local **Add a build** check. A catalog profile fallback remains available for installations from a bare EXE. [RecompLauncher developer guide](https://github.com/elripalda/RecompLauncher/blob/main/docs/DEVELOPERS.md#where-the-file-goes)

## Native Linux candidates

Use the same pinned upstream ZIP and libchdr archive from [WindowsPreviewSources.psd1](../scripts/WindowsPreviewSources.psd1). Stage the AppDir on Windows or any machine with PowerShell 7.

```powershell
.\scripts\New-LinuxAppDir.ps1 -ArchiveCache 'C:\Downloads\recomp-sources' `
    -Destination build\catalog\AppDir -Version '1.0.0'
```

In Linux, package the same AppDir both ways. Use a verified x86-64 [AppImageTool](https://github.com/AppImage/appimagetool/releases/tag/1.9.1) and [Type 2 x86-64 runtime](https://github.com/AppImage/type2-runtime/releases).

```bash
bash scripts/Package-LinuxPreview.sh build/catalog/AppDir build/catalog/linux \
    /path/to/appimagetool-x86_64.AppImage /path/to/runtime-x86_64
```

Run `AppRun --prepare --disc PATH` once or use Easy Setup. On glibc-based x86-64 Linux, setup reuses compatible host tools when available. It can also download a pinned Clang, CMake, Ninja, Python and SDL development SDK with curl. That route downloads about 300 MiB of tools on a clean setup, plus the graphics dependency. It keeps the SDK and the build in the chosen setup directory and needs no system installation. Set `TOCA_LINUX_TOOLS=portable` when preparing to select the SDK explicitly. The toolchain versions and package checksums are recorded in [linux-sdk.explicit](../scripts/linux-sdk.explicit).

Use a Vulkan-capable desktop for hardware rendering. Verify a clean Linux desktop and Steam Deck before listing them as tested. Flatpak and Proton need their own setup and race checks.

## RecompLauncher checks

- Add the staged Windows directory or unpacked Linux package using **Settings → Developers → Add a build**. Inspect the Developer tab, choose a retail PS2 disc, run Easy Setup and then Play.
- RecompLauncher 0.90 Beta 70 shows Developer tools for a verified developer account or a library with an existing build added through Developer tools. A fresh signed-out profile hid the Developer section. The in-launcher Easy Setup and Play check is pending access to Developer tools.
- Confirm setup reports progress and returns success without starting the game. Change to a second retail disc, run setup, and check that Play opens the matching runner. Keep the disc available after setup.
- Confirm automatic display mode uses fullscreen in Big Picture. Check that the Windowed and Fullscreen settings override it.
- Run the unpacked Linux `AppRun` with `APPDIR` set to the install folder and `APPIMAGE` unset. Confirm cards, `keys.ini`, logs and build caches live under the selected data directory. Inspect the AppImage's root profile and repeat from the tarball.
- Both platforms use the explicit `--data-dir` or `RECOMPLAUNCHER_DATA` in managed mode. The profile uses `{data}/cache/setup` for the local build and declares the memory cards and settings for backup.
- The executables have no self-update path. Managed launches go directly through the profile and disable automatic input recording by default.
- Upload the original square icon from [store-art](../store-art/) and three distinct 16:9 screenshots captured in a race at 1920×1080 or higher. Keep screenshots outside the downloadable packages.

## Release v1.0.28

Published on 27 December 2026 from `b19a099`, built in [run 51990336873](https://github.com/PipeKnight/toca-race-driver-3/actions/runs/51990336873).

- [x] v1.0.27 on Linux, a complete setup without a compiler of the computer's own: both starts with `--direct` refused.
- [x] v1.0.28 over that folder, with only the programs that SteamOS has: the setup and two starts with `--direct`. A memory card in the folder stayed as it was. The setup was cut off once by a time limit of the test and continued in the same folder.
- [x] Pictures of the opening from the same installation, looked at.
- [x] The finished EXE under Wine: its files, its disc check with the right disc and a wrong one, and no console window beside a stand-in for the game. Wine has no `curl.exe`, so a stand-in took the downloads of the first setup and handed over a wrong archive, which the setup refused.
- [ ] The whole setup and the game on a real Windows PC, a Steam Deck and a Mac.
- [ ] Whether the pauses after a save are shorter in this game.

## Launcher Features in RecompLauncher

RecompLauncher counts four features since December 2026. Results out of six in older notes use the previous scale.

On 26 December 2026 the Developer Hub showed 3 of 4 for this game with Easy Setup, Game Settings and Cloud Saves. Straight to Game was missing because the profile did not say what Play opens.

- [x] Start the released v1.0.27 packages with the launcher's own arguments and list every window. The Linux `AppRun` and the Windows EXE under Wine open the game without the disc picker. A small test window stood in for the compiled game. As a control, a normal start of the EXE showed the picker.
- [x] Add `"opens": "game"` to `start` in `recomplauncher.json` and cover it with a unit test.
- [x] Close the empty console window that stayed beside the game when RecompLauncher started the Windows EXE. It can still flash at the start. Messages and the exit code reach the launcher as before.
- [ ] Repeat the start in RecompLauncher on Windows and with the macOS package.
- [ ] Confirm 4 of 4 on the Hub card. RecompLauncher reads the profile inside the release; v1.0.28 is the first with the entry.

## Local release checks

The RecompLauncher packaging workflow runs on pull requests and can also be started in GitHub Actions. Its Windows and Linux jobs validate the profile and disc detector and build the portable EXE or Linux tarball, respectively. Gameplay checks use the owner's copies and are run locally.

For Windows release candidates, use the manually dispatched workflow. After both packaging jobs pass, its attestation job signs build provenance for the exact portable EXE and Easy Setup ZIP. Verify the downloaded files before testing or publishing them.

```powershell
gh attestation verify .\TocaRecomp-Windows-x64.exe --repo PipeKnight/toca-race-driver-3
gh attestation verify .\TocaRecomp-v1.0.2-Windows-x64.zip --repo PipeKnight/toca-race-driver-3
```

The Windows entry point unpacks the pinned Python runtime locally on first use. The Python setup helper uses the Windows TLS stack for dependency downloads, validates their SHA-256 digests, prepares the native runner from the player's disc, and reuses an existing compatible setup. Both setup and play run under the machine's existing PowerShell policy without starting PowerShell. A clean Windows Sandbox check should cover setup, subsequent direct launch, and the same portable data directory. Attestation establishes build provenance. Windows publisher signing is a separate step.

The [Windows v1.0.2 candidate](https://github.com/PipeKnight/toca-race-driver-3/actions/runs/47629519858) passed a cold setup in Windows Sandbox build 26100.9606 with the default Restricted PowerShell policy. The sandbox compiled a runner from a synthetic DVD and preserved a formatted test memory card during normal and direct runs with the dummy SDL display and audio drivers. The sandbox did not open an interactive desktop for this test. Audit events showed the launcher starting Python and the native runner without a PowerShell process in their launch chain. A new playthrough with a retail disc remains outside this synthetic smoke test.

The Windows candidate built 224 game units from `SLUS-21182` v1.02 and booted both ISO and DVD CHD for 600 guest frames on an RTX 4070 using Direct3D 12. Existing Sprintcar profile input reached frame 3,120. It read 341 card pages and wrote none. The memory card copy kept its original contents.

The profile passed the RecompLauncher JSON schema. The Linux tarball and AppImage both included byte-for-byte copies of the profile at their roots. In Ubuntu 24.04 under WSLg, the unpacked candidate prepared successfully with `APPIMAGE` unset. Both the ISO and the DVD CHD ran for 180 guest frames with Vulkan software rendering. Switching disc format reused the prepared build. The launcher wrote `keys.ini` under the selected data folder and kept the install tree unchanged. The standalone Windows launcher also booted for 180 guest frames from a full extraction of the reference ISO.

A separate clean data directory forced the pinned Linux SDK from the release. The unpacked launcher installed the SDK from a seeded package cache and built and ran the reference ISO for 180 frames with software Vulkan. The compiler and player data paths both contained spaces, and the launcher used the SDK compiler throughout. The same setup also booted the reference CHD. A package with an intentionally incorrect SHA-256 was rejected by the SDK installer.

On Windows, the published ZIP was unpacked and its manifest's prepare and start commands were run against the reference ISO with an existing build cache. Setup returned ready, Play reached 180 guest frames, and the extracted program and manifest kept their original hashes.

The RecompLauncher submission check found Easy Setup in the published Windows ZIP. After attaching a new asset to an existing release, rerun **Look It Up** to refresh the file list and then **Check My Repo** to refresh the profile check.

On Windows, a disposable copy of the release launcher used a nonmatching reference ELF fingerprint to select the generic backend with the original US disc. It built the runner in a separate cache, reached 600 guest frames, and reported zero audio underruns and dropped samples. This exercises the generic build and startup path. Booting an authentic disc from another region and completing a race on it still require that disc.

The submission artwork is under `local/recomplauncher-store-art/` on the test PC. It contains the 1024×1024 project icon and three unedited 1920×1080 gameplay captures from the Windows candidate. Each PNG is under 8 MB. The captures show the Silverstone grid from a trackside camera and two sections of the UK Rally stage.

## Wider release coverage

- The Windows launcher prepares itself with pinned build tools. Standalone players need network access for first setup unless they preseed the dependency cache.
- SteamOS, Bazzite, Flatpak and Proton need deployment and controller checks before listing them as tested.
- Verify more retail regions with their original discs. The profile uses serial checks and omits the optional `dumps` badge, which would read the entire disc at setup.
- Recomp Achievements need separate completion events and verification.

## Send to the catalog

The submission form is [RecompLauncher Submit](https://recomplauncher.com/submit). List the platform and region combinations verified on their real hardware. GitHub release checksums and pinned source-archive SHA-256 values are independent of player-disc compatibility.
