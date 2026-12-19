"""Everything Legion Control does, independent of which window design is showing.

The window (the Material 3 Expressive design in expressive/) subclasses Controller and provides the host methods
listed below.

Host methods:
    after(ms, fn) -> job, after_cancel(job)      timers on the UI thread
    make_var(value) -> object with get/set/trace_add
    accent                                       the current accent colour, '#rrggbb'
    set_status(text)
    sync_color_fields(hex, from_picker=False)    show the colour being edited
    refresh_controls(), refresh_charge_modes(), refresh_follow_pill(), refresh_history(), refresh_profiles()
    redraw_preview(), show_battery(), refresh_logo(force=True)
    confirm_phone(phone, code), show_window(), stop_tray()
"""
import json
import logging
import os
import queue
import random
import re
import secrets
import socket
import subprocess
import threading
import time

from . import attention
from . import hardware
from . import seasons
from . import loaf
from . import automations as auto
from . import dashboard
from . import devices
from . import battery as batt
from . import effects as fx
from . import launch
from . import settings as cfg
from . import sysinfo
from . import updater
from . import themes as T
from . import wallpaper as wp
from .desktop import AIEngines
from .ha_link import HALink
from . import keyboard_report as kr
from . import keyboard_layout as kb
from . import model
from .hardware import (LedController, PowerController, lighting_controller, platform_profile_choices, read_platform_profile,
                       set_platform_profile)
from .phone_api import PhoneAPI
from .util import hex_to_rgb, rgb_to_hex


