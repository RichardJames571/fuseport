// What FuseportBuilder.exe needs from the system, behind one small interface: files, running programs, downloads,
// file pickers, the shell. host_win.cpp is the real one on Windows, host_linux.cpp on Linux (FuseportBuilder in the
// AppImage); host_demo.cpp is a stand-in for Linux that only pretends (simulated downloads and builds, made-up paths),
// so the window can be looked at and screenshotted there.
//
// All text is UTF-8. Paths are full paths in the platform's own form (host::join builds them).
#pragma once

#include <atomic>
#include <cstdint>
#include <cstdio>
#include <functional>
#include <mutex>
#include <string>
#include <vector>

struct SDL_Window;

namespace host {

// --- stopping work from another thread -------------------------------------------------------------------------
// A worker runs one program or download at a time; the UI thread stops it with request(). What runs is attached with
// the function that ends it at once: a program is killed with everything it started (on Windows its job object, so a
// Cancel also stops the compilers builder.py runs), a download has its connection closed (instead of waiting for the
// next block, which can take as long as the network timeout).
class Stop {
public:
    using EndFn = void (*)(void *handle);

    void request() {
        std::lock_guard<std::mutex> lock(m_);
        requested_ = true;
        end_attached();
    }
    bool requested() const { return requested_; }
    void reset() { requested_ = false; }
    // what request() ends while it runs (ended at once if a stop was already requested)
    void attach(void *handle, EndFn end) {
        std::lock_guard<std::mutex> lock(m_);
        handle_ = handle;
        end_ = end;
        ended_ = false;
        if (requested_) end_attached();
    }
    // true if request() ended it (for a download: its handle is then already closed, and must not be closed again)
    bool detach() {
        std::lock_guard<std::mutex> lock(m_);
        handle_ = nullptr;
        end_ = nullptr;
        return ended_;
    }

private:
    void end_attached() {
        if (handle_ && end_ && !ended_) {
            end_(handle_);
            ended_ = true;
        }
    }
    std::mutex m_;
    std::atomic<bool> requested_{false};
    void *handle_ = nullptr;
    EndFn end_ = nullptr;
    bool ended_ = false;
};

// --- setup --------------------------------------------------------------------------------------------------------
void init();                 // first thing in main (finds the release folder, COM on Windows)
std::string root();          // the folder the builder writes to: the tools, the game, builder.log (Windows: the
                             // release folder, where FuseportBuilder.exe is; Linux: the folder the AppImage is in)
std::string app_dir();       // the release's own files, builder\ and version.txt: root() on Windows; on Linux the
                             // folder FuseportBuilder is in (inside the AppImage, read-only, when run from one)
std::string self();          // what starts the builder again after an update (FuseportBuilder.exe; the AppImage)
std::string ui_dir();        // the window's files (builder\ui in the release)
std::string join(const std::string &dir, const std::string &rel);  // rel written with '/'
std::string file_name(const std::string &path);                    // the last part of a path
void setup_window(SDL_Window *window);  // dark title bar on Windows 11
void log(const std::string &line);      // a line in builder.log next to the exe

// --- files --------------------------------------------------------------------------------------------------------
bool exists(const std::string &path);
FILE *open_file(const std::string &path, const char *mode);  // fopen for a UTF-8 path
void remove_file(const std::string &path);

// --- programs -----------------------------------------------------------------------------------------------------
const int CANCELLED = -2;
// Runs args[0] (a full path) with the other arguments in the folder cwd, without a console window, and waits for it.
// Every line it prints (stdout and stderr, UTF-8) goes to on_line as it comes. Returns its exit code, -1 if it could
// not be started, CANCELLED if stop.request() ended it.
int run(const std::vector<std::string> &args, const std::string &cwd,
        const std::function<void(const std::string &)> &on_line, Stop &stop);
// Starts a program and does not wait (the game; a new builder after an update). False if it could not be started.
bool launch(const std::string &exe, const std::string &cwd);
void open(const std::string &path_or_url);  // a folder in Explorer, a link in the browser

// --- the tools ----------------------------------------------------------------------------------------------------
// Downloads the zip at url, checks it against the SHA-256 want_sum (empty: logged instead of checked) and unpacks it
// (the whole zip, or its folder inner) into final_dir. (Windows and the demo: on Linux builder.py --fetch does this.) progress(got, total) reports the download (total 0 when the
// size is not known). False with a reason in error if it did not work.
bool fetch_zip(const std::string &url, const char *want_sum, const std::string &inner, const std::string &final_dir,
               const std::function<void(uint64_t, uint64_t)> &progress, Stop &stop, std::string &error);

// --- pickers (on the UI thread; they block it until the player chooses) -------------------------------------------
enum class Pick { Game, Update, Pack, Key, EuUpdate, JpGame };
std::string pick_file(SDL_Window *owner, Pick what, const std::string &initial);  // empty if none chosen
std::string pick_folder(SDL_Window *owner, const char *title);                     // empty if none chosen

}  // namespace host
