"""
The Expressive design's Home page, laid out like Lenovo Legion Toolkit's dashboard: sensors, then groups of
controls (Power, Graphics, Display, Other). Items can be shown, hidden and reordered; settings keep
{"sensors": bool, "groups": [{"name": str, "items": [key, ...]}]}.
"""
from . import devices

# key: (label, icon, hint, kind). kind: select (a menu), toggle, button or status.
ITEMS = {
    "power_mode": ("Power mode", "speedometer", "The same modes as Fn+Q.", "select"),
    "battery_mode": ("Battery mode", "battery-heart-variant",
                     "Conservation stops at the firmware's limit; Rapid charges faster.", "select"),
    "dgpu": ("Discrete GPU", "expansion-card", "Whether the NVIDIA GPU is awake or asleep.", "status"),
    "refresh_rate": ("Refresh rate", "monitor", "The built-in screen's refresh rate.", "select"),
    "resolution": ("Resolution", "monitor", "The built-in screen's resolution.", "select"),
    "dpi_scale": ("Scale", "magnify-plus-outline", "How large everything is drawn on the built-in screen.", "select"),
    "screens_off": ("Turn off the screens", "monitor-off", "They come back when you move the mouse or press a key.",
                    "button"),
    "microphone": ("Microphone", "microphone", "Mutes or unmutes the microphone, the same one the keyboard mic key mutes.", "toggle"),
}
for _key, _label, _icon, _hint in devices.TOGGLES:
    ITEMS[_key] = (_label, _icon, _hint, "toggle")

# Lenovo Legion Toolkit's default dashboard, as on the Windows side of this laptop, without what Linux can't do
# (Instant Boot, Flip to Start, Battery night charge, HDR) and without GPU overclocking.
DEFAULT = {"sensors": True, "groups": [
    {"name": "Power", "items": ["power_mode", "battery_mode", "usb_charging"]},
    {"name": "Graphics", "items": ["gsync", "dgpu"]},
    {"name": "Display", "items": ["refresh_rate", "resolution", "dpi_scale", "overdrive", "screens_off"]},
    {"name": "Other", "items": ["microphone", "touchpad", "fn_lock", "winkey"]},
]}

SCALES = [1, 1.25, 1.5, 1.75, 2]


def available(key, controller):
    """True when this laptop (and session) offers the item."""
    if key in {t[0] for t in devices.TOGGLES}:
        return any(t["key"] == key for t in controller.device_toggles)
    if key == "battery_mode":
        return True
    if key == "power_mode":
        from .hardware import platform_profile_choices
        return bool(platform_profile_choices())
    if key == "dgpu":
        return devices.dgpu_state() is not None
    if key in ("refresh_rate", "resolution", "dpi_scale", "screens_off"):
        return bool(controller.device_state.get("rates")) or key == "screens_off"
    if key == "microphone":
        return controller.device_state.get("mic_muted") is not None
    return False


def layout(conf):
    """The stored layout, with unknown keys dropped and every group present."""
    stored = conf.get("dashboard") or {}
    groups = []
    for default in DEFAULT["groups"]:
        saved = next((g for g in stored.get("groups") or [] if g.get("name") == default["name"]), None)
        items = saved["items"] if saved is not None else default["items"]
        groups.append({"name": default["name"], "items": [k for k in items if k in ITEMS]})
    return {"sensors": stored.get("sensors", True), "groups": groups}


def describe(key, controller):
    label, icon, hint, kind = ITEMS[key]
    return {"key": key, "label": label, "icon": icon, "hint": hint, "kind": kind,
            "available": available(key, controller)}