def stretch(colors, n):
    """A colour list resized to n zones: each colour keeps its share of the keyboard, left to right."""
    colors = list(colors) or ["39c5bb"]
    return [colors[i * len(colors) // n] for i in range(n)]

log = logging.getLogger(__name__)

INSTANCE_SOCKET = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "legion-control.sock")
CHARGE_MODES = [("Normal Charging", "Normal", "power-plug"), ("Conservation Mode", "Conservation", "leaf"),
                ("Rapid Charge", "Rapid", "flash")]
PROFILE_NAMES = {"low-power": "Quiet", "balanced": "Balanced", "performance": "Performance", "custom": "Custom"}
# Words Home Assistant (or a voice assistant) may send for charging modes and power profiles
CHARGE_MODE_WORDS = {"normal": "Normal Charging", "conservation": "Conservation Mode", "rapid": "Rapid Charge"}
PROFILE_WORDS = {"quiet": "low-power", "low-power": "low-power", "low power": "low-power", "balanced": "balanced",
                 "performance": "performance", "custom": "custom"}


class Controller:
    # ------------------------------------------------------------------ start and stop
    def init_state(self, app_dir):
        """Hardware, settings and the lighting state. Call before building a window."""
        self.app_dir = app_dir

        # Hardware
        self.model = model.describe()
        self.report, self.identifier = None, None
        try:
            self.led = lighting_controller(*model.lighting())
        except Exception as e:  # pyusb backend missing etc.
            log.error("Keyboard lighting init failed: %s", e)
            self.led = None
        self.lighting_kind = self.led.kind if self.led and self.led.available else None
        self.power = PowerController()
        self.battery_path = batt.find_battery()

        # Settings and state
        self.conf = cfg.load(app_dir)
        self.profiles = self.conf["profiles"]
        self.theme_var = self.make_var(self.conf["theme"] if self.conf["theme"] in T.THEMES else T.DEFAULT_THEME)
        self.live_preview = self.make_var(self.conf["live_preview"])
        self.profile_var = self.make_var(self.conf["current_profile"])
        self.effect = "static"
        self.brightness = "Low"
        self.speed = 2
        self.direction = "LTR"
        self.zone_breaks = None                 # zone keyboards only: where each zone starts (see set_zone_breaks)
        self.zone_count, self.key_zones, self.zone_bands = 4, list(kb.KEY_ZONES), list(kb.ZONE_BANDS)
        self.editing_zones = False
        if self.lighting_kind == "lamparray":
            saved = self.conf.get("zone_breaks")
            self._set_layout(self.led.set_breaks(saved if isinstance(saved, list) else self.led.even_breaks(4)))
        self.colors = ["39c5bb"] * self.zone_count
        self.last_on = ["39c5bb"] * self.zone_count
        self.selected = -1
        self.history = list(self.conf["color_history"])
        self.pref_blink_opposite = self.make_var(self.conf["pref_blink_opposite"])
        self.pref_solo = self.make_var(self.conf["pref_solo_mode"])
        self.thresholds = [self.conf["pref_batt_low"], self.conf["pref_batt_green"], self.conf["pref_batt_full"]]
        self.pref_attention = self.make_var(self.conf["attention_flash"])
        self.attention_color = self.conf["attention_color"]
        self.pref_attention_my = self.make_var(self.conf["attention_material_you"])
        self.pref_logo_follow = self.make_var(self.conf.get("logo_follow_system", True))
        self._logo_color = None
        # one setting behind the footer pill and the switch in the lighting card
        self.pref_follow = self.make_var(bool(self.conf.get("colour_follow")))
        self.follow_source = self.conf.get("colour_source", "wallpaper")
        self.pref_wall_fade = self.make_var(self.conf.get("wallpaper_fade", True))
        self.wall_mode = self.conf.get("wallpaper_mode", "palette")
        self._my_seen, self._my_force = None, False
        self._wall_seen, self._wall_force, self._wall_busy = None, False, False
        self._fade_job, self._fade = None, None
        self._flash_color = self.attention_color
        self.attention = attention.AttentionTracker()
        self._flashing = False
        self._flash_step = 0
        self._show_step = 0                     # the Konami light show owns the keyboard while this is > 0
        self._structure_busy = False            # a Structural support check or restore is running
        self.stats = dict(cfg.DEFAULTS["stats"], **(self.conf.get("stats") or {}))
        self.stats["since"] = self.stats["since"] or int(time.time())
        self._open_since = time.time()
        self.charge_mode = self.power.current_mode()
        self.blink_on = True
        self.sw_step = 0
        self.sw_colors = ["000000"] * self.zone_count
        self.battery = batt.read_battery(self.battery_path, self.power.get_conservation())
        # only the RAM speed is cached (reading it asks for the password); everything else is read live each time
        cached = cfg.load_json(cfg.SYSINFO_CACHE)
        self.sysinfo = {k: cached[k] for k in ("RAM Speed", "_ram_asked", "_ram_for") if k in cached}
        if set(cached) != set(self.sysinfo):           # drop details kept by older versions, which showed a stale kernel
            cfg.save_json(cfg.SYSINFO_CACHE, self.sysinfo)
        self._save_job = None
        self._loading = True
        self._ui_calls = queue.Queue()  # work from background threads, run on the UI thread by command_loop

        # Laptop switches, display and microphone (devices.py) and automations (automations.py)
        self.automations = self.conf["automations"]
        self.device_state = {"toggles": {}, "rates": [], "rate": None, "mic_muted": None, "resolutions": [],
                             "resolution": None, "scale": None, "dgpu": None}
        self.device_toggles = devices.available_toggles()
        self._watcher = None
        self._devices_busy = False

        self.ha = HALink(self.conf["home_assistant"])
        self._phone_state = None  # refreshed on the UI thread, read by the API's threads
        self.phone = self.new_phone_api()

    def start(self):
        """Starts the background work, once the window exists."""
        self.start_instance_listener()
        self.after(200, self.battery_loop)
        self.after(600, self.blink_loop)
        self.after(100, self.sw_loop)
        self.after(250, self.command_loop)
        self.after(1000, self.ha_heartbeat)
        self.after(250, self.attention_loop)
        self.after(5000, self.logo_loop)
        self.after(4000, self.wall_follow_loop)
        self.after(3000, self.material_follow_loop)
        self.after(500, self.phone_loop)
        self.after(300, self.devices_loop)
        self.after(1500, self.automation_loop)
        self.update_info, self.update_state, self._update_busy = None, "", False
        self.after(20000, self.update_loop)
        self.after(6000, self.check_structural_support)
        self.after(30000, self.auto_check_structure)
        attention.start_service(self.attention)
        self.pref_attention.trace_add("write", lambda *_: self.sync_attention_watcher())
        self.sync_attention_watcher()

    def shutdown(self):
        """Saves and releases everything. The window is closed by the caller."""
        self.save_now()
        self.ha.close()
        self.phone.close()
        attention.set_kwin_watcher(False)
        if self._flashing:
            self.stop_flash()
        self.stop_tray()
        try:
            os.unlink(INSTANCE_SOCKET)
        except OSError:
            pass

    # ------------------------------------------------------------------ updates (see updater.py)
    def update_loop(self):
        """Asks GitHub for a newer release shortly after start, then twice a day."""
        if self.conf["updates"].get("auto_check", True):
            self.check_for_update()
        self.after(12 * 3600 * 1000, self.update_loop)

    def can_self_update(self):
        return updater.managed(self.app_dir)

    def check_for_update(self, manual=False):
        if self._update_busy:
            return
        self._update_busy = True

        def work():
            release = updater.latest()
            self.call_soon(lambda: self._update_checked(release, manual))

        threading.Thread(target=work, daemon=True).start()

    def _update_checked(self, release, manual):
        self._update_busy = False
        self.update_info = release if updater.is_newer(release) else None
        if manual:
            self.set_status(f"Version {self.update_info['version']} is available" if self.update_info
                            else "Legion Control is up to date" if release
                            else "Couldn't reach GitHub to check for updates")
        if self.update_info and self.conf["updates"].get("notified") != self.update_info["version"]:
            # One desktop notification per new version (and one settings write to remember it)
            self.conf["updates"]["notified"] = self.update_info["version"]
            self.schedule_save()
            try:
                subprocess.Popen(["notify-send", "-a", "Legion Control", "-i", "legion-controller",
                                  "Update available",
                                  f"Legion Control {self.update_info['version']} is ready. Open the app to update."],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError:
                pass
        self.refresh_update()

    def refresh_update(self):
        """Shows the update state in the window (each design overrides this)."""

    def set_update_state(self, text):
        self.update_state = text
        self.refresh_update()

    def install_update(self):
        """Downloads the new release, switches to it and restarts. Settings and stats are untouched."""
        if not self.update_info or self._update_busy or not self.can_self_update():
            return
        self._update_busy = True
        release = self.update_info

        def work():
            try:
                updater.install(release, progress=lambda t: self.call_soon(lambda: self.set_update_state(t)))
            except Exception as e:
                log.exception("Update failed")
                self.call_soon(lambda: (setattr(self, "_update_busy", False),
                                        self.set_update_state(f"Update failed: {e}")))
                return
            self.call_soon(self._restart_into_update)

        threading.Thread(target=work, daemon=True).start()

    def _restart_into_update(self):
        self.set_update_state("Restarting…")
        self.shutdown()
        launch.restart(updater.CURRENT)

    # ------------------------------------------------------------------ zone layout (zone keyboards)
    def custom_zones(self):
        """True when the keyboard's zones can be laid out by the user (LampArray zone keyboards)."""
        return self.lighting_kind == "lamparray"

    def _set_layout(self, breaks):
        self.zone_breaks = breaks
        self.zone_count = len(breaks) + 1
        self.key_zones, self.zone_bands = kb.zone_layout(self.led.zone_edges())

    def zone_gaps(self):
        """The gaps between lamps for the zone editor: (x in layout units, is a zone break, the split's outline
        through the key gaps as polylines)."""
        if not self.custom_zones():
            return []
        left, right = kb.ZONE_BANDS[0][0], kb.ZONE_BANDS[-1][1]
        gaps = []
        for k, f in enumerate(self.led.gap_edges()):
            x = left + f * (right - left)
            gaps.append((x, k + 1 in self.zone_breaks, kb.split_path(x)))
        return gaps

    def set_zone_breaks(self, breaks):
        """New zone layout: colours keep their place on the keyboard (a split zone gives both halves its colour,
        merged zones take the left one's), and the selection is cleared."""
        if not self.custom_zones():
            return
        self.cancel_fade()
        old_breaks, old_colors, old_last = self.zone_breaks, list(self.colors), list(self.last_on)
        self._set_layout(self.led.set_breaks(breaks))
        lamps = len(self.led.lamps)

        def per_lamp(colors, brks):
            bounds = [0] + brks + [lamps]
            return [colors[z] for z in range(len(bounds) - 1) for _ in range(bounds[z + 1] - bounds[z])]

        starts = [0] + self.zone_breaks
        self.colors = [per_lamp(old_colors, old_breaks)[s] for s in starts]
        self.last_on = [per_lamp(old_last, old_breaks)[s] for s in starts]
        self.sw_colors = ["000000"] * self.zone_count
        self.selected = -1
        self.conf["zone_breaks"] = self.zone_breaks
        self.zones_changed()
        self.sync_color_fields(self.colors[0])
        self.changed()

    def toggle_zone_break(self, position):
        """Splits the zones at a gap between lamps (1 = after the first lamp), or merges them there."""
        if self.custom_zones():
            self.set_zone_breaks(sorted(set(self.zone_breaks) ^ {int(position)}))

    def even_zones(self, n):
        """Preset: n zones of equal size."""
        if self.custom_zones():
            self.set_zone_breaks(self.led.even_breaks(n))

    def set_editing_zones(self, on):
        self.editing_zones = bool(on) and self.custom_zones()
        self.zones_changed()

    def zones_changed(self):
        """The zone layout or the editor changed; the designs redraw the keyboard (overridden there)."""
        self.refresh_controls()

    # ------------------------------------------------------------------ zone / colour editing
    def select_zone(self, index):
        self.selected = index
        self.blink_on = True
        self.sync_color_fields(self.colors[index] if index != -1 else self.colors[0])
        self.refresh_controls()
        if self.live_preview.get():
            self.apply_settings()

    def targets(self):
        """Zones that colour edits apply to: the selected one, or all of them when none is selected."""
        return [self.selected] if self.selected != -1 else list(range(self.zone_count))

    def set_color(self, hex_val, remember=False, from_picker=False):
        self.cancel_fade()
        hex_val = hex_val.lstrip("#").lower()
        for i in self.targets():
            self.colors[i] = hex_val
            if hex_val != "000000":
                self.last_on[i] = hex_val
        if self.effect == "off" and hex_val != "000000":
            self.effect = "static"  # picking a colour while the lights are off turns them on
        self.sync_color_fields(hex_val, from_picker)
        if remember:
            self.add_history(hex_val)
        self.changed()

    def toggle_zone(self, i):
        if self.colors[i] != "000000":
            self.last_on[i] = self.colors[i]
            self.colors[i] = "000000"
        else:
            self.colors[i] = self.last_on[i] if self.last_on[i] != "000000" else "39c5bb"
            if self.effect == "off":
                self.effect = "static"
        if self.selected == i:
            self.sync_color_fields(self.colors[i])
        self.changed()

    def gradient(self):
        n = self.zone_count
        c1, c4 = hex_to_rgb(self.colors[0]), hex_to_rgb(self.colors[-1])
        for i in range(1, n - 1):
            t = i / (n - 1)
            self.colors[i] = rgb_to_hex(a + (b - a) * t for a, b in zip(c1, c4))
            self.last_on[i] = self.colors[i]
        if 0 < self.selected < n - 1:
            self.sync_color_fields(self.colors[self.selected])
        self.changed()

    def wallpaper_zones(self, zone_colours, selected_only):
        """What the zones get from four wallpaper colours: patterns that use one colour take the first, and with one
        zone selected (and selected_only) only that zone changes. Returns {zone: 'rrggbb'}."""
        zone_colours = stretch(zone_colours, self.zone_count)
        if fx.colour_use(self.effect) == "single":
            zone_colours = [zone_colours[0]] * self.zone_count
        if selected_only and self.selected != -1:
            return {self.selected: zone_colours[self.selected]}
        return dict(enumerate(zone_colours))

    def colors_from_wallpaper(self, mode):
        """Colours from the desktop wallpaper: mode "single" (its main colour), "palette" (four colours from it) or
        "complement" (its main colour and the opposite one). Patterns that use one colour, and a single selected
        zone, get one colour of the result; a solid pattern therefore always gets the wallpaper's main colour."""
        path = wp.wallpaper_path()
        if not path or not os.path.isfile(path):
            self.set_status("Couldn't read the wallpaper")
            return
        try:
            zone_colours = wp.zone_colours(path, mode)
        except OSError as e:
            log.warning("Wallpaper %s unreadable: %s", path, e)
            self.set_status("Couldn't read the wallpaper")
            return
        if not zone_colours:
            self.set_status("The wallpaper has no colour to use")
            return
        self.wall_mode = mode
        self.set_follow_source("wallpaper")
        self.fade_to(self.wallpaper_zones(zone_colours, True))
        self.set_status("Colours taken from the wallpaper")

    def colors_from_material(self):
        """Set the zones to the desktop's Material You accent colour (vivid for the keys)."""
        color = attention.material_you_color()
        if not color:
            self.set_status("Material You colours aren't available")
            return
        self.cancel_fade()
        self._my_seen = color
        self.set_follow_source("material")
        self.fade_to(self.wallpaper_zones([color] * 4, True))
        self.set_status("Colour taken from Material You")

    def set_follow_source(self, source):
        """What Follow keeps the keyboard on: the last wallpaper choice or Material You."""
        self.follow_source = source
        self.refresh_follow_pill()
        self.schedule_save()

    def toggle_follow(self):
        """The footer pill: flips the same switch as the one in the lighting card."""
        self.pref_follow.set(not self.pref_follow.get())
        self.on_follow()

    def on_follow(self):
        """Follow was switched on or off (from the pill or the switch): both show the new state."""
        if self.pref_follow.get():
            self._wall_force = self._my_force = True      # take the current colours straight away
        self.refresh_follow_pill()
        self.schedule_save()

    def material_follow_loop(self):
        """With the Material You pill on: when the desktop accent changes (it follows the wallpaper a moment after it
        changes), fade the keyboard to it. Reading the colour file is cheap, so this runs on the UI thread."""
        if self.pref_follow.get() and self.follow_source == "material":
            color = attention.material_you_color()
            force, self._my_force = self._my_force, False
            if color and (force or (self._my_seen is not None and color != self._my_seen)):
                self.fade_to(self.wallpaper_zones([color] * 4, False))
                self.set_status("Colour follows Material You")
            if color:
                self._my_seen = color
        self.after(3000, self.material_follow_loop)

    def wall_follow_loop(self):
        """With "Follow the wallpaper" on: when the wallpaper changes, work out its colours on a background thread (asking
        Plasma and reading the image can take a moment) and fade the keyboard to them."""
        if self.pref_follow.get() and self.follow_source == "wallpaper" and not self._wall_busy:
            self._wall_busy = True
            mode, force = self.wall_mode, self._wall_force
            self._wall_force = False

            def work():
                try:
                    path = wp.wallpaper_path()
                    if not path or (path == self._wall_seen and not force):
                        return
                    colours = wp.zone_colours(path, mode) if os.path.isfile(path) else None
                    self.call_soon(lambda: self._wall_changed(path, colours, force))
                except Exception:
                    log.exception("Following the wallpaper failed")
                finally:
                    self._wall_busy = False

            threading.Thread(target=work, daemon=True).start()
        self.after(4000, self.wall_follow_loop)

    def _wall_changed(self, path, colours, force):
        first = self._wall_seen is None
        self._wall_seen = path
        if colours and (force or not first):          # at start-up the saved colours stay until the wallpaper changes
            self.fade_to(self.wallpaper_zones(colours, False))
            self.set_status("Colours follow the wallpaper")

    # ------------------------------------------------------------------ fading between colours
    FADE_STAGGER, FADE_LENGTH = 0.9, 1.4      # seconds between one zone starting and the next, and each zone's own fade

    def cancel_fade(self):
        if self._fade_job is not None:
            self.after_cancel(self._fade_job)
            self._fade_job = None
        self._fade = None

    def fade_to(self, new):
        """Change zones to new colours ({zone: 'rrggbb'}): slowly, one zone after another in a random order each time
        (about four seconds for all four), or at once when fading is off."""
        self.cancel_fade()
        if self.effect == "off":
            self.effect = "static"
        changes = {i: c for i, c in new.items() if c != self.colors[i]}
        if not changes or not self.pref_wall_fade.get():
            for i, c in changes.items():
                self.colors[i] = c
            self.finish_fade(new)
            return
        order = random.sample(list(changes), len(changes))
        # about four seconds for the whole keyboard however many zones it has
        stagger = self.FADE_STAGGER * 4 / max(4, len(order))
        self._fade = {"order": order, "from": {i: self.colors[i] for i in changes}, "to": changes,
                      "t0": time.monotonic(), "all": new, "stagger": stagger}
        self.fade_step()

    def fade_step(self):
        f = self._fade
        if f is None:
            return
        elapsed = time.monotonic() - f["t0"]
        for k, zone in enumerate(f["order"]):
            t = max(0.0, min(1.0, (elapsed - k * f["stagger"]) / self.FADE_LENGTH))
            t = t * t * (3 - 2 * t)                                  # ease in and out
            self.colors[zone] = wp.mix(f["from"][zone], f["to"][zone], t)
        if elapsed >= (len(f["order"]) - 1) * f["stagger"] + self.FADE_LENGTH:
            self._fade = self._fade_job = None
            for zone, c in f["to"].items():
                self.colors[zone] = c
            self.finish_fade(f["all"])
            return
        self.redraw_preview()
        if self.live_preview.get() and not fx.is_software(self.effect):
            self.apply_settings()                                    # software patterns read the colours every frame
        self._fade_job = self.after(80, self.fade_step)

    def finish_fade(self, new):
        for i, c in new.items():
            self.last_on[i] = self.colors[i]
        shown = self.selected if self.selected != -1 else 0
        self.sync_color_fields(self.colors[shown])
        self.add_history(self.colors[next(iter(new))])
        self.changed()

    def remember_current(self):
        self.add_history(self.colors[self.selected if self.selected != -1 else 0])

    def add_history(self, hex_val):
        hex_val = "#" + hex_val.lstrip("#").lower()
        if hex_val == "#000000":
            return
        if hex_val in self.history:
            self.history.remove(hex_val)
        self.history = [hex_val] + self.history[:11]
        self.refresh_history()
        self.schedule_save()

    # ------------------------------------------------------------------ effect controls
    def on_effect_picked(self, effect):
        self.effect = effect
        self.sw_step = 0
        self.changed()

    def on_brightness(self, val):
        if val == "OFF":
            self.effect = "off"
        else:
            self.brightness = "Low" if val == "LOW" else "High"
            if self.effect == "off":
                self.effect = "static"
        self.changed()

    def on_speed(self, val):
        self.speed = int(val)
        self.changed()

    def on_direction(self, val):
        self.direction = val
        self.changed()

    def on_live_toggle(self):
        self.schedule_save()
        if self.live_preview.get():
            self.apply_settings()

    def changed(self):
        """Something about the lighting changed: refresh the UI, push to the keyboard if live, save soon."""
        self.refresh_controls()
        if self.live_preview.get():
            self.apply_settings()
        self.schedule_save()
        self.publish_ha()

    # ------------------------------------------------------------------ talking to the keyboard
    def apply_settings(self, manual=False, blink=False):
        """Send the current lighting to the keyboard. Blink frames dim/invert the selected zone."""
        if not self.led or not self.led.available:
            self.set_status("Keyboard lighting controller not found")
            return
        if self.identifier:                      # the keyboard is showing keys to name for a report
            return
        effect = self.effect
        software = fx.is_software(effect)
        hw_effect = "static" if software else effect
        source = self.sw_colors if software else self.colors
        colors = []
        for i, c in enumerate(source):
            if blink and not self.blink_on and i == self.selected:
                colors.append(rgb_to_hex(255 - v for v in hex_to_rgb(c)) if self.pref_blink_opposite.get()
                              else rgb_to_hex(v * 0.3 for v in hex_to_rgb(c)))
            elif self.pref_solo.get() and self.selected != -1 and i != self.selected and not software:
                colors.append("000000")
            else:
                colors.append(c)
        # All-black static is sent as the firmware's real "off" (brightness 0), not black at low brightness
        if hw_effect == "static" and all(c == "000000" for c in colors) and not software:
            hw_effect = "off"
        data = self.led.build_control_string(hw_effect, colors, self.speed, 2 if self.brightness == "High" else 1,
                                             self.direction if hw_effect == "wave" else None)
        if not isinstance(self.led, hardware.WhiteBacklight) and not self._flashing and not self._show_step:
            if hw_effect == "off":
                hardware.backlight_off()
            elif hardware.wake_backlight(2 if self.brightness == "High" else 1):
                forget = getattr(self.led, "forget_state", None)
                if forget:
                    forget()           # the chip gets the colours again after coming back on
        # An attention flash owns the keyboard; the state set here is sent when the flash ends
        ok = self._flashing or self._show_step or self.led.send_control_string(data)
        if not ok:
            self.set_status("Couldn't write to the keyboard (see terminal)")
        elif manual:
            self.stats["lighting_changes"] += 1
            self.set_status("Applied")
            self.schedule_save()
            self.publish_ha()

    # ------------------------------------------------------------------ loops
    def blink_loop(self):
        """Pulse the selected zone (preview always; keyboard too when live preview is on)."""
        if self.selected != -1:
            self.blink_on = not self.blink_on
            self.redraw_preview()
            if self.live_preview.get() and self.effect in ("static", "breath"):
                self.apply_settings(blink=True)
        self.after(600, self.blink_loop)

    def sw_loop(self):
        if fx.is_software(self.effect):
            battery = self.battery if self.effect == "Battery" else None
            self.sw_colors = fx.frame(self.effect, self.sw_step, self.colors, self.direction, battery,
                                      tuple(self.thresholds))
            self.apply_settings()
            self.redraw_preview()
            self.sw_step += 1
        self.after(fx.frame_delay(self.effect, self.speed, self.sw_step), self.sw_loop)

    def attention_loop(self):
        """Flash over whatever the keyboard is showing while something waits, then put the lighting back."""
        delay = 250
        if self.pref_attention.get() and self.attention.active():
            self._flashing = True
            if self._flash_step == 0:  # read once per flash, so a new wallpaper's colour is picked up
                self._flash_color = self.flash_color()
            lit, delay = fx.ATTENTION_PATTERN[self._flash_step % len(fx.ATTENTION_PATTERN)]
            self._flash_step += 1
            if self.led and self.led.available and not self.identifier:
                color = self._flash_color if lit else "000000"
                hardware.wake_backlight(2, now=True)
                self.led.send_control_string(self.led.build_control_string("static", [color] * self.zone_count, 1, 2))
        elif self._flashing:
            self.stop_flash()
        self.after(delay, self.attention_loop)

    def flash_color(self):
        """The colour a flash uses: Material You when selected and readable, otherwise the custom colour."""
        return (self.pref_attention_my.get() and attention.material_you_color()) or self.attention_color

    def stop_flash(self):
        self._flashing = False
        self._flash_step = 0
        self.apply_settings()

    def sync_attention_watcher(self):
        threading.Thread(target=attention.set_kwin_watcher, args=(self.pref_attention.get(),), daemon=True).start()

    def battery_loop(self):
        self.battery = batt.read_battery(self.battery_path, self.power.get_conservation())
        mode = self.power.current_mode()
        if mode != self.charge_mode:  # changed elsewhere (Fn keys, another tool)
            self.charge_mode = mode
            self.refresh_charge_modes()
        self.show_battery()
        self.after(2000, self.battery_loop)

    def call_soon(self, fn):
        """Run fn on the UI thread (safe to call from any thread)."""
        self._ui_calls.put(fn)

    def command_loop(self):
        """Run work queued by background threads and commands from the Home Assistant link (on the UI thread)."""
        while True:
            try:
                self._ui_calls.get_nowait()()
            except queue.Empty:
                break
            except Exception:
                log.exception("Background task callback failed")
        while True:
            try:
                cmd = self.ha.commands.get_nowait()
            except queue.Empty:
                break
            try:
                self.handle_command(cmd)
            except Exception:
                log.exception("Home Assistant command failed: %s", cmd)
        self.after(250, self.command_loop)

    def new_phone_api(self):
        engines = self.conf["phone"].get("ai_engines") or []
        ai = AIEngines(engines) if engines else None
        routes = {"/laptop": self.phone_laptop, "/automations": self.phone_automation}
        if ai:
            routes["/ai"] = ai.route
        return PhoneAPI(self.conf["phone"], lambda: self._phone_state,
                        lambda cmd: self.call_soon(lambda: self.handle_command(cmd)), cfg.CONFIG_DIR,
                        routes,
                        lambda phone, code: self.call_soon(lambda: self.confirm_phone(phone, code)),
                        (lambda: {"ai": ai.state()}) if ai else None, lambda: self.call_soon(self.save_now))

    def phone_loop(self):
        """Keep a snapshot ready for the phone API, which can't read Tk variables from its own threads."""
        if self.phone.enabled:
            self._phone_state = {**self.snapshot(), **self.phone_extras(), "power_profiles": platform_profile_choices()}
        self.after(1000, self.phone_loop)

    def phone_extras(self):
        """What Longarm shows beyond the Home Assistant snapshot: the laptop, its sensors and the automations."""
        from . import sensors
        if not hasattr(self, "_phone_sensors"):
            self._phone_sensors = sensors.Sensors()
        d = self.device_state
        kind = self.lighting_kind
        extras = {
            "laptop": {
                "model": self.model["title"], "code": self.model["code"],
                "toggles": [{"key": t["key"], "label": t["label"], "hint": t["hint"], "on": d["toggles"].get(t["key"])}
                            for t in self.device_toggles if d["toggles"].get(t["key"]) is not None],
                "refresh_rates": [r for r in d["rates"]], "refresh_rate": d["rate"],
                "mic_muted": d["mic_muted"], "dgpu": d["dgpu"],
            },
            "sensors": self._phone_sensors.sample(),
            "charge_modes": [mode for mode, _, _ in CHARGE_MODES
                             if mode == "Normal Charging" or (mode == "Conservation Mode" and self.power.has_conservation)
                             or (mode == "Rapid Charge" and self.power.has_rapid)],
            "automations": [{"id": r.get("id"), "name": r.get("name", ""), "enabled": r.get("enabled", True),
                             "summary": auto.describe_rule(r)} for r in self.automations],
        }
        extras["keyboard_kind"] = kind or ""           # rgb4, spectrum, lamparray, white; empty: no lighting
        if kind is None:
            extras["keyboard"] = None                    # no lighting: the phone hides the keyboard card
        return extras

    def phone_laptop(self, body):
        """POST /laptop: {toggle, on} | {refresh_rate} | {mic_muted} | {screens_off: true}."""
        keys = {t["key"] for t in self.device_toggles}
        if body.get("toggle") in keys and isinstance(body.get("on"), bool):
            self.call_soon(lambda: self.set_device_toggle(body["toggle"], body["on"]))
        elif isinstance(body.get("refresh_rate"), int) and body["refresh_rate"] in self.device_state["rates"]:
            self.call_soon(lambda: self.set_refresh_rate(body["refresh_rate"]))
        elif isinstance(body.get("mic_muted"), bool):
            self.call_soon(lambda: self.set_mic_muted(body["mic_muted"]))
        elif body.get("screens_off") is True:
            self.call_soon(self.turn_screens_off)
        else:
            return 400, {"error": "expected toggle and on, refresh_rate, mic_muted or screens_off"}
        return 202, {"queued": True}

    def phone_automation(self, body):
        """POST /automations: {run: id} | {id, enabled}."""
        rule = self.find_automation(body.get("run") or body.get("id"))
        if not rule:
            return 404, {"error": "no such automation"}
        if body.get("run"):
            self.call_soon(lambda: self.run_automation_now(rule["id"]))
        elif isinstance(body.get("enabled"), bool):
            self.call_soon(lambda: self.update_automation({**rule, "enabled": body["enabled"]}))
        else:
            return 400, {"error": "expected run, or id and enabled"}
        return 202, {"queued": True}

    def ha_heartbeat(self):
        self.publish_ha(force=True)
        self.after(30000, self.ha_heartbeat)

    # ------------------------------------------------------------------ Home Assistant
    def snapshot(self):
        b = self.battery
        return {
            "battery": {"capacity": b["capacity"], "status_text": b["status_text"], "wattage": round(b["wattage"]),
                        "health": round(b["health"], 1) if b["health"] is not None else None,
                        "time_str": b["time_str"]},
            "charge_mode": self.charge_mode,
            "power_profile": read_platform_profile(),
            "theme": self.theme_var.get(),
            "keyboard": {"effect": self.effect, "effect_label": fx.EFFECT_LABELS.get(self.effect, self.effect),
                         "colors": list(self.colors), "brightness": "Off" if self.effect == "off" else self.brightness,
                         "speed": self.speed, "profile": self.profile_var.get(), "profiles": list(self.profiles),
                         "effects": [e for e in fx.ALL_EFFECTS if e not in fx.SEASONAL_EFFECTS
                                     or e == (seasons.current() or {}).get("effect")]},
        }

    def publish_ha(self, force=False):
        if self.ha.enabled:
            self.ha.publish(self.snapshot(), force=force)

    def handle_command(self, cmd):
        """
        Apply a command from Home Assistant. Keyboard: effect, color, colors, brightness, speed, profile.
        Power: charge_mode (normal / conservation / rapid) and power_profile (quiet / balanced / performance).
        """
        log.info("HA command: %s", cmd)
        word = str(cmd.get("charge_mode", "")).strip().lower()
        mode = next((m for k, m in CHARGE_MODE_WORDS.items() if word.startswith(k) or word == m.lower()), None)
        if mode:
            self.set_charge_mode(mode)
        profile = PROFILE_WORDS.get(str(cmd.get("power_profile", "")).strip().lower())
        if profile:
            self.set_power_profile(profile)
        if not any(k in cmd for k in ("effect", "color", "colors", "brightness", "speed", "profile")):
            return  # power-only command: leave the keyboard alone
        if cmd.get("profile") in self.profiles:
            self.load_profile(cmd["profile"], apply=False)
        eff = str(cmd.get("effect", "")).strip()
        if eff:
            match = next((k for k, v in fx.EFFECT_LABELS.items() if eff.lower() in (k.lower(), v.lower())), None)
            if match:
                self.effect, self.sw_step = match, 0
        hex_re = r"#?[0-9a-fA-F]{6}"
        if isinstance(cmd.get("color"), str) and re.fullmatch(hex_re, cmd["color"]):
            self.colors = [cmd["color"].lstrip("#").lower()] * self.zone_count
            if self.effect == "off":
                self.effect = "static"
        if isinstance(cmd.get("colors"), list) and 1 <= len(cmd["colors"]) <= 64 and all(
                isinstance(c, str) and re.fullmatch(hex_re, c) for c in cmd["colors"]):
            self.colors = stretch([c.lstrip("#").lower() for c in cmd["colors"]], self.zone_count)
        bright = str(cmd.get("brightness", "")).lower()
        if bright == "off":
            self.effect = "off"
        elif bright in ("low", "high"):
            self.brightness = bright.capitalize()
            if self.effect == "off":
                self.effect = "static"
        if str(cmd.get("speed", "")) in ("1", "2", "3", "4"):
            self.speed = int(cmd["speed"])
        self.last_on = [c if c != "000000" else lo for c, lo in zip(self.colors, self.last_on)]
        self.sync_color_fields(self.colors[self.selected if self.selected != -1 else 0])
        self.refresh_controls()
        self.apply_settings()  # always apply: HA expects the keyboard to change
        self.schedule_save()
        self.publish_ha(force=True)

    # ------------------------------------------------------------------ power
    def set_charge_mode(self, mode):
        if mode == self.charge_mode:
            return
        self.set_status("Waiting for permission...")

        def work():
            ok = self.power.set_mode(mode)
            self.call_soon(lambda: self._charge_mode_done(ok, mode))

        threading.Thread(target=work, daemon=True).start()

    def set_power_profile(self, profile):
        """Fn+Q power profile; runs off the UI thread in case it needs a password prompt."""
        def work():
            ok = set_platform_profile(profile)
            self.call_soon(lambda: (self.set_status(f"Power profile: {PROFILE_NAMES.get(profile, profile)}"
                                                    if ok else "Power profile not changed"),
                                    self.publish_ha(force=True)))

        threading.Thread(target=work, daemon=True).start()

    # ------------------------------------------------------------------ laptop switches, display, microphone
    def devices_loop(self):
        """Re-read the switches every few seconds: Fn+Esc, the mic key and other tools change them too."""
        self.read_devices()
        self.after(4000, self.devices_loop)

    def read_devices(self, rates=False):
        if self._devices_busy:
            return
        self._devices_busy = True
        want_rates = rates or not self.device_state["rates"]

        def work():
            state = {"toggles": {t["key"]: devices.read_toggle(t["key"]) for t in self.device_toggles},
                     "mic_muted": devices.mic_muted(), "dgpu": devices.dgpu_state()}
            if want_rates:
                info = devices.display_info()
                state.update(rates=info.get("rates", []), rate=info.get("rate"),
                             resolutions=info.get("resolutions", []), resolution=info.get("resolution"),
                             scale=info.get("scale"))
            self.call_soon(lambda: self._devices_read(state))

        threading.Thread(target=work, daemon=True).start()

    def _devices_read(self, state):
        self._devices_busy = False
        if {k: v for k, v in self.device_state.items() if k in state} != state:
            self.device_state.update(state)
            self.refresh_devices()

    def _device_work(self, fn, done_text, rates=False):
        """Runs a device change off the UI thread (it may ask for a password), then re-reads the state."""
        def work():
            ok = fn()
            self.call_soon(lambda: (self.set_status(done_text if ok else "Not changed"),
                                    self.read_devices(rates=rates)))

        threading.Thread(target=work, daemon=True).start()

    def set_device_toggle(self, key, on):
        label = next((t["label"] for t in self.device_toggles if t["key"] == key), key)
        self.device_state["toggles"][key] = on   # show it at once; the re-read corrects it if it didn't take
        self.refresh_devices()
        self._device_work(lambda: devices.set_toggle(key, on), f"{label} {'on' if on else 'off'}")

    def set_refresh_rate(self, hz):
        self._device_work(lambda: devices.set_refresh_rate(int(hz)), f"Built-in screen at {int(hz)} Hz", rates=True)

    def set_resolution(self, text):
        self._device_work(lambda: devices.set_resolution(text), f"Built-in screen at {text}", rates=True)

    def set_scale(self, scale):
        self._device_work(lambda: devices.set_scale(scale), f"Scale {round(float(scale) * 100)} %", rates=True)

    # ------------------------------------------------------------------ Home page layout (Expressive design)
    def home_layout(self):
        return dashboard.layout(self.conf)

    def _save_home(self, lay):
        self.conf["dashboard"] = lay
        self.save_now()
        self.refresh_home()

    def home_move(self, group, key, delta):
        lay = self.home_layout()
        for g in lay["groups"]:
            if g["name"] == group and key in g["items"]:
                i = g["items"].index(key)
                j = max(0, min(len(g["items"]) - 1, i + delta))
                g["items"].insert(j, g["items"].pop(i))
        self._save_home(lay)

    def home_remove(self, group, key):
        lay = self.home_layout()
        for g in lay["groups"]:
            if g["name"] == group and key in g["items"]:
                g["items"].remove(key)
        self._save_home(lay)

    def home_add(self, group, key):
        lay = self.home_layout()
        for g in lay["groups"]:
            if key in g["items"]:
                g["items"].remove(key)
        for g in lay["groups"]:
            if g["name"] == group:
                g["items"].append(key)
        self._save_home(lay)

    def home_set_sensors(self, on):
        lay = self.home_layout()
        lay["sensors"] = bool(on)
        self._save_home(lay)

    def home_reset(self):
        self._save_home(json.loads(json.dumps(dashboard.DEFAULT)))

    def set_mic_muted(self, muted):
        self._device_work(lambda: devices.set_mic_muted(muted), "Microphone muted" if muted else "Microphone on")

    def turn_screens_off(self):
        devices.screens_off()

    # ------------------------------------------------------------------ automations
    def automation_loop(self):
        if self._watcher is None:
            self._watcher = auto.Watcher(os.path.join(cfg.CONFIG_DIR, "automation-state.json"))
        try:
            for kind, detail in self._watcher.poll():
                if kind == "resume":
                    self.after_resume()
                ran = []
                for rule in list(self.automations):
                    if auto.matches(rule, kind, detail):
                        self.run_automation(rule)
                        ran.append(rule.get("id"))
                if kind in ("ac_on", "ac_off"):
                    self._watcher.applied(detail, ran)
                if ran or kind != "time":                  # the time event comes every minute; only log matches
                    names = [(self.find_automation(i) or {}).get("name") or i for i in ran]
                    self.automation_log(kind, detail, f"ran {', '.join(names)}" if ran else "no rule for it")
        except Exception:
            log.exception("Automation check failed")
        self.after(2000, self.automation_loop)

    def after_resume(self):
        """Keyboard controllers can lose their state while asleep: send the lighting again."""
        forget = getattr(self.led, "forget_state", None)
        if forget:
            forget()
        if self.led and self.led.available:
            self.apply_settings()

    AUTOMATION_LOG = os.path.join(cfg.CACHE_DIR, "automations.log")

    def automation_log(self, kind, detail, result):
        """One line per event the automations saw: time | trigger | detail | result. Kept to about 200 KB."""
        line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} | {kind} | {detail if detail is not None else '-'} | {result}\n"
        try:
            os.makedirs(os.path.dirname(self.AUTOMATION_LOG), exist_ok=True)
            if os.path.exists(self.AUTOMATION_LOG) and os.path.getsize(self.AUTOMATION_LOG) > 200_000:
                os.replace(self.AUTOMATION_LOG, self.AUTOMATION_LOG + ".1")
            with open(self.AUTOMATION_LOG, "a") as f:
                f.write(line)
        except OSError:
            pass

    def run_automation(self, rule):
        """Runs a rule's steps: lighting and profiles here, the slower device changes one after another in a thread."""
        slow = []
        for step in rule.get("steps") or []:
            kind, value = step.get("type"), step.get("value")
            if kind == "lighting":
                if value == "off":
                    self.effect = "off"
                    self.refresh_controls()
                    self.apply_settings()
                    self.schedule_save()
                    self.publish_ha()
                elif value in self.profiles:
                    self.load_profile(value)
            elif kind == "power_profile" and value in platform_profile_choices():
                self.set_power_profile(value)
            elif kind == "charge_mode" and value in ("Normal Charging", "Conservation Mode", "Rapid Charge"):
                self.set_charge_mode(value)
            elif kind == "refresh_rate":
                slow.append(lambda v=value: devices.set_refresh_rate(int(v)))
            elif kind == "toggle":
                slow.append(lambda k=step.get("key"), v=bool(value): devices.set_toggle(k, v))
            elif kind == "mic":
                slow.append(lambda v=bool(value): devices.set_mic_muted(v))
        self.stats["automations_run"] += 1
        self.set_status(f"Automation: {auto.describe_trigger(rule.get('trigger') or {})}")
        if slow:
            def work():
                for fn in slow:
                    try:
                        fn()
                    except Exception as e:
                        log.exception("Automation step failed")
                        self.call_soon(lambda e=e: self.automation_log("step", rule.get("name") or rule.get("id"),
                                                                       f"failed: {e}"))
                self.call_soon(lambda: self.read_devices(rates=True))

            threading.Thread(target=work, daemon=True).start()

    def find_automation(self, rule_id):
        return next((r for r in self.automations if r.get("id") == rule_id), None)

    def add_automation(self, trigger="ac_on"):
        rule = auto.new_rule(trigger)
        self.automations.append(rule)
        self.automations_changed()
        return rule

    def update_automation(self, rule):
        """Replaces the stored rule with the same id (the editors send the whole rule back)."""
        for i, r in enumerate(self.automations):
            if r.get("id") == rule.get("id"):
                self.automations[i] = rule
                break
        self.automations_changed()

    def delete_automation(self, rule_id):
        self.automations[:] = [r for r in self.automations if r.get("id") != rule_id]
        self.automations_changed()

    def run_automation_now(self, rule_id):
        rule = self.find_automation(rule_id)
        if rule:
            self.run_automation({**rule, "trigger": {"type": "manual"}})
            self.set_status("Ran the automation")

    def automations_changed(self):
        self.save_now()
        self.refresh_automations()

    def set_charge_limit(self, percent):
        """The firmware's own charge limit, on laptops whose battery offers one."""
        self._device_work(lambda: self.power.set_limit(percent), f"Charge limit {int(percent)} %")
        self.after(1500, self.refresh_charge_modes)

    def _charge_mode_done(self, ok, mode):
        self.charge_mode = self.power.current_mode()
        self.refresh_charge_modes()
        self.set_status(f"{mode} on" if ok else "Charging mode not changed")
        self.publish_ha(force=True)

    # ------------------------------------------------------------------ profiles & settings
    def current_profile_dict(self):
        return {"effect": self.effect, "brightness": self.brightness, "speed": self.speed,
                "wave_direction": self.direction, "colors": list(self.colors)}

    def load_profile(self, name, apply=True):
        if name not in self.profiles:
            name = "Default" if "Default" in self.profiles else next(iter(self.profiles))
        p = {**cfg.DEFAULT_PROFILE, **self.profiles[name]}
        self.effect, self.brightness = p["effect"], p["brightness"]
        self.speed, self.direction = int(p["speed"]), p["wave_direction"]
        saved = [c.lstrip("#").lower() for c in p["colors"]] or ["39c5bb"]
        self.colors = stretch(saved, self.zone_count)
        self.last_on = [c if c != "000000" else "39c5bb" for c in self.colors]
        self.profile_var.set(name)
        self.sw_step = 0
        self.sync_color_fields(self.colors[self.selected if self.selected != -1 else 0])
        self.refresh_controls()
        if apply:
            self.apply_settings()
            self.schedule_save()
            self.publish_ha()

    def save_profile(self):
        self.profiles[self.profile_var.get()] = self.current_profile_dict()
        self.save_now()
        self.set_status(f"Saved profile \"{self.profile_var.get()}\"")

    def delete_profile(self):
        name = self.profile_var.get()
        if name == "Default" or name not in self.profiles:
            self.set_status("The Default profile can't be deleted")
            return
        del self.profiles[name]
        self.refresh_profiles()
        self.load_profile("Default")
        self.save_now()

    def schedule_save(self):
        if self._loading:
            return
        if self._save_job:
            self.after_cancel(self._save_job)
        self._save_job = self.after(1000, self.save_now)

    def save_now(self):
        self._save_job = None
        self.profiles[self.profile_var.get()] = self.current_profile_dict()
        self.conf.update({
            "theme": self.theme_var.get(), "live_preview": self.live_preview.get(),
            "current_profile": self.profile_var.get(), "color_history": self.history,
            "pref_blink_opposite": self.pref_blink_opposite.get(), "pref_solo_mode": self.pref_solo.get(),
            "pref_batt_low": self.thresholds[0], "pref_batt_green": self.thresholds[1],
            "pref_batt_full": self.thresholds[2], "attention_flash": self.pref_attention.get(),
            "attention_color": self.attention_color, "attention_material_you": self.pref_attention_my.get(),
            "logo_follow_system": self.pref_logo_follow.get(),
            "wallpaper_fade": self.pref_wall_fade.get(),
            "wallpaper_mode": self.wall_mode, "colour_follow": self.pref_follow.get(),
            "colour_source": self.follow_source,
            "profiles": self.profiles, "stats": self.stats_snapshot()})
        try:
            cfg.save(self.conf)
        except OSError as e:
            self.set_status(f"Couldn't save settings: {e}")

    # ------------------------------------------------------------------ easter egg (Konami code)
    KONAMI = ["Up", "Up", "Down", "Down", "Left", "Right", "Left", "Right", "B", "A"]
    # The same hint is in the README and on the website; the full code stays out of anything a user reads
    KONAMI_HINT = "Some old codes still work here. Up, up…"
    LOGO_CLICKS_FOR_HINT = 5

    def logo_clicked(self):
        """Counts quick clicks on the header logo; every fifth in a row shows the Konami hint in the status line."""
        now = time.monotonic()
        if now - getattr(self, "_logo_last", 0) > 1.5:
            self._logo_clicks = 0
        self._logo_last = now
        self._logo_clicks = getattr(self, "_logo_clicks", 0) + 1
        if self._logo_clicks % self.LOGO_CLICKS_FOR_HINT == 0:
            self.set_status(self.KONAMI_HINT)

    def stats_snapshot(self):
        """The stats with the time open so far added (nothing is written until the settings are saved anyway)."""
        elapsed = int(time.time() - self._open_since)
        self.stats["seconds_open"] += elapsed
        self._open_since += elapsed
        return dict(self.stats)

    def konami_key(self, key):
        """Feed key names ('Up', 'B', ...); True when the code has just been completed."""
        self._konami = (getattr(self, "_konami", []) + [key])[-len(self.KONAMI):]
        if self._konami == self.KONAMI:
            self._konami = []
            return True
        return False

    def stats_lines(self):
        """[(label, value)] for the hidden stats page."""
        s = self.stats_snapshot()
        hours = s["seconds_open"] / 3600
        days = max(1, int((time.time() - s["since"]) // 86400))
        return [("Hours open", f"{hours:.1f}"),
                ("Days since first start", str(days)),
                ("Automations run", str(s["automations_run"])),
                ("Lighting changes", str(s["lighting_changes"])),
                ("Light shows (you found this)", str(s["light_shows"]))]

    def check_structural_support(self):
        """Once per start: if images/Senko_Loaf.png is gone, say so and pulse the keyboard amber once (see loaf.py)."""
        if loaf.present():
            return
        log.warning("Structural integrity compromised: %s is missing", loaf.PATH)
        self.set_status("Structural integrity compromised: Senko_Loaf.png is missing. " + loaf.restore_hint())
        try:
            subprocess.Popen(["notify-send", "-a", "Legion Control", "-i", "legion-controller",
                              "Structural integrity compromised",
                              "images/Senko_Loaf.png is missing. Everything still works, somehow. "
                              + loaf.restore_hint()],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            pass
        if self.led and getattr(self.led, "available", False) and not (self._flashing or self._show_step
                                                                        or self.identifier):
            try:
                hardware.wake_backlight(2, now=True)
                self.led.send_control_string(self.led.build_control_string("static", [loaf.AMBER] * self.zone_count, 1, 2))
                self._show_step = 1                       # keeps apply_settings off the keyboard during the pulse
                self.after(900, self._end_structural_pulse)
            except Exception:
                log.exception("Structural pulse failed")

    def structure_state(self):
        """What the Structural support card shows."""
        r = loaf.last_result
        return {"present": loaf.present(), "busy": self._structure_busy, "fork": loaf.is_fork(), "repo": loaf.repo(),
                "checkout": loaf.is_checkout(), "ok": bool(r and r["ok"]), "checked": bool(r and not r["error"]),
                "summary": loaf.summary(r) if r else
                ("Not checked yet. Check compares every file of the app with its release on GitHub."),
                "details": loaf.details(r) if r else [],
                "hint": "" if loaf.present() else loaf.restore_hint()}

    def refresh_structure(self):
        """Shows structure_state() in the window (each design overrides this)."""

    def check_structure(self, quiet=False):
        """Compares the app's files with its release on a background thread."""
        if self._structure_busy:
            return
        self._structure_busy = True
        self.refresh_structure()

        def work():
            result = loaf.verify()
            self.call_soon(lambda: self._structure_checked(result, quiet))
        threading.Thread(target=work, daemon=True).start()

    def _structure_checked(self, result, quiet):
        self._structure_busy = False
        if not result["error"]:
            self.conf.setdefault("structure", {})["checked"] = result["version"]
            self.schedule_save()
        if not quiet or not (result["ok"] or result["error"]):
            self.set_status(loaf.summary(result))
        self.refresh_structure()

    def auto_check_structure(self):
        """Once per installed version, with update checks on: a quiet check that only speaks up about cracks.
        Git checkouts are skipped: a development copy differs from the release by design."""
        from . import __version__
        if (self.conf["updates"].get("auto_check", True) and not loaf.is_checkout()
                and self.conf.get("structure", {}).get("checked") != __version__):
            self.check_structure(quiet=True)

    def put_loaf_back(self):
        """Downloads the release's Senko_Loaf.png, checks it against the release and puts it back."""
        if self._structure_busy:
            return
        self._structure_busy = True
        self.refresh_structure()

        def work():
            try:
                loaf.restore()
                error = None
            except Exception as e:
                error = str(e)
            self.call_soon(lambda: self._loaf_restored(error))
        threading.Thread(target=work, daemon=True).start()

    def _loaf_restored(self, error):
        self._structure_busy = False
        self.set_status(f"Couldn't put Senko_Loaf.png back: {error}" if error
                        else "Senko Loaf is back. Structural integrity restored.")
        self.refresh_structure()
        self.refresh_system_rows()

    def refresh_system_rows(self):
        """Redraws System -> Information if it is showing (each design overrides this)."""

    def _end_structural_pulse(self):
        self._show_step = 0
        self.apply_settings()

    def play_light_show(self):
        """A few seconds of a rainbow running across the keyboard zones, then the lighting is put back."""
        if self._show_step or not self.led or not getattr(self.led, "available", False):
            return
        self.stats["light_shows"] += 1
        self._show_step = 1
        self._light_show_frame()

    def _light_show_frame(self):
        import colorsys
        frames = 60
        if self._show_step > frames or self._flashing:
            self._show_step = 0
            self.apply_settings()
            return
        t = self._show_step / frames
        colors = []
        for zone in range(self.zone_count):
            r, g, b = colorsys.hsv_to_rgb((t * 2.5 + zone * 0.48 / self.zone_count) % 1.0, 1.0, 1.0)
            colors.append(f"{int(r * 255):02x}{int(g * 255):02x}{int(b * 255):02x}")
        try:
            hardware.wake_backlight(2, now=True)
            self.led.send_control_string(self.led.build_control_string("static", colors, self.speed, 2, None))
        except Exception:
            log.exception("Light show frame failed")
            self._show_step = 0
            self.apply_settings()
            return
        self._show_step += 1
        self.after(80, self._light_show_frame)

    def logo_color(self):
        """Accent colour for the logo, 'rrggbb': the desktop's (Material You) when that is on and readable, else the theme's."""
        return (self.pref_logo_follow.get() and attention.material_you_color()) or self.accent.lstrip("#")

    def logo_loop(self):
        """The desktop colour changes with the wallpaper: follow it without a restart."""
        if self.pref_logo_follow.get():
            self.refresh_logo(force=False)
        self.after(5000, self.logo_loop)

    def start_instance_listener(self):
        """A second launch connects to this socket and asks us to show the window."""
        try:
            os.unlink(INSTANCE_SOCKET)
        except OSError:
            pass
        server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        server.bind(INSTANCE_SOCKET)
        server.listen(1)

        def serve():
            while True:
                conn, _ = server.accept()
                with conn:
                    if conn.recv(16) == b"show":
                        self.call_soon(self.show_window)

        threading.Thread(target=serve, daemon=True).start()

    # ------------------------------------------------------------------ profile files
    def create_profile(self, name):
        name = (name or "").strip()
        if name:
            self.profiles[name] = self.current_profile_dict()
            self.profile_var.set(name)
            self.refresh_profiles()
            self.save_now()

    def export_profile_to(self, path):
        name = self.profile_var.get()
        try:
            with open(path, "w") as f:
                json.dump({name: self.current_profile_dict()}, f, indent=2)
        except OSError as e:
            self.set_status(f"Export failed: {e}")
            return
        self.set_status(f"Exported \"{name}\"")

    def import_profiles_from(self, path):
        try:
            with open(path) as f:
                data = json.load(f)
            added = [n for n, p in data.items() if isinstance(p, dict) and "colors" in p]
            for n in added:
                self.profiles[n] = data[n]
        except (OSError, ValueError, AttributeError) as e:
            self.set_status(f"Import failed: {e}")
            return
        self.refresh_profiles()
        self.save_now()
        self.set_status(f"Imported {len(added)} profile(s)")

    # ------------------------------------------------------------------ settings
    def set_threshold(self, index, value):
        """Battery gauge threshold from user input; False when it isn't a percentage."""
        try:
            value = int(value)
        except (TypeError, ValueError):
            return False
        if not 0 <= value <= 100:
            return False
        self.thresholds[index] = value
        self.schedule_save()
        return True

    def set_attention_color(self, value):
        value = value.strip().lstrip("#").lower()
        if not re.fullmatch(r"[0-9a-f]{6}", value):
            return False
        self.attention_color = value
        self.schedule_save()
        return True

    def test_attention(self):
        self.attention.set("test", True, ttl=5)

    # ------------------------------------------------------------------ phone app and Home Assistant settings
    def set_phone_enabled(self, enabled):
        phone = self.conf["phone"]
        if enabled and not phone["token"]:
            phone["token"] = secrets.token_urlsafe(24)
        phone["enabled"] = enabled
        self.save_now()
        self.phone.close()
        self.phone = self.new_phone_api()

    def new_phone_token(self):
        self.conf["phone"]["token"] = secrets.token_urlsafe(24)
        self.set_phone_enabled(self.conf["phone"]["enabled"])

    def phone_status_text(self):
        where = ", ".join(self.phone.addresses) or "no address yet"
        return f"Status: {self.phone.status} · {where}"

    def pairing_code(self):
        return self.phone.pairing_code() if self.phone.addresses else None

    def save_home_assistant(self, values):
        """Stores the Home Assistant fields and reconnects; False when the port isn't a number."""
        new = dict(self.conf["home_assistant"], **values)
        try:
            new["port"] = int(new["port"] or 47125)
        except ValueError:
            return False
        self.conf["home_assistant"] = new
        self.save_now()
        self.ha.close()
        self.ha = HALink(new)  # reconnect right away with the new settings
        self.publish_ha(force=True)
        return True

    # ------------------------------------------------------------------ reports (GitHub issues)
    def report_details(self):
        """Laptop details for a report: no user or host name."""
        info = sysinfo.basic_info()
        m = self.model
        details = {"Model": f"{m['name']} {m['code']}".strip(), "Generation": m.get("generation") or "unknown",
                   "Machine type": m["machine_type"], "BIOS": m["bios"], "Keyboard": m["lighting_label"],
                   "Legion module": "loaded" if m.get("legion_module") else "not installed",
                   "OS": info.get("OS", ""), "Kernel": info.get("Kernel", "")}
        return details

    def open_url(self, url):
        subprocess.Popen(["xdg-open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)

    def report_issue(self, kind):
        """Opens a new GitHub issue: kind 'problem' or 'idea', with the laptop's details filled in."""
        self.open_url(kr.problem_url(self.report_details(), idea=kind == "idea"))

    def report_start(self, identify):
        """The per-key report, after the person agreed. identify: also name the keys one by one."""
        kb = self.led if self.lighting_kind in ("spectrum", "lamparray") else None
        self.report = kr.build(kb)
        if identify and kb and "spectrum" in self.report:
            try:
                self.identifier = kr.Identifier(kb, self.report)
            except OSError as e:
                log.error("Naming keys could not start: %s", e)
                self.identifier = None
        kr.save(self.report)
        return self.report_state()

    def report_state(self):
        ident = self.identifier
        spectrum = (self.report or {}).get("spectrum", {})
        keys = sum(1 for row in spectrum.get("grid", []) for c in row if c) + len(spectrum.get("extra", []))
        if ident and not ident.done:
            return {"step": "naming", "index": ident.i + 1, "total": len(ident.todo), "code": f"{ident.current:#06x}",
                    "named": len(ident.labels), "keys": keys}
        return {"step": "send", "named": len(spectrum.get("labels", {})), "keys": keys,
                "found": bool(spectrum) or "lamparray" in (self.report or {}), "file": kr.REPORT}

    def report_answer(self, text):
        if self.identifier:
            self.identifier.answer(text)
            if self.identifier.done:
                self.report_finish()
        return self.report_state()

    def report_back(self):
        if self.identifier:
            self.identifier.back()
        return self.report_state()

    def report_finish(self):
        """Ends naming: the keyboard's own lighting, then the app's, come back. Returns the report as text."""
        if self.identifier:
            try:
                self.identifier.stop()
            except OSError as e:
                log.error("Putting the keyboard lighting back failed: %s", e)
            self.identifier = None
            self.apply_settings()
        if self.report:
            kr.save(self.report)
        return json.dumps(self.report or {}, indent=1)

    # ------------------------------------------------------------------ system information
    def live_system_info(self):
        """Everything read from the system right now, plus the cached RAM speed while the installed memory is the same."""
        info = sysinfo.basic_info()
        if self.sysinfo.get("_ram_for", info.get("Memory")) != info.get("Memory"):
            for key in ("RAM Speed", "_ram_asked"):      # memory was changed: the speed is asked for again
                self.sysinfo.pop(key, None)
        if self.sysinfo.get("RAM Speed"):
            info["RAM Speed"] = self.sysinfo["RAM Speed"]
        m = self.model
        if m.get("generation"):
            info["Generation"] = f"Gen {m['generation']}" + (f" ({m['code']})" if m.get("code") else "")
        info["Keyboard"] = m["lighting_label"] + (f" ({m['lighting_chip']})" if m.get("lighting_chip") else "")
        info["Legion module"] = "Loaded" if m.get("legion_module") else "Not installed (some switches hidden)"
        info["Structural support"] = loaf.status()
        return info

    def load_system_info(self, render, done):
        """Reads the details on a background thread; render(info) and done() run on the UI thread."""
        def work():
            info = self.live_system_info()
            self.call_soon(lambda first=dict(info): render(first))
            if "RAM Speed" not in info and not self.sysinfo.get("_ram_asked"):
                speed = sysinfo.ram_speed()
                self.sysinfo["_ram_asked"] = True
                if speed:
                    self.sysinfo["RAM Speed"] = speed
                    info["RAM Speed"] = speed
                self.sysinfo["_ram_for"] = info.get("Memory")
                cfg.save_json(cfg.SYSINFO_CACHE, self.sysinfo)   # no stale hardware details are kept in it
                self.call_soon(lambda: render(info))
            self.call_soon(done)

        threading.Thread(target=work, daemon=True).start()

    def reread_system_info(self, render):
        threading.Thread(target=lambda: self.call_soon(lambda info=self.live_system_info(): render(info)),
                         daemon=True).start()


_instance_lock = None


def notify_running_instance():
    """True if another instance is running (it is asked to show its window). A lock file held for the app's lifetime
    decides it, so a busy instance that answers the socket slowly still counts; the socket check also catches
    versions before the lock existed."""
    global _instance_lock
    import fcntl
    lock = open(INSTANCE_SOCKET + ".lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        locked_by_other = False
    except OSError:
        lock.close()
        locked_by_other = True
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(3)
            s.connect(INSTANCE_SOCKET)
            s.sendall(b"show")
        answered = True
    except socket.timeout:
        answered = True                  # an instance owns the socket but is busy
    except OSError:
        answered = False
    if locked_by_other or answered:
        if not locked_by_other:
            lock.close()
        return True
    _instance_lock = lock                # kept open (and locked) until the app exits; exec closes it
    return False
