"""
Keyboard report: what a Legion's lighting chip says about itself, for adding per-key colours to Legion Control,
and for keyboards it can't drive yet (such as 24-zone RGB), which HID and USB devices the laptop has.

    ./keyboard-report.sh              read-only: model, chip, key grid and stored effects
    ./keyboard-report.sh --identify   also lights one key at a time and asks which key it is

The report is saved to ~/legion-keyboard-report.json and holds no personal details (no user or host name).
"""
import argparse
import glob
import json
import os
import platform
import sys

from . import __version__
from . import model
from .hardware import SpectrumController

ISSUE_URL = "https://github.com/Eagle10021/Legion-Controller/issues/new?template=per-key-keyboard.yml"
REPORT = os.path.expanduser("~/legion-keyboard-report.json")
EFFECT_NAMES = {1: "Screw rainbow", 2: "Rainbow wave", 3: "Colour change", 4: "Colour pulse", 5: "Colour wave",
                6: "Smooth", 7: "Rain", 8: "Ripple", 9: "Audio bounce", 10: "Audio ripple", 11: "Always on",
                12: "Type lighting", 13: "Aurora sync"}
LIGHTING_VENDORS = ("048d", "17ef")                     # ITE, Lenovo
LIT, DIM = (255, 255, 255), (0, 0, 40)


def save(report):
    with open(REPORT, "w") as f:
        json.dump(report, f, indent=1)


def usb_devices():
    """USB devices from the makers of Legion lighting chips (ITE, Lenovo), whether or not a driver claimed them."""
    found = []
    for node in sorted(glob.glob("/sys/bus/usb/devices/*/idVendor")):
        folder = os.path.dirname(node)
        vendor = model._read(node).lower()
        if vendor not in LIGHTING_VENDORS:
            continue
        found.append({"id": f"{vendor}:{model._read(os.path.join(folder, 'idProduct')).lower()}",
                      "name": model._read(os.path.join(folder, "product")),
                      "maker": model._read(os.path.join(folder, "manufacturer"))})
    return found


def base_report():
    info = model.describe()
    return {
        "report_version": 2,
        "app_version": __version__,
        "model": {k: info.get(k) for k in ("vendor", "name", "code", "generation", "machine_type", "bios")},
        "kernel": platform.release(),
        "lighting": info["lighting"],
        "ite_devices": [{"path": path, "product": f"048d:{product:04x}", "feature_report": size}
                        for path, product, size in model.ite_devices()],
        "hid_devices": model.hid_devices(),     # every HID device: ids, names, usage pages (0x0059 = LampArray)
        "usb_devices": usb_devices(),
        "keyboard_leds": model.keyboard_leds(),
    }


def read_keyboard(kb, report):
    profile = kb._profile()
    report["spectrum"] = {
        "width": kb.width, "height": kb.height,
        "grid": kb.grid,                       # rows top to bottom as the chip lists them; 0 = no key there
        "extra": kb.extra,                     # the secondary page: light bars, logo and other non-key lights
        "layout_guess": "JIS" if any(0xA9 in r for r in kb.grid) else "ISO" if any(0xA8 in r for r in kb.grid)
        else "ANSI",
        "brightness": kb.brightness(),
        "profile": profile,
        "profiles": {},
    }
    for p in range(1, 7):
        try:
            effects = kb.profile_effects(p)
        except OSError:
            continue
        report["spectrum"]["profiles"][p] = [
            {**summary, "name": EFFECT_NAMES.get(summary["type"], "Unknown"),
             "keys": "all" if summary["keys"] == [SpectrumController.ALL_KEYS] else summary["keys"]}
            for _, summary in effects]


class Identifier:
    """
    Steps through the keyboard's lights one at a time for naming: the current light is white, the rest dim.
    Used by the terminal (identify) and by the app's Name the keys sheet. stop() puts the keyboard's own
    lighting back and saves the report.
    """

    def __init__(self, kb, report):
        self.kb, self.report = kb, report
        self.labels = report["spectrum"].setdefault("labels", {})
        self.codes = [c for row in kb.grid for c in row if c] + kb.extra
        self.todo = [c for c in self.codes if str(c) not in self.labels]
        self.i = 0
        self.profile = kb._profile()
        self.saved = kb.profile_effects(self.profile)
        self.show()

    @property
    def done(self):
        return self.i >= len(self.todo)

    @property
    def current(self):
        return None if self.done else self.todo[self.i]

    def show(self):
        if not self.done:
            self.kb.light_keys({self.current: LIT}, DIM)

    def answer(self, text):
        if self.done:
            return
        self.labels[str(self.current)] = text.strip() or "?"
        save(self.report)
        self.i += 1
        self.show()

    def back(self):
        self.i = max(0, self.i - 1)
        if self.todo:
            self.labels.pop(str(self.todo[self.i]), None)
        self.show()

    def stop(self):
        try:
            self.kb.stop_live()
            self.kb.restore_profile(self.profile, self.saved)     # puts the keyboard's own lighting back
        finally:
            save(self.report)


