#!/usr/bin/env python3
"""Block game data and personal information from entering the repository.

Usage:
  python3 tools/audit.py --staged   # check files staged for commit (pre-commit hook)
  python3 tools/audit.py --dir D    # check every file in folder D (a release)
  python3 tools/audit.py --all      # check every tracked file (CI)

Exits non-zero and lists problems if anything looks like game data or personal info.
"""
import os
import re
import subprocess
import sys

MAX_BYTES = 2 * 1024 * 1024  # anything bigger needs a deliberate exception

BLOCKED_EXT = {
    ".3ds", ".cci", ".cia", ".cxi", ".app", ".3dsx", ".nds",
    ".bcwav", ".bcstm", ".bcsar", ".bclim", ".bcres", ".bch", ".ctpk", ".cgfx",
    ".darc", ".arc", ".lz", ".cro", ".crr",
}
BLOCKED_NAMES = {"code.bin", "exheader.bin", "romfs.bin", "exefs.bin", "aes_keys.txt", "seeddb.bin"}

# 3DS container magics: NCSD/NCCH at 0x100, RomFS IVFC and SMDH at 0x0
MAGICS = [(0x100, b"NCSD"), (0x100, b"NCCH"), (0x0, b"IVFC"), (0x0, b"SMDH"), (0x0, b"CRO0")]

PII_PATTERNS = [
    ("email address", re.compile(rb"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("Windows user path", re.compile(rb"[A-Za-z]:\\+Users\\+[^\\\s\"']+", re.I)),
    ("Linux home path", re.compile(rb"/home/(?!user\b|runner\b)[A-Za-z0-9._-]+")),
    ("macOS user path", re.compile(rb"/Users/(?!Shared\b)[A-Za-z0-9._-]+")),
    ("AES key or long hash", re.compile(rb"\b[0-9A-Fa-f]{32,}\b")),
    # API keys, tokens and private keys
    ("API key or token", re.compile(rb"(ghp_|gho_|ghu_|ghs_|github_pat_|sk-ant-|sk-[A-Za-z0-9]{20}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{35}|xox[abposr]-)")),
    ("private key", re.compile(rb"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("secret assignment", re.compile(rb"(?i)(api[_-]?key|secret|password|access[_-]?token)\s*[:=]\s*[\"']?[A-Za-z0-9/+_-]{12,}")),
]
# Private words (names, handles, places) listed one per line in .audit-private: a local file, never committed,
# so the words themselves stay out of the repository
try:
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".audit-private"), "rb") as _f:
        for _w in _f.read().split(b"\n"):
            if _w.strip():
                PII_PATTERNS.append(("private word", re.compile(re.escape(_w.strip()), re.I)))
except OSError:
    pass
# The project relay's address (relay/address.txt, read by the build scripts) goes into the program, not the repository
RELAY_FILE = "relay/address.txt"
try:
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", RELAY_FILE), "rb") as _f:
        _host = _f.read().strip().split(b"//")[-1]
        if _host:
            PII_PATTERNS.append(("the relay's address", re.compile(re.escape(_host), re.I)))
except OSError:
    pass
# Emails that are fine to appear (license text, placeholders, bot trailers)
EMAIL_ALLOW = re.compile(rb"(noreply|no-reply|example\.(com|org)|fsf\.org|gnu\.org|users\.noreply\.github\.com)", re.I)
# Long hex strings are only allowed in files meant to pin retail versions, or as NAME_COMMIT= pins
HASH_ALLOWED_PREFIXES = ("recipes/",)
SKIP_TEXT_SCAN = {"LICENSE", "tools/audit.py"}  # (this file holds the patterns themselves)


def git_files(staged):
    if staged:
        cmd = ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z"]
    else:
        cmd = ["git", "ls-files", "-z"]
    out = subprocess.run(cmd, capture_output=True, check=True).stdout
    return [p for p in out.decode().split("\0") if p]


def read_file(path, staged):
    if staged:
        return subprocess.run(["git", "show", f":{path}"], capture_output=True, check=True).stdout
    with open(path, "rb") as f:
        return f.read()


def check(path, data, release=False):
    problems = []
    base = os.path.basename(path).lower()
    ext = os.path.splitext(base)[1]
    if ext in BLOCKED_EXT or base in BLOCKED_NAMES:
        problems.append("game file type")
    if path.replace(os.sep, "/").endswith(RELAY_FILE):
        problems.append("the relay's address (this file stays out of the repository)")
    if len(data) > MAX_BYTES and not (release and path.lower().endswith((".exe", ".dll", ".a"))):
        problems.append(f"file is {len(data) // 1024} KB (over {MAX_BYTES // 1024} KB)")
    for off, magic in MAGICS:
        if data[off:off + len(magic)] == magic:
            problems.append(f"contains 3DS {magic.decode()} data")
    if path in SKIP_TEXT_SCAN or b"\0" in data[:8192] or (release and path.startswith("licenses")):
        return problems
    for label, rx in PII_PATTERNS:
        for m in rx.finditer(data):
            hit = m.group(0)
            if label == "email address" and EMAIL_ALLOW.search(hit):
                continue
            if label == "AES key or long hash":
                if path.startswith(HASH_ALLOWED_PREFIXES):
                    continue
                line_start = data.rfind(b"\n", 0, m.start()) + 1
                if re.match(rb"\s*[A-Z0-9_]*_COMMIT=", data[line_start:m.start()]):
                    continue  # a pinned commit of a public upstream repository
            line = data.count(b"\n", 0, m.start()) + 1
            problems.append(f"{label} on line {line}")
            break
    return problems


def check_author():
    problems = []
    for key in ("user.name", "user.email"):
        val = subprocess.run(["git", "config", key], capture_output=True, text=True).stdout.strip()
        if key == "user.email" and val and not EMAIL_ALLOW.search(val.encode()):
            problems.append(f"git {key} is '{val}', which may identify you; use a noreply address")
    return problems


def main():
    staged = "--staged" in sys.argv
    failed = False
    root = sys.argv[sys.argv.index("--dir") + 1] if "--dir" in sys.argv else None  # (a release folder: every file)
    if root:
        paths = [os.path.relpath(os.path.join(d, f), root) for d, _, fs in os.walk(root) for f in fs]
    else:
        paths = git_files(staged)
    for path in paths:
        try:
            data = open(os.path.join(root, path), "rb").read() if root else read_file(path, staged)
        except (OSError, subprocess.CalledProcessError):
            continue
        for p in check(path, data, release=bool(root)):
            print(f"BLOCKED {path}: {p}")
            failed = True
    if staged:
        for p in check_author():
            print(f"BLOCKED commit: {p}")
            failed = True
    if failed:
        print("\nRemove the files or text above before committing.")
        return 1
    print("audit: clean")
    return 0


if __name__ == "__main__":
    sys.exit(main())
