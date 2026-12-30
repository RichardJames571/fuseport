// FuseportBuilder.exe: builds fuseport from the player's own Dragon Ball Fusions dump, on their PC.
//
// A window (SDL3 + OpenGL 3.3, drawn by RmlUi from builder\ui\builder.rml and builder.rcss) that fetches the build
// tools on first use (the embeddable Python from python.org, the llvm-mingw compiler from its GitHub releases; both
// into tools\, checked against pinned SHA-256 sums), checks for a newer release (and installs it if the player wants),
// asks for the game (.3ds / .cci) and its 2.2.0 update (.cia) unless they were already extracted, then runs
// builder\builder.py, which does the work, and shows its progress. It also adds a texture pack and brings a save over
// from an emulator (both done by builder.py too). No game data is downloaded or sent anywhere: the dump is read on
// this PC and the game is built here.
//
// Everything that touches the system goes through gui/host.h: gui/host_win.cpp on Windows, gui/host_linux.cpp on Linux
// (FuseportBuilder in the AppImage: Python is the AppImage's own or the system's python3, the compiler is Zig, and
// builder.py downloads it), gui/host_demo.cpp for the Linux build that only pretends (to look at the window and take
// screenshots; FUSEPORT_DEMO).
//
// Threads: the window runs on the main thread and never waits for anything slow. Downloads and builder.py run on
// worker threads, which hand every change for the window back to the main thread with post() (and wake it with an
// SDL event); the window's state (the data model "b") is only ever touched on the main thread.
//
// Built from Linux: scripts/build_release.sh (Windows), scripts/build_release_linux.sh (Linux),
// scripts/build_builder_linux.sh (the demo).
#include "gui/host.h"

#include <RmlUi/Core.h>
#include <SDL3/SDL.h>
#define SDL_MAIN_HANDLED  // (our own main / wWinMain; SDL_SetMainReady below)
#include <SDL3/SDL_main.h>

#include "RmlUi_Platform_SDL.h"
#include "RmlUi_Renderer_GL3.h"

#define STB_IMAGE_IMPLEMENTATION
#define STBI_ONLY_PNG
#define STBI_ONLY_JPEG
#include "stb_image.h"

#ifdef FUSEPORT_DEMO
#include "RmlUi_Include_GL3.h"  // (glReadPixels, for the screenshots)
#define STB_IMAGE_WRITE_IMPLEMENTATION
#include "stb_image_write.h"
#endif

#ifdef _WIN32
#include <windows.h>  // (wWinMain; libstdc++ has already defined NOMINMAX, so std::min stays usable)
#endif

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <thread>

// the real Linux builder (not the demo, which pretends to be the Windows one unless FUSEPORT_DEMO_LINUX is set)
#if !defined(_WIN32) && !defined(FUSEPORT_DEMO)
#define LINUX_HOST 1
#endif

// Pinned tools. A sum left empty is logged instead of checked (filled in once a download has been verified; it may
// be written in groups separated by spaces, which are ignored).
#ifndef LINUX_HOST
static const char *PY_URL = "https://www.python.org/ftp/python/3.12.8/python-3.12.8-embed-amd64.zip";
static const char *PY_SHA256 = "8d3f33be9eb810f2 3c102f08475af285 4e50484b8e4e0627 5e937be61ce3d2fb";
static const char *PY_DIR = "python-3.12.8";  // (a new version goes into a folder of its own)
static const char *CC_URL =
    "https://github.com/mstorsjo/llvm-mingw/releases/download/20241217/llvm-mingw-20241217-msvcrt-x86_64.zip";
static const char *CC_SHA256 = "8bbdec3b424c7e54 0bd47f3526c8f395 0c3066e0c8919752 869211c9a513396e";
static const char *CC_DIR = "llvm-mingw-20241217-msvcrt-x86_64";  // the zip's top folder
static const char *CC_INNER = CC_DIR;
#else
// Linux: no Python to fetch (the AppImage's own, else the system's python3). The compiler is Zig (its clang, with the C
// headers it brings, in one static program that runs on any distribution, the Steam Deck too), as its PyPI package
// (a zip; the same Zig as ziglang.org's, at a pinned address and SHA-256); builder.py --fetch downloads it.
// (PyPI's address by name, which it redirects to the file's own)
static const char *CC_URL =
    "https://files.pythonhosted.org/packages/py3/z/ziglang/"
    "ziglang-0.14.1-py3-none-manylinux_2_12_x86_64.manylinux2010_x86_64.musllinux_1_1_x86_64.whl";
static const char *CC_SHA256 = "6eb9d4d759b292c8 3810dbee2e9e8e3f bfbf01d864e6e981 1bae711fd74e1c2f";
static const char *CC_DIR = "zig-0.14.1";
static const char *CC_INNER = "ziglang";  // (the zip's folder with zig and its lib)
#endif

// what differs on the window between Windows and Linux (the demo shows the Linux one with FUSEPORT_DEMO_LINUX=1)
#ifdef LINUX_HOST
static bool linux_ui() { return true; }
#elif defined(FUSEPORT_DEMO)
static bool linux_ui() { return getenv("FUSEPORT_DEMO_LINUX") != nullptr; }
#else
static bool linux_ui() { return false; }
#endif
static const char *cc_about() { return linux_ui() ? "Zig's clang, about 85 MB" : "llvm-mingw, about 170 MB"; }
static const char *module_name() { return linux_ui() ? "dof.so" : "dof.dll"; }

// The developer's Ko-fi page (nothing is unlocked by it). Empty: no button is shown.
#ifndef FUSEPORT_SUPPORT_URL
#define FUSEPORT_SUPPORT_URL "https://ko-fi.com/richardjames571"
#endif
static const char *SUPPORT_URL = FUSEPORT_SUPPORT_URL;

// the texture pack the Texture pack tab points to (it is not ours: the player downloads it from its page)
static const char *PACK_URL = "https://videogamemods.com/dbfusions/dragon-ball-fusions/mods/dragon-ball-fusions-4k-textures";

// the window's size at 100% display scale, and the smallest it can be made (in dp: scaled with the display)
static const int WIN_W = 980, WIN_H = 640, MIN_W = 860, MIN_H = 600;

// rel: in the folder the builder writes to (the tools, the game, builder.log); res: the release's own files (builder\,
// version.txt). The same folder on Windows; on Linux the first is the folder the AppImage is in, the second inside it.
static std::string rel(const std::string &r) { return host::join(host::root(), r); }
static std::string res(const std::string &r) { return host::join(host::app_dir(), r); }
#ifndef LINUX_HOST
static std::string python() { return rel(std::string("tools/") + PY_DIR + "/python.exe"); }
static std::string compiler() { return rel(std::string("tools/") + CC_DIR + "/bin/x86_64-w64-mingw32-clang.exe"); }
static std::string game_exe() { return rel("fuseport/fuseport.exe"); }
#else
// FUSEPORT_PYTHON, else the AppImage's own Python (scripts/build_release_linux.sh puts one in when it can), else the
// system's python3 (builder.py needs 3.9 or newer, and says so)
static std::string python() {
    static const std::string found = [] {
        if (const char *p = getenv("FUSEPORT_PYTHON")) return std::string(p);
        const std::string own = res("python/bin/python3");
        if (host::exists(own)) return own;
        const char *path = getenv("PATH");
        std::string dirs = path ? path : "/usr/bin:/bin";
        for (size_t at = 0; at <= dirs.size();) {
            size_t end = dirs.find(':', at);
            if (end == std::string::npos) end = dirs.size();
            const std::string d = dirs.substr(at, end - at);
            if (!d.empty() && host::exists(d + "/python3")) return d + "/python3";
            at = end + 1;
        }
        return std::string("/usr/bin/python3");
    }();
    return found;
}
static std::string compiler() { return rel(std::string("tools/") + CC_DIR + "/zig"); }
static std::string game_exe() { return rel("fuseport/fuseport.sh"); }
#endif

// --- text helpers -------------------------------------------------------------------------------------------------
static std::string trim(const std::string &s) {
    size_t a = 0, b = s.size();
    while (a < b && (s[a] == ' ' || s[a] == '\t')) a++;
    while (b > a && (s[b - 1] == ' ' || s[b - 1] == '\t' || s[b - 1] == '\r')) b--;
    return s.substr(a, b - a);
}

static bool starts(const std::string &s, const char *prefix) { return s.compare(0, strlen(prefix), prefix) == 0; }

// a line as valid UTF-8, which RmlUi needs (a program may print in another code page): bad bytes become '?', tabs
// spaces, other control characters are dropped
static std::string clean(const std::string &s) {
    std::string out;
    for (size_t i = 0; i < s.size();) {
        const unsigned char c = (unsigned char)s[i];
        int len = c < 0x80 ? 1 : (c >> 5) == 6 ? 2 : (c >> 4) == 14 ? 3 : (c >> 3) == 30 ? 4 : 0;
        for (int k = 1; k < len; k++)
            if (i + k >= s.size() || ((unsigned char)s[i + k] >> 6) != 2) len = 0;
        if (!len) {
            out += '?';
            i++;
        } else if (len == 1 && c < 0x20) {
            if (c == '\t') out += "    ";
            i++;
        } else {
            out.append(s, i, len);
            i += len;
        }
    }
    return out;
}

// text for RmlUi's markup (the log is shown as markup): no tags, entities or data bindings in it
static std::string escape(const std::string &s) {
    std::string out;
    for (size_t i = 0; i < s.size(); i++) {
        const char c = s[i];
        if (c == '&') out += "&amp;";
        else if (c == '<') out += "&lt;";
        else if (c == '>') out += "&gt;";
        else if (c == '"') out += "&quot;";
        else if (c == '{' && i + 1 < s.size() && s[i + 1] == '{') out += "{ ";  // ({{ starts a binding)
        else out += c;
    }
    return out;
}

// builder.py's line as a sentence for the window: "the game (its files)..." -> "The game (its files)…"
static std::string sentence(std::string t) {
    t = trim(t);
    if (t.size() >= 3 && t.compare(t.size() - 3, 3, "...") == 0) t.replace(t.size() - 3, 3, "\xE2\x80\xA6");
    if (!t.empty() && t[0] >= 'a' && t[0] <= 'z') t[0] = (char)(t[0] - 'a' + 'A');
    return t;
}

static std::string duration(Uint64 secs) {
    if (secs < 60) return std::to_string(secs) + " s";
    return std::to_string(secs / 60) + " min " + std::to_string(secs % 60) + " s";
}

static std::string megabytes(uint64_t bytes) { return std::to_string((bytes + 500000) / 1000000); }

// --- the window's state: the data model "b" (main thread only) ----------------------------------------------------
struct Step {
    Rml::String name;
    Rml::String state;  // todo, active, done, fail
};

struct Save {  // a save folder to bring over
    Rml::String label;  // the emulator it is from, as far as its path tells
    Rml::String path;
};

