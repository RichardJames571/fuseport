// The Windows side of FuseportBuilder.exe (see host.h): processes in a job object with their output piped back,
// downloads through WinHTTP with progress, SHA-256 through Windows' own CNG (bcrypt), unpacking with Windows' tar.exe,
// the common file dialogs and the shell.
#include "host.h"

#include <windows.h>
#include <bcrypt.h>
#include <commdlg.h>
#include <dwmapi.h>
#include <objbase.h>
#include <shellapi.h>
#include <shobjidl.h>
#include <winhttp.h>

#include <SDL3/SDL.h>

#include <cwchar>

namespace host {

static std::wstring &g_root = *new std::wstring;  // the release folder (never destroyed: workers may outlive main)

static std::wstring widen(const std::string &s) {
    const int len = MultiByteToWideChar(CP_UTF8, 0, s.data(), (int)s.size(), nullptr, 0);
    std::wstring w(len, L'\0');
    MultiByteToWideChar(CP_UTF8, 0, s.data(), (int)s.size(), w.data(), len);
    return w;
}

static std::string narrow(const std::wstring &w) {
    const int len = WideCharToMultiByte(CP_UTF8, 0, w.data(), (int)w.size(), nullptr, 0, nullptr, nullptr);
    std::string s(len, '\0');
    WideCharToMultiByte(CP_UTF8, 0, w.data(), (int)w.size(), s.data(), len, nullptr, nullptr);
    return s;
}

static bool wexists(const std::wstring &p) { return GetFileAttributesW(p.c_str()) != INVALID_FILE_ATTRIBUTES; }

static std::wstring sys32(const wchar_t *exe) {
    wchar_t buf[MAX_PATH];
    GetSystemDirectoryW(buf, MAX_PATH);
    return std::wstring(buf) + L"\\" + exe;
}

static HWND hwnd_of(SDL_Window *window) {
    if (!window) return nullptr;
    return (HWND)SDL_GetPointerProperty(SDL_GetWindowProperties(window), SDL_PROP_WINDOW_WIN32_HWND_POINTER, nullptr);
}

// --- setup --------------------------------------------------------------------------------------------------------
void init() {
    std::vector<wchar_t> self(32768);
    const DWORD len = GetModuleFileNameW(nullptr, self.data(), (DWORD)self.size());
    g_root.assign(self.data(), len);
    g_root.resize(g_root.find_last_of(L'\\'));
    CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED | COINIT_DISABLE_OLE1DDE);  // (for the file dialogs)
}

std::string root() { return narrow(g_root); }
std::string app_dir() { return root(); }
std::string self() { return join(root(), "FuseportBuilder.exe"); }
std::string ui_dir() { return join(root(), "builder/ui"); }

std::string join(const std::string &dir, const std::string &rel) {
    std::string r = dir + "\\" + rel;
    for (char &c : r)
        if (c == '/') c = '\\';
    return r;
}

std::string file_name(const std::string &path) {
    const size_t at = path.find_last_of("\\/");
    return at == std::string::npos ? path : path.substr(at + 1);
}

void setup_window(SDL_Window *window) {
    HWND hwnd = hwnd_of(window);
    if (!hwnd) return;
    // a dark title bar to go with the dark window: DWMWA_USE_IMMERSIVE_DARK_MODE, 20 on Windows 11 and Windows 10
    // 20H1 and later, 19 before that (ignored where neither is known)
    const BOOL dark = TRUE;
    if (FAILED(DwmSetWindowAttribute(hwnd, 20, &dark, sizeof dark))) DwmSetWindowAttribute(hwnd, 19, &dark, sizeof dark);
}

void log(const std::string &line) {
    HANDLE f = CreateFileW((g_root + L"\\builder.log").c_str(), FILE_APPEND_DATA, FILE_SHARE_READ | FILE_SHARE_WRITE,
                           nullptr, OPEN_ALWAYS, 0, nullptr);
    if (f == INVALID_HANDLE_VALUE) return;
    // the player's user folder written as %USERPROFILE% (players share builder.log when they report a problem)
    std::string data = line + "\n";
    static const std::string home = [] {
        wchar_t buf[MAX_PATH];
        const DWORD n = GetEnvironmentVariableW(L"USERPROFILE", buf, MAX_PATH);
        return n > 3 && n < MAX_PATH ? narrow(std::wstring(buf, n)) : std::string();
    }();
    for (size_t at; !home.empty() && (at = data.find(home)) != std::string::npos;)
        data.replace(at, home.size(), "%USERPROFILE%");
    DWORD n;
    WriteFile(f, data.data(), (DWORD)data.size(), &n, nullptr);
    CloseHandle(f);
}

