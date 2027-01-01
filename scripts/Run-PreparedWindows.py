"""Prepare or start the native Windows runner for TOCA."""

import argparse
import json
import msvcrt
import os
import re
import statistics
import runpy
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import zipfile
from contextlib import closing
from pathlib import Path


SUPPORT = Path(__file__).resolve().parent
PREPARE_FIRST = 'Run --prepare with this disc before using --direct.'


def ensure_pthread_runtime(compiler, runner):
    """Retry transient Windows file locks, including a concurrent first launch."""
    for pause in (0.05, 0.1, 0.2, 0.4, 0.8):
        try:
            return stage_pthread_runtime(compiler, runner)
        except OSError as error:
            if not isinstance(error, PermissionError) and getattr(error, "winerror", None) not in (32, 33):
                raise
            time.sleep(pause)
    stage_pthread_runtime(compiler, runner)


def stage_pthread_runtime(compiler, runner):
    """Repair a cached MinGW runner using its own pinned toolchain."""
    source = compiler.with_name('libwinpthread-1.dll')
    target = runner.with_name(source.name)
    if target.is_file() and target.stat().st_size:
        return
    if not source.is_file() or not source.stat().st_size:
        raise OSError('Missing libwinpthread-1.dll in the LLVM-MinGW toolchain. '
                      'Restore the setup tools and run --prepare again.')
    # Keep partially written DLLs out of the loader search path.
    with tempfile.TemporaryDirectory(dir=runner.parent) as tmp:
        staged = Path(tmp) / source.name
        shutil.copyfile(source, staged)
        staged.replace(target)


def repair_shader_compiler(backend, runner):
    """Recreate the optional CMake post-build copies on cached Windows installs."""
    names = ('dxil.dll', 'dxcompiler.dll')
    source = backend / 'third_party' / 'dxc'
    try:
        missing = [n for n in names if not (runner.parent / n).is_file()
                   or not (runner.parent / n).stat().st_size]
        if not missing:
            return True
        if not all((source / n).is_file() and (source / n).stat().st_size for n in names):
            return False  # FXC is still supported when setup could not get DXC.
        # Never combine local overrides with a different compiler distribution.
        # A same-size replacement may keep the timestamp used by filecmp's cache.
        def matches(left, right):
            with left.open("rb") as a, right.open("rb") as b:
                while True:
                    chunk = a.read(65536)
                    if chunk != b.read(65536):
                        return False
                    if not chunk:
                        return True

        if any(not matches(source / n, runner.parent / n)
               for n in names if n not in missing):
            return False
        with tempfile.TemporaryDirectory(dir=runner.parent) as tmp:
            for name in missing:
                shutil.copyfile(source / name, Path(tmp) / name)
            for name in missing:
                (Path(tmp) / name).replace(runner.parent / name)
        return True
    except OSError:
        return False


def read_identity(disc, backend, config):
    sys.path.insert(0, str(backend / 'scripts'))
    from disc import Image

    inspect = runpy.run_path(str(SUPPORT / 'Inspect-GameDisc.py'))['inspect']
    manifest = json.loads((SUPPORT / 'recomplauncher.json').read_text(encoding='utf-8-sig'))
    serials = manifest['inputs'][0]['check']['ids']
    image = Image(str(disc))
    with closing(image.file):
        return inspect(image, serials, config['archive'])


