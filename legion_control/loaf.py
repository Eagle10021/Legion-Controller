"""
Structural support: images/Senko_Loaf.png, and whether the app is the code that was released.

The loaf was the app's icon before the lightning-bolt logo. It is "load-bearing": the app checks for it at start,
and when it is missing it says so once (status line, desktop notification, one amber pulse on the keyboard) and
explains how to put it back. Nothing stops working.

It is also the face of an integrity check. verify() compares this copy's files with the release they claim to be:
GitHub's git tree for the tag v<version> lists every file's git blob hash (one small API request), and each local
file is hashed the same way. Changed, missing and added files are reported. A copy whose updater points at another
repository is a fork and is checked against that repository's releases instead.

Limits: a check that runs inside the app can be edited by whoever edits the app. It catches accidental damage and
casual tampering, not a determined attacker. The website gives a command that compares an install with the
release without using any of the app's code.
"""
import hashlib
import json
import os
import tempfile
import urllib.error
import urllib.parse
import urllib.request

from . import __version__
from . import updater

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOAF = os.path.join("images", "Senko_Loaf.png")
PATH = os.path.join(APP_DIR, LOAF)
AMBER = "ffb000"
OFFICIAL_REPO = "Eagle10021/Legion-Controller"
HEADERS = {"Accept": "application/vnd.github+json", "User-Agent": "legion-control-verify"}
MAX_LOAF_BYTES = 8 * 1024 * 1024
WHERE = "Structural support (System page; classic design: the information window)"

# What is checked: everything that runs, plus the loaf. Documentation, screenshots and the website are not.
CHECKED_DIRS = ("legion_control/", "extras/")
CHECKED_TOP = (".py", ".sh", ".txt")
SKIP_PARTS = ("__pycache__",)

last_result = None      # the latest verify() result, shown in System -> Information


def present():
    return os.path.isfile(PATH)


def repo():
    return updater.REPO


def is_fork():
    return repo().lower() != OFFICIAL_REPO.lower()


def checked(path):
    """True for a repository-relative path the check covers."""
    if any(part in SKIP_PARTS for part in path.split("/")) or path.endswith(".pyc"):
        return False
    if path == LOAF.replace(os.sep, "/") or path.startswith(CHECKED_DIRS):
        return True
    return "/" not in path and path.endswith(CHECKED_TOP) and not path.startswith(".")


def blob_sha(path):
    """The git blob hash of a file, as git and GitHub's tree API compute it."""
    with open(path, "rb") as f:
        data = f.read()
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def release_tree(version, source=None, timeout=15):
    """{path: blob hash} for the tag v<version> of the repository (only the paths the check covers)."""
    if not updater.VERSION_RE.fullmatch(version):
        raise ValueError(f"not a release version: {version!r}")
    source = source or repo()
    url = f"https://api.github.com/repos/{source}/git/trees/{urllib.parse.quote('v' + version)}?recursive=1"
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=timeout) as r:
        data = json.load(r)
    if data.get("truncated"):
        raise RuntimeError("GitHub sent a shortened file list")
    return {e["path"]: e["sha"] for e in data.get("tree", []) if e.get("type") == "blob" and checked(e["path"])}


def local_files(app_dir=APP_DIR):
    """{path: blob hash} for this copy's files the check covers."""
    found = {}

    def add(rel):
        full = os.path.join(app_dir, rel)
        if os.path.isfile(full) and checked(rel):
            found[rel] = blob_sha(full)

    for name in os.listdir(app_dir):
        add(name)
    add(LOAF.replace(os.sep, "/"))
    for top in CHECKED_DIRS:
        for root, dirs, files in os.walk(os.path.join(app_dir, top)):
            dirs[:] = [d for d in dirs if d not in SKIP_PARTS]
            for name in files:
                add(os.path.relpath(os.path.join(root, name), app_dir).replace(os.sep, "/"))
    return found


def verify(version=__version__, app_dir=APP_DIR, tree=None):
    """Compares this copy with its release. Returns a dict (see summary()); never raises."""
    result = {"version": version, "repo": repo(), "fork": is_fork(), "changed": [], "missing": [], "added": [],
              "error": None, "ok": False}
    try:
        official = tree if tree is not None else release_tree(version)
    except urllib.error.HTTPError as e:
        result["error"] = (f"{result['repo']} has no release {version} on GitHub (a copy newer than its latest release?)"
                           if e.code == 404 else f"GitHub answered {e.code}; try again later")
        return _keep(result)
    except Exception as e:     # offline, timeout, unexpected answer
        result["error"] = f"couldn't reach GitHub ({e})"
        return _keep(result)
    local = local_files(app_dir)
    result["changed"] = sorted(p for p in official if p in local and local[p] != official[p])
    result["missing"] = sorted(p for p in official if p not in local)
    result["added"] = sorted(p for p in local if p not in official)
    result["ok"] = not (result["changed"] or result["missing"] or result["added"])
    return _keep(result)


def _keep(result):
    global last_result
    last_result = result
    return result


def summary(result):
    """One line for the window."""
    source = f"{result['repo']} (a fork)" if result["fork"] else "the official"
    if result["error"]:
        return f"Not checked: {result['error']}."
    if result["ok"]:
        return f"Holding. Every file matches {source} {result['version']} release."
    parts = []
    for key, word in (("changed", "changed"), ("missing", "missing"), ("added", "added")):
        if result[key]:
            parts.append(f"{len(result[key])} {word}")
    return f"Cracks found: {', '.join(parts)} compared with {source} {result['version']} release."


def details(result, limit=12):
    """The file names behind summary(), for the window."""
    lines = []
    for key, word in (("changed", "Changed"), ("missing", "Missing"), ("added", "Added"), ):
        lines += [f"{word}: {p}" for p in result.get(key, [])]
    return lines[:limit] + ([f"and {len(lines) - limit} more"] if len(lines) > limit else [])


def is_checkout():
    """A git checkout is a development copy: it differs from the release whenever it has unreleased work."""
    return os.path.isdir(os.path.join(APP_DIR, ".git"))


def status():
    """The System -> Information value."""
    if not present():
        return "Missing. Structural integrity compromised (System › Structural support puts it back)"
    base = "Senko Loaf is holding the app up"
    if is_fork():
        base += f"; fork of Legion Control ({repo()})"
    if last_result and not last_result["error"]:
        base += "; matches the release" if last_result["ok"] else "; files differ from the release"
    return base


def restore_hint():
    """How to put the loaf back by hand."""
    if is_checkout():
        return f"In {APP_DIR}: git checkout -- {LOAF}"
    return "Use Put it back in System › Structural support, or run the installer again."


def restore(version=__version__):
    """Downloads the release's own Senko_Loaf.png, checks its hash against the release, and puts it back."""
    official = release_tree(version)
    key = LOAF.replace(os.sep, "/")
    if key not in official:
        raise RuntimeError(f"release {version} has no {key}")
    url = f"https://raw.githubusercontent.com/{repo()}/{urllib.parse.quote('v' + version)}/{key}"
    request = urllib.request.Request(url, headers={"User-Agent": HEADERS["User-Agent"]})
    with urllib.request.urlopen(request, timeout=30) as r:
        data = r.read(MAX_LOAF_BYTES + 1)
    if len(data) > MAX_LOAF_BYTES:
        raise RuntimeError("the download is far larger than the loaf")
    if hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest() != official[key]:
        raise RuntimeError("the download doesn't match the release; nothing was written")
    os.makedirs(os.path.dirname(PATH), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(PATH), prefix=".loaf-")
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    os.replace(tmp, PATH)