// --- files --------------------------------------------------------------------------------------------------------
bool exists(const std::string &path) { return wexists(widen(path)); }

FILE *open_file(const std::string &path, const char *mode) { return _wfopen(widen(path).c_str(), widen(mode).c_str()); }

void remove_file(const std::string &path) { DeleteFileW(widen(path).c_str()); }

// a full path in the \\?\ form, which takes paths longer than 260 characters (the tools' folders run deep)
static std::wstring long_path(const std::wstring &p) {
    if (p.compare(0, 4, L"\\\\?\\") == 0) return p;
    if (p.compare(0, 2, L"\\\\") == 0) return L"\\\\?\\UNC\\" + p.substr(2);  // (\\server\share)
    return L"\\\\?\\" + p;
}

// deletes a folder and everything in it (read-only files too; a link inside is removed, not followed); true if it is
// gone (or was never there)
static bool remove_tree_at(const std::wstring &dir) {
    const DWORD attr = GetFileAttributesW(dir.c_str());
    if (attr == INVALID_FILE_ATTRIBUTES) return GetLastError() == ERROR_FILE_NOT_FOUND || GetLastError() == ERROR_PATH_NOT_FOUND;
    if (!(attr & FILE_ATTRIBUTE_DIRECTORY)) {
        SetFileAttributesW(dir.c_str(), FILE_ATTRIBUTE_NORMAL);
        return DeleteFileW(dir.c_str()) != 0;
    }
    bool ok = true;
    if (!(attr & FILE_ATTRIBUTE_REPARSE_POINT)) {
        WIN32_FIND_DATAW fd;
        HANDLE h = FindFirstFileW((dir + L"\\*").c_str(), &fd);
        if (h != INVALID_HANDLE_VALUE) {
            do {
                if (!wcscmp(fd.cFileName, L".") || !wcscmp(fd.cFileName, L"..")) continue;
                ok = remove_tree_at(dir + L"\\" + fd.cFileName) && ok;
            } while (FindNextFileW(h, &fd));
            FindClose(h);
        }
    }
    SetFileAttributesW(dir.c_str(), FILE_ATTRIBUTE_DIRECTORY);
    return RemoveDirectoryW(dir.c_str()) && ok;
}

static bool remove_tree(const std::wstring &dir) {
    if (remove_tree_at(long_path(dir))) return true;
    log("  could not delete " + narrow(dir) + " (error " + std::to_string(GetLastError()) + ")");
    return false;
}

// --- programs -----------------------------------------------------------------------------------------------------
// one argument, quoted as CommandLineToArgvW and the CRT read it back (backslashes before a quote are doubled)
static std::wstring quote(const std::wstring &a) {
    std::wstring r = L"\"";
    size_t bs = 0;
    for (wchar_t c : a) {
        if (c == L'\\') {
            bs++;
            continue;
        }
        r.append(c == L'"' ? bs * 2 + 1 : bs, L'\\');
        bs = 0;
        r += c;
    }
    r.append(bs * 2, L'\\');
    return r + L"\"";
}

static void end_job(void *job) { TerminateJobObject((HANDLE)job, 1); }

