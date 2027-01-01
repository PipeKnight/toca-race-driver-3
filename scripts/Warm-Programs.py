"""Compile the game's vector programs during setup, for every accepted disc.

The unseen race of the setup is played with one edition of the disc only, and it starts only a part of the programs. The rest was compiled while the
player drove, and the picture stuttered. This step needs no way through the menus: it finds the programs in the player's own boot program and has the
runner compile them (PS2_VU_PREPARE). Finished libraries stay when the step is stopped, and the game compiles what is missing, as before.

How the programs are found (the same code as tools/vectors.py of my Kaido Battle 2 port): the game keeps its vector code unpacked in the boot program, as
the upload commands (VIF MPG) that it later sends to the vector unit. A program can start at the head of an uploaded module and behind every end, stop, jump
and call: there the game goes on with the next start command, enters through a table of jumps, or comes back from a routine. It can also start behind
every XGKICK and at places that the code puts into a register (both found in my Rumble Racing and Bomberman Kart ports). No address is written
down here, so other versions of the disc work as well."""
import argparse
import os
import re
import signal
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

MARKER = ".easy-setup-programs-v1"
TRIED = ".easy-setup-programs-tried"
MEMORY = 16384  # bytes of code memory of vector unit 1
SMALL = 1024  # a module of this size or less can lie beside a large one
JUMPS = (0x20, 0x21, 0x24, 0x25)  # B, BAL, JR, JALR


def upload(program, at):
    """Where the upload command at this offset puts its code, the code's offset and its size; None if there is no such command."""
    if at + 4 > len(program):
        return None
    word, = struct.unpack_from("<I", program, at)
    size, to = (word >> 16 & 255 or 256) * 8, (word & 0xFFFF) * 8
    return (to, at + 4, size) if word >> 24 & 127 == 0x4A and to + size <= MEMORY and at + 4 + size <= len(program) else None


def looks_like_code(code):
    """Data can look like an upload command. In vector code many instruction pairs do nothing in one half."""
    idle = sum(low in (0x8000033C, 0x80000000) or up & 0x7FFFFFF == 0x2FF for low, up in struct.iter_unpack("<II", code))
    return idle > len(code) // 8 * .08


def modules(program):
    """Address in the vector unit and code of every module: upload commands that follow each other without a gap."""
    at = 4  # the code is aligned to 8 bytes, so its command lies 4 bytes before that
    while at + 4 <= len(program):  # the size of a file need not be a multiple of four
        if program[at + 3] & 127 != 0x4A or not (part := upload(program, at)):
            at += 8
            continue
        start, code = part[0], b""
        while part and part[0] == start + len(code):
            code += program[part[1]:part[1] + part[2]]
            at = part[1] + part[2]
            while program[at:at + 4] == bytes(4) and at & 7 != 4:  # a command that does nothing, up to the next aligned place
                at += 4
            part = upload(program, at)
        at += (4 - at) % 8
        if looks_like_code(code):
            yield start, code


def starts(start, code):
    """The places of a module where a program can start."""
    found = {start}
    pairs = list(struct.iter_unpack("<II", code))
    lower = [low for low, up in pairs if not up >> 31]  # with bit 31 the lower half is a number
    registers = {low >> 11 & 31 for low in lower if low >> 25 in (0x24, 0x25)}  # those that hold the place of a jump
    for low in lower:
        place = (low >> 10 & 0x7800 | low & 0x7FF) * 8  # counted from the start of the memory, not of the module
        if low >> 25 == 8 and not low >> 11 & 31 and low >> 16 & 31 in registers and start <= place < start + len(code):  # IADDIU from VI00
            found.add(place)
    for i, (low, up) in enumerate(pairs):
        jump = not up >> 31 and low >> 25 in JUMPS
        if (jump or up >> 30 & 1) and (i + 2) * 8 < len(code):  # behind the instruction that still runs
            found.add(start + (i + 2) * 8)
        if not up >> 31 and low & 0xFE0007FF == 0x800006FC and (i + 1) * 8 < len(code):  # XGKICK: the game goes on with the next part of a shape
            found.add(start + (i + 1) * 8)
        if not low and not up and i + 1 < len(pairs) and any(pairs[i + 1]):  # an empty pair fills the gap in front of a program (TOCA Race Driver)
            found.add(start + (i + 1) * 8)
        if up >> 27 & 3 and (i + 1) * 8 < len(code):  # a stop with the D or T bit: the game goes on at the next instruction
            found.add(start + (i + 1) * 8)
    return sorted(found | late_returns(start, pairs))