struct Ui {
    // the wizard's pages (game, pack, saves, build), "ready" once the game is built, then work, done and error
    Rml::String screen = "game";
    bool solo = false;  // the pack or saves page opened on its own from "ready" (Done goes back to it)
    Rml::String version;
    bool support = *SUPPORT_URL != 0;  // (the Ko-fi button)
    // the quiet line in the foot (getting Python, checking for updates)
    Rml::String status;
    bool status_busy = false, status_retry = false;
    bool ready = false;    // Python is there: builder.py can run
    bool missing = false;  // the builder folder is not there (the zip was not unpacked whole)
    bool busy = false;     // a build, an update, a pack or a save is being done (one at a time)
    bool built = false;    // the game is built and current (builder.py --status)
    bool extracted = false;  // the dump was already read into fuseport\games\dof: no files needed
    Rml::String game, update, game_name, update_name;
    // a newer release
    Rml::String new_version, update_msg;
    bool update_in_game = false;  // the game file picked already has the 2.2.0 update in it (builder.py --probe)
    bool game_needs_update = false;  // ... or is the 1.0 game alone: the update must be chosen too
    Rml::String game_release;  // the release of the game file picked: "US", "European", "Japanese", "other", or empty
    Rml::String file_problem;  // why the files picked cannot be used (builder.py --check-files), or empty
    bool eu_built = false;     // the game that is built is the European release (builder.py --release)
    Rml::String need_key;  // the key file an encrypted dump needs ("boot9.bin", "aes_keys.txt", "seeddb.bin"), from builder.py
    bool updating = false, update_failed = false;  // (failed: the strip says why, without its title)
    // the work screen
    Rml::String work_title, detail, elapsed, bar_width = "0%", log_rml;
    int percent = 0;
    std::vector<Step> steps;
    bool show_log = false, cancelling = false;
    // done and error
    Rml::String done_detail, error;
    bool copied = false;
    // the texture pack
    bool pack_installed = false, pack_busy = false;
    Rml::String pack_name, pack_msg, pack_msg_kind;
    // more languages (from the European release's update)
    bool lang_more = false, lang_busy = false;
    Rml::String lang_names = "English", lang_msg, lang_msg_kind;
    // the original signs and sounds (from the Japanese game)
    bool jp_there = false, jp_busy = false;
    Rml::String jp_msg, jp_msg_kind;
    // saves
    std::vector<Save> saves;
    int save_sel = -1;
    bool saves_searched = false, save_busy = false;
    Rml::String save_msg, save_msg_kind;
    bool save_done = false;  // a save was brought over this time
    Rml::String save_from;   // where from, for the summary
    bool need_cc = false;    // the compiler is not there yet (the build page says it is downloaded first)
};

static Ui ui;
static Rml::DataModelHandle g_model;
static SDL_Window *g_window = nullptr;
static bool g_quit = false;
static bool g_quit_pending = false;  // closed while an update, a pack or a save was being put in place: quit after it
static bool g_follow_log = true;  // keep the log scrolled to its end (until the player scrolls up)

static bool extracted() {
    const std::string game = rel("fuseport/games/dof");
    return host::exists(host::join(game, "code.bin")) && host::exists(host::join(game, "romfs.bin")) &&
           host::exists(host::join(game, "exheader.bin"));
}

// (the update may be left out: a game file that already has the 2.2.0 update in it, or one the probe could not
// read, encrypted say, which builder.py then decides; not the 1.0 game alone)
static bool wrong_release() { return !ui.game.empty() && (ui.game_release == "Japanese" || ui.game_release == "other"); }
static bool wrong_files() { return !ui.game.empty() && !ui.file_problem.empty(); }
static bool have_game() { return !wrong_release() && !wrong_files() && (ui.extracted || (!ui.game.empty() && (!ui.update.empty() || !ui.game_needs_update))); }
static bool can_build() { return ui.ready && !ui.busy && have_game(); }
static bool can_next() { return !ui.busy && have_game(); }

// the wizard's step of a page (0: not a wizard page)
static int wiz_step(const Rml::String &screen) {
    return screen == "game" ? 1 : screen == "pack" ? 2 : screen == "saves" ? 3 : screen == "build" ? 4 : 0;
}

// --- handing work back to the main thread -------------------------------------------------------------------------
static Uint32 g_wake_event = 0;
// (made once and never freed: a worker may still post while the program ends)
static std::mutex *g_post_mutex = new std::mutex;
static std::vector<std::function<void()>> *g_posted = new std::vector<std::function<void()>>;

static void post(std::function<void()> fn) {
    bool first;
    {
        std::lock_guard<std::mutex> lock(*g_post_mutex);
        first = g_posted->empty();
        g_posted->push_back(std::move(fn));
    }
    if (first) {  // (one wake-up for a batch: the main thread runs everything posted when it wakes)
        SDL_Event e{};
        e.type = g_wake_event;
        SDL_PushEvent(&e);
    }
}

// runs what the workers posted; true if there was anything
static bool drain() {
    std::vector<std::function<void()>> todo;
    {
        std::lock_guard<std::mutex> lock(*g_post_mutex);
        todo.swap(*g_posted);
    }
    for (auto &fn : todo) fn();
    return !todo.empty();
}

static void work(std::function<void()> fn) { std::thread(std::move(fn)).detach(); }

// builder.py with these arguments, by the bundled Python (UTF-8 mode: paths and text in any language); every line it
// prints goes to on_line, cleaned up
static int builder(const std::vector<std::string> &args, const std::function<void(const std::string &)> &on_line,
                   host::Stop &stop) {
    std::vector<std::string> cmd = {python(), "-X", "utf8", "-u", res("builder/builder.py")};
    cmd.insert(cmd.end(), args.begin(), args.end());
    const Uint64 t0 = SDL_GetTicks();
    const int r = host::run(cmd, host::root(), [&](const std::string &l) { on_line(clean(l)); }, stop);
    if (r == -1) host::log("could not start " + python());
    std::string what;
    for (const auto &a : args) what += " " + a;
    host::log("# builder.py" + what + ": exit " + std::to_string(r) + " after " +
              std::to_string((SDL_GetTicks() - t0) / 1000) + " s");
    return r;
}

static void ignore(const std::string &) {}

// --- the files chosen last time: builder\last.txt (UTF-8, the game's on the first line, the update's on the second) -
// (last.txt next to the AppImage on Linux: the builder folder is inside it)
static std::string last_file() { return host::app_dir() == host::root() ? rel("builder/last.txt") : rel("last.txt"); }

static std::vector<std::string> read_last() {
    std::vector<std::string> lines;
    FILE *f = host::open_file(last_file(), "rb");
    if (!f) return lines;
    std::string data(65536, '\0');
    data.resize(fread(&data[0], 1, data.size(), f));
    fclose(f);
    size_t at = 0;
    while (at < data.size()) {
        size_t end = data.find('\n', at);
        if (end == std::string::npos) end = data.size();
        lines.push_back(trim(data.substr(at, end - at)));
        at = end + 1;
    }
    return lines;
}

static void write_last() {
    FILE *f = host::open_file(last_file(), "wb");
    if (!f) return;
    const std::string data = ui.game + "\r\n" + ui.update + "\r\n";
    fwrite(data.data(), 1, data.size(), f);
    fclose(f);
}

// a file's name short enough for its row: the middle left out ("Dragon Ball Fusions…Decrypted).cia")
static std::string short_name(const std::string &path) {
    const std::string name = host::file_name(path);
    std::vector<size_t> at;  // where each character starts (UTF-8)
    for (size_t i = 0; i < name.size(); i++)
        if (((unsigned char)name[i] >> 6) != 2) at.push_back(i);
    const size_t keep_start = 19, keep_end = 14;
    if (at.size() <= keep_start + keep_end + 1) return name;
    return name.substr(0, at[keep_start]) + "\xE2\x80\xA6" + name.substr(at[at.size() - keep_end]);
}

// builder.py's arguments for something that goes with the game (a pack, a save): the game file picked, so that it goes
// with the release that will be built (its folders are named after it)
static std::vector<std::string> for_game(std::vector<std::string> args) {
    if (!ui.game.empty() && host::exists(ui.game)) args.insert(args.end(), {"--base", ui.game});
    return args;
}

static int g_probe_gen = 0;  // (a newer pick makes an older probe's answer stale)

// whether the game file has the update in it already, and its release (a moment: builder.py reads its headers); the update's box
// then greys out. Then whether the files can be used at all, said before anything is added or built. Needs Python, so it
// waits for the startup.
static void probe_game() {
    const int gen = ++g_probe_gen;
    ui.update_in_game = false;
    ui.game_needs_update = false;
    ui.game_release = "";
    ui.file_problem = "";
    if ((ui.game.empty() && ui.update.empty()) || !ui.ready) return;
    const std::string game = ui.game, update = ui.update;
    work([gen, game, update] {
        host::Stop stop;
        std::string what, problem;
        if (!game.empty())
            builder({"--probe", game}, [&](const std::string &l) {
                if (!trim(l).empty()) what = trim(l);
            }, stop);
        std::vector<std::string> args = {"--check-files"};
        if (!game.empty()) args.insert(args.end(), {"--base", game});
        if (!update.empty() && what.substr(0, what.find(' ')) != "merged") args.insert(args.end(), {"--update", update});
        builder(args, [&](const std::string &l) {
            const std::string t = trim(l);
            const size_t at = starts(t, "wrong ") ? t.find(' ', 6) : std::string::npos;  // "wrong update <why>"
            if (at != std::string::npos && at + 1 < t.size()) problem = t.substr(at + 1);
        }, stop);
        post([gen, what, problem] {
            if (gen != g_probe_gen) return;
            ui.file_problem = problem;
            if (!ui.file_problem.empty()) {
                ui.file_problem[0] = (char)toupper((unsigned char)ui.file_problem[0]);
                ui.file_problem += ".";
                host::log("files refused: " + problem);
            }
            const std::string kind = what.substr(0, what.find(' '));
            ui.update_in_game = kind == "merged";
            ui.game_needs_update = kind == "base";
            if (kind.size() < what.size()) ui.game_release = what.substr(kind.size() + 1);
            if (ui.game_release == "other" && kind == "unknown") ui.game_release = "";  // (builder.py says what it is)
            if (ui.update_in_game) host::log("the game file already has the 2.2.0 update in it");
        });
    });
}

static void set_files(const std::string &game, const std::string &update) {
    const bool changed = game != ui.game || update != ui.update;
    ui.game = game;
    ui.update = update;
    ui.game_name = short_name(game);
    ui.update_name = short_name(update);
    if (changed) probe_game();
}

