// A stand-in for host_win.cpp on Linux, only to look at the builder's window (scripts/build_builder_linux.sh): it
// pretends. Downloads and builder.py are simulated (the same lines builder.py prints, with pauses), the file pickers
// return made-up paths, and nothing is opened or started. The window's files are read from the source tree.
//
// Set up by environment variables:
//   FUSEPORT_DEMO_STATE   fresh (nothing downloaded yet), ready (tools there; the default) or built
//   FUSEPORT_DEMO_WRONG   1: --check-files refuses the update
//   FUSEPORT_DEMO_UPDATE  1: --check-update finds a new version
//   FUSEPORT_DEMO_PACK    1: a texture pack is installed
//   FUSEPORT_DEMO_FAIL    1: the build fails while compiling
//   FUSEPORT_DEMO_SPEED   how many times faster than the default pace (1)
//   FUSEPORT_DEMO_LINUX   1: the window as the Linux builder words it (FuseportBuilder.cpp, linux_ui)
#include "host.h"

#include <SDL3/SDL.h>

#include <chrono>
#include <cstdlib>
#include <set>
#include <sys/stat.h>
#include <thread>

#ifndef FUSEPORT_UI_DIR
#define FUSEPORT_UI_DIR "builder/gui"
#endif

namespace host {

// (never destroyed: workers may still use them while the program ends)
static std::string &g_root = *new std::string;
static std::mutex &g_mutex = *new std::mutex;
// the made-up files and folders that "exist" (and everything under them)
static std::set<std::string> &g_present = *new std::set<std::string>;

static std::string env(const char *name, const char *dflt = "") {
    const char *v = getenv(name);
    return v ? v : dflt;
}

static void present(const std::string &path) {
    std::lock_guard<std::mutex> lock(g_mutex);
    g_present.insert(path);
}

// waits ms (shortened by FUSEPORT_DEMO_SPEED); false if stopped meanwhile
static bool pause(int ms, Stop &stop) {
    const double speed = atof(env("FUSEPORT_DEMO_SPEED", "1").c_str());
    const auto end = std::chrono::steady_clock::now() + std::chrono::milliseconds((int)(ms / (speed > 0 ? speed : 1)));
    while (std::chrono::steady_clock::now() < end) {
        if (stop.requested()) return false;
        std::this_thread::sleep_for(std::chrono::milliseconds(10));
    }
    return !stop.requested();
}

void init() {
    g_root = env("FUSEPORT_DEMO_ROOT", "/tmp/fuseport-demo");
    mkdir(g_root.c_str(), 0755);
    mkdir(join(g_root, "builder").c_str(), 0755);
    if (FILE *f = fopen(join(g_root, "version.txt").c_str(), "w")) {
        fputs("0.1.0\n", f);
        fclose(f);
    }
    present(join(g_root, "builder/builder.py"));
    const std::string state = env("FUSEPORT_DEMO_STATE", "ready");
    if (state != "fresh") {
        present(join(g_root, "tools/python-3.12.8"));
        present(join(g_root, "tools/llvm-mingw-20241217-msvcrt-x86_64"));
    }
    if (state == "built") {
        present(join(g_root, "fuseport/games/dof"));
        present(join(g_root, "fuseport/build/built.json"));
    }
    if (env("FUSEPORT_DEMO_PACK") == "1") present(join(g_root, "fuseport/textures/pack"));
}

std::string root() { return g_root; }
std::string app_dir() { return g_root; }
std::string self() { return join(g_root, "FuseportBuilder.exe"); }
std::string ui_dir() { return env("FUSEPORT_UI", FUSEPORT_UI_DIR); }
std::string join(const std::string &dir, const std::string &rel) { return dir + "/" + rel; }

std::string file_name(const std::string &path) {
    const size_t at = path.find_last_of("\\/");
    return at == std::string::npos ? path : path.substr(at + 1);
}

void setup_window(SDL_Window *) {}
void log(const std::string &line) { fprintf(stderr, "log: %s\n", line.c_str()); }

bool exists(const std::string &path) {
    if (path.compare(0, 3, "D:\\") == 0) return true;  // (the made-up files the pickers return)
    {
        std::lock_guard<std::mutex> lock(g_mutex);
        for (const auto &p : g_present)
            if (path == p || path.compare(0, p.size() + 1, p + "/") == 0) return true;
    }
    struct stat st;
    return stat(path.c_str(), &st) == 0;
}

FILE *open_file(const std::string &path, const char *mode) { return fopen(path.c_str(), mode); }
void remove_file(const std::string &path) { ::remove(path.c_str()); }

// builder.py, simulated: the lines it prints for each flag
int run(const std::vector<std::string> &args, const std::string &, const std::function<void(const std::string &)> &on_line,
        Stop &stop) {
    if (stop.requested()) return CANCELLED;
    std::string flag;
    for (const auto &a : args)
        if (a.compare(0, 2, "--") == 0 && a != "--tools" && a != "--cc") {
            flag = a;
            break;
        }
    auto say = [&](const std::string &l, int ms) {
        on_line(l);
        return pause(ms, stop);
    };
    const bool built = exists(join(g_root, "fuseport/build/built.json"));
    if (flag == "--probe") return 0;  // (nothing read: no build is simulated for it)
    if (flag == "--check-files") {  // (FUSEPORT_DEMO_WRONG: a wrong update was picked)
        if (env("FUSEPORT_DEMO_WRONG") != "1") return 0;
        on_line("wrong update the update file is the game itself, not its 2.2.0 update: choose the 2.2.0 update (.cia) "
                "as the update (or leave it out, if your game file has 2.2.0 in it)");
        return 2;
    }
    if (flag == "--status") return built ? 0 : 1;
    if (flag == "--pack-status") {
        if (!exists(join(g_root, "fuseport/textures/pack"))) return 1;
        on_line("Dragon Ball Fusions 4K Textures (4210 textures)");
        return 0;
    }
    if (flag == "--check-update") {
        if (!pause(1200, stop)) return CANCELLED;
        if (env("FUSEPORT_DEMO_UPDATE") == "1") {
            on_line("  a new version is out: v0.2.0 (you have 0.1.0)");
            return 10;
        }
        on_line("  up to date (0.1.0)");
        return 0;
    }
    if (flag == "--self-update") {
        if (!say("Downloading v0.2.0 (14 MB)...", 2500)) return CANCELLED;
        on_line("Updated to v0.2.0. The game is rebuilt next (only what changed).");
        return 0;
    }
    if (flag == "--add-pack") {
        if (!say("Unpacking the pack...", 2500) || !say("Removing the pack that was there...", 800)) return CANCELLED;
        present(join(g_root, "fuseport/textures/pack"));
        on_line("Texture pack added: turn it on or off in the game's settings (Graphics, or F4).");
        on_line("Dragon Ball Fusions 4K Textures (4210 textures)");
        return 0;
    }
    if (flag == "--find-saves") {
        if (!pause(800, stop)) return CANCELLED;
        on_line("D:\\Emulators\\Azahar\\user\\sdmc\\Nintendo 3DS\\0000\\0000\\title\\00040000\\001aa900\\data");
        on_line("D:\\Emulators\\Citra\\user\\sdmc\\Nintendo 3DS\\0000\\0000\\title\\00040000\\001aa900\\data");
        return 0;
    }
    if (flag == "--import-save") {
        if (!say("Your current save is backed up in D:\\Games\\fuseport\\fuseport\\save\\00040000001aa900\\backup-20261201-141205", 900))
            return CANCELLED;
        on_line("Save imported (4 files).");
        return 0;
    }
    // a build
    const bool fail = env("FUSEPORT_DEMO_FAIL") == "1";
    if (!say("", 0) || !say("[1/5] Reading your dump", 400) || !say("  the update (its code and files)...", 1800) ||
        !say("  the game (its files)...", 2500) || !say("", 0) || !say("[2/5] Translating the game's code to C", 4000) ||
        !say("", 0) || !say("[3/5] Compiling it", 300) ||
        !say("  1736 of 1736 files, 7 at a time (this is the long part: minutes)", 300))
        return CANCELLED;
    for (int d = 4; d <= 1736; d += 4) {
        if (fail && d == 620) {
            on_line("");
            on_line("BUILD FAILED: compiling code_0155.c failed:");
            on_line("code_0155.c:1:10: fatal error: 'cpu.h' file not found");
            on_line("    1 | #include \"cpu.h\"");
            on_line("      |          ^~~~~~~");
            on_line("1 error generated.");
            return 1;
        }
        if (!say("  " + std::to_string(d) + "/1736 (" + std::to_string(d / 12) + " s)", 18)) return CANCELLED;
    }
    if (!say("", 0) || !say("[4/5] Linking dof.dll", 1500) || !say("", 0) ||
        !say("[5/5] Putting the game folder together", 700))
        return CANCELLED;
    present(join(g_root, "fuseport/games/dof"));
    present(join(g_root, "fuseport/build/built.json"));
    on_line("");
    on_line("Done in 2 min. The game is in " + join(g_root, "fuseport") + ": start fuseport.exe.");
    return 0;
}

bool launch(const std::string &exe, const std::string &) {
    fprintf(stderr, "demo: would start %s\n", exe.c_str());
    return true;
}

void open(const std::string &path_or_url) { fprintf(stderr, "demo: would open %s\n", path_or_url.c_str()); }

bool fetch_zip(const std::string &url, const char *, const std::string &, const std::string &final_dir,
               const std::function<void(uint64_t, uint64_t)> &progress, Stop &stop, std::string &error) {
    const uint64_t total = url.find("python") != std::string::npos ? 11000000 : 172000000;
    for (int i = 0; i <= 100; i++) {
        progress(total * i / 100, total);
        if (!pause(url.find("python") != std::string::npos ? 15 : 40, stop)) {
            error = "stopped";
            return false;
        }
    }
    present(final_dir);
    return true;
}

std::string pick_file(SDL_Window *, Pick what, const std::string &) {
    switch (what) {
    case Pick::Game: return "D:\\Dumps\\Dragon Ball Fusions (USA) (Decrypted).3ds";
    case Pick::Update: return "D:\\Dumps\\Dragon Ball Fusions (USA) (Update 2.2.0) (Decrypted).cia";
    case Pick::Pack: return "D:\\Downloads\\Dragon Ball Fusions 4K Textures.rar";
    case Pick::Key: return "D:\\3DS\\boot9.bin";
    case Pick::JpGame: return "D:\\Dumps\\Dragon Ball Fusions (Japan).3ds";
    case Pick::EuUpdate: return "D:\\Dumps\\Dragon Ball Fusions (Europe) (Update 2.2.0).cia";
    }
    return "";
}

std::string pick_folder(SDL_Window *, const char *) { return "D:\\Saves\\Dragon Ball Fusions"; }

}  // namespace host
