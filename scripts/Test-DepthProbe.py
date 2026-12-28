"""Exercise the actual GS scheduling conditions in the prepared ps2nr SDK.

Run python scripts/Test-DepthProbe.py BACKEND [--compiler clang++].
No game, window or GPU is required.
"""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile


def fixture(backend):
    gs = (backend / "runtime/src/gs/gs.cpp").read_text(encoding="utf-8")
    gpu = (backend / "runtime/src/gs/gpu/gpu.cpp").read_text(encoding="utf-8")
    start = gs.index("const bool depth =", gs.index("void download_source("))
    classify = gs[start:gs.index("if (queue::active()", start)]
    start = gpu.index("pd.small_read =", gpu.index("bool download_async("))
    size = gpu[start:gpu.index(";", start) + 1]
    start = gpu.index("const bool sample =", gpu.index("bool finish_download("))
    schedule = gpu[start:gpu.index(";", start) + 1]
    return r"""
#include <cassert>
#include <cstdint>

enum Format { PSMZ32, PSMZ24, PSMZ16, PSMZ16S, PSMCT32 };
bool overlap(Format spsm, unsigned w, unsigned h, unsigned bytes,
             unsigned g_scale = 1, bool g_early_fifo = true) {
    @classify@
    struct Pending { bool small_read; } slots[4]{};
    auto &pd = slots[2];
    @size@
    const auto *target = &slots[2];
    @schedule@
    return sample;
}

int main() {
    // At 512 pixels per row a 4x4 Z24 read can cross X, Y, or both.
    for (unsigned y = 0; y < 32; ++y) {
        for (unsigned x = 0; x < 64; ++x) {
            unsigned bytes = 8192 * (1 + (x + 3) / 64 + 8 * ((y + 3) / 32));
            for (int kind = PSMZ32; kind <= PSMZ16S; ++kind) {
                auto depth = static_cast<Format>(kind);
                assert(overlap(depth, 4, 4, bytes));
                assert(!overlap(depth, 4, 4, bytes, 2));
                assert(!overlap(depth, 4, 4, bytes, 1, false));
            }
            // Preserve the original single-page policy for other reads.
            assert(overlap(PSMCT32, 4, 4, bytes) == (bytes == 8192));
            assert(overlap(PSMZ24, 5, 4, bytes) == (bytes == 8192));
            assert(overlap(PSMZ24, 4, 5, bytes) == (bytes == 8192));
        }
    }
}
""".replace("@classify@", classify).replace("@size@", size).replace("@schedule@", schedule)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("backend", type=Path)
    parser.add_argument("--compiler", default=os.environ.get("CXX", "c++"))
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "probe.cpp"
        src.write_text(fixture(args.backend), encoding="utf-8")
        exe = src.with_suffix(".exe" if os.name == "nt" else ".out")
        subprocess.run([args.compiler, "-std=c++20", "-O2", "-Wall", "-Wextra", "-Werror",
                        *(["-static"] if os.name == "nt" else []), str(src), "-o", str(exe)], check=True)
        subprocess.run([exe], check=True, timeout=15)
        print("PASS 2048 origins, four depth formats, color, size, scale and disable controls")


if __name__ == "__main__":
    main()