// --- startup: Python, then what is there already, then a newer release ----------------------------------------------
static void start_startup() {
    ui.status = "Getting ready\xE2\x80\xA6";
    ui.status_busy = true;
    ui.status_retry = false;
    work([] {
        host::Stop stop;  // (never stopped: the program ending ends it)
        if (!host::exists(res("builder/builder.py"))) {
            post([] {
                ui.missing = true;
                ui.status = "The builder folder is missing: unpack the whole release first.";
                ui.status_busy = false;
            });
            return;
        }
#ifdef LINUX_HOST
        if (!host::exists(python())) {  // (an AppImage made without its own Python, on a system without python3)
            host::log("no Python: " + python());
            post([] {
                ui.status = "Python 3 is missing: install python3 from your distribution, then try again.";
                ui.status_busy = false;
                ui.status_retry = true;
            });
            return;
        }
#else
        if (!host::exists(python())) {
            host::log("getting Python");
            post([] { ui.status = "Getting Python (about 11 MB, once)\xE2\x80\xA6"; });
            Uint64 last = 0;
            std::string error;
            const bool ok = host::fetch_zip(
                PY_URL, PY_SHA256, "", rel(std::string("tools/") + PY_DIR),
                [&](uint64_t got, uint64_t total) {
                    const Uint64 now = SDL_GetTicks();
                    if (!total || (now - last < 150 && got != total)) return;
                    last = now;
                    const int pct = (int)(got * 100 / total);
                    post([pct] { ui.status = "Getting Python (about 11 MB, once)\xE2\x80\xA6 " + std::to_string(pct) + "%"; });
                },
                stop, error);
            if (!ok) {
                host::log("could not get Python: " + error);
                post([error] {
                    ui.status = "Could not download Python (" + error + ").";
                    ui.status_busy = false;
                    ui.status_retry = true;
                });
                return;
            }
        }
#endif
        // what is there already (both quick: no network)
        const bool built = builder({"--status"}, ignore, stop) == 0;
        std::string pack;
        const bool has_pack = builder({"--pack-status"}, [&](const std::string &l) {
                                  if (!trim(l).empty()) pack = trim(l);
                              }, stop) == 0;
        std::string langs;
        const bool more_langs = builder({"--languages"}, [&](const std::string &l) {
                                    if (!trim(l).empty()) langs = trim(l);
                                }, stop) == 0;
        const bool japanese = builder({"--japanese"}, ignore, stop) == 0;
        bool eu = false;
        builder({"--release"}, [&](const std::string &l) { eu = eu || trim(l) == "European"; }, stop);
        post([built, has_pack, pack, more_langs, langs, japanese, eu] {
            ui.eu_built = eu;
            ui.ready = true;
            probe_game();
            ui.built = built;
            // (the window opened on "ready" if the game looked built: builder.py has the last word)
            if (built && ui.screen == "game") ui.screen = "ready";
            if (!built && ui.screen == "ready") ui.screen = "game";
            ui.pack_installed = has_pack;
            ui.pack_name = pack.empty() ? "A texture pack is installed" : sentence(pack);
            ui.jp_there = japanese;
            ui.lang_more = more_langs;
            ui.lang_names = more_langs && !langs.empty() ? langs : "English";
            ui.status = "Checking for updates\xE2\x80\xA6";
        });
        // a newer release? (it prints "a new version is out: TAG (you have ...)" and ends with 10)
        std::string tag;
        const int r = builder({"--check-update"}, [&](const std::string &l) {
            const size_t at = l.find("a new version is out: ");
            if (at != std::string::npos) {
                tag = l.substr(at + 22);
                tag = tag.substr(0, tag.find(' '));
            }
        }, stop);
        post([r, tag] {
            ui.status = "";
            ui.status_busy = false;
            if (r == 10 && !tag.empty()) {
                ui.new_version = tag;
                ui.update_msg = "Your saves, the tools and the built game stay.";
            }
        });
    });
}

// --- the build ----------------------------------------------------------------------------------------------------
struct StepInfo {
    const char *name;    // in the step list
    const char *title;   // the work screen's heading while it runs
    const char *about;   // the line under it, until the step says more
    double weight;       // its share of the progress bar
    double expect;       // seconds it usually takes, for steps that report no progress of their own (0: they do)
};
// step 0 is only there when the compiler has to be downloaded; 1 to 5 are builder.py's "[n/5]"
static const StepInfo STEPS[] = {
    {"Get the compiler", "Getting the compiler", nullptr, 12, 0},  // (about: the compiler, see step_about)
    {"Read your dump", "Reading your dump", "The game's code and files, read on this PC", 8, 25},
    {"Translate the code", "Translating the code to C", "Every function of the game, rewritten as C", 14, 60},
    {"Compile", "Compiling", "The long part: many minutes on a slower PC", 60, 0},
    {"Link", "Linking", nullptr, 4, 15},
    {"Put it together", "Putting the game together", "The game folder, next to the builder", 2, 5},
};
static const int LAST_STEP = 5;

static std::string step_about(int k) {
    if (STEPS[k].about) return STEPS[k].about;
    return k == 0 ? std::string(cc_about()) + ", downloaded once"
                  : std::string("Joining the compiled code into ") + module_name();
}

struct Progress {
    int first = 1;        // the first step shown (0 with the compiler download)
    int active = -1;      // the step running
    double frac = 0;      // how far into it, when it says (real)
    bool real = false;
    Uint64 t0 = 0, step_t0 = 0;
    std::string error;    // builder.py's "BUILD FAILED: ..." (or the download's)
    std::vector<std::string> log;
};
static Progress prog;
// stops the build (Cancel), or whatever else is running as the one job (never destroyed: a worker may still use it
// while the program ends)
static host::Stop &g_stop = *new host::Stop;

static void show_log() {
    // (the last lines only: thousands of lines of markup would slow the window down; Copy the details has them all)
    const size_t from = prog.log.size() > 400 ? prog.log.size() - 400 : 0;
    std::string rml;
    for (size_t i = from; i < prog.log.size(); i++) {
        const std::string &l = prog.log[i];
        if (starts(l, "[")) rml += "<span class=\"h\">" + escape(l) + "</span><br/>";
        else if (starts(l, "BUILD FAILED") || starts(l, "Could not")) rml += "<span class=\"e\">" + escape(l) + "</span><br/>";
        else rml += escape(l) + "<br/>";
    }
    ui.log_rml = rml;
}

static void set_step(int k) {
    prog.active = k;
    prog.frac = 0;
    prog.real = false;
    prog.step_t0 = SDL_GetTicks();
    for (int i = prog.first; i <= LAST_STEP; i++)
        ui.steps[i - prog.first].state = i < k ? "done" : i == k ? "active" : "todo";
    ui.work_title = STEPS[k].title;
    ui.detail = step_about(k);
}

// the progress bar and the clock (also called every frame: steps without progress of their own creep forward)
static bool update_progress() {
    if (prog.active < 0) return false;
    double total = 0, done = 0;
    const double dt = (SDL_GetTicks() - prog.step_t0) / 1000.0;
    for (int k = prog.first; k <= LAST_STEP; k++) {
        total += STEPS[k].weight;
        if (k < prog.active) done += STEPS[k].weight;
        if (k != prog.active) continue;
        double f = prog.frac;
        if (!prog.real && STEPS[k].expect > 0) f = 0.9 * (1 - exp(-dt / STEPS[k].expect));  // (never past 90%)
        done += STEPS[k].weight * f;
    }
    const int pct = std::min(99, (int)(100 * done / total));
    char bar[32];
    snprintf(bar, sizeof bar, "%.1f%%", 100 * done / total);
    const std::string elapsed = duration((SDL_GetTicks() - prog.t0) / 1000);
    const bool changed = pct != ui.percent || bar != ui.bar_width || elapsed != ui.elapsed;
    ui.percent = pct;
    ui.bar_width = bar;
    ui.elapsed = elapsed;
    return changed;
}

// a line from builder.py (or the download) during a build
static void build_line(const std::string &line) {
    prog.log.push_back(line);
    show_log();
    const std::string t = trim(line);
    int n = 0, of = 0, d = 0, secs = 0, jobs = 0;
    if (sscanf(line.c_str(), "[%d/%d]", &n, &of) == 2 && n >= 1 && n <= LAST_STEP) {  // "[3/5] Compiling it"
        set_step(n);
    } else if (starts(t, "need-key: ")) {  // (an encrypted dump: the error page offers to choose the key file)
        ui.need_key = t.substr(10);
    } else if (starts(t, "BUILD FAILED: ")) {
        prog.error = t.substr(14);
    } else if (!prog.error.empty() && prog.error.back() == ':' && !t.empty()) {
        prog.error += " " + t;  // ("compiling x.c failed:" is followed by the compiler's first line, which says why)
    } else if (sscanf(t.c_str(), "%d/%d (%d s)", &d, &of, &secs) == 3 && of > 0) {  // "812/1736 (95 s)"
        prog.frac = (double)d / of;
        prog.real = true;
        ui.detail = "Compiled " + std::to_string(d) + " of " + std::to_string(of) + " files";
    } else if (sscanf(t.c_str(), "%d of %d files, %d at a time", &d, &of, &jobs) == 3) {
        ui.detail = std::to_string(d) + " files to compile, " + std::to_string(jobs) + " at a time";
    } else if (starts(t, "already")) {  // (nothing to redo in this step)
        prog.frac = 1;
        prog.real = true;
        ui.detail = sentence(t);
    } else if (starts(line, "  ") && !t.empty()) {
        ui.detail = sentence(t);
    }
    update_progress();
}

static void build_finished(int r, bool built, bool eu = false, const std::string &langs = "") {
    ui.eu_built = eu;
    ui.lang_more = !langs.empty();
    ui.lang_names = langs.empty() ? "English" : langs;
    ui.busy = false;
    ui.cancelling = false;
    ui.built = built;
    ui.extracted = extracted();
    const Uint64 secs = (SDL_GetTicks() - prog.t0) / 1000;
    if (r == 0) {
        host::log("build finished in " + duration(secs));
        for (auto &s : ui.steps) s.state = "done";
        ui.percent = 100;
        ui.bar_width = "100%";
        ui.screen = "done";
        ui.done_detail = "Built in " + duration(secs) + ". The game is in the fuseport folder, next to the builder. Your original game files aren't needed any more: you can move or delete them.";
    } else if (r == host::CANCELLED) {
        host::log("build stopped");
        ui.screen = ui.built ? "ready" : "build";
        ui.status = "Build stopped. Building again picks up where it left off.";
    } else {
        if (prog.active >= prog.first) ui.steps[prog.active - prog.first].state = "fail";
        std::string last;
        for (auto it = prog.log.rbegin(); it != prog.log.rend() && last.empty(); ++it) last = trim(*it);
        ui.screen = "error";
        ui.work_title = "The build did not finish";
        ui.error = !prog.error.empty() ? sentence(prog.error)
                   : r == -1           ? "Could not start Python (" + python() + ")."
                   : !last.empty()     ? last
                                       : "builder.py stopped with code " + std::to_string(r) + ".";
        ui.copied = false;
    }
    prog.active = -1;
}

