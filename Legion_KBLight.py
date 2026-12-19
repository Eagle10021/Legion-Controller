#!/usr/bin/env python3
"""Legion Control launcher (kept under the old name so run.sh and existing shortcuts keep working).

Options: --hidden (start in the tray), --verbose (log to the terminal).
"""
import logging
import os
import subprocess
import sys

APP_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, APP_DIR)

from legion_control import launch  # noqa: E402
from legion_control.controller import notify_running_instance  # noqa: E402

log = logging.getLogger("legion_control")


def fail(message):
    log.error(message)
    print(message, file=sys.stderr)
    try:
        subprocess.Popen(["notify-send", "-a", "Legion Control", "Legion Control couldn't start", message],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass
    sys.exit(1)


def main():
    logging.basicConfig(level=logging.INFO if "--verbose" in sys.argv else logging.WARNING,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if notify_running_instance():
        return  # already running: it has been asked to show its window
    if not launch.packages_available():
        fail("PySide6 and materialyoucolor are missing; install them with pip install -r requirements.txt")
    from legion_control import expressive
    if not expressive.run(APP_DIR, "--hidden" in sys.argv):
        fail("The window couldn't be built; run with --verbose for details")


if __name__ == "__main__":
    main()
