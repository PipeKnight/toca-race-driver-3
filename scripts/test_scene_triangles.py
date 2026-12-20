"""Check the batch selection compiled from the distributed 6x renderer patch."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


class SceneTriangles(unittest.TestCase):
    def test_batch_and_worker_bounds(self):
        patches = Path(__file__).resolve().parents[1] / "patches"
        patch, = patches.glob("*-axis.patch")
        code = "\n".join(line[1:] for line in patch.read_text(encoding="utf-8").splitlines()
                         if line.startswith("+") and not line.startswith("+++"))
        self.assertIn('set(scene, "SCENE_TRIANGLES", 1.0);', code)
        self.assertIn("g_scene_triangles = make_pipeline(kRaster, true, false, true);", code)
        self.assertIn("std::swap(scene, g_scene_triangles);", code)
        self.assertIn("if (scene) wgpuComputePipelineRelease(scene);", code)
        self.assertEqual(code.count("c.scene != current_scene"), 2)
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
