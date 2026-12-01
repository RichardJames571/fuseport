"""Builds fuseport (Dragon Ball Fusions, single-screen edition) from the player's own dump, on the player's PC.

Run by FuseportBuilder.exe with the bundled Python; can also be run by hand:

    python builder.py --base <game .3ds/.cci> --update <update .cia> [--out <folder>] [--jobs N]

(The bundled Python is the embeddable one: its python312._pth turns on isolated mode, so neither this script's
folder nor the current one is on sys.path and PYTHON* variables are ignored; this script imports only the standard
library and puts 3dsrecomp's tools on sys.path itself, see run_tool. FuseportBuilder.exe runs it with -X utf8.)

Steps: the dump's code and files are extracted (the update's code, the base game's RomFS), the code is translated to
C (3dsrecomp's recompiler), the C is compiled into dof.dll with the bundled clang (llvm-mingw), and the game folder
is put together next to fuseport.exe, with this edition's profile (one screen, HUD, 60 fps rules) and button prompts.
Nothing leaves the PC. Everything derived from the dump stays in the output folder and the work folder.
"""
import argparse
import concurrent.futures
import contextlib
import glob
import hashlib
import json
import os
import re
import runpy
import shutil
import struct
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))  # the release's builder\ folder
RELEASE = os.path.dirname(HERE)
# 3dsrecomp's tools, patched for fuseport, as laid out by scripts/build_release.sh: builder\recomp\tools\extract.py and
# ctrcrypto.py (which extract.py imports by plain name), and the recompiler package builder\recomp\tools\recomp\
# (run as the module tools.recomp.gen, so builder\recomp\tools\__init__.py makes tools a package)
RECOMP = os.path.join(HERE, "recomp")
TITLE = "00040000001aa900"  # Dragon Ball Fusions (USA)
GAME = "dof"


def private(msg):
    """The text with the player's own folder names taken out (players share builder.log when they report a
    problem): their user folder becomes %USERPROFILE%."""
    home = os.path.expanduser("~")
    if len(home) > 3:
        for h in {home, home.replace("\\", "/")}:
            msg = msg.replace(h, "%USERPROFILE%")
    return msg


def log_only(msg):
    """A line for builder.log alone (timings and the PC's basics: for finding what to make faster or more robust;
    it stays on this PC)."""
    try:
        with open(os.path.join(RELEASE, "builder.log"), "a", encoding="utf-8") as f:
            f.write(private(msg) + "\n")
    except OSError:
        pass


def say(msg):
    print(msg, flush=True)
    log_only(msg)  # (also in builder.log next to FuseportBuilder.exe, for help when something goes wrong)


STEP_TIMES = []  # (step name, seconds) of this run, for the summary at the end of builder.log
_step_at = [None, None]

# --prepare (RecompLauncher's setup step, run with no window): besides the usual lines, "progress <0..1> <text>" lines,
# which the launcher shows as a bar. The build's five steps share the bar after the tools (builder\launcher_setup.ps1
# prints 0 to 0.1 while it gets Python and the compiler), each its own slice of it.
PROGRESS = [False]
SLICES = {1: (0.10, 0.18), 2: (0.18, 0.30), 3: (0.30, 0.92), 4: (0.92, 0.97), 5: (0.97, 1.0)}
_slice = [(0.0, 1.0)]


def progress(frac, msg):
    """A progress line for the launcher: frac is how far into the current step (0..1)."""
    if PROGRESS[0]:
        lo, hi = _slice[0]
        print(f"progress {lo + (hi - lo) * max(0.0, min(1.0, frac)):.3f} {msg}", flush=True)


def step(n, total, msg):
    now = time.time()
    if _step_at[0]:
        STEP_TIMES.append((_step_at[0], now - _step_at[1]))
    _step_at[:] = [msg, now]
    _slice[0] = SLICES.get(n, (0.0, 1.0))
    progress(0, msg)
    say(f"\n[{n}/{total}] {msg}")
    log_only(f"# {time.strftime('%H:%M:%S')} step {n} starts")


def ram_gb():
    try:
        if sys.platform == "win32":
            import ctypes

            class MS(ctypes.Structure):
                _fields_ = [("len", ctypes.c_ulong), ("load", ctypes.c_ulong)] + \
                           [(n, ctypes.c_ulonglong) for n in ("total", "avail", "pt", "pa", "vt", "va", "ve")]
            m = MS()
            m.len = ctypes.sizeof(MS)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            return f"{m.total / 1e9:.0f} GB RAM ({m.avail / 1e9:.0f} GB free)"
        return f"{os.sysconf('SC_PAGE_SIZE') * os.sysconf('SC_PHYS_PAGES') / 1e9:.0f} GB RAM"
    except Exception:
        return "RAM unknown"


def pc_basics():
    """The few facts about the PC that decide how long a build takes, for builder.log."""
    import platform
    try:
        free = shutil.disk_usage(RELEASE).free // 1000000000
    except OSError:
        free = -1
    return (f"# fuseport builder {version()} on {platform.system()} {platform.release()} ({platform.version()}), "
            f"{os.cpu_count()} CPU threads, {ram_gb()}, {free} GB free, Python {platform.python_version()}")


def tool_version(cc):
    try:
        r = subprocess.run([cc, "--version"], capture_output=True, encoding="utf-8", errors="replace", timeout=30)
        return r.stdout.splitlines()[0].strip()
    except Exception:
        return "unknown"


def run_tool(script, argv, module=False, quiet=False):
    """Runs one of 3dsrecomp's Python tools in this process: a script of recomp/tools by its file name, or a
    module of the package tools (module=True). Every path given to them is absolute."""
    old_argv, old_cwd, old_path = sys.argv, os.getcwd(), list(sys.path)
    sys.argv = [os.path.join(RECOMP, "tools", script) if not module else script] + argv
    sys.path[:0] = [RECOMP, os.path.join(RECOMP, "tools")]  # (the package tools; ctrcrypto for extract.py)
    os.chdir(RECOMP)
    try:
        with open(os.devnull, "w") as null, contextlib.redirect_stdout(null if quiet else sys.stdout):
            if module:
                runpy.run_module(script, run_name="__main__", alter_sys=True)
            else:
                runpy.run_path(sys.argv[0], run_name="__main__")
    except SystemExit as e:  # (sys.exit('message') on an error: the message is the code)
        if e.code not in (None, 0):
            raise RuntimeError(f"{script}: {e.code}")
    finally:
        sys.argv, sys.path[:] = old_argv, old_path
        os.chdir(old_cwd)


