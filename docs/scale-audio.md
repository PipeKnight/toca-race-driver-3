# Manual resolution changes and sound

## Optional host mix for engine cutouts

Select **Engine sound → Soften engine cutouts** in the launcher settings for a build exposing this option. On the command line, add `--soften-engine-cutouts` to the play command, including when using `--direct`. This opts in for that run only. Default launch settings leave the environment unchanged. The separate Windows disc picker remembers its own selection for standalone play.

The Clio can briefly set all twelve monitored engine volumes to zero while pitched loops keep advancing. In a rear impact on the NTSC disc, volume writes at 20.7407 and 20.8905 seconds after checkpoint restore bracketed the mute. The dry group fell below 128 for 191.104 ms. The output device continued playing other effects. Coasting instead of reversing avoided contact and reduced the longest quiet interval to 1.042 ms.

Enable **Soften engine cutouts** in the standalone Windows picker, or use `PS2_TOCA_ENGINE_BLEND=1`. The host watches for two pitch-matched quartets and another pair. After 12 ms of group silence it can mix a quiet, currently running loop through the master gain with an 8 ms ramp. The contribution times out even during an intentional mute. Reset, voice re-key, changed sample source and disabled dry routing cancel the blend. The guest registers, capture rings, reverb and dry bus trace stay unchanged. A failure from Check-VoiceTrace.py remains a failure.

Compare the same checkpoint with the option off and on. Dump chip.wav and align samples by index. The test case changed the output only during a 144 ms interval after impact. A separate 3,450-field fixed-camera drive and the no-contact control both produced identical PCM with either setting. Leave it off for strict guest audio. PAL, camera transitions and longer engine losses need separate checks.

## Sustained mute while accelerating

In the Clio capture the active quartet can move between voices 0–3 and 4–7, with auxiliary pairs at 8–9 or 10–11. The extended path needs an initially audible bank, followed by simultaneous zero volumes, a matching auxiliary pair and two pitch changes. It uses only live, routed voices. A re-key, source replacement, noise or routing change discards the affected contribution. A main pitch update renews a 220 ms window. During the first ten seconds of silence, if that pitch holds steady during a shift, fresh auxiliary updates can keep the mix active for up to 440 ms after the last main update. A static auxiliary pitch cannot extend this window. After ten seconds the mixer also requires a recent pitch change on an auxiliary pair (8–9 or 10–11). The pair must keep the same source between observations. A key-on, a switch to a different source or a change on the main layer alone cannot renew a prolonged mute. The mix fades out if updates stop. This option can still make a deliberate transition audible, so it remains off by default. A 500 ms event in the runner log indicates this specific condition.

For the regression test, mute voices 0–11 on core 0 from 5 to 10 seconds in a private test runner. Preserve pitch changes, envelopes, voice stepping and other sounds. The diagnostic dry bus must stay quiet for five seconds regardless of the host mix. Compare stereo PCM with the option off and on. Outside the mute and its 8 ms release the streams must agree. Also compare a normal drive without injection. Repeat with the mute extended through second 21. The earlier guard stopped at 15.205 s despite continued updates. With the new guard, check that the recovered signal remains present in each of the last five seconds and ends within 8 ms of normal volume returning. Hold auxiliary pitches constant as a negative control and check that the ten-second limit still takes effect. The injected mute tests a possible cause. It cannot identify the cause of the original report by itself.

## Separate scale-switch report

The Windows PAL report changed from 4× to 2×, then 1× and back to 2×. The runner logged several seconds of shader work and five audio starvation events. At fixed resolution there were also long sections below 50 Hz. Those sections need separate CPU and graphics timing.

The fixed-scale renderer now prepares 1×, 2× and 4× pipelines at startup and retains programs across manual switches. This trades startup time for shorter interruptions. A prepared native return takes precedence. The renderer still reserves the destination buffers before switching. Auto Scale, benchmarking, custom shaders and the hardware path skip the additional preparation. Low Spec skips the extra startup work. Use PS2_PREWARM_STANDARD=0 to skip the additional preparation on a fixed scale. A previously unseen 3× program may still compile on first use.