def still_loads(disc, compiler, runner, cache, names):
    """Whether this runner takes the prepared libraries. A runner removes what a version with other generated code made, so it gets copies."""
    stamp = runner.stat()
    checked = f'{runner} {stamp.st_size} {stamp.st_mtime_ns}\n'
    note = cache / '.easy-setup-loads'
    try:
        if note.read_text(encoding='utf-8') == checked:
            return True
    except (OSError, UnicodeError):
        pass
    with tempfile.TemporaryDirectory(prefix='loads-', dir=cache) as directory:
        work = Path(directory)
        (work / 'vu').mkdir()
        for name in names:
            shutil.copyfile(cache / 'vu' / name, work / 'vu' / name)
        env = {key: value for key, value in os.environ.items() if not key.upper().startswith(('PS2_', 'SDL_')) or key.upper() == 'PS2_DVD_READER'}
        env.update(PS2_VU_LIVE=str(work / 'vu'), PS2_VU_CXX=str(compiler), PS2_EE_LIVE='0', PS2_TOCA_EFU_TIMING='1', PS2_GS='soft',
                   TEMP=directory, TMP=directory)
        command = [str(runner), '--disc', str(disc), '--game-dir', directory, '--no-record', '--memcard', str(work / 'scratch.ps2'), '--frames', '2']
        try:
            subprocess.run(command, cwd=work, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           check=True, timeout=120, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
        except (OSError, subprocess.SubprocessError):
            return True  # No answer. The game itself tells more than this check could.
        if not all((work / 'vu' / name).is_file() for name in names):
            return False
    note.write_text(checked, encoding='utf-8')
    return True


def warm_intro_vu(disc, compiler, runner, cache, report_progress):
    """Return False when the race could not be prepared. The game then compiles it during play."""
    vu = cache / 'vu'
    marker = vu / '.intro-vu1-v1'
    libraries = {path.name for path in vu.glob('????????-*.dll') if path.is_file() and path.stat().st_size > 0}
    try:
        if marker.is_file():
            try:
                previous = set(marker.read_text(encoding='ascii').split())
            except UnicodeError:
                previous = set()
            if previous and previous <= libraries and still_loads(disc, compiler, runner, cache, previous):
                return True
            marker.unlink(missing_ok=True)

        # One attempt that failed or was cut off must not hold up every start of the game. Only a new setup or another runner tries again.
        stamp = runner.stat()
        attempt = f'{runner} {stamp.st_size} {stamp.st_mtime_ns}'
        tried = cache / '.intro-tried'
        if not report_progress and tried.is_file() and tried.read_text(encoding='utf-8', errors='replace') == attempt:
            print('The opening was not prepared completely last time. The game compiles the rest while it runs. A new setup tries again.', flush=True)
            return False
        cache.mkdir(parents=True, exist_ok=True)
        tried.write_text(attempt, encoding='utf-8')

        if report_progress:
            print('progress 0.90 Preparing the introductory race', flush=True)
        cache.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='intro-', dir=cache) as stage:
            work = Path(stage)
            built = work / 'vu'
            # Keep diagnostics and player-specific rendering and input overrides out of this run.
            env = {key: value for key, value in os.environ.items()
                   if not key.upper().startswith(('PS2_', 'SDL_')) or key.upper() in ('PS2_DVD_READER', 'PS2_GPU_BACKEND')}
            env.update(PS2_VU_CXX=str(compiler), PS2_VU_LIVE=str(built),
                       PS2_VU_LIVE_DRAIN='1', PS2_TOCA_EFU_TIMING='1', PS2_PREWARM_STANDARD='0',
                       TEMP=str(work), TMP=str(work))
            # The stock NTSC intro starts on the last lap, with the player already on track.
            command = [str(runner), '--disc', str(disc), '--game-dir', stage,
                       '--no-record', '--frames', '4100',
                       '--press', '300:start:15', '--press', '600:start:15',
                       '--press', '900:start:15', '--press', '1200:start:15',
                       '--axis', '1440:lx:255:18', '--press', '1590:cross:20',
                       '--press', '1750:cross:12', '--axis', '1920:lx:0:12',
                       '--press', '2070:cross:12', '--press', '2320:cross:12',
                       '--press', '2560:cross:12', '--press', '2800:cross:12',
                       '--press', '3060:cross:12', '--press', '3240:cross:360',
                       '--axis', '3370:lx:104:25', '--axis', '3470:lx:151:25']
            log = cache / 'intro-vu1.log'
            with log.open('wb') as output:
                subprocess.run(command, cwd=work, env=env, stdin=subprocess.DEVNULL, stdout=output,
                               stderr=subprocess.STDOUT, timeout=600, check=True,  # a slow PC draws the race slowly
                               creationflags=subprocess.CREATE_NO_WINDOW)
            compiled = sorted(built.glob('????????-*.dll'))
            if not compiled or any(not item.stat().st_size for item in compiled) or 'stopped after 4100 frames' not in log.read_text(encoding='utf-8', errors='replace'):
                raise OSError('The warm-up did not reach the race and produce a VU1 cache.')

            vu.mkdir(exist_ok=True)
            for library in compiled:
                library.replace(vu / library.name)
            committed = work / marker.name
            committed.write_text(''.join(f'{library.name}\n' for library in compiled), encoding='ascii')
            committed.replace(marker)
            tried.unlink(missing_ok=True)
        return True
    except (OSError, UnicodeError, subprocess.SubprocessError) as error:
        print(f'Introductory race warm-up could not finish. Live compilation remains available. {error}',
              file=sys.stderr)
        return False


