"""Builds fuseport (Dragon Ball Fusions, single-screen edition) from the player's own dump, on the player's PC.

Run by FuseportBuilder.exe with the bundled Python (on Linux by FuseportBuilder in the AppImage, with the Python in
the AppImage or the system's python3); can also be run by hand:

    python builder.py --base <game .3ds/.cci> --update <update .cia> [--out <folder>] [--jobs N]
        (the US or the European release; the game and its 2.2.0 update from the same one)
    python builder.py --add-languages <the European release's 2.2.0 update .cia>   (French, German, Italian, Spanish)
    python builder.py --add-japanese <the Japanese game .3ds/.cci/.cia>   (what the US release changed in signs and sounds)

(The bundled Python is the embeddable one: its python312._pth turns on isolated mode, so neither this script's
folder nor the current one is on sys.path and PYTHON* variables are ignored; this script imports only the standard
library and puts 3dsrecomp's tools on sys.path itself, see run_tool. FuseportBuilder.exe runs it with -X utf8.)

Steps: the dump's code and files are extracted (the update's code, the base game's RomFS), the code is translated to
C (3dsrecomp's recompiler), the C is compiled into dof.dll with the downloaded clang (llvm-mingw; on Linux into dof.so
with Zig's clang), and the game folder is put together next to fuseport.exe (fuseport on Linux), with this edition's
profile (one screen, HUD, 60 fps rules) and button prompts.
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

if sys.version_info < (3, 9):
    print(f"BUILD FAILED: the builder needs Python 3.9 or newer (this is {sys.version.split()[0]})", flush=True)
    sys.exit(1)

HERE = os.path.dirname(os.path.abspath(__file__))  # the release's builder\ folder
RELEASE = os.path.dirname(HERE)
LINUX = sys.platform.startswith("linux")
# where the builder writes (builder.log, the tools, the game): the release folder on Windows. On Linux the release's
# files may be inside the AppImage, which cannot be written to: FuseportBuilder passes the folder the AppImage is in
# as FUSEPORT_HOME (the same layout as on Windows, with the AppImage in place of FuseportBuilder.exe)
HOME = os.path.abspath(os.environ.get("FUSEPORT_HOME") or RELEASE)
MODULE = "dof.so" if LINUX else "dof.dll"  # the game's code, built on the player's PC
APP_EXE = "fuseport.sh" if LINUX else "fuseport.exe"  # what the player starts (on Linux a script: see assemble)
# 3dsrecomp's tools, patched for fuseport, as laid out by scripts/build_release.sh: builder\recomp\tools\extract.py and
# ctrcrypto.py (which extract.py imports by plain name), and the recompiler package builder\recomp\tools\recomp\
# (run as the module tools.recomp.gen, so builder\recomp\tools\__init__.py makes tools a package)
RECOMP = os.path.join(HERE, "recomp")
TITLE = "00040000001aa900"  # Dragon Ball Fusions (USA)
TITLE_EU = "00040000001aaa00"  # the European release: the same game with its own code and all five languages in it
# the releases the game can be built from: what players call them, and the folder of builder\ with the profile and the
# hooked functions of each (the European ones are made from the US ones by 3dsrecomp's tools/region/port_profile.py when
# a release is made: that needs both games, which no player has)
RELEASES = {TITLE: ("US", ""), TITLE_EU: ("European", "eur")}
GAME = "dof"


def private(msg):
    """The text with the player's own folder names taken out (players share builder.log when they report a
    problem): their user folder becomes %USERPROFILE% (~ on Linux)."""
    home = os.path.expanduser("~")
    if len(home) > 3:
        for h in {home, home.replace("\\", "/")}:
            msg = msg.replace(h, "~" if LINUX else "%USERPROFILE%")
    return msg


def log_only(msg):
    """A line for builder.log alone (timings and the PC's basics: for finding what to make faster or more robust;
    it stays on this PC)."""
    try:
        with open(os.path.join(HOME, "builder.log"), "a", encoding="utf-8") as f:
            f.write(private(msg) + "\n")
    except OSError:
        pass


SAID = [""]  # (the last line said: the reason, when something fails)


def say(msg):
    SAID[0] = msg
    print(msg, flush=True)
    log_only(msg)  # (also in builder.log next to FuseportBuilder.exe or the AppImage, for help when something goes wrong)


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
        free = shutil.disk_usage(HOME).free // 1000000000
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
        where += [os.path.join(d, "sysdata", name) for d in linux_emu_dirs()]
        for p in where:
            if os.path.isfile(p):
                args += [flag, p]
                break
    return args


def linux_emu_dirs():
    """The emulators' user folders on Linux that extract.py does not look in itself: the Flatpak ones (Flathub's
    Azahar, Lime3DS and Citra, which the Steam Deck's Discover installs) and Lime3DS's own. Empty elsewhere."""
    if not LINUX:
        return []
    home = os.path.expanduser("~")
    return [os.path.join(home, p) for p in (
        ".var/app/org.azahar_emu.Azahar/data/azahar-emu", ".var/app/io.github.lime3ds.Lime3DS/data/lime3ds-emu",
        ".var/app/org.citra_emu.citra/data/citra-emu", ".local/share/lime3ds-emu")]


BOOT9_SHA = "7331f7edece3dd33 f2ab4bd0b3a5d607 229fd19212c10b73 4cedcaf78c1a7b98"


def is_seeddb(path, size):
    """A seeddb.bin: how many seeds there are, then 32 bytes for each, of which the last 8 are zero."""
    if size < 0x30 or size % 0x10:
        return False
    with open(path, "rb") as f:
        head = f.read(0x30)
    n = int.from_bytes(head[0:4], "little")
    return 0 < n <= (size - 0x10) // 0x20 and not any(head[4:0x10]) and not any(head[0x28:0x30]) and \
        head[0x16:0x18] == b"\4\0"  # (the first one's title id, 0004...)


def add_key(path):
    """Keeps a key file the player chose (their own console's boot9.bin, an aes_keys.txt or a seeddb.bin) in
    fuseport\\keys for decrypting their dump. Only these are taken, told apart by their contents, not their names."""
    size = os.path.getsize(path)
    if size in (0x10000, 0x8000):
        with open(path, "rb") as f:  # (the protected half, the second of a whole dump: the same on every 3DS)
            half = f.read()[-0x8000:]
        if hashlib.sha256(half).hexdigest() != BOOT9_SHA.replace(" ", ""):
            raise WrongFile(f"{os.path.basename(path)} has the size of a boot9.bin but is not one (or a bad dump of it)")
        name = "boot9.bin"
    elif is_seeddb(path, size):
        name = "seeddb.bin"
    else:
        with open(path, "rb") as f:
            head = f.read(1 << 16).decode("utf-8", "replace")
        if not re.search(r"(?im)^\s*(slot0x[0-9a-f]{2}key[xyn]|common\d)\s*=\s*[0-9a-f]{32}", head):
            raise WrongFile(f"{os.path.basename(path)} is not a boot9.bin (64 KiB), an aes_keys.txt or a seeddb.bin")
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
        encrypted_error(e, path, what)


def encrypted_error(e, path, what):
    """e, from reading path, said in plain words where it is about the keys of an encrypted file; else e itself."""
    if "seed crypto" in str(e) or "seed given" in str(e) or "not a seeddb" in str(e):
        # (a digital copy whose content is also locked with a seed, as titles bought before their release are)
        log_only(f"# {e}")
        print("need-key: seeddb.bin", flush=True)
        had = "The seeddb.bin there has no seed for this title. " if "--seeddb" in key_args() and "seed crypto" in str(e) \
            else "What is missing is the seed. " if "seed crypto" in str(e) else "The seed there does not fit it. "
        raise RuntimeError(
            f"the {what} file is still encrypted, with a seed as well as the console's keys "
            f"({os.path.basename(path)}). " + had + "Choose the seeddb.bin of the 3DS the game is installed on (GodMode9 "
            "makes it: \"Build support files\", then gm9/out/seeddb.bin on the SD card), or put it next to the "
            "file. Or use a decrypted dump (GodMode9: open the file, \"Decrypt file\").") from None
    if "needs KeyX" not in str(e) and "aes_keys" not in str(e):
        raise e
    log_only(f"# {e}")
    key = "boot9.bin" if "--boot9" in str(e) else "aes_keys.txt"
    print(f"need-key: {key}", flush=True)  # (FuseportBuilder.exe then offers to choose it)
    how = ("your own 3DS's boot9.bin (GodMode9 saves it from the [M:] drive)" if key == "boot9.bin" else
           "an aes_keys.txt with your own 3DS's keys (the one Azahar or Citra use)")
    raise RuntimeError(
        f"the {what} file is still encrypted ({os.path.basename(path)}). The builder can decrypt it with {how}: "
        f"choose it, or put it next to the file. Or use a decrypted dump (GodMode9: open the file, \"Decrypt "
        f"file\").") from None


class WrongFile(RuntimeError):
    """The file the player chose is not the one asked for (not a full disk or a file in use: choosing another helps).
    which: the launcher's name of that file ("game" or "update"), where it is one of the two."""

    def __init__(self, msg, which=None):
        super().__init__(msg)
        self.which = which


def identify(path):
    """(title id, product code) of a 3DS file, from the parts that are readable in an encrypted one too: the NCCH header
    of a .3ds / .cci, a .cia's TMD (and its content's header, if that is not encrypted). Empty where not known."""
    def u32(b, o):
        return int.from_bytes(b[o:o + 4], "little")

    def align(n):
        return (n + 63) & ~63
    title = product = ""
    try:
        with open(path, "rb") as f:
            head = f.read(0x200)
            off = 0
            if u32(head, 0) == 0x2020:
                tmd = align(0x2020) + align(u32(head, 8)) + align(u32(head, 12))
                f.seek(tmd)
                t = f.read(0x400)
                kind = int.from_bytes(t[0:4], "big") - 0x10000  # (of its signature, which comes first)
                if 0 <= kind < 6:
                    sig = (0x240, 0x140, 0x80)[kind % 3]
                    title = t[sig + 0x4C:sig + 0x54].hex()
                off = tmd + align(u32(head, 16))
            elif head[0x100:0x104] == b"NCSD":
                off = u32(head, 0x120) * 0x200
            f.seek(off)
            nh = f.read(0x200)
            if nh[0x100:0x104] == b"NCCH":
                title = title or "%016x" % int.from_bytes(nh[0x118:0x120], "little")
                product = nh[0x150:0x160].rstrip(b"\0").decode("ascii", "replace")
    except OSError:
        pass
    return title, product


def main_title(title):
    """The game's title id, also from its update's."""
    return "00040000" + title[8:] if title.startswith("0004000e") else title


JAPANESE = ("choose the US or the European game and its 2.2.0 update. (Your Japanese copy is still of use next to it: add it "
            "under \"Original signs\", in RecompLauncher under Add-ons, for the signs and sounds the other releases changed)")


def check_release(game, update):
    """Refuses files the game cannot be built from, in plain words. game, update: (title id, product code) each, empty
    where not known (an encrypted file: asked again once it is extracted), update None without one."""
    for ident, what in ((game, "game"), (update, "update")):
        if not ident or not ident[0]:
            continue
        title, product = ident
        if re.search(r"-BDLJ$", product):
            raise WrongFile(f"the {what} file is the Japanese release, which fuseport cannot be built from: " + JAPANESE,
                            what)
        if main_title(title) not in RELEASES and what == "update":
            raise WrongFile("the update file is for another game, not for the US or the European Dragon Ball Fusions (its "
                            f"title is {title.upper()}): choose the 2.2.0 update (.cia) of your game. If it is the Japanese "
                            "one: " + JAPANESE, what)
        if main_title(title) not in RELEASES:
            raise WrongFile(f"the {what} file is not the US or the European release of Dragon Ball Fusions (its title is "
                            f"{title.upper()}). If it is the Japanese one: " + JAPANESE, what)
    if game and update and game[0] and update[0] and main_title(game[0]) != main_title(update[0]):
        g, u = (RELEASES[main_title(t[0])][0] for t in (game, update))
        raise WrongFile(f"the game is the {g} release and the update the {u} one: choose the {g} release's 2.2.0 update "
                        "(.cia)" + ("" if g == "European" else ". (The European update adds languages to a US game: "
                                    "add it under \"Languages\", in RecompLauncher under Add-ons)"), "update")


def look(path, what):
    """(kind, offset of its NCCH, the NCCH header) of a 3DS file, from its headers alone: kind "cia", "ncsd" or
    "ncch". Refuses what is not a 3DS file, or a cut off one. The header is None where a CIA's content is encrypted."""
    def u32(b, o):
        return int.from_bytes(b[o:o + 4], "little")

    def align(n):
        return (n + 63) & ~63
    name = os.path.basename(path)
    choose = "the 2.2.0 update (.cia)" if what == "update" else "the game (.3ds or .cci)"
    cut = WrongFile(f"the {what} file ({name}) is not whole (it is cut off or damaged): copy it again from your SD card, "
                    "or dump it again", what)
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        head = f.read(0x200)
        if u32(head, 0) == 0x2020:
            kind = "cia"
            tmd = align(0x2020) + align(u32(head, 8)) + align(u32(head, 12))
            off = tmd + align(u32(head, 16))
            f.seek(tmd)
            t = f.read(0x240 + 0xC4 + 64 * 36 + 0x30)  # (the longest signature comes first)
            sig = {0: 0x240, 1: 0x140, 2: 0x80}.get((int.from_bytes(t[0:4], "big") - 0x10000) % 3)
            # (the first content's size, from the TMD: that is the program, which is all that is read)
            need = off + int.from_bytes(t[sig + 0xC4 + 64 * 36 + 8:][:8], "big")
            if len(t) < sig + 0xC4 + 64 * 36 + 0x10 or size < max(need, off + 0x200):
                raise cut
        elif head[0x100:0x104] == b"NCSD":
            kind = "ncsd"
            off = u32(head, 0x120) * 0x200
            if size < off + max(u32(head, 0x124) * 0x200, 0x200):
                raise cut
        elif head[0x100:0x104] == b"NCCH":
            kind, off = "ncch", 0
        elif head[:4] == b"Z3DS":  # (.zcci, .zcia, .zcxi: an emulator's own compressed form)
            raise WrongFile(f"the {what} file ({name}) is compressed, which the builder cannot read: decompress it first, with "
                            f"the emulator that compressed it (Azahar can), then choose {choose}", what)
        else:
            raise WrongFile(f"the {what} file ({name}) is not a 3DS file: choose {choose}. If it is inside a .zip, .rar "
                            "or .7z, unpack it first", what)
        f.seek(off)
        nh = f.read(0x200)
    if nh[0x100:0x104] != b"NCCH":
        if kind == "cia":
            return kind, off, None
        raise cut
    if size < off + u32(nh, 0x104) * 0x200:
        raise cut
    return kind, off, nh


def exheader_start(path, what, kind, off, nh):
    """The first bytes of a file's extended header, decrypted if it has to be: an encrypted file that cannot be read is
    said now. None where nothing can be told (left to the extraction)."""
    if nh is not None and nh[0x18F] & 4:  # (NoCrypto)
        with open(path, "rb") as f:
            f.seek(off + 0x200)
            return f.read(0x20)
    old_path = list(sys.path)
    sys.path[:0] = [os.path.join(RECOMP, "tools")]
    try:
        import ctrcrypto
        found = ctrcrypto.find_key_files(os.path.dirname(os.path.abspath(path)))  # (as extract.py looks for them)
        args = key_args()
        given = dict(zip(args[::2], args[1::2]))
        keys = ctrcrypto.Keys(*(given.get(flag) or found.get(n) for flag, n in
                                (("--boot9", "boot9.bin"), ("--keys", "aes_keys.txt"), ("--seeddb", "seeddb.bin"))))
        with open(path, "rb") as f:
            if kind == "cia":
                src = ctrcrypto.open_cia(f, keys)
                nh = src.read(0x200)
                if nh[0x100:0x104] != b"NCCH":
                    raise WrongFile(f"the {what} file ({os.path.basename(path)}) could not be decrypted: the keys do not "
                                    "fit it, or the file is damaged", what)
            else:
                src = ctrcrypto.FileSlice(f, off, int.from_bytes(nh[0x104:0x108], "little") * 0x200)
            if not nh[0x18F] & 4:
                src = ctrcrypto.NcchContent(src, keys)
            src.seek(0x200)
            return src.read(0x20)
    except SystemExit as e:  # (ctrcrypto's answer for a missing key: sys.exit('message'))
        encrypted_error(RuntimeError(f"extract.py: {e.code}"), path, what)
    except (RuntimeError, OSError):
        raise
    except Exception as e:  # (anything unforeseen is not a reason to refuse here: the extraction has the last word)
        log_only(f"# the {what} file was not checked further: {type(e).__name__}: {e}")
        return None
    finally:
        sys.path[:] = old_path


def check_files(base, update, readable=True):
    """The game and update files, looked at before anything is unpacked or changed (a moment: headers only). Raises with
    what is wrong and what to do. readable=False: encrypted files are not tried with the keys."""
    files = [(p, what) for p, what in ((base, "game"), (update, "update")) if p]
    for p, what in files:
        if not os.path.isfile(p):
            raise WrongFile(f"the {what} file is not there: {p}. Choose it again (was it moved, or its drive unplugged?)",
                            what)
    if base and update and os.path.samefile(base, update):
        raise WrongFile("the same file was chosen as the game and as the update: choose the .3ds / .cci as the game "
                        "and its 2.2.0 update .cia as the update", "update")
    looked = {what: look(p, what) for p, what in files}
    ids = {what: identify(p) for p, what in files}
    check_release(ids.get("game"), ids.get("update"))
    game, upd = (ids.get(w, ("", ""))[0] for w in ("game", "update"))
    if game.startswith("0004000e"):
        if upd.startswith("00040000"):
            raise WrongFile("the game and the update were swapped: choose the .3ds / .cci first, then the update .cia",
                            "game")
        raise WrongFile("the game file is the 2.2.0 update, not the game: choose the .3ds / .cci as the game", "game")
    if upd.startswith("00040000"):
        raise WrongFile("the update file is the game itself, not its 2.2.0 update: choose the 2.2.0 update (.cia) as the "
                        "update (or leave it out, if your game file has 2.2.0 in it)", "update")
    if readable:
        for p, what in files:
            ex = exheader_start(p, what, *looked[what])
            # (the European update's version, told from its code's size as after the extraction: check_eu_version)
            if ex and what == "update" and upd == EU_UPDATE and int.from_bytes(ex[0x18:0x1C], "little") != EU_TEXT_SIZE:
                raise WrongFile("that is another version of the European update: the 2.2.0 one (v1040) is needed",
                                "update")


TITLE_NOW = [None]  # (the release of the game file given, when it is known: set by main())


def title_now(out):
    """The release fuseport\\ is, or is about to be, built from: its saves and textures are in folders of that name."""
    if TITLE_NOW[0]:
        return TITLE_NOW[0]
    try:
        t = title_of(os.path.join(out, "games", GAME, "exheader.bin"))
    except OSError:
        return TITLE
    return t if t in RELEASES else TITLE


def own_file(title, name):
    """A file of builder\\ that each release has its own of (profile.txt, dispatched.txt)."""
    return os.path.join(HERE, RELEASES[title][1], name)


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


def product_of(d):
    return (read_json(os.path.join(d, "info.json")) or {}).get("product_code", "")


def check_eu_version(title, d):
    """The European profile is for the 2.2.0 code: another version's (extracted in d) is refused."""
    text = ((read_json(os.path.join(d, "info.json")) or {}).get("text") or {}).get("size")
    if title == TITLE_EU and text != EU_TEXT_SIZE:
        raise WrongFile("that is another version of the European update: the 2.2.0 one (v1040) is needed", "update")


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
            say(f"  already extracted (delete {os.path.join('fuseport', 'games', GAME)} to extract again)")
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
    check_release(identify(base), update and identify(update))  # (a moment, before the long reading)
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
    ids = [(title_of(os.path.join(d, "exheader.bin")), product_of(d)) for d in (bas, upd)]
    if ids[0][0].startswith("0004000e"):
        raise RuntimeError(update_is_game)
    check_release(*ids)
    check_eu_version(ids[0][0], upd)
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


def release_name(ident):
    title, product = ident
    if product.endswith("-BDLJ"):
        return "Japanese"
    t = main_title(title)
    return RELEASES[t][0] if t in RELEASES else "other"


def extract_merged(base, bas, game_dir, stamp):
    """A game file with the 2.2.0 update already in it (its code and its RomFS with the update's DOF_patch.cpk next
    to DOF.cpk), given without a separate update: the game's own files stand in for both. The game reads the update's
    archive as a RomFS of its own and looks DOF_patch.cpk up by name, so the same image serves as both (a hard link,
    no second copy)."""
    t = title_of(os.path.join(bas, "exheader.bin"))
    check_release((t, product_of(bas)), None)
    romfs = os.path.join(bas, "romfs.bin")
    if not os.path.exists(romfs):
        raise RuntimeError("the game file has no RomFS (is it the update? choose the .3ds / .cci as the game)")
    names = romfs_names(romfs)
    log_only(f"# dump: game {os.path.getsize(base) // 1000000} MB, no separate update; RomFS: {', '.join(names[:8])}")
    if "DOF_patch.cpk" not in names:
        shutil.rmtree(bas, ignore_errors=True)  # (the ~1 GB extraction is no use without the update)
        raise RuntimeError("this game file is version 1.0 (no 2.2.0 update in it): also choose its 2.2.0 update (.cia)")
    check_eu_version(t, bas)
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
    dispatched = own_file(title_of(os.path.join(game_dir, "exheader.bin")), "dispatched.txt")
    want = {"code": sha256(os.path.join(game_dir, "code.bin")), "dispatched": sha256(dispatched),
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
    run_tool("tools.recomp.gen", [game_dir, gen_dir, "--dispatched", dispatched], module=True)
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
    if LINUX:
        # Zig (its clang, with the C headers it brings: one download that works on any distribution, the Steam Deck
        # too, where there is no compiler); the newest first, if an older one was left there
        for d in sorted(glob.glob(os.path.join(tools, "zig-*")), reverse=True):
            if os.path.isfile(os.path.join(d, "zig")):
                return os.path.join(d, "zig")
        p = os.environ.get("FUSEPORT_CC")
        if p:
            return p
        raise RuntimeError("no compiler: the tools folder has no Zig (run the builder, which fetches it)")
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


def is_zig(cc):
    return os.path.basename(cc) in ("zig", "zig.exe")


def cc_cmd(cc, work):
    """The compiler's command: Zig's clang is "zig cc", with its cache in the work folder (not the player's home)."""
    if is_zig(cc):
        os.environ["ZIG_GLOBAL_CACHE_DIR"] = os.environ["ZIG_LOCAL_CACHE_DIR"] = os.path.join(work, "zig-cache")
        return [cc, "cc"]
    return [cc]


def compile_all(cc, gen_dir, obj_dir, jobs):
    srcs = sorted(glob.glob(os.path.join(gen_dir, "*.c")))
    flags = ["-O2", "-w", "-ffp-contract=off", "-fno-strict-aliasing", "-std=gnu11", "-DRECOMP_GAME_MODULE",
             "-I", os.path.join(HERE, "include"), "-I", gen_dir]
    if LINUX:
        # position-independent code for a shared object, for any x86-64 CPU (Zig would otherwise build for this PC's
        # own CPU); Zig's clang adds no sanitizer checks then either
        flags = (["-target", "x86_64-linux-gnu"] if is_zig(cc) else []) + ["-fPIC", "-fno-sanitize=all"] + flags
    elif not cc.endswith(("mingw32-clang.exe", "mingw32-clang")):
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

    cmd = cc_cmd(cc, os.path.dirname(obj_dir))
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
        r = subprocess.run(cmd + flags + ["-c", s, "-o", o + ".tmp"], capture_output=True, encoding="utf-8",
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
    if LINUX:
        # a shared object that needs nothing but the runtime's symbols, which the fuseport executable exports
        # (-rdynamic) and the dynamic loader finds there when the executable loads it: no C library of its own, so it
        # does not depend on this PC's glibc either
        args = (["-target", "x86_64-linux-gnu"] if is_zig(cc) else []) + [
            "-shared", "-nostdlib", "-Wl,--allow-shlib-undefined", "-Wl,-z,undefs", "-o", tmp] + objs
    else:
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
    r = subprocess.run(cc_cmd(cc, work) + ["@" + rsp], capture_output=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise RuntimeError(f"linking {MODULE} failed:\n" + r.stderr[-3000:])
    os.replace(tmp, dll)
    os.remove(rsp)
    if is_zig(cc):  # (Zig keeps a copy of every object in its cache: the build folder's obj has them already)
        shutil.rmtree(os.path.join(work, "zig-cache"), ignore_errors=True)


def assemble(out, game_dir):
    # the edition's own files: its profile (one screen, HUD, 60 fps rules), button prompts for other controllers
    title = title_of(os.path.join(game_dir, "exheader.bin"))
    shutil.copy(own_file(title, "profile.txt"), os.path.join(game_dir, "profile.txt"))
    # (recomplauncher.json: which release's settings and saves are the ones in use)
    mark = os.path.join(game_dir, "european.txt")
    if title == TITLE_EU:
        with open(mark, "w", encoding="utf-8") as f:
            f.write("The game here is the European release.\n")
        # (a pack added before its game file could be read, or while the US release was built here: packs fit both)
        us, eu = pack_dir(out, TITLE), pack_dir(out, TITLE_EU)
        if os.path.isdir(us) and not os.path.exists(eu):
            retry(os.rename, us, eu)
    elif os.path.exists(mark):
        os.remove(mark)
        us, eu = pack_dir(out, TITLE), pack_dir(out, TITLE_EU)
        if os.path.isdir(eu) and not os.path.exists(us):
            retry(os.rename, eu, us)
    # this release's version, for the game's "a newer version is out" line (a build without one never asks)
    if os.path.isfile(os.path.join(RELEASE, "version.txt")):
        shutil.copy(os.path.join(RELEASE, "version.txt"), os.path.join(game_dir, "version.txt"))
    # the kinds of draws the game is known to make, so that the first start prepares them ahead (numbers only)
    shutil.copy(os.path.join(HERE, "pipelines.bin"), os.path.join(game_dir, "pipelines.bin"))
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
    for name in os.listdir(os.path.join(HERE, "app")):  # fuseport.exe and its DLLs (Linux: fuseport, lib/, fuseport.sh)
        src = os.path.join(HERE, "app", name)
        if os.path.isdir(src):
            shutil.rmtree(os.path.join(out, name), ignore_errors=True)
            shutil.copytree(src, os.path.join(out, name))
        else:
            shutil.copy(src, os.path.join(out, name))  # (with its mode: the programs stay executable)
    if LINUX:
        linux_launchers(out)
    # this edition's defaults for a new player (the settings menu changes them; a player's own settings stay)
    settings = os.path.join(out, "save", title, "settings.ini")
    if not os.path.exists(settings):
        os.makedirs(os.path.dirname(settings), exist_ok=True)
        with open(settings, "w", encoding="utf-8") as f:
            f.write("fps60=1\noutlines=0\n")


def linux_launchers(out):
    """Linux: fuseport.sh starts the game from its own folder (saves and textures are found from there, as on Windows,
    where the builder starts fuseport.exe in that folder), and fuseport.desktop shows it with its icon in a file
    manager or, copied to ~/.local/share/applications, in the menu. On a Steam Deck, add fuseport.sh to Steam as a
    non-Steam game to play it in Game Mode."""
    for name in ("fuseport", APP_EXE):
        p = os.path.join(out, name)
        if os.path.exists(p):
            os.chmod(p, os.stat(p).st_mode | 0o755)
    icon = os.path.join(out, "fuseport.png")
    with open(os.path.join(out, "fuseport.desktop"), "w", encoding="utf-8") as f:
        # (absolute paths, as a .desktop file needs: written again by every build, so after moving the folder,
        # build once or start fuseport.sh itself)
        f.write("[Desktop Entry]\nType=Application\nName=fuseport\nComment=Dragon Ball Fusions, built from your own "
                f"copy\nExec=\"{os.path.join(out, APP_EXE)}\"\nPath={out}\n"
                + (f"Icon={icon}\n" if os.path.exists(icon) else "") + "Categories=Game;\nTerminal=false\n")
    os.chmod(os.path.join(out, "fuseport.desktop"), 0o755)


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
    return os.environ.get("RECOMPLAUNCHER") == "1" or os.path.isdir(os.path.join(HOME, "recompdata"))


def appimage():
    """Linux: the AppImage this builder runs from (the AppImage runtime sets APPIMAGE, FuseportBuilder passes it on),
    or None for an unpacked release folder."""
    p = os.environ.get("APPIMAGE") if LINUX else None
    return p if p and os.path.isfile(p) else None


def release_kind():
    """What this copy updates itself from: the Windows zip, the Linux AppImage or the Linux .tar.gz (the same files as
    the AppImage, unpacked into a folder)."""
    return "AppImage" if appimage() else "Linux .tar.gz" if LINUX else "Windows zip"


def wanted_asset(name):
    name = name.lower()  # (fuseport-0.1.0-windows.zip; from 0.1.1 fuseport-v0.1.1-x64-windows.zip; on Linux
    if "source" in name:  # fuseport-v0.2.0-x64-linux.AppImage and fuseport-v0.2.0-x64-linux.tar.gz)
        return False
    if not LINUX:
        return name.endswith(".zip") and "windows" in name
    return "linux" in name and name.endswith(".appimage" if appimage() else ".tar.gz")


def urlopen(req, timeout):
    """urllib's urlopen, also where Python's own idea of the certificates is not where this Linux keeps them (a Python
    built elsewhere, as the one in the AppImage is, looks in one place only)."""
    import ssl
    import urllib.request
    ctx = None
    if LINUX:
        paths = ssl.get_default_verify_paths()
        if not (paths.cafile and os.path.isfile(paths.cafile)) and not (paths.capath and os.path.isdir(paths.capath)
                                                                       and os.listdir(paths.capath)):
            for f in ("/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt", "/etc/ssl/ca-bundle.pem",
                      "/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem", "/etc/ssl/cert.pem"):
                if os.path.isfile(f):
                    ctx = ssl.create_default_context(cafile=f)
                    break
    return urllib.request.urlopen(req, timeout=timeout, context=ctx)


def latest():
    import urllib.request
    req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/releases/latest",
                                 headers={"Accept": "application/vnd.github+json", "User-Agent": "fuseport-builder"})
    with urlopen(req, timeout=15) as r:
        rel = json.load(r)
    for asset in rel.get("assets", []):
        if wanted_asset(asset["name"]):
            return rel["tag_name"], asset
    raise RuntimeError(f"the newest release has no {release_kind()}")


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


def download(url, path, timeout=60, report=None):
    """url into path; report(got, total) as it comes."""
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": "fuseport-builder"})
    with urlopen(req, timeout=timeout) as r, open(path, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        got = 0
        while True:
            b = r.read(1 << 20)
            if not b:
                break
            f.write(b)
            got += len(b)
            if report:
                report(got, total)
    if total and got != total:
        raise RuntimeError("the download was cut off")


def self_update_appimage(tag, asset):
    """Linux: the new AppImage in place of this one (a running AppImage can be replaced: it keeps reading the old file
    until it ends). The folder next to it, with the tools, the game and the saves, is not touched."""
    target = appimage()
    tmp = os.path.join(os.path.dirname(target), ".fuseport-update.AppImage")
    try:
        say(f"Downloading {tag} ({asset['size'] // 1000000} MB)...")
        download(asset["browser_download_url"], tmp)
        want = (asset.get("digest") or "").removeprefix("sha256:").lower()
        got = sha256(tmp)
        if want and want != got:
            raise RuntimeError(f"the download is damaged (SHA-256 {got}, expected {want})")
        os.chmod(tmp, 0o755)
        os.replace(tmp, target)
    except Exception as e:
        say(f"The update failed: {e}")
        return 1
    finally:
        with contextlib.suppress(OSError):
            os.remove(tmp)
    say(f"Updated to {tag}. The game is rebuilt next (only what changed).")
    return 0


def self_update():
    import zipfile
    if launcher_managed():
        say("RecompLauncher installed this copy and keeps it up to date: update it there.")
        return 1
    try:
        tag, asset = latest()
    except Exception as e:
        say(f"Could not reach GitHub: {e}")
        return 1
    if appimage():
        return self_update_appimage(tag, asset)
    say(f"Downloading {tag} ({asset['size'] // 1000000} MB)...")
    # (unpacked inside the release folder, so on its drive: what is put in place is moved, not copied)
    tmp = os.path.join(RELEASE, "update.tmp")
    try:
        shutil.rmtree(tmp, ignore_errors=True)
        if os.path.exists(tmp):  # (left by an earlier update, with a file in it still in use)
            raise RuntimeError(f"the folder {tmp} is left from an earlier update and cannot be removed: delete it (or "
                               "restart the PC) and try again")
        os.makedirs(tmp)
        zpath = os.path.join(tmp, "release.tar.gz" if LINUX else "release.zip")
        download(asset["browser_download_url"], zpath)
        want = (asset.get("digest") or "").removeprefix("sha256:").lower()
        got = sha256(zpath)
        if want and want != got:
            raise RuntimeError(f"the download is damaged (SHA-256 {got}, expected {want})")
        unpacked = os.path.join(tmp, "files")
        if LINUX:
            unpack_tar(zpath, unpacked)
        else:
            with zipfile.ZipFile(zpath) as z:
                z.extractall(unpacked)
        tops = os.listdir(unpacked)
        top = os.path.join(unpacked, tops[0]) if len(tops) == 1 and os.path.isdir(os.path.join(unpacked, tops[0])) \
            else unpacked
        if not os.path.exists(os.path.join(top, "builder", "builder.py")):
            raise RuntimeError("the release does not hold a builder folder")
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


def pack_dir(out, title=None):
    return os.path.join(out, "textures", (title or title_now(out)).upper())


WRONG = 2  # (exit code of the extras below for a WrongFile, 1 for anything else that went wrong)


def picked_id(path):
    """What a pick is remembered by, so that a later build knows it was added already: a file by its size and time
    (moving it changes nothing), a folder by its place, number of files and their size. No path is kept as it is."""
    if os.path.isfile(path):
        return file_id(path)[1:]
    sizes = [os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(path) for f in fs]
    return [place_id(path), len(sizes), sum(sizes)]


def place_id(path):
    return hashlib.sha256(os.path.normcase(os.path.realpath(path)).encode("utf-8", "surrogatepass")).hexdigest()[:16]


def read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def write_json(path, value):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(value, f)
    os.replace(path + ".tmp", path)


def pack_from(out):
    return os.path.join(out, "textures", "added.json")  # (the picked_id of the launcher's last pick)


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


def unpack_tar(path, dst):
    """A .tar.gz / .tar.xz unpacked into dst (only into it: no links or paths out of it)."""
    import tarfile
    with tarfile.open(path) as t:
        if hasattr(tarfile, "data_filter"):
            t.extractall(dst, filter="data")
        else:
            t.extractall(dst)


def fetch_tool(url, want, inner, dest):
    """--fetch (Linux, for FuseportBuilder and builder/launcher_setup.sh): a tool's archive from url, checked against
    the SHA-256 want (empty: logged instead), unpacked (the whole of it, or its folder inner) into dest. Prints
    "fetch <bytes> <total>" lines while it downloads; nothing is left half there if it fails."""
    import zipfile
    tools = os.path.dirname(os.path.abspath(dest))
    os.makedirs(tools, exist_ok=True)
    part, tmp = os.path.join(tools, "download.part"), os.path.join(tools, "unpack.tmp")
    log_only(f"  downloading {url}")
    last = [0.0]

    def report(got, total):
        now = time.time()
        if now - last[0] >= 0.2 or got == total:
            last[0] = now
            print(f"fetch {got} {total}", flush=True)
    try:
        t0 = time.time()
        download(url, part, report=report)
        log_only(f"  # downloaded {os.path.getsize(part) // 1000000} MB in {time.time() - t0:.0f} s")
        got, want = sha256(part), re.sub(r"[^0-9a-f]", "", (want or "").lower())
        if want and got != want:
            raise RuntimeError(f"the download is not the expected file (SHA-256 {got})")
        if not want:
            log_only(f"  SHA-256 {got}")
        shutil.rmtree(tmp, ignore_errors=True)
        if zipfile.is_zipfile(part):
            with zipfile.ZipFile(part) as z:  # (a zip keeps the files' modes, which extract() does not set)
                for info in z.infolist():
                    p = z.extract(info, tmp)
                    mode = info.external_attr >> 16
                    if mode & 0o111 and not info.is_dir():
                        os.chmod(p, 0o755)
        else:
            unpack_tar(part, tmp)
        src = os.path.join(tmp, inner) if inner else tmp
        if not os.path.isdir(src):
            raise RuntimeError(f"{inner} is not in the download")
        for exe in ("zig",):  # (in case the archive did not keep its mode)
            if os.path.isfile(os.path.join(src, exe)):
                os.chmod(os.path.join(src, exe), 0o755)
        shutil.rmtree(dest, ignore_errors=True)
        os.replace(src, dest)
    except Exception as e:
        say(f"Could not download it: {e}")
        return 1
    finally:
        with contextlib.suppress(OSError):
            os.remove(part)
        shutil.rmtree(tmp, ignore_errors=True)
    return 0


def unpack_archive(src, dst):
    """A .rar or .7z unpacked into dst: by Windows' own tar.exe (libarchive reads both), or by 7-Zip if that is
    installed and tar cannot."""
    os.makedirs(dst, exist_ok=True)
    tried = []
    full = False
    tools = []
    if sys.platform == "win32":
        tools.append([os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "tar.exe"), "-xf", src,
                      "-C", dst])
        for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)")):
            if base:
                tools.append([os.path.join(base, "7-Zip", "7z.exe"), "x", "-y", "-o" + dst, src])
    else:
        tools += [["bsdtar", "-xf", src, "-C", dst], ["7z", "x", "-y", "-o" + dst, src], ["7zz", "x", "-y", "-o" + dst, src],
                  ["unar", "-q", "-f", "-o", dst, src]]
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
        full = full or "no space" in tried[-1].lower() or shutil.disk_usage(dst).free < 100 << 20  # (before it is emptied)
        shutil.rmtree(dst, ignore_errors=True)
        os.makedirs(dst, exist_ok=True)
    for t in tried:
        log_only("# unpacking: " + t)
    if full:
        raise RuntimeError("the drive is full: free some space (a pack needs a few GB) and try again")
    if LINUX:
        raise WrongFile("could not unpack it (install 7-Zip, the 7zip or p7zip package, or bsdtar, and try again, or "
                        "unpack it yourself and choose the folder)")
    raise WrongFile("could not unpack it (install 7-Zip from 7-zip.org and try again, or unpack it yourself and "
                    "choose the folder)")


def add_pack(src, out):
    """Installs a texture pack (its .zip, .rar or .7z as downloaded, or its folder) into fuseport\\textures\\<title>: the folder in
    it that holds the textures (the one with pack.json, or with the most tex1_ pictures), in place of any pack there."""
    import zipfile
    src = os.path.abspath(src)
    tmp = os.path.join(out, "textures", "unpack.tmp")
    old = os.path.join(out, "textures", "old.tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    try:
        if os.path.isfile(src):
            say("Unpacking the pack (a big pack takes a few minutes)...")
            if zipfile.is_zipfile(src):
                try:
                    with zipfile.ZipFile(src) as z:
                        z.extractall(tmp)
                except OSError:  # (a full disk, a file in use: not the zip's fault)
                    raise
                except Exception as e:  # (damaged, with a password, or packed in a way Python cannot read)
                    log_only(f"# unpacking: {type(e).__name__}: {e}")
                    raise WrongFile("could not unpack it: the .zip is damaged, has a password or uses another kind of "
                                    "compression (unpack it yourself and choose the folder)") from None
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
        if not best or not any(f.lower().endswith((".png", ".dds")) for _, _, fs in os.walk(best) for f in fs):
            raise WrongFile("no textures found in it (a pack has pictures named tex1_...)")
        dst = pack_dir(out)

        def within(a, b):
            a, b = os.path.normcase(os.path.realpath(a)), os.path.normcase(os.path.realpath(b))
            return a == b or a.startswith(b.rstrip(os.sep) + os.sep)
        if within(best, dst) and within(dst, best):  # (the installed pack itself, chosen again)
            say("That is the texture pack already installed: nothing to do.")
            return pack_status(out)
        if within(best, dst) or within(dst, best):  # (removing the old pack would take the new one with it)
            raise WrongFile(f"it is inside the installed pack's folder ({dst}), or holds it: move it elsewhere first")
        if not best.startswith(tmp):
            say("Copying the pack...")
            shutil.copytree(best, os.path.join(tmp, "copy"))
            best = os.path.join(tmp, "copy")
        # (the whole new pack is here: only now does it take the old one's place, so a full disk or an unplugged drive
        # never leaves half a pack or none)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if os.path.exists(old):  # (left by a run that was stopped: the pack itself, if there is none in its place)
            if os.path.exists(dst):
                shutil.rmtree(old)
            else:
                retry(os.rename, old, dst)
        if os.path.exists(dst):
            retry(os.rename, dst, old)
        try:
            retry(os.rename, best, dst)
        except OSError:
            if os.path.exists(old):
                retry(os.rename, old, dst)
            raise
        if os.path.exists(old):  # (a pack can be downloaded again: replaced, not kept)
            say("Removing the pack that was there...")
            shutil.rmtree(old, ignore_errors=True)
    except Exception as e:
        say(f"The pack was not added: {e}")
        return WRONG if isinstance(e, WrongFile) else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    say("Texture pack added: turn it on or off in the game's settings (Esc, Picture, or F4).")
    return pack_status(out)


SAVE_FILES = ("character.jprm", "game.jprm", "network.jprm", "system.jprm")
SAVE_FORMAT = struct.pack("<4I", 0x40000, 1, 4, 1)  # (what the game asks for when it formats its save)


def other_title(title):
    return next(t for t in RELEASES if t != title)


def find_saves(out):
    """The emulators' save folders for this game on this PC (Azahar, Citra, Lime3DS), one per line: this release's
    first, then the other's (the two write the same save)."""
    roots = []
    for env in ("APPDATA", "LOCALAPPDATA"):
        base = os.environ.get(env)
        if base:
            roots += [os.path.join(base, n) for n in ("Azahar", "Citra", "Lime3DS", "Lime3DS-Next", "citra-emu")]
    home = os.path.expanduser("~")
    roots += [os.path.join(home, p) for p in (".local/share/azahar-emu", ".local/share/citra-emu", "Documents/Azahar")]
    roots += linux_emu_dirs()  # (Flatpak installs on Linux)
    title = title_now(out)
    found = {title: [], other_title(title): []}
    for r in roots:
        for d in glob.glob(os.path.join(glob.escape(r), "**", "title", "00040000", "*", "data", "*"), recursive=True):
            t = "00040000" + os.path.basename(os.path.dirname(os.path.dirname(d))).lower()
            if t in found and os.path.isdir(d) and any(os.path.exists(os.path.join(d, n)) for n in SAVE_FILES):
                found[t].append(d)
    # (played here before with the other release: its save stayed in its own folder)
    d = os.path.join(out, "save", other_title(title), "savedata")
    found = found[title] + found[other_title(title)] + ([d] if saves_in(d) else [])
    for d in found:
        print(d)
    return 0 if found else 1


def emulator_save(d, title=TITLE):
    """The game's newest save under an emulator's folder (Azahar's own, its sdmc, or any folder on the way down to the
    save), or None: that folder is far easier to choose than the save's own, nine levels down. Of the release title, or
    of the other one if that has none (the two write the same save)."""
    return newest_save(d, title) or newest_save(d, other_title(title))


def newest_save(d, title):
    down = ["sdmc", "Nintendo 3DS", "*", "*", "title", "00040000", title[8:], "data", "*"]
    ways = [down[i:] for i in range(len(down))] + [["*"] + down, ["*", "*"] + down]
    found = {p for w in ways for p in glob.glob(os.path.join(glob.escape(d), *w))
             if any(os.path.isfile(os.path.join(p, n)) for n in SAVE_FILES)}
    return max(found, key=lambda p: max(os.path.getmtime(os.path.join(p, n)) for n in SAVE_FILES
                                        if os.path.isfile(os.path.join(p, n))), default=None)


def saves_in(d):
    return [n for n in os.listdir(d) if n.lower().endswith(".jprm")] if os.path.isdir(d) else []


def save_in(src, title=TITLE):
    """The save the player's pick stands for: its folder and its .jprm files (none: no save there)."""
    src = os.path.abspath(src)
    if os.path.isfile(src):
        src = os.path.dirname(src)
    if os.path.isdir(src) and not saves_in(src):
        for sub in sorted(os.listdir(src)):  # (an emulator's data folder: the save is in the folder in it, 00000001)
            try:
                has = saves_in(os.path.join(src, sub))
            except OSError:  # (a folder Windows does not let anyone list, such as "My Music" in Documents)
                continue
            if has:
                return os.path.join(src, sub), saves_in(os.path.join(src, sub))
        src = emulator_save(src, title) or src
    return src, saves_in(src)


def import_save(src, out):
    """Copies a save (a folder holding the game's .jprm files, as an emulator keeps it) into fuseport's save folder;
    the save that was there is copied aside first."""
    title = title_now(out)
    src, files = save_in(src, title)
    if not files:
        say("No save there: choose the folder that holds the game's .jprm files, or your emulator's own folder.")
        return WRONG
    root = os.path.join(out, "save", title)
    dst = os.path.join(root, "savedata")
    if os.path.isdir(dst) and os.path.samefile(src, dst):
        say("That is fuseport's own save folder: nothing to import.")
        return WRONG
    if os.path.isdir(dst) and os.listdir(dst):
        bak = os.path.join(root, "backup-" + time.strftime("%Y%m%d-%H%M%S"))
        while os.path.exists(bak):  # (two in one second)
            bak += "b"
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


# --- more languages: French, German, Italian and Spanish from the European release's 2.2.0 update ------------------
# The game is the USA one; its start-up is told the language (the profile's "language" rule), and each language reads
# its own update RomFS, romfs_update_<de|fr|es|it>.bin: the USA update's files with that language's text, pictures
# with words and fonts from the EU update (builder\languages.py). The EU update's RomFS is kept as
# romfs_update_eu.bin, so the four are made again whenever the USA one changes (a new build from another dump).
EU_ROMFS = "romfs_update_eu.bin"
EU_FROM = "languages_from.json"  # (the picked_id of the update it came from)
EU_UPDATE = "0004000e001aaa00"
EU_TEXT_SIZE = 5110576  # (its 2.2.0 code's .text: another version's text would not match the game's code)


def languages_module():
    sys.path.insert(0, HERE)  # (isolated mode: this folder is not on sys.path by itself)
    try:
        import languages
    finally:
        sys.path.remove(HERE)
    return languages


LANG_NAMES = (("fr", "French"), ("de", "German"), ("it", "Italian"), ("es", "Spanish"))


def language_files(game_dir):
    return [os.path.join(game_dir, f"romfs_update_{lg}.bin") for lg, _ in LANG_NAMES]


def drop_languages(game_dir, keep_eu=True):
    """The language files (and their stamp, any half-written one) taken away: the game is then English only."""
    names = ["languages.json"] + ([] if keep_eu else [EU_FROM]) + [os.path.basename(f) for f in language_files(game_dir)]
    names += [n + ".tmp" for n in names if n.endswith(".bin")] + ([] if keep_eu else [EU_ROMFS])
    for n in names:
        try:
            os.remove(os.path.join(game_dir, n))
        except OSError:  # (not there; or held open by a running game: making them again then fails, and says so)
            pass


def languages_stamp(game_dir):
    """What the language files are made from: the two update RomFS (by size and time: moving the folder changes
    nothing) and this release's maker."""
    def fid(n):
        st = os.stat(os.path.join(game_dir, n))
        return [st.st_size, int(st.st_mtime)]
    return {"usa": fid("romfs_update.bin"), "eu": fid(EU_ROMFS), "maker": sha256(os.path.join(HERE, "languages.py"))}


def languages_current(game_dir):
    try:
        with open(os.path.join(game_dir, "languages.json")) as f:
            return json.load(f) == languages_stamp(game_dir) and all(os.path.isfile(o) for o in language_files(game_dir))
    except (OSError, ValueError):
        return False


def make_languages(game_dir):
    """The language files, made (again) if the EU update's RomFS is there and they are missing or out of date. Never
    fails: if they cannot be made, they are taken away (the game is then English only) and False is returned."""
    if in_game_languages(game_dir):  # (the European release has all five itself; what a US build added is no use to it)
        drop_languages(game_dir, keep_eu=False)
        return True
    if not os.path.isfile(os.path.join(game_dir, EU_ROMFS)):
        return True
    if languages_current(game_dir):
        return True
    drop_languages(game_dir)  # (none of the old ones is used while the new ones are made)
    try:
        L = languages_module()
        usa, src = os.path.join(game_dir, "romfs_update.bin"), os.path.join(game_dir, EU_ROMFS)
        for (lg, name), o in zip(LANG_NAMES, language_files(game_dir)):
            say(f"  {name}...")
            L.make(usa, src, lg, o)
        with open(os.path.join(game_dir, "languages.json"), "w") as f:
            json.dump(languages_stamp(game_dir), f)
        return True
    except Exception as e:
        import traceback
        log_only("# " + traceback.format_exc().replace("\n", "\n# "))
        drop_languages(game_dir)
        say(f"  The other languages could not be made ({e or type(e).__name__}): the game is in English only. "
            "Add the European update again to try once more.")
        return False


def in_game_languages(game_dir):
    """Whether the game has every language itself: the European release."""
    try:
        return title_of(os.path.join(game_dir, "exheader.bin")) == TITLE_EU
    except OSError:
        return False


def languages_status(out):
    """Exit 0 and the languages there besides English, if they are all there and current."""
    game_dir = os.path.join(out, "games", GAME)
    if in_game_languages(game_dir):
        say("English, " + ", ".join(n for _, n in LANG_NAMES) + ": all in your European copy")
        return 0
    if not os.path.isfile(os.path.join(game_dir, EU_ROMFS)) or not languages_current(game_dir):
        say("English only")
        return 1
    say("English, " + ", ".join(n for _, n in LANG_NAMES))
    return 0


def eu_update_dir(out):
    return os.path.join(out, "build", "eu_update")


def read_eu_update(path, out):
    """The player's EU 2.2.0 update (.cia) extracted into eu_update_dir and checked: it needs no built game, so a
    wrong file is found before a long build."""
    tmp = eu_update_dir(out)
    if not os.path.isfile(path):
        raise RuntimeError(f"not found: {path}")
    say("Reading the European update...")
    shutil.rmtree(tmp, ignore_errors=True)
    extract_dump(os.path.abspath(path), tmp, "European update")
    pid = program_id(tmp)
    if pid == "00040000001aaa00":
        raise WrongFile("that is the European game itself: choose its 2.2.0 update (.cia)")
    if pid != EU_UPDATE:
        raise WrongFile("that is not the European release's update of Dragon Ball Fusions "
                        f"(its title is {pid or 'unknown'}, the update's is {EU_UPDATE.upper()})")
    text = ((read_json(os.path.join(tmp, "info.json")) or {}).get("text") or {}).get("size")
    if text != EU_TEXT_SIZE:
        raise WrongFile("that is another version of the European update: the 2.2.0 one (v1040) is needed")
    if not os.path.isfile(os.path.join(tmp, "romfs.bin")):
        raise WrongFile("the European update has no RomFS")


def languages_failed(e):
    say(f"The languages were not added: a file is in use ({e.filename}): close fuseport if it is running"
        if isinstance(e, PermissionError) else f"The languages were not added: {e or type(e).__name__}")
    import traceback
    log_only("# " + traceback.format_exc().replace("\n", "\n# "))
    return WRONG if isinstance(e, WrongFile) else 1


def add_languages(path, out, read=False):
    """Adds French, German, Italian and Spanish from the player's own EU 2.2.0 update (.cia; encrypted ones as the
    game's own dump: the keys the player chose before are used): its RomFS is kept as romfs_update_eu.bin and the
    four language files are made from it. read: read_eu_update was already run on it."""
    game_dir = os.path.join(out, "games", GAME)
    tmp = eu_update_dir(out)
    try:
        if not extracted(game_dir):
            raise RuntimeError("build the game first (the languages are added to a built game)")
        if in_game_languages(game_dir):
            say("Nothing to add: your European copy has all five languages in it. Choose one in the game's settings "
                "(Esc, Game).")
            return 0
        if not read:
            read_eu_update(path, out)
        came_from = picked_id(path)
        drop_languages(game_dir, keep_eu=False)
        put(os.path.join(tmp, "romfs.bin"), os.path.join(game_dir, EU_ROMFS))
        say("Making the languages (about a minute)...")
        if not make_languages(game_dir):
            drop_languages(game_dir, keep_eu=False)  # (a file that cannot be used is not kept for later builds)
            return 1
        write_json(os.path.join(game_dir, EU_FROM), came_from)
    except Exception as e:
        drop_languages(game_dir, keep_eu=False)
        return languages_failed(e)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    say("Languages added: choose one in the game's settings (Esc, Game; from the next start).")
    return languages_status(out)


# --- what the US release changed (the game's setting "Original scenes and signs"), from the player's Japanese copy -------
# Most of the originals are still in the US game's own files. These few are not: two textures inside other files (found
# by their SHA-256, wherever they lie in there) and four whole files. The game's folder "originals" holds only them.
JP_PRODUCT = "CTR-P-BDLJ"
JP_FROM = "from.json"  # (the picked_id of the copy they came from)
ORIGINALS = (  # (name there, the file of the game it is in, SHA-256, whether it is that whole file)
    ("satan_city_banner.jimg", "adventure/field/stgb/dis_stgb_a_d_e.jmdl",
     "8a788dd44769c155 46a562e2d398377b a052ab2b574e6404 40c9c2f0fe34f921", False),
    ("satan_city_signs.jimg", "pac/cap_wkb0p.jarc",
     "3d368c4fa285f107 c4d5faa234c9af7b 4ad7b2878742597e 58c1c89f0184a21d", False),
    ("stage_back_stgbb.jtex", "ui/picture/stage_back_stgbb.jtex",
     "d3f6f94c8bf01d7c bea297599976fd1e a331481c36e984ff 5d06ee812dad5efe", True),
    ("spc_at_0020.acb", "sound/spc/spc_at_0020.acb",
     "22a890efc7673434 8c356e512c4a0411 6d9381dd0990bbb3 b1df60732d2b2b0c", True),
    ("spc_at_0250.acb", "sound/spc/spc_at_0250.acb",
     "cbb2240aa64dea01 70e75a598e5fe073 6b6c1667b7e14548 0ee0d32c01f9e566", True),
    ("spc_at_0270.acb", "sound/spc/spc_at_0270.acb",
     "3606efa724c2dacc 3c499ee94be7e33a 450e78f78126db51 19e3559ab236ab7e", True),
)


def originals_dir(out):
    return os.path.join(out, "games", GAME, "originals")


def originals_there(out):
    d = originals_dir(out)
    return all(os.path.isfile(os.path.join(d, n)) and sha256(os.path.join(d, n)) == h.replace(" ", "")
               for n, _, h, _ in ORIGINALS)


def japanese_status(out):
    """Exit 0 if the files from a Japanese copy are there and whole."""
    there = originals_there(out)
    say("Added from your Japanese copy" if there else "Not added")
    return 0 if there else 1


def pull_originals(romfs, dst):
    """The files above, read out of the Japanese game's RomFS into the folder dst. Nothing else is kept of it."""
    L = languages_module()

    class Game(L.Cpk):
        def __init__(self, f):
            self.f = f
            at = [o for n, o, _ in L.romfs_files(f) if n == "DOF.cpk"]
            if not at:
                raise WrongFile("the Japanese game's files (DOF.cpk) are not in it: choose the game itself, not its update")
            self.base = at[0]
            _, _, head = self.table(0, b"CPK ")
            _, _, self.toc = self.table(head[0]["TocOffset"], b"TOC ")
            c, t = head[0].get("ContentOffset", 0), head[0]["TocOffset"]
            self.data_base = min(c, t) if c else t

    with open(romfs, "rb") as f:
        g = Game(f)
        rows = {g.path(r): r for r in g.toc}
        for name, path, want, whole in ORIGINALS:
            want = want.replace(" ", "")
            data = L.plain(g, rows[path]) if path in rows else b""
            if not whole:  # (a texture block: "jIMG", its size)
                at = data.find(b"jIMG")
                while at >= 0:
                    n = int.from_bytes(data[at + 4:at + 8], "little")
                    if 0x80 < n <= len(data) - at and hashlib.sha256(data[at:at + n]).hexdigest() == want:
                        data = data[at:at + n]
                        break
                    at = data.find(b"jIMG", at + 4)
                else:
                    data = b""
            if hashlib.sha256(data).hexdigest() != want:
                raise WrongFile(f"{name} in that Japanese copy is not as expected: a changed or damaged dump?")
            with open(os.path.join(dst, name), "wb") as o:
                o.write(data)


def add_japanese(path, out):
    """Takes the files above from the player's own Japanese copy (.3ds, .cci or .cia; encrypted ones as the game's own
    dump). It needs no built game, and what was there before stays until the new files are whole."""
    work = os.path.join(out, "build", "japanese")
    try:
        if not os.path.isfile(path):
            raise RuntimeError(f"not found: {path}")
        say("Reading the Japanese copy (about a minute)...")
        shutil.rmtree(work, ignore_errors=True)
        extract_dump(os.path.abspath(path), work, "Japanese game")
        info = read_json(os.path.join(work, "info.json")) or {}
        product, pid = info.get("product_code", ""), info.get("ncch_program_id", "")
        if pid.startswith("0004000e"):
            raise WrongFile("that is an update: choose the Japanese game itself (.3ds, .cci or .cia)")
        if product != JP_PRODUCT:
            raise WrongFile("that is not the Japanese release of Dragon Ball Fusions "
                            f"(its product code is {product or 'unknown'}, the Japanese game's is {JP_PRODUCT})")
        if not os.path.isfile(os.path.join(work, "romfs.bin")):
            raise WrongFile("the Japanese copy has no RomFS")
        new = os.path.join(work, "originals")
        os.makedirs(new)
        pull_originals(os.path.join(work, "romfs.bin"), new)
        write_json(os.path.join(new, JP_FROM), picked_id(path))
        os.makedirs(os.path.dirname(originals_dir(out)), exist_ok=True)
        put(new, originals_dir(out))
    except Exception as e:
        say(f"The Japanese copy was not added: a file is in use ({e.filename}): close fuseport if it is running"
            if isinstance(e, PermissionError) else f"The Japanese copy was not added: {e or type(e).__name__}")
        import traceback
        log_only("# " + traceback.format_exc().replace("\n", "\n# "))
        return WRONG if isinstance(e, WrongFile) else 1
    finally:
        shutil.rmtree(work, ignore_errors=True)
    say("Added from your Japanese copy: the game uses it from its next start (Original scenes and signs, on by default).")
    return 0


# --- the same extras in RecompLauncher's Easy Setup (recomplauncher.json) --------------------------------------------
# The launcher passes what the player picked in these variables and leaves out what they didn't. It runs this step
# again after every update, with the same picks: what was added before is left alone then.
EXTRAS = {"boot9": "FUSEPORT_BOOT9", "aeskeys": "FUSEPORT_AESKEYS", "seeddb": "FUSEPORT_SEEDDB", "languages": "FUSEPORT_LANGUAGES",
          "japanese": "FUSEPORT_JAPANESE", "textures": "FUSEPORT_TEXTURES", "save": "FUSEPORT_SAVE"}  # (input id -> variable)


def refuse(name, code):
    """The step's last lines when an extra failed: a wrong file is named to the launcher, which goes back to its row."""
    reason = " ".join(SAID[0].split())
    if code == WRONG:
        print(f"wrong-input {name} {reason}", flush=True)
    say(f"Setup failed: {reason}")
    return 1


def save_imported(out):
    return os.path.join(out, "save", title_now(out), "imported.json")  # (what every save brought over is known by)


def import_save_once(src, out):
    """A save is brought over once: brought over again after an update, it would replace what the player has played
    here since. It is known by where it is (as picked, and its own folder) and by what is in it, so neither playing
    on in the emulator nor moving its folder brings it again. (Again on purpose: the builder's own save page.)"""
    marker = save_imported(out)
    done = read_json(marker)
    have = saves_in(os.path.join(out, "save", title_now(out), "savedata"))
    if have and os.path.exists(marker) and not isinstance(done, list):
        say("Which saves were brought over before can't be read: the one here is kept.")
        return 0
    done = done if isinstance(done, list) else []
    d, files = save_in(src, title_now(out))
    known = {place_id(src), place_id(d)}
    if files:
        h = hashlib.sha256()
        for n in sorted(files):
            h.update(f"{n.lower()} {sha256(os.path.join(d, n))} ".encode("utf-8"))
        known.add(h.hexdigest()[:16])
    if have and known & set(done):
        write_json(marker, sorted(set(done) | known))  # (a moved folder is known by its new place from now on)
        say("Your save was brought over before: the one here is kept.")
        return 0
    r = import_save(src, out)
    if r == 0:
        write_json(marker, sorted(set(done) | known))
    return r


def extra_there(name, out):
    """Whether an extra was added before (its file may be gone since: a pack's download, a USB stick)."""
    game_dir = os.path.join(out, "games", GAME)
    if name == "textures":
        return os.path.isdir(pack_dir(out))
    if name == "languages":
        return os.path.isfile(os.path.join(game_dir, EU_ROMFS))
    if name == "japanese":
        return originals_there(out)
    if name == "save":
        return bool(saves_in(os.path.join(out, "save", title_now(out), "savedata")))
    return extracted(game_dir) or os.path.isfile(os.path.join(KEYS[0], KEY_FILES[name]))


KEY_FILES = {"boot9": "boot9.bin", "aeskeys": "aes_keys.txt", "seeddb": "seeddb.bin"}


def extra_before(name, path, out):
    """One pick, before the build. Returns the exit code (and the reason is the last line said)."""
    if not os.path.exists(path):
        if extra_there(name, out):
            say(f"No longer there, and not needed again: {path}")
            return 0
        say(f"the file or folder is not there: {path}")
        return 1
    if name in KEY_FILES:
        add_key(path)
    elif name == "save":
        progress(0, "Bringing your save over")
        return import_save_once(path, out)
    elif name == "textures":
        pick = picked_id(path)
        if extra_there(name, out) and read_json(pack_from(out)) == pick:
            return 0  # (added before; a pack added with the builder's window since then stays)
        progress(0, "Adding the texture pack (a big one takes a few minutes)")
        r = add_pack(path, out)
        if r == 0:
            write_json(pack_from(out), pick)
        return r
    elif name == "japanese":
        if extra_there(name, out) and read_json(os.path.join(originals_dir(out), JP_FROM)) == picked_id(path):
            return 0
        progress(0, "Reading the Japanese copy")
        return add_japanese(path, out)
    elif name == "languages":
        progress(0, "Reading the European update")
        try:
            read_eu_update(path, out)
        except Exception as e:
            return languages_failed(e)
    return 0


def extras_before(out, names):
    """The picks of those names that don't need the built game, and a first look at the European update, so that a
    wrong file is refused before the long build. Returns (exit code, whether the languages are to be added after the build)."""
    new_languages = False
    _slice[0] = (0.10, 0.10)
    for name in names:
        path = os.environ.get(EXTRAS[name])
        if not path:
            continue
        if name == "languages":
            if title_now(out) == TITLE_EU:
                say("Your European copy has all five languages in it: the update for more languages is not needed.")
                continue
            if extra_there(name, out) and (not os.path.exists(path) or picked_id(path) == read_json(
                    os.path.join(out, "games", GAME, EU_FROM))):
                continue  # (added before; the build makes them again if it has to)
            new_languages = True
        try:
            r = extra_before(name, path, out)
        except Exception as e:
            say(str(e) or type(e).__name__)
            r = WRONG if isinstance(e, WrongFile) else 1
        if r:
            shutil.rmtree(eu_update_dir(out), ignore_errors=True)
            return refuse(name, r), False
    return 0, new_languages


def extras_after(out):
    """The languages, once the game is built."""
    _slice[0] = (0.98, 0.98)
    progress(0, "Adding the languages")
    r = add_languages(os.environ[EXTRAS["languages"]], out, read=True)
    return refuse("languages", r) if r else 0


def build_stamp():
    files = [os.path.join(HERE, n) for n in ("builder.py", "languages.py", "dispatched.txt", "profile.txt", os.path.join("eur", "dispatched.txt"),
                                              os.path.join("eur", "profile.txt"), "pipelines.bin", "game_module.def",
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
        return stamp == build_stamp() and os.path.exists(os.path.join(out, MODULE)) and \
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
    ap.add_argument("--base", help="the game, the US or the European release: a decrypted .3ds / .cci (or .cia)")
    ap.add_argument("--probe", help="a game file: prints merged, base, encrypted or unknown (whether it has the update), "
                    "then US, European, Japanese or other")
    ap.add_argument("--release", action="store_true", help="say which release the game here is built from: US or European")
    ap.add_argument("--key", action="append", default=[],
                    help="a key file for an encrypted dump (boot9.bin, aes_keys.txt or seeddb.bin), kept in <out>\\keys")
    ap.add_argument("--check-files", action="store_true", help="only look at --base and --update: prints "
                    "\"wrong game|update <why>\" and exits 2 if one of them cannot be used")
    ap.add_argument("--update", help="the 2.2.0 update: a decrypted .cia (left out: a game file with the update in it)")
    ap.add_argument("--check-update", action="store_true", help="only say whether a newer release exists (exit 10 if so)")
    ap.add_argument("--self-update", action="store_true", help="install the newest release over this one")
    ap.add_argument("--status", action="store_true", help="only say whether the game is built and current (exit 0 if so)")
    ap.add_argument("--add-pack", metavar="ZIP_OR_FOLDER", help="install a texture pack")
    ap.add_argument("--pack-status", action="store_true", help="say whether a texture pack is installed (exit 0 if so)")
    ap.add_argument("--add-languages", metavar="EU_UPDATE",
                    help="add French, German, Italian and Spanish from the European release's 2.2.0 update (.cia)")
    ap.add_argument("--languages", action="store_true", help="say which languages are there (exit 0 if more than English)")
    ap.add_argument("--add-japanese", metavar="JAPANESE_GAME",
                    help="add the signs and sword sounds the US release changed, from the Japanese game (.3ds, .cci or .cia)")
    ap.add_argument("--japanese", action="store_true", help="say whether those are there (exit 0 if so)")
    ap.add_argument("--find-saves", action="store_true", help="list the emulators' saves of the game on this PC")
    ap.add_argument("--import-save", metavar="FOLDER", help="copy a save (a folder of .jprm files) into the game")
    ap.add_argument("--out", default=os.path.join(HOME, "fuseport"), help="where the game goes")
    ap.add_argument("--tools", default=os.path.join(HOME, "tools"), help="where llvm-mingw (Linux: Zig) is")
    ap.add_argument("--cc", help="the compiler (x86_64-w64-mingw32-clang.exe; Linux: zig); found in --tools if not given")
    ap.add_argument("--fetch", nargs=4, metavar=("URL", "SHA256", "INNER", "DEST"),
                    help="Linux: download a tool's archive, check it and unpack it (its folder INNER, or all if '') to DEST")
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--prepare", action="store_true",
                    help="RecompLauncher's setup step: no questions, progress lines, nothing done if already built")
    a = ap.parse_args()
    if a.fetch:
        return fetch_tool(*a.fetch)
    if a.check_update:
        return check_update()
    if a.self_update:
        return self_update()
    if a.probe:
        print(probe(a.probe), release_name(identify(a.probe)), flush=True)
        return 0
    if a.check_files:  # (FuseportBuilder.exe asks as soon as the files are picked, before the pack is added)
        try:
            check_files(a.base, a.update, readable=False)  # (keys are asked for by the build, which can offer them)
        except WrongFile as e:
            print(f"wrong {e.which} {e}", flush=True)
            return WRONG
        return 0
    out = os.path.abspath(a.out)
    KEYS[0] = os.path.join(out, "keys")
    if a.base:  # (the packs and saves added before the first build go with the game that will be built)
        t = main_title(identify(a.base)[0])
        TITLE_NOW[0] = t if t in RELEASES else None
    if a.release:
        say(RELEASES[title_now(out)][0])
        return 0
    if a.find_saves:
        return find_saves(out)
    if a.pack_status:
        return pack_status(out)
    if a.add_pack:
        return add_pack(a.add_pack, out)
    if a.import_save:
        return import_save(a.import_save, out)
    if a.languages:
        return languages_status(out)
    if a.add_languages:
        for k in a.key:
            add_key(os.path.abspath(k))
        return add_languages(os.path.abspath(a.add_languages), out)
    if a.japanese:
        return japanese_status(out)
    if a.add_japanese:
        for k in a.key:
            add_key(os.path.abspath(k))
        return add_japanese(os.path.abspath(a.add_japanese), out)
    if a.status:
        return 0 if is_current(out) else 1
    if a.prepare:
        PROGRESS[0] = True
        if not a.base:
            # (built again without the copy, from what the last build extracted: the launcher leaves out the game's
            # argument then, and the update alone is no use)
            a.update = None
    # before anything is added, unpacked or undone: the key files (the check may need them), then the check
    try:
        for k in a.key:
            add_key(os.path.abspath(k))
        if a.prepare:
            r = extras_before(out, KEY_FILES)[0]
            if r:
                return r
        base, update = (p and os.path.abspath(p) for p in (a.base, a.update))
        # (files already read before are not tried with the keys again: they are not read again either)
        known = base and extracted(os.path.join(out, "games", GAME)) and same_dump(os.path.join(out, "build"), base, update)
        check_files(base, update, readable=not known)
    except Exception as e:
        if a.prepare:
            say(str(e) or type(e).__name__)
            return refuse(getattr(e, "which", None), WRONG if getattr(e, "which", None) else 1)
        say(f"\nBUILD FAILED: {e}")
        return 1
    if a.prepare:
        r, new_languages = extras_before(out, [n for n in EXTRAS if n not in KEY_FILES])
        if r:
            return r
        if is_current(out) and same_dump(os.path.join(out, "build"), a.base, a.update):
            say("The game is already built from this copy and this release.")
            if new_languages and extras_after(out):
                return 1
            if not make_languages(os.path.join(out, "games", GAME)):  # (their files went missing, or the last try failed)
                return refuse("languages", 1)
            print("progress 1 Already built", flush=True)
            return 0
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
        if a.update and not a.base:
            raise RuntimeError("give the game (--base) with its update (--update)")
        extract(a.base and os.path.abspath(a.base), a.update and os.path.abspath(a.update), game_dir, work)
        TITLE_NOW[0] = None  # (from here on, the game that is there says it)
        log_only(f"# the {RELEASES[title_now(out)][0]} release")
        step(2, 5, "Translating the game's code to C")
        translate(game_dir, os.path.join(work, "gen"))
        step(3, 5, "Compiling it")
        cc = clang_path(os.path.abspath(a.tools), a.cc and os.path.abspath(a.cc))
        log_only(f"# compiler: {tool_version(cc)}")
        objs = compile_all(cc, os.path.join(work, "gen"), os.path.join(work, "obj"), a.jobs)
        step(4, 5, f"Linking {MODULE}")
        link(cc, objs, os.path.join(out, MODULE), work)
        step(5, 5, "Putting the game folder together")
        assemble(out, game_dir)
        make_languages(game_dir)  # (the languages added before, made again if this dump's update changed; never fails)
        with open(os.path.join(work, "built.json"), "w") as f:
            json.dump(build_stamp(), f)
    except PermissionError as e:
        say(f"\nBUILD FAILED: a file is in use ({e.filename}): close fuseport if it is running, and try again")
        log_summary(t0, "failed")
        if PROGRESS[0]:
            shutil.rmtree(eu_update_dir(out), ignore_errors=True)
            say("Setup failed: a file is in use: close fuseport if it is running, and try again")
        return 1
    except Exception as e:
        say(f"\nBUILD FAILED: {e}")
        import traceback
        log_only("# " + traceback.format_exc().replace("\n", "\n# "))
        log_summary(t0, "failed")
        shutil.rmtree(eu_update_dir(out), ignore_errors=True)
        if PROGRESS[0]:  # (the launcher shows the last lines: the reason, in one line, goes last)
            say("Setup failed: " + (str(e).splitlines() or ["unknown error"])[0])
        return 1
    log_summary(t0, "done")
    if PROGRESS[0]:
        if new_languages and extras_after(out):
            return 1
        print("progress 1 Built", flush=True)
    say(f"\nDone in {int(time.time() - t0) // 60} min. The game is in {out}: start {APP_EXE}.")
    say("(The build folder in it can be deleted to save space; keeping it makes the next build faster.)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
