# Windows v1.0.3: setup failure and tutorial-race performance

These reports concern two separate issues. The original reports and player attachments are available in the [Developer Hub](https://recomplauncher.com/dev?view=reports). This note records the relevant diagnostics without sharing player logs or paths.

## SDL2 extraction during Easy Setup

The full v1.0.3 report shows `Can't restore time: Invalid argument` for multiple files under `SDL2-2.32.10`, followed by `tar.exe: Error exit delayed from previous errors`. RecompLauncher 0.95.0-beta.1 reported setup exit code 3. The earlier [timestamp fix](https://github.com/PipeKnight/toca-race-driver-3/commit/7becef4ae157f9d1292fabe731d61447e06c7d53) covered wgpu. The [pinned SDL2 fetcher](https://github.com/exoteric33/ps2-native-recomp/blob/v0.0.5/scripts/fetch_sdl2.sh#L15-L24) still used `tar -xf` when `unzip` was unavailable.

The [Windows build patch](../patches/ps2-native-recomp-v0.0.5-windows-build-paths.patch) now uses `tar -xmf` for that SDL2 fallback on MinGW/MSYS. It keeps the pinned archive checksum, the `unzip` path, the non-Windows fallback and tar error propagation. The `-m` flag skips restoring archived modification times.

Both commands returned 0 on the test PC with Windows `bsdtar` 3.8.8 and the exact pinned SDL2 ZIP. `-xf` restored the archived timestamp of `test/testrendertarget.c`. `-xmf` kept the extraction timestamp and produced the expected header, import library and DLL. The player's timestamp rejection was not reproduced on this filesystem.

The candidate Easy Setup ZIP (`2df02b99de6c1ac61d4cc9fc3ead51ba0a9e82180126cde6f4e1333bb9d20dab`) passed its manifest `prepare` command against an empty Windows player cache in a path containing spaces and brackets. The installer used its Windows tar fallback, installed SDL2 and built the native runner. Two launches through the manifest `start` command reached the five-frame limit and reused the prepared runner. This check used a synthetic PAL disc (`SLES-53087`) and dummy video and audio. Retail game startup and race performance still need a separate check.

## Low FPS in the tutorial race

Report #197276 used v1.0.3, the North American `SLUS-21182` disc, a Ryzen 5 5600X and an RTX 3070 on Direct3D 12. The runner compiled its nine shaders at initialization in 1.479 seconds and recorded no wait for the mipmap pipeline. At guest frame 7499 it blocked for 2.2 seconds to translate and compile the previously unreached game-code entry at `0x00240228`. The audio queue ran dry at frame 7500. That identifies the cause of one pause. The log lacks race markers, a frame-time trace and the selected internal resolution, so it leaves sustained tutorial FPS and any separate first-use shader stalls unverified.

1. Compare a cold tutorial run, a repeat in the same process, a restart with the existing translation and shader caches, and a known-smooth race. Use the same build, disc, profile snapshot, backend and internal resolution. Record the slowdown's location and duration, along with median and tail frame times.
2. Correlate slow frames with game-code translation, pipeline creation, asset reads, decode and texture uploads. A faster repeat alone cannot identify which cache mattered.
3. If the pause at `0x00240228` reproduces, test including that entry in the local build for the affected disc revision. Any sustained slowdown needs its own profile before changing renderer startup.
