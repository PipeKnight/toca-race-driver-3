"""Check the 6x shader and compile the batch guards from the pinned ps2nr SDK."""
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile
import unittest
import zipfile


def renderer():
    sdk = runpy.run_path(str(Path(__file__).with_name("ps2nr_sdk.py")))
    with tempfile.TemporaryDirectory() as folder:
        archive = sdk["obtain"](Path(folder) / "backend.zip")
        with zipfile.ZipFile(archive) as z:
            root = sdk["NAME"] + "/"
            if z.read(root + "PIPEKNIGHT").decode().splitlines() != [sdk["GAME"], sdk["REV"]]:
                raise ValueError("Wrong game or ps2nr revision")
            return tuple(z.read(root + "runtime/src/gs/gpu/" + name).decode("utf-8")
                         for name in ("gpu.cpp", "gs.wgsl"))


class SceneTriangles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.code, cls.shader = renderer()

    def test_pipelines(self):
        code = self.code
        self.assertIn('set(scene, "SCENE_TRIANGLES", 1.0);', code)
        self.assertIn("variant.scene = make_pipeline(kRaster, true, false, true);", code)
        self.assertIn('checked_scale_step("scene triangles"', code)
        self.assertIn("std::swap(variant.scene, set.scene);", code)
        self.assertIn("std::swap(a.scene, b.scene);", code)
        self.assertIn("std::swap(scene, g_scene_triangles);", code)
        self.assertIn("if (scene) wgpuComputePipelineRelease(scene);", code)
        self.assertEqual(code.count("c.scene != current_scene"), 2)
        self.assertEqual(code.count("current_scene = c.scene;"), 2)
        self.assertIn("check_scene(b, rec, flags, v);", code)
        self.assertIn("check_scene(b, dst, flags, v + i);", code)
        self.assertIn("b.prims.clear();\n    b.scene = true;", code)
        self.assertIn("override SCENE_TRIANGLES: bool = false;", self.shader)
        self.assertIn("select(data[p + 1u] & 0xFFu, 0u, SCENE_TRIANGLES)", self.shader)
        self.assertIn("let rect = !SCENE_TRIANGLES &&", self.shader)
        self.assertIn("upscaled_source = !SCENE_TRIANGLES &&", self.shader)
        self.assertIn("self_tex = (data[p + 1u] & 0x200u)", self.shader)

    def test_batch_and_worker_bounds(self):
        code = self.code
        first = code.index("    if (b.scene && g_scene_triangles)")
        guard = code[first:code.index("\n    }", first)+6]
        first = code.index("    const bool scene = g_scene_triangles")
        dispatch = code[first:code.index(";", first)+1]
        first = code.index("    if (c.scene && !c.strips)")
        select = code[first:code.index(";", first)+1]
        compiler = os.environ.get("CXX") or shutil.which("clang++") or shutil.which("g++")
        if not compiler:
            self.skipTest("C++ compiler unavailable")
        source = r"""
#include <cassert>
struct Vertex { unsigned x, y, z; };
struct Batch { bool scene = true; };
struct Cmd { bool scene, strips; };
constexpr unsigned kKindMask = 255, kUpscaledSource = 256;
bool g_scene_triangles = true, g_live = false, g_split = false;
namespace hw { bool enabled() { return false; } }
bool eligible(unsigned kind, unsigned flags, const Vertex *v, bool prior = true,
              bool initialStrip = false, bool finalStrip = false) {
    Batch b{prior};
    Cmd lists{false,initialStrip};
    const unsigned rec[] = {0, kind};
""" + guard + "\n" + dispatch + r"""
    const Cmd c{scene,finalStrip};
""" + select + r"""
    return false;
}
int main() {
    Vertex scene[] = {{0,0,1},{5,1,1},{2,4,1}};
    Vertex ui[] = {{0,0,1},{4,0,1},{0,4,1}};
    assert(eligible(0,2,scene));
    assert(!eligible(0,2,ui));
    ui[0].z++;
    assert(eligible(0,2,ui));
    assert(!eligible(0,2,scene,false));
    assert(!eligible(0,2,scene,true,true,false));
    assert(!eligible(0,2,scene,true,false,true));
    assert(!eligible(kUpscaledSource,2,scene));
    for (unsigned kind=1; kind<=3; ++kind) assert(!eligible(kind,2,scene));
    unsigned rejected = 0;
    for (unsigned shape=0; shape<27*27*27; ++shape) {
        Vertex tri[3]{};
        unsigned x=0, y=0, z=0, value=shape;
        for (auto &point : tri) {
            point = {value%3, value/3%3, value/9%3};
            value /= 27;
            x |= 1u << point.x;
            y |= 1u << point.y;
            z |= 1u << point.z;
        }
        const bool selected = eligible(0,2,tri);
        assert(selected == (x == 7 || y == 7 || (z & (z-1)) != 0));
        if (!selected) ++rejected;
    }
    assert(rejected == 1323);
    g_live=true;
    assert(!eligible(0,2,scene));
    g_live=false;
    g_split=true;
    assert(!eligible(0,2,scene));
    g_split=false;
    g_scene_triangles=false;
    assert(!eligible(0,2,scene));
}
"""
        with tempfile.TemporaryDirectory() as folder:
            exe = Path(folder) / ("triangles.exe" if os.name == "nt" else "triangles")
            src = Path(folder) / "triangles.cpp"
            src.write_text(source, encoding="utf-8")
            subprocess.run([compiler, "-std=c++17", str(src), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=10)


if __name__ == "__main__":
    unittest.main()
