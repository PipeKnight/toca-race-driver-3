"""Check VU0 arithmetic and the emitted OPMSUB expression on a patched backend.

Run python scripts/check_vu0_add.py BACKEND [--compiler clang++].
No disc, runner or graphics device required.
"""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile


EMIT = r"""
}
int main() {
    auto word=(14u<<21)|(2u<<16)|(1u<<11)|(3u<<6)|0x28u;
    if (upper(word,true,true,kFlagsExactEnd).post.find("fl.record<14u>")==std::string::npos) return 3;
    if (upper(word,true,true).post.find("fl.set_mac(")==std::string::npos) return 4;
    for (unsigned lanes=1; lanes<16; ++lanes) {
        for (unsigned op : {0x00u,0x04u,0x08u,0x0cu,0x20u,0x21u,0x22u,0x23u,
                            0x24u,0x25u,0x26u,0x27u,0x28u,0x29u,0x2cu,0x2du,0x2eu}) {
            unsigned word=(lanes<<21)|(2u<<16)|(1u<<11)|(3u<<6)|op;
            auto text=upper(word,true,true).pre;
            if ((text.find("vadd_exact(")!=std::string::npos) !=
                (op==0x2e || std::popcount(lanes)>=3)) return 1;
            if (upper(word,true,false).pre.find("vadd_exact(")!=std::string::npos) return 2;
            if (lanes==14 && op==0x2e) std::puts(text.c_str());
        }
    }
}
"""

TEST = r"""
// Compare the vector implementation to the scalar VU0 rules, without game data.
#include "ps2/vu_ops.hpp"
#include <cfenv>
#include <cstdio>
#include <cstdlib>
#include <random>
using namespace ps2;
using namespace ps2::vuops;

static void check(v4u a, v4u b, v4u c) {
    const auto sign = vsplat(0x80000000u);
    auto add = vadd_exact(a,b), sub = vadd_exact(a,b^sign);
    auto p = vmul_exact(b,c);
    auto madd = vadd_exact(a,p), msub = vadd_exact(a,p^sign);
    Vu0Regs r{};
    vstore(r.acc,a);
    vstore(r.vf[1],b);
    vstore(r.vf[2],c);
    // OPMSUB
    for (unsigned j=0; j<4; ++j) {
        auto m = fp::mul(b[j], c[j]);
        if (j<3 && uv[j]!=fp::sub(a[j],fp::mul(b[(j+1)%3],c[(j+2)%3]))) {
            std::fprintf(stderr,"Wrong OPMSUB lane %u\n",j);
            std::exit(1);
        }
        if (add[j]!=fp::add(a[j],b[j]) || sub[j]!=fp::sub(a[j],b[j]) ||
            madd[j]!=fp::add(a[j],m) || msub[j]!=fp::sub(a[j],m)) {
            std::fprintf(stderr,"VU0 mismatch %08x %08x %08x\n",a[j],b[j],c[j]);
            std::exit(1);
        }
    }
}

int main() {
    std::mt19937 rng(39001);
    for (int mode : {FE_TONEAREST,FE_TOWARDZERO,FE_DOWNWARD,FE_UPWARD}) {
        if (std::fesetround(mode)) return 2;
        // All exponent pairs, both signs and cancellation at the low bit.
        for (unsigned i=0; i<256; ++i) for (unsigned j=0; j<256; ++j) {
            unsigned x=i<<23, y=j<<23, n=0x80000000u;
            check(v4u{x,x|n,x|0x7fffff,x|0x807fffff},
                  v4u{y,y|n,y|0x7fffff,y|0x807fffff},
                  v4u{0x3f800000,0xbf800000,0x7fffffff,0xffffffff});
            check(v4u{x,x|1,x|0x7ffffe,x|n|1},
                  v4u{y|1,y,y|0x7fffff,y|n},
                  v4u{y|n,x,y,x|n});
        }
        // A 24-bit gap contributes one guard bit. At 25 bits even
        // the largest fraction contributes nothing. Include exponent 255
        // and a gap large enough for the biased exponent to wrap.
        for (unsigned gap : {23u, 24u, 25u, 150u, 151u, 152u, 254u, 255u}) {
            unsigned lo = ((255u - gap) << 23) | 0x7fffffu;
            v4u big{0x7f800000u, 0x7fffffffu, 0xff800000u, 0xffffffffu};
            v4u small{lo, lo | 0x80000000u, lo, lo | 0x80000000u};
            check(big, small, vsplat(0x3f800000u));
            check(small, big, vsplat(0x3f800000u));
        }
        for (unsigned i=0; i<250000; ++i) {
            v4u a{}, b{}, c{};
            for (unsigned j=0; j<4; ++j) {
                a[j]=rng(); b[j]=rng(); c[j]=rng();
            }
            check(a,b,c);
        }
    }
    std::puts("PASS: four rounding modes, all exponent pairs, edge and random vectors");
}
"""


