#!/usr/bin/env python3
"""Legion Control launcher (kept under the old name so run.sh and existing shortcuts keep working).

Options: --hidden (start in the tray), --verbose (log to the terminal), --classic or --expressive (use that
design this time, whatever is saved).
"""
import logging
import os
import sys

APP_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, APP_DIR)

from legion_control import launch, settings  # noqa: E402
from legion_control.controller import notify_running_instance  # noqa: E402

log = logging.getLogger("legion_control")


def main():
    logging.basicConfig(level=logging.INFO if "--verbose" in sys.argv else logging.WARNING,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if notify_running_instance():
        return  # already running: it has been asked to show its window
    hidden = "--hidden" in sys.argv
    wanted = launch.wanted_design(sys.argv[1:], settings.load(APP_DIR)["design"])

    if wanted == "expressive" and launch.expressive_available():
        try:
            from legion_control import expressive
            if expressive.run(APP_DIR, hidden):
                return
        except Exception:
            log.exception("The Expressive design failed")
        launch.fall_back_to_classic(APP_DIR)  # does not return

    from legion_control.app import LegionApp
    app = LegionApp(APP_DIR)
    if wanted == "expressive" or "--fallback" in sys.argv:
        app.set_status("The new design couldn't start; run with --verbose for details" if "--fallback" in sys.argv
                       else "The new design needs PySide6 and materialyoucolor (requirements-expressive.txt)")
    if hidden:
        app.withdraw()
    app.mainloop()


if __name__ == "__main__":
    main()
