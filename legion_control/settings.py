"""Settings storage in ~/.config/legion-control (migrated from the old config.json next to the script)."""
import json
import logging
import os
import shutil

log = logging.getLogger(__name__)

CONFIG_DIR = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "legion-control")
CACHE_DIR = os.path.join(os.environ.get("XDG_CACHE_HOME", os.path.expanduser("~/.cache")), "legion-control")
CONFIG_PATH = os.path.join(CONFIG_DIR, "config.json")
SYSINFO_CACHE = os.path.join(CACHE_DIR, "sys_info.json")

DEFAULT_PROFILE = {"effect": "static", "brightness": "Low", "speed": 2, "wave_direction": "LTR",
                   "colors": ["39c5bb"] * 4}

DEFAULTS = {
    "expressive_theme": "Material You",   # the Expressive design's colour source: "Material You" or a theme name
    "expressive_mode": "System",          # "System", "Light" or "Dark" (Expressive design only)
    "theme": "Miku",
    "live_preview": True,
    "current_profile": "Default",
    "color_history": [],
    "pref_blink_opposite": False,
    "pref_solo_mode": False,
    "pref_batt_low": 15,
    "pref_batt_green": 75,
    "pref_batt_full": 95,
    "attention_flash": True,
    "attention_color": "ffb000",
    "attention_material_you": False,
    "logo_follow_system": True,   # the logo takes the desktop accent colour instead of the theme's
    "colour_follow": False,        # keep the keyboard on the wallpaper / Material You colours as they change
    "colour_source": "wallpaper",  # what Follow keeps it on: "wallpaper" (see wallpaper_mode) or "material"
    "wallpaper_fade": True,        # ... one zone at a time, in a random order, instead of all at once
    "wallpaper_mode": "palette",   # "single", "palette" or "complement": what the last wallpaper choice was
    "seen_version": None,          # for the What's new sheet (whats_new.py)
    "seasonal_themes": True,       # Christmas in December, Halloween in October (seasons.py)
    "seasonal_decorations": True,  # ... with falling snow / rising embers behind the pages
    "zone_breaks": None,           # zone keyboards (LampArray): lamp positions where a zone starts; None = four
    "profiles": {"Default": dict(DEFAULT_PROFILE)},
    "automations": [],             # rules like Legion Toolkit's (see automations.py)
    "dashboard": {},               # the Expressive design's Home page layout (see dashboard.py); {} = the default
    # The hidden stats page (Konami code). Counted in memory and saved only with the other settings.
    "stats": {"since": 0, "seconds_open": 0, "automations_run": 0, "lighting_changes": 0, "light_shows": 0},
    "structure": {"checked": ""},   # the last version whose files were checked against its release (loaf.py)
    "updates": {"auto_check": True, "notified": ""},   # notified = the newest version a notification was shown for
    "home_assistant": {
        "enabled": False,
        "url": "",            # e.g. http://100.64.167.103:8123
        "token": "",          # long-lived access token
        "listen": "",         # address for commands from HA, e.g. the Tailscale IP; empty = no commands
        "port": 47125,
        "command_token": "",  # HA sends this as a Bearer token
    },
    "phone": {
        "enabled": False,
        "listen": "",         # empty = this machine's Tailscale address
        "port": 47126,
        "role": "computer",   # "computer" or "server"; the app can change this and the two settings below
        "allow_restart": True,
        "allow_shutdown": True,
        "token": "",          # the Android app sends this as a Bearer token
        "ai_engines": [],     # {"id", "label", "container", "compose_dir"}: local AI stacks the app can switch between
    },
}


def load(app_dir):
    """Load settings, migrating <app_dir>/config.json and sys_info_cache.json the first time."""
    os.makedirs(CONFIG_DIR, exist_ok=True)
    os.makedirs(CACHE_DIR, exist_ok=True)
    legacy = os.path.join(app_dir, "config.json")
    if not os.path.exists(CONFIG_PATH) and os.path.exists(legacy):
        shutil.copy2(legacy, CONFIG_PATH)
        log.info("Migrated settings from %s", legacy)
    legacy_cache = os.path.join(app_dir, "sys_info_cache.json")
    if not os.path.exists(SYSINFO_CACHE) and os.path.exists(legacy_cache):
        shutil.copy2(legacy_cache, SYSINFO_CACHE)

    data = {}
    try:
        with open(CONFIG_PATH) as f:
            data = json.load(f)
    except FileNotFoundError:
        pass
    except (OSError, json.JSONDecodeError) as e:
        log.error("Could not read %s (%s); starting from defaults", CONFIG_PATH, e)

    merged = json.loads(json.dumps(DEFAULTS))
    merged.update({k: v for k, v in data.items() if k in DEFAULTS and k not in ("home_assistant", "phone")})
    if "colour_follow" not in data and (data.get("wallpaper_follow") or data.get("material_follow")):
        # older versions kept two switches (follow the wallpaper, follow Material You): they are one now
        merged["colour_follow"] = True
        if data.get("material_follow") and not data.get("wallpaper_follow"):
            merged["colour_source"] = "material"
    merged["home_assistant"].update(data.get("home_assistant", {}))
    merged["phone"].update(data.get("phone", {}))
    # The old app padded history with "#333333" placeholders
    merged["color_history"] = [c for c in merged["color_history"] if c.lower() not in ("#333333", "#000000")][:12]
    if not merged["profiles"]:
        merged["profiles"] = {"Default": dict(DEFAULT_PROFILE)}
    return merged


def save(data):
    """Write atomically, so a crash mid-write can't corrupt the file. The file may hold an HA token: 0600.

    Keys this version doesn't know (saved by a newer version, e.g. after a rollback) are kept as they are."""
    os.makedirs(CONFIG_DIR, exist_ok=True)
    try:
        with open(CONFIG_PATH) as f:
            old = json.load(f)
        data = {**{k: v for k, v in old.items() if k not in DEFAULTS and k not in data}, **data}
    except (OSError, ValueError):
        pass
    tmp = CONFIG_PATH + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(data, f, indent=1)
    os.replace(tmp, CONFIG_PATH)


def load_json(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return {}


def save_json(path, data):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            json.dump(data, f, indent=1)
    except OSError as e:
        log.warning("Could not write %s: %s", path, e)
