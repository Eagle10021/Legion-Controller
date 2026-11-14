"""Keyboard colours taken from the desktop wallpaper: one dominant colour, a palette of four, or a complementary set.

The wallpaper path comes from Plasma (the main monitor's desktop; a live wallpaper's still frame). Colours are
picked from the vivid pixels of a small copy of the image and made saturated and bright, since pale colours look
nearly white on the keyboard's RGB LEDs.
"""
import colorsys
import logging
import subprocess

from PIL import Image

log = logging.getLogger(__name__)

LIVE_PLUGIN = "com.eagle.tacetlive"
SCRIPT = (
    'desktops().forEach(function(d) { if (d.screen == 0) { '
    f'var g = d.wallpaperPlugin == "{LIVE_PLUGIN}" ? "{LIVE_PLUGIN}" : "org.kde.image"; '
    'd.currentConfigGroup = ["Wallpaper", g, "General"]; print("PATH=" + d.readConfig("Image")); } });'
)
SAMPLE = 96            # the image is shrunk to fit this many pixels square before counting colours
HUE_BINS = 36          # 10 degrees each
MIN_SEPARATION = 3     # palette colours are at least this many bins (30 degrees) apart


def wallpaper_path():
    """Image file of the main monitor's wallpaper, or None if Plasma can't be asked."""
    try:
        out = subprocess.run(["qdbus6", "org.kde.plasmashell", "/PlasmaShell", "org.kde.PlasmaShell.evaluateScript",
                              SCRIPT], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.TimeoutExpired) as e:
        log.warning("Could not ask Plasma for the wallpaper: %s", e)
        return None
    _, _, path = out.partition("PATH=")
    path = path.strip().removeprefix("file://")
    return path or None


def _hex(h, s, v):
    return "".join(f"{round(c * 255):02x}" for c in colorsys.hsv_to_rgb(h % 1.0, max(0.0, min(1.0, s)), max(0.0, min(1.0, v))))


def vivid(rgb):
    """'rrggbb' for a colour with its hue kept and its saturation and brightness raised for the LEDs."""
    h, s, _ = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))
    return _hex(h, max(s, 0.85), 1.0)


def _pixels(path):
    img = Image.open(path)
    img.draft("RGB", (SAMPLE * 4, SAMPLE * 4))      # JPEGs decode at reduced size: much faster for large wallpapers
    img = img.convert("RGB")
    img.thumbnail((SAMPLE, SAMPLE))
    return list(img.getdata())


def _hue_profile(pixels):
    """Per hue bin: total weight and summed colour of the vivid pixels, so near-black, near-white and grey are ignored."""
    weight = [0.0] * HUE_BINS
    total = [[0.0, 0.0, 0.0] for _ in range(HUE_BINS)]
    for r, g, b in pixels:
        h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        if s < 0.25 or v < 0.25:
            continue
        w = s * v
        i = int(h * HUE_BINS) % HUE_BINS
        weight[i] += w
        for c, value in enumerate((r, g, b)):
            total[i][c] += value * w
    return weight, total


def palette(path, count=4):
    """The `count` most prominent distinct colours of the wallpaper as 'rrggbb', vivid, ordered around the colour wheel
    starting from the most prominent one. Returns [] when the wallpaper has no colour (black and white or grey)."""
    weight, total = _hue_profile(_pixels(path))
    # smooth a little so a hue split across two bins counts as one peak
    smooth = [weight[i] + 0.5 * (weight[i - 1] + weight[(i + 1) % HUE_BINS]) for i in range(HUE_BINS)]
    if max(smooth) <= 0:
        return []
    picked = []
    for i in sorted(range(HUE_BINS), key=lambda i: -smooth[i]):
        if smooth[i] < 0.15 * max(smooth):
            break
        if all(min((i - j) % HUE_BINS, (j - i) % HUE_BINS) >= MIN_SEPARATION for j in picked):
            picked.append(i)
        if len(picked) == count:
            break
    colours = []
    for i in picked:
        near = [(i + d) % HUE_BINS for d in (-1, 0, 1)]
        w = sum(weight[j] for j in near) or 1.0
        rgb = [sum(total[j][c] for j in near) / w for c in range(3)]
        colours.append(vivid(rgb))
    return _order(colours, count)


def _order(colours, count):
    """Order around the colour wheel from the first (most prominent) colour; fill up with analogous shades if short."""
    if not colours:
        return []
    base_h = colorsys.rgb_to_hsv(*(int(colours[0][k:k + 2], 16) / 255 for k in (0, 2, 4)))[0]
    def hue(c):
        return colorsys.rgb_to_hsv(*(int(c[k:k + 2], 16) / 255 for k in (0, 2, 4)))[0]
    colours = sorted(colours, key=lambda c: (hue(c) - base_h) % 1.0)
    step = 0.06
    while len(colours) < count:      # a wallpaper with fewer colours than zones: shades either side of the colours it has
        src = colours[len(colours) % len(colours)]
        h, s, v = colorsys.rgb_to_hsv(*(int(src[k:k + 2], 16) / 255 for k in (0, 2, 4)))
        colours.append(_hex(h + step * (1 + len(colours) // 2) * (1 if len(colours) % 2 else -1), s, v))
    return colours[:count]


def dominant(path):
    """The single most prominent colour of the wallpaper, or None for a colourless one."""
    found = palette(path, 1)
    return found[0] if found else None


def complement(hex_val):
    """The colour opposite on the wheel."""
    h, s, v = colorsys.rgb_to_hsv(*(int(hex_val[k:k + 2], 16) / 255 for k in (0, 2, 4)))
    return _hex(h + 0.5, s, v)


def complementary(base, count=4):
    """Zone colours from one colour and its complement: the colour, a close neighbour, the complement, its neighbour."""
    h, s, v = colorsys.rgb_to_hsv(*(int(base[k:k + 2], 16) / 255 for k in (0, 2, 4)))
    comp = complement(base)
    ch = colorsys.rgb_to_hsv(*(int(comp[k:k + 2], 16) / 255 for k in (0, 2, 4)))[0]
    return [base, _hex(h + 0.08, s, v), _hex(ch - 0.08, s, v), comp][:count]


def zone_colours(path, mode):
    """Four zone colours for a wallpaper: mode "single" (its main colour on every zone), "palette" or "complement".
    None when the wallpaper has no colour to use."""
    colours = palette(path, 4)
    if not colours:
        return None
    if mode == "palette":
        return colours
    if mode == "complement":
        return complementary(colours[0])
    return [colours[0]] * 4


def mix(a, b, t):
    """Colour a fading into colour b ('rrggbb', t from 0 to 1). Vivid colours go round the colour wheel by the short way,
    so a blue to red fade passes through violet instead of grey."""
    ra, rb = [int(a[k:k + 2], 16) / 255 for k in (0, 2, 4)], [int(b[k:k + 2], 16) / 255 for k in (0, 2, 4)]
    ha, sa, va = colorsys.rgb_to_hsv(*ra)
    hb, sb, vb = colorsys.rgb_to_hsv(*rb)
    if min(sa, sb) < 0.15 or min(va, vb) < 0.05:     # black or grey end: no meaningful hue to travel along
        return "".join(f"{round((x + (y - x) * t) * 255):02x}" for x, y in zip(ra, rb))
    dh = ((hb - ha + 0.5) % 1.0) - 0.5
    return _hex(ha + dh * t, sa + (sb - sa) * t, va + (vb - va) * t)
