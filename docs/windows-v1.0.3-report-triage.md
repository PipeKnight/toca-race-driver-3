# Windows v1.0.3: setup failure and first-race performance

These are two separate player reports. Neither has been reproduced; this note records the evidence, candidate fixes, and checks needed before shipping. The full reports are in the [maintainer-only Developer Hub](https://recomplauncher.com/dev?tab=reports); do not attach raw player logs to a public issue or PR.

## 1. SDL2 extraction may fail during Easy Setup

**Observed:** On December 9, Windows v1.0.3 with RecompLauncher 0.95.0-beta.1 reported setup exit code 3 and a truncated message: `SDL2-2.32.10/test/testrendertarget.c: Can't rest…`. Code 3 means setup or launch failed; it does not identify the failing operation on its own.

**Leading hypothesis:** Windows tar extracts the file but fails to restore its archived modification time and returns a nonzero status. [The v1.0.3 change](https://github.com/PipeKnight/toca-race-driver-3/commit/7becef4ae157f9d1292fabe731d61447e06c7d53) switched the Windows no-`unzip` branch to `tar -xmf` for **wgpu only**. In [the pinned SDL2 fetcher](https://github.com/exoteric33/ps2-native-recomp/blob/v0.0.5/scripts/fetch_sdl2.sh#L15-L24), that branch still uses `tar -xf`. [The local patch](../patches/ps2-native-recomp-v0.0.5-windows-build-paths.patch) adjusts SDL2 path handling, not extraction flags. The excerpt is consistent with timestamp restoration but does not rule out a permissions, security software, disk, or path problem.

**Candidate fix and acceptance:**

1. Read the full Setup log first. Identify the first failing command and exact tar diagnostic. If it says timestamp restoration failed, mirror wgpu's Windows-only `tar -xmf sdl2.zip` fallback in the local SDL2 patch. Keep the pinned SHA-256 verification, normal `unzip` and non-Windows behavior, and error propagation. Do not ignore a nonzero exit or turn a partial extraction into a cache hit.
2. On Windows 11 with the tar shipped by the affected environment, exercise the no-`unzip` branch with the exact pinned SDL2 ZIP in a fresh writable directory. Record the baseline and candidate exit code and confirm the candidate produced the required headers, libraries, and DLL. Check the directory with spaces/brackets used previously as a separate path regression check, not as evidence of this report's cause.
3. Run RecompLauncher's actual [`prepare` then `start` contract](../recomplauncher.json) with the exact v1.0.3 Easy Setup ZIP for the baseline, and with the exact packaged candidate for comparison (see the [portable executable release rules](../AGENTS.md#windows-release-downloads)). Use isolated test data and a fresh `{data}/cache/setup` rather than deleting an existing player's data. Record package hash and launcher version; verify setup exits successfully, the game reaches the menu, and a second launch reuses the setup. A compile-only check does not exercise this failure path.

## 2. Low FPS in the tutorial race

**Observed:** On December 11 a different Windows v1.0.3 report described very low FPS in the tutorial race and otherwise smooth gameplay. We do not yet know the time profile of the slowdown, renderer/backend, hardware, driver, disc revision, or render settings.

**Hypothesis to test:** First-use shader compilation, pipeline creation, or shader-cache loading may run on the critical path at race entry. This would usually show up as frame-time spikes or a slowdown that eases with time or on repeat. Persistently high frame times in the same tutorial after warmup would point away from a one-off compile. Cold asset I/O, decompression or GPU uploads can also improve on repeat, so a warm rerun by itself does not prove a shader cause.

**Measure before changing startup:**

1. Keep the same build, machine, backend, disc, profile snapshot and rendering settings. Capture the tutorial from loading through the start and a repeatable opening segment. Compare a cold run (isolated cache), a same-process replay, a restarted run with the persisted cache, and a known-smooth race as a control. Where practical, invert which race is first in a separate cold run. Leave the setup build and saves intact when isolating the runtime cache.
2. Collect frame times (median, 95th/99th percentiles and spikes), time-to-control, and CPU/GPU timings. Correlate spikes with shader/pipeline creation and cache load/hit/miss events versus asset reads, decode and texture uploads. Note whether slowdown is only at entry or continues through the race.
3. If shader/pipeline work is confirmed, test targeted, optional precompilation or moving the demonstrated work into the loading phase. Reuse a compatible cache when supported and invalidate it when its renderer/backend, driver or shader/build inputs change. Do not move all compilation to startup blindly. Compare the candidate with the same cold/warm runs and report any extra loading time as well as improvements to gameplay frame times. If shader events do not explain the slow frames, investigate the measured bottleneck instead.

Keep install and performance validation independent. Neither an SDL2 fix nor a better shader-cache path proves the other report is resolved.
