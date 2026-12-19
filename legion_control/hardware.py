"""Hardware access: keyboard lighting (4-zone, per-key or white) and the ideapad_acpi charging controls."""
import logging
import os
import re
import subprocess

try:
    import usb.core
except ImportError:          # only the 4-zone keyboard needs pyusb; the keyboard report runs without it
    usb = None

log = logging.getLogger(__name__)


KBD_LED_GLOB = "/sys/class/leds/*kbd_backlight/brightness"
_last_check = 0.0


def _firmware_level():
    """The firmware backlight level (0 = off), or None on keyboards without the kernel's kbd_backlight LED."""
    import glob
    for path in glob.glob(KBD_LED_GLOB):
        try:
            with open(path) as f:
                return int(f.read().strip() or 0)
        except (OSError, ValueError):
            return None
    return None


def _set_firmware_level(level):
    result = subprocess.run(["busctl", "--system", "call", "org.freedesktop.UPower",
                             "/org/freedesktop/UPower/KbdBacklight", "org.freedesktop.UPower.KbdBacklight",
                             "SetBrightness", "i", str(level)], capture_output=True, text=True)
    if result.returncode != 0:
        log.warning("Couldn't set the keyboard backlight to %s: %s", level, result.stderr.strip())


def wake_backlight(level, now=False):
    """Fn+Space (or the app's Off) turns the keyboard off in the firmware (the kernel's kbd_backlight LED); colours
    sent over USB stay dark until it is on again. Turns it back on at level (1 low, 2 high) through UPower, which
    needs no password; True if it did. Unless now is set, checked at most once a second, since lighting is applied many times a
    second during effects."""
    global _last_check
    import time
    if not now and time.monotonic() - _last_check < 1:
        return False
    _last_check = time.monotonic()
    if _firmware_level() == 0:
        _set_firmware_level(level)
        return True
    return False


def backlight_off():
    """True off: switches the backlight off in the firmware, like Fn+Space, not only to black over USB."""
    global _last_check
    _last_check = 0.0                  # the next lighting change turns it on again straight away
    if _firmware_level():
        _set_firmware_level(0)


class LedController:
    """
    Talks to the Lenovo Legion 4-zone lighting chip (ITE 8295 and its relatives, 048d:c9xx) with raw USB
    control transfers. Needs write access to the USB device (udev rule: idVendor 048d, idProduct c9??, MODE 0666).
    """
    VENDOR = 0x048D
    PRODUCT = 0xC965
    EFFECT = {"static": 1, "breath": 3, "wave": 4, "hue": 6, "off": 1}
    kind = "rgb4"

    def __init__(self, product=None):
        self.PRODUCT = product or self.PRODUCT
        if usb is None:
            raise RuntimeError("pyusb is not installed")
        self.device = usb.core.find(idVendor=self.VENDOR, idProduct=self.PRODUCT)
        if self.device is None:
            log.warning("Keyboard lighting controller %04x:%04x not found", self.VENDOR, self.PRODUCT)

    @property
    def available(self):
        return self.device is not None

    def build_control_string(self, effect, colors=None, speed=1, brightness=1, wave_direction=None):
        """
        Build the 32-byte payload.

        effect: 'static', 'breath', 'wave', 'hue' or 'off'
        colors: 4 hex strings 'RRGGBB' (or 'r,g,b'), one per zone
        speed: 1-4, brightness: 1 (low) or 2 (high), wave_direction: 'LTR' / 'RTL'
        """
        data = [204, 22]
        if effect == "off":
            data.append(self.EFFECT["off"])
            data += [0] * 30
            return data
        data.append(self.EFFECT[effect])
        data.append(speed)
        data.append(brightness)
        if effect not in ["static", "breath"]:
            data += [0] * 12
        else:
            chunk = [0, 0, 0]
            for section in range(4):
                if colors and section < len(colors) and colors[section].strip():
                    color = colors[section].lower()
                    if re.match(r"^[0-9a-f]{6}$", color):
                        chunk = [int(color[i:i + 2], 16) for i in range(0, 6, 2)]
                    elif "," in color:
                        components = color.split(",")
                        if all(c.strip().isdigit() for c in components):
                            chunk = [max(0, min(255, int(c))) for c in components[:3]]
                        else:
                            raise ValueError(f"Invalid RGB format: {color}")
                    else:
                        raise ValueError(f"Invalid color model: {color}")
                data += chunk
        data += [0]
        if wave_direction is not None:
            wd = wave_direction.upper()
            data += [1, 0] if wd == "RTL" else [0, 1] if wd == "LTR" else [0, 0]
        else:
            data += [0, 0]
        data += [0] * 13
        return data

    _last_sent = None

    def forget_state(self):
        """After sleep the chip may have reset: the next payload is sent even if it matches the last one."""
        self._last_sent = None

    def send_control_string(self, data):
        """Send a payload. Returns True on success; errors are logged, not raised. A payload identical to the last
        one is skipped: effects that repeat frames (Battery, Heartbeat pauses) don't write the chip again."""
        if not self.device:
            return False
        if list(data) == self._last_sent:
            return True
        try:
            if self.device.is_kernel_driver_active(0):
                try:
                    self.device.detach_kernel_driver(0)
                except usb.core.USBError:
                    pass
            self.device.ctrl_transfer(bmRequestType=0x21, bRequest=0x9, wValue=0x03CC, wIndex=0x00,
                                      data_or_wLength=data)
            self._last_sent = list(data)
            return True
        except usb.core.USBError as e:
            self._last_sent = None
            log.error("USB write to the keyboard failed: %s", e)
            return False


