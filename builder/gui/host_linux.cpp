// The Linux side of FuseportBuilder (see host.h), for the AppImage (scripts/build_release_linux.sh): programs started
// with posix_spawn in a process group of their own, their output piped back (a Cancel ends the whole group, so also
// the compilers builder.py runs); SDL's file dialogs (the desktop's portal, or zenity / kdialog); xdg-open.
//
// Where things are: app_dir() is the folder this program is in (inside the AppImage, which cannot be written to:
// builder/, version.txt, the Python that may come with it). root() is where the builder writes, as the release folder
// is on Windows: FUSEPORT_HOME if set, else the folder the AppImage is in (the AppImage runtime gives its path as
// APPIMAGE), else app_dir() (the release unpacked from its .tar.gz); a folder that cannot be written to is replaced by
// ~/.local/share/fuseport. builder.py gets it as FUSEPORT_HOME.
//
// Downloads are not done here: builder.py --fetch does them (FuseportBuilder.cpp, fetch_tool).
#include "host.h"

#include <SDL3/SDL.h>

#include <cerrno>
#include <climits>
#include <condition_variable>
#include <csignal>
#include <cstdlib>
#include <cstring>
#include <fcntl.h>
#include <spawn.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <thread>
#include <unistd.h>

extern char **environ;

namespace host {

// (never destroyed: workers may outlive main)
static std::string &g_root = *new std::string;
static std::string &g_app = *new std::string;
static std::string &g_home = *new std::string;  // the player's home folder, written as ~ in builder.log

static std::string parent(const std::string &p) {
    const size_t at = p.find_last_of('/');
    return at == std::string::npos ? "." : at == 0 ? "/" : p.substr(0, at);
}

static bool make_dirs(const std::string &dir) {
    if (dir.empty()) return false;
    struct stat st;
    if (stat(dir.c_str(), &st) == 0) return S_ISDIR(st.st_mode);
    if (!make_dirs(parent(dir)) && parent(dir) != dir) return false;
    return mkdir(dir.c_str(), 0755) == 0 || errno == EEXIST;
}

static bool writable(const std::string &dir) { return make_dirs(dir) && access(dir.c_str(), W_OK) == 0; }

// --- setup --------------------------------------------------------------------------------------------------------
void init() {
    signal(SIGPIPE, SIG_IGN);  // (a program that ends while its output is read: an error, not the end of the builder)
    char buf[PATH_MAX];
    const ssize_t n = readlink("/proc/self/exe", buf, sizeof buf - 1);
    g_app = n > 0 ? parent(std::string(buf, (size_t)n)) : ".";
    if (const char *h = getenv("HOME")) g_home = h;
    const char *home = getenv("FUSEPORT_HOME"), *image = getenv("APPIMAGE");
    g_root = home && *home ? home : image && *image ? parent(image) : g_app;
    if (!writable(g_root)) {  // (an AppImage in a folder of the system's, say)
        const char *xdg = getenv("XDG_DATA_HOME");
        g_root = (xdg && *xdg ? std::string(xdg) : g_home + "/.local/share") + "/fuseport";
        make_dirs(g_root);
    }
    setenv("FUSEPORT_HOME", g_root.c_str(), 1);  // (for builder.py)
    SDL_SetHint(SDL_HINT_APP_ID, "fuseport-builder");  // (the window's name for the desktop: its icon, its group)
}

std::string root() { return g_root; }
std::string app_dir() { return g_app; }

std::string self() {
    const char *image = getenv("APPIMAGE");
    return image && *image ? std::string(image) : join(g_app, "AppRun");
}

std::string ui_dir() { return join(g_app, "builder/ui"); }
std::string join(const std::string &dir, const std::string &rel) { return dir + "/" + rel; }

std::string file_name(const std::string &path) {
    const size_t at = path.find_last_of('/');
    return at == std::string::npos ? path : path.substr(at + 1);
}

void setup_window(SDL_Window *) {}

void log(const std::string &line) {
    static std::mutex &m = *new std::mutex;
    std::lock_guard<std::mutex> lock(m);
    // the player's home folder written as ~ (players share builder.log when they report a problem)
    std::string data = line + "\n";
    for (size_t at; g_home.size() > 1 && (at = data.find(g_home)) != std::string::npos;) data.replace(at, g_home.size(), "~");
    if (FILE *f = fopen(join(g_root, "builder.log").c_str(), "ab")) {
        fwrite(data.data(), 1, data.size(), f);
        fclose(f);
    }
}

// --- files --------------------------------------------------------------------------------------------------------
bool exists(const std::string &path) {
    struct stat st;
    return !path.empty() && stat(path.c_str(), &st) == 0;
}

FILE *open_file(const std::string &path, const char *mode) { return fopen(path.c_str(), mode); }
void remove_file(const std::string &path) { unlink(path.c_str()); }

// --- programs -----------------------------------------------------------------------------------------------------
static void end_group(void *pid) { kill(-(pid_t)(intptr_t)pid, SIGKILL); }

// the environment for a program started on its own (the game, a new builder): without what the AppImage runtime and
// this builder set for themselves
static std::vector<char *> own_environment(std::vector<std::string> &keep) {
    static const char *drop[] = {"APPIMAGE=", "APPDIR=", "ARGV0=", "OWD=", "FUSEPORT_HOME=", nullptr};
    for (char **e = environ; *e; e++) {
        bool skip = false;
        for (const char **d = drop; *d; d++) skip = skip || strncmp(*e, *d, strlen(*d)) == 0;
        if (!skip) keep.push_back(*e);
    }
    std::vector<char *> env;
    for (auto &s : keep) env.push_back(&s[0]);
    env.push_back(nullptr);
    return env;
}

int run(const std::vector<std::string> &args, const std::string &cwd,
        const std::function<void(const std::string &)> &on_line, Stop &stop) {
    if (stop.requested()) return CANCELLED;
    int fds[2];
    if (pipe2(fds, O_CLOEXEC) != 0) return -1;  // (close-on-exec: a program started meanwhile does not hold it open)
    posix_spawn_file_actions_t fa;
    posix_spawn_file_actions_init(&fa);
    posix_spawn_file_actions_addopen(&fa, 0, "/dev/null", O_RDONLY, 0);
    posix_spawn_file_actions_adddup2(&fa, fds[1], 1);
    posix_spawn_file_actions_adddup2(&fa, fds[1], 2);
    posix_spawn_file_actions_addchdir_np(&fa, (cwd.empty() ? g_root : cwd).c_str());
    posix_spawnattr_t at;
    posix_spawnattr_init(&at);
    posix_spawnattr_setflags(&at, POSIX_SPAWN_SETPGROUP);  // (a group of its own, which a Cancel ends whole)
    posix_spawnattr_setpgroup(&at, 0);
    std::vector<char *> argv;
    for (const auto &a : args) argv.push_back(const_cast<char *>(a.c_str()));
    argv.push_back(nullptr);
    pid_t pid = 0;
    const int err = posix_spawnp(&pid, argv[0], &fa, &at, argv.data(), environ);
    posix_spawn_file_actions_destroy(&fa);
    posix_spawnattr_destroy(&at);
    close(fds[1]);
    if (err != 0) {
        close(fds[0]);
        log("  could not start " + args[0] + ": " + strerror(err));
        return -1;
    }
    stop.attach((void *)(intptr_t)pid, end_group);

    std::string pending;
    char buf[4096];
    for (;;) {
        const ssize_t n = read(fds[0], buf, sizeof buf);
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0) break;
        pending.append(buf, (size_t)n);
        size_t at_nl;
        while ((at_nl = pending.find('\n')) != std::string::npos) {
            std::string line = pending.substr(0, at_nl);
            if (!line.empty() && line.back() == '\r') line.pop_back();
            on_line(line);
            pending.erase(0, at_nl + 1);
        }
    }
    if (!pending.empty()) on_line(pending);
    close(fds[0]);
    int status = 0;
    while (waitpid(pid, &status, 0) < 0 && errno == EINTR) {
    }
    stop.detach();
    if (stop.requested()) return CANCELLED;
    return WIFEXITED(status) ? WEXITSTATUS(status) : 1;
}

