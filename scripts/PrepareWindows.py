"""Prepare the pinned Windows toolchain and native TOCA build."""

import hashlib
import ctypes
import json
import os
import shutil
import subprocess
import tarfile
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path


SUPPORT = Path(__file__).resolve().parent
MB = 2**20


class Reporter:
    """Tells the player what the setup does. A launcher gets the same text as progress lines."""

    def __init__(self, progress=False, start=0.05, span=0.0):
        self.progress, self.start, self.span = progress, start, span

    def say(self, text, part=0.0):
        print(f"progress {self.start + self.span * part:.2f} {text.strip()}" if self.progress else text, flush=True)


def move_folder(source, target):
    """A virus scanner can hold the files of a new folder for a moment. Windows does not move the folder then."""
    for left in range(19, -1, -1):
        try:
            source.rename(target)
            return
        except OSError:
            if not left or not source.exists():
                raise
            time.sleep(0.5)


def verify_archive(path, spec):
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != spec["SHA256"].lower():
        raise OSError(f"{spec['File']} does not match the pinned SHA-256.")


def megabytes(size, total):
    return f"{size / MB:.0f} of {total / MB:.0f} MB" if total >= 10 * MB else f"{size / MB:.1f} of {total / MB:.1f} MB"


def download(name, spec, part, report):
    """Continue the kept part of a download with Windows' curl and report the megabytes."""
    total = spec["Size"]
    # Windows curl uses Schannel and the OS certificate store, including trust in a fresh Sandbox.
    # It may read its arguments in the old code page, so it runs inside the folder and gets a plain file name.
    curl = Path(os.environ["SystemRoot"]) / "System32/curl.exe"
    command = [curl, "--disable", "--fail", "--location", "--silent", "--show-error",
               "--proto", "=https", "--proto-redir", "=https", "--connect-timeout", "30",
               "--speed-limit", "1024", "--speed-time", "45", "--continue-at", "-",
               "--output", part.name, spec["Url"]]
    # curl does not know the proxy from the settings of Windows. Every other try goes without it, in case it is a leftover.
    proxy = urllib.request.getproxies().get("https")
    tries = 5
    for number in range(1, tries + 1):
        if part.exists() and part.stat().st_size > total:
            part.unlink()
        have = part.stat().st_size if part.exists() else 0
        if have == total:
            return
        report.say(f"  downloading {name}, {megabytes(have, total)}")
        by_proxy = ["--proxy", proxy] if proxy and number % 2 else []
        process = subprocess.Popen(command[:1] + ["--disable", *by_proxy] + command[2:], cwd=part.parent,
                                   stdin=subprocess.DEVNULL, stderr=subprocess.PIPE)
        said = grown = time.monotonic()
        try:
            while True:
                try:
                    process.wait(0.5)
                except subprocess.TimeoutExpired:
                    pass
                size, now = part.stat().st_size if part.exists() else 0, time.monotonic()
                if size != have:
                    have, grown = size, now
                if process.returncode is not None:
                    break
                if now - said >= 5:
                    waiting = f", no data for {now - grown:.0f} seconds" if now - grown >= 10 else ""
                    report.say(f"  downloading {name}, {megabytes(have, total)}{waiting}", have / total / 2)
                    said = now
            error = process.stderr.read().decode(errors="replace").strip()
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
            process.stderr.close()
        if process.returncode == 0 and have == total:
            return
        report.say(f"  the download stopped at {megabytes(have, total)}: {error or 'the file has another size'}")
        if process.returncode == 33:  # This server cannot continue a download.
            part.unlink(missing_ok=True)
        if number < tries:
            report.say(f"  trying again in 5 seconds (try {number + 1} of {tries})")
            time.sleep(5)
    raise OSError(f"{spec['File']} could not be downloaded. Start the game again to continue the download. "
                  f"To get it by hand, open {spec['Url']} in a browser and save the file as {spec['File']} in {part.parent}")


def verified_tool_archive(setup, name, spec, report):
    """Return the checked archive and whether this setup downloaded it."""
    for folder in (setup / "downloads", setup / "tools" / "downloads"):
        source = folder / spec["File"]
        if source.is_file():
            verify_archive(source, spec)
            return source, False
    target = setup / "downloads" / spec["File"]
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    for last in (False, True):
        download(name, spec, part, report)
        try:
            verify_archive(part, spec)
            break
        except OSError:
            part.unlink()
            if last:
                raise
            report.say("  the downloaded file is damaged, downloading it once more")
    part.replace(target)
    return target, True