// the compiler's archive into tools\: by the host on Windows (and in the demo); on Linux by builder.py --fetch, whose
// "fetch <bytes> <total>" lines are the progress and whose last other line says why, if it fails
static bool fetch_tool(const char *url, const char *sum, const std::string &inner, const std::string &dir,
                       const std::function<void(uint64_t, uint64_t)> &progress, host::Stop &stop, std::string &error) {
#ifndef LINUX_HOST
    return host::fetch_zip(url, sum, inner, dir, progress, stop, error);
#else
    std::string last;
    host::log("  downloading " + std::string(url));
    const int r = builder({"--fetch", url, sum, inner, dir}, [&](const std::string &l) {
        unsigned long long got = 0, total = 0;
        if (sscanf(l.c_str(), "fetch %llu %llu", &got, &total) == 2) progress(got, total);
        else if (!trim(l).empty()) last = trim(l);
    }, stop);
    if (r == 0) return true;
    error = r == host::CANCELLED ? "stopped" : r == -1 ? "could not start Python" : last;
    if (starts(error, "Could not download it: ")) error = error.substr(23);
    if (error.empty()) error = "builder.py stopped with code " + std::to_string(r);
    return false;
#endif
}

static std::string g_key_file;  // a key file the player just chose for an encrypted dump (passed once, then kept)

static void start_build() {
    if (!can_build()) return;
    std::vector<std::string> args = {"--out", rel("fuseport"), "--tools", rel("tools"), "--cc", compiler()};
    if (!g_key_file.empty()) args.insert(args.end(), {"--key", g_key_file});
    g_key_file.clear();
    ui.need_key = "";
    // the chosen files when there are some (builder.py reads them again only if they changed), else the dump already
    // extracted
    // (a chosen file that is no longer there, moved or on a drive that is gone, is forgotten, and said so)
    std::string gone;
    if (!ui.game.empty() && !host::exists(ui.game)) gone = ui.game;
    if (!ui.update.empty() && !host::exists(ui.update)) gone = gone.empty() ? ui.update : gone;
    if (!gone.empty()) {
        set_files(host::exists(ui.game) ? ui.game : "", host::exists(ui.update) ? ui.update : "");
        write_last();
        host::log("no longer there: " + gone);
    }
    if (!ui.game.empty()) {
        args.insert(args.end(), {"--base", ui.game});
        if (!ui.update.empty() && !ui.update_in_game) args.insert(args.end(), {"--update", ui.update});
    }
    else if (!ui.extracted) {
        ui.screen = "game";
        ui.solo = false;
        ui.status = host::file_name(gone) + " is no longer there: choose it again.";
        ui.status_busy = false;
        return;
    }
    const bool need_cc = !host::exists(compiler());

    ui.busy = true;
    ui.cancelling = false;
    ui.screen = "work";
    ui.status = "";
    ui.copied = false;
    prog = Progress{};
    prog.first = need_cc ? 0 : 1;
    prog.t0 = SDL_GetTicks();
    ui.steps.clear();
    for (int k = prog.first; k <= LAST_STEP; k++) ui.steps.push_back({STEPS[k].name, "todo"});
    set_step(prog.first);
    ui.percent = 0;
    ui.bar_width = "0%";
    show_log();
    g_follow_log = true;
    g_stop.reset();
    host::log("--- building (FuseportBuilder " + ui.version + ")");

    work([args, need_cc] {
        int r = 0;
        if (need_cc) {
            Uint64 last = 0;
            std::string error;
            const bool ok = fetch_tool(
                CC_URL, CC_SHA256, CC_INNER, rel(std::string("tools/") + CC_DIR),
                [&](uint64_t got, uint64_t total) {
                    const Uint64 now = SDL_GetTicks();
                    if (now - last < 100 && got != total) return;
                    last = now;
                    post([got, total] {
                        prog.frac = total ? (double)got / total : 0;
                        prog.real = true;
                        ui.detail = std::string(linux_ui() ? "Zig" : "llvm-mingw") + ", downloaded once: " + megabytes(got) +
                                    (total ? " of " + megabytes(total) : std::string()) + " MB";
                        update_progress();
                    });
                },
                g_stop, error);
            if (!ok) {
                r = g_stop.requested() ? host::CANCELLED : 1;
                post([error] {
                    prog.error = "Could not download the compiler: " + error + ". Check your internet connection.";
                    build_line(prog.error);
                });
            }
        }
        if (r == 0) r = builder(args, [](const std::string &l) { post([l] { build_line(l); }); }, g_stop);
        host::Stop again;
        const bool built = r == 0 || builder({"--status"}, ignore, again) == 0;
        bool eu = false;
        std::string langs;
        builder({"--release"}, [&](const std::string &l) { eu = eu || trim(l) == "European"; }, again);
        if (builder({"--languages"}, [&](const std::string &l) {
                if (!trim(l).empty()) langs = trim(l);
            }, again) != 0) langs = "";
        post([r, built, eu, langs] { build_finished(r, built, eu, langs); });
    });
}

// --- a newer release ----------------------------------------------------------------------------------------------
static void start_update() {
    if (ui.busy || !ui.ready) return;
    ui.busy = true;
    ui.updating = true;
    ui.update_failed = false;
    ui.update_msg = "Downloading the new version\xE2\x80\xA6";
    host::log("--- updating to " + ui.new_version);
    work([] {
        host::Stop stop;
        std::string last;
        const int r = builder({"--self-update"}, [&](const std::string &l) {
            const std::string t = trim(l);
            if (t.empty()) return;
            last = t;
            post([t] { ui.update_msg = t; });
        }, stop);
        post([r, last] {
            if (r == 0) {
                // the new builder takes over (this one was renamed to FuseportBuilder.old.exe by builder.py, and
                // the new one deletes it when it starts)
                ui.update_msg = "Updated. Starting the new builder\xE2\x80\xA6";
                if (host::launch(host::self(), host::root())) {
                    g_quit = true;
                } else {
                    ui.update_msg = std::string("Updated: close this window and start ") +
                                    (linux_ui() ? "the builder" : "FuseportBuilder.exe") + " again.";
                    ui.updating = false;  // (busy stays: this window's files were replaced)
                }
            } else {
                ui.busy = false;
                ui.updating = false;
                ui.update_failed = true;
                // (without the sums a damaged download is told by: they fill the strip, and builder.log has them)
                ui.update_msg = "The update did not install" + (last.empty() ? std::string() : ": " + last.substr(0, last.find(" (SHA-256"))) +
                                ". You can keep using this version.";
            }
        });
    });
}

// --- the texture pack ---------------------------------------------------------------------------------------------
static void start_add_pack(const std::string &path) {
    if (ui.busy || !ui.ready || path.empty()) return;
    ui.busy = true;
    ui.pack_busy = true;
    ui.pack_msg = "Adding " + host::file_name(path) + "\xE2\x80\xA6";
    ui.pack_msg_kind = "";
    host::log("--- adding the texture pack " + path);
    work([add = for_game({"--add-pack", path}), status = for_game({"--pack-status"})] {
        host::Stop stop;
        std::string last, name;
        const int r = builder(add, [&](const std::string &l) {
            const std::string t = trim(l);
            if (t.empty()) return;
            last = t;
            post([t] { ui.pack_msg = sentence(t); });
        }, stop);
        const bool has = builder(status, [&](const std::string &l) {
            if (!trim(l).empty()) name = trim(l);
        }, stop) == 0;
        post([r, last, has, name] {
            ui.busy = false;
            ui.pack_busy = false;
            ui.pack_installed = has;
            ui.pack_name = name.empty() ? "A texture pack is installed" : sentence(name);
            if (r == 0) {
                ui.pack_msg = "Texture pack added. Turn it off and on in the game's settings (Esc, Picture) or with F4.";
                ui.pack_msg_kind = "ok";
            } else {
                ui.pack_msg = last.empty() ? "The texture pack could not be added." : sentence(last);
                ui.pack_msg_kind = "bad";
            }
        });
    });
}

// --- more languages ----------------------------------------------------------------------------------------------
static void start_add_languages(const std::string &path) {
    if (ui.busy || !ui.ready || path.empty()) return;
    ui.busy = true;
    ui.lang_busy = true;
    ui.lang_msg = "Adding the languages from " + host::file_name(path) + "\xE2\x80\xA6";
    ui.lang_msg_kind = "";
    host::log("--- adding the languages from " + path);
    work([path] {
        host::Stop stop;
        std::string last, names;
        const int r = builder({"--add-languages", path}, [&](const std::string &l) {
            const std::string t = trim(l);
            // (an encrypted update without the keys: the message after this line says what to do; the page has no
            // key picker, the build page does, and the keys chosen there are used here too)
            if (t.empty() || starts(t, "need-key:")) return;
            last = t;
            post([t] { ui.lang_msg = sentence(t); });
        }, stop);
        const bool more = builder({"--languages"}, [&](const std::string &l) {
            if (!trim(l).empty()) names = trim(l);
        }, stop) == 0;
        post([r, last, more, names] {
            ui.busy = false;
            ui.lang_busy = false;
            ui.lang_more = more;
            ui.lang_names = more && !names.empty() ? names : "English";
            if (r == 0) {
                ui.lang_msg = "Languages added. Choose one in the game's settings (Esc, Game); it applies from the next start.";
                ui.lang_msg_kind = "ok";
            } else {
                ui.lang_msg = last.empty() ? "The languages could not be added." : sentence(last);
                ui.lang_msg_kind = "bad";
            }
        });
    });
}

// --- the Japanese copy --------------------------------------------------------------------------------------------
static const char *const kJapaneseAdded = "Added. The game shows them from its next start; its setting \"Original scenes and signs\" turns them off.";
static void start_add_japanese(const std::string &path) {
    if (ui.busy || !ui.ready || path.empty()) return;
    ui.busy = true;
    ui.jp_busy = true;
    ui.jp_msg = "Reading " + host::file_name(path) + "\xE2\x80\xA6";
    ui.jp_msg_kind = "";
    host::log("--- adding the original signs and sounds from " + path);
    work([path] {
        host::Stop stop;
        std::string last;
        const int r = builder({"--add-japanese", path}, [&](const std::string &l) {
            const std::string t = trim(l);
            if (t.empty() || starts(t, "need-key:")) return;  // (as for the languages)
            last = t;
            post([t] { ui.jp_msg = sentence(t); });
        }, stop);
        const bool there = builder({"--japanese"}, [](const std::string &) {}, stop) == 0;
        post([r, last, there] {
            ui.busy = false;
            ui.jp_busy = false;
            ui.jp_there = there;
            ui.jp_msg = r == 0 ? kJapaneseAdded : last.empty() ? "The Japanese copy could not be added." : sentence(last);
            ui.jp_msg_kind = r == 0 ? "ok" : "bad";
        });
    });
}

// --- saves --------------------------------------------------------------------------------------------------------
static Save save_of(const std::string &path) {
    std::string lower = path;
    for (char &c : lower) c = (char)tolower((unsigned char)c);
    const char *label = lower.find("azahar") != std::string::npos    ? "Azahar"
                        : lower.find("lime3ds") != std::string::npos ? "Lime3DS"
                        : lower.find("citra") != std::string::npos   ? "Citra"
                                                                      : "A save folder";
    return {label, path};
}