KEYS = [None]  # the folder keeping the key files the player chose (fuseport\keys), set by main()


def key_args():
    """Key files for an encrypted dump: the ones the player chose before (fuseport\\keys), else an emulator's
    sysdata folder on Windows (extract.py looks only next to the dump, in the current folder and in the Linux and
    macOS ones). A decrypted dump needs none."""
    args = []
    appdata = os.environ.get("APPDATA")
    for flag, name in (("--boot9", "boot9.bin"), ("--keys", "aes_keys.txt"), ("--seeddb", "seeddb.bin")):
        where = [os.path.join(KEYS[0], name)] if KEYS[0] else []
        where += [os.path.join(appdata, app, "sysdata", name) for app in ("Azahar", "Citra", "Lime3DS")] if appdata else []
        for p in where:
            if os.path.isfile(p):
                args += [flag, p]
                break
    return args


def add_key(path):
    """Keeps a key file the player chose (their own console's boot9.bin, or an aes_keys.txt) in fuseport\\keys for
    decrypting their dump. Only these two kinds are taken, told apart by their contents, not their names."""
    size = os.path.getsize(path)
    if size in (0x10000, 0x8000):
        name = "boot9.bin"
    else:
        with open(path, "rb") as f:
            head = f.read(1 << 16).decode("utf-8", "replace")
        if not re.search(r"(?im)^\s*(slot0x[0-9a-f]{2}key[xyn]|common\d)\s*=\s*[0-9a-f]{32}", head):
            raise RuntimeError(f"{os.path.basename(path)} is not a boot9.bin (64 KiB) or an aes_keys.txt")
        name = "aes_keys.txt"
    os.makedirs(KEYS[0], exist_ok=True)
    dst = os.path.join(KEYS[0], name)
    if not (os.path.exists(dst) and os.path.samefile(path, dst)):  # (the kept copy itself, chosen again)
        shutil.copyfile(path, dst)
    say(f"  your {name} is kept for decrypting your dump")


def extract_dump(path, out, what):
    """extract.py on one of the player's files, with a plain answer when the file is still encrypted (an encrypted
    dump needs the console's own keys, which a decrypted one doesn't)."""
    try:
        run_tool("extract.py", [path, out, "--no-unpack"] + key_args(), quiet=True)  # (its layout dump: not for players)
    except RuntimeError as e:
        if "seed crypto" in str(e) or "seed given" in str(e) or "not a seeddb" in str(e):
            # (a digital copy whose content is also locked with a seed, as titles bought before their release are)
            log_only(f"# {e}")
            raise RuntimeError(
                f"the {what} file is still encrypted, with a seed as well as the console's keys "
                f"({os.path.basename(path)}). Use a decrypted dump (GodMode9: open the file, \"Decrypt file\"), or put "
                f"your own 3DS's seeddb.bin (GodMode9 can make it) next to the file.") from None
        if "needs KeyX" not in str(e) and "aes_keys" not in str(e):
            raise
        log_only(f"# {e}")
        key = "boot9.bin" if "--boot9" in str(e) else "aes_keys.txt"
        print(f"need-key: {key}", flush=True)  # (FuseportBuilder.exe then offers to choose it)
        how = ("your own 3DS's boot9.bin (GodMode9 saves it from the [M:] drive)" if key == "boot9.bin" else
               "an aes_keys.txt with your own 3DS's keys (the one Azahar or Citra use)")
        raise RuntimeError(
            f"the {what} file is still encrypted ({os.path.basename(path)}). The builder can decrypt it with {how}: "
            f"choose it, or put it next to the file. Or use a decrypted dump (GodMode9: open the file, \"Decrypt "
            f"file\").") from None


def title_of(exheader):
    with open(exheader, "rb") as f:
        h = f.read(0x400)
    return "%016x" % int.from_bytes(h[0x200:0x208], "little")


def extracted(game_dir):
    """Whether a whole extraction is there (code.bin is put in place last)."""
    return all(os.path.exists(os.path.join(game_dir, n)) for n in ("exheader.bin", "romfs.bin", "code.bin"))


def file_id(path):
    st = os.stat(path)
    return [os.path.normcase(path), st.st_size, int(st.st_mtime)]


def program_id(d):
    try:
        with open(os.path.join(d, "info.json")) as f:
            return json.load(f).get("ncch_program_id", "")
    except (OSError, ValueError):
        return ""


def retry(fn, *args, tries=30):
    """fn(*args), tried again for up to half a minute: right after files are written, a virus scanner may hold
    them open, and Windows then refuses to rename or delete their folder."""
    for i in range(tries):
        try:
            return fn(*args)
        except PermissionError:
            if i == tries - 1:
                raise
            time.sleep(1)


def put(src, dst):
    """Moves src over dst (both in the output folder, so on one drive: a rename, never a copy of a 1 GB file)."""
    if os.path.isdir(dst):
        retry(shutil.rmtree, dst)
    retry(os.replace, src, dst)


