# The test robot

It starts the game, goes through every page of the Esc menu with the presses a player would use, tries each cheat, switch and setting, and reads the result back from the running game. It ends in one page that says **READY** or **BLOCKED**.

The list of what to try comes from the running game's own menu. A new row is on it by itself, and blocks a release until the robot has a check for it or the owner accepts it.

## What counts as passed

- **A cheat**: its values are set wrong first. The cheat then has to put them right, and they have to be there after saving and starting again.
- **A switch or a value**: it changes, settings.ini has it, it goes back, and what it does is seen in the game's memory, in the program or in the picture.
- **A page**: it opens and leads back, without a picture that is suddenly white or black for a moment.
- **Texts**: nothing in the menu is cut off.

"It changes, but the robot has no check of what it does" counts as not tested.

## Versions

The USA and the European version, at 30 and 60 frames per second, with the keyboard and a gamepad, in English. Cheats, character editing and the game's own pages also in French, German, Italian and Spanish.

## Running it

Make a folder of your own outside the repository with a `setup.json`:

    {
     "version": "0.8.0",
     "command": {"USA": ["<path>/recomp.exe"], "EUR": ["<path>/recomp.exe"]},
     "links": {"USA": {"game": "<folder with the game's files>"}},
     "save": "<a savedata folder with some progress>"
    }

`command` is the built game for each version, `links` the files it expects beside it, by their place in the run's folder. Each run has its own folder and a copy of the save, so nothing of yours is changed. The window never takes the focus, and no relay is used.

    python3 tools/robot/robot.py run <setup.json>                          what is still open for this source
    python3 tools/robot/robot.py run <setup.json> --only USA/English/30    a part of it
    python3 tools/robot/robot.py accept <setup.json> "<item>" "<why>"      the owner lets one through as it is

`report.html` beside the setup is the page; `report.json` is what the release scripts read. Put it at `<workdir>/robot/report.json`, or name it with `ROBOT_REPORT`. It only counts for the source it was made with: a changed patch, profile, builder or version needs a new run.

`python3 tools/robot/selftest.py` checks the robot's own rules without the game.

## What it does not do

Play the story, play with somebody on another computer, try a real online storage, or judge whether a page is easy to understand.