## Local regression, 20 December 2026

Use the same SLUS-21182 Clio race state before frame 7021, Direct3D 12, 1280×720 window, an isolated card and the same EE and VU caches. Run for 510 fields, pressing Cross from field 7029 for 340 fields. Start at 4×. In a private build, request 2×, 1× and 2× at calls 60, 160 and 260 of apply_pending_scale respectively. Do not ship the switch driver. Set PS2_FRAME_LOG, PS2_DUMP_AUDIO=chip.wav and PS2_AUDIO_HEARD=device.wav. Keep the runner's stderr as runner.log in each trial directory. Use a baseline with a cold 2× pipeline.

Run `python scripts/Check-ScaleAudio.py before after`. Both captures had 1,635,200 identical guest PCM bytes. After excluding 100 ms at each end, the baseline had 67 silent 50 ms blocks on the device and the candidate had zero. The logged dry count fell from one (3.43 s) to zero. The largest measured frame interval after the first 40 samples went from 3668.17 to 51.22 ms. The candidate prepared the additional 2× set in 2304 ms before play. These figures measure switching, not a sustained speed increase. Neither a whole race nor the player's PAL system was reproduced here.

The separate engine-only report had no dry events across 1,502 seconds. A seven-second native vs 4× check produced identical chip output and did not reproduce loss of the engine. A full mix cannot establish that an individual voice stayed active. Compare voice levels and stream lifecycle around a reported dropout with other effects still audible. Clio paint and glass show triangular highlights at 4×. Inspect the lighting program and reflection pass separately.

## Looking for a missing group of voices

Set `PS2_VOICE_TRACE=1` for one run and capture the runner's standard error. Remove the setting afterwards. The trace is off by default. It records the contribution of each active SPU2 voice to the dry stereo mix in 100 ms windows. Each entry gives the core and voice, last start address, last pitch, active batches, pending key-ons and peak absolute contribution. The peak is measured before reverb, master gain, time stretching and the host audio device. Streaming input can also be audible without an active voice. A long run produces a large log.

For the SLUS-21182 Clio checkpoint near frame 7020, hold Cross at 7028 for 1400 fields and stop after 1800 fields. Run the following in the project root.

```powershell
python scripts/Check-VoiceTrace.py runner.log --core 0 --first 0 --last 11
```

Those twelve voices vary with the throttle and crossfade. Use them as a candidate group for this fixture only. Identify the group again for other cars and builds. The tool lists intervals below the threshold when a separate voice remains active. A silent individual voice is common during a crossfade.

At 1× and 4× the lowest group peak over 300 windows was 3764. Neither run emptied the device queue. Both chip recordings matched the uninstrumented 1× run byte for byte. The 4× run reached 59.46 Hz on average but one frame took 190.57 ms. The 1× run reached 60.03 Hz with a peak of 18.29 ms. None of this excludes intermittent loss in longer races or another vehicle's mix.

## Intermittent presentation stalls

In a 750-field repeat at fixed 4× the interval at field 7329 reached
4588.07 ms. The emulation thread waited 4579.08 ms for the window thread.
The graphics log recorded a combined submit and present time of 4603 ms,
and the device queue ran dry once with 4.35 seconds of silence. This
interrupts the entire mix. It does not explain an engine disappearing
while other sound continues. The next repeat peaked at 16.85 ms.

Three repeats with software SDL presentation averaged 43.70, 44.43 and
43.51 Hz. Accelerated SDL reached 44.50, 44.36 and 43.28 Hz. Neither
justifies switching all users away from WebGPU. Two 1550-field runs each
with Immediate (58.67 and 58.11 Hz) and Mailbox (58.38 and 57.71 Hz)
did not reproduce the long stall. Both modes can perform similarly.

To test a submission worker, unset PS2_HITCH_LOG and PS2_PRESENT_LOG.
Full hitch timing serializes submission even when the thread is requested.
Use PS2_GPU_WGPU_TIME=60 and check the reported job counts. For a stall
breakdown use a separate serial run with PS2_HITCH_LOG=100 and compare
the submit, present, acquire and window wait times. Do not add these
overlapping measurements.