int run(const std::vector<std::string> &args, const std::string &cwd,
        const std::function<void(const std::string &)> &on_line, Stop &stop) {
    if (stop.requested()) return CANCELLED;
    std::wstring cmd;
    for (const auto &a : args) cmd += (cmd.empty() ? L"" : L" ") + quote(widen(a));
    const std::wstring exe = widen(args[0]), dir = widen(cwd.empty() ? root() : cwd);

    // its output: one pipe for stdout and stderr; its input: nothing (NUL)
    SECURITY_ATTRIBUTES sa{sizeof sa, nullptr, TRUE};
    HANDLE rd = nullptr, wr = nullptr;
    if (!CreatePipe(&rd, &wr, &sa, 0)) return -1;
    SetHandleInformation(rd, HANDLE_FLAG_INHERIT, 0);
    HANDLE nul = CreateFileW(L"NUL", GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, &sa, OPEN_EXISTING, 0, nullptr);

    // Only these two handles are inherited (a list, not every inheritable handle): two programs can run at once (the
    // update check next to a build), and one holding the other's pipe open would keep that pipe from ever ending.
    HANDLE inherit[2] = {wr, nul};
    SIZE_T size = 0;
    InitializeProcThreadAttributeList(nullptr, 1, 0, &size);
    std::vector<char> attr_buf(size);
    auto attrs = (LPPROC_THREAD_ATTRIBUTE_LIST)attr_buf.data();
    InitializeProcThreadAttributeList(attrs, 1, 0, &size);
    UpdateProcThreadAttribute(attrs, 0, PROC_THREAD_ATTRIBUTE_HANDLE_LIST, inherit,
                              (nul != INVALID_HANDLE_VALUE ? 2 : 1) * sizeof(HANDLE), nullptr, nullptr);
    STARTUPINFOEXW si{};
    si.StartupInfo.cb = sizeof si;
    si.StartupInfo.dwFlags = STARTF_USESTDHANDLES;
    si.StartupInfo.hStdInput = nul != INVALID_HANDLE_VALUE ? nul : nullptr;
    si.StartupInfo.hStdOutput = wr;
    si.StartupInfo.hStdError = wr;
    si.lpAttributeList = attrs;

    // In a job object that kills everything in it when it is closed or stopped: Cancel then also ends the compilers
    // builder.py started, and so does this exe ending for any reason.
    HANDLE job = CreateJobObjectW(nullptr, nullptr);
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION limits{};
    limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
    if (job) SetInformationJobObject(job, JobObjectExtendedLimitInformation, &limits, sizeof limits);

    PROCESS_INFORMATION pi{};
    const BOOL ok = CreateProcessW(exe.c_str(), cmd.data(), nullptr, nullptr, TRUE,
                                   CREATE_NO_WINDOW | CREATE_SUSPENDED | EXTENDED_STARTUPINFO_PRESENT, nullptr,
                                   dir.c_str(), &si.StartupInfo, &pi);
    DeleteProcThreadAttributeList(attrs);
    CloseHandle(wr);  // (its copy stays with the program: the pipe ends when the program and its children do)
    if (nul != INVALID_HANDLE_VALUE) CloseHandle(nul);
    if (!ok) {
        CloseHandle(rd);
        if (job) CloseHandle(job);
        return -1;
    }
    if (job) {
        AssignProcessToJobObject(job, pi.hProcess);
        stop.attach(job, end_job);
    }
    ResumeThread(pi.hThread);

    // its lines, as they come
    std::string pending;
    char buf[4096];
    DWORD n = 0;
    while (ReadFile(rd, buf, sizeof buf, &n, nullptr) && n) {
        pending.append(buf, n);
        size_t at;
        while ((at = pending.find('\n')) != std::string::npos) {
            std::string line = pending.substr(0, at);
            if (!line.empty() && line.back() == '\r') line.pop_back();
            on_line(line);
            pending.erase(0, at + 1);
        }
    }
    if (!pending.empty()) on_line(pending);
    WaitForSingleObject(pi.hProcess, INFINITE);
    DWORD code = 1;
    GetExitCodeProcess(pi.hProcess, &code);
    stop.detach();
    CloseHandle(rd);
    CloseHandle(pi.hProcess);
    CloseHandle(pi.hThread);
    if (job) CloseHandle(job);
    return stop.requested() ? CANCELLED : (int)code;
}

bool launch(const std::string &exe, const std::string &cwd) {
    std::wstring cmd = quote(widen(exe));
    STARTUPINFOW si{};
    si.cb = sizeof si;
    PROCESS_INFORMATION pi{};
    if (!CreateProcessW(widen(exe).c_str(), cmd.data(), nullptr, nullptr, FALSE, 0, nullptr, widen(cwd).c_str(), &si,
                        &pi))
        return false;
    CloseHandle(pi.hProcess);
    CloseHandle(pi.hThread);
    return true;
}

void open(const std::string &path_or_url) {
    ShellExecuteW(nullptr, L"open", widen(path_or_url).c_str(), nullptr, nullptr, SW_SHOWNORMAL);
}

