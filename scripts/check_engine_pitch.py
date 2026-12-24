"""Run against the patched runtime's spu2.cpp with a host C++ compiler."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

PRELUDE = r"""
#include <algorithm>
#include <cstdint>
#include <cstdio>
constexpr unsigned kOff = 0;
struct Voice {
    unsigned phase = 1, pitch = 0, ssa = 0, key_on = 0, voll = 0, volr = 0;
};
struct Core { Voice voices[24]; };
struct Routing { unsigned dry[2] = {0xfff, 0xfff}; };
"""

CASES = r"""
int main() {
    enum Case { resumed, held, static_pair, changed_source, rekey, unrouted, ended };
    for (int kind = resumed; kind <= ended; ++kind) {
        Core core{};
        Routing route{};
        RollingEngine mix{};
        auto& v = core.voices;
        for (int i = 0; i < 12; ++i) {
            v[i].ssa = 100 + i;
            v[i].pitch = 2000 + (i / 4) * 50;
        }
        v[0].voll = 500;
        mix.step(core, route, 0);
        v[0].voll = 0;
        // At 1500 batches/s the next main update arrives after 260 ms.
        for (int n = 1; n <= 25000; ++n) {
            if (n == 30 || n == 60 || (kind == resumed && n >= 450 && n % 30 == 0))
                for (int i = 0; i < 4; ++i) ++v[i].pitch;
            if (n % 30 == 0 && kind != static_pair) {
                ++v[8].pitch;
                ++v[9].pitch;
                if (kind == changed_source) ++v[8].ssa;
                if (kind == rekey) v[8].key_on = 1;
            }
            if (n == 350 && kind == unrouted) route.dry[1] = 0;
            if (n == 350 && kind == ended) v[0].phase = kOff;
            mix.step(core, route, 0);
            if (n != 420 && n < 740) continue;
            bool audible = kind == resumed || (n == 420 && kind == held);
            if (mix.level[0] != (audible ? 12u : 0u)) {
                std::fprintf(stderr, "case %d, batch %d, level %u\n", kind, n, mix.level[0]);
                return 1;
            }
        }
    }
    // Hold a stable RPM on a long mute. Check the fade, then require
    // fresh evidence from the original loop before recovery.
    for (int kind = 0; kind < 7; ++kind) {
        Core core{};
        Routing route{};
        RollingEngine mix{};
        auto& v = core.voices;
        for (int i = 0; i < 12; ++i) {
            v[i].ssa = 100 + i;
            v[i].pitch = 2000 + (i / 4) * 50;
        }
        v[0].voll = 500;
        mix.step(core, route, 0);
        v[0].voll = 0;
        for (int n = 1; n <= 22000; ++n) {
            if (n % 30 == 0) {
                if (n <= 15300 || (kind != 1 && n >= (kind == 6 ? 20400 : 17100)))
                    for (int j = 0; j < 4; ++j) ++v[j].pitch;
                if (n <= 15300 || kind != 2) {
                    ++v[8].pitch;
                    ++v[9].pitch;
                }
            }
            if (n == 16900) {
                if (kind == 3) ++v[0].ssa;
                if (kind == 4) v[0].key_on = 1;
                if (kind == 5) route.dry[1] = 0;
            }
            if (n == 16901) { v[0].key_on = 0; route.dry[1] = 0xfff; }
            mix.step(core, route, 0);
            if (n == 16500 && kind != 2 && mix.level[0] != 12) return 2;
            if (n == 17000 && mix.level[0]) return 3;
            if (n == 17110 && mix.level[0]) return 4;
            if (n >= 17160 && mix.level[0] != (kind == 0 ? 12u : 0u)) {
                std::fprintf(stderr, "recovery test %d batch %d level %u\n",kind,n,mix.level[0]);
                return 5;
            }
        }
    }
}
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spu2", type=Path)
    parser.add_argument("--cxx", default=os.environ.get("CXX", "c++"))
    args = parser.parse_args()
    source = args.spu2.read_text(encoding="utf-8")
    start = source.index("struct RollingEngine {")
    end = source.index("RollingEngine g_rolling;", start)
    with tempfile.TemporaryDirectory() as work:
        path = Path(work)
        test = path / "pitch.cpp"
        test.write_text(PRELUDE + source[start:end] + CASES, encoding="utf-8")
        exe = path / ("pitch.exe" if os.name == "nt" else "pitch")
        subprocess.run([args.cxx, "-std=c++17", str(test), "-o", str(exe)], check=True)
        result = subprocess.run([str(exe)])
        if result.returncode:
            raise SystemExit(result.returncode)
    print("Fourteen engine pitch checks passed.")


if __name__ == "__main__":
    main()