def extract(base, update, game_dir, work):
    stamp = os.path.join(work, "extract.json")
    if extracted(game_dir):
        if not (base or update):
            say("  already extracted (delete fuseport\\games\\dof to extract again)")
            return
        try:
            with open(stamp) as f:
                if stamp_matches(json.load(f), base, update):
                    say("  already extracted from these files")
                    return
        except (OSError, ValueError):
            pass
        if update and not os.path.isfile(update) and base and os.path.isfile(base):
            update = None  # (the update was read before and isn't needed again: the game file alone decides)
            try:
                with open(stamp) as f:
                    if stamp_matches(json.load(f), base, None):
                        say("  already extracted from these files")
                        return
            except (OSError, ValueError):
                pass
        if base and not os.path.isfile(base):
            # (the dump isn't needed once extracted: a player who moved or deleted it rebuilds from what was kept)
            say("  your game files were moved or deleted: built again from what was extracted before")
            return
    if not base:
        raise RuntimeError("choose the game and its update (nothing extracted yet)")
    for p, what in ((base, "game"), (update, "update")):
        if p and not os.path.isfile(p):
            raise RuntimeError(f"the {what} file is not there: {p}")
    if update and os.path.samefile(base, update):
        raise RuntimeError("the same file was chosen as the game and as the update: choose the .3ds / .cci as the game "
                           "and its 2.2.0 update .cia as the update")
    upd = os.path.join(work, "update")
    bas = os.path.join(work, "base")
    for d in (upd, bas):
        shutil.rmtree(d, ignore_errors=True)
    if update:
        say("  the update (its code and files)...")
        extract_dump(update, upd, "update")
    say("  the game (its files)...")
    extract_dump(base, bas, "game")
    if not update:
        return extract_merged(base, bas, game_dir, stamp)
    # (an update's NCCH carries the update's title id, 0004000e...; the game's, 00040000...)
    pu, pb = program_id(upd), program_id(bas)
    if pu.startswith("00040000") and pb.startswith("0004000e"):
        raise RuntimeError("the game and the update were swapped: choose the .3ds / .cci first, then the update .cia")
    if pu.startswith("00040000"):
        raise RuntimeError("the update file is the game itself, not its 2.2.0 update")
    update_is_game = "the game file is the 2.2.0 update, not the game: choose the .3ds / .cci as the game"
    if pb.startswith("0004000e"):
        raise RuntimeError(update_is_game)
    for d, what in ((upd, "update"), (bas, "game")):
        t = title_of(os.path.join(d, "exheader.bin"))
        if what == "game" and t == "0004000e001aa900":
            raise RuntimeError(update_is_game)
        if t not in (TITLE, "0004000e001aa900"):
            raise RuntimeError(f"the {what} is not Dragon Ball Fusions (USA): title {t}")
    if not os.path.exists(os.path.join(bas, "romfs.bin")):
        raise RuntimeError("the game file has no RomFS (is it the update?)")
    log_only(f"# dump: game {os.path.getsize(base) // 1000000} MB (program {pb or '?'}), update "
             f"{os.path.getsize(update) // 1000000} MB (program {pu or '?'})")
    os.makedirs(game_dir, exist_ok=True)
    try:
        os.remove(os.path.join(game_dir, "code.bin"))  # (until the end: a half-done extraction is not taken as done)
    except FileNotFoundError:
        pass
    try:
        os.remove(stamp)
    except FileNotFoundError:
        pass
    # the update supplies the code that runs and its RomFS, the base game the main RomFS
    put(os.path.join(bas, "romfs.bin"), os.path.join(game_dir, "romfs.bin"))
    for name in sorted(os.listdir(upd), key=lambda n: n == "code.bin"):
        put(os.path.join(upd, name), os.path.join(game_dir, "romfs_update.bin" if name == "romfs.bin" else name))
    shutil.rmtree(upd, ignore_errors=True)
    shutil.rmtree(bas, ignore_errors=True)
    with open(stamp, "w") as f:
        json.dump({"base": file_id(base), "update": file_id(update)}, f)


def romfs_names(path, f=None, base=0):
    """The files in a RomFS image's top folder (extract.py's romfs.bin: the level-3 image, its header first; or the
    one at base in the open file f). Reads only the header and the file table, never the data."""
    with (contextlib.nullcontext(f) if f else open(path, "rb")) as f:
        f.seek(base)
        h = f.read(0x28)
        if len(h) < 0x28 or int.from_bytes(h[0:4], "little") != 0x28:
            return []
        file_meta_off = int.from_bytes(h[0x1C:0x20], "little")
        file_meta_len = int.from_bytes(h[0x20:0x24], "little")
        dir_meta_off = int.from_bytes(h[0x0C:0x10], "little")
        f.seek(base + dir_meta_off)
        first = int.from_bytes(f.read(16)[12:16], "little")  # (the root folder's first file)
        f.seek(base + file_meta_off)
        meta = f.read(min(file_meta_len, 1 << 20))
    names, off = [], first
    while off != 0xFFFFFFFF and off + 32 <= len(meta) and len(names) < 4096:
        n = int.from_bytes(meta[off + 28:off + 32], "little")
        names.append(meta[off + 32:off + 32 + n].decode("utf-16-le", "replace"))
        off = int.from_bytes(meta[off + 4:off + 8], "little")
    return names


def probe(path):
    """What a game file the player picked holds, read from its headers in a moment (no extraction): "merged" (the
    2.2.0 update is already in it), "base" (the game alone, the update is needed), "encrypted" (not readable without
    keys: decided when building) or "unknown". Decrypted .3ds / .cci and .cia files."""
    def u32(b, o):
        return int.from_bytes(b[o:o + 4], "little")

    def align(n):
        return (n + 63) & ~63
    try:
        with open(path, "rb") as f:
            head = f.read(0x200)
            off = 0
            if u32(head, 0) == 0x2020:  # a CIA: the content after the header, certificates, ticket and TMD
                off = align(0x2020) + align(u32(head, 8)) + align(u32(head, 12)) + align(u32(head, 16))
            elif head[0x100:0x104] == b"NCSD":
                off = u32(head, 0x120) * 0x200  # partition 0: the executable content
            f.seek(off)
            nh = f.read(0x200)
            if nh[0x100:0x104] != b"NCCH":
                return "encrypted" if u32(head, 0) == 0x2020 else "unknown"  # (a CIA's content can be encrypted too)
            if not nh[0x18F] & 4:  # (NoCrypto not set)
                return "encrypted"
            romfs = off + u32(nh, 0x1B0) * 0x200
            f.seek(romfs)
            ivfc = f.read(0x60)
            if ivfc[0:4] != b"IVFC":
                return "unknown"
            block = 1 << u32(ivfc, 0x4C)
            level3 = romfs + ((0x60 + u32(ivfc, 8) + block - 1) & ~(block - 1))
            names = romfs_names(path, f, level3)
    except (OSError, IndexError, ValueError):
        return "unknown"
    if "DOF.cpk" not in names:
        return "unknown"  # (the update alone, or another game)
    return "merged" if "DOF_patch.cpk" in names else "base"