// --- the tools ----------------------------------------------------------------------------------------------------
// the SHA-256 of a file (Windows' own CNG), in lowercase hex; empty if it cannot be read
static std::string sha256(const std::wstring &file) {
    HANDLE f = CreateFileW(file.c_str(), GENERIC_READ, FILE_SHARE_READ, nullptr, OPEN_EXISTING,
                           FILE_FLAG_SEQUENTIAL_SCAN, nullptr);
    if (f == INVALID_HANDLE_VALUE) return "";
    BCRYPT_ALG_HANDLE alg = nullptr;
    BCRYPT_HASH_HANDLE h = nullptr;
    std::string out;
    if (BCRYPT_SUCCESS(BCryptOpenAlgorithmProvider(&alg, BCRYPT_SHA256_ALGORITHM, nullptr, 0)) &&
        BCRYPT_SUCCESS(BCryptCreateHash(alg, &h, nullptr, 0, nullptr, 0, 0))) {
        std::vector<UCHAR> buf(1 << 20);
        DWORD n = 0;
        bool ok = true;
        for (;;) {
            if (!ReadFile(f, buf.data(), (DWORD)buf.size(), &n, nullptr)) {
                ok = false;
                break;
            }
            if (!n) break;
            if (!BCRYPT_SUCCESS(BCryptHashData(h, buf.data(), n, 0))) {
                ok = false;
                break;
            }
        }
        UCHAR d[32];
        if (ok && BCRYPT_SUCCESS(BCryptFinishHash(h, d, sizeof d, 0)))
            for (UCHAR b : d) {
                static const char hex[] = "0123456789abcdef";
                out += hex[b >> 4];
                out += hex[b & 15];
            }
    }
    if (h) BCryptDestroyHash(h);
    if (alg) BCryptCloseAlgorithmProvider(alg, 0);
    CloseHandle(f);
    return out;
}

static std::string hex_only(const char *s) {
    std::string r;
    for (; *s; s++)
        if (isxdigit((unsigned char)*s)) r += (char)tolower((unsigned char)*s);
    return r;
}

// (Cancel during a download: the request is closed from the UI thread, which ends a read that is waiting on the network)
static void end_request(void *request) { WinHttpCloseHandle((HINTERNET)request); }

