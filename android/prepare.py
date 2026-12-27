"""Prepare a fresh, pinned backend. Only --iso builds translate local code."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def replace(path, before, after):
    source = path.read_text()
    if source.count(before) != 1:
        raise ValueError(f"Unexpected {path}: {before}")
    path.write_text(source.replace(before, after))


def prepare(work, cache, archive):
    profile = (ROOT / "scripts/WindowsPreviewSources.psd1").read_text()
    cache.mkdir(parents=True, exist_ok=True)

    def fetch(entry, name):
        text = profile.split(entry + " = @{", 1)[1].split("}", 1)[0]
        pin = dict(re.findall(r"(\w+)\s*=\s*'([^']+)'", text))
        source = cache / name
        if not source.exists():
            subprocess.run(["curl", "-fsSL", "--retry", "3", pin["Url"], "-o", source], check=True)
        if hashlib.sha256(source.read_bytes()).hexdigest() != pin["SHA256"].lower():
            raise ValueError(f"Unexpected checksum: {source}")
        return pin, source

    pin, source = fetch("Chd", "libchdr.tar.gz")
    with tarfile.open(source) as t:
        t.extractall(work, filter="data")
    (work / pin["Directory"]).rename(work / "libchdr")
    pin, source = fetch("Backend", "backend.zip")
    with zipfile.ZipFile(source) as z:
        z.extractall(work)
    engine = work / pin["Directory"]
    patches = ["pad-pressure", "v0.0.5-gs-upload-cache-overlap"]
    if archive == "RDH":
        patches += ["v0.0.5-toca-reflections", "v0.0.5-spu2-envx-preview",
                    "v0.0.5-spu2-checkpoint-blocks", "v0.0.5-toca-intro-ee-entry"]
    for path in [engine / "CMakeLists.txt", *engine.glob("runtime/**/*")]:
        if path.suffix in (".cpp", ".hpp", ".inc", ".txt") and path.is_file():
            path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n"))
    for name in patches:
        patch = ROOT / "patches" / f"ps2-native-recomp-{name}.patch"
        subprocess.run(["git", "apply", "--no-index", patch], cwd=engine, check=True,
                       env={**os.environ, "GIT_CEILING_DIRECTORIES": str(work)})

    # NDK r27c's libc++ lacks atomic_ref. Preserve both relaxed loads.
    src = engine / "runtime/src"
    # The Linux pad check links the software renderer without WebGPU.
    for token in ('#include "gs/gpu/hwdraw.hpp"', '    gs::gpu::hw::read_switches();'):
        replace(src / "system.cpp", token, f"#ifdef PS2_GPU\n{token}\n#endif")
    for field in ("g_cpu.pc", "g_cpu.r[31].w[0]"):
        replace(src / "kernel.cpp", f"std::atomic_ref<std::uint32_t>({field}).load(std::memory_order_relaxed)",
                f"__atomic_load_n(&{field}, __ATOMIC_RELAXED)")
    # Android has no host compiler. Allow an offline build to visit new EE entries.
    replace(src / "dispatch.cpp", "        record_miss(pc);\n        char reason[64];", """\
        if (pc >= 0x10000u && pc < 0x02000000u && !(pc & 3u)) {
            ++ps2_ee_interpreted;
            [[clang::musttail]] return interpret(c, 0u, depth);
        }
        record_miss(pc);
        char reason[64];""")
    # Asked before the app is paused or closed (save_first.hpp).
    sio2 = src / "iop/sio2.cpp"
    sio2.write_text(sio2.read_text() + "\nnamespace ps2 { bool memory_card_unsaved() { return iop::sio2::g_card.present && iop::sio2::g_card.dirty; } }\n")
    # Counted for the test report (report.hpp).
    dispatch = src / "dispatch.cpp"
    dispatch.write_text('#include <cstdint>\nextern "C" { std::uint64_t ps2_ee_interpreted = 0; }\n' + dispatch.read_text())
    for kind, op in (("New", "flush"), ("Dynamic", "sync")):
        line = f'if (kind == ps2::vu::kQ{kind}) qread = "fl.{op}_q(r); ";'
        replace(engine / "recomp/vurecomp_gen.cpp", line, line.replace("qread =", "qread +="))
    # Keep build-machine paths out of both packages.
    cmake = engine / "CMakeLists.txt"
    replace(cmake, 'set_property(SOURCE runtime/src/live_build.cpp APPEND PROPERTY COMPILE_DEFINITIONS "PS2_LIVE_DEFAULT_CXX=\\"${CMAKE_CXX_COMPILER}\\"")',
            'set_property(SOURCE runtime/src/live_build.cpp APPEND PROPERTY COMPILE_DEFINITIONS "PS2_LIVE_DEFAULT_CXX=\\"\\"")')
    gpu = src / "gs/gpu"
    replace(gpu / "gpu.hpp", "Win32, Metal }", "Win32, Metal, Android }")
    replace(gpu / "gpu.hpp", "bool attach_surface(", "void drop_android_surface();\nbool attach_surface(")
    # A driver that gives up would otherwise leave no word in the test report.
    line = "    dd.uncapturedErrorCallbackInfo.callback = on_error;\n"
    replace(gpu / "gpu.cpp", line, line + """\
    dd.deviceLostCallbackInfo.mode = WGPUCallbackMode_AllowSpontaneous;
    dd.deviceLostCallbackInfo.callback = [](WGPUDevice const *, WGPUDeviceLostReason why, WGPUStringView text, void *, void *) {
        std::fprintf(stderr, "[gpu] error: device lost, reason %d: %.*s\\n", int(why), int(text.length == WGPU_STRLEN ? 0 : text.length), text.data);
    };
