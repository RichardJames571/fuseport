# Waiting for a decision

Things parked because they need the maintainer's say. Work continues on everything else.

- **Legacy texture hash check.** Confirming the legacy hash needs one real pack installed locally (the 4K pack). It
  has to be downloaded and installed by the maintainer; nothing is fetched automatically.
- **Deleting leftovers on the PC.** Two transfer files sit in `_to_delete` in the work folder; deleting there needs a
  permission prompt answered.
- **60fps.** The game runs at 30fps by design. Options: find and patch the game's frame pacing and timestep (needs
  reverse engineering, may speed the game up if its logic is tied to frames), or frame interpolation in the runtime
  (general but can smear). Which to pursue first is a goal-level choice.
- **Linux release (see `docs/linux.md`).** Built and checked in a container only (in an Ubuntu 22.04 root,
  `scripts/jammy_root.sh`: glibc 2.35, Python and appimagetool pinned); before publishing it: a real-dump test on a
  Linux PC and a Steam Deck, and whether `recomplauncher.json` should list a Linux setup (`builder/launcher_setup.sh`)
  once the launcher's manifest format for several systems is known.
- **Build path in the app.** The runtime keeps its source folder's path (`RECOMP_SOURCE_DIR`) in the executable; the
  Linux release script replaces it with a neutral path, `scripts/build_release.sh` (Windows) does not yet, so the
  Windows `fuseport.exe` holds the path of the folder it was built in.

## Decided

- **Account name.** Kept as it is. The repository is public and releases are published from it.
- **Pushing.** Commits are pushed after the audit (`tools/audit.py`) and a QA pass.
- **Platforms.** Windows first. A native Linux release (AppImage, same builder) follows once the Windows build is
  stable.

- Solved, kept here as a note: the first field after character creation is the prologue. The last Dragon Ball
  lies by the bushes on the right side of the area; walking next to it shows a "Search" prompt and A picks it up,
  which starts the story. A save from later in the game would still let the scripted tests reach battles and
  in-game menus much sooner.