# Manual resolution changes and sound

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