static bool looks_like_path(const std::string &t) {
    return (t.size() > 2 && t[1] == ':' && (t[2] == '\\' || t[2] == '/')) || starts(t, "\\\\") || starts(t, "/");
}

static void start_find_saves() {
    if (ui.busy || !ui.ready) return;
    ui.busy = true;
    ui.save_busy = true;
    ui.save_msg = "Looking for saves\xE2\x80\xA6";
    ui.save_msg_kind = "";
    work([args = for_game({"--find-saves"})] {
        host::Stop stop;
        std::vector<std::string> found;  // (one folder per line; anything else it says is not a candidate)
        builder(args, [&](const std::string &l) {
            if (looks_like_path(trim(l))) found.push_back(trim(l));
        }, stop);
        post([found] {
            ui.busy = false;
            ui.save_busy = false;
            ui.saves_searched = true;
            ui.saves.clear();
            for (const auto &f : found) ui.saves.push_back(save_of(f));
            ui.save_sel = found.empty() ? -1 : 0;
            ui.save_msg = "";
        });
    });
}

static void start_import_save(const std::string &folder) {
    if (ui.busy || !ui.ready || folder.empty()) return;
    ui.busy = true;
    ui.save_busy = true;
    ui.save_msg = "Bringing the save over\xE2\x80\xA6";
    ui.save_msg_kind = "";
    host::log("--- importing the save from " + folder);
    work([folder, args = for_game({"--import-save", folder})] {
        host::Stop stop;
        std::string last;
        const int r = builder(args, [&](const std::string &l) {
            if (!trim(l).empty()) last = trim(l);
        }, stop);
        post([r, last, folder] {
            ui.busy = false;
            ui.save_busy = false;
            if (r == 0) {
                const Rml::String label = save_of(folder).label;
                ui.save_done = true;
                ui.save_from = label == "A save folder" ? "Brought over from a folder" : "Brought over from " + label;
            }
            ui.save_msg = !last.empty() ? sentence(last) : r == 0 ? "The save was brought over." : "The save could not be brought over.";
            ui.save_msg_kind = r == 0 ? "ok" : "bad";
        });
    });
}

// --- the player's clicks (data-event-click in builder.rml) --------------------------------------------------------
static void on_pick(host::Pick what) {
    if (ui.busy || (what == host::Pick::Update && ui.update_in_game)) return;
    const std::string p = host::pick_file(g_window, what, what == host::Pick::Game ? ui.game : ui.update);
    if (p.empty()) return;
    if (what == host::Pick::Game) set_files(p, ui.update);
    else set_files(ui.game, p);
    write_last();
}

static void play() {
    static Uint64 last;  // (a second press while the game starts must not start it twice)
    if (last && SDL_GetTicks() - last < 4000) return;
    last = SDL_GetTicks();
    if (!host::launch(game_exe(), rel("fuseport")))
        ui.status = linux_ui() ? "Could not start fuseport/fuseport.sh." : "Could not start fuseport\\fuseport.exe.";
}

static void open_folder() { host::open(host::exists(rel("fuseport")) ? rel("fuseport") : host::root()); }

static void cancel() {
    if (!ui.busy || ui.cancelling || ui.screen != "work") return;
    ui.cancelling = true;
    ui.work_title = "Stopping the build";
    ui.detail = "";
    g_stop.request();
}

static void copy_log() {
    std::string text = "fuseport builder " + ui.version + "\n" + (ui.error.empty() ? "" : ui.error + "\n") + "\n";
    for (const auto &l : prog.log) text += l + "\n";
    SDL_SetClipboardText(text.c_str());
    ui.copied = true;
}

// a file or folder dropped on the window goes where it fits
static void on_drop(const std::string &path) {
    if (ui.busy || !(wiz_step(ui.screen) || ui.screen == "ready")) return;
    const size_t dot = path.find_last_of('.');
    std::string ext = dot != std::string::npos && path.find_first_of("\\/", dot) == std::string::npos ? path.substr(dot) : "";
    for (char &c : ext) c = (char)tolower((unsigned char)c);
    host::log("# dropped a file (" + (ext.empty() ? std::string("no extension") : ext) + ") on " + ui.screen);
    if (ext == ".3ds" || ext == ".cci" || ext == ".cia") {
        if (ext == ".cia") set_files(ui.game, path);
        else set_files(path, ui.update);
        write_last();
        ui.screen = "game";
        ui.solo = false;
    } else if (ext == ".zip" || ext == ".rar" || ext == ".7z" || ui.screen == "pack") {
        if (ui.screen == "ready") ui.solo = true;
        if (ui.screen == "ready" || wiz_step(ui.screen)) ui.screen = "pack";
        if (!ui.ready) {  // still getting ready: say so instead of dropping it silently
            ui.pack_msg = "Still getting ready. Drop the pack again in a moment.";
            ui.pack_msg_kind = "";
            return;
        }
        start_add_pack(path);
    } else if (ui.screen == "saves") {
        ui.saves.insert(ui.saves.begin(), save_of(path));
        ui.save_sel = 0;
        ui.saves_searched = true;
    }
}

// --- moving between the pages -------------------------------------------------------------------------------------
static void show_page(const Rml::String &screen) {
    ui.screen = screen;
    if (screen == "build") ui.need_cc = !host::exists(compiler());
}

// Next and Skip: on to the following page (both the same: the pack and the save were done when chosen)
static void next_page() {
    if (ui.busy || ui.solo) return;
    if (ui.screen == "game" && !can_next()) {
        host::log("# (not yet: the game's files are not chosen)");
        return;
    }
    const int step = wiz_step(ui.screen);
    if (step >= 1 && step <= 3) show_page(step == 1 ? "pack" : step == 2 ? "saves" : "build");
}

static void prev_page() {
    if (ui.busy) return;
    if (ui.screen == "pack") show_page("game");
    else if (ui.screen == "saves") show_page("pack");
    else if (ui.screen == "build") show_page("saves");
    else if (ui.screen == "done") show_page(ui.built ? "ready" : "build");
    else if (ui.screen == "error") show_page("build");
}

static void bind_model(Rml::Context *context) {
    Rml::DataModelConstructor c = context->CreateDataModel("b");
    if (auto s = c.RegisterStruct<Step>()) {
        s.RegisterMember("name", &Step::name);
        s.RegisterMember("state", &Step::state);
    }
    c.RegisterArray<std::vector<Step>>();
    if (auto s = c.RegisterStruct<Save>()) {
        s.RegisterMember("label", &Save::label);
        s.RegisterMember("path", &Save::path);
    }
    c.RegisterArray<std::vector<Save>>();
    c.Bind("screen", &ui.screen);
    c.Bind("solo", &ui.solo);
    c.Bind("save_done", &ui.save_done);
    c.Bind("save_from", &ui.save_from);
    c.Bind("need_cc", &ui.need_cc);
    // (what the window says differently on Linux: the compiler, where builder.log is, a note that it is less tested)
    c.BindFunc("linux", [](Rml::Variant &v) { v = linux_ui(); });
    c.BindFunc("cc_about", [](Rml::Variant &v) { v = Rml::String(cc_about()); });
    c.BindFunc("save_dir", [](Rml::Variant &v) { v = Rml::String(linux_ui() ? "fuseport/save" : "fuseport\\save"); });
    c.BindFunc("log_where", [](Rml::Variant &v) {
        v = Rml::String(!linux_ui() ? "next to FuseportBuilder.exe" : getenv("APPIMAGE") ? "next to the AppImage"
                                                                                       : "in the builder's folder");
    });
    c.Bind("version", &ui.version);
    c.Bind("support", &ui.support);
    c.Bind("status", &ui.status);
    c.Bind("status_busy", &ui.status_busy);
    c.Bind("status_retry", &ui.status_retry);
    c.Bind("ready", &ui.ready);
    c.Bind("missing", &ui.missing);
    c.Bind("busy", &ui.busy);
    c.Bind("built", &ui.built);
    c.Bind("extracted", &ui.extracted);
    c.Bind("game", &ui.game);
    c.Bind("update", &ui.update);
    c.Bind("game_name", &ui.game_name);
    c.Bind("update_name", &ui.update_name);
    c.Bind("new_version", &ui.new_version);
    c.Bind("update_msg", &ui.update_msg);
    c.Bind("need_key", &ui.need_key);
    c.Bind("game_release", &ui.game_release);
    c.Bind("file_problem", &ui.file_problem);
    c.Bind("eu_built", &ui.eu_built);
    c.BindFunc("game_where", [](Rml::Variant &v) {
        v = Rml::String(ui.game_release == "US" ? "USA" : ui.game_release == "European" ? "Europe"
                        : ui.game_release == "Japanese" ? "Japan" : "USA or Europe");
    });
    c.Bind("update_in_game", &ui.update_in_game);
    c.Bind("game_needs_update", &ui.game_needs_update);
    c.Bind("updating", &ui.updating);
    c.Bind("update_failed", &ui.update_failed);
    c.Bind("work_title", &ui.work_title);
    c.Bind("detail", &ui.detail);
    c.Bind("elapsed", &ui.elapsed);
    c.Bind("bar_width", &ui.bar_width);
    c.Bind("log_rml", &ui.log_rml);
    c.Bind("percent", &ui.percent);
    c.Bind("steps", &ui.steps);
    c.Bind("show_log", &ui.show_log);
    c.Bind("cancelling", &ui.cancelling);
    c.Bind("done_detail", &ui.done_detail);
    c.Bind("error", &ui.error);
    c.Bind("copied", &ui.copied);
    c.Bind("pack_installed", &ui.pack_installed);
    c.Bind("pack_busy", &ui.pack_busy);
    c.Bind("pack_name", &ui.pack_name);
    c.Bind("pack_msg", &ui.pack_msg);
    c.Bind("pack_msg_kind", &ui.pack_msg_kind);
    c.Bind("jp_there", &ui.jp_there);
    c.Bind("jp_busy", &ui.jp_busy);
    c.Bind("jp_msg", &ui.jp_msg);
    c.Bind("jp_msg_kind", &ui.jp_msg_kind);
    c.Bind("lang_more", &ui.lang_more);
    c.Bind("lang_busy", &ui.lang_busy);
    c.Bind("lang_names", &ui.lang_names);
    c.Bind("lang_msg", &ui.lang_msg);
    c.Bind("lang_msg_kind", &ui.lang_msg_kind);
    c.Bind("saves", &ui.saves);
    c.Bind("save_sel", &ui.save_sel);
    c.Bind("saves_searched", &ui.saves_searched);
    c.Bind("save_busy", &ui.save_busy);
    c.Bind("save_msg", &ui.save_msg);
    c.Bind("save_msg_kind", &ui.save_msg_kind);
    c.BindFunc("can_build", [](Rml::Variant &v) { v = can_build(); });
    c.BindFunc("can_next", [](Rml::Variant &v) { v = can_next(); });
    c.BindFunc("wiz", [](Rml::Variant &v) { v = wiz_step(ui.screen); });

    // (every click can change anything: the whole model is refreshed after each, see the main loop)
    auto on = [&c](const char *name, void (*fn)()) {
        c.BindEventCallback(name, [fn, name](Rml::DataModelHandle, Rml::Event &, const Rml::VariantList &) {
            // (what the player did, in order, for a report; and whether it was a moment when the click does nothing)
            host::log(std::string("# clicked ") + name + (ui.busy ? " (while busy)" : !ui.ready ? " (before ready)" : ""));
            fn();
        });
    };
    on("pick_game", [] { on_pick(host::Pick::Game); });
    on("pick_update", [] { on_pick(host::Pick::Update); });
    on("pick_key", [] {  // (an encrypted dump: the player's own key file, then the build again)
        if (ui.busy) return;
        const std::string p = host::pick_file(g_window, host::Pick::Key, "");
        if (p.empty()) return;
        host::log("key file chosen: " + host::file_name(p));
        g_key_file = p;
        start_build();
    });
    on("build", start_build);
    on("play", play);
    on("open_folder", open_folder);
    on("cancel", cancel);
    on("toggle_log", [] {
        ui.show_log = !ui.show_log;
        g_follow_log = true;
    });
    on("copy_log", copy_log);
    on("next", next_page);
    on("skip", next_page);
    on("back", prev_page);
    on("done_solo", [] {
        if (ui.busy) return;
        ui.solo = false;
        show_page(ui.built ? "ready" : "game");
    });
    on("open_pack_page", [] {
        if (ui.busy) return;
        ui.solo = true;
        show_page("pack");
    });
    on("open_langs_page", [] {
        if (ui.busy) return;
        ui.solo = true;
        show_page("langs");
    });
    on("add_languages", [] {
        if (!ui.busy && ui.ready) start_add_languages(host::pick_file(g_window, host::Pick::EuUpdate, ""));
    });
    on("open_japanese_page", [] {
        if (ui.busy) return;
        ui.solo = true;
        show_page("japanese");
    });
    on("add_japanese", [] {
        if (!ui.busy && ui.ready) start_add_japanese(host::pick_file(g_window, host::Pick::JpGame, ""));
    });
    on("open_saves_page", [] {
        if (ui.busy) return;
        ui.solo = true;
        show_page("saves");
    });
    // the step indicator: back to a page already passed (go('pack'))
    c.BindEventCallback("go", [](Rml::DataModelHandle, Rml::Event &, const Rml::VariantList &args) {
        const Rml::String to = args.empty() ? "" : args[0].Get<Rml::String>();
        host::log("# clicked go(" + to + ")" + (ui.busy ? " (while busy)" : ""));
        if (!ui.busy && wiz_step(to) && wiz_step(to) < wiz_step(ui.screen)) show_page(to);
    });
    on("update_now", start_update);
    on("retry_startup", start_startup);
    on("open_pack_link", [] { host::open(PACK_URL); });
    on("open_support", [] { if (*SUPPORT_URL) host::open(SUPPORT_URL); });
    on("add_pack_zip", [] {
        if (!ui.busy && ui.ready) start_add_pack(host::pick_file(g_window, host::Pick::Pack, ""));
    });
    on("add_pack_folder", [] {
        if (!ui.busy && ui.ready) start_add_pack(host::pick_folder(g_window, "The folder of the unpacked texture pack"));
    });
    on("find_saves", start_find_saves);
    on("browse_save", [] {
        if (ui.busy || !ui.ready) return;
        const std::string p = host::pick_folder(g_window, "The save folder of Dragon Ball Fusions (Azahar or Citra)");
        if (p.empty()) return;
        ui.saves.insert(ui.saves.begin(), save_of(p));
        ui.save_sel = 0;
        ui.saves_searched = true;
        ui.save_msg = "";
    });
    on("import_save", [] {
        if (ui.save_sel >= 0 && ui.save_sel < (int)ui.saves.size()) start_import_save(ui.saves[ui.save_sel].path);
    });
    g_model = c.GetModelHandle();
}

