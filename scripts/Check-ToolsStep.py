"""Install the build tools in an empty folder, as the first setup on Windows does, and say how long each part takes.

About 270 MB from the tools' own sites. BusyBox is left out: its site refuses GitHub's machines."""
import builtins
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import PrepareWindows  # noqa: E402

TOOLS = ["llvm-mingw", "cmake", "ninja", "mingit"]


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    begin = last = time.monotonic()
    longest = 0.0

    def timed(text, **options):
        nonlocal last, longest
        now = time.monotonic()
        longest, last = max(longest, now - last), now
        builtins.print(f"{now - begin:7.1f} s  {text}", **options)

    PrepareWindows.print = timed
    # Letters of several languages, as in a user's name on a Windows of another language.
    with tempfile.TemporaryDirectory(prefix="tools step [2] José Ł Ж ", ignore_cleanup_errors=True) as folder:
        setup = Path(folder)
        (setup / "tools").mkdir()
        PrepareWindows.install_tools(setup, TOOLS)
        timed("all tools are installed and checked")
        missing = [name for name in TOOLS if not (setup / "tools" / name / ".installed").is_file()]
        left = [path.name for path in (setup / "tools").iterdir() if path.name not in TOOLS] + [path.name for path in (setup / "downloads").iterdir()]
    print(f"longest time without a word: {longest:.1f} s")
    if missing or left:
        sys.exit(f"missing: {missing}, left behind: {left}")
    if longest > 20:
        sys.exit("The step was silent for too long.")


if __name__ == "__main__":
    main()
