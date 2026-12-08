"""
Which laptop this is and which keyboard lighting it has, so each page only offers what the hardware can do.

Lighting detection follows Lenovo Legion Toolkit: every Legion lighting chip is an ITE device 048d:c9xx. The
per-key ("Spectrum") chips have a 960-byte HID feature report; the 4-zone chips a short one. Without an ITE chip,
a white backlight is used through UPower when the laptop has one.
"""
import glob
import logging
import os
import re
import subprocess

log = logging.getLogger(__name__)

ITE_VENDOR = 0x048D
SPECTRUM_REPORT = 960

KINDS = {
    "rgb4": "4-zone RGB",
    "spectrum": "Per-key RGB",
    "white": "White backlight",
    None: "No keyboard lighting found",
}


def _read(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return ""


def _dmi(name):
    return _read(f"/sys/class/dmi/id/{name}")


def feature_report_sizes(descriptor):
    """Feature report sizes in bytes (report ID byte included), keyed by report ID, from a raw HID descriptor."""
    sizes, size, count, report_id, i = {}, 0, 0, 0, 0
    while i < len(descriptor):
        prefix = descriptor[i]
        if prefix == 0xFE:                                   # long item
            i += 3 + (descriptor[i + 1] if i + 1 < len(descriptor) else 0)
            continue
        length = (0, 1, 2, 4)[prefix & 3]
        value = int.from_bytes(descriptor[i + 1:i + 1 + length], "little")
        tag = prefix & 0xFC
        if tag == 0x74:
            size = value
        elif tag == 0x94:
            count = value
        elif tag == 0x84:
            report_id = value
        elif tag == 0xB0:                                    # Feature main item
            sizes[report_id] = sizes.get(report_id, 0) + size * count
        i += 1 + length
    return {rid: bits // 8 + 1 for rid, bits in sizes.items()}


def ite_devices():
    """[(hidraw path, product id, largest feature report)] for every ITE 048d:c9xx lighting chip."""
    found = []
    for node in sorted(glob.glob("/sys/class/hidraw/hidraw*")):
        match = re.search(r"HID_ID=\w+:0000([0-9A-F]{4}):0000([0-9A-F]{4})", _read(os.path.join(node, "device/uevent")))
        if not match:
            continue
        vendor, product = int(match.group(1), 16), int(match.group(2), 16)
        if vendor != ITE_VENDOR or product & 0xFF00 != 0xC900:
            continue
        try:
            with open(os.path.join(node, "device/report_descriptor"), "rb") as f:
                sizes = feature_report_sizes(f.read())
        except OSError:
            sizes = {}
        found.append(("/dev/" + os.path.basename(node), product, max(sizes.values(), default=0)))
    return found


def white_backlight():
    """The maximum level of a white keyboard backlight UPower knows about, or 0 when there is none."""
    try:
        out = subprocess.run(["busctl", "--system", "call", "org.freedesktop.UPower",
                              "/org/freedesktop/UPower/KbdBacklight", "org.freedesktop.UPower.KbdBacklight",
                              "GetMaxBrightness"], capture_output=True, text=True, timeout=3).stdout.split()
        return int(out[1]) if len(out) == 2 and out[0] == "i" else 0
    except (OSError, subprocess.SubprocessError, ValueError):
        return 0


def lighting():
    """(kind, detail): ('spectrum', hidraw path), ('rgb4', product id), ('white', max level) or (None, None)."""
    devices = ite_devices()
    for path, product, report in devices:
        if report >= SPECTRUM_REPORT:
            return "spectrum", path
    if devices:
        return "rgb4", devices[0][1]
    levels = white_backlight()
    if levels:
        return "white", levels
    return None, None


def generation(code):
    """The generation from a model code: 15ACH6H -> 6, 16IAX10 -> 10, 15IMH05 -> 5."""
    match = re.match(r"\d{2}[A-Z]{2,4}?(\d{1,2})[A-Z]?$", code or "")
    return int(match.group(1)) if match else None


def describe():
    """Model facts for the System page and the window title."""
    version, family = _dmi("product_version"), _dmi("product_family")
    full = version if "Legion" in version or "LOQ" in version else family or _dmi("product_name")
    words = full.split()
    code = words[-1] if len(words) > 1 and re.search(r"\d", words[-1]) else ""
    name = " ".join(words[:-1]) if code else full
    gen = generation(code)
    kind, detail = lighting()
    info = {
        "vendor": _dmi("sys_vendor"),
        "name": name or "Unknown model",
        "code": code,
        "generation": gen,
        "machine_type": _dmi("product_name"),
        "bios": _dmi("bios_version"),
        "lighting": kind,
        "lighting_label": KINDS[kind],
        "legion_module": os.path.isdir("/sys/bus/platform/drivers/legion/legion"),
    }
    info["title"] = f"{info['name']} Gen {gen}" if gen else info["name"]
    if kind == "rgb4":
        info["lighting_chip"] = f"048d:{detail:04x}"
    elif kind == "spectrum":
        info["lighting_chip"] = detail
    log.info("Detected %s (%s, %s); lighting: %s", info["title"], code, info["machine_type"], info["lighting_label"])
    return info
