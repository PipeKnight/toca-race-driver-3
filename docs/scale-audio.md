# Manual resolution changes and sound

The Windows PAL report changed from 4× to 2×, then 1× and back to 2×. The runner logged several seconds of shader work and five audio starvation events. At fixed resolution there were also long sections below 50 Hz. Those sections need separate CPU and graphics timing.

The fixed-scale renderer now prepares 1×, 2× and 4× pipelines at startup and retains programs across manual switches. This trades startup time for shorter interruptions. A prepared native return takes precedence. The renderer still reserves the destination buffers before switching. Auto Scale, benchmarking, custom shaders and the hardware path skip the additional preparation. Low Spec skips the extra startup work. Use PS2_PREWARM_STANDARD=0 to skip the additional preparation on a fixed scale. A previously unseen 3× program may still compile on first use.

## Local regression, 20 December 2026

Use the same SLUS-21182 Clio race state before frame 7021, Direct3D 12, 1280×720 window, an isolated card and the same EE and VU caches. Run for 510 fields, pressing Cross from field 7029 for 340 fields. Start at 4×. In a private build, request 2×, 1× and 2× at calls 60, 160 and 260 of apply_pending_scale respectively. Do not ship the switch driver. Set PS2_FRAME_LOG, PS2_DUMP_AUDIO=chip.wav and PS2_AUDIO_HEARD=device.wav. Keep the runner's stderr as runner.log in each trial directory. Use a baseline with a cold 2× pipeline.

Run `python scripts/Check-ScaleAudio.py before after`. Both captures had 1,635,200 identical guest PCM bytes. After excluding 100 ms at each end, the baseline had 67 silent 50 ms blocks on the device and the candidate had zero. The logged dry count fell from one (3.43 s) to zero. The largest measured frame interval after the first 40 samples went from 3668.17 to 51.22 ms. The candidate prepared the additional 2× set in 2304 ms before play. These figures measure switching, not a sustained speed increase. Neither a whole race nor the player's PAL system was reproduced here.

The separate engine-only report had no dry events across 1,502 seconds. A seven-second native vs 4× check produced identical chip output and did not reproduce loss of the engine. A full mix cannot establish that an individual voice stayed active. Compare voice levels and stream lifecycle around a reported dropout with other effects still audible. Clio paint and glass show triangular highlights at 4×. Inspect the lighting program and reflection pass separately.