def late_returns(start, pairs):
    """A routine can add a number to the address it returns to (IADD), to skip some instructions of its caller: where its callers go on then."""
    links, constants, found = [], {}, set()
    for i, (low, up) in enumerate(pairs):
        if up >> 31:
            continue
        here, to, source = start + i * 8, low >> 16 & 31, low >> 11 & 31
        if low >> 25 == 0x21:  # BAL: register, routine, where it returns to
            links.append((to, here + 8 + ((low & 0x7FF) - ((low & 0x400) << 1)) * 8, here + 16))
        elif low >> 25 == 8 and not source:  # IADDIU from VI00
            constants.setdefault(to, set()).add(low >> 10 & 0x7800 | low & 0x7FF)
        elif low & 0xFE00003F == 0x80000032 and not source:  # IADDI from VI00
            constants.setdefault(to, set()).add((low >> 6 & 31) - ((low >> 6 & 16) << 1))
    for i, (low, up) in enumerate(pairs):
        if up >> 31 or low & 0xFE00003F != 0x80000030:  # IADD
            continue
        total, one, other = low >> 6 & 31, low >> 11 & 31, low >> 16 & 31
        for number in {other} if total == one else {one} if total == other else ():
            routine = max((place for register, place, _ in links if register == total and place <= start + i * 8), default=None)
            found |= {back + n * 8 for register, place, back in links if register == total and place == routine for n in constants.get(number, ())}
    return {place for place in found if start <= place < start + len(pairs) * 8}


def reached(memory, start, edge=()):
    """All places that a program can come to from its start, as the runner follows it. Jumps through a register lead nowhere here, and the way ends at an edge."""
    seen, todo = set(), [start]
    while todo:
        place, last = todo.pop(), False
        while place not in seen:
            seen.add(place)
            if last or place in edge:
                break
            low, up = struct.unpack_from("<II", memory, place)
            kind, last = low >> 25, bool(up >> 30 & 1)
            if not up >> 31 and kind in (*JUMPS, 0x28, 0x29, 0x2C, 0x2D, 0x2E, 0x2F):
                if kind not in (0x24, 0x25):
                    todo.append((place + 8 + ((low & 0x7FF) - (low & 0x400) * 2) * 8) % MEMORY)
                if kind in (0x21, 0x25):  # a call comes back
                    todo.append((place + 16) % MEMORY)
                last = last or kind in JUMPS
            place = (place + 8) % MEMORY
    return seen


def together(parts):
    """Start and code memory of programs that go on in another module. Sega Rally keeps a large module in the vector unit and swaps small ones beside it: tables
    of jumps into the large one and its routines. With one module in the memory such a program is not the one that the game starts. Only those small modules
    are exchanged that a program comes to."""
    known = set()
    for base, code in parts:
        if len(code) <= SMALL:
            continue
        beside = {}
        for start, small in parts:
            if len(small) <= SMALL and (start + len(small) <= base or start >= base + len(code)):
                beside.setdefault(start, []).append(small)
        room = {start: set(range(start, start + max(map(len, choice)), 8)) for start, choice in beside.items()}
        todo = [({}, place) for place in starts(base, code)]
        todo += [({start: small}, place) for start, choice in beside.items() for small in choice for place in starts(start, small)]
        while todo:
            taken, place = todo.pop()
            memory = bytearray(MEMORY)
            for start, part in ((base, code), *taken.items()):
                memory[start:start + len(part)] = part
            loaded = set().union(*(range(start, start + len(part), 8) for start, part in ((base, code), *taken.items())))
            empty = set().union(*(room[start] for start in room if start not in taken)) - loaded
            way = reached(memory, place, empty)
            if not way <= loaded | empty:  # it runs into memory that nobody fills, so these modules do not belong together
                continue
            if way & empty:
                start = next(start for start in room if start not in taken and way & empty & room[start])
                todo += [({**taken, start: small}, place) for small in beside[start]
                         if all(start + len(small) <= other or start >= other + len(part) for other, part in taken.items())]
                continue
            if sum(not way.isdisjoint(range(start, start + len(part), 8)) for start, part in ((base, code), *taken.items())) < 2:
                continue
            key = b"".join(struct.pack("<H", at) + memory[at:at + 8] for at in sorted(way))
            if key not in known:
                known.add(key)
                yield place, bytes(memory)


