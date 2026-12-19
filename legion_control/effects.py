"""Software lighting effects: computed frame by frame and sent to the keyboard in hardware 'static' mode."""
import math
import random

HARDWARE_EFFECTS = ["static", "breath", "wave", "hue", "off"]
SOFTWARE_EFFECTS = ["Police", "Scanner", "Heartbeat", "Fire", "Battery", "Soft Wave"]
# Shown during their season (seasons.py), and kept working in profiles all year
SEASONAL_EFFECTS = ["Christmas Lights", "Candle Flicker"]
ALL_EFFECTS = HARDWARE_EFFECTS + SOFTWARE_EFFECTS + SEASONAL_EFFECTS

# Display names for the effect menu (stored values stay the same for profile compatibility)
EFFECT_LABELS = {
    "static": "Static", "breath": "Breath", "wave": "Wave (hardware)", "hue": "Hue cycle", "off": "Off",
    "Police": "Police", "Scanner": "Scanner", "Heartbeat": "Heartbeat", "Fire": "Fire",
    "Battery": "Battery gauge", "Soft Wave": "Soft wave",
    "Christmas Lights": "Christmas lights", "Candle Flicker": "Candle flicker",
}

# Icons for the effect buttons (names from assets/mdi_codepoints.py)
EFFECT_ICONS = {
    "static": "palette", "breath": "weather-night", "wave": "waves", "hue": "palette-swatch-variant",
    "off": "lightbulb-off-outline", "Police": "police-badge", "Scanner": "radar", "Heartbeat": "heart-pulse",
    "Fire": "fire", "Battery": "battery-heart-variant", "Soft Wave": "gradient-horizontal",
    "Christmas Lights": "string-lights", "Candle Flicker": "candle",
}
SHORT_LABELS = {"wave": "Wave", "hue": "Hue", "Battery": "Battery"}

# Attention flash: (lit, milliseconds) steps, two quick flashes and then a pause
ATTENTION_PATTERN = ((True, 180), (False, 180), (True, 180), (False, 900))


def colour_use(effect):
    """How a pattern uses the zone colours: "multi" (each zone can differ), "single" (one colour for the whole
    keyboard, the first zone's) or "none" (fixed or rainbow colours, the zone colours are ignored)."""
    if effect in ("static", "breath", "Heartbeat", "Soft Wave"):
        return "multi"
    if effect == "Scanner":
        return "single"
    return "none"


def is_software(effect):
    return effect in SOFTWARE_EFFECTS or effect in SEASONAL_EFFECTS


def frame_delay(effect, speed, step):
    """Milliseconds until the next frame."""
    if effect == "Fire":
        return {1: 250, 2: 150, 3: 80, 4: 50}.get(speed, 100)  # at most 20 writes a second
    if effect == "Scanner":
        return {1: 400, 2: 250, 3: 120, 4: 60}.get(speed, 150)
    if effect == "Police":
        return {1: 600, 2: 350, 3: 180, 4: 90}.get(speed, 350)
    if effect == "Heartbeat":
        return {0: 120, 1: 180, 2: 120}.get(step % 4, 1200)  # two quick beats, then a pause
    if effect == "Christmas Lights":
        return {1: 700, 2: 450, 3: 280, 4: 160}.get(speed, 450)
    if effect == "Candle Flicker":
        return {1: 220, 2: 140, 3: 90, 4: 60}.get(speed, 140)
    return {1: 800, 2: 400, 3: 200, 4: 100}.get(speed, 400)


def frame(effect, step, colors, direction="LTR", battery=None, thresholds=(15, 75, 95)):
    """
    Colours for the zones at this step (as many as colors has: four, or more on zone keyboards).
    colors: the assigned zone colours ('rrggbb'); battery: dict from battery.read_battery
    thresholds: (low alert %, green from %, full bar from %)
    """
    n = len(colors)
    off = ["000000"] * n
    if effect == "Police":
        half = n // 2
        first, second = ("ff0000", "0000ff") if step % 2 == 0 else ("0000ff", "ff0000")
        return [first] * half + [second] * (n - half)
    if effect == "Scanner":
        res = list(off)
        sweep = list(range(n)) + list(range(n - 2, 0, -1)) or [0]
        res[sweep[step % len(sweep)]] = colors[0]
        return res
    if effect == "Heartbeat":
        return list(colors) if step % 4 in (0, 2) else off
    if effect == "Fire":
        return [f"{random.randint(180, 255):02x}{random.randint(0, 80):02x}00" for _ in range(n)]
    if effect == "Battery":
        return _battery_gauge(step, battery or {}, thresholds, n)
    if effect == "Christmas Lights":                # red, green and gold bulbs that move along and twinkle
        bulbs = ((230, 20, 30), (20, 170, 60), (255, 170, 0))
        out = []
        for i in range(n):
            r, g, b = bulbs[(i + step // 3) % 3]
            level = 1.0 if random.random() > 0.25 else random.uniform(0.15, 0.5)
            out.append(f"{int(r * level):02x}{int(g * level):02x}{int(b * level):02x}")
        return out
    if effect == "Candle Flicker":                  # warm candlelight, now and then a purple glint
        out = []
        for i in range(n):
            if random.random() < 0.06:
                out.append("6a1b9a")
                continue
            level = random.uniform(0.55, 1.0)
            out.append(f"{int(255 * level):02x}{int(110 * level * level):02x}00")
        return out
    if effect == "Soft Wave":
        if direction == "RTL":
            return [colors[(step + i) % n] for i in range(n)]
        return [colors[(step - i) % n] for i in range(n)]
    return off


def _battery_gauge(step, battery, thresholds, n=4):
    low, green, full = thresholds
    p = float(battery.get("capacity", 0))
    charging = battery.get("status") == "Charging"
    if p <= low:
        if charging:
            return ["ff0000"] + ["000000"] * (n - 1)  # plugged in: calm acknowledgement
        return ["ff0000" if step % 2 == 0 else "000000"] * n  # discharging: alarm
    quarters = 4 if p >= full else 3 if p >= 50 else 2 if p >= 25 else 1
    count = max(1, round(quarters * n / 4))
    base = (0, 255, 0) if p >= green else (200, 200, 0) if p >= 45 else (255, 120, 0) if p >= 20 else (255, 0, 0)
    pulse = 0.7 + 0.3 * abs(math.sin(step * 0.2))
    active = "{:02x}{:02x}{:02x}".format(*(int(c * pulse) for c in base))
    return [active if i < count else "000000" for i in range(n)]
