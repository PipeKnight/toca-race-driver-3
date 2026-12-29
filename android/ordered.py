"""Connect the pinned WRC Android worker and ordered strip decoder to ps2nr."""
import hashlib
import importlib.util
from pathlib import Path
import shutil
import sys


def once(text, key, value, count=1):
    if text.count(key) != count:
        raise ValueError(f"Unexpected ps2nr source: {key}")
    return text.replace(key, value)


def renderer(shared):
    path = shared / "interactive/prepare.py"
    sys.path.insert(0, str(shared))
    spec = importlib.util.spec_from_file_location("wrc_ordered", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def prepare_gs(gs, shared):
    # Each index is the first of three consecutive vertices. Keep the two
    # trailing vertices when crossing the 64-bit draw mask's boundary.
    adapter = """
namespace gpu {
void ordered_draw(const State &state, const Vertex *mesh, const std::uint8_t *indices, unsigned count) {
    while (count) {
        const unsigned base = *indices;
        std::uint64_t mask = 0;
        unsigned last = 0;
        do {
            last = *indices++ - base;
            mask |= std::uint64_t{1} << last;
        } while (--count && *indices - base < 64);
        draw_strip(state, mesh + base, static_cast<int>(last + 3), mask);
    }
}
}
"""
    anchor = "namespace ps2::gs {\n\nnamespace trace {"
    gs = once(gs, anchor, "namespace ps2::gs {\n" + adapter + "\nnamespace trace {")
    signature = ("void write_packed_run(const std::uint8_t *data, std::uint32_t count, "
                 "std::uint64_t regs, std::uint32_t nreg, std::uint32_t reg) {")
    gs = once(gs, signature, signature + shared.pilot_ordered.PACKED)
    gs = shared.frame_drop(shared.pilot_ordered.INCLUDE + gs)
    # The general PACKED path in ps2nr also bypasses individual kicks.
    gate = "if (draw_mask) gpu::draw_strip(s, strip,"
    return once(gs, gate, "if (draw_mask && !frame_drop::skip(s.ctx[((s.prmodecont & 1u ? s.prim : s.prmode)"
                " >> 9) & 1u].frame)) gpu::draw_strip(s, strip,", 2)


def prepare(work, shared, archive, translations):
    source = renderer(shared)
    runtime = work / "engine/runtime"
    gs = runtime / "src/gs/gs.cpp"
    code = prepare_gs(gs.read_text(), source)
    dest = work / "ordered"
    dest.mkdir()
    if translations:
        expected = source.TRANSLATIONS[archive]
        if not expected:
            raise ValueError("Missing pinned translation list")
        for name, digest in expected.items():
            path = dest / name
            shutil.copyfile(translations / name, path)
            with path.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                    raise ValueError(f"Unverified {archive} translation: {name}")
    # Stage only the new headers in the private SDK. Build the runtime as
    # one unit so every caller sees identical Entry and FlagPipe layouts.
    for name in ("ordered_strip.hpp", "ordered_upload.hpp", "strip_span.hpp", "interactive/frame_drop.hpp"):
        shutil.copyfile(shared / name, gs.parent / Path(name).name)
    gs.write_text(code)


if __name__ == "__main__":
    _, folder, android, game, local = sys.argv
    prepare(Path(folder), Path(android), game, Path(local) if local else None)