def _rgb(color):
    """'RRGGBB' or 'r,g,b' to an (r, g, b) tuple; black when unreadable."""
    color = (color or "").strip().lower()
    if re.match(r"^[0-9a-f]{6}$", color):
        return tuple(int(color[i:i + 2], 16) for i in (0, 2, 4))
    parts = [p.strip() for p in color.split(",")]
    if len(parts) == 3 and all(p.isdigit() for p in parts):
        return tuple(max(0, min(255, int(p))) for p in parts)
    return 0, 0, 0


class SpectrumController:
    """
    The per-key ("Spectrum") lighting chip of newer Legions, over hidraw feature reports (protocol as in Lenovo
    Legion Toolkit). It takes the same requests as the 4-zone controller: the four zones are the keyboard split
    into four column bands. Plain colours and the app's own effects are streamed as live colours (the chip's
    Aurora mode), so the keyboard's memory is only written when a firmware effect actually changes.
    """
    kind = "spectrum"
    HEAD, SIZE = 0x07, 960
    OP = {"compat": 0xD1, "key_count": 0xC4, "key_page": 0xC5, "set_profile": 0xC8, "profile": 0xCA,
          "set_effect": 0xCB, "effect": 0xCC, "brightness": 0xCD, "set_brightness": 0xCE,
          "aurora": 0xD0, "bitmap": 0xA1}
    ALL_KEYS = 0x65
    AURORA_SYNC, RAINBOW_WAVE, COLOR_PULSE, SMOOTH = 13, 2, 4, 6
    LEVELS = {1: 5, 2: 9}              # low / high brightness on the chip's 0-9 scale

    def __init__(self, path):
        self.path = path
        self.fd = None
        self.zones = [[], [], [], []]
        self.extra = []
        self._aurora = None            # the profile streaming is running on
        self._written = None           # the last effect description written, to skip identical writes
        self._brightness = None
        try:
            self.fd = os.open(path, os.O_RDWR)
            if self._ask(self.OP["compat"])[4] != 0:
                raise OSError("the chip reports it is not compatible")
            self._read_key_map()
        except OSError as e:
            log.warning("Per-key keyboard %s not usable: %s", path, e)
            if self.fd is not None:
                os.close(self.fd)
            self.fd = None

    @property
    def available(self):
        return self.fd is not None

    # ---------------------------------------------------------------- feature reports
    @staticmethod
    def _ioc(nr, size):
        return (3 << 30) | (size << 16) | (ord("H") << 8) | nr      # _IOC(_IOC_READ | _IOC_WRITE, 'H', nr, size)

    def _set(self, payload):
        import fcntl
        buf = bytearray(self.SIZE)
        buf[:len(payload)] = payload
        fcntl.ioctl(self.fd, self._ioc(0x06, self.SIZE), bytes(buf))

    def _ask(self, op, *args):
        import fcntl
        self._set(bytes([self.HEAD, op, 0xC0, 0x03, *args]))
        buf = bytearray(self.SIZE)
        buf[0] = self.HEAD
        fcntl.ioctl(self.fd, self._ioc(0x07, self.SIZE), buf, True)
        return bytes(buf)

    def _read_key_map(self):
        count = self._ask(self.OP["key_count"], 7)
        height, width = count[5], count[6]
        self.width, self.height, self.grid = width, height, []
        columns = {}
        for row in range(height):
            page = self._ask(self.OP["key_page"], 7, row)
            self.grid.append([int.from_bytes(page[6 + x * 3 + 1:6 + x * 3 + 3], "little") for x in range(width)])
            for x, code in enumerate(self.grid[-1]):
                if code:
                    columns.setdefault(x, []).append(code)
        for x, codes in columns.items():
            self.zones[min(3, x * 4 // max(1, width))] += codes
        page = self._ask(self.OP["key_page"], 8, 0)
        self.extra = [c for c in (int.from_bytes(page[6 + x * 3 + 1:6 + x * 3 + 3], "little") for x in range(width))
                      if c]
        log.info("Per-key keyboard: %d x %d, %d keys", width, height, sum(map(len, self.zones)) + len(self.extra))

    def _profile(self):
        return self._ask(self.OP["profile"])[4] or 1

    # ---------------------------------------------------------------- reading the keyboard (for reports)
    def brightness(self):
        return self._ask(self.OP["brightness"])[4]

    def profile_effects(self, profile):
        """A profile's effects as stored on the chip: [(raw bytes, summary dict)], parsed as in Lenovo Legion Toolkit."""
        data = self._ask(self.OP["effect"], profile)
        effects, i, last = [], 7, 1
        while i + 15 <= len(data):
            number = data[i]
            if number < last:
                break
            last = number
            start = i
            kind, speed, clockwise, direction, color_mode = data[i + 3], data[i + 5], data[i + 7], data[i + 9], data[i + 11]
            i += 14
            colors = [data[i + 1 + 3 * c:i + 4 + 3 * c].hex() for c in range(data[i])]
            i += 1 + 3 * data[i]
            if i >= len(data):
                break
            keys = [int.from_bytes(data[i + 1 + 2 * k:i + 3 + 2 * k], "little") for k in range(data[i])]
            i += 1 + 2 * data[i]
            effects.append((bytes(data[start:i]), {"type": kind, "speed": speed, "clockwise": clockwise,
                                                    "direction": direction, "color_mode": color_mode,
                                                    "colors": colors, "keys": keys}))
        return effects

    def restore_profile(self, profile, effects):
        """Writes back effects read by profile_effects()."""
        body = bytearray([self.HEAD, self.OP["set_effect"], 0, 0x03, profile, 1, 1])
        for raw, _ in effects:
            body += raw
        body[2] = len(body) % 255
        self._set(bytes(body))
        self._written = None
        self._set(bytes([self.HEAD, self.OP["set_profile"], 0xC0, 0x03, profile]))

    def light_keys(self, colors, default=(0, 0, 0)):
        """Live colours for single keys: {key code: (r, g, b)}; every other key gets default."""
        if self._aurora is None:
            self._stream([default] * 4)
        codes = [c for row in self.grid for c in row if c] + self.extra
        items = [(code, colors.get(code, default)) for code in codes]
        per_report = (self.SIZE - 4) // 5
        for start in range(0, len(items), per_report):
            body = bytearray([self.HEAD, self.OP["bitmap"], 0xC0, 0x03])
            for code, (r, g, b) in items[start:start + per_report]:
                body += code.to_bytes(2, "little") + bytes((r, g, b))
            self._set(bytes(body))

    def stop_live(self):
        if self._aurora is not None:
            self._set(bytes([self.HEAD, self.OP["aurora"], 0xC0, 0x03, 2, self._aurora]))
            self._aurora = None

    # ---------------------------------------------------------------- the 4-zone interface
    def build_control_string(self, effect, colors=None, speed=1, brightness=1, wave_direction=None):
        return {"effect": effect, "colors": [_rgb(c) for c in (colors or [])][:4], "speed": max(1, min(3, speed)),
                "brightness": self.LEVELS.get(brightness, 9), "direction": (wave_direction or "LTR").upper()}

    def send_control_string(self, data):
        if not self.available:
            return False
        try:
            if data["effect"] == "off":
                self._set_brightness(0)
                return True
            self._set_brightness(data["brightness"])
            if data["effect"] == "static":
                self._stream(data["colors"])
            else:
                self._firmware_effect(data)
            return True
        except OSError as e:
            log.error("Writing to the per-key keyboard failed: %s", e)
            return False

    def _set_brightness(self, level):
        if level != self._brightness:
            self._set(bytes([self.HEAD, self.OP["set_brightness"], 0xC0, 0x03, level]))
            self._brightness = level

    def _write_effects(self, profile, effects):
        """effects: [(type, speed, direction, colours, keys)] as one profile description."""
        body = bytearray([self.HEAD, self.OP["set_effect"], 0, 0x03, profile, 1, 1])
        for number, (kind, speed, direction, colors, keys) in enumerate(effects, 1):
            color_mode = 2 if colors else (1 if kind in (self.COLOR_PULSE, self.SMOOTH) else 0)
            body += bytes([number, 0x06, 0x01, kind, 0x02, speed, 0x03, 0, 0x04, direction, 0x05, color_mode,
                           0x06, 0x00, len(colors)])
            for c in colors:
                body += bytes(c)
            body.append(len(keys))
            for k in keys:
                body += k.to_bytes(2, "little")
        body[2] = len(body) % 255
        if bytes(body) != self._written:
            self._set(bytes(body))
            self._written = bytes(body)

    def _stream(self, colors):
        colors = (colors + [(0, 0, 0)] * 4)[:4]
        if self._aurora is None:
            profile = self._profile()
            self._write_effects(profile, [(self.AURORA_SYNC, 0, 0, [], [self.ALL_KEYS])])
            self._set(bytes([self.HEAD, self.OP["aurora"], 0xC0, 0x03, 1, profile]))
            self._aurora = profile
        items = [(code, colors[zone]) for zone, codes in enumerate(self.zones) for code in codes]
        average = tuple(sum(c[i] for c in colors) // 4 for i in range(3))
        items += [(code, average) for code in self.extra]
        per_report = (self.SIZE - 4) // 5
        for start in range(0, len(items), per_report):
            body = bytearray([self.HEAD, self.OP["bitmap"], 0xC0, 0x03])
            for code, (r, g, b) in items[start:start + per_report]:
                body += code.to_bytes(2, "little") + bytes((r, g, b))
            self._set(bytes(body))

    def _firmware_effect(self, data):
        if self._aurora is not None:
            self._set(bytes([self.HEAD, self.OP["aurora"], 0xC0, 0x03, 2, self._aurora]))
            self._aurora = None
        profile = self._profile()
        speed, effect = data["speed"], data["effect"]
        if effect == "wave":
            effects = [(self.RAINBOW_WAVE, speed, 3 if data["direction"] == "RTL" else 4, [], [self.ALL_KEYS])]
        elif effect == "hue":
            effects = [(self.SMOOTH, speed, 0, [], [self.ALL_KEYS])]
        else:                                                      # breath: each zone pulses in its colour
            effects = [(self.COLOR_PULSE, speed, 0, [data["colors"][i]], self.zones[i])
                       for i in range(min(4, len(data["colors"]))) if self.zones[i]]
        self._write_effects(profile, effects)
        self._set(bytes([self.HEAD, self.OP["set_profile"], 0xC0, 0x03, profile]))


class LampArrayController:
    """
    A HID LampArray ("Dynamic Lighting") keyboard, such as the 24-zone RGB keyboard of 2025 Legions (ITE 8258,
    048d:c195), over hidraw feature reports. The protocol is the standard one from the HID Lighting and Illumination
    usage page (0x59); report IDs and layouts are read from the device's own descriptor, the lamps and their
    positions from the device. The app's zones are runs of neighbouring lamps in left-to-right order, set by where
    they break (set_breaks): four equal zones by default, any sizes the user chooses, up to one zone per lamp.
    LampArray devices have no stored effects, so Breath, Wave and Hue are animated here in a background thread.
    """
    kind = "lamparray"
    PAGE = 0x59 << 16
    ATTRIBUTES, ATTR_REQUEST, ATTR_RESPONSE, MULTI, RANGE, CONTROL = 0x02, 0x20, 0x22, 0x50, 0x60, 0x70
    LAMP_COUNT, WIDTH, KIND, MIN_INTERVAL = 0x03, 0x04, 0x07, 0x08
    LAMP_ID, POS_X, POS_Y = 0x21, 0x23, 0x24
    MULTI_COUNT, FLAGS, RED, GREEN, BLUE, INTENSITY = 0x03, 0x55, 0x51, 0x52, 0x53, 0x54
    ID_START, ID_END, AUTONOMOUS = 0x61, 0x62, 0x71
    LOW = 0.4                          # low brightness, as a share of full

    def __init__(self, path):
        import threading
        from . import model
        self.path, self.fd = path, None
        self.zones, self.lamps, self.reports, self.breaks = [[], [], [], []], [], {}, []
        self._lock = threading.Lock()
        self._thread, self._animation, self._autonomous = None, None, None
        self.interval = 0.033
        try:
            with open(f"/sys/class/hidraw/{os.path.basename(path)}/device/report_descriptor", "rb") as f:
                reports = model.hid_reports(f.read())
            for rid, report in reports.items():
                if report["collection"] >> 16 == 0x59:
                    self.reports[report["collection"] & 0xFFFF] = (rid, report)
            missing = [n for n in (self.ATTRIBUTES, self.ATTR_REQUEST, self.ATTR_RESPONSE, self.MULTI, self.CONTROL)
                       if n not in self.reports]
            if missing:
                raise OSError(f"LampArray reports missing from the descriptor: {missing}")
            self.fd = os.open(path, os.O_RDWR)
            self._read_lamps()
        except (OSError, ValueError) as e:
            log.warning("LampArray keyboard %s not usable: %s", path, e)
            if self.fd is not None:
                os.close(self.fd)
            self.fd = None

    @property
    def available(self):
        return self.fd is not None

    # ---------------------------------------------------------------- feature reports
    def _get(self, name):
        """Reads a feature report: {usage: [values]}."""
        import fcntl
        rid, report = self.reports[name]
        buf = bytearray(report["size"])
        buf[0] = rid
        fcntl.ioctl(self.fd, SpectrumController._ioc(0x07, len(buf)), buf, True)
        return self._unpack(report, bytes(buf[1:] if rid else buf))

    @staticmethod
    def _unpack(report, data):
        values = {}
        for usage, offset, size, _ in report["fields"]:
            raw = int.from_bytes(data[offset // 8:(offset + size + 7) // 8], "little") >> (offset % 8)
            values.setdefault(usage & 0xFFFF, []).append(raw & ((1 << size) - 1))
        return values

    def _set(self, name, values):
        """Writes a feature report; values: {usage: [values in order]} (missing ones are 0)."""
        import fcntl
        rid, report = self.reports[name]
        payload, used = 0, {}
        for usage, offset, size, _ in report["fields"]:
            n = used.get(usage & 0xFFFF, 0)
            used[usage & 0xFFFF] = n + 1
            seq = values.get(usage & 0xFFFF, [])
            value = seq[n] if n < len(seq) else 0
            payload |= (int(value) & ((1 << size) - 1)) << offset
        body = payload.to_bytes(report["size"] - (1 if rid else 0), "little")
        buf = (bytes([rid]) + body) if rid else body
        with self._lock:
            fcntl.ioctl(self.fd, SpectrumController._ioc(0x06, len(buf)), buf)

    def _channel_max(self, name, usage):
        """The largest value a colour channel takes in a report (its logical maximum), 255 when unknown."""
        for u, _, _, lmax in self.reports[name][1]["fields"]:
            if u & 0xFFFF == usage and lmax > 0:
                return lmax
        return 255

    def _read_lamps(self):
        attrs = self._get(self.ATTRIBUTES)
        count = attrs.get(self.LAMP_COUNT, [0])[0]
        if not count:
            raise OSError("the device reports no lamps")
        self.interval = max(0.016, attrs.get(self.MIN_INTERVAL, [0])[0] / 1e6)
        for lamp in range(count):
            self._set(self.ATTR_REQUEST, {self.LAMP_ID: [lamp]})
            info = self._get(self.ATTR_RESPONSE)
            self.lamps.append((info.get(self.LAMP_ID, [lamp])[0], info.get(self.POS_X, [lamp])[0],
                               info.get(self.POS_Y, [0])[0]))
        self.set_breaks(self.even_breaks(4))
        self.batch = sum(1 for u, *_ in self.reports[self.MULTI][1]["fields"] if u & 0xFFFF == self.LAMP_ID)
        self.max = {c: self._channel_max(self.MULTI, c) for c in (self.RED, self.GREEN, self.BLUE, self.INTENSITY)}
        log.info("LampArray keyboard: %d lamps (kind %s), %d per update, zones %s", count,
                 attrs.get(self.KIND, ["?"])[0], self.batch, [len(z) for z in self.zones])

    def zone_choices(self):
        """Zone counts that split the lamps into equal groups: from four up to one zone per lamp (the presets)."""
        count = len(self.lamps)
        return [n for n in range(4, count + 1) if count % n == 0] or [count]

    def even_breaks(self, n):
        """The breaks that split the lamps into n groups of (nearly) equal size."""
        count = len(self.lamps)
        n = max(1, min(count, int(n)))
        return [round(k * count / n) for k in range(1, n)]

    def set_breaks(self, breaks):
        """
        Splits the lamps, in left-to-right order, into zones. breaks: the positions (1 to lamps - 1) where a new zone
        starts, so [6, 12, 18] gives four zones of six on a 24-lamp keyboard. Invalid entries are dropped; returns
        the breaks in use.
        """
        count = len(self.lamps)
        breaks = sorted({int(b) for b in breaks if isinstance(b, (int, float)) and 0 < int(b) < count})
        ordered = [lamp for lamp, _, _ in sorted(self.lamps, key=lambda lamp: (lamp[1], lamp[2]))]
        bounds = [0] + breaks + [count]
        self.zones = [ordered[a:b] for a, b in zip(bounds, bounds[1:])]
        self.breaks = breaks
        self._data = None
        return breaks

    def gap_edges(self):
        """Where each gap between neighbouring lamps lies, as fractions (0-1) of the lamps' width from left to right:
        lamps - 1 values, the places a zone can start."""
        xs = sorted(x for _, x, _ in self.lamps)
        low, high = xs[0], xs[-1]
        if high == low:
            return [k / len(xs) for k in range(1, len(xs))]
        return [((a + b) / 2 - low) / (high - low) for a, b in zip(xs, xs[1:])]

    def zone_edges(self):
        """Where one zone ends and the next begins, as fractions (0-1) of the lamps' width from left to right."""
        gaps = self.gap_edges()
        return [gaps[b - 1] for b in self.breaks]

    def describe(self):
        """The lamps for a keyboard report: id, x and y in micrometres, and the zone each is in."""
        zone = {lamp: z for z, lamps in enumerate(self.zones) for lamp in lamps}
        return {"lamps": [{"id": i, "x": x, "y": y, "zone": zone.get(i)} for i, x, y in self.lamps],
                "per_update": self.batch, "min_interval_ms": round(self.interval * 1000, 1)}

    def _take_control(self):
        if self._autonomous is not False:
            self._set(self.CONTROL, {self.AUTONOMOUS: [0]})
            self._autonomous = False

    def forget_state(self):
        """After sleep: the keyboard may have gone back to its own lighting, so the next write takes over again."""
        self._autonomous, self._data = None, None

    def release(self):
        """Gives the lighting back to the keyboard's own (autonomous) mode."""
        self._stop_animation()
        if self.available:
            self._set(self.CONTROL, {self.AUTONOMOUS: [1]})
            self._autonomous = True

    def _paint(self, colors):
        """colors: {lamp id: (r, g, b)} with 0-255 channels, sent in as few reports as the device allows."""
        self._take_control()
        items = list(colors.items())
        top = [self.max[c] for c in (self.RED, self.GREEN, self.BLUE)]
        for start in range(0, len(items), max(1, self.batch)):
            chunk = items[start:start + self.batch]
            last = start + self.batch >= len(items)
            self._set(self.MULTI, {
                self.MULTI_COUNT: [len(chunk)], self.FLAGS: [1 if last else 0],
                self.LAMP_ID: [lamp for lamp, _ in chunk],
                self.RED: [round(c[0] * top[0] / 255) for _, c in chunk],
                self.GREEN: [round(c[1] * top[1] / 255) for _, c in chunk],
                self.BLUE: [round(c[2] * top[2] / 255) for _, c in chunk],
                self.INTENSITY: [self.max[self.INTENSITY]] * len(chunk)})

    def _zone_colors(self, colors, scale=1.0):
        n = len(self.zones)
        colors = (list(colors) + [(0, 0, 0)] * n)[:n]
        return {lamp: tuple(int(v * scale) for v in colors[z]) for z, lamps in enumerate(self.zones) for lamp in lamps}

    # ---------------------------------------------------------------- animations (Breath, Wave, Hue)
    def _stop_animation(self):
        self._animation = None
        thread, self._thread = self._thread, None
        if thread and thread.is_alive():
            thread.join(timeout=1)

    def _animate(self, data):
        import colorsys
        import math
        import threading
        import time
        self._stop_animation()
        self._animation = token = object()
        scale = data["scale"]
        period = {1: 6.0, 2: 4.0, 3: 2.5, 4: 1.5}.get(data["speed"], 4.0)
        xs = {lamp: x for lamp, x, _ in self.lamps}
        low, high = min(xs.values()), max(xs.values())
        sign = -1 if data["direction"] == "RTL" else 1

        def frame(t):
            if data["effect"] == "breath":
                level = 0.5 - 0.5 * math.cos(2 * math.pi * t / period)
                return self._zone_colors(data["colors"], scale * (0.05 + 0.95 * level))
            if data["effect"] == "hue":
                r, g, b = colorsys.hsv_to_rgb((t / (period * 2)) % 1, 1, 1)
                return {lamp: (int(r * 255 * scale), int(g * 255 * scale), int(b * 255 * scale)) for lamp in xs}
            out = {}                                                  # wave: a rainbow moving across the keys
            for lamp, x in xs.items():
                pos = 0 if high == low else (x - low) / (high - low)
                r, g, b = colorsys.hsv_to_rgb((pos - sign * t / period) % 1, 1, 1)
                out[lamp] = (int(r * 255 * scale), int(g * 255 * scale), int(b * 255 * scale))
            return out

        def run():
            start = time.monotonic()
            while self._animation is token:
                try:
                    self._paint(frame(time.monotonic() - start))
                except OSError as e:
                    log.error("LampArray animation stopped: %s", e)
                    return
                time.sleep(max(self.interval, 0.033))

        self._thread = threading.Thread(target=run, daemon=True)
        self._thread.start()

    # ---------------------------------------------------------------- the zone interface
    def build_control_string(self, effect, colors=None, speed=1, brightness=1, wave_direction=None):
        return {"effect": effect, "colors": [_rgb(c) for c in (colors or [])][:len(self.zones)],
                "speed": max(1, min(4, speed)), "scale": self.LOW if brightness == 1 else 1.0, "direction": (wave_direction or "LTR").upper()}

    def send_control_string(self, data):
        if not self.available:
            return False
        try:
            if data["effect"] in ("breath", "wave", "hue"):
                if not (self._thread and self._thread.is_alive() and self._data == data):
                    self._data = data
                    self._animate(data)
                return True
            self._stop_animation()
            self._data = data
            if data["effect"] == "off":
                self._paint({lamp: (0, 0, 0) for lamp, _, _ in self.lamps})
            else:
                self._paint(self._zone_colors(data["colors"], data["scale"]))
            return True
        except OSError as e:
            log.error("Writing to the LampArray keyboard failed: %s", e)
            return False

    _data = None


class WhiteBacklight:
    """
    A white keyboard backlight, through UPower (no password needed). Takes the 4-zone requests: any lit
    colour turns it on at the chosen level, black or "off" turns it off.
    """
    kind = "white"

    def __init__(self, levels):
        self.levels = levels
        self._sent = None

    available = True

    def build_control_string(self, effect, colors=None, speed=1, brightness=1, wave_direction=None):
        return 0 if effect == "off" else min(self.levels, brightness)

    def forget_state(self):
        self._sent = None

    def send_control_string(self, level):
        if level == self._sent:
            return True
        result = subprocess.run(["busctl", "--system", "call", "org.freedesktop.UPower",
                                 "/org/freedesktop/UPower/KbdBacklight", "org.freedesktop.UPower.KbdBacklight",
                                 "SetBrightness", "i", str(level)], capture_output=True, text=True)
        if result.returncode != 0:
            log.error("Setting the keyboard backlight failed: %s", result.stderr.strip())
            return False
        self._sent = level
        return True


def lighting_controller(kind, detail):
    """The controller for what model.lighting() found, or None."""
    if kind == "spectrum":
        return SpectrumController(detail)
    if kind == "rgb4":
        return LedController(detail)
    if kind == "lamparray":
        return LampArrayController(detail)
    if kind == "white":
        return WhiteBacklight(detail)
    return None


class PowerController:
    """
    Conservation mode and Rapid Charge. Newer kernels (7.3, for one) offer them as the battery's charge_types
    (Fast / Standard / Long_Life, where ideapad_acpi no longer has conservation_mode); older ones through
    ideapad_acpi sysfs, with an acpi_call fallback for Rapid Charge.
    The sysfs files are root-only, so writes go through a single pkexec call per change.
    """
    RAPID_ACPI = "\\_SB.PCI0.LPC0.EC0.VPC0.SBMC "
    CHARGE_TYPES = {"Conservation Mode": "Long_Life", "Normal Charging": "Standard", "Rapid Charge": "Fast"}

    def __init__(self):
        self.charge_types_path = self._find_charge_types()
        # A firmware charge limit (charge_control_end_threshold), offered by some laptops' batteries; not this
        # Legion 5 Gen 6, whose Conservation limit is fixed
        self.limit_path = self._find_battery_file("charge_control_end_threshold")
        self.conservation_path = self._find("conservation_mode")
        self.rapid_path = self._find("rapid_charge")
        self.has_acpi_call = os.path.exists("/proc/acpi/call")
        self.has_conservation = self.conservation_path is not None
        self.has_rapid = self.rapid_path is not None or self.has_acpi_call
        if self.charge_types_path:
            offered = self._charge_types()[0]
            self.has_conservation = "Long_Life" in offered
            self.has_rapid = "Fast" in offered

    @staticmethod
    def _find_battery_file(name):
        base = "/sys/class/power_supply"
        if os.path.isdir(base):
            for entry in sorted(os.listdir(base)):
                path = os.path.join(base, entry, name)
                if entry.startswith("BAT") and os.path.exists(path):
                    return path
        return None

    def get_limit(self):
        """The firmware charge limit in %, or None when the battery has none."""
        if not self.limit_path:
            return None
        try:
            with open(self.limit_path) as f:
                return int(f.read().strip())
        except (OSError, ValueError):
            return None

    def set_limit(self, percent):
        if not self.limit_path or not 20 <= int(percent) <= 100:
            return False
        value = str(int(percent))
        try:
            with open(self.limit_path, "w") as f:
                f.write(value)
        except PermissionError:
            result = subprocess.run(["pkexec", "sh", "-c", f"echo {value} > {_shq(self.limit_path)}"],
                                    capture_output=True, text=True)
            if result.returncode != 0:
                log.warning("Changing the charge limit was cancelled or failed: %s", result.stderr.strip())
        except OSError as e:
            log.error("Changing the charge limit failed: %s", e)
        return self.get_limit() == int(percent)

    @staticmethod
    def _find_charge_types():
        base = "/sys/class/power_supply"
        if os.path.isdir(base):
            for entry in sorted(os.listdir(base)):
                path = os.path.join(base, entry, "charge_types")
                if entry.startswith("BAT") and os.path.exists(path):
                    return path
        return None

    def _charge_types(self):
        """(offered types, the active one) from a line such as 'Fast Standard [Long_Life]'."""
        try:
            with open(self.charge_types_path) as f:
                words = f.read().split()
        except OSError:
            return [], None
        active = next((w.strip("[]") for w in words if w.startswith("[")), None)
        return [w.strip("[]") for w in words], active

    @staticmethod
    def _find(name):
        drivers_dir = "/sys/bus/platform/drivers/ideapad_acpi"
        if os.path.isdir(drivers_dir):
            for entry in os.listdir(drivers_dir):
                path = os.path.join(drivers_dir, entry, name)
                if entry.startswith("VPC") and os.path.exists(path):
                    return path
        for root, _dirs, files in os.walk("/sys/devices/platform"):
            if name in files:
                return os.path.join(root, name)
        return None

    @staticmethod
    def _read_flag(path):
        try:
            with open(path) as f:
                return f.read().strip() == "1"
        except OSError:
            return False

    def get_conservation(self):
        if self.charge_types_path:
            return self._charge_types()[1] == "Long_Life"
        return self.has_conservation and self._read_flag(self.conservation_path)

    def get_rapid(self):
        if self.charge_types_path:
            return self._charge_types()[1] == "Fast"
        return self.rapid_path is not None and self._read_flag(self.rapid_path)

    def current_mode(self):
        if self.get_conservation():
            return "Conservation Mode"
        if self.get_rapid():
            return "Rapid Charge"
        return "Normal Charging"

    def set_mode(self, mode):
        """
        Switch to 'Normal Charging', 'Conservation Mode' or 'Rapid Charge'.
        Tries a direct write first (works if a udev rule grants access), otherwise one pkexec prompt.
        Returns True if the mode now reads back as requested.
        """
        conservation = mode == "Conservation Mode"
        rapid = mode == "Rapid Charge"
        writes = []  # (path, value)
        if self.charge_types_path:
            writes.append((self.charge_types_path, self.CHARGE_TYPES.get(mode, "Standard")))
        elif self.has_conservation:
            writes.append((self.conservation_path, "1" if conservation else "0"))
        if self.charge_types_path:
            pass
        elif self.rapid_path:
            writes.append((self.rapid_path, "1" if rapid else "0"))
        elif self.has_acpi_call:
            writes.append(("/proc/acpi/call", self.RAPID_ACPI + ("0x07" if rapid else "0x08")))
        # Turn the other mode off before turning the requested one on (the firmware refuses both at once)
        writes.sort(key=lambda w: w[1] not in ("0", self.RAPID_ACPI + "0x08"))

        try:
            for path, value in writes:
                with open(path, "w") as f:
                    f.write(value)
        except PermissionError:
            script = "; ".join(f"echo {_shq(v)} > {_shq(p)}" for p, v in writes)
            result = subprocess.run(["pkexec", "sh", "-c", script], capture_output=True, text=True)
            if result.returncode != 0:
                log.warning("Changing charge mode was cancelled or failed: %s", result.stderr.strip())
        except OSError as e:
            log.error("Changing charge mode failed: %s", e)
        return self.current_mode() == mode or (rapid and not self.rapid_path and not self.charge_types_path)


def _shq(s):
    """Single-quote a string for sh."""
    return "'" + s.replace("'", "'\\''") + "'"


PLATFORM_PROFILE = "/sys/firmware/acpi/platform_profile"


def read_platform_profile():
    """Current platform_profile (low-power / balanced / performance / custom)."""
    try:
        with open(PLATFORM_PROFILE) as f:
            return f.read().strip()
    except OSError:
        return None


def platform_profile_choices():
    try:
        with open(PLATFORM_PROFILE + "_choices") as f:
            return f.read().split()
    except OSError:
        return []


def set_platform_profile(profile):
    """
    Switch the power profile (same as Fn+Q). Writes directly if allowed (extras/99-legion-control-power.rules),
    otherwise asks for the password once through pkexec. Returns True if the profile now reads back as requested.
    """
    if profile not in platform_profile_choices():
        log.warning("Unknown power profile %r (choices: %s)", profile, platform_profile_choices())
        return False
    try:
        with open(PLATFORM_PROFILE, "w") as f:
            f.write(profile)
    except PermissionError:
        result = subprocess.run(["pkexec", "sh", "-c", f"echo {_shq(profile)} > {PLATFORM_PROFILE}"],
                                capture_output=True, text=True)
        if result.returncode != 0:
            log.warning("Changing the power profile was cancelled or failed: %s", result.stderr.strip())
    except OSError as e:
        log.error("Changing the power profile failed: %s", e)
    return read_platform_profile() == profile
