# Waiting for a decision

Things parked because they need the owner's say. Work continues on everything else.

- **Pushing.** Commits since 2b77172 are local only until they have been looked at.
- **Legacy texture hash check.** Confirming the legacy hash needs one real pack installed locally (the 4K pack). It
  has to be downloaded and installed by the owner; nothing is fetched automatically.
- **Account name.** Rename the hosting account before the repository is ever made public.
- **Platforms.** Windows only, or Linux builds as well.
- **Deleting leftovers on the PC.** Two transfer files sit in `_to_delete` in the work folder; deleting there needs a
  permission prompt answered.
- **60fps.** The game runs at 30fps by design. Options: find and patch the game's frame pacing and timestep (needs
  reverse engineering, may speed the game up if its logic is tied to frames), or frame interpolation in the runtime
  (general but can smear). Which to pursue first is a goal-level choice.

- Solved, kept here as a note: the first field after character creation is the prologue. The last Dragon Ball
  lies by the bushes on the right side of the area; walking next to it shows a "Search" prompt and A picks it up,
  which starts the story. A save from later in the game would still let the scripted tests reach battles and
  in-game menus much sooner.