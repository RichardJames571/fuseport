# Building from source

Players don't need this: the release's builder makes the game on their PC. These are the steps for making a release or working on fuseport.

## Before you commit

Switch on the repository hook. It blocks game data and personal information:

    git config core.hooksPath .githooks

Generated code and extracted game files stay on your machine and are git-ignored.

## Windows release

1. Run `scripts/build_windows.sh` once, for the patched 3dsrecomp and the Windows dependencies. It cross-builds from Linux.
2. Run `scripts/build_release.sh [workdir]`.

The second script builds the app without any game code and `FuseportBuilder.exe` from `builder/FuseportBuilder.cpp`, then packs them with the profile, button pictures, player guide and licenses. It stops if a game file, generated code or personal data got in.

The result is `fuseport-v<version>-x64-windows.zip`. Upload it to a GitHub release tagged `v<version>`; the builder's updater looks for that name.

## Linux release

Run `scripts/build_release_linux.sh [workdir]` on the oldest distribution the release should run on. It makes `fuseport-v<version>-x64-linux.AppImage` and `fuseport-v<version>-x64-linux.tar.gz`; both go into the same GitHub release. More in [linux.md](linux.md).

## European version

It uses the USA version's profile with every address moved by a tool. `scripts/port_regions.sh` makes `profiles/00040000001aaa00/` from the USA profile. It needs both games' code, so whoever makes a release runs it. `--check` says if the result is out of date.

## The test robot

A release file is only named as a release when the test robot passed the same source. Otherwise its name ends in `-NOT-TESTED`. See [test-robot.md](test-robot.md).

## Versions

Versions are `major.minor.patch`, kept in the `VERSION` file. The patch number goes up for fixes and the minor number for new features. 1.0.0 is kept for a version that is complete and stable. Changes go into `CHANGELOG.md`.