// Downloads url into file over HTTPS with WinHTTP (the system's proxy settings; redirects followed, as GitHub's
// release links need). A stop closes the request at once (Stop::attach).
static bool download(const std::wstring &url, const std::wstring &file,
                     const std::function<void(uint64_t, uint64_t)> &progress, Stop &stop, std::string &error) {
    wchar_t host_name[256], url_path[4096];
    URL_COMPONENTS uc{};
    uc.dwStructSize = sizeof uc;
    uc.lpszHostName = host_name;
    uc.dwHostNameLength = 256;
    uc.lpszUrlPath = url_path;
    uc.dwUrlPathLength = 4096;
    if (!WinHttpCrackUrl(url.c_str(), 0, 0, &uc)) {
        error = "bad address";
        return false;
    }
    HINTERNET session = WinHttpOpen(L"fuseport-builder", WINHTTP_ACCESS_TYPE_AUTOMATIC_PROXY, WINHTTP_NO_PROXY_NAME,
                                    WINHTTP_NO_PROXY_BYPASS, 0);
    if (!session)  // (before Windows 8.1)
        session = WinHttpOpen(L"fuseport-builder", WINHTTP_ACCESS_TYPE_DEFAULT_PROXY, WINHTTP_NO_PROXY_NAME,
                              WINHTTP_NO_PROXY_BYPASS, 0);
    HINTERNET conn = nullptr, req = nullptr;
    HANDLE f = INVALID_HANDLE_VALUE;
    bool ok = false;
    error = "no internet connection?";
    do {
        if (!session) break;
        WinHttpSetTimeouts(session, 15000, 15000, 30000, 30000);
        conn = WinHttpConnect(session, host_name, uc.nPort, 0);
        if (!conn) break;
        req = WinHttpOpenRequest(conn, L"GET", url_path, nullptr, WINHTTP_NO_REFERER, WINHTTP_DEFAULT_ACCEPT_TYPES,
                                 uc.nScheme == INTERNET_SCHEME_HTTPS ? WINHTTP_FLAG_SECURE : 0);
        if (!req) break;
        stop.attach(req, end_request);
        if (!WinHttpSendRequest(req, WINHTTP_NO_ADDITIONAL_HEADERS, 0, WINHTTP_NO_REQUEST_DATA, 0, 0, 0) ||
            !WinHttpReceiveResponse(req, nullptr) || stop.requested())
            break;
        DWORD status = 0, len = sizeof status;
        WinHttpQueryHeaders(req, WINHTTP_QUERY_STATUS_CODE | WINHTTP_QUERY_FLAG_NUMBER, WINHTTP_HEADER_NAME_BY_INDEX,
                            &status, &len, WINHTTP_NO_HEADER_INDEX);
        if (status != 200) {
            error = "the server answered " + std::to_string(status);
            break;
        }
        wchar_t clen[32] = L"";
        len = sizeof clen;
        uint64_t total = 0;
        if (WinHttpQueryHeaders(req, WINHTTP_QUERY_CONTENT_LENGTH, WINHTTP_HEADER_NAME_BY_INDEX, clen, &len,
                                WINHTTP_NO_HEADER_INDEX))
            total = wcstoull(clen, nullptr, 10);
        f = CreateFileW(file.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_ALWAYS, 0, nullptr);
        if (f == INVALID_HANDLE_VALUE) {
            error = "could not write " + narrow(file);
            break;
        }
        std::vector<char> buf(1 << 16);
        uint64_t got = 0;
        progress(0, total);
        bool failed = false;
        for (;;) {
            if (stop.requested()) {
                error = "stopped";
                failed = true;
                break;
            }
            DWORD n = 0, w = 0;
            if (!WinHttpReadData(req, buf.data(), (DWORD)buf.size(), &n)) {
                error = stop.requested() ? "stopped" : "the download was cut off";
                failed = true;
                break;
            }
            if (!n) break;
            if (!WriteFile(f, buf.data(), n, &w, nullptr) || w != n) {
                error = "could not write the download (disk full?)";
                failed = true;
                break;
            }
            got += n;
            progress(got, total);
        }
        ok = !failed && (!total || got == total);
        if (!failed && !ok) error = "the download was cut off";
    } while (false);
    if (stop.requested()) error = "stopped";
    if (f != INVALID_HANDLE_VALUE) CloseHandle(f);
    if (req && stop.detach()) req = nullptr;  // (closed by the stop already)
    if (req) WinHttpCloseHandle(req);
    if (conn) WinHttpCloseHandle(conn);
    if (session) WinHttpCloseHandle(session);
    return ok;
}