def images(program, first=0):
    """Name and content of a file for each start, numbered from first on: the code memory with the module in it, as the runner takes them from PS2_VU_PREPARE."""
    number, parts = first, list(modules(program))
    for start, code in parts:
        memory = bytearray(MEMORY)
        memory[start:start + len(code)] = code
        for place in starts(start, code):
            yield f"{number}_{place:04X}.bin", bytes(memory)
            number += 1
    for place, memory in together(parts):
        yield f"{number}_{place:04X}.bin", memory
        number += 1


def boot_programs(runner, program=None):
    """The program that the runner was built from. scripts/port.sh leaves it in the game's folder, beside the files it needed."""
    if program:
        return [program]
    backend, slot = runner.parents[2], runner.parent.name
    game = backend / "games" / slot[len("native-"):]
    if not slot.startswith("native-") or not game.is_dir():
        raise OSError("The setup left no boot program.")
    if (game / "core.elf").is_file():
        return [game / "core.elf"]
    found = []
    for file in sorted((game / "disc").iterdir()):
        if file.is_file():
            with file.open("rb") as stream:
                if stream.read(4) == b"\x7fELF":
                    found.append(file)
    return found


def stop(process):
    """The compilers are the runner's children and must end with it."""
    if os.name == "nt":
        subprocess.run([str(Path(os.environ["SystemRoot"]) / "System32" / "taskkill.exe"), "/PID", str(process.pid), "/T", "/F"],
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       creationflags=subprocess.CREATE_NO_WINDOW, check=False, timeout=15)
        if process.poll() is None:
            process.kill()
    else:
        os.killpg(process.pid, signal.SIGKILL)
    process.wait()


def run(args, work, log, settings, look):
    """Two pictures on the processor, then the runner waits for its compilers. Returns the log."""
    env = {name: value for name, value in os.environ.items()
           if not name.upper().startswith(("PS2_", "SDL_")) or name.upper() == "PS2_DVD_READER"}
    env.update(PS2_VU_LIVE=str(args.cache / "vu"), PS2_VU_CXX=str(args.compiler), PS2_EE_CXX=str(args.compiler),
               # Some games cannot even start without the live translation. Same folder as for playing, so nothing is made twice.
               PS2_EE_LIVE=str(args.cache / "ee"), PS2_EE_LIVE_REPEATED_INTERPRET="1",
               PS2_GS="soft", PS2_THREADS="0", PS2_VU_LIVE_DRAIN="1", TEMP=str(work), TMP=str(work), TMPDIR=str(work))
    env.update(settings)
    command = [str(args.runner), "--disc", str(args.disc), "--game-dir", str(work), "--no-record",
               "--memcard", str(work / "temporary.ps2"), "--frames", "2"]
    if args.program:
        command.insert(1, str(args.program))
    windows = os.name == "nt"
    parent = os.getppid()
    with log.open("wb") as output, subprocess.Popen(
        command, cwd=work, env=env, stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT,
        start_new_session=not windows, creationflags=subprocess.CREATE_NO_WINDOW if windows else 0,
    ) as process:
        began = changed = time.monotonic()
        before = None
        try:
            while process.poll() is None:
                try:
                    process.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    if not windows and os.getppid() != parent:  # on Windows the launcher's job ends this program as well
                        raise OSError("The setup was ended.")
                    text = log.read_text(encoding="utf-8", errors="replace")
                    now = time.monotonic()
                    if text != before:
                        before, changed = text, now
                    if now - began > args.minutes * 60 or now - changed > 900 or "[crash] the program crashed:" in text:
                        raise
                    look(text)
        except BaseException:
            stop(process)
            raise
    text = log.read_text(encoding="utf-8", errors="replace")
    if process.returncode or "stopped after 2 frames" not in text or "did not finish compiling" in text or "building failed" in text:
        raise OSError(f"The runner did not prepare the programs (code {process.returncode}), see {log.name}.")
    return text


def compiled(text):
    """Places that were worked off, and the programs made from them: the generator makes none for a place where no program starts."""
    parts = re.findall(r"\] (\d+) new vector programs compiled in [\d.]+ s \((\d+) with", text)
    return sum(int(places) for places, _ in parts), sum(int(programs) for _, programs in parts)


