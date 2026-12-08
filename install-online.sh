#!/bin/bash
# Legion Control online installer. Installs the latest release into ~/.local/share/legion-control and sets up a
# launcher, a menu entry and (optionally) autostart. The app then updates itself from GitHub Releases.
#
#   curl -fsSL https://raw.githubusercontent.com/Eagle10021/Legion-Controller/main/install-online.sh | bash
#
# Options:
#   --classic-only      skip the Material 3 Expressive design's packages (PySide6, ~200 MB)
#   --no-autostart      don't start Legion Control (in the tray) when you log in
#   --from DIR          install from a local copy instead of downloading (for testing)
# Settings in ~/.config/legion-control are kept. Running it again reinstalls the latest release.
set -euo pipefail

REPO="Eagle10021/Legion-Controller"
HOME_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/legion-control"
VENV="$HOME_DIR/venv"
EXPRESSIVE=1
AUTOSTART=1
FROM=""
while [ $# -gt 0 ]; do
    case "$1" in
        --classic-only) EXPRESSIVE=0 ;;
        --no-autostart) AUTOSTART=0 ;;
        --from) FROM="$(cd "$2" && pwd)"; shift ;;
        *) echo "Unknown option: $1" >&2; exit 1 ;;
    esac
    shift
done

say() { printf '\033[1;35m==>\033[0m %s\n' "$*"; }
command -v python3 >/dev/null || { echo "python3 is needed (and python3-venv / python3-tk on Debian/Ubuntu)." >&2; exit 1; }

mkdir -p "$HOME_DIR/versions"
WORK="$(mktemp -d "$HOME_DIR/versions/.incoming-XXXXXX")"
trap 'rm -rf "$WORK"' EXIT

if [ -n "$FROM" ]; then
    say "Copying $FROM"
    SRC="$WORK/src"
    mkdir "$SRC"
    (cd "$FROM" && tar --exclude=./venv --exclude=./.git --exclude='__pycache__' -cf - .) | tar -xf - -C "$SRC"
else
    say "Finding the latest release"
    TARBALL="$(curl -fsSL "https://api.github.com/repos/$REPO/releases/latest" \
        | python3 -c 'import json,sys; print(json.load(sys.stdin).get("tarball_url") or "")')"
    case "$TARBALL" in
        "https://api.github.com/repos/$REPO/tarball/"*) ;;
        *) echo "No usable release found on GitHub." >&2; exit 1 ;;
    esac
    say "Downloading"
    curl -fsSL --proto '=https' "$TARBALL" -o "$WORK/release.tar.gz"
    # Refuse absolute paths, '..' and links before unpacking
    if tar -tzvf "$WORK/release.tar.gz" | awk '{print substr($1,1,1), $NF}' | grep -qE '^[lh] |(^| )/|(^|/)\.\.(/|$)'; then
        echo "The download contains unsafe paths." >&2; exit 1
    fi
    tar -xzf "$WORK/release.tar.gz" -C "$WORK" --no-same-owner
    SRC="$(find "$WORK" -mindepth 1 -maxdepth 1 -type d | head -1)"
fi
[ -f "$SRC/Legion_KBLight.py" ] || { echo "That doesn't look like Legion Control." >&2; exit 1; }

VERSION="$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$SRC/legion_control/__init__.py")"
# Plain version numbers only: it becomes a folder name that is replaced below
[[ "$VERSION" =~ ^[0-9]+(\.[0-9]+){0,3}$ ]] || { echo "Unexpected version '$VERSION' in the download." >&2; exit 1; }
TARGET="$HOME_DIR/versions/$VERSION"
rm -rf "$TARGET"
mv "$SRC" "$TARGET"
chmod +x "$TARGET/run.sh"

if [ ! -x "$VENV/bin/python3" ]; then
    say "Creating the Python environment"
    python3 -m venv --system-site-packages "$VENV"
fi
say "Installing Python packages"
"$VENV/bin/pip" install --quiet --upgrade pip
"$VENV/bin/pip" install --quiet -r "$TARGET/requirements.txt"
if [ "$EXPRESSIVE" = 1 ]; then
    "$VENV/bin/pip" install --quiet -r "$TARGET/requirements-expressive.txt" \
        || echo "The Expressive design's packages didn't install; the classic design still works."
fi

ln -sfn "versions/$VERSION" "$HOME_DIR/current.new"
mv -Tf "$HOME_DIR/current.new" "$HOME_DIR/current"

say "Adding the launcher and menu entry"
mkdir -p "$HOME/.local/bin" "$HOME/.local/share/applications" "$HOME/.local/share/icons/hicolor/256x256/apps"
cat > "$HOME/.local/bin/legion-control" <<EOF
#!/bin/bash
# Starts the installed Legion Control (whichever version 'current' points to).
export LEGION_CONTROL_VENV="$VENV"
exec "$HOME_DIR/current/run.sh" "\$@"
EOF
chmod +x "$HOME/.local/bin/legion-control"
cp "$TARGET/images/logo.png" "$HOME/.local/share/icons/hicolor/256x256/apps/legion-controller.png" 2>/dev/null || true

entry() {
    cat <<EOF
[Desktop Entry]
Type=Application
Name=Legion Control
Comment=Keyboard lighting, power and laptop controls for Lenovo Legion laptops
Exec=$HOME/.local/bin/legion-control $1
Icon=legion-controller
Terminal=false
StartupWMClass=Legioncontrol
Categories=System;Utility;
EOF
}
entry "" > "$HOME/.local/share/applications/legion-controller.desktop"
if [ "$AUTOSTART" = 1 ]; then
    mkdir -p "$HOME/.config/autostart"
    entry "--hidden" > "$HOME/.config/autostart/legion-controller.desktop"
fi
command -v kbuildsycoca6 >/dev/null && kbuildsycoca6 >/dev/null 2>&1 || true
command -v update-desktop-database >/dev/null && update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true

say "Installed Legion Control $VERSION"
echo "Start it from the app menu or with: legion-control"
echo "Optional (once, needs your password): let it change lighting and power without a prompt:"
echo "  sudo cp $TARGET/extras/99-legion-control-lighting.rules $TARGET/extras/99-legion-control-power.rules /etc/udev/rules.d/ && sudo udevadm control --reload && sudo udevadm trigger"
