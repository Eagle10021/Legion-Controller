"""
Keyboard report: what a Legion's lighting chip says about itself, for adding per-key colours to Legion Control.

    ./keyboard-report.sh              read-only: model, chip, key grid and stored effects
    ./keyboard-report.sh --identify   also lights one key at a time and asks which key it is

The report is saved to ~/legion-keyboard-report.json and holds no personal details (no user or host name).
"""
import argparse
import json
import os
import platform
import sys

from . import model
from .hardware import SpectrumController

ISSUE_URL = "https://github.com/Eagle10021/Legion-Controller/issues/new?template=per-key-keyboard.yml"
REPORT = os.path.expanduser("~/legion-keyboard-report.json")
EFFECT_NAMES = {1: "Screw rainbow", 2: "Rainbow wave", 3: "Colour change", 4: "Colour pulse", 5: "Colour wave",
                6: "Smooth", 7: "Rain", 8: "Ripple", 9: "Audio bounce", 10: "Audio ripple", 11: "Always on",
                12: "Type lighting", 13: "Aurora sync"}
LIT, DIM = (255, 255, 255), (0, 0, 40)


def save(report):
    with open(REPORT, "w") as f:
        json.dump(report, f, indent=1)


def base_report():
    info = model.describe()
    return {
        "report_version": 1,
        "model": {k: info.get(k) for k in ("vendor", "name", "code", "generation", "machine_type", "bios")},
        "kernel": platform.release(),
        "lighting": info["lighting"],
        "ite_devices": [{"path": path, "product": f"048d:{product:04x}", "feature_report": size}
                        for path, product, size in model.ite_devices()],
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


def identify(kb, report):
    """Lights each key in turn; the person types the label printed on it."""
    labels = report["spectrum"].setdefault("labels", {})
    codes = [c for row in kb.grid for c in row if c] + kb.extra
    todo = [c for c in codes if str(c) not in labels]
    print(f"\n{len(todo)} of {len(codes)} lights to go. One key turns white while the rest stay dim blue.")
    print("Type what is printed on the white key (Esc, F1, A, Space, Numpad 7 ...), then Enter.")
    print("  Enter alone: nothing lit or can't see it    b: back one    q: stop (progress is kept)\n")
    profile = kb._profile()
    saved = kb.profile_effects(profile)
    i = 0
    try:
        while i < len(todo):
            code = todo[i]
            kb.light_keys({code: LIT}, DIM)
            answer = input(f"  [{i + 1}/{len(todo)}] key {code:#06x}: ").strip()
            if answer.lower() == "q":
                break
            if answer.lower() == "b":
                i = max(0, i - 1)
                labels.pop(str(todo[i]), None)
                continue
            labels[str(code)] = answer or "?"
            save(report)
            i += 1
    except (KeyboardInterrupt, EOFError):
        print()
    finally:
        kb.stop_live()
        kb.restore_profile(profile, saved)        # puts the keyboard's own lighting back
        save(report)
    print(f"\n{len(labels)} of {len(codes)} lights named. Run again with --identify to carry on.")


def main():
    parser = argparse.ArgumentParser(description="Report what a Legion keyboard's lighting chip supports.")
    parser.add_argument("--identify", action="store_true", help="light keys one by one and name them")
    args = parser.parse_args()

    report = base_report()
    if args.identify and os.path.exists(REPORT):          # carry on with earlier answers
        try:
            with open(REPORT) as f:
                labels = json.load(f).get("spectrum", {}).get("labels")
            if labels:
                report["spectrum"] = {"labels": labels}
        except (OSError, ValueError):
            pass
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
            labels = report.get("spectrum", {}).get("labels")
            read_keyboard(kb, report)
            if labels:
                report["spectrum"]["labels"] = labels
            s = report["spectrum"]
            print(f"Key grid: {s['width']} x {s['height']}, {sum(1 for r in s['grid'] for c in r if c)} keys, "
                  f"{len(s['extra'])} other lights, {s['layout_guess']} layout (guess)")
            if args.identify:
                save(report)
                identify(kb, report)
    elif args.identify:
        print("Naming keys only applies to per-key keyboards; the report is saved anyway.")

    save(report)
    print(f"\nSaved {REPORT}")
    if report["lighting"] == "spectrum":
        print(f"Please send it in: {ISSUE_URL}")
        print("(open the link, fill in the form and paste the file's contents where it asks)")
    else:
        print("This keyboard is not per-key, so there is nothing to send in. Thanks for checking.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