// --- RmlUi's files and pictures -----------------------------------------------------------------------------------
// The window's files, by paths relative to the ui folder (opened through host::open_file: the release folder may
// have any characters in its path, which plain fopen does not take on Windows).
class UiFiles : public Rml::FileInterface {
public:
    Rml::FileHandle Open(const Rml::String &path) override {
        return (Rml::FileHandle)host::open_file(host::join(host::ui_dir(), path), "rb");
    }
    void Close(Rml::FileHandle f) override { fclose((FILE *)f); }
    size_t Read(void *buf, size_t size, Rml::FileHandle f) override { return fread(buf, 1, size, (FILE *)f); }
    bool Seek(Rml::FileHandle f, long offset, int origin) override { return fseek((FILE *)f, offset, origin) == 0; }
    size_t Tell(Rml::FileHandle f) override { return (size_t)ftell((FILE *)f); }
};

static bool read_ui_file(const std::string &name, std::vector<unsigned char> &data) {
    FILE *f = host::open_file(host::join(host::ui_dir(), name), "rb");
    if (!f) return false;
    fseek(f, 0, SEEK_END);
    data.resize((size_t)ftell(f));
    fseek(f, 0, SEEK_SET);
    const bool ok = fread(data.data(), 1, data.size(), f) == data.size();
    fclose(f);
    return ok;
}

// The OpenGL 3 renderer, with pictures loaded by stb_image (PNG and JPEG are all the window uses).
class Renderer : public RenderInterface_GL3 {
public:
    Rml::TextureHandle LoadTexture(Rml::Vector2i &dims, const Rml::String &source) override {
        std::vector<unsigned char> data;
        if (!read_ui_file(source, data)) return {};
        int w = 0, h = 0, n = 0;
        unsigned char *px = stbi_load_from_memory(data.data(), (int)data.size(), &w, &h, &n, 4);
        if (!px) return {};
        // RmlUi blends with premultiplied alpha
        for (size_t i = 0; i < (size_t)w * h * 4; i += 4)
            for (int c = 0; c < 3; c++) px[i + c] = (unsigned char)(px[i + c] * px[i + 3] / 255);
        dims = {w, h};
        const Rml::TextureHandle t = GenerateTexture({px, (size_t)w * h * 4}, dims);
        stbi_image_free(px);
        return t;
    }
};

// the fonts (Inter, OFL): kept in memory for as long as RmlUi runs
static std::vector<std::vector<unsigned char>> g_fonts;

static void load_font(const char *file, const char *family, Rml::Style::FontStyle style, int weight) {
    g_fonts.emplace_back();
    if (!read_ui_file(std::string("fonts/") + file, g_fonts.back())) {
        host::log(std::string("missing font ") + file);
        return;
    }
    Rml::LoadFontFace({g_fonts.back().data(), g_fonts.back().size()}, family, style, (Rml::Style::FontWeight)weight);
}

static void set_window_icon(SDL_Window *window) {
    std::vector<unsigned char> data;
    if (!read_ui_file("icon.png", data)) return;
    int w = 0, h = 0, n = 0;
    unsigned char *px = stbi_load_from_memory(data.data(), (int)data.size(), &w, &h, &n, 4);
    if (!px) return;
    if (SDL_Surface *s = SDL_CreateSurfaceFrom(w, h, SDL_PIXELFORMAT_RGBA32, px, w * 4)) {
        SDL_SetWindowIcon(window, s);
        SDL_DestroySurface(s);
    }
    stbi_image_free(px);
}

// --- the demo's screenshots (Linux only) --------------------------------------------------------------------------
#ifdef FUSEPORT_DEMO
// FUSEPORT_SHOT=out.png FUSEPORT_SHOT_SCREEN=<scene>: the window in one state, saved as a picture. The scenes set the
// state directly; "live" runs the simulated startup and build instead and shoots after FUSEPORT_SHOT_DELAY seconds.
// FUSEPORT_SHOT_MOUSE=x,y puts the mouse there first (in pixels; x,y,click presses it), and FUSEPORT_SHOT_KEYS presses
// keys: t (Tab), e (Enter), l r u d (the arrows). FUSEPORT_SHOT_SET puts messages in place (demo_set).
static void demo_input(Rml::Context *context) {
    if (const char *m = getenv("FUSEPORT_SHOT_MOUSE")) {
        int x = 0, y = 0;
        char what[8] = "";
        sscanf(m, "%d,%d,%7s", &x, &y, what);
        context->ProcessMouseMove(x, y, 0);
        if (what[0]) {
            context->ProcessMouseButtonDown(0, 0);
            context->ProcessMouseButtonUp(0, 0);
        }
    }
    for (const char *k = getenv("FUSEPORT_SHOT_KEYS"); k && *k; k++) {
        using namespace Rml::Input;
        const KeyIdentifier key = *k == 't' ? KI_TAB : *k == 'e' ? KI_RETURN : *k == 'l' ? KI_LEFT : *k == 'r' ? KI_RIGHT
                                  : *k == 'u' ? KI_UP : KI_DOWN;
        context->ProcessKeyDown(key, 0);
        context->ProcessKeyUp(key, 0);
        g_model.DirtyAllVariables();
        context->Update();
    }
}

