"""Small helpers shared by both window designs."""


def hex_to_rgb(hex_val):
    hex_val = hex_val.lstrip("#")
    return tuple(int(hex_val[i:i + 2], 16) for i in (0, 2, 4))


def rgb_to_hex(rgb):
    return "{:02x}{:02x}{:02x}".format(*(max(0, min(255, int(c))) for c in rgb))


def battery_icon_name(capacity, charging):
    """mdi battery glyph for a level, e.g. battery-70 or battery-charging-80."""
    if charging:
        return "battery-charging-" + str(min((20, 50, 80, 100), key=lambda v: abs(v - capacity)))
    if capacity >= 95:
        return "battery"
    if capacity < 5:
        return "battery-outline"
    return f"battery-{max(10, min(90, round(capacity / 10) * 10))}"