STATUS = r"""
#include "ps2/vu_ops.hpp"
#include <cstdio>
#include <cstdlib>
#include <random>
using namespace ps2;
using namespace ps2::vuops;

template<unsigned D> static void compare(std::mt19937 &rng) {
    constexpr unsigned edge[]={0u, 0x80000000u, 1u, 0x807fffffu, 0x00800000u,
        0x7fffffffu, 0xffffffffu, 0x7f800000u, 0x80000001u, 0x3f800000u};
    for (unsigned i=0;i<4096;++i) {
        Vu0Regs eager{};
        eager.status = i;
        eager.mac = rng() & 65535;
        FlagPipeExact pipe;
        pipe.start(eager);
        for (unsigned step=0;step<24;++step) {
            Vu0Regs delayed{};
            delayed.mac = eager.mac;
            delayed.status = i;
            if (!step) {
                pipe.finish(delayed);
                if (delayed.mac!=eager.mac || delayed.status!=eager.status) std::abort();
            }
            v4u value{};
            for(unsigned k=0;k<4;++k)
                value[k]=step%2 ? rng() : edge[rng()%10];
            // Alternating destinations include discarded overflow lanes.
            if (step%3) {
                pipe.record<D>(value);
                flags(eager,value,D);
            } else {
                pipe.record<15u-D>(value);
                flags(eager,value,15u-D);
            }
            // A stop or budget exit can occur after any instruction.
            delayed.mac=0;
            pipe.finish(delayed);
            if (delayed.mac!=eager.mac || delayed.status!=eager.status) {
                std::fprintf(stderr,"mask %u initial %x step %u: MAC %x/%x status %x/%x\n",
                    D,i,step,delayed.mac,eager.mac,delayed.status,eager.status);
                std::abort();
            }
        }
    }
    if constexpr (D<15) compare<D+1>(rng);
}
int main() {
    std::mt19937 rng(42);
    compare<0>(rng);
    std::puts("PASS: all destinations, all 4096 status inputs, 1572864 exit points");
}
"""


def verify(tree, compiler):
    flags = ["-static"] if os.name == "nt" else []
    with tempfile.TemporaryDirectory() as private:
        cpp = Path(private) / "check.cpp"
        exe = cpp.with_suffix(".exe" if os.name == "nt" else "")

        def build(text):
            cpp.write_text(text, encoding="utf-8")
            subprocess.run([compiler, "-std=c++20", "-O3", "-ffp-contract=off", *flags,
                            "-I", tree / "runtime/include", "-I", tree / "recomp",
                            cpp, "-o", exe], check=True)

        source = (tree / "recomp/vurecomp_gen.cpp").read_text(encoding="utf-8")
        build(source[:source.index("std::string lanes_copy(")] + EMIT)
        code = subprocess.check_output([exe], text=True)
        if "vadd_exact(" not in code:
            raise RuntimeError("Missing OPMSUB emission")
        build(STATUS)
        subprocess.run([exe], check=True)
        build(TEST.replace("// OPMSUB", code))
        subprocess.run([exe], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tree", type=Path)
    parser.add_argument("--compiler", default=os.environ.get("CXX", "clang++"))
    args = parser.parse_args()
    verify(args.tree, args.compiler)