def warm(args):
    stamp = args.runner.stat()
    checked = f"{args.runner} {stamp.st_size} {stamp.st_mtime_ns}"
    marker = args.cache / MARKER
    try:
        runner, *libraries = marker.read_text(encoding="utf-8").splitlines()
        if runner == checked and all((args.cache / "vu" / name).is_file() for name in libraries):
            return
    except (OSError, UnicodeError, ValueError):
        pass
    marker.unlink(missing_ok=True)
    (args.cache / "vu").mkdir(parents=True, exist_ok=True)
    # One attempt that failed or was cut off must not hold up every start of the game. Only a new setup tries again.
    tried = args.cache / TRIED
    if not args.progress and tried.is_file() and tried.read_text(encoding="utf-8", errors="replace") == checked:
        print("Some vector programs are left from the setup. The game compiles them while it runs. Running the setup again prepares them.", flush=True)
        return
    tried.write_text(checked, encoding="utf-8")

    with tempfile.TemporaryDirectory(prefix="programs-", dir=args.cache, ignore_cleanup_errors=True) as directory:
        work = Path(directory)
        folder = work / "programs"
        folder.mkdir()
        total = 0
        for program in boot_programs(args.runner, args.program):
            for name, image in images(program.read_bytes(), total):
                (folder / name).write_bytes(image)
                total += 1
        if not total:
            # Another way to store the code. The game compiles its programs when it starts them, as before.
            print("The boot program holds no vector programs in the known form. The game compiles them while it runs.", flush=True)
            return
        shown, news, began = -1, 0.0, time.monotonic()

        def look(text):
            nonlocal shown, news
            known = re.search(r"\[vu\] \d+ vector programs to prepare from .*, (\d+) known already", text)
            done = min(total, compiled(text)[0] + (int(known[1]) if known else 0))
            now = time.monotonic()
            if done != shown or now - news >= 20:  # a library takes a minute on a busy computer, and silence looks like a hang
                shown, news = done, now
                print(f"{'progress 0.98 ' if args.progress else ''}Preparing the vector programs, {done} of {total}, {int(now - began)} s", flush=True)

        look("")
        jobs = max(1, min(4, (os.cpu_count() or 2) // 2))
        text = run(args, work, args.cache / "easy-setup-programs.log",
                   {"PS2_VU_PREPARE": str(folder), "PS2_VU_LIVE_PRIORITY": "normal", "PS2_VU_LIVE_JOBS": str(jobs),
                    "PS2_VU_LIVE_CHUNK": str(8 * jobs), "PS2_VU_LIVE_FIRST_CHUNK": str(8 * jobs)}, look)
        places, programs = compiled(text)
        # The next start must take them all, or the game compiles them once more.
        again = run(args, work, args.cache / "easy-setup-programs-loaded.log", {}, lambda text: None)
        before, after = (re.search(r"\] loaded (\d+) compiled vector programs from ", one) for one in (text, again))
        wanted = (int(before[1]) if before else 0) + programs
        loaded = int(after[1]) if after else 0
        if loaded < wanted:
            raise OSError(f"{wanted} vector programs are compiled, but the next start loaded {loaded}.")
        print(f"{loaded} vector programs ready, {places - programs} places without a program", flush=True)
        libraries = sorted(file.name for file in (args.cache / "vu").iterdir() if file.suffix in (".dll", ".so", ".dylib"))
        pending = work / MARKER
        pending.write_text("\n".join((checked, *libraries)) + "\n", encoding="utf-8")
        pending.replace(marker)
        tried.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for path in ("disc", "runner", "compiler", "cache"):
        parser.add_argument("--" + path, required=True, type=lambda value: Path(value).resolve())
    parser.add_argument("--program", type=lambda value: Path(value).resolve(), help="the program that a disc with a language selector starts")
    parser.add_argument("--minutes", type=float, default=45)
    parser.add_argument("--progress", action="store_true")
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))  # so that the runner and its compilers end too
    args = parser.parse_args()
    try:
        warm(args)
    except (OSError, UnicodeError, subprocess.SubprocessError) as error:
        # Nothing the player has to act on. The reason stays in the log for a report.
        print("Some vector programs are left. The game compiles them while it runs.", flush=True)
        try:
            with (args.cache / "easy-setup-programs.log").open("a", encoding="utf-8") as log:
                log.write(f"\n[setup] {type(error).__name__}: {error}\n")
        except OSError:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