// starts a program in a session of its own, with no output, and does not wait for it (a thread collects its exit)
static bool spawn_detached(const std::vector<std::string> &args, const std::string &cwd) {
    posix_spawn_file_actions_t fa;
    posix_spawn_file_actions_init(&fa);
    posix_spawn_file_actions_addopen(&fa, 0, "/dev/null", O_RDONLY, 0);
    posix_spawn_file_actions_addopen(&fa, 1, "/dev/null", O_WRONLY, 0);
    posix_spawn_file_actions_addopen(&fa, 2, "/dev/null", O_WRONLY, 0);
    if (!cwd.empty()) posix_spawn_file_actions_addchdir_np(&fa, cwd.c_str());
    posix_spawnattr_t at;
    posix_spawnattr_init(&at);
    posix_spawnattr_setflags(&at, POSIX_SPAWN_SETSID);  // (it outlives the builder, and a Cancel never ends it)
    std::vector<char *> argv;
    for (const auto &a : args) argv.push_back(const_cast<char *>(a.c_str()));
    argv.push_back(nullptr);
    std::vector<std::string> keep;
    std::vector<char *> env = own_environment(keep);
    pid_t pid = 0;
    const int err = posix_spawnp(&pid, argv[0], &fa, &at, argv.data(), env.data());
    posix_spawn_file_actions_destroy(&fa);
    posix_spawnattr_destroy(&at);
    if (err != 0) {
        log("  could not start " + args[0] + ": " + strerror(err));
        return false;
    }
    std::thread([pid] {
        int status;
        while (waitpid(pid, &status, 0) < 0 && errno == EINTR) {
        }
    }).detach();
    return true;
}

bool launch(const std::string &exe, const std::string &cwd) { return spawn_detached({exe}, cwd); }