static void demo_scene(const std::string &scene) {
    ui.ready = true;
    ui.status = "";
    ui.status_busy = false;
    ui.screen = "game";
    const bool files = scene != "game" && scene != "fresh" && scene != "game-merged" &&
                       scene != "game-european" && scene != "game-japanese";
    if (scene == "game-european" || scene == "game-japanese") {
        const bool eu = scene == "game-european";
        set_files(eu ? "D:\\Dumps\\Dragon Ball Fusions (Europe) (Decrypted).3ds" : "D:\\Dumps\\Dragon Ball Fusions (Japan).3ds", "");
        ++g_probe_gen;
        ui.game_release = eu ? "European" : "Japanese";
        ui.game_needs_update = eu;
    }
    if (scene == "game-merged") {  // (a game file with the update in it: the update's box greyed out)
        set_files("D:\\Dumps\\Dragon Ball Fusions (USA) (v2.2.0) (Decrypted).3ds", "");
        ++g_probe_gen;  // (no probe in the demo)
        ui.update_in_game = true;
    }
    if (files)
        set_files("D:\\Dumps\\Dragon Ball Fusions (USA) (Decrypted).3ds",
                  "D:\\Dumps\\Dragon Ball Fusions (USA) (Update 2.2.0) (Decrypted).cia");
    auto with_pack = [] {
        ui.pack_installed = true;
        ui.pack_name = "Dragon Ball Fusions 4K Textures";
    };
    auto with_saves = [] {
        ui.saves_searched = true;
        ui.saves = {save_of("D:\\Emulators\\Azahar\\user\\sdmc\\Nintendo 3DS\\0000\\0000\\title\\00040000\\001aa900\\data"),
                    save_of("D:\\Emulators\\Citra\\user\\sdmc\\Nintendo 3DS\\0000\\0000\\title\\00040000\\001aa900\\data")};
        ui.save_sel = 0;
    };
    if (scene == "fresh") {
        ui.ready = false;
        ui.status = "Getting Python (about 11 MB, once)\xE2\x80\xA6 42%";
        ui.status_busy = true;
    } else if (scene == "ready" || scene == "ready-all" || scene == "solo-pack" || scene == "solo-saves" ||
               scene == "solo-langs" || scene == "solo-langs-on" || scene == "solo-japanese" || scene == "solo-japanese-on" ||
               scene == "ready-european") {
        ui.built = true;
        ui.extracted = true;
        ui.screen = "ready";
        if (scene == "ready-european") {
            ui.eu_built = ui.lang_more = true;
        }
        if (scene == "ready-all") {
            with_pack();
            ui.save_done = true;
            ui.save_from = "Brought over from Azahar";
            ui.lang_more = true;
            ui.lang_names = "English, French, German, Italian, Spanish";
        }
        if (scene == "solo-pack") {
            ui.solo = true;
            ui.screen = "pack";
            with_pack();
        } else if (scene == "solo-saves") {
            ui.solo = true;
            ui.screen = "saves";
            with_saves();
        } else if (scene == "solo-japanese" || scene == "solo-japanese-on") {
            ui.solo = true;
            ui.screen = "japanese";
            if (scene == "solo-japanese-on") {
                ui.jp_there = true;
                ui.jp_msg = kJapaneseAdded;
                ui.jp_msg_kind = "ok";
            }
        } else if (scene == "solo-langs" || scene == "solo-langs-on") {
            ui.solo = true;
            ui.screen = "langs";
            if (scene == "solo-langs-on") {
                ui.lang_more = true;
                ui.lang_names = "English, French, German, Italian, Spanish";
                ui.lang_msg = "Languages added. Choose one in the game's settings (Esc, Game); it applies from the next start.";
                ui.lang_msg_kind = "ok";
            }
        }
    } else if (scene == "banner") {
        ui.new_version = "v0.2.0";
        ui.update_msg = "Your saves, the tools and the built game stay.";
    } else if (scene == "pack" || scene == "pack-on") {
        ui.screen = "pack";
        if (scene == "pack-on") {
            with_pack();
            ui.pack_msg = "Texture pack added. Turn it off and on in the game's settings (Esc, Picture) or with F4.";
            ui.pack_msg_kind = "ok";
        }
    } else if (scene == "pack-busy") {
        ui.screen = "pack";
        ui.busy = ui.pack_busy = true;
        ui.pack_msg = "Adding Dragon Ball Fusions 4K Textures.rar\xE2\x80\xA6";
    } else if (scene == "saves" || scene == "saves-none" || scene == "saves-new") {
        ui.screen = "saves";
        if (scene == "saves") {
            with_saves();
            ui.save_msg = "Imported the save: 3 files";
            ui.save_msg_kind = "ok";
            ui.save_done = true;
            ui.save_from = "Brought over from Azahar";
        } else if (scene == "saves-none") {
            ui.saves_searched = true;
        }
    } else if (scene == "build" || scene == "build-all") {
        ui.screen = "build";
        ui.need_cc = scene == "build";
        if (scene == "build-all") {
            with_pack();
            ui.save_done = true;
            ui.save_from = "Brought over from Azahar";
        }
    } else if (scene == "work" || scene == "work-log" || scene == "error" || scene == "error-key" || scene == "done") {
        ui.busy = scene != "error" && scene != "done";
        ui.screen = "work";
        prog = Progress{};
        prog.first = 0;
        prog.t0 = SDL_GetTicks() - 192000;
        for (int k = 0; k <= LAST_STEP; k++) ui.steps.push_back({STEPS[k].name, "todo"});
        const char *lines[] = {"", "[1/5] Reading your dump", "  the update (its code and files)...",
                               "  the game (its files)...", "", "[2/5] Translating the game's code to C", "",
                               "[3/5] Compiling it", "  1736 of 1736 files, 7 at a time (this is the long part: minutes)"};
        for (const char *l : lines) build_line(l);
        for (int d = 4; d <= 812; d += 4) build_line("  " + std::to_string(d) + "/1736 (" + std::to_string(d / 9) + " s)");
        ui.show_log = scene == "work-log" || scene == "error" || scene == "error-key";
        if (scene == "error-key") {
            for (const char *l : {"need-key: boot9.bin",
                                  "BUILD FAILED: the game file is still encrypted (Dragon Ball Fusions (USA).3ds). The "
                                  "builder can decrypt it with your own 3DS's boot9.bin (GodMode9 saves it from the [M:] "
                                  "drive): choose it, or put it next to the file. Or use a decrypted dump (GodMode9: open "
                                  "the file, \"Decrypt file\")."})
                build_line(l);
            build_finished(1, false);
        } else if (scene == "error") {
            for (const char *l : {"", "BUILD FAILED: compiling code_0203.c failed:",
                                  "code_0203.c:1:10: fatal error: 'cpu.h' file not found", "1 error generated."})
                build_line(l);
            build_finished(1, false);
        } else if (scene == "done") {
            prog.t0 = SDL_GetTicks() - 372000;
            build_finished(0, true);
        }
    } else if (scene == "missing") {
        ui.ready = false;
        ui.missing = true;
        ui.status = "The builder folder is missing: unpack the whole release first.";
        set_files("", "");
    }
}

// FUSEPORT_SHOT_SET="file_problem=words;;jp_msg=words": any message in its place on the scene's page
static void demo_set() {
    std::string all = getenv("FUSEPORT_SHOT_SET") ? getenv("FUSEPORT_SHOT_SET") : "";
    const std::pair<const char *, Rml::String *> fields[] = {
        {"file_problem", &ui.file_problem}, {"status", &ui.status}, {"update_msg", &ui.update_msg}, {"new_version", &ui.new_version},
        {"pack_msg", &ui.pack_msg}, {"pack_msg_kind", &ui.pack_msg_kind}, {"lang_msg", &ui.lang_msg}, {"lang_msg_kind", &ui.lang_msg_kind},
        {"jp_msg", &ui.jp_msg}, {"jp_msg_kind", &ui.jp_msg_kind}, {"save_msg", &ui.save_msg}, {"save_msg_kind", &ui.save_msg_kind},
        {"error", &ui.error}, {"work_title", &ui.work_title}, {"detail", &ui.detail}};
    ++g_probe_gen;  // (the pretended check of the files takes nothing back)
    while (!all.empty()) {
        const size_t end = all.find(";;"), eq = all.find('=');
        const std::string one = all.substr(0, end);
        for (const auto &[name, at] : fields)
            if (eq != std::string::npos && one.substr(0, eq) == name) *at = one.substr(eq + 1);
        if (one == "status_retry") ui.status_retry = true;
        if (one == "cancelling") ui.cancelling = true;
        if (one == "update_failed") ui.update_failed = true;
        all = end == std::string::npos ? "" : all.substr(end + 2);
    }
}

static void save_shot(const char *file, int w, int h) {
    std::vector<unsigned char> px((size_t)w * h * 4);
    glPixelStorei(GL_PACK_ALIGNMENT, 1);
    glReadPixels(0, 0, w, h, GL_RGBA, GL_UNSIGNED_BYTE, px.data());
    for (size_t i = 3; i < px.size(); i += 4) px[i] = 255;
    stbi_flip_vertically_on_write(1);
    stbi_write_png(file, w, h, 4, px.data(), w * 4);
}
#endif

// --- the window ---------------------------------------------------------------------------------------------------
static std::string read_version() {
    FILE *f = host::open_file(res("version.txt"), "rb");
    if (!f) return "";
    char buf[64] = "";
    const size_t n = fread(buf, 1, sizeof buf - 1, f);
    fclose(f);
    std::string v = trim(std::string(buf, n).substr(0, std::string(buf, n).find_first_of("\r\n")));
    if (starts(v, "\xEF\xBB\xBF")) v = v.substr(3);  // (a BOM)
    return v.empty() ? "" : "Version " + v;
}

// the scale for dp (1 at 100%, 1.5 at 150%): Windows' setting for the window's display (FUSEPORT_SCALE overrides it,
// to look at other scales)
static float display_scale(SDL_Window *window) {
    if (const char *s = getenv("FUSEPORT_SCALE")) return (float)atof(s);
    const float scale = window ? SDL_GetWindowDisplayScale(window) : SDL_GetDisplayContentScale(SDL_GetPrimaryDisplay());
    return scale > 0 ? scale : 1;
}

static void set_min_size(SDL_Window *window) {
    // (in window coordinates, which are pixels on Windows: the content scale, not the pixel density)
    float s = getenv("FUSEPORT_SCALE") ? display_scale(window) : SDL_GetDisplayContentScale(SDL_GetDisplayForWindow(window));
    if (s <= 0) s = 1;
    SDL_SetWindowMinimumSize(window, (int)(MIN_W * s), (int)(MIN_H * s));
}