bool fetch_zip(const std::string &url, const char *want_sum, const std::string &inner, const std::string &final_dir,
               const std::function<void(uint64_t, uint64_t)> &progress, Stop &stop, std::string &error) {
    const std::wstring tools = g_root + L"\\tools", zip = tools + L"\\download.zip", tmp = tools + L"\\unpack.tmp";
    const std::wstring tar = sys32(L"tar.exe");  // (Windows 10 1803 and newer; PowerShell below if it is missing)
    CreateDirectoryW(tools.c_str(), nullptr);
    DeleteFileW(zip.c_str());
    log("  downloading " + url);
    const ULONGLONG t0 = GetTickCount64();
    const bool got_it = download(widen(url), zip, progress, stop, error);
    if (got_it) {  // (the speed, for builder.log: what to expect from a first build)
        WIN32_FILE_ATTRIBUTE_DATA fa{};
        const double secs = (GetTickCount64() - t0) / 1000.0;
        if (GetFileAttributesExW(zip.c_str(), GetFileExInfoStandard, &fa) && secs > 0) {
            const double mb = (((ULONGLONG)fa.nFileSizeHigh << 32) | fa.nFileSizeLow) / 1e6;
            log("  # downloaded " + std::to_string((int)mb) + " MB in " + std::to_string((int)secs) + " s");
        }
    }
    if (!got_it) {
        DeleteFileW(zip.c_str());
        log("  the download failed: " + error);
        return false;
    }
    const std::string got = sha256(zip), want = hex_only(want_sum);
    if (got.empty() || (!want.empty() && got != want)) {
        error = "the download is not the expected file (SHA-256 " + got + ")";
        log("  " + error);
        DeleteFileW(zip.c_str());
        return false;
    }
    if (want.empty()) log("  SHA-256 " + got);
    // unpacked into a scratch folder and moved into place at the end, so a stopped download or unpacking never
    // leaves a half folder behind
    if (!remove_tree(tmp) || !CreateDirectoryW(tmp.c_str(), nullptr)) {
        error = "could not make the folder " + narrow(tmp);
        DeleteFileW(zip.c_str());
        return false;
    }
    // (tar is given a path relative to its working folder: it may not take non-ASCII ones)
    static const bool test_no_tar = getenv("FUSEPORT_TEST_NO_TAR") != nullptr;  // (tests: the PowerShell way)
    int r = wexists(tar) && !test_no_tar ? run({narrow(tar), "-xf", "..\\download.zip"}, narrow(tmp),
                                              [](const std::string &l) { log("  " + l); }, stop)
                                        : -1;
    // tar fails on some PCs ("unpacking failed" for players with antivirus off too): then .NET's own zip reader,
    // through PowerShell, into a fresh scratch folder
    if (r && r != CANCELLED) {
        log(wexists(tar) && !test_no_tar ? "  tar could not unpack it (exit " + std::to_string(r) + "), trying PowerShell"
                                          : std::string("  no tar here, trying PowerShell"));
        const std::wstring ps = sys32(L"WindowsPowerShell\\v1.0\\powershell.exe");
        if (!wexists(ps)) log("  no PowerShell here either: this needs Windows 10 (1803 or newer) or Windows 11");
        if (wexists(ps) && remove_tree(tmp) && CreateDirectoryW(tmp.c_str(), nullptr)) {
            r = run({narrow(ps), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command",
                     "$ErrorActionPreference='Stop'; Add-Type -AssemblyName System.IO.Compression.FileSystem; "
                     "[System.IO.Compression.ZipFile]::ExtractToDirectory('..\\download.zip', '.')"},
                    narrow(tmp), [](const std::string &l) { log("  " + l); }, stop);
            if (r && r != CANCELLED) log("  PowerShell could not unpack it either (exit " + std::to_string(r) + ")");
        }
    }
    DeleteFileW(zip.c_str());
    const std::wstring src = inner.empty() ? tmp : tmp + L"\\" + widen(inner), dst = widen(final_dir);
    if (r || !wexists(src)) {
        error = r == CANCELLED ? "stopped" : "unpacking failed, details in builder.log";
        remove_tree(tmp);
        return false;
    }
    if (!remove_tree(dst)) {
        error = "could not delete the old " + narrow(dst) + " (is a program in it still running?)";
        remove_tree(tmp);
        return false;
    }
    // The move right after unpacking can be refused for a while: antivirus programs scan new files and hold them open
    // meanwhile. So it is tried again, waiting longer each time, for about 30 seconds.
    bool moved = false;
    DWORD wait = 100, waited = 0, why = 0;
    for (;;) {
        moved = MoveFileExW(long_path(src).c_str(), long_path(dst).c_str(), 0);
        if (moved || stop.requested() || waited >= 30000) break;
        why = GetLastError();
        log("  moving the unpacked files into place: error " + std::to_string(why) + ", trying again");
        Sleep(wait);
        waited += wait;
        wait = wait * 2 > 4000 ? 4000 : wait * 2;
    }
    remove_tree(tmp);
    if (!moved) {
        error = "could not move the unpacked files into place (error " + std::to_string(why ? why : GetLastError()) +
                "; an antivirus program may be holding them: try again)";
        log("  " + error);
    }
    return moved;
}

// --- pickers ------------------------------------------------------------------------------------------------------
// a code as Windows prints it (0x80070005)
static std::string hex(DWORD v) {
    char buf[16];
    snprintf(buf, sizeof buf, "0x%lX", (unsigned long)v);
    return buf;
}

