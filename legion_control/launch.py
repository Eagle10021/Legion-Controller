"""Checks the app's window packages and restarts the app (after an update)."""
import importlib.util
import os
import sys


def packages_available():
    """True when the packages for the window (PySide6, materialyoucolor) are installed."""
    return all(importlib.util.find_spec(name) for name in ("PySide6", "materialyoucolor"))


def restart_command(app_dir, argv):
    """The command that starts the app again with the same options, showing the window."""
    keep = [a for a in argv if a != "--hidden"]
    return [sys.executable, os.path.join(app_dir, "Legion_KBLight.py"), *keep]


def restart(app_dir):
    _exec(restart_command(app_dir, sys.argv[1:]))


def _exec(command):
    sys.stdout.flush()
    sys.stderr.flush()
    os.execv(command[0], command)