def unpack(name, archive, target, report):
    with zipfile.ZipFile(archive) as source:
        files, said = source.infolist(), time.monotonic()
        report.say(f"  unpacking {name}, 0 of {len(files)} files", 0.5)
        for number, file in enumerate(files, 1):
            source.extract(file, target)
            if time.monotonic() - said >= 5:
                report.say(f"  unpacking {name}, {number} of {len(files)} files", 0.5 + number / len(files) / 4)
                said = time.monotonic()


def tool_complete(directory, name, spec):
    required = [directory / spec["Probe"]]
    if name == "llvm-mingw":
        required.append(directory / "bin/libwinpthread-1.dll")
    return all(p.is_file() and p.stat().st_size for p in required)


def verified_tree(directory, spec, report=None, name=""):
    # Same canonical form as ToolIntegrity.cs. Pinned tool names are ASCII.
    if not directory.is_dir() or directory.is_symlink() or directory.is_junction():
        return False
    tree = hashlib.sha256()
    paths, said = sorted(directory.rglob("*"), key=lambda p: p.relative_to(directory).as_posix()), time.monotonic()
    for number, path in enumerate(paths):
        if report and (not number or time.monotonic() - said >= 5):
            report.say(f"  checking {name}, {number} of {len(paths)} files", 0.75 + number / len(paths) / 4)
            said = time.monotonic()
        if path.is_symlink() or path.is_junction():
            return False
        relative = path.relative_to(directory).as_posix()
        if path.is_dir() or relative == ".installed":
            continue
        tree.update(relative.encode() + b"\0")
        with path.open("rb") as stream:
            tree.update(hashlib.file_digest(stream, "sha256").digest())
    return tree.hexdigest() == spec["TreeSHA256"]


def install_tools(setup, repair=None, progress=False):
    tools = json.loads((SUPPORT / "WindowsTools.json").read_text(encoding="utf-8"))
    tools.pop("python")  # The entry point extracts the bundled Python before invoking this script.
    root = setup / "tools"
    pending = [name for name in tools if repair is None or name in repair]
    for name, spec in tools.items():
        target = root / name
        marker = target / ".installed"
        applets = spec.get("Applets", [])
        stamp = spec["SHA256"] + (" " + ",".join(applets) if applets else "")
        # The launcher checks complete trees before starting Python. The
        # marker is informational and must never override a repair request.
        if repair is not None and name not in repair:
            continue
        if repair is None and verified_tree(target, spec):
            continue
        step = pending.index(name)
        report = Reporter(progress, 0.05 + 0.1 * step / len(pending), 0.1 / len(pending))
        report.say(f"Preparing build tool {step + 1} of {len(pending)}: {name}")
        # A scanner may still hold a file when the folder is to be removed. That must not stop the setup.
        with tempfile.TemporaryDirectory(prefix=".tool-", dir=root, ignore_cleanup_errors=True) as temporary:
            stage = Path(temporary)
            archive, downloaded = verified_tool_archive(setup, name, spec, report)
            unpacked = stage / "unpacked"
            if applets:
                unpacked.mkdir()
                for file in ("busybox", *applets):
                    shutil.copyfile(archive, unpacked / f"{file}.exe")
            else:
                unpack(name, archive, unpacked, report)
                if spec.get("Top"):
                    unpacked /= spec["Top"]
                if name == "mingit":
                    shutil.copyfile(unpacked / "usr/bin/sh.exe", unpacked / spec["Probe"])
            if not tool_complete(unpacked, name, spec) or not verified_tree(unpacked, spec, report, name):
                raise OSError(f"{spec['File']} is missing a required tool or runtime.")
            (unpacked / marker.name).write_text(stamp, encoding="ascii")
            backup = root / (name + ".invalid-" + stage.name)
            if target.exists():
                move_folder(target, backup)
            try:
                move_folder(unpacked, target)
            except OSError:
                if backup.exists():
                    move_folder(backup, target)
                raise
            if downloaded:
                archive.unlink(missing_ok=True)