def extract_merged(base, bas, game_dir, stamp):
    """A game file with the 2.2.0 update already in it (its code and its RomFS with the update's DOF_patch.cpk next
    to DOF.cpk), given without a separate update: the game's own files stand in for both. The game reads the update's
    archive as a RomFS of its own and looks DOF_patch.cpk up by name, so the same image serves as both (a hard link,
    no second copy)."""
    t = title_of(os.path.join(bas, "exheader.bin"))
    if t != TITLE:
        raise RuntimeError(f"the game is not Dragon Ball Fusions (USA): title {t}")
    romfs = os.path.join(bas, "romfs.bin")
    if not os.path.exists(romfs):
        raise RuntimeError("the game file has no RomFS (is it the update? choose the .3ds / .cci as the game)")
    names = romfs_names(romfs)
    log_only(f"# dump: game {os.path.getsize(base) // 1000000} MB, no separate update; RomFS: {', '.join(names[:8])}")
    if "DOF_patch.cpk" not in names:
        shutil.rmtree(bas, ignore_errors=True)  # (the ~1 GB extraction is no use without the update)
        raise RuntimeError("this game file is version 1.0 (no 2.2.0 update in it): also choose its 2.2.0 update (.cia)")
    os.makedirs(game_dir, exist_ok=True)
    for name in ("code.bin", "romfs_update.bin"):
        try:
            os.remove(os.path.join(game_dir, name))
        except FileNotFoundError:
            pass
    try:
        os.remove(stamp)
    except FileNotFoundError:
        pass
    put(romfs, os.path.join(game_dir, "romfs.bin"))
    try:
        os.link(os.path.join(game_dir, "romfs.bin"), os.path.join(game_dir, "romfs_update.bin"))
    except OSError:
        shutil.copyfile(os.path.join(game_dir, "romfs.bin"), os.path.join(game_dir, "romfs_update.bin"))
    for name in sorted(os.listdir(bas), key=lambda n: n == "code.bin"):
        put(os.path.join(bas, name), os.path.join(game_dir, name))
    shutil.rmtree(bas, ignore_errors=True)
    with open(stamp, "w") as f:
        json.dump({"base": file_id(base), "update": None}, f)


def stamp_matches(stamp, base, update):
    """Whether the last extraction (extract.json) was from these files. The game alone, with no update given, also
    matches an extraction from the game and an update: the update file may have been moved since (and it is not
    needed again once read)."""
    # (by size and date, not by where the file is: a dump moved to another folder is still the same dump)
    def same(had, path):
        return isinstance(had, list) and len(had) == 3 and had[1:] == file_id(path)[1:]
    if not isinstance(stamp, dict) or not same(stamp.get("base"), base):
        return False
    return update is None or same(stamp.get("update"), update)


def same_dump(work, base, update):
    """Whether the last extraction was from these files (or no files are given: built again from what it kept)."""
    if not base:
        return True
    try:
        with open(os.path.join(work, "extract.json")) as f:
            return stamp_matches(json.load(f), os.path.abspath(base), update and os.path.abspath(update))
    except (OSError, ValueError):
        return False


def translate(game_dir, gen_dir):
    stamp = os.path.join(gen_dir, "builder.json")
    want = {"code": sha256(os.path.join(game_dir, "code.bin")), "dispatched": sha256(os.path.join(HERE, "dispatched.txt")),
            "recomp": sha256(os.path.join(RECOMP, "tools", "recomp", "gen.py"))}
    try:
        with open(stamp) as f:
            had = json.load(f)
        if had == want:
            say("  already translated")
            return
        log_only("# translating again: " + ", ".join(k for k in want if had.get(k) != want[k]) + " changed")
        os.remove(stamp)
    except (OSError, ValueError):
        pass
    # (not emptied first: gen.py rewrites only the files whose text changed and removes the ones no longer made, so
    # the compile step redoes only what changed)
    run_tool("tools.recomp.gen", [game_dir, gen_dir, "--dispatched", os.path.join(HERE, "dispatched.txt")], module=True)
    with open(stamp, "w") as f:
        json.dump(want, f)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def clang_path(tools, cc=None):
    if cc:
        if not os.path.exists(cc):
            raise RuntimeError(f"no compiler at {cc}")
        return cc
    for name in ("x86_64-w64-mingw32-clang.exe", "x86_64-w64-mingw32-clang", "clang.exe", "clang"):
        # (the newest llvm-mingw first, if an older one was left there)
        for d in sorted(glob.glob(os.path.join(tools, "llvm-mingw*", "bin")), reverse=True) + [os.path.join(tools, "bin")]:
            p = os.path.join(d, name)
            if os.path.exists(p):
                return p
    p = shutil.which("x86_64-w64-mingw32-clang") or os.environ.get("FUSEPORT_CC")
    if p:
        return p
    raise RuntimeError("no compiler: the tools folder has no llvm-mingw (run FuseportBuilder.exe, which fetches it)")


def compile_all(cc, gen_dir, obj_dir, jobs):
    srcs = sorted(glob.glob(os.path.join(gen_dir, "*.c")))
    flags = ["-O2", "-w", "-ffp-contract=off", "-fno-strict-aliasing", "-std=gnu11", "-DRECOMP_GAME_MODULE",
             "-I", os.path.join(HERE, "include"), "-I", gen_dir]
    if not cc.endswith(("mingw32-clang.exe", "mingw32-clang")):
        flags = ["--target=x86_64-w64-mingw32"] + flags
    # objects are redone when a source or a generated header it includes (guest.h) is newer, and all of them when the
    # flags, the compiler or a header of builder\include (cpu.h: the CPU struct the code is built against) change, as
    # they can with an update of this release
    os.makedirs(obj_dir, exist_ok=True)
    stamp = os.path.join(obj_dir, "flags.json")
    want = {"flags": [f for f in flags if f not in (os.path.join(HERE, "include"), gen_dir)],
            "cc": os.path.basename(os.path.dirname(os.path.dirname(cc))) + "/" + os.path.basename(cc)}
    for h in sorted(glob.glob(os.path.join(HERE, "include", "*.h"))):
        want[os.path.basename(h)] = sha256(h)
    try:
        with open(stamp) as f:
            same = json.load(f) == want
    except (OSError, ValueError):
        same = False
    if not same:
        for o in glob.glob(os.path.join(obj_dir, "*.o")):
            os.remove(o)
        with open(stamp, "w") as f:
            json.dump(want, f)
    def newest_input(s):  # the source, or a header of gen_dir it includes (gen.py rewrites only what changed)
        t = os.path.getmtime(s)
        with open(s, encoding="utf-8", errors="replace") as f:
            head = f.read(4096)  # (the includes come first)
        for name in re.findall(r'(?m)^#include "([^"]+)"', head):
            h = os.path.join(gen_dir, name)
            if os.path.isfile(h):
                t = max(t, os.path.getmtime(h))
        return t

    todo = []
    for s in srcs:
        o = os.path.join(obj_dir, os.path.basename(s)[:-2] + ".o")
        if not (os.path.exists(o) and os.path.getmtime(o) >= newest_input(s)):
            todo.append((s, o))
    objs = [os.path.join(obj_dir, os.path.basename(s)[:-2] + ".o") for s in srcs]
    if not todo:
        say("  already compiled")
        return objs
    say(f"  {len(todo)} of {len(srcs)} files, {jobs} at a time (this is the long part: minutes)")
    done = 0
    t0 = time.time()

    took = []  # (seconds, file): the slowest files go into builder.log (the ones worth splitting up)

    def one(so):
        s, o = so
        ts = time.time()
        r = subprocess.run([cc] + flags + ["-c", s, "-o", o + ".tmp"], capture_output=True, encoding="utf-8",
                           errors="replace")
        if r.returncode:
            first = next((ln for ln in r.stderr.splitlines() if "error" in ln), r.stderr.strip()[:300])
            raise RuntimeError(f"compiling {os.path.basename(s)} failed: {first}\n{r.stderr[:3000]}")
        os.replace(o + ".tmp", o)
        took.append((time.time() - ts, os.path.basename(s)))

    ex = concurrent.futures.ThreadPoolExecutor(max(1, jobs))
    try:
        for f in concurrent.futures.as_completed([ex.submit(one, so) for so in todo]):
            f.result()
            done += 1
            if done % 4 == 0 or done == len(todo):
                say(f"  {done}/{len(todo)} ({int(time.time() - t0)} s)")
                progress(done / len(todo), f"Compiling it ({done} of {len(todo)} files)")
    finally:  # (on an error, the files not started yet are dropped instead of all being compiled first)
        ex.shutdown(wait=True, cancel_futures=True)
        took.sort(reverse=True)
        log_only("# slowest files: " + ", ".join(f"{n} {t:.0f} s" for t, n in took[:5]))
    return objs


