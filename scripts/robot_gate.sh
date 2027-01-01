#!/bin/sh
# Prints what goes at the end of a release file's name: nothing when the test robot (docs/test-robot.md) passed this very
# source or the owner accepted what is left, else "-NOT-TESTED", so that such a file cannot be taken for a release.
#
#   scripts/robot_gate.sh <workdir>      the report: $ROBOT_REPORT, or <workdir>/robot/report.json
HERE=$(cd "$(dirname "$0")/.." && pwd)
python3 "$HERE/tools/robot/robot.py" check "${ROBOT_REPORT:-$1/robot/report.json}" >&2 || printf '%s' -NOT-TESTED