def prepare_backend(setup, backend, config, reference):
    if backend.is_dir():
        return
    source = config["backend_source"]
    chd = config["chd_source"]
    archive = SUPPORT / "sources" / source["File"]
    chd_archive = SUPPORT / "sources" / chd["File"]
    verify_archive(archive, source)
    verify_archive(chd_archive, chd)
    with tempfile.TemporaryDirectory(prefix=".sources-", dir=setup) as temporary:
        stage = Path(temporary)
        with zipfile.ZipFile(archive) as zip_source:
            zip_source.extractall(stage)
        backend_source = stage / source["Directory"]
        with tarfile.open(chd_archive) as tar_source:
            tar_source.extractall(backend_source, filter="data")
        for name in config["dependency_archives"]:
            seed = setup / "downloads" / name
            if seed.is_file():
                downloads = backend_source / "downloads"
                downloads.mkdir(exist_ok=True)
                shutil.copyfile(seed, downloads / name)

        patches = config["common_patches"] + (config["reference_patches"] if reference else []) + config["setup_patches"]
        env = {key: value for key, value in os.environ.items()
               if key.upper() not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_CEILING_DIRECTORIES")}
        env["GIT_CEILING_DIRECTORIES"] = str(stage)
        git = setup / "tools/mingit/cmd/git.exe"
        for patch in patches:
            subprocess.run([git, "apply", "--no-index", SUPPORT / "patches" / patch],
                           cwd=backend_source, env=env, check=True)
        move_folder(backend_source, backend)


def repair_cmake(tools):
    if not any(bracket in str(tools) for bracket in "[]"):
        return
    # CMake interprets brackets in its module path as glob metacharacters.
    path = tools / "cmake/share/cmake-4.4/Modules/CMakeCompilerIdDetection.cmake"
    content = path.read_text(encoding="utf-8")
    old = "${CMAKE_ROOT}/Modules/Compiler/*-"
    new = "${compiler_module_root}/Compiler/*-"
    if new in content:
        return
    declaration = "function(compiler_id_detection outvar lang)"
    if old not in content or declaration not in content:
        raise OSError("The pinned CMake compiler detection module is unexpected.")
    escape = r'    string(REGEX REPLACE "([][])" "[\\1]" compiler_module_root "${CMAKE_ROOT}/Modules")'
    staged = path.with_suffix(".toca")
    staged.write_text(content.replace(old, new).replace(declaration, f"{declaration}\n{escape}"), encoding="utf-8")
    staged.replace(path)


class MemoryStatus(ctypes.Structure):
    _fields_ = [("size", ctypes.c_uint32), ("load", ctypes.c_uint32), ("total", ctypes.c_uint64)] + [(f"other{i}", ctypes.c_uint64) for i in range(6)]


def compile_jobs():
    """One compiler for each thread of the processor, and never more than the memory can hold: 1 GB for each."""
    if os.getenv("PS2_LOW_SPEC_PROFILE"):
        return min(2, os.cpu_count() or 1)
    status = MemoryStatus(size=ctypes.sizeof(MemoryStatus))
    memory = status.total if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)) else 4 * 1 * 2**30
    return max(1, min(8, os.cpu_count() or 1, round(memory / (1 * 2**30))))


def build(setup, backend, disc, game, config, reader_only=False, progress=False):
    tools = setup / "tools"
    temp = setup / "temp"
    temp.mkdir(exist_ok=True)
    repair_cmake(tools)
    allowed = {"SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "PATHEXT", "USERNAME", "USERPROFILE",
               "APPDATA", "LOCALAPPDATA", "PROGRAMDATA", "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMW6432",
               "COMMONPROGRAMFILES", "COMMONPROGRAMFILES(X86)", "COMMONPROGRAMW6432", "ALLUSERSPROFILE",
               "PUBLIC", "HOMEDRIVE", "HOMEPATH", "OS", "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE",
               "PROCESSOR_IDENTIFIER", "PROCESSOR_LEVEL", "PROCESSOR_REVISION", "COMPUTERNAME", "DRIVERDATA"}
    env = {key: value for key, value in os.environ.items() if key.upper() in allowed}
    path = ("llvm-mingw/bin", "cmake/bin", "ninja", "python", "mingit/cmd", "mingit/usr/bin", "busybox")
    env.update(PATH=os.pathsep.join([*(str(tools / part) for part in path), str(Path(os.environ["SystemRoot"]) / "System32")]),
               TEMP=str(temp), TMP=str(temp), MSYSTEM="MINGW64",
               CC=(tools / "llvm-mingw/bin/clang.exe").as_posix(), CXX=(tools / "llvm-mingw/bin/clang++.exe").as_posix(),
               PS2_JOBS=str(compile_jobs()), PS2_PORT_DIRECT_ISO="1", PS2_KEEP_DOWNLOADS="1", PS2_PROGRESS="1" if progress else "",
               PS2_LIBCHDR_DIR=(backend / config["chd_source"]["Directory"]).as_posix(),
               PS2_PORT_DVD_READER_ONLY="1" if reader_only else "0")
    command = [tools / "mingit/usr/bin/bash.exe", "scripts/port.sh", game, disc.as_posix(), "--native-only", "--no-explore"]
    return subprocess.run(command, cwd=backend, env=env, check=False).returncode