def report_video(log_path, requested):
    """Emit only known fields to launchers that collect console output."""
    # Do not forward arbitrary log lines, arguments, file paths or environment values.
    fields = {}
    if requested in ("1", "2", "3", "4", "6", "8", "auto", "low-spec", "low-spec-single"):
        fields["requested-scale"] = requested
    patterns = (
        ("window", rb"\[video\] requested [0-9]+x[0-9]+, SDL ([0-9]{1,5}x[0-9]{1,5}), .*"),
        ("viewport", rb"\[video\] surface [0-9]+x[0-9]+, viewport ([0-9.]{3,10}x[0-9.]{3,10}) at [0-9.,-]+, aspect (4:3|16:9|wide-camera)"),
        ("render", rb"\[video\] render ([1-468]x) ([0-9]{1,5}x[0-9]{1,5})"),
        ("api", rb"\[gpu\] graphics API: (Vulkan|Direct3D 12|D3D12|DX12|Metal|OpenGL)(?: .*)?"),
        ("auto-start", rb"\[video\] Auto scale starts at (2x)"),
        ("observed-switch", rb"\[gpu\] resolution scale switched to ([1-468]x)"),
        ("queue-error", rb"\[queue\] Startup (failed)\. Free some memory and restart the game\."),
        ("audio-dry", rb"\[audio\] the device got .*? the queue ran dry ([0-9]{1,9}) times? .*"),
    )
    try:
        # Keep post-run I/O bounded even for long sessions and verbose diagnostics.
        with log_path.open("rb") as stream:
            first = stream.read(65536)
            if len(first) == 65536:
                size = stream.seek(0, 2)
                stream.seek(max(65536, size - 65536))
                if size > 131072:
                    first = first.rpartition(b"\n")[0] + b"\n"
                    stream.seek(-1, 1)
                    if stream.read(1) != b"\n":
                        stream.readline(65536)
                first += stream.read(65536)
    except OSError:
        return
    # Restrict the summary to one observed resolution per scale.
    # Each entry describes sampled display updates, independent of animation FPS.
    cadence = {}
    for line in first.splitlines():
        if not line.startswith((b"[video]", b"[gpu]", b"[audio]", b"[queue]", b"[present]", b"[hitch]")) or len(line) > 512:
            continue
        # Report sampled stalls separately from cadence. A single multi-second
        # wait can disappear in a median. Never forward arbitrary status text.
        if line.startswith((b"[hitch]", b"[present] submit ")):
            # Optional PS2_HITCH_LOG peaks can come from different frames.
            # Do not attribute an entire wait to the GPU or add the peaks.
            for keys, pattern in (
                (("submit", "present"), rb"\[present\] submit ([0-9]{1,9}\.[0-9]) ms, present ([0-9]{1,9}\.[0-9]) ms"),
                (("poll",), rb"\[hitch\] SDL_PollEvent took ([0-9]{1,9}\.[0-9]) ms "
                            rb"\(it returned (?:nothing|an event), event type 0x[0-9a-f]{1,8}\)"),
                (("surface", "submit", "present"),
                 rb"\[hitch\] hand-over of a picture took [0-9]{1,9}\.[0-9] ms: flush [0-9]{1,9}\.[0-9], "
                 rb"waiting for the next screen picture ([0-9]{1,9}\.[0-9]), "
                 rb"submit ([0-9]{1,9}\.[0-9]), present ([0-9]{1,9}\.[0-9])"),
                (("frame",), rb"\[hitch\] frame [0-9]+ took ([0-9]{1,9}\.[0-9]) ms: waited for the window "
                             rb"thread [0-9]+\.[0-9] ms, for the sound [0-9]+\.[0-9] ms; the emulation thread "
                             rb"itself used [0-9]+\.[0-9] ms of CPU; sound queued [0-9]+ ms"),
            ):
                match = re.fullmatch(pattern, line)
                if match:
                    for part, raw in zip(keys, match.groups()):
                        key = f"sampled-{part}-ms"
                        if float(raw) >= 50 and float(raw) > float(fields.get(key, 0)):
                            fields[key] = raw.decode("ascii")
                    break
            continue
        if line.startswith(b"[present]"):
            stall = re.fullmatch(
                rb"\[present\] (?:getting the next screen picture: status [A-Za-z0-9_]+ after "
                rb"([0-9]{1,9}) ms \(problem [0-9]+\)|submitting and presenting a picture took "
                rb"([0-9]{1,9}) ms \(slow [0-9]+\))", line)
            if stall:
                key = "sampled-acquire-ms" if stall[1] else "sampled-submit-present-ms"
                delay = int(stall[1] or stall[2])
                if delay >= 100 and delay > int(fields.get(key, 0)):
                    fields[key] = str(delay)
            continue
        if line.startswith(b"[audio] the device got "):
            silence = re.search(rb"\(about ([0-9]{1,7}\.[0-9]{2}) s of silence in between\)", line)
            if silence and silence[1] != b"0.00":
                fields["audio-gap-total-s"] = silence[1].decode("ascii")
        if line.startswith(b"[audio] stretching:"):
            # A dry queue and a tempo correction are different symptoms.
            timing = re.fullmatch(
                rb"\[audio\] stretching: [0-9]{1,7}\.[0-9]{2} s of game sound played as "
                rb"[0-9]{1,7}\.[0-9]{2} s, ([0-9]{1,7}\.[0-9]{2}) s of that stretched "
                rb"\(slowest tempo x[0-9]{1,2}\.[0-9]{2}; ([0-9]{1,7}\.[0-9]{2}) s at the "
                rb"limit of x[0-9]{1,2}\.[0-9], where it runs dry like without stretching\)", line)
            if timing:
                for key, value in zip(("audio-stretched-s", "audio-limit-s"), timing.groups()):
                    if value != b"0.00":
                        fields[key] = value.decode("ascii")
            continue
        rate = re.fullmatch(
            rb"\[video\] cadence (50|60)Hz ([1-468]x) ([1-9][0-9]{0,4}x[1-9][0-9]{0,4}) ([0-9]{1,3}\.[0-9])", line)
        if rate:
            hz, scale, size, observed = (item.decode("ascii") for item in rate.groups())
            if scale not in cadence or cadence[scale][:2] != (hz, size):
                cadence[scale] = (hz, size, [])
            cadence[scale][2].append(float(observed))
            continue
        for key, pattern in patterns:
            match = re.fullmatch(pattern, line)
            if match:
                fields[key] = "/".join(item.decode("ascii") for item in match.groups())
                break
    for scale, (hz, size, samples) in sorted(cadence.items()):
        median = statistics.median(samples)
        fields[f"refresh-{scale}"] = f"{size}/{median:.1f}of{hz}Hz/n={len(samples)}"
        # Lowest sampled interval, not a frame-time percentile.
        if min(samples) < 0.85 * int(hz):
            fields[f"sampled-low-{scale}"] = f"{min(samples):.1f}"
    if fields:
        try:
            print("[report] " + " ".join(f"{key}={value}" for key, value in fields.items()), flush=True)
        except OSError:
            pass  # A closed launcher console must not change the runner status.


