# Windows v1.0.3: setup failure and tutorial-race performance

These reports concern two separate issues. The original reports and player attachments are available in the [Developer Hub](https://recomplauncher.com/dev?view=reports). This note records the relevant diagnostics without sharing player logs or paths.

## SDL2 extraction during Easy Setup

The full v1.0.3 report shows `Can't restore time: Invalid argument` for multiple files under `SDL2-2.32.10`, followed by `tar.exe: Error exit delayed from previous errors`. RecompLauncher 0.95.0-beta.1 reported setup exit code 3. The earlier [timestamp fix](https://github.com/PipeKnight/toca-race-driver-3/commit/7becef4ae157f9d1292fabe731d61447e06c7d53) covered wgpu. The [pinned SDL2 fetcher](https://github.com/exoteric33/ps2-native-recomp/blob/v0.0.5/scripts/fetch_sdl2.sh#L15-L24) still used `tar -xf` when `unzip` was unavailable.

The [Windows build patch](../patches/ps2-native-recomp-v0.0.5-windows-build-paths.patch) now uses `tar -xmf` for that SDL2 fallback on MinGW/MSYS. It keeps the pinned archive checksum, the `unzip` path, the non-Windows fallback and tar error propagation. The `-m` flag skips restoring archived modification times.

Both commands returned 0 on the test PC with Windows `bsdtar` 3.8.8 and the exact pinned SDL2 ZIP. `-xf` restored the archived timestamp of `test/testrendertarget.c`. `-xmf` kept the extraction timestamp and produced the expected header, import library and DLL. The player's timestamp rejection was not reproduced on this filesystem.

The candidate Easy Setup ZIP (`2df02b99de6c1ac61d4cc9fc3ead51ba0a9e82180126cde6f4e1333bb9d20dab`) passed its manifest `prepare` command against an empty Windows player cache in a path containing spaces and brackets. The installer used its Windows tar fallback, installed SDL2 and built the native runner. Two launches through the manifest `start` command reached the five-frame limit and reused the prepared runner. This check used a synthetic PAL disc (`SLES-53087`) and dummy video and audio. The retail-disc check below uses the same package.

## Low FPS in the tutorial race

Report #197276 used v1.0.3, the North American `SLUS-21182` disc, a Ryzen 5 5600X and an RTX 3070 on Direct3D 12. The runner compiled its nine shaders at initialization in 1.479 seconds and recorded no wait for the mipmap pipeline. At guest frame 7499 it blocked for 2.2 seconds to translate and compile the previously unreached game-code entry at `0x00240228`. The audio queue ran dry at frame 7500. That identifies the cause of one pause. The log lacks race markers, a frame-time trace and the selected internal resolution, so it leaves sustained tutorial FPS and any separate first-use shader stalls unverified.

1. Compare a cold tutorial run, a repeat in the same process, a restart with the existing translation and shader caches, and a known-smooth race. Use the same build, disc, profile snapshot, backend and internal resolution. Record the slowdown's location and duration, along with median and tail frame times.
2. Correlate slow frames with game-code translation, pipeline creation, asset reads, decode and texture uploads. A faster repeat alone cannot identify which cache mattered.
3. If the pause at `0x00240228` reproduces, test including that entry in the local build for the affected disc revision. Any sustained slowdown needs its own profile before changing renderer startup.

## Retail Easy Setup and World Tour introduction

On Windows 11 25H2 build 26220.9606, the same ZIP prepared the retail North American disc (`SLUS-21182` v1.02) in a new player directory with an empty setup cache. The build downloaded the pinned dependencies, unpacked SDL2 2.32.10, translated 224 units, linked the runner and reported `Ready to play`. Both manifest launches reused that runner and entered the Oschersleben World Tour introduction. The retail disc's executable identity matched the player's log.

The frame trace measures guest frames on a Core i7-12700 and RTX 4070, with Direct3D 12, 1× internal resolution, the normal windowed renderer and the same scripted controller input on each launch. Each run started without a memory card. The first launch began with an empty runtime cache. The repeat ran in a new process and reused the cache. The control changed only `PS2_VU_LIVE` to a new empty directory and kept the prepared build and the usual EE cache path.

| Guest frames | Runtime cache | Mean FPS | P95 frame interval | Worst frame | VU1 interpreter calls |
| --- | --- | ---: | ---: | ---: | ---: |
| 2700–2876 | First launch | 19.15 | 55.73 ms | 73.07 ms | 2,006,993 |
| 2700–2876 | Repeat | 57.35 | 16.83 ms | 87.51 ms | 0 |
| 2700–2876 | Empty VU1 only | 12.59 | 107.47 ms | 176.26 ms | 1,911,474 |
| 3200–3599 | First launch | 59.42 | 16.84 ms | 16.87 ms | 0 |
| 3200–3599 | Repeat | 59.95 | 16.72 ms | 16.74 ms | 0 |
| 3200–3599 | Empty VU1 only | 59.42 | 16.84 ms | 17.14 ms | 0 |

At race entry, the first launch ran 24 new VU1 programs through the interpreter while the background compiler built them. The 8.9-second build finished at the end of the slow interval. The repeat loaded 46 compiled programs at startup and logged zero interpreter calls in that interval. Redirecting only the VU1 cache reproduced the slowdown. The compiler took 13.6 seconds for its first batch in that control. Each launch compiled the nine renderer shaders before entering the race. Frames 3200–8400 averaged 59.89 FPS on the first launch and 60.00 FPS on the repeat. That longer sample includes time after the scripted driver stopped moving. These runs cover entry and race pacing at 1×, with the full race and higher scales outside the measured scope.

The repeat still had two brief race-entry frames over 50 ms. The first launch also had a 237.90 ms rendering wait near frame 3037 and a 6.33-second startup pause at frame 541. The separate EE translation at `0x00240228` in the player's report did not occur in these runs. The setup changes below address the VU1 slowdown and the subsequently reproduced EE pause.

## Windows VU1 warm-up

Windows Easy Setup runs the stock North American `SLUS-21182` v1.02 introduction in the background after building the runner. The same step runs when the portable executable creates its first local build. The warm-up reads the selected disc and uses a temporary game directory without a memory card. The game has no visible window during this step. The runner waits for queued VU1 jobs to finish and stores the resulting libraries in the player directory's per-build runtime cache. The downloadable package ships the warm-up logic. Original game data and compiled programs stay local.

The setup lock covers the warm-up. Setup reuses the recorded cache when its libraries are present, and can retry a failed warm-up. A failed or timed-out warm-up leaves normal live compilation available, and other disc revisions retain their usual first launch. The reference launch path keeps its existing cache format and only publishes newly prepared libraries after the headless run succeeds.

The finish also exercised the EE entry from the player report. The initial VU1-warmed build stalled for 4.97 seconds at guest frame 12125 while translating `0x00240228` and ran out of queued audio. The Windows reference pack now lists that address for local translation during preparation. The address applies to the matched reference disc and ships without any code bytes from the game.

The corrected Windows runner used the player's power-on controller recording on the RTX 4070 with Direct3D 12. The input replay initially differed at a menu checkpoint before the race. Continuing with the recorded input reached the same finish transition at guest frame 12126 and continued into the post-race video. Several in-race draw counts also matched the original run. The recording stays local.

At 1×, frames 7705–12126 averaged 59.80 FPS, with a 16.79 ms p95. A 117.21 ms frame at track entry included 108.4 ms waiting for the window thread while it presented a picture. From frame 7800 through the finish the measured rate was 59.96 FPS, the slowest rolling 60-frame interval was 59.44 FPS, and every frame took at most 17.34 ms. Frame 12125 took 16.67 ms with the EE entry compiled during setup.

At 2×, frames 7705–12126 averaged 57.96 FPS, with a 20.43 ms p95 and a 52.94 ms maximum. The worst rolling 60-frame interval averaged 45.54 FPS. Slower frames had window-thread wait and no VU1 interpreter calls. Frame 12125 took 16.75 ms and the run logged no audio underruns. Both 1× and 2× reached the post-race video at frame 12400. Each used a separately prepared player cache. Initial startup loaded 46 VU1 programs, and repeated setup reused the cache without a second warm-up. The second fix removes the reproduced compilation pause. Rendering at 2× can still miss the 60 FPS cadence.