static int run_app() {
    host::init();
    host::remove_file(rel("FuseportBuilder.old.exe"));  // (left by an update, see builder.py; still running if the
                                                        // update has only just started this one: then next time)
    ui.version = read_version();
    host::log("FuseportBuilder started (" + (ui.version.empty() ? std::string("no version.txt") : ui.version) + ")");

    SDL_SetMainReady();
    SDL_SetHint(SDL_HINT_MOUSE_FOCUS_CLICKTHROUGH, "1");  // (a click on the window that is not in front counts)
    if (!SDL_Init(SDL_INIT_VIDEO)) {
        host::log(std::string("SDL_Init: ") + SDL_GetError());
        return 1;
    }
    g_wake_event = SDL_RegisterEvents(1);

    SDL_GL_SetAttribute(SDL_GL_CONTEXT_PROFILE_MASK, SDL_GL_CONTEXT_PROFILE_CORE);
    SDL_GL_SetAttribute(SDL_GL_CONTEXT_MAJOR_VERSION, 3);
    SDL_GL_SetAttribute(SDL_GL_CONTEXT_MINOR_VERSION, 3);
    SDL_GL_SetAttribute(SDL_GL_DOUBLEBUFFER, 1);

    const float start_scale = display_scale(nullptr);
    int win_w = WIN_W, win_h = WIN_H;
#ifdef FUSEPORT_DEMO
    if (const char *size = getenv("FUSEPORT_SIZE")) sscanf(size, "%dx%d", &win_w, &win_h);  // (in dp, e.g. 860x600)
#endif
    SDL_PropertiesID props = SDL_CreateProperties();
    SDL_SetStringProperty(props, SDL_PROP_WINDOW_CREATE_TITLE_STRING, "fuseport builder");
    SDL_SetNumberProperty(props, SDL_PROP_WINDOW_CREATE_X_NUMBER, SDL_WINDOWPOS_CENTERED);
    SDL_SetNumberProperty(props, SDL_PROP_WINDOW_CREATE_Y_NUMBER, SDL_WINDOWPOS_CENTERED);
    SDL_SetNumberProperty(props, SDL_PROP_WINDOW_CREATE_WIDTH_NUMBER, (int)(win_w * start_scale));
    SDL_SetNumberProperty(props, SDL_PROP_WINDOW_CREATE_HEIGHT_NUMBER, (int)(win_h * start_scale));
    SDL_SetBooleanProperty(props, SDL_PROP_WINDOW_CREATE_OPENGL_BOOLEAN, true);
    SDL_SetBooleanProperty(props, SDL_PROP_WINDOW_CREATE_RESIZABLE_BOOLEAN, true);
    SDL_SetBooleanProperty(props, SDL_PROP_WINDOW_CREATE_HIGH_PIXEL_DENSITY_BOOLEAN, true);
    SDL_SetBooleanProperty(props, SDL_PROP_WINDOW_CREATE_HIDDEN_BOOLEAN, true);  // (shown once drawn: no white flash)
    g_window = SDL_CreateWindowWithProperties(props);
    SDL_DestroyProperties(props);
    SDL_GLContext gl = g_window ? SDL_GL_CreateContext(g_window) : nullptr;
    if (!gl || !RmlGL3::Initialize()) {
        host::log(std::string("no OpenGL 3.3: ") + SDL_GetError());
        SDL_ShowSimpleMessageBox(SDL_MESSAGEBOX_ERROR, "fuseport builder",
                                 "This window needs OpenGL 3.3, which your graphics driver does not offer.\n"
                                 "Update the graphics driver (the game itself needs Vulkan) and try again.",
                                 nullptr);
        return 1;
    }
    SDL_GL_MakeCurrent(g_window, gl);
    SDL_GL_SetSwapInterval(1);
    host::setup_window(g_window);
    set_min_size(g_window);
    {
        int pw = 0, ph = 0;
        SDL_GetWindowSizeInPixels(g_window, &pw, &ph);
        host::log("# window " + std::to_string(pw) + "x" + std::to_string(ph) + " pixels, display scale " +
                  std::to_string((int)(display_scale(g_window) * 100)) + "%, video driver " +
                  (SDL_GetCurrentVideoDriver() ? SDL_GetCurrentVideoDriver() : "?"));
    }

    {  // (RmlUi's objects end before the GL context does)
        Renderer renderer;
        SystemInterface_SDL system;
        UiFiles files;
        if (!renderer) {
            host::log("the OpenGL renderer did not start");
            return 1;
        }
        {  // the graphics card and its driver, for builder.log (the game itself needs Vulkan from the same driver)
#ifdef _WIN32
            using GetString = const unsigned char *(__stdcall *)(unsigned int);  // (OpenGL's calling convention)
#else
            using GetString = const unsigned char *(*)(unsigned int);
#endif
            const auto get = reinterpret_cast<GetString>(SDL_GL_GetProcAddress("glGetString"));
            if (get) {
                auto str = [&](unsigned int what) {
                    const unsigned char *v = get(what);
                    return v ? std::string((const char *)v) : std::string("?");
                };
                host::log("# graphics: " + str(0x1F01) + " (" + str(0x1F00) + "), OpenGL " + str(0x1F02));  // (renderer, vendor, version)
            }
        }
        system.SetWindow(g_window);
        Rml::SetSystemInterface(&system);
        Rml::SetRenderInterface(&renderer);
        Rml::SetFileInterface(&files);
        Rml::Initialise();
        load_font("Inter-Regular.otf", "Inter", Rml::Style::FontStyle::Normal, 400);
        load_font("Inter-SemiBold.otf", "Inter", Rml::Style::FontStyle::Normal, 600);
        load_font("Inter-Bold.otf", "Inter", Rml::Style::FontStyle::Normal, 700);
        load_font("InterDisplay-ExtraBold.otf", "Inter Display", Rml::Style::FontStyle::Normal, 800);
        load_font("InterDisplay-BlackItalic.otf", "Inter Display", Rml::Style::FontStyle::Italic, 900);
        set_window_icon(g_window);

        int pw = 0, ph = 0;
        SDL_GetWindowSizeInPixels(g_window, &pw, &ph);
        renderer.SetViewport(pw, ph);
        Rml::Context *context = Rml::CreateContext("main", {pw, ph});
        context->SetDensityIndependentPixelRatio(display_scale(g_window));
        bind_model(context);

        // the files chosen last time, if they are still there
        const std::vector<std::string> last = read_last();
        set_files(last.size() >= 1 && !last[0].empty() && host::exists(last[0]) ? last[0] : "",
                  last.size() >= 2 && !last[1].empty() && host::exists(last[1]) ? last[1] : "");
        ui.extracted = extracted();
        // a game already built opens on "ready" (the startup checks with builder.py, and changes it if not)
        ui.screen = host::exists(rel("fuseport/build/built.json")) ? "ready" : "game";

        const char *shot = nullptr;
        std::string scene;
        double shot_delay = 0;
#ifdef FUSEPORT_DEMO
        shot = getenv("FUSEPORT_SHOT");
        scene = getenv("FUSEPORT_SHOT_SCREEN") ? getenv("FUSEPORT_SHOT_SCREEN") : "game";
        if (getenv("FUSEPORT_SHOT_DELAY")) shot_delay = atof(getenv("FUSEPORT_SHOT_DELAY"));
        if (scene == "live-build")  // (the demo's made-up files, as if picked)
            set_files(host::pick_file(nullptr, host::Pick::Game, ""), host::pick_file(nullptr, host::Pick::Update, ""));
        if (!shot || starts(scene, "live")) start_startup();
        else demo_scene(scene), demo_set();
#else
        start_startup();
#endif

        Rml::ElementDocument *doc = context->LoadDocument("builder.rml");
        if (!doc) {
            host::log("could not load builder\\ui\\builder.rml");
            SDL_ShowSimpleMessageBox(SDL_MESSAGEBOX_ERROR, "fuseport builder",
                                     "The builder's files are missing (builder\\ui): unpack the whole release again.",
                                     g_window);
            return 1;
        }
        doc->Show();

        const Uint64 t_start = SDL_GetTicks();
        int frames = 0;
        bool shown = false, live_build_started = false;
        Rml::Element *log_view = nullptr;  // (the log on screen last time, and how many lines it had)
        size_t log_seen = 0;
        while (!g_quit) {
            // sleep until something happens: an event, a worker's post, the clock of the work screen, an animation
            // (not more often than about 60 times a second, whatever the animations ask for; and only now and
            // then while the window cannot be seen, when nothing is drawn)
            const bool unseen =
                shown && (SDL_GetWindowFlags(g_window) & (SDL_WINDOW_MINIMIZED | SDL_WINDOW_OCCLUDED | SDL_WINDOW_HIDDEN));
            double wait = ui.screen == "work" ? 0.25 : 1.0;
            if (!unseen) wait = std::max(0.016, std::min(wait, context->GetNextUpdateDelay()));
            if (shot) wait = 0.016;
            SDL_Event ev;
            if (SDL_WaitEventTimeout(&ev, (Sint32)(wait * 1000))) {
                do {
                    switch (ev.type) {
                    case SDL_EVENT_QUIT:
                        // (closing during a build stops it, which loses nothing; an update, a pack or a save being
                        // put in place is let finish first, so no folder is left half swapped)
                        if (ui.updating || ui.pack_busy || ui.save_busy || ui.lang_busy || ui.jp_busy) {
                            g_quit_pending = true;
                            ui.status = "Closing as soon as this is done\xE2\x80\xA6";
                            ui.status_busy = true;
                        } else {
                            g_quit = true;
                        }
                        break;
                    case SDL_EVENT_WINDOW_PIXEL_SIZE_CHANGED:
                        renderer.SetViewport(ev.window.data1, ev.window.data2);
                        break;
                    case SDL_EVENT_WINDOW_DISPLAY_SCALE_CHANGED:
                        set_min_size(g_window);
                        break;
                    case SDL_EVENT_DROP_FILE:
                        if (ev.drop.data) on_drop(ev.drop.data);
                        g_model.DirtyAllVariables();
                        break;
                    default:
                        break;
                    }
                    RmlSDL::InputEventHandler(context, g_window, ev);
                    // (a click leaves no focus behind: Enter pressed later must not press that button again)
                    if (ev.type == SDL_EVENT_MOUSE_BUTTON_UP)
                        if (Rml::Element *f = context->GetFocusElement()) f->Blur();
                    if (ev.type == SDL_EVENT_WINDOW_DISPLAY_SCALE_CHANGED)
                        context->SetDensityIndependentPixelRatio(display_scale(g_window));
                } while (SDL_PollEvent(&ev));
            }
            // what the workers posted, the clock; then the whole model is refreshed (clicks change it directly too,
            // and it is small enough to compare every time)
            drain();
            if (g_quit_pending && !ui.updating && !ui.pack_busy && !ui.save_busy && !ui.lang_busy && !ui.jp_busy) g_quit = true;
            if (ui.screen == "work") update_progress();
            g_model.DirtyAllVariables();

            // the log follows its end, unless the player scrolled up to read: looked at while no new lines came
            // (a log just shown starts at its end)
            const char *log_id = ui.screen == "error" ? "errlog" : "worklog";
            Rml::Element *log = doc->GetElementById(log_id);
            if (log != log_view) g_follow_log = true;
            else if (log && prog.log.size() == log_seen)
                g_follow_log = log->GetScrollTop() + log->GetClientHeight() >= log->GetScrollHeight() - 4;
            log_view = log;
            log_seen = prog.log.size();
            context->Update();
            if ((log = doc->GetElementById(log_id)) && g_follow_log) log->SetScrollTop(log->GetScrollHeight());

            if (unseen) continue;
            renderer.Clear();
            renderer.BeginFrame();
            context->Render();
            renderer.EndFrame();
            frames++;
#ifdef FUSEPORT_DEMO
            if (shot && frames == 4) demo_input(context);
            if (scene == "live-build" && ui.ready && !live_build_started) {
                live_build_started = true;
                start_build();
            }
            if (shot && frames > 8 && (SDL_GetTicks() - t_start) / 1000.0 >= shot_delay) {
                save_shot(shot, pw, ph);
                g_quit = true;
            }
#else
            (void)t_start;
            (void)shot_delay;
            (void)live_build_started;
            (void)frames;
#endif
            SDL_GL_SwapWindow(g_window);
            if (!shown) {
                SDL_ShowWindow(g_window);
                shown = true;
            }
            SDL_GetWindowSizeInPixels(g_window, &pw, &ph);
        }
        // a build still running is stopped with this window (its job object would end it anyway)
        if (ui.busy) g_stop.request();
        Rml::Shutdown();
    }
    RmlGL3::Shutdown();
    SDL_GL_DestroyContext(gl);
    SDL_DestroyWindow(g_window);
    SDL_Quit();
    return 0;
}

#ifdef _WIN32
int WINAPI wWinMain(HINSTANCE, HINSTANCE, PWSTR, int) { return run_app(); }
#else
int main() { return run_app(); }
#endif