In the serial path the runner now also reports separate wall times for
submit and present whenever the combined event is logged. The launcher
exports only the largest numeric values for each phase. They can come from
different frames. In a disposable build, delays of 750 ms before submit and
950 ms before presenting on different frames produced peaks of 755.8 and
951.0 ms. Two queue drains totalled 1.19 seconds. The same 370-field
control without delays had identical guest PCM, zero drains and a 55.15 ms
peak. There is no delay injection in the distributed patch.

A separate 4× comparison without hitch tracing confirmed approximately
two worker jobs per field when enabled. The 900-field worker runs averaged
51.55 and 58.68 Hz versus 57.12 and 58.51 Hz without it. Guest PCM matched
and none ran dry. Leave the default alone until the slowdowns can be
isolated from scheduling and the additional threads show a benefit.

## Paint highlight roll-off

The built-in GPU shader softens the paint highlight by default.
Set `PS2_TOCA_SOFT_PAINT=0` before launch for the original blend.
A custom shader supplied via PS2_GS_SHADER takes
precedence. This option is separate from the VU1 timing correction.

Removing every blended perspective draw on the daytime Clio grid also
removed the bodywork. A narrower test identified a 128×128 PSMCT24
reflection texture. That pass uses destination RGB multiplied by the
source alpha, then adds the reflection. Version 1.0.20 reduces only that
last addition as each underlying channel rises above 96. This leaves
dark glass alone. It does not repair low-poly normals or reconstruct
detail already clipped in the diffuse pass. The pass is recognized by
state. Coverage beyond this car, weather and lighting remains limited.

Use two clean Direct3D 12 runs from the same Clio checkpoint near field
7020. Hold Cross at 7028 for 340 fields. Capture 7095, 7168 and 7280 to
binary PPM at a single scale per pair. Repeat at 1× and 4×.

```powershell
python scripts/Check-ClioPaint.py before after
```

At field 7168 fully white pixels in the hatch sample fell from 94.74%
to 0.10% at 1× and 95.29% to 0.06% at 4×. The roof still had 45.59%
and 44.47% fully white pixels respectively. The checker also requires
at least 90% of the original region brightness and identical glass,
sky, road and gauge samples. All six captures with the new default passed.

The follow-up separates the texture, interpolated vertex lighting and
reflection passes. The diagonal on the number plate is visible in the
lighting alone. Even without reflections, modulation saturates the roof.
The new curve preserves the RGB ratios of the light on the 256×256
indexed body pass above a peak of 210 before modulation can clip it.
Strong reflections also fall off gradually. Both changes use the same
paint switch. At both scales all six roof and hatch samples were free
of pure white clipping and passed the brightness and control checks.
The plate still has a visible diagonal. This addresses highlight loss,
leaving the original mesh and vertex normals in place.

## Windows display recovery and short audio gaps

After a display acquisition or submission stall of at least one second
on automatic Direct3D 12, the next prepared launch tries Vulkan first.
Direct3D 12 stays available if initialization fails. Explicit backend
choices win. Set `PS2_TOCA_RETRY_VULKAN=0` to opt out. This only uses the
newest native log's header and last 512 KiB. It cannot unblock a driver
call already in progress.

At field 7020, replay the same 1,820 fields with Cross held. At 4×
Direct3D 12 averaged 37.56 FPS, Vulkan 59.81 and the automatic retry
path 59.97. At 1× Direct3D 12 averaged 59.86. Three explicit runs gave
identical pre-device audio and zero dry events. The slow 4× run stretched
36 seconds of device output. The retry run needed no stretching. These
are short local samples. A separate 4.603 s display stall on the old
path exceeds the sound reserve by a wide margin.

Build `scripts/Check-AudioGaps.cpp` with C++20, the patched backend on
the include path and its `host/stretch.cpp`. Simulated producer delays
cover 480, 512 and 1,024 sample requests, both field rates and ten
phases. With automatic recovery at fixed scale, dry events fell from
259 to 88. None occurred through 380 ms. At 420 ms 28 of 60 cases ran
dry and at 500 ms all did. The test also checks recovery to normal tempo.
The upstream length check now accounts for the partial search window at
end of input introduced by the earlier audio stall patch.

