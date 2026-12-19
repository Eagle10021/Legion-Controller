"""
Updates from GitHub Releases.

The online installer (install-online.sh) puts the app in ~/.local/share/legion-control:
    versions/<version>/   one folder per installed release
    current -> versions/<version>
    venv/                 shared by every version
The launcher runs current/run.sh, so switching the `current` link and restarting is the whole update. Settings and
stats live in ~/.config/legion-control and are never touched. The previous version is kept for a rollback; older
ones are removed.

Copies that were not installed that way (a git checkout, a hand-made copy) only get told that an update exists,
with a link to the release page.
"""
import json
import logging
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request

from . import __version__

log = logging.getLogger(__name__)

REPO = "Eagle10021/Legion-Controller"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
HOME = os.path.join(os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share")), "legion-control")
VERSIONS = os.path.join(HOME, "versions")
CURRENT = os.path.join(HOME, "current")
VENV = os.path.join(HOME, "venv")
REQUIREMENTS = ("requirements.txt",)


VERSION_RE = re.compile(r"^\d+(\.\d+){0,3}$")          # plain numbers only: it becomes a folder name
TARBALL_PREFIX = f"https://api.github.com/repos/{REPO}/tarball/"


def parse(version):
    """'v3.10.2' -> (3, 10, 2); anything unreadable sorts lowest."""
    return tuple(int(n) for n in re.findall(r"\d+", version or "")[:3]) or (0,)


def managed(app_dir):
    """True when this copy was installed by the online installer, so it can update itself."""
    real = os.path.realpath(app_dir)
    return real.startswith(os.path.realpath(VERSIONS) + os.sep) and os.path.isdir(VENV)


def latest():
    """The newest release: {version, tag, notes, url, tarball}, or None (offline, no releases, rate limited)."""
    request = urllib.request.Request(API, headers={"Accept": "application/vnd.github+json",
                                                   "User-Agent": "legion-control-updater"})
    try:
        with urllib.request.urlopen(request, timeout=10) as r:
            data = json.load(r)
    except (OSError, ValueError) as e:
        log.info("Update check failed: %s", e)
        return None
    tag = data.get("tag_name") or ""
    version = tag.lstrip("vV")
    tarball = data.get("tarball_url") or ""
    # Only plain version numbers, and only this repo's own archive over HTTPS
    if data.get("draft") or data.get("prerelease") or not VERSION_RE.fullmatch(version) \
            or not tarball.startswith(TARBALL_PREFIX):
        return None
    url = data.get("html_url") or ""
    if not url.startswith(f"https://github.com/{REPO}/"):
        url = f"https://github.com/{REPO}/releases"
    notes = (data.get("body") or "").strip()[:20000]
    # The notes are shown as Markdown: drop images and HTML so showing them never fetches anything
    notes = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", notes)
    notes = re.sub(r"<[^>]+>", "", notes)
    return {"version": version, "tag": tag, "notes": notes, "url": url,
            "tarball": tarball}


def is_newer(release):
    """True when the latest release differs from this version. Usually that means newer; a release that was
    withdrawn and published again under a lower number (4.0.1 -> 4.0.0) also counts, so installed copies follow
    the latest release instead of staying on one that no longer exists."""
    return bool(release) and parse(release["version"]) != parse(__version__)


def install(release, progress=lambda text: None):
    """Downloads and switches to `release`. Returns the new app folder. Raises on failure (nothing switched)."""
    version = release["version"]
    if not VERSION_RE.fullmatch(version) or not release["tarball"].startswith(TARBALL_PREFIX):
        raise RuntimeError("refusing a release with an unexpected version or download address")
    os.makedirs(VERSIONS, exist_ok=True)
    target = os.path.join(VERSIONS, version)
    work = tempfile.mkdtemp(prefix=".incoming-", dir=VERSIONS)
    try:
        progress(f"Downloading {release['tag']}…")
        archive = os.path.join(work, "release.tar.gz")
        request = urllib.request.Request(release["tarball"], headers={"User-Agent": "legion-control-updater"})
        with urllib.request.urlopen(request, timeout=60) as r, open(archive, "wb") as f:
            shutil.copyfileobj(r, f)

        progress("Unpacking…")
        with tarfile.open(archive) as tar:
            try:
                tar.extractall(work, filter="data")
            except TypeError:   # Python without extraction filters: refuse links and paths leaving the folder
                for member in tar.getmembers():
                    path = os.path.realpath(os.path.join(work, member.name))
                    if member.issym() or member.islnk() or not path.startswith(os.path.realpath(work) + os.sep):
                        raise RuntimeError(f"unsafe path in the archive: {member.name}")
                tar.extractall(work)
        tops = [d for d in os.listdir(work) if os.path.isdir(os.path.join(work, d))]
        if len(tops) != 1 or not os.path.isfile(os.path.join(work, tops[0], "Legion_KBLight.py")):
            raise RuntimeError("the release archive doesn't look like Legion Control")
        unpacked = os.path.join(work, tops[0])
        os.chmod(os.path.join(unpacked, "run.sh"), 0o755)

        if _requirements_changed(unpacked):
            progress("Installing new Python packages…")
            _pip_install(unpacked)

        if os.path.isdir(target):
            shutil.rmtree(target)
        os.replace(unpacked, target)
        _switch(target)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    _prune(keep=2)
    progress("Installed")
    return CURRENT


def _requirements_changed(new_dir):
    for name in REQUIREMENTS:
        try:
            with open(os.path.join(new_dir, name)) as f:
                new = f.read()
        except OSError:
            new = ""
        try:
            with open(os.path.join(CURRENT, name)) as f:
                old = f.read()
        except OSError:
            old = None
        if new != old:
            return True
    return False


def _pip_install(new_dir):
    pip = os.path.join(VENV, "bin", "pip")
    for name in REQUIREMENTS:
        path = os.path.join(new_dir, name)
        if os.path.isfile(path):
            result = subprocess.run([pip, "install", "--quiet", "-r", path], capture_output=True, text=True,
                                    timeout=900)
            if result.returncode != 0:
                raise RuntimeError(f"pip failed for {name}: {result.stderr.strip()[-300:]}")


def _switch(target):
    link = CURRENT + ".new"
    if os.path.lexists(link):
        os.unlink(link)
    os.symlink(os.path.relpath(target, HOME), link)
    os.replace(link, CURRENT)


def _prune(keep):
    """Removes all but the `keep` newest versions (the current one is always kept)."""
    current = os.path.realpath(CURRENT)
    names = [n for n in os.listdir(VERSIONS) if VERSION_RE.fullmatch(n)]
    names.sort(key=parse, reverse=True)
    for name in names[keep:]:
        path = os.path.join(VERSIONS, name)
        if os.path.realpath(path) != current:
            shutil.rmtree(path, ignore_errors=True)