def runner_logs(data):
    """Snapshot native logs without guessing the session by timestamp."""
    try:
        return {p for p in (data / "logs").glob("ps2run_*.log")
                if not p.is_symlink() and p.is_file()}
    except OSError:
        return None


def report_new_session(data, before, env):
    after = runner_logs(data)
    if before is None or after is None:
        return
    created = after - before
    if len(created) == 1:
        requested = env.get("PS2_LOW_SPEC_PROFILE") or ("auto" if env.get("PS2_AUTO_SCALE") == "1" else env.get("PS2_SCALE"))
        report_video(created.pop(), requested)


def has_present_stall(stream):
    # A long race can put the first stall well outside both ends of the log.
    # Keep one partial record across chunks even if a diagnostic line is huge.
    event = re.compile(rb"(?m)^\[present\] (?:submitting and presenting a picture took |"
                       rb"getting the next screen picture: status [^\r\n]{1,60} after )([0-9]{1,9}) ms ")
    stream.seek(0)
    carry = b""
    while chunk := stream.read(262144):
        data = carry + chunk
        if any(int(match[1]) >= 1000 for match in event.finditer(data)):
            return True
        carry = data[data.rfind(b"\n") + 1:]
        if len(carry) > 160:
            carry = b"!"
    return False


def stalled_vulkan_copy(logs, env):
    """Retry the final copy for a stalled Vulkan session, keeping Vulkan rendering."""
    if (not logs or env.get("PS2_GPU_BACKEND", "").lower() != "vulkan"
            or env.get("PS2_SCALE", "1") not in ("1", "2")
            or env.get("PS2_LOW_SPEC_PROFILE") or env.get("PS2_ONE_THREAD") == "1"
            or any(key in env for key in ("PS2_TOCA_SDL_PRESENT", "PS2_SDL_RENDERER",
                                         "SDL_RENDER_DRIVER", "PS2_TOCA_RETRY_VULKAN"))):
        return False
    try:
        # A successful SDL session ends the retry. Never hunt older logs.
        with max(logs, key=lambda p: p.name).open("rb") as stream:
            header = stream.read(65536).splitlines()
            return (b"[gpu] graphics API: Vulkan (asked for by PS2_GPU_BACKEND)" in header
                    and b"[window] presenting through WebGPU" in header
                    and has_present_stall(stream))
    except OSError:
        return False


