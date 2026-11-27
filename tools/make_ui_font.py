#!/usr/bin/env python3
"""
Rebuild the fonts of the Material 3 Expressive design: static Latin subsets of Google Sans Flex (SIL OFL 1.1),
with fully rounded terminals, saved as legion_control/assets/legion-sans-*.ttf.

Usage:  python3 tools/make_ui_font.py
Needs:  pip install fonttools   (only for this script, not for running the app)
"""
import os
import tempfile
import urllib.request

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

BASE = "https://raw.githubusercontent.com/google/fonts/main/ofl/googlesansflex/"
SOURCE = BASE + "GoogleSansFlex%5BROND%2Copsz%2Cslnt%2Cwdth%2Cwght%5D.ttf"
ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "legion_control", "assets")
WEIGHTS = {"Regular": 400, "Medium": 500, "Bold": 700, "ExtraBold": 800}
# Latin, Latin-1, general punctuation, arrows and the minus sign
UNICODES = [*range(0x20, 0x180), *range(0x2000, 0x2070), *range(0x2190, 0x2194), 0x20AC, 0x2122, 0x2212]


def main():
    with tempfile.TemporaryDirectory() as tmp:
        source = os.path.join(tmp, "flex.ttf")
        urllib.request.urlretrieve(SOURCE, source)
        urllib.request.urlretrieve(BASE + "OFL.txt", os.path.join(ASSETS, "LegionSans-OFL.txt"))
        for style, weight in WEIGHTS.items():
            font = instancer.instantiateVariableFont(
                TTFont(source), {"wght": weight, "ROND": 100, "opsz": 18, "wdth": 100, "slnt": 0})
            options = subset.Options()
            options.layout_features = ["kern", "liga", "tnum"]
            options.name_IDs = [0, 13, 14]
            subsetter = subset.Subsetter(options)
            subsetter.populate(unicodes=UNICODES)
            subsetter.subset(font)
            # One family name with real weights, so the app can ask for "Legion Sans" at any of them.
            names = {1: "Legion Sans", 2: style, 4: f"Legion Sans {style}", 6: f"LegionSans-{style}",
                     16: "Legion Sans", 17: style}
            for name_id, value in names.items():
                font["name"].setName(value, name_id, 3, 1, 0x409)
            font["OS/2"].usWeightClass = weight
            path = os.path.join(ASSETS, f"legion-sans-{style.lower()}.ttf")
            font.save(path)
            print(f"{path}: {os.path.getsize(path) // 1024} KB")


if __name__ == "__main__":
    main()
