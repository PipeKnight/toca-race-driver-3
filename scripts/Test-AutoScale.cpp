// Compile against host/auto_scale.hpp from the patched PS2 backend.
#include "auto_scale.hpp"
#include <cassert>

static int feed(AutoScale &s, int n, double ms, bool pal = false) {
    int switches = 0;
    while (n-- > 0) switches += s.observe(ms, pal);
    return switches;
}

int main() {
    AutoScale scale;
    assert(feed(scale, 200, 20) == 0);
    scale.enabled = true;
    assert(feed(scale, 200, 20, true) == 0);
    assert(feed(scale, 50, 20) == 0);
    assert(!scale.observe(101, false));
    assert(feed(scale, 50, 20) == 0);
    assert(feed(scale, 63, 16) == 0);
    assert(feed(scale, 99, 20) == 0);
    assert(scale.observe(20, false));
    assert(feed(scale, 300, 30) == 0);
    AutoScale pal;
    pal.enabled = true;
    assert(feed(pal, 80, 25, true) == 1);

    // Pictures during which programs are still being compiled, and ten more, do not count.
    AutoScale busy;
    std::uint64_t calls = 0;
    for (int i = 0; i < 200; ++i) assert(busy.compiling(calls += 3000));
    for (int i = 0; i < 10; ++i) assert(busy.compiling(calls += 100));
    for (int i = 0; i < 200; ++i) assert(!busy.compiling(calls += 100));
    // Without a compiler the slow way never ends: the rule gives up after 3,000 pictures in all.
    for (int i = 0; i < 2800; ++i) assert(busy.compiling(calls += 3000));
    for (int i = 0; i < 10; ++i) assert(busy.compiling(calls += 3000));
    for (int i = 0; i < 200; ++i) assert(!busy.compiling(calls += 3000));
}