void open(const std::string &path_or_url) {
    if (path_or_url.compare(0, 8, "https://") == 0 || path_or_url.compare(0, 7, "http://") == 0) {
        if (!SDL_OpenURL(path_or_url.c_str())) log(std::string("# could not open a link: ") + SDL_GetError());
        return;
    }
    if (!spawn_detached({"xdg-open", path_or_url}, ""))
        SDL_OpenURL(("file://" + path_or_url).c_str());
}

// --- pickers ------------------------------------------------------------------------------------------------------
// SDL's dialogs answer later, maybe on another thread: the window waits here for the answer, handling the system's
// events meanwhile (the desktop's portal answers through them) without taking them off the queue
struct Answer {
    std::mutex m;
    bool done = false, failed = false;
    std::string path;
};

static void SDLCALL answered(void *userdata, const char *const *files, int) {
    auto *a = (Answer *)userdata;
    std::lock_guard<std::mutex> lock(a->m);
    if (!files) a->failed = true;
    else if (files[0]) a->path = files[0];
    a->done = true;
}

static std::string ask(SDL_Window *owner, SDL_FileDialogType type, const char *title, const char *what,
                       const SDL_DialogFileFilter *filters, int nfilters, const std::string &initial) {
    auto *a = new Answer;  // (kept if the dialog never answers: the callback may still come)
    SDL_PropertiesID props = SDL_CreateProperties();
    SDL_SetPointerProperty(props, SDL_PROP_FILE_DIALOG_WINDOW_POINTER, owner);
    SDL_SetStringProperty(props, SDL_PROP_FILE_DIALOG_TITLE_STRING, title);
    if (filters) {
        SDL_SetPointerProperty(props, SDL_PROP_FILE_DIALOG_FILTERS_POINTER, (void *)filters);
        SDL_SetNumberProperty(props, SDL_PROP_FILE_DIALOG_NFILTERS_NUMBER, nfilters);
    }
    if (!initial.empty() && exists(initial)) SDL_SetStringProperty(props, SDL_PROP_FILE_DIALOG_LOCATION_STRING, initial.c_str());
    SDL_ShowFileDialogWithProperties(type, answered, a, props);
    SDL_DestroyProperties(props);
    for (;;) {
        {
            std::lock_guard<std::mutex> lock(a->m);
            if (a->done) break;
        }
        SDL_PumpEvents();
        SDL_Delay(15);
    }
    if (a->failed) {
        log(std::string("# ") + what + " dialog failed: " + SDL_GetError());
        SDL_ShowSimpleMessageBox(SDL_MESSAGEBOX_WARNING, "fuseport builder",
                                 "No file chooser could be opened on this desktop.\n"
                                 "Drop the file or folder on the builder's window instead (or install zenity, "
                                 "or your desktop's xdg-desktop-portal).",
                                 owner);
    } else if (a->path.empty()) {
        log(std::string("# ") + what + " dialog cancelled");
    }
    const std::string path = a->path;
    delete a;
    return path;
}

std::string pick_file(SDL_Window *owner, Pick what, const std::string &initial) {
    // (static: SDL reads the filters until the dialog answers)
    static const SDL_DialogFileFilter game[] = {{"3DS game (.3ds, .cci, .cia)", "3ds;cci;cia"}, {"All files", "*"}};
    static const SDL_DialogFileFilter update[] = {{"3DS update (.cia)", "cia"}, {"All files", "*"}};
    static const SDL_DialogFileFilter pack[] = {{"Texture pack (.zip, .rar, .7z)", "zip;rar;7z"}, {"All files", "*"}};
    static const SDL_DialogFileFilter key[] = {{"3DS key file (boot9.bin, aes_keys.txt, seeddb.bin)", "bin;txt"}, {"All files", "*"}};
    switch (what) {
    case Pick::Game:
        return ask(owner, SDL_FILEDIALOG_OPENFILE, "Dragon Ball Fusions (USA or Europe), decrypted .3ds / .cci", "game", game, 2, initial);
    case Pick::Update:
        return ask(owner, SDL_FILEDIALOG_OPENFILE, "Dragon Ball Fusions update 2.2.0, decrypted .cia", "update", update, 2,
                   initial);
    case Pick::Pack:
        return ask(owner, SDL_FILEDIALOG_OPENFILE, "The texture pack you downloaded (.zip, .rar or .7z)", "pack", pack, 2,
                   initial);
    case Pick::EuUpdate:
        return ask(owner, SDL_FILEDIALOG_OPENFILE, "Dragon Ball Fusions (Europe) update 2.2.0, .cia", "eu update", update, 2,
                   initial);
    case Pick::JpGame:
        return ask(owner, SDL_FILEDIALOG_OPENFILE, "Dragon Ball Fusions (Japan), .3ds / .cci / .cia", "japanese game", game, 2,
                   initial);
    case Pick::Key:
        return ask(owner, SDL_FILEDIALOG_OPENFILE, "Your own 3DS's key file (boot9.bin, aes_keys.txt or seeddb.bin)", "key", key, 2,
                   initial);
    }
    return "";
}

std::string pick_folder(SDL_Window *owner, const char *title) {
    return ask(owner, SDL_FILEDIALOG_OPENFOLDER, title, "folder", nullptr, 0, "");
}

}  // namespace host