def link(cc, objs, dll, work):
    # linked in the work folder under its own name (a DLL keeps the name it was linked as), then moved into place
    tmp = os.path.join(work, os.path.basename(dll))
    args = ["-shared", "-fuse-ld=lld", "-o", tmp] + objs + [
        os.path.join(HERE, "game_module.def"), os.path.join(HERE, "lib", "libfuseport.dll.a")]
    if not cc.endswith(("mingw32-clang.exe", "mingw32-clang")):
        args.insert(0, "--target=x86_64-w64-mingw32")
    # A response file (the command line could pass Windows' 32767 characters): UTF-8, which clang reads it as, with
    # forward slashes and every argument quoted, which reads the same with the Windows and the GNU quoting rules
    # (no Windows path holds a '"'). clang hands lld its own response file in turn.
    rsp = os.path.join(work, "link.rsp")
    with open(rsp, "w", encoding="utf-8") as f:
        f.write("\n".join('"' + a.replace("\\", "/") + '"' for a in args) + "\n")
    r = subprocess.run([cc, "@" + rsp], capture_output=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise RuntimeError("linking dof.dll failed:\n" + r.stderr[-3000:])
    os.replace(tmp, dll)
    os.remove(rsp)


def assemble(out, game_dir):
    # the edition's own files: its profile (one screen, HUD, 60 fps rules), button prompts for other controllers
    shutil.copy(os.path.join(HERE, "profile.txt"), os.path.join(game_dir, "profile.txt"))
    g = os.path.join(game_dir, "glyphs")
    shutil.rmtree(g, ignore_errors=True)
    if os.path.isdir(os.path.join(HERE, "glyphs")):
        shutil.copytree(os.path.join(HERE, "glyphs"), g)
    # the redrawn font sheets (sharp text; every letter drawn for this edition, nothing of the game's)
    t = os.path.join(game_dir, "text")
    shutil.rmtree(t, ignore_errors=True)
    if os.path.isdir(os.path.join(HERE, "text")):
        shutil.copytree(os.path.join(HERE, "text"), t)
    # the profile's own pictures (the battle's "Teams" prompts, tools/make_prompts.py), from builder\hud
    u = os.path.join(game_dir, "ui")
    shutil.rmtree(u, ignore_errors=True)
    if os.path.isdir(os.path.join(HERE, "hud")):
        shutil.copytree(os.path.join(HERE, "hud"), u)
    for name in os.listdir(os.path.join(HERE, "app")):  # fuseport.exe and its DLLs
        shutil.copy(os.path.join(HERE, "app", name), os.path.join(out, name))
    # this edition's defaults for a new player (the settings menu changes them; a player's own settings stay)
    settings = os.path.join(out, "save", TITLE, "settings.ini")
    if not os.path.exists(settings):
        os.makedirs(os.path.dirname(settings), exist_ok=True)
        with open(settings, "w", encoding="utf-8") as f:
            f.write("fps60=1\noutlines=0\n")


# --- updates: the newest release on GitHub (its zip, checked against the SHA-256 GitHub gives for it) ---------------
REPO = "RichardJames571/fuseport"
KEEP = ("tools", "fuseport")  # the downloaded tools and the built game (with its saves) stay


def version():
    """This release's version (version.txt, written by scripts/build_release.sh from the repository's VERSION file:
    major.minor.patch, e.g. 0.1.0; the GitHub release's tag is the same with a v, e.g. v0.1.0)."""
    try:
        with open(os.path.join(RELEASE, "version.txt"), encoding="utf-8-sig") as f:
            return f.read().strip() or "0"
    except OSError:
        return "0"


def version_key(v):
    """A version as numbers, to compare: "v0.1.0", "0.1.0" and "0.1" all work. Test builds from before version numbers
    were named by date ("20261201"): they count as older than any numbered version."""
    nums = [int(n) for n in re.findall(r"\d+", v)]
    if nums and nums[0] >= 20000000:  # a dated test build
        return (0,)
    nums += [0] * (3 - len(nums))
    return tuple(nums)


def launcher_managed():
    """Whether RecompLauncher installed this release (it starts us with RECOMPLAUNCHER=1, and keeps its recompdata
    folder in the release folder). It installs and updates the game itself, so this release never replaces itself
    then: a self-update would put files under the launcher and break its version tracking."""
    return os.environ.get("RECOMPLAUNCHER") == "1" or os.path.isdir(os.path.join(RELEASE, "recompdata"))


def latest():
    import urllib.request
    req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/releases/latest",
                                 headers={"Accept": "application/vnd.github+json", "User-Agent": "fuseport-builder"})
    with urllib.request.urlopen(req, timeout=15) as r:
        rel = json.load(r)
    for asset in rel.get("assets", []):
        name = asset["name"].lower()  # (fuseport-0.1.0-windows.zip; from 0.1.1 fuseport-v0.1.1-x64-windows.zip)
        if name.endswith(".zip") and "windows" in name and "source" not in name:
            return rel["tag_name"], asset
    raise RuntimeError("the newest release has no Windows zip")