For a longer check, replay 4,600 fields from 7020 with Cross held for
1,400 fields. At native scale, even Vulkan blocked for 5.43 seconds in
presentation and audio went dry for about five seconds. With Vulkan
rendering and accelerated SDL D3D11 presentation, the same input averaged
59.89 FPS with no underruns. The pre-device audio was byte-identical.
Voice tracing covered 766 windows of 100 ms. Activity moved between
voices, so this cannot exclude an isolated engine effect cutting out.

When a previous automatic Vulkan retry itself logged a presentation
stall of at least one second, the next automatic launch at 1× to 4×
tries the accelerated SDL path. This is a one-launch recovery. Manual
backend and presentation selections take precedence. Low Spec, the
single-thread path and higher scales keep their existing presentation.

On the Clio sponsor panel at field 7168, the red lighting values on one
triangle were 233, 132 and 135. The bright wedge was absent from the
unlit texture. Limit only a first-corner outlier on rectangular livery
tiles with two similar neighbours, within the existing paint pass.
Check fields 7095, 7168 and 7280 at 1× and 4× with Check-ClioPaint.py.
The sampled glass, road and overlay stay unchanged. This check covers
one car and camera. Other reflective materials still need separate tests.

To exercise the engine mix, repeat the 7020 checkpoint for 3400 fields,
then add Cross at 8750 for 310 fields, Square at 9150 for 180 and Cross
at 9500 for 490 to the initial 1400-field acceleration. With voice tracing,
Check-VoiceTrace.py found no silent window in core 0 voices 0 through 11
over 566 samples of 100 ms. The loudest voice changed from 10 at rest
to 0 under acceleration. This tests the mix, not individual engine loops.

For the same test set PS2_VOICE_TRACE=1 and PS2_VOICE_BUS=0:0-11.
The optional bus monitor sums the selected voices after routing, gain
and envelopes. It measures the longest consecutive run with both
channels below 128 in absolute amplitude, including runs across window
boundaries. Run `python scripts/Check-VoiceTrace.py runner.log --max-quiet-ms 20`.
The check fails on missing windows, a different bus or a gap of at least
960 samples at 48 kHz. Neither variable is required for normal play.

In the NTSC Clio replay the longest gap was 50 samples (1.04 ms) across
566 windows. No device underrun occurred. Heavy load stretched 56.63 s
of game audio to 87.62 s. This separates rate problems from dry-mix
silence. A single missing engine layer can still be masked by another
voice in the same bank. Repeat on the PAL tutorial and isolate the
voice groups by throttle response before changing the mixer.

### Throttle control and device output

Compare 900 fields with no input against the first 900 fields with
Cross held from 7028. Count 100 ms windows where any voice in each
group reaches 128. On core 0 the counts for voices 0–3, 4–7 and 8–11
were 0/0/150 at idle and 108/116/22 with throttle in two repeats.
Testing just the idle voices would incorrectly report a dropout.

For the 3400-field repeat hold Cross for 1400 fields at 7028, 310
at 8750 and 490 at 9500. Hold Square for 180 at 9150. Record both
PS2_AUDIO_HEARD=device.wav and PS2_DUMP_AUDIO=chip.wav. The second
run had the same longest bus gap and zero dropped samples. After
trimming 100 ms at both ends, no 10 ms block in either stereo output
had a peak below 128. The device played 56.61 s in 57.83 s. Sound
stretching varied with load even though the bank stayed active.
Check the affected car and camera on PAL before inferring a cause.

## Separating key changes from a muted engine bank

For the same NTSC Clio checkpoint set `PS2_VOICE_TRACE=1` and
`PS2_VOICE_BUS=0:0-11` in the runner. Compare 1,250 fields of Cross
against the same input with ten fields of Triangle at 7570 and 8120.
Run `python scripts/Check-VoiceTrace.py runner.log --max-quiet-ms 100`.
The camera test is expected to flag two transitions. The fixed camera
control should pass.

