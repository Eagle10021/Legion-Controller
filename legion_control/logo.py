"""The Legion Control logo, drawn with Pillow so it can take the desktop's accent colour.

Same shape as images/logo.svg (a lightning bolt with a soft glow on a dark rounded square): edit that file for the
artwork, and keep the numbers here in step with it.
"""
import colorsys

from PIL import Image, ImageDraw, ImageFilter

DEFAULT_COLOR = "39c5bb"
BOLT = [(142, 58), (88, 138), (122, 138), (108, 198), (168, 112), (132, 112)]
BOLT_SCALE = 1.25
PLATE = (8, 8, 248, 248)
PLATE_RADIUS = 56
PLATE_TOP, PLATE_BOTTOM = (0x23, 0x25, 0x2C), (0x12, 0x13, 0x17)
GLOW_BLUR = 7
GLOW_OPACITY = 0.55


def _rgb(hex_val):
    hex_val = hex_val.lstrip("#")
    return tuple(int(hex_val[i:i + 2], 16) for i in (0, 2, 4))


def _tint(rgb, amount):
    """Mix a colour towards white."""
    return tuple(round(c + (255 - c) * amount) for c in rgb)


def _vertical_gradient(size, top, bottom):
    img = Image.new("RGB", (1, size))
    img.putdata([tuple(round(top[c] + (bottom[c] - top[c]) * y / max(1, size - 1)) for c in range(3)) for y in range(size)])
    return img.resize((size, size))


def render(color=DEFAULT_COLOR, size=256):
    """The logo as an RGBA image of size x size pixels in the given accent colour ('rrggbb')."""
    scale = 4 * max(1, 256 // size) if size < 256 else 2
    big = size * scale
    k = big / 256
    base = _rgb(color)
    # a very dark or very light accent would vanish on the plate or the bolt: keep some brightness
    h, s, v = colorsys.rgb_to_hsv(*(c / 255 for c in base))
    base = tuple(round(c * 255) for c in colorsys.hsv_to_rgb(h, s, max(v, 0.55)))
    top = _tint(base, 0.45)
    edge = _tint(base, 0.75)

    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    plate_mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(plate_mask).rounded_rectangle([c * k for c in PLATE], PLATE_RADIUS * k, fill=255)
    img.paste(_vertical_gradient(big, PLATE_TOP, PLATE_BOTTOM), (0, 0), plate_mask)
    ImageDraw.Draw(img, "RGBA").rounded_rectangle([c * k for c in PLATE], PLATE_RADIUS * k, outline=(255, 255, 255, 20),
                                                  width=max(1, round(1.5 * k)))

    points = [((128 + (x - 128) * BOLT_SCALE) * k, (128 + (y - 128) * BOLT_SCALE) * k) for x, y in BOLT]
    glow_mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(glow_mask).polygon(points, fill=round(255 * GLOW_OPACITY))
    # blur only the mask: blurring an RGBA layer would also darken the colour at the soft edges
    img.paste(Image.new("RGB", (big, big), base), (0, 0), glow_mask.filter(ImageFilter.GaussianBlur(GLOW_BLUR * k)))

    bolt_mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(bolt_mask).polygon(points, fill=255)
    ys = [p[1] for p in points]
    gradient = _vertical_gradient(big, top, base)
    # the gradient runs over the bolt's own height, as in the SVG
    y0, y1 = int(min(ys)), int(max(ys))
    fill = Image.new("RGB", (big, big), base)
    fill.paste(gradient.resize((big, max(1, y1 - y0))), (0, y0))
    img.paste(fill, (0, 0), bolt_mask)
    outline = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(outline).line(points + [points[0], points[1]], fill=edge + (128,), width=max(1, round(2 * k)), joint="curve")
    img.alpha_composite(outline)
    return img.resize((size, size), Image.LANCZOS)
