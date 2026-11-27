"""Picks which window design to start, and restarts the app when the design is switched."""
import importlib.util
import os
import sys

DESIGN_FLAGS = ("--classic", "--expressive", "--fallback")


def expressive_available():
    """True when the packages for the Material 3 Expressive design are installed."""
    return all(importlib.util.find_spec(name) for name in ("PySide6", "materialyoucolor"))


def wanted_design(argv, saved):
    """The design to start: a command line flag wins over the saved choice."""
    if "--classic" in argv:
        return "classic"
    if "--expressive" in argv:
        return "expressive"
    return saved


def restart_command(app_dir, argv):
    """The command that starts the app again: the same options, but showing the window in the saved design."""
    keep = [a for a in argv if a not in ("--hidden", *DESIGN_FLAGS)]
    return [sys.executable, os.path.join(app_dir, "Legion_KBLight.py"), *keep]


def restart(app_dir):
    _exec(restart_command(app_dir, sys.argv[1:]))


def fall_back_to_classic(app_dir):
    """Starts the classic design instead, once, without changing the saved choice."""
    keep = [a for a in sys.argv[1:] if a not in DESIGN_FLAGS]
    _exec([sys.executable, os.path.join(app_dir, "Legion_KBLight.py"), *keep, "--classic", "--fallback"])


def _exec(command):
    sys.stdout.flush()
    sys.stderr.flush()
    os.execv(command[0], command)