def check_update():
    if launcher_managed():
        say(f"  RecompLauncher keeps this up to date ({version()})")
        return 0
    try:
        tag, _ = latest()
    except Exception as e:
        if "404" in str(e):
            say("  (no releases to check for updates yet)")
        else:
            say(f"  (could not check for updates: {e})")
        return 0
    if version_key(tag) > version_key(version()):
        say(f"  a new version is out: {tag} (you have {version()})")
        return 10
    say(f"  up to date ({version()})")
    return 0


def self_update():
    import urllib.request
    import zipfile
    if launcher_managed():
        say("RecompLauncher installed this copy and keeps it up to date: update it there.")
        return 1
    try:
        tag, asset = latest()
    except Exception as e:
        say(f"Could not reach GitHub: {e}")
        return 1
    say(f"Downloading {tag} ({asset['size'] // 1000000} MB)...")
    # (unpacked inside the release folder, so on its drive: what is put in place is moved, not copied)
    tmp = os.path.join(RELEASE, "update.tmp")
    try:
        shutil.rmtree(tmp, ignore_errors=True)
        if os.path.exists(tmp):  # (left by an earlier update, with a file in it still in use)
            raise RuntimeError(f"the folder {tmp} is left from an earlier update and cannot be removed: delete it (or "
                               "restart the PC) and try again")
        os.makedirs(tmp)
        zpath = os.path.join(tmp, "release.zip")
        req = urllib.request.Request(asset["browser_download_url"], headers={"User-Agent": "fuseport-builder"})
        with urllib.request.urlopen(req, timeout=60) as r, open(zpath, "wb") as f:
            shutil.copyfileobj(r, f, 1 << 20)
        want = (asset.get("digest") or "").removeprefix("sha256:").lower()
        got = sha256(zpath)
        if want and want != got:
            raise RuntimeError(f"the download is damaged (SHA-256 {got}, expected {want})")
        unpacked = os.path.join(tmp, "files")
        with zipfile.ZipFile(zpath) as z:
            z.extractall(unpacked)
        tops = os.listdir(unpacked)
        top = os.path.join(unpacked, tops[0]) if len(tops) == 1 and os.path.isdir(os.path.join(unpacked, tops[0])) \
            else unpacked
        if not os.path.exists(os.path.join(top, "builder", "builder.py")):
            raise RuntimeError("the release zip does not hold a builder folder")
        # the player's last chosen files (FuseportBuilder.exe's builder\last.txt) go along into the new builder folder
        last = os.path.join(RELEASE, "builder", "last.txt")
        if os.path.exists(last):
            shutil.copy(last, os.path.join(top, "builder", "last.txt"))
        # every item being replaced is first renamed aside (into update.tmp\\old), then the new ones are moved in; if
        # anything fails the old ones go back, so a failed update leaves the release as it was
        olddir = os.path.join(tmp, "old")
        os.makedirs(olddir)
        moved = []  # (name, whether it existed before)
        try:
            for name in os.listdir(top):
                if name.lower() in KEEP:
                    continue
                src, dst = os.path.join(top, name), os.path.join(RELEASE, name)
                existed = os.path.exists(dst)
                if existed:  # (a running exe can be renamed, not replaced or deleted)
                    retry(os.rename, dst, os.path.join(olddir, name))
                moved.append((name, existed))
                retry(os.rename, src, dst)
        except Exception:
            for name, existed in reversed(moved):
                dst = os.path.join(RELEASE, name)
                try:
                    if os.path.isdir(dst):
                        shutil.rmtree(dst, ignore_errors=True)
                    elif os.path.exists(dst):
                        os.remove(dst)
                    if existed:
                        os.rename(os.path.join(olddir, name), dst)
                except OSError:
                    pass
            raise
        # the running FuseportBuilder.exe cannot be deleted: it waits as FuseportBuilder.old.exe for the next start
        old_exe = os.path.join(olddir, "FuseportBuilder.exe")
        if os.path.exists(old_exe):
            keep = os.path.join(RELEASE, "FuseportBuilder.old.exe")
            try:
                os.remove(keep)
            except OSError:
                pass
            try:
                os.rename(old_exe, keep)
            except OSError:
                pass
    except Exception as e:
        say(f"The update failed: {e}")
        return 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    say(f"Updated to {tag}. The game is rebuilt next (only what changed).")
    return 0


# --- extras: a texture pack, a save from an emulator ----------------------------------------------------------------
PACK_TITLE = TITLE.upper()  # (packs are made for Azahar, whose folders use the upper case title id)


def pack_dir(out):
    return os.path.join(out, "textures", PACK_TITLE)


def pack_status(out):
    """Exit 0 and the pack's name if a texture pack is installed."""
    d = pack_dir(out)
    n = sum(len([f for f in fs if f.lower().endswith((".png", ".dds"))]) for _, _, fs in os.walk(d)) \
        if os.path.isdir(d) else 0
    if not n:
        say("no texture pack")
        return 1
    name = None
    try:
        with open(os.path.join(d, "pack.json"), encoding="utf-8-sig") as f:
            name = json.load(f).get("name")
    except (OSError, ValueError, AttributeError):
        pass
    say(f"{name or 'a texture pack'} ({n} textures)")
    return 0


def unpack_archive(src, dst):
    """A .rar or .7z unpacked into dst: by Windows' own tar.exe (libarchive reads both), or by 7-Zip if that is
    installed and tar cannot."""
    os.makedirs(dst, exist_ok=True)
    tried = []
    tools = []
    if sys.platform == "win32":
        tools.append([os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "tar.exe"), "-xf", src,
                      "-C", dst])
        for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)")):
            if base:
                tools.append([os.path.join(base, "7-Zip", "7z.exe"), "x", "-y", "-o" + dst, src])
    else:
        tools += [["bsdtar", "-xf", src, "-C", dst], ["7z", "x", "-y", "-o" + dst, src]]
    for cmd in tools:
        if os.path.isabs(cmd[0]) and not os.path.exists(cmd[0]):
            continue
        try:
            r = subprocess.run(cmd, capture_output=True, encoding="utf-8", errors="replace")
        except OSError as e:
            tried.append(f"{os.path.basename(cmd[0])}: {e}")
            continue
        if r.returncode == 0 and os.listdir(dst):
            return
        tried.append(f"{os.path.basename(cmd[0])}: {(r.stderr or r.stdout).strip()[:300]}")
        shutil.rmtree(dst, ignore_errors=True)
        os.makedirs(dst, exist_ok=True)
    for t in tried:
        log_only("# unpacking: " + t)
    raise RuntimeError("could not unpack it (install 7-Zip from 7-zip.org and try again, or unpack it yourself and "
                       "choose the folder)")