def identify(kb, report):
    """Lights each key in turn; the person types the label printed on it."""
    ident = Identifier(kb, report)
    print(f"\n{len(ident.todo)} of {len(ident.codes)} lights to go. One key turns white while the rest stay dim blue.")
    print("Type what is printed on the white key (Esc, F1, A, Space, Numpad 7 ...), then Enter.")
    print("  Enter alone: nothing lit or can't see it    b: back one    q: stop (progress is kept)\n")
    try:
        while not ident.done:
            answer = input(f"  [{ident.i + 1}/{len(ident.todo)}] key {ident.current:#06x}: ").strip()
            if answer.lower() == "q":
                break
            if answer.lower() == "b":
                ident.back()
            else:
                ident.answer(answer)
    except (KeyboardInterrupt, EOFError):
        print()
    finally:
        ident.stop()
    print(f"\n{len(ident.labels)} of {len(ident.codes)} lights named. Run again with --identify to carry on.")


def load_labels():
    """Key names from an earlier report, so naming carries on where it stopped."""
    try:
        with open(REPORT) as f:
            return json.load(f).get("spectrum", {}).get("labels") or {}
    except (OSError, ValueError):
        return {}


def build(kb=None):
    """The read-only report, with earlier key names kept. kb: an open SpectrumController (or LampArrayController) to reuse."""
    report = base_report()
    if report["lighting"] == "lamparray":
        if kb is None or getattr(kb, "kind", "") != "lamparray":
            from .hardware import LampArrayController
            kb = LampArrayController(model.lighting()[1])
        if kb.available:
            report["lamparray"] = kb.describe()
        return report
    if report["lighting"] == "spectrum":
        if kb is None:
            path = next(d["path"] for d in report["ite_devices"] if d["feature_report"] >= model.SPECTRUM_REPORT)
            kb = SpectrumController(path)
        if kb.available:
            read_keyboard(kb, report)
            labels = load_labels()
            if labels:
                report["spectrum"]["labels"] = labels
    return report


def problem_url(info, idea=False):
    """A new GitHub issue (a problem, or an idea) with the laptop's details filled in."""
    from urllib.parse import urlencode
    head = ("**The idea**\n\n\n**Why it would help**\n\n\n" if idea
            else "**What happened**\n\n\n**What you expected**\n\n\n**Steps to make it happen again**\n\n\n")
    body = head + "**Laptop**\n" + "\n".join(f"- {k}: {v}" for k, v in info.items())
    return ISSUE_URL.split("/new")[0] + "/new?" + urlencode({"title": "Idea: " if idea else "", "body": body})


def main():
    parser = argparse.ArgumentParser(description="Report what a Legion keyboard's lighting chip supports.")
    parser.add_argument("--identify", action="store_true", help="light keys one by one and name them")
    args = parser.parse_args()

    report = base_report()
    m = report["model"]
    print(f"{m['name']} {m['code']} (machine type {m['machine_type']}, BIOS {m['bios']})")
    print(f"Keyboard lighting: {model.KINDS[report['lighting']]}")

    if report["lighting"] == "spectrum":
        path = next(d["path"] for d in report["ite_devices"] if d["feature_report"] >= model.SPECTRUM_REPORT)
        if not os.access(path, os.R_OK | os.W_OK):
            print(f"\nNo access to {path}. Install the udev rule first (see the README, \"Lighting access\"):\n"
                  "  sudo install -m 644 extras/99-legion-control-lighting.rules /etc/udev/rules.d/\n"
                  "  sudo udevadm control --reload-rules && sudo udevadm trigger")
            return 1
        kb = SpectrumController(path)
        if not kb.available:
            print("The per-key chip did not answer; the report below says what was found.")
        else:
            labels = load_labels()
            read_keyboard(kb, report)
            if labels:
                report["spectrum"]["labels"] = labels
            s = report["spectrum"]
            print(f"Key grid: {s['width']} x {s['height']}, {sum(1 for r in s['grid'] for c in r if c)} keys, "
                  f"{len(s['extra'])} other lights, {s['layout_guess']} layout (guess)")
            if args.identify:
                save(report)
                identify(kb, report)
    elif report["lighting"] == "lamparray":
        from .hardware import LampArrayController
        path = model.lighting()[1]
        if not os.access(path, os.R_OK | os.W_OK):
            print(f"\nNo access to {path}. Install the udev rule first (see the README, \"Lighting access\"),"
                  " then log out and back in.")
        else:
            kb = LampArrayController(path)
            if kb.available:
                report["lamparray"] = kb.describe()
                zones = [sum(1 for lamp in report["lamparray"]["lamps"] if lamp["zone"] == z) for z in range(4)]
                print(f"Dynamic Lighting keyboard: {len(report['lamparray']['lamps'])} lamps, {zones} per zone")
            else:
                print("The Dynamic Lighting keyboard did not answer; the report below says what was found.")
    else:
        arrays = [d for d in report["hid_devices"] if d["lamp_array"]]
        for d in arrays:
            print(f"Dynamic Lighting (LampArray) device: {d['id']} {d['name']} ({d['path']})")
        if args.identify:
            print("Naming keys only applies to per-key keyboards; the report is saved anyway.")

    save(report)
    print(f"\nSaved {REPORT}")
    if report["lighting"] == "spectrum":
        print(f"Please send it in: {ISSUE_URL}")
        print("(open the link, fill in the form and paste the file's contents where it asks)")
    elif report["lighting"] == "rgb4":
        print("This 4-zone keyboard is already supported, so there is nothing to send in. Thanks for checking.")
    else:
        print("If this keyboard has colours Legion Control can't change (24 zones, per-key or anything else),")
        print(f"please send the report in, it lists the laptop's lighting devices: {ISSUE_URL}")
        print("(open the link, fill in the form and paste the file's contents where it asks)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
