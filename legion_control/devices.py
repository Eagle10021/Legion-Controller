"""
Laptop switches beyond lighting and charging, matching what Lenovo Legion Toolkit offers on Windows:
firmware toggles (ideapad_acpi, plus the LenovoLegionLinux module's when it is loaded), the built-in
screen's refresh rate, turning the screens off, and the microphone.
"""
import json
import logging
import os
import subprocess

from .hardware import _shq

log = logging.getLogger(__name__)

DRIVER_DIRS = ("/sys/bus/platform/drivers/ideapad_acpi", "/sys/bus/platform/drivers/legion")

# (sysfs name, label, icon, hint). Only the ones the running kernel offers are shown.
TOGGLES = [
    ("usb_charging", "Always-on USB", "usb-port",
     "Charges devices from the USB port marked with a lightning bolt while the laptop sleeps or is off."),
    ("fn_lock", "Fn Lock", "keyboard-outline", "The top row works as F1-F12 without holding Fn."),
    # LenovoLegionLinux (legion_laptop) module
    ("touchpad", "Touchpad", "gesture-tap", "Turns the touchpad on or off."),
    ("winkey", "Windows key", "microsoft-windows", "Turns the Windows (Meta) key on or off."),
    ("overdrive", "Display overdrive", "monitor-shimmer", "Faster pixel response on the built-in screen; can add ghosting."),
    ("fan_fullspeed", "Fans at full speed", "fan", "Runs both fans at maximum, for cooling during heavy loads."),
    ("gsync", "Hybrid mode", "expansion-card",
     "On: the AMD graphics drive the screen and the NVIDIA GPU sleeps until needed. Off: NVIDIA only. "
     "Takes effect after a restart."),
]


def _attr_path(name):
    for base in DRIVER_DIRS:
        if os.path.isdir(base):
            for entry in sorted(os.listdir(base)):
                path = os.path.join(base, entry, name)
                if os.path.isfile(path):
                    return path
    return None


# Switches the driver offers but that do nothing on a model (DMI product name).
# 82JU = Legion 5 15ACH6H: fan_fullspeed needs a custom power mode the driver does not set there.
UNSUPPORTED = {"82JU": {"fan_fullspeed"}}


def _product():
    try:
        with open("/sys/class/dmi/id/product_name") as f:
            return f.read().strip()
    except OSError:
        return ""


def available_toggles():
    """[{key, label, icon, hint}] for the switches this laptop's drivers offer (and that work on it)."""
    skip = UNSUPPORTED.get(_product(), set())
    return [{"key": key, "label": label, "icon": icon, "hint": hint}
            for key, label, icon, hint in TOGGLES if key not in skip and _attr_path(key)]


def read_toggle(name):
    path = _attr_path(name)
    if not path:
        return None
    try:
        with open(path) as f:
            return f.read().strip() not in ("0", "")
    except OSError:
        return None


def set_toggle(name, on):
    """Writes directly when the udev rule allows it, otherwise through one pkexec prompt. True if it took.
    Only switches this laptop offers and supports (UNSUPPORTED ones are refused from every caller: the window,
    automations, Home Assistant and the phone)."""
    if name not in {t["key"] for t in available_toggles()}:
        return False
    path = _attr_path(name)
    if not path:
        return False
    value = "1" if on else "0"
    try:
        with open(path, "w") as f:
            f.write(value)
    except PermissionError:
        result = subprocess.run(["pkexec", "sh", "-c", f"echo {value} > {_shq(path)}"], capture_output=True, text=True)
        if result.returncode != 0:
            log.warning("Changing %s was cancelled or failed: %s", name, result.stderr.strip())
    except OSError as e:
        log.error("Changing %s failed: %s", name, e)
    return read_toggle(name) == on


# ------------------------------------------------------------------ built-in screen
def _kscreen_env():
    """kscreen-doctor is a Qt program: it must talk to the real session, whatever platform this process uses."""
    return {k: v for k, v in os.environ.items() if k != "QT_QPA_PLATFORM"}


def _outputs():
    try:
        out = subprocess.run(["kscreen-doctor", "-j"], capture_output=True, text=True, timeout=5,
                             env=_kscreen_env()).stdout
        return json.loads(out).get("outputs", [])
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return []


def _internal(outputs):
    for o in outputs:
        if o.get("enabled") and str(o.get("name", "")).startswith(("eDP", "LVDS", "DSI")):
            return o
    return None


def refresh_rates():
    """(available rates at the current resolution, the current rate) for the built-in screen, in whole Hz."""
    o = _internal(_outputs())
    if not o:
        return [], None
    modes = {m["id"]: m for m in o.get("modes", [])}
    cur = modes.get(o.get("currentModeId"))
    if not cur:
        return [], None
    size = cur["size"]
    rates = sorted({round(m["refreshRate"]) for m in modes.values() if m["size"] == size})
    return rates, round(cur["refreshRate"])


def display_info():
    """The built-in screen: {rates, rate, resolutions ['1920x1080', ...], resolution, scale}; empty when not found."""
    o = _internal(_outputs())
    if not o:
        return {}
    modes = {m["id"]: m for m in o.get("modes", [])}
    cur = modes.get(o.get("currentModeId"))
    if not cur:
        return {}
    size = cur["size"]
    sizes = sorted({(m["size"]["width"], m["size"]["height"]) for m in modes.values()}, reverse=True)
    return {"rates": sorted({round(m["refreshRate"]) for m in modes.values() if m["size"] == size}),
            "rate": round(cur["refreshRate"]), "resolutions": [f"{w}x{h}" for w, h in sizes],
            "resolution": f"{size['width']}x{size['height']}", "scale": round(float(o.get("scale", 1)), 2)}