def retry_vulkan_copy(logs, env):
    if not stalled_vulkan_copy(logs, env):
        return False
    env.update(PS2_SDL_RENDERER="1", SDL_RENDER_DRIVER="direct3d11")
    print("Previous Vulkan display stall. Keeping Vulkan with an SDL window copy for this session.", flush=True)
    return True


def display_recovery(logs, env):
    """Choose one automatic retry after a long stall presenting a picture."""
    if (not logs or env.get("PS2_GPU_BACKEND") or "PS2_TOCA_RETRY_VULKAN" in env
            or env.get("PS2_TOCA_SDL_PRESENT") == "1" or "PS2_SDL_RENDERER" in env):
        return False
    try:
        # Inspect only the preceding native session, even after a crash.
        with max(logs, key=lambda p: p.name).open("rb") as stream:
            header = stream.read(65536)
            api = re.search(rb"(?m)^\[gpu\] graphics API: (Direct3D 12|Vulkan) \(the default on Windows", header)
            if not api or b"[window] presenting through WebGPU" not in header or not has_present_stall(stream):
                return False
    except OSError:
        return False
    if api[1] == b"Direct3D 12":
        return False if b"PS2_TOCA_RETRY_VULKAN=1" in header else "vulkan"
    # A previous automatic Vulkan retry can also block inside Present.
    # Keep accelerated rendering, use a different path for the final copy.
    if (b"PS2_TOCA_RETRY_VULKAN=1" in header and "PS2_TOCA_SDL_PRESENT" not in env
            and "SDL_RENDER_DRIVER" not in env and env.get("PS2_SCALE", "1") in ("1", "2", "3", "4")
            and not env.get("PS2_LOW_SPEC_PROFILE") and env.get("PS2_ONE_THREAD") != "1"):
        return "sdl"
    return False


def configure_display(logs, env):
    if retry_vulkan_copy(logs, env):
        return "sdl"
    mode = display_recovery(logs, env)
    if mode:
        env["PS2_TOCA_RETRY_VULKAN"] = "1"
    if mode == "sdl":
        env.update(PS2_SDL_RENDERER="1", SDL_RENDER_DRIVER="direct3d11")
        if (os.cpu_count() or 0) >= 4 and "PS2_HITCH_LOG" not in env:
            env.setdefault("PS2_GPU_SUBMIT_THREAD", "1")
        print("Vulkan display stalled. Trying accelerated SDL presentation for this session.", flush=True)
    elif mode:
        print("Previous Direct3D 12 display stall. Trying Vulkan first for this session.", flush=True)
    return mode


def refuse_second_start(card):
    """The running game holds a lock beside its memory card. A second game would get no card and could not save."""
    try:
        with open(f'{card}.lock', 'r+b'):  # a file that a crash left behind can be opened
            pass
    except FileNotFoundError:
        pass
    except PermissionError:
        raise OSError('The game is already running. Close it before you start it again.') from None