std::string pick_file(SDL_Window *owner, Pick what, const std::string &initial) {
    const wchar_t *title = L"", *filter = L"";
    const char *name = "";  // (for builder.log)
    switch (what) {
    case Pick::Game:
        title = L"Dragon Ball Fusions (USA or Europe), decrypted .3ds / .cci";
        name = "game";
        filter = L"3DS game (*.3ds;*.cci;*.cia)\0*.3ds;*.cci;*.cia\0All files\0*.*\0";
        break;
    case Pick::Update:
        title = L"Dragon Ball Fusions update 2.2.0, decrypted .cia";
        filter = L"3DS update (*.cia)\0*.cia\0All files\0*.*\0";
        name = "update";
        break;
    case Pick::Pack:
        // (packs come as any of the three; builder.py --add-pack unpacks them all)
        title = L"The texture pack you downloaded (.zip, .rar or .7z)";
        filter = L"Texture pack (*.zip;*.rar;*.7z)\0*.zip;*.rar;*.7z\0All files\0*.*\0";
        name = "pack";
        break;
    case Pick::EuUpdate:
        // (more languages: the European release's update, builder.py --add-languages)
        title = L"Dragon Ball Fusions (Europe) update 2.2.0, .cia";
        filter = L"3DS update (*.cia)\0*.cia\0All files\0*.*\0";
        name = "eu update";
        break;
    case Pick::JpGame:
        // (the original signs and sounds: the Japanese game, builder.py --add-japanese)
        title = L"Dragon Ball Fusions (Japan), .3ds / .cci / .cia";
        filter = L"3DS game (*.3ds;*.cci;*.cia)\0*.3ds;*.cci;*.cia\0All files\0*.*\0";
        name = "japanese game";
        break;
    case Pick::Key:
        // (an encrypted dump: the player's own console's boot9.bin, aes_keys.txt or seeddb.bin; builder.py checks which it is)
        title = L"Your own 3DS's key file (boot9.bin, aes_keys.txt or seeddb.bin)";
        filter = L"3DS key file (boot9.bin;aes_keys.txt;seeddb.bin)\0boot9.bin;aes_keys.txt;seeddb.bin;*.bin;*.txt\0All files\0*.*\0";
        name = "key";
        break;
    }
    std::vector<wchar_t> file(32768, L'\0');
    const std::wstring init = widen(initial);
    if (!init.empty() && init.size() < file.size() && wexists(init)) init.copy(file.data(), init.size());
    OPENFILENAMEW o{};
    o.lStructSize = sizeof o;
    o.hwndOwner = hwnd_of(owner);  // (in front of the builder's window, which waits for it)
    o.lpstrTitle = title;
    o.lpstrFilter = filter;
    o.lpstrFile = file.data();
    o.nMaxFile = (DWORD)file.size();
    o.Flags = OFN_FILEMUSTEXIST | OFN_PATHMUSTEXIST | OFN_NOCHANGEDIR | OFN_DONTADDTORECENT | OFN_EXPLORER;
    if (GetOpenFileNameW(&o)) return narrow(file.data());
    // (cancelled, or the dialog could not open: which one, so a report of "nothing happened" can be told apart)
    const DWORD err = CommDlgExtendedError();
    if (err) log("# " + std::string(name) + " dialog failed: CommDlgExtendedError " + hex(err));
    else log("# " + std::string(name) + " dialog cancelled");
    return "";
}

std::string pick_folder(SDL_Window *owner, const char *title) {
    IFileOpenDialog *dlg = nullptr;
    std::string out;
    HRESULT hr = CoCreateInstance(CLSID_FileOpenDialog, nullptr, CLSCTX_INPROC_SERVER, IID_IFileOpenDialog, (void **)&dlg);
    if (FAILED(hr)) {
        log("# folder dialog failed: CoCreateInstance " + hex((DWORD)hr));
        return out;
    }
    DWORD opts = 0;
    dlg->GetOptions(&opts);
    dlg->SetOptions(opts | FOS_PICKFOLDERS | FOS_FORCEFILESYSTEM | FOS_PATHMUSTEXIST);
    dlg->SetTitle(widen(title).c_str());
    hr = dlg->Show(hwnd_of(owner));
    if (hr == HRESULT_FROM_WIN32(ERROR_CANCELLED)) log("# folder dialog cancelled");
    else if (FAILED(hr)) log("# folder dialog failed: " + hex((DWORD)hr));
    if (SUCCEEDED(hr)) {
        IShellItem *item = nullptr;
        if (SUCCEEDED(dlg->GetResult(&item))) {
            PWSTR p = nullptr;
            if (SUCCEEDED(item->GetDisplayName(SIGDN_FILESYSPATH, &p))) {
                out = narrow(p);
                CoTaskMemFree(p);
            }
            item->Release();
        }
    }
    dlg->Release();
    return out;
}

}  // namespace host