def add_pack(src, out):
    """Installs a texture pack (its .zip, .rar or .7z as downloaded, or its folder) into fuseport\\textures\\<title>: the folder in
    it that holds the textures (the one with pack.json, or with the most tex1_ pictures), in place of any pack there."""
    import zipfile
    src = os.path.abspath(src)
    tmp = os.path.join(out, "textures", "unpack.tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    try:
        if os.path.isfile(src):
            say("Unpacking the pack (a big pack takes a few minutes)...")
            if zipfile.is_zipfile(src):
                with zipfile.ZipFile(src) as z:
                    z.extractall(tmp)
            else:
                unpack_archive(src, tmp)
            root = tmp
        elif os.path.isdir(src):
            root = src
        else:
            raise RuntimeError(f"not found: {src}")
        best, best_n = None, 0
        for d, _, fs in os.walk(root):
            if "pack.json" in fs:
                best = d
                break
            n = len([f for f in fs if f.lower().startswith("tex1_") and f.lower().endswith((".png", ".dds"))])
            if n > best_n:
                best, best_n = d, n
        if not best:
            raise RuntimeError("no textures found in it (a pack has pictures named tex1_...)")
        dst = pack_dir(out)

        def within(a, b):
            a, b = os.path.normcase(os.path.realpath(a)), os.path.normcase(os.path.realpath(b))
            return a == b or a.startswith(b.rstrip(os.sep) + os.sep)
        if within(best, dst) and within(dst, best):  # (the installed pack itself, chosen again)
            say("That is the texture pack already installed: nothing to do.")
            return pack_status(out)
        if within(best, dst) or within(dst, best):  # (removing the old pack would take the new one with it)
            raise RuntimeError(f"it is inside the installed pack's folder ({dst}), or holds it: move it elsewhere first")
        if os.path.exists(dst):  # (a pack is gigabytes, and can be downloaded again: replaced, not kept)
            say("Removing the pack that was there...")
            shutil.rmtree(dst)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if best.startswith(tmp):
            retry(os.rename, best, dst)
        else:
            say("Copying the pack...")
            shutil.copytree(best, dst)
    except Exception as e:
        say(f"The pack was not added: {e}")
        return 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    say("Texture pack added: turn it on or off in the game's settings (Graphics, or F4).")
    return pack_status(out)


SAVE_FILES = ("character.jprm", "game.jprm", "network.jprm", "system.jprm")
SAVE_FORMAT = struct.pack("<4I", 0x40000, 1, 4, 1)  # (what the game asks for when it formats its save)


def find_saves():
    """The emulators' save folders for this game on this PC (Azahar, Citra, Lime3DS), one per line."""
    roots = []
    for env in ("APPDATA", "LOCALAPPDATA"):
        base = os.environ.get(env)
        if base:
            roots += [os.path.join(base, n) for n in ("Azahar", "Citra", "Lime3DS", "Lime3DS-Next", "citra-emu")]
    home = os.path.expanduser("~")
    roots += [os.path.join(home, p) for p in (".local/share/azahar-emu", ".local/share/citra-emu", "Documents/Azahar")]
    found = []
    for r in roots:
        for d in glob.glob(os.path.join(glob.escape(r), "**", "title", "00040000", TITLE[8:], "data", "*"), recursive=True):
            if os.path.isdir(d) and any(os.path.exists(os.path.join(d, n)) for n in SAVE_FILES):
                found.append(d)
    for d in found:
        print(d)
    return 0 if found else 1


def import_save(src, out):
    """Copies a save (a folder holding the game's .jprm files, as an emulator keeps it) into fuseport's save folder;
    the save that was there is copied aside first."""
    src = os.path.abspath(src)
    if os.path.isfile(src):
        src = os.path.dirname(src)
    def saves_in(d):
        return [n for n in os.listdir(d) if n.lower().endswith(".jprm")] if os.path.isdir(d) else []
    files = saves_in(src)
    if not files and os.path.isdir(src):  # (an emulator's data folder: the save is in the folder in it, 00000001)
        for sub in sorted(os.listdir(src)):
            if saves_in(os.path.join(src, sub)):
                src = os.path.join(src, sub)
                files = saves_in(src)
                break
    if not files:
        say("No save there: choose the folder that holds the game's .jprm files.")
        return 1
    root = os.path.join(out, "save", TITLE)
    dst = os.path.join(root, "savedata")
    if os.path.isdir(dst) and os.path.samefile(src, dst):
        say("That is fuseport's own save folder: nothing to import.")
        return 1
    if os.path.isdir(dst) and os.listdir(dst):
        bak = os.path.join(root, "backup-" + time.strftime("%Y%m%d-%H%M%S"))
        shutil.copytree(dst, bak)
        say(f"Your current save is backed up in {bak}")
        # (the imported save replaces the whole one: a .jprm file only the old save had would be mixed into it.
        # Removed only once the backup above holds it)
        keep = {n.lower() for n in files}
        for n in saves_in(dst):
            if n.lower() not in keep:
                os.remove(os.path.join(dst, n))
    os.makedirs(dst, exist_ok=True)
    for n in files:
        shutil.copy2(os.path.join(src, n), os.path.join(dst, n))
    fmt = os.path.join(root, "savedata.format")
    if not os.path.exists(fmt):
        with open(fmt, "wb") as f:
            f.write(SAVE_FORMAT)
    say(f"Save imported ({len(files)} files).")
    return 0


def build_stamp():
    files = [os.path.join(HERE, n) for n in ("builder.py", "dispatched.txt", "profile.txt", "game_module.def",
                                              os.path.join("include", "cpu.h"), os.path.join("lib", "libfuseport.dll.a"))]
    files += sorted(set(glob.glob(os.path.join(HERE, "include", "*.h"))) - set(files))  # (every header shipped)
    files += sorted(glob.glob(os.path.join(HERE, "app", "*")))
    return {"version": version(),
            "files": {os.path.relpath(f, HERE).replace("\\", "/"): sha256(f) if os.path.isfile(f) else None
                      for f in files}}


def is_current(out):
    try:
        with open(os.path.join(out, "build", "built.json")) as f:
            stamp = json.load(f)
        return stamp == build_stamp() and os.path.exists(os.path.join(out, GAME + ".dll")) and \
            extracted(os.path.join(out, "games", GAME))
    except (OSError, ValueError):
        return False


def log_summary(t0, result):
    if _step_at[0]:
        STEP_TIMES.append((_step_at[0], time.time() - _step_at[1]))
        _step_at[0] = None
    parts = ", ".join(f"{name}: {secs:.0f} s" for name, secs in STEP_TIMES)
    log_only(f"# build {result} after {time.time() - t0:.0f} s ({parts})")


def main():
    ap = argparse.ArgumentParser(description="Build fuseport from your own Dragon Ball Fusions dump")
    ap.add_argument("--base", help="the game: a decrypted .3ds / .cci (or .cia)")
    ap.add_argument("--probe", help="a game file: prints merged, base, encrypted or unknown (whether it has the update)")
    ap.add_argument("--key", action="append", default=[],
                    help="a key file for an encrypted dump (boot9.bin or aes_keys.txt), kept in <out>\\keys")
    ap.add_argument("--update", help="the 2.2.0 update: a decrypted .cia (left out: a game file with the update in it)")
    ap.add_argument("--check-update", action="store_true", help="only say whether a newer release exists (exit 10 if so)")
    ap.add_argument("--self-update", action="store_true", help="install the newest release over this one")
    ap.add_argument("--status", action="store_true", help="only say whether the game is built and current (exit 0 if so)")
    ap.add_argument("--add-pack", metavar="ZIP_OR_FOLDER", help="install a texture pack")
    ap.add_argument("--pack-status", action="store_true", help="say whether a texture pack is installed (exit 0 if so)")
    ap.add_argument("--find-saves", action="store_true", help="list the emulators' saves of the game on this PC")
    ap.add_argument("--import-save", metavar="FOLDER", help="copy a save (a folder of .jprm files) into the game")
    ap.add_argument("--out", default=os.path.join(RELEASE, "fuseport"), help="where the game goes")
    ap.add_argument("--tools", default=os.path.join(RELEASE, "tools"), help="where llvm-mingw is")
    ap.add_argument("--cc", help="the compiler (x86_64-w64-mingw32-clang.exe); found in --tools if not given")
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--prepare", action="store_true",
                    help="RecompLauncher's setup step: no questions, progress lines, nothing done if already built")
    a = ap.parse_args()
    if a.check_update:
        return check_update()
    if a.self_update:
        return self_update()
    if a.probe:
        print(probe(a.probe), flush=True)
        return 0
    out = os.path.abspath(a.out)
    KEYS[0] = os.path.join(out, "keys")
    if a.find_saves:
        return find_saves()
    if a.pack_status:
        return pack_status(out)
    if a.add_pack:
        return add_pack(a.add_pack, out)
    if a.import_save:
        return import_save(a.import_save, out)
    if a.status:
        return 0 if is_current(out) else 1
    if a.prepare:
        PROGRESS[0] = True
        if not a.base:
            # (built again without the copy, from what the last build extracted: the launcher leaves out the game's
            # argument then, and the update alone is no use)
            a.update = None
        if is_current(out) and same_dump(os.path.join(out, "build"), a.base, a.update):
            say("The game is already built from this copy and this release.")
            print("progress 1 Already built", flush=True)
            return 0
    for p, what in ((a.base, "game"), (a.update, "update")):  # (before anything is undone: a wrong path changes nothing)
        if p and not os.path.isfile(p):
            say(f"\nBUILD FAILED: the {what} file is not there: {p}")
            if a.prepare:
                say(f"Setup failed: the {what} file is not there: {p}")
            return 1
    try:
        os.remove(os.path.join(out, "build", "built.json"))  # (until this build is through)
    except OSError:
        pass
    work = os.path.join(out, "build")
    game_dir = os.path.join(out, "games", GAME)
    os.makedirs(work, exist_ok=True)
    t0 = time.time()
    log_only(f"\n# ---- build {time.strftime('%Y-%m-%d %H:%M:%S')}")
    log_only(pc_basics())
    log_only(f"# {a.jobs} compiles at a time; dump given: {bool(a.base)}")
    try:
        step(1, 5, "Reading your dump")
        for k in a.key:
            add_key(os.path.abspath(k))
        if a.update and not a.base:
            raise RuntimeError("give the game (--base) with its update (--update)")
        extract(a.base and os.path.abspath(a.base), a.update and os.path.abspath(a.update), game_dir, work)
        step(2, 5, "Translating the game's code to C")
        translate(game_dir, os.path.join(work, "gen"))
        step(3, 5, "Compiling it")
        cc = clang_path(os.path.abspath(a.tools), a.cc and os.path.abspath(a.cc))
        log_only(f"# compiler: {tool_version(cc)}")
        objs = compile_all(cc, os.path.join(work, "gen"), os.path.join(work, "obj"), a.jobs)
        step(4, 5, "Linking dof.dll")
        link(cc, objs, os.path.join(out, GAME + ".dll"), work)
        step(5, 5, "Putting the game folder together")
        assemble(out, game_dir)
        with open(os.path.join(work, "built.json"), "w") as f:
            json.dump(build_stamp(), f)
    except PermissionError as e:
        say(f"\nBUILD FAILED: a file is in use ({e.filename}): close fuseport if it is running, and try again")
        log_summary(t0, "failed")
        return 1
    except Exception as e:
        say(f"\nBUILD FAILED: {e}")
        import traceback
        log_only("# " + traceback.format_exc().replace("\n", "\n# "))
        log_summary(t0, "failed")
        if PROGRESS[0]:  # (the launcher shows the last lines: the reason, in one line, goes last)
            say("Setup failed: " + (str(e).splitlines() or ["unknown error"])[0])
        return 1
    log_summary(t0, "done")
    if PROGRESS[0]:
        print("progress 1 Built", flush=True)
    say(f"\nDone in {int(time.time() - t0) // 60} min. The game is in {out}: start fuseport.exe.")
    say("(The build folder in it can be deleted to save space; keeping it makes the next build faster.)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