def start_runner(args, disc, compiler, runner, cache, serial, pal, reference):
    data = args.DataDirectory
    temp = data / 'temp'
    temp.mkdir(parents=True, exist_ok=True)
    command = [str(runner), '--disc', str(disc), '--game-dir', str(data),
               '--fullscreen' if args.Fullscreen else '--window']
    if pal:
        command.append('--pal')
    if args.RoadAmericaDirectory:
        command.extend(('--road-america', str(args.RoadAmericaDirectory.resolve(strict=True))))
    if args.DtmModDirectory:
        command.extend(('--dtm-mod', str(args.DtmModDirectory.resolve(strict=True))))
    if not args.NoSave:
        if args.DtmModDirectory:
            card = 'road-america-dtm.ps2' if args.RoadAmericaDirectory else 'dtm-mod.ps2'
        else:
            card = 'road-america.ps2' if args.RoadAmericaDirectory else f'toca-{serial.lower()}.ps2'
        refuse_second_start(data / card)
        command.extend(('--memcard', str(data / card)))
    if args.Widescreen or getattr(args, "WideCamera", False):
        command.append('--widescreen')
    if args.FrameLimit:
        command.extend(('--frames', str(args.FrameLimit)))

    env = os.environ.copy()
    if getattr(args, "WideCamera", False):
        env["PS2_WIDE_CAMERA"] = "1"
    # The current renderer can switch to native resolution without a restart.
    env.pop("PS2_AUTO_SCALE_MARKER", None)
    if env.get("PS2_AUTO_SCALE") == "1":
        env["PS2_SCALE"] = "2"
    env.update(PS2_VU_CXX=str(compiler), TEMP=str(temp), TMP=str(temp))
    # button layouts of controllers that SDL does not know
    env.setdefault("PS2_PAD_LIST", str(Path(__file__).resolve().parent / "third_party/gamecontrollerdb/gamecontrollerdb.txt"))
    for engine in ('EE', 'VU'):
        name = f'PS2_{engine}_LIVE'
        if not env.get(name):
            env[name] = str(cache / engine.lower())
    # The VU1 backend checks the reflection program instructions itself.
    # A regional disc can use that program without matching the US layout.
    if not env.get('PS2_TOCA_EFU_TIMING'):
        env['PS2_TOCA_EFU_TIMING'] = '1'
    if env.get('RECOMPLAUNCHER') == '1' and not env.get('PS2_RECORD'):
        env['PS2_RECORD'] = '0'
    before = runner_logs(data)
    configure_display(before, env)
    status = subprocess.run(command, cwd=data, env=env, check=False).returncode
    report_new_session(data, before, env)
    return status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('Disc', 'DataDirectory', 'SetupDirectory'):
        parser.add_argument(f'-{name}', type=Path, required=True)
    for name in ('RoadAmericaDirectory', 'DtmModDirectory'):
        parser.add_argument(f'-{name}', type=Path)
    for name in ('Fullscreen', 'Widescreen', 'WideCamera', 'NoSave', 'InspectDisc', 'Direct', 'SetupOnly'):
        parser.add_argument(f'-{name}', action='store_true')
    parser.add_argument('-RepairTool', action='append', default=[])
    parser.add_argument('-FrameLimit', type=int, default=0)
    args = parser.parse_args()
    setup = args.SetupDirectory

    try:
        disc = args.Disc.resolve(strict=True)
        folder = disc.is_dir()
        if not folder and disc.suffix.lower() not in ('.iso', '.chd'):
            parser.exit(2, 'Use an ISO, DVD CHD, or folder containing the extracted disc files.\n')
        config = json.loads((SUPPORT / 'WindowsBackend.json').read_text(encoding='utf-8'))
        inspection_backend = setup / f"backend-{config['reference_key']}"
        prepare = None if args.Direct else runpy.run_path(str(SUPPORT / 'PrepareWindows.py'))
        if args.SetupOnly:
            print('progress 0.05 Preparing the local tools', flush=True)
        with (setup / '.toca-setup.lock').open('a+b') as lock:
            lock.seek(0)
            try:
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:
                raise OSError('Another instance is preparing the local build.') from None
            if args.RepairTool and prepare:
                if not inspection_backend.is_dir():
                    print('The first start sets the game up. It downloads about 280 MB of tools and builds the game for this PC.\n'
                          'That usually takes 10 to 30 minutes, longer on a slow PC or connection, and happens only once.', flush=True)
                prepare['install_tools'](setup, args.RepairTool, progress=args.SetupOnly)
            if not inspection_backend.is_dir():
                if args.Direct:
                    raise OSError(PREPARE_FIRST)
                prepare['prepare_backend'](setup, inspection_backend, config, reference=True)
            if folder or disc.suffix.lower() == '.chd':
                build = 'dvd-reader-folder' if folder else 'dvd-reader'
                reader = inspection_backend / 'build' / build / 'ps2dvdread.exe'
                if not reader.is_file():
                    if args.Direct:
                        raise OSError(PREPARE_FIRST)
                    if prepare['build'](setup, inspection_backend, disc, 'disc-inspection', config, reader_only=True):
                        raise OSError('Could not build the local DVD reader.')
                os.environ['PS2_DVD_READER'] = str(reader)
            try:
                identity = read_identity(disc, inspection_backend, config)
            except (OSError, ValueError) as error:
                parser.exit(2, f'Unable to use this disc. {error}\n')

            reference = all(identity[key] == config[f'reference_{key}'] for key in ('serial', 'elf', 'layout'))
            if not reference and (folder or args.RoadAmericaDirectory or args.DtmModDirectory):
                parser.exit(2, 'Extracted folders and overlays require the SLUS-21182 reference layout.\n')
            if args.InspectDisc:
                print(json.dumps(identity))
                return 0

            key = config['reference_key' if reference else 'generic_key']
            game = f"{config['prefix']}-{identity['serial'].lower()}-{identity['elf']}"
            backend = setup / f'backend-{key}'
            directory = backend / 'build' / f'native-{game}'
            runner = directory / 'ps2run.exe'
            compiler = setup / 'tools' / 'llvm-mingw' / 'bin' / 'clang++.exe'
            sdl = directory / 'SDL2.dll'
            marker = directory / '.toca-ready'
            needs_build = not all(path.is_file() for path in (runner, sdl, marker, compiler))
            if needs_build:
                if args.Direct:
                    raise OSError(PREPARE_FIRST)
                prepare['prepare_backend'](setup, backend, config, reference)
                if args.SetupOnly:
                    print(f"progress 0.15 Recompiling {identity['serial']} {identity['version']}", flush=True)
                status = prepare['build'](setup, backend, disc, game, config, progress=args.SetupOnly)
                if status == 2:
                    return 2
                if status:
                    raise OSError(f'The recompilation build exited with code {status}.')
                if not runner.is_file() or not sdl.is_file():
                    raise OSError('The build did not produce the Windows runner and its SDL dependency.')

            ensure_pthread_runtime(compiler, runner)
            if not repair_shader_compiler(backend, runner) and os.environ.get('PS2_GPU_BACKEND') != 'vulkan':
                print('DXC unavailable. Direct3D 12 shader compilation may take longer.', file=sys.stderr)
            if needs_build:
                marker.write_text(game, encoding='ascii')

            cache = args.DataDirectory / 'cache' / 'runtime' / key / game
            prepared = True
            if reference and not args.Direct and (args.SetupOnly or needs_build):
                prepared = warm_intro_vu(disc, compiler, runner, cache, args.SetupOnly)
            if not args.Direct:
                # All vector programs of this disc, so that none is compiled while driving. The game compiles what is missing, so this never stops the setup.
                command = [sys.executable, '-B', '-I', SUPPORT / 'Warm-Programs.py', '--disc', disc, '--runner', runner, '--compiler', compiler,
                           '--cache', cache, *(['--progress'] if args.SetupOnly else [])]
                subprocess.run(command, check=False, creationflags=subprocess.CREATE_NO_WINDOW)
                # The graphics driver compiles the shaders now and not behind a black window. Its result never stops the setup.
                command = [sys.executable, '-B', '-I', SUPPORT / 'Warm-Card.py', '--disc', disc, '--runner', runner, '--compiler', compiler,
                           '--cache', cache, '--revision', key, '--video', identity['video'], *(['--progress'] if args.SetupOnly else [])]
                subprocess.run(command, check=False, creationflags=subprocess.CREATE_NO_WINDOW)

        if args.SetupOnly:
            print('progress 1 Ready to play' if prepared else
                  'progress 1 Setup complete. Cache preparation failed. First launch will compile during play.')
            return 0

        return start_runner(args, disc, compiler, runner, cache, identity['serial'], identity['video'] == 'PAL', reference)
    except (OSError, ImportError, subprocess.SubprocessError, tarfile.TarError, zipfile.BadZipFile) as error:
        parser.exit(3, f'Windows launch failed. {error}\n')


if __name__ == '__main__':
    sys.exit(main())
