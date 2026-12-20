# Checking the 6× scene renderer

On Windows with a discrete NVIDIA GPU and Direct3D 12 or Vulkan, the 6× renderer
prepares a shorter shader for batches containing only eligible triangles.
The shader still uses the game's mip tables. Mixed primitives, feedback reads,
textured axis-aligned HUD rectangles at constant depth and strip lists use the
general path. Strip format is checked again after the tile worker finishes.
Other scales, custom shaders and hardware rasterization keep the usual path.

For an A/B check, use the same checkpoint and input twice. Set
`PS2_GS_NATIVE_TRIANGLES=0` for the control, then remove the variable for the
second run. Check the log for `6x scene triangle` and confirm the render size.
Compare raw frame hashes first, then time separate runs without frame capture.
Run `python scripts/test_scene_triangles.py` with a C++17 compiler to test the
batch and dispatch rules.

## Local validation

On an RTX 4070, all 16 raw frame pairs matched across Direct3D 12 with two
filter taps and Vulkan with four taps. Both backends also matched the full
video memory of the control at two and four taps. Across those four cases,
the median time saved replaying a fixed GPU command stream was 2.64–3.67%.
Each case used 12 paired measurements with alternating order.

In a short Direct3D 12 run without capture, the 99th percentile frame interval
changed from 31.94 to 25.24 ms over 140 measured intervals per run. Both runs
reported zero audio underruns. This sample cannot establish sustained speed for
a whole race or predict performance on another GPU.
