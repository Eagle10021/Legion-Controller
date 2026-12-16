"""
Which laptop this is and which keyboard lighting it has, so each page only offers what the hardware can do.

Lighting detection follows Lenovo Legion Toolkit: every Legion lighting chip is an ITE device 048d:c9xx. The
per-key ("Spectrum") chips have a 960-byte HID feature report; the 4-zone chips a short one. Without an ITE chip,
a white backlight is used through UPower when the laptop has one.

Newer models (such as the 2025 Legion 5 with 24-zone RGB) may use other chips, possibly HID LampArray ("Dynamic
Lighting") devices; hid_devices() lists every HID device so a keyboard report can show which chip that is.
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
    "lamparray": "Zone RGB (Dynamic Lighting)",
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


LAMP_ARRAY_PAGE = 0x59                                       # HID "Lighting and Illumination" (Dynamic Lighting)


def usage_pages(descriptor):
    """The HID usage pages a raw report descriptor names, in order, without repeats."""
    pages, i = [], 0
    while i < len(descriptor):
        prefix = descriptor[i]
        if prefix == 0xFE:
            i += 3 + (descriptor[i + 1] if i + 1 < len(descriptor) else 0)
            continue
        length = (0, 1, 2, 4)[prefix & 3]
        if prefix & 0xFC == 0x04:                            # global Usage Page item
            page = int.from_bytes(descriptor[i + 1:i + 1 + length], "little")
            if page not in pages:
                pages.append(page)
        i += 1 + length
    return pages


def hid_reports(descriptor):
    """
    The fields of every feature report in a raw HID descriptor, for drivers that need the exact layout:
    {report id: {"collection": usage of the innermost collection (page << 16 | usage), "size": bytes incl. the ID,
    "fields": [(usage, bit offset, bit size, logical max)]}}. One entry per value; when a main item has fewer
    usages than values, the usages repeat in turn (how LampArray colour channels are declared).
    """
    reports, state, stack, collections = {}, {"page": 0, "size": 0, "count": 0, "id": 0, "lmax": 0}, [], []
    usages, umin, i = [], None, 0
    while i < len(descriptor):
        prefix = descriptor[i]
        if prefix == 0xFE:
            i += 3 + (descriptor[i + 1] if i + 1 < len(descriptor) else 0)
            continue
        length = (0, 1, 2, 4)[prefix & 3]
        raw = descriptor[i + 1:i + 1 + length]
        value, tag = int.from_bytes(raw, "little"), prefix & 0xFC
        full = lambda v: v if length == 4 else (state["page"] << 16) | v
        if tag == 0x04:
            state["page"] = value
        elif tag == 0x24:
            state["lmax"] = int.from_bytes(raw, "little", signed=bool(raw) and raw[-1] >= 0x80 and length < 4)
        elif tag == 0x74:
            state["size"] = value
        elif tag == 0x94:
            state["count"] = value
        elif tag == 0x84:
            state["id"] = value
        elif tag == 0xA4:
            stack.append(dict(state))
        elif tag == 0xB4 and stack:
            state = stack.pop()
        elif tag == 0x08:
            usages.append(full(value))
        elif tag == 0x18:
            umin = full(value)
        elif tag == 0x28 and umin is not None:
            usages += range(umin, full(value) + 1)
            umin = None
        elif tag == 0xA0:
            collections.append(usages[0] if usages else 0)
            usages = []
        elif tag == 0xC0 and collections:
            collections.pop()
        elif tag in (0x80, 0x90, 0xB0):
            if tag == 0xB0:
                report = reports.setdefault(state["id"], {"collection": collections[-1] if collections else 0,
                                                          "bits": 0, "fields": []})
                for n in range(state["count"]):
                    usage = usages[n % len(usages)] if usages else 0
                    if usages and len(usages) > 1 and state["count"] % len(usages):
                        usage = usages[min(n, len(usages) - 1)]
                    report["fields"].append((usage, report["bits"], state["size"], state["lmax"]))
                    report["bits"] += state["size"]
            usages = []
        i += 1 + length
    for rid, report in reports.items():
        report["size"] = report.pop("bits") // 8 + (1 if rid else 0)
    return reports


def hid_devices():
    """
    Every hidraw device with what a keyboard report needs to tell lighting chips apart: ids, name, usage pages
    and feature report sizes. Read from sysfs only, so no access rules are needed.
    """
    found = []
    for node in sorted(glob.glob("/sys/class/hidraw/hidraw*")):
        uevent = _read(os.path.join(node, "device/uevent"))
        match = re.search(r"HID_ID=(\w+):0000([0-9A-F]{4}):0000([0-9A-F]{4})", uevent)
        if not match:
            continue
        name = re.search(r"HID_NAME=(.*)", uevent)
        try:
            with open(os.path.join(node, "device/report_descriptor"), "rb") as f:
                descriptor = f.read()
        except OSError:
            descriptor = b""
        pages = usage_pages(descriptor)
        found.append({
            "path": "/dev/" + os.path.basename(node),
            "bus": {"0003": "usb", "0018": "i2c", "0005": "bluetooth"}.get(match.group(1)[-4:], match.group(1)),
            "id": f"{match.group(2)}:{match.group(3)}".lower(),
            "name": name.group(1).strip() if name else "",
            "usage_pages": [f"{p:#06x}" for p in pages],
            "lamp_array": LAMP_ARRAY_PAGE in pages,
            "feature_reports": {str(k): v for k, v in sorted(feature_report_sizes(descriptor).items())},
        })
    return found


def keyboard_leds():
    """Kernel LEDs that look like keyboard lighting, with their colour channels when they are multicolour."""
    leds = []
    for path in sorted(glob.glob("/sys/class/leds/*")):
        name = os.path.basename(path)
        if "kbd" not in name and "keyboard" not in name:
            continue
        led = {"name": name, "max_brightness": _read(os.path.join(path, "max_brightness"))}
        channels = _read(os.path.join(path, "multi_index"))
        if channels:
            led["multi_index"] = channels
        leds.append(led)
    return leds


def lamp_arrays(vendor=None):
    """hidraw paths of HID LampArray (Dynamic Lighting) devices, optionally only one vendor's ("048d")."""
    return [d["path"] for d in hid_devices() if d["lamp_array"] and (vendor is None or d["id"].startswith(vendor))]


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
    """
    (kind, detail): ('spectrum', hidraw path), ('rgb4', product id), ('lamparray', hidraw path), ('white', max
    level) or (None, None). LampArray keyboards (2025 models such as the Legion 5 15IRX10 with 24-zone RGB, ITE
    048d:c195) are only used when no c9xx chip is found.
    """
    devices = ite_devices()
    for path, product, report in devices:
        if report >= SPECTRUM_REPORT:
            return "spectrum", path
    if devices:
        return "rgb4", devices[0][1]
    arrays = lamp_arrays(f"{ITE_VENDOR:04x}:")
    if arrays:
        return "lamparray", arrays[0]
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
    elif kind in ("spectrum", "lamparray"):
        info["lighting_chip"] = detail
    if kind not in ("spectrum", "rgb4", "lamparray"):
        info["lamp_array"] = lamp_arrays()                  # an RGB keyboard the app can't drive yet
    log.info("Detected %s (%s, %s); lighting: %s", info["title"], code, info["machine_type"], info["lighting_label"])
    return info