""")
    replace(gpu / "gpu.cpp", "bool attach_surface(const SurfaceTarget &target) {", """\
void drop_android_surface() {
    if (!g_surface) return;
    post::drain();
    wgpuSurfaceUnconfigure(g_surface);
    wgpuSurfaceRelease(g_surface);
    g_surface = nullptr;
    if (g_blit_group) wgpuBindGroupRelease(g_blit_group);
    if (g_blit_params) wgpuBufferRelease(g_blit_params);
    if (g_blit) wgpuRenderPipelineRelease(g_blit);
    if (g_blit_layout) wgpuBindGroupLayoutRelease(g_blit_layout);
    g_blit_group = nullptr;
    g_blit_params = nullptr;
    g_blit = nullptr;
    g_blit_layout = nullptr;
}

bool attach_surface(const SurfaceTarget &target) {""")
    replace(gpu / "gpu.cpp", "    sd.nextInChain = &canvas.chain;", """\
    sd.nextInChain = &canvas.chain;
#elif defined(__ANDROID__)
    if (target.kind != SurfaceTarget::Android || !target.surface) return false;
    WGPUSurfaceSourceAndroidNativeWindow window = WGPU_SURFACE_SOURCE_ANDROID_NATIVE_WINDOW_INIT;
    window.window = target.surface;
    sd.nextInChain = &window.chain;""")
    engine.rename(work / "engine")


def extract(work, iso, archive, boot, expected):
    engine = work / "engine"
    sys.path.insert(0, str(engine / "scripts"))
    from disc import Image
    subprocess.run([sys.executable, "-B", ROOT / "scripts/Inspect-GameDisc.py",
                    engine, ROOT / "recomplauncher.json", archive, iso], check=True)
    image = Image(iso)
    with image.file:
        entry = image.find(boot)
        if not entry or entry[3] > 64 * 1024 * 1024:
            raise ValueError(f"Expected {boot} in the DVD root")
        elf = work / "boot.elf"
        image.copy(entry, str(elf))
    if hashlib.sha256(elf.read_bytes()).hexdigest() != expected:
        raise ValueError("Unsupported Android executable revision")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("cache", type=Path)
    parser.add_argument("archive", choices=["RD2", "RDH"])
    parser.add_argument("--iso", type=Path)
    parser.add_argument("--boot")
    parser.add_argument("--sha")
    args = parser.parse_args()
    prepare(args.work, args.cache, args.archive)
    if args.iso:
        extract(args.work, args.iso, args.archive, args.boot, args.sha)