Each optional `[bus-state]` line contains the window, group and three
sample counts. They show whether any voice was active, had a nonzero
volume register or had a nonzero pitch at the start of each 32-sample
batch. The estimates have 0.67 ms resolution. A sweep can have a nonzero
register while its effective gain is zero. Different voices can satisfy
each condition. Use the stereo bus for actual silence and the register
counts to investigate its cause. The command also accepts older logs.

The first switch produced a 107.31 ms quiet interval including about
31 ms without active voices and 75 ms with zero volume registers.
The second produced 141.31 ms. A separate probe confirmed decoded
sample data and active envelopes before the new volumes rose. The
fixed-camera control peaked at 1.04 ms of quiet. Check sustained loss
separately. Changing master gain cannot recover a muted voice.

### PAL rolling-start regression

Run `python scripts/check_engine_pitch.py path/to/runtime/src/iop/spu2.cpp --cxx clang++` after applying the backend patches. This checks the actual mixer gate with synthetic voices. No disc is needed.

Use the Oschersleben tutorial with the option enabled. In a private test harness, mute the first twelve voices on core 0 from seconds 5 to 21, without stopping playback or pitch updates. Compare the same input with the option disabled. During the measured 25 seconds at 4× the earlier mix dropped out at 12.743 s while the auxiliary pitch was still moving. The revised mix contributed through 21.002 s. Repeat without injection to check the normal mix. This exercises the recovery path. The original cause of a sustained mute in normal play remains unconfirmed.

### First finish on PAL

The Windows and Unix preparation scripts now seed the indirect finish handler
on known PAL and US executable layouts. Other layouts keep runtime discovery.
The check is local to this optimization. It does not restrict accepted discs.

Compare the same Oschersleben rolling start through the pit cutscene with an
empty live EE cache and the same prepared VU programs. Check that the runner
does not stop to translate 0x00240228. On the PAL 1.01 test at 2× on Windows,
the affected interval fell from 35.72 seconds to 19.8 ms. The second run
played 123.6 seconds of game sound without an underrun. The engine channels
went quiet during the scene change. The optional mix changed sound only
between 109.556 and 109.902 seconds. A gap in all device audio and an individual
engine channel losing volume are separate failure modes.

## Recovering after a long RPM plateau

The optional engine mix can now follow a steady main pitch for up to one second after ten seconds of confirmed mute. The same main sample must survive and an auxiliary pair must keep changing pitch. When the contribution fades out, the mixer can listen silently for up to three seconds after the last confirmed update. Recovery requires two fresh pitch updates from a surviving main group within 220 ms plus recent auxiliary motion. Losing the source, routing or matching pair cancels that recovery.

Run scripts/check_engine_pitch.py on runtime/src/iop/spu2.cpp after applying the full patch series. Fourteen cases cover held RPM, return to motion, stopped voices, changed samples, key-on, routing and timeout. For a gameplay fault test use the PAL Oschersleben tutorial with the option enabled. In a private test harness mute the core 0 volumes on voices 0 through 11 from 5 to 30 seconds. Keep the envelopes, pitch changes and sample playback intact. Sample the live contribution every 20 ms. In v1.0.25 it fell silent at 21.02 seconds and stayed silent until the fault ended. With the new logic it remained active from 5.16 seconds through 30 seconds. The initial short bridge is tracked separately. The test only measures the optional mix. It does not prove that the game always writes the expected volume registers.

## Audio device pacing during slow play

One 4× PAL Hockenheim run produced adjacent frames of 153 and 273 ms while the game was already behind real time. Both engine groups still had signal. The device queue emptied for about 160 ms. The automatic reserve now also covers a stall longer than three expected PAL fields at the measured lower production rate. An explicit PS2_AUDIO_STRETCH_MAX still takes precedence.

Compile scripts/Test-AudioPace.cpp with host/stretch.cpp, the host include directory and C++17. The test only feeds silence into the queue. It replays 72 schedules at several rates, sample block sizes and callback phases. It checks ordinary steady playback and the manual cap separately. In the actual last-lap 4× repeat with the change, no dropout occurred, but the original frame stall did not recur. The timing replay isolates the effect of this change.