def set_resolution(text):
    """'1920x1080': the highest refresh rate at that size."""
    o = _internal(_outputs())
    try:
        w, h = (int(v) for v in text.lower().split("x"))
    except ValueError:
        return False
    if not o:
        return False
    same = [m for m in o.get("modes", []) if m["size"]["width"] == w and m["size"]["height"] == h]
    if not same:
        return False
    best = max(same, key=lambda m: m["refreshRate"])
    return subprocess.run(["kscreen-doctor", f"output.{o['name']}.mode.{best['id']}"], capture_output=True,
                          env=_kscreen_env()).returncode == 0


def set_scale(scale):
    o = _internal(_outputs())
    if not o or not 0.5 <= float(scale) <= 3:
        return False
    return subprocess.run(["kscreen-doctor", f"output.{o['name']}.scale.{float(scale):g}"], capture_output=True,
                          env=_kscreen_env()).returncode == 0


def dgpu_state():
    """'active' or 'suspended' for the NVIDIA GPU (read from runtime PM, so it never wakes it), or None."""
    base = "/sys/bus/pci/devices"
    try:
        for dev in os.listdir(base):
            path = os.path.join(base, dev)
            with open(os.path.join(path, "vendor")) as f, open(os.path.join(path, "class")) as g:
                if f.read().strip() == "0x10de" and g.read().startswith("0x03"):
                    with open(os.path.join(path, "power", "runtime_status")) as r:
                        return r.read().strip()
    except OSError:
        pass
    return None


def set_refresh_rate(hz):
    """Switches the built-in screen to the mode nearest `hz` at its current resolution."""
    o = _internal(_outputs())
    if not o:
        return False
    modes = {m["id"]: m for m in o.get("modes", [])}
    cur = modes.get(o.get("currentModeId"))
    if not cur:
        return False
    same = [m for m in modes.values() if m["size"] == cur["size"]]
    best = min(same, key=lambda m: abs(m["refreshRate"] - hz), default=None)
    if not best or best["id"] == cur["id"]:
        return bool(best)
    result = subprocess.run(["kscreen-doctor", f"output.{o['name']}.mode.{best['id']}"], capture_output=True, text=True,
                            env=_kscreen_env())
    return result.returncode == 0


def screens_off():
    """Turns every screen off until the mouse or keyboard is used (KDE's DPMS)."""
    subprocess.Popen(["sh", "-c", "sleep 0.6; kscreen-doctor --dpms off"], stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, env=_kscreen_env())


# ------------------------------------------------------------------ microphone
# The microphone is the default input selected at that moment. When that is a virtual input (the
# Soundboard's "Soundboard-Mic"), it is the real mic feeding it, as the Soundboard reports, so muting
# silences the voice and not the soundboard. Without the Soundboard it falls back to the real input with
# the highest WirePlumber priority. The keyboard's mic key (tacet-volume-keys) follows the same rule.
SOUNDBOARD_STATE = "http://127.0.0.1:47170/api/state"


def _soundboard_mic():
    import urllib.request
    try:
        with urllib.request.urlopen(SOUNDBOARD_STATE, timeout=1) as r:
            return (json.load(r).get("graph") or {}).get("mic") or None
    except (OSError, ValueError):
        return None


def real_mic():
    """The PulseAudio name of the microphone to mute, or None if there is none."""
    try:
        sources = json.loads(subprocess.run(["pactl", "-f", "json", "list", "sources"], capture_output=True,
                                            text=True, timeout=3).stdout or "[]")
        default = subprocess.run(["pactl", "get-default-source"], capture_output=True, text=True,
                                 timeout=3).stdout.strip()
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return None
    real = [s for s in sources
            if s.get("properties", {}).get("device.api") and not s.get("name", "").endswith(".monitor")
            and s.get("properties", {}).get("device.class") != "monitor"]
    names = {s["name"] for s in real}
    if default in names:
        return default
    if default.startswith("soundboard_"):
        mic = _soundboard_mic()
        if mic in names:
            return mic
    if not real:
        return None
    return max(real, key=lambda s: int(s.get("properties", {}).get("priority.session", 0) or 0))["name"]


def mic_muted():
    name = real_mic()
    if not name:
        return None
    try:
        out = subprocess.run(["pactl", "get-source-mute", name], capture_output=True, text=True, timeout=3).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.strip().endswith("yes") if out else None


def set_mic_muted(muted):
    name = real_mic()
    if not name:
        return False
    try:
        subprocess.run(["pactl", "set-source-mute", name, "1" if muted else "0"], timeout=3)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return mic_muted() == muted


# ------------------------------------------------------------------ charger and lid (for automations)
def ac_online():
    base = "/sys/class/power_supply"
    try:
        for entry in os.listdir(base):
            path = os.path.join(base, entry)
            try:
                with open(os.path.join(path, "type")) as f:
                    if f.read().strip() != "Mains":
                        continue
                with open(os.path.join(path, "online")) as f:
                    return f.read().strip() == "1"
            except OSError:
                continue
    except OSError:
        pass
    return None


def lid_open():
    base = "/proc/acpi/button/lid"
    try:
        for entry in os.listdir(base):
            with open(os.path.join(base, entry, "state")) as f:
                return "open" in f.read()
    except OSError:
        pass
    return None
