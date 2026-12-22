"""Hosts the shared Controller in a Qt Quick window: timers, tray icon and everything the QML pages show."""
import base64
import io
import json
import logging
import os
import secrets
import signal
import threading

from PySide6.QtCore import QEvent, QObject, Qt, QTimer, QUrl, Slot
from PySide6.QtGui import QColor, QFontDatabase, QGuiApplication, QIcon, QImage, QPixmap
from PySide6.QtQml import QQmlApplicationEngine, QQmlPropertyMap
from PySide6.QtWidgets import QApplication, QFileDialog, QMenu, QSystemTrayIcon

from .. import seasons
from .. import whats_new
from .. import settings as cfg
from .. import __version__ as APP_VERSION
from .. import automations as auto
from .. import dashboard
from .. import sensors as sensor_mod
from .. import effects as fx
from .. import keyboard_layout as kb
from .. import logo as logo_art
from .. import keyboard_report as kr
from .. import sysinfo
from .. import loaf
from .. import themes as T
from ..assets.mdi_codepoints import CODEPOINTS
from ..controller import CHARGE_MODES, PROFILE_NAMES, Controller
from ..hardware import platform_profile_choices, read_platform_profile
from ..util import battery_icon_name, hex_to_rgb, rgb_to_hex
from . import scheme

log = logging.getLogger(__name__)

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "..", "assets")
QML = os.path.join(HERE, "qml", "Main.qml")
PROFILE_ICONS = {"low-power": "leaf", "balanced": "speedometer", "performance": "flash", "custom": "cog"}


class Var:
    """The part of a Tk variable that the Controller uses."""

    def __init__(self, value):
        self._value, self._traces = value, []

    def get(self):
        return self._value

    def set(self, value):
        self._value = value
        for callback in self._traces:
            callback()

    def trace_add(self, _mode, callback):
        self._traces.append(callback)


class Store(QQmlPropertyMap):
    """Values the QML reads (`app.name`); a binding only updates when its value really changes."""

    def __init__(self):
        super().__init__()
        self._seen = {}

    def put(self, **values):
        for key, value in values.items():
            if key not in self._seen or self._seen[key] != value:
                self._seen[key] = value
                self.insert(key, value)


def pil_to_pixmap(image):
    image = image.convert("RGBA")
    data = image.tobytes()
    qimage = QImage(data, image.width, image.height, 4 * image.width, QImage.Format.Format_RGBA8888)
    return QPixmap.fromImage(qimage.copy())


def data_url(image):
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()


class ExpressiveApp(Controller):
    def __init__(self, app_dir):
        self.qt = QApplication.instance() or QApplication(["legioncontrol"])
        self.qt.setApplicationName("legioncontrol")
        self.qt.setApplicationDisplayName("Legion Control")
        self.qt.setDesktopFileName("legion-controller")  # the window takes the desktop entry's name and icon
        self.qt.setQuitOnLastWindowClosed(False)
        for style in ("regular", "medium", "bold", "extrabold"):
            QFontDatabase.addApplicationFont(os.path.join(ASSETS, f"legion-sans-{style}.ttf"))
        icon_font = QFontDatabase.addApplicationFont(os.path.join(ASSETS, "mdi-subset.ttf"))
        families = QFontDatabase.applicationFontFamilies(icon_font)
        self.icon_family = families[0] if families else "Material Design Icons"

        self._jobs = set()
        self._closed = False
        self.window = self.tray = None
        self.md = Store()
        self.store = Store()
        self._scheme_key = None
        self._accent = "#" + T.theme(T.DEFAULT_THEME)["accent"].lstrip("#")

        had_config = os.path.exists(cfg.CONFIG_PATH)
        self.init_state(app_dir)
        self.whats_new = whats_new.pending(self.conf, had_config)
        self.schedule_save()
        theme = self.conf["expressive_theme"]
        self.ui_theme = theme if theme in scheme.THEME_NAMES else scheme.MATERIAL_YOU
        mode = self.conf["expressive_mode"]
        self.ui_mode = mode if mode in scheme.MODES else "System"
        self.apply_scheme()
        self.publish_static()
        self.load_profile(self.profile_var.get(), apply=False)
        self.publish_all()
        self.apply_settings()
        self._loading = False

    # ------------------------------------------------------------------ window
    def load(self):
        """Builds the window; False when the QML can't be loaded."""
        self.api = Api(self)
        self.store.put(stats=[], easterSerial=0)
        self.refresh_update()
        self.refresh_structure()
        self.engine = QQmlApplicationEngine()
        context = self.engine.rootContext()
        for name, value in (("app", self.store), ("md", self.md), ("api", self.api)):
            context.setContextProperty(name, value)
        self.engine.load(QUrl.fromLocalFile(QML))
        if not self.engine.rootObjects():
            return False
        self.window = self.engine.rootObjects()[0]
        self._konami_filter = KonamiFilter(self)
        self.qt.installEventFilter(self._konami_filter)
        return True

    def refresh_update(self):
        info = getattr(self, "update_info", None)
        from .. import __version__
        self.store.put(update={
            "current": __version__, "available": bool(info), "version": info["version"] if info else "",
            "notes": info["notes"] if info else "", "url": info["url"] if info else "",
            "canInstall": self.can_self_update(), "state": getattr(self, "update_state", ""),
            "busy": bool(getattr(self, "_update_busy", False)),
            "autoCheck": bool(self.conf["updates"].get("auto_check", True))})

    def refresh_structure(self):
        state = self.structure_state()
        state["loaf"] = QUrl.fromLocalFile(loaf.PATH).toString() if state["present"] else ""
        self.store.put(structure=state)

    def refresh_system_rows(self):
        if self.store.value("systemRows"):
            self.reread_system_info(self.api._render_info)

    def easter_egg(self):
        """The Konami code: a keyboard light show and the hidden stats page."""
        self.play_light_show()
        self._easter = getattr(self, "_easter", 0) + 1
        self.store.put(stats=[{"label": a, "value": b} for a, b in self.stats_lines()], easterSerial=self._easter)

    def begin(self, hidden):
        self.setup_tray()
        self.refresh_logo()
        self.start()
        self.after(3000, self.scheme_loop)
        self.after(1000, self.sensors_loop)
        self.qt.styleHints().colorSchemeChanged.connect(lambda *_: self.apply_scheme())
        self.qt.aboutToQuit.connect(self.close_once)  # also covers logging out
        if not hidden:
            self.show_window()

    def close_once(self):
        if not self._closed:
            self._closed = True
            self.shutdown()

    def quit(self):
        self.close_once()
        self.qt.quit()

    def switch_design(self, design):
        self._closed = True
        super().switch_design(design)

    def show_window(self):
        if self.window:
            self.window.show()
            self.window.raise_()
            self.window.requestActivate()

    def hide_to_tray(self):
        self.save_now()
        self.window.hide()

    def setup_tray(self):
        menu = QMenu()
        menu.addAction("Show Legion Control", self.show_window)
        menu.addAction("Exit", self.quit)
        self.tray_menu = menu
        self.tray = QSystemTrayIcon(self.qt)
        self.tray.setToolTip("Legion Control")
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(
            lambda reason: reason == QSystemTrayIcon.ActivationReason.Trigger and self.show_window())
        self.tray.setIcon(QIcon(pil_to_pixmap(logo_art.render(self.logo_color(), 64))))
        self.tray.show()

    def stop_tray(self):
        if self.tray:
            self.tray.hide()

    # ------------------------------------------------------------------ Controller host methods
    def make_var(self, value):
        return Var(value)

    def after(self, ms, fn):
        job = QTimer()
        job.setSingleShot(True)
        job.setTimerType(Qt.TimerType.PreciseTimer)

        def fire():
            self._drop_job(job)
            fn()

        job.fire = fire
        job.timeout.connect(fire)
        self._jobs.add(job)
        job.start(int(ms))
        return job

    def after_cancel(self, job):
        if job in self._jobs:      # one that already ran is gone
            job.stop()
            self._drop_job(job)

    def _drop_job(self, job):
        """Frees a timer. It and its callback refer to each other through Qt, where Python's garbage collector can't
        see it, so without this every timer the loops start would stay in memory for good."""
        self._jobs.discard(job)
        job.timeout.disconnect(job.fire)
        job.fire = None
        job.deleteLater()

    @property
    def accent(self):
        return self._accent

    def set_status(self, text):
        self._status_serial = getattr(self, "_status_serial", 0) + 1
        self.store.put(status=text, statusSerial=self._status_serial)

    def sync_color_fields(self, hex_val, from_picker=False):
        self.store.put(editColor="#" + hex_val.lower())
        if not from_picker:
            self._picker_serial = getattr(self, "_picker_serial", 0) + 1
            self.store.put(pickerSerial=self._picker_serial)

    def refresh_controls(self):
        use = fx.colour_use(self.effect)
        self.store.put(
            effect=self.effect, effectLabel=fx.EFFECT_LABELS.get(self.effect, self.effect),
            brightness="Off" if self.effect == "off" else self.brightness, speed=self.speed,
            direction=self.direction, selected=self.selected,
            zoneColors=["#" + c for c in self.colors],
            keyRects=[[*key, zone] for key, zone in zip(kb.KEYS, self.key_zones)],
            zoneBands=[list(band) for band in self.zone_bands], customZones=self.custom_zones(),
            editingZones=self.editing_zones, zoneGaps=[[x, brk, paths] for x, brk, paths in self.zone_gaps()],
            zonePresets=self.led.zone_choices() if self.custom_zones() else [],
            wallHint={
                "multi": "Palette spreads four wallpaper colours over the zones; complementary uses its main colour "
                         "and the opposite. With one zone selected, that zone gets one of them.",
                "single": "This pattern uses a single colour, so every option here uses the wallpaper's main colour.",
                "none": "This pattern ignores the zone colours; the choice is kept for the next colour pattern.",
            }[use])
        self.refresh_profiles()
        self.refresh_settings()
        self.redraw_preview()

    def redraw_preview(self):
        if fx.is_software(self.effect):
            shown = self.sw_colors
        elif self.effect == "off":
            shown = ["000000"] * self.zone_count
        else:
            shown = self.colors
        self.store.put(shownColors=["#" + c for c in shown], ringBright=bool(self.blink_on))

    def refresh_charge_modes(self):
        limit = self.power.get_limit()
        self.store.put(chargeMode=self.charge_mode, chargeLimit=f"{limit} %" if limit else "")

    def refresh_follow_pill(self):
        self.store.put(follow=bool(self.pref_follow.get()), followSource=self.follow_source)

    def refresh_history(self):
        self.store.put(history=list(self.history))

    def refresh_profiles(self):
        self.store.put(profiles=list(self.profiles), profile=self.profile_var.get())

    def show_battery(self):
        b = self.battery
        health = b["health"]
        sign = "+" if b["status"] == "Charging" else "−" if b["status"] == "Discharging" else ""
        profile = read_platform_profile() or ""
        self.store.put(
            capacity=int(b["capacity"]), charging=b["status"] == "Charging",
            batteryLow=b["status"] == "Discharging" and b["capacity"] <= self.thresholds[0],
            batteryIcon=battery_icon_name(b["capacity"], b["status"] == "Charging"),
            watts=f"{sign}{b['wattage']:.1f} W" if b["wattage"] else "", batteryStatus=b["status_text"],
            charge=f"{b['energy_now']:.1f} / {b['energy_full']:.1f} Wh",
            condition=f"{health:.1f} %" if health is not None else "--",
            conditionDetail=f"{b['energy_full']:.1f} of {b['energy_design']:.1f} Wh" if health is not None else "",
            conditionLevel=0 if health is None or health > 80 else 1 if health > 60 else 2,
            powerProfile=profile, powerProfileName=PROFILE_NAMES.get(profile, profile or "n/a"),
            estimate=b["time_str"].replace("About ", "") or "—", haStatus=self.ha.status,
            phoneStatus=self.phone_status_text())

    def refresh_settings(self):
        self.store.put(
            live=bool(self.live_preview.get()), logoFollow=bool(self.pref_logo_follow.get()),
            wallFade=bool(self.pref_wall_fade.get()), blinkOpposite=bool(self.pref_blink_opposite.get()),
            solo=bool(self.pref_solo.get()), thresholds=list(self.thresholds),
            attentionOn=bool(self.pref_attention.get()), attentionMy=bool(self.pref_attention_my.get()),
            attentionColor=self.attention_color, flashColor="#" + self.flash_color(),
            phoneEnabled=bool(self.conf["phone"]["enabled"]), phoneStatus=self.phone_status_text())

    def refresh_devices(self):
        d = self.device_state
        self.store.put(toggleStates=dict(d["toggles"]), micMuted=d["mic_muted"],
                       refreshRates=[{"value": r, "label": f"{r} Hz"} for r in d["rates"]],
                       refreshRate=d["rate"] if d["rate"] is not None else -1,
                       resolutions=[r.replace("x", " × ") for r in d["resolutions"]],
                       resolution=(d["resolution"] or "").replace("x", " × "),
                       scales=[f"{round(v * 100)} %" for v in dashboard.SCALES],
                       scale=f"{round(d['scale'] * 100)} %" if d["scale"] else "",
                       dgpuState=d["dgpu"] or "")
        self.refresh_home()

    def refresh_home(self):
        lay = self.home_layout()
        used = {k for g in lay["groups"] for k in g["items"]}
        groups = []
        for g in lay["groups"]:
            items = [dashboard.describe(k, self) for k in g["items"]]
            groups.append({"name": g["name"], "items": [i for i in items if i["available"]], "all": items})
        spare = [dashboard.describe(k, self) for k in dashboard.ITEMS if k not in used]
        self.store.put(homeSensors=bool(lay["sensors"]), homeGroups=groups,
                       homeSpare=[i for i in spare if i["available"]])

    def sensors_loop(self):
        """Readings for the Home page, only while it is on screen."""
        if getattr(self, "_home_active", False) and self.window is not None and self.window.isVisible() \
                and self.home_layout()["sensors"] and not getattr(self, "_sensing", False):
            self._sensing = True
            if not hasattr(self, "_sensors"):
                self._sensors = sensor_mod.Sensors()

            def work():
                data = self._sensors.sample()
                self.call_soon(lambda: (setattr(self, "_sensing", False), self.store.put(sensorData=data)))

            threading.Thread(target=work, daemon=True).start()
        self.after(1500, self.sensors_loop)

    def refresh_automations(self):
        rules = json.loads(json.dumps(self.automations))
        for rule in rules:
            rule["when"] = auto.describe_trigger(rule.get("trigger") or {})
            rule["summary"] = auto.describe_rule(rule)
            for step in rule.get("steps") or []:
                step["text"] = auto.describe_step(step)
        self.store.put(automations=rules)

    def refresh_home_assistant(self):
        ha = self.conf["home_assistant"]
        self.store.put(ha={key: ha[key] for key in ("enabled", "url", "token", "listen", "port", "command_token")},
                       haStatus=self.ha.status)

    def publish_static(self):
        """Lists that don't change while the app runs."""
        modes = [{"value": mode, "label": label, "icon": icon} for mode, label, icon in CHARGE_MODES
                 if mode == "Normal Charging" or (mode == "Conservation Mode" and self.power.has_conservation)
                 or (mode == "Rapid Charge" and self.power.has_rapid)]

        def effect_list(names):
            return [{"value": e, "label": fx.SHORT_LABELS.get(e, fx.EFFECT_LABELS[e]), "icon": fx.EFFECT_ICONS[e]}
                    for e in names]

        self.store.put(
            device=self.sysinfo.get("Device") or sysinfo.device_name(),
            icons={name: chr(code) for name, code in CODEPOINTS.items()}, iconFamily=self.icon_family,
            hardwareEffects=effect_list(fx.HARDWARE_EFFECTS), softwareEffects=effect_list(fx.SOFTWARE_EFFECTS),
            seasonalEffects=effect_list(fx.SEASONAL_EFFECTS),
            whatsNew=self.whats_new or [], appVersion=APP_VERSION,
            chargeModes=modes,
            powerProfiles=[{"value": p, "label": PROFILE_NAMES.get(p, p), "icon": PROFILE_ICONS.get(p, "cog")}
                           for p in platform_profile_choices()],
            presets=[{"name": name, "color": "#" + color} for name, color in T.PRESETS],
            themes=scheme.THEME_NAMES, modes=scheme.MODES,
            keyRects=[[*key, zone] for key, zone in zip(kb.KEYS, self.key_zones)],
            keyboardBody=[list(p) for p in kb.BODY],
            zoneBands=[list(band) for band in self.zone_bands], keyboardSize=[kb.LAYOUT_W, kb.LAYOUT_H],
            status="", statusSerial=0, pickerSerial=0, pairingPhone="", pairingCode="", systemRows=[],
            systemLoading=False, logo="",
            deviceToggles=self.device_toggles,
            model=self.model, lightingKind=self.lighting_kind or "",
            autoTriggers=[{"value": key, "label": label, "icon": icon} for key, label, icon in auto.TRIGGERS],
            autoStepTypes=[{"value": key, "label": label} for key, label in auto.STEP_TYPES],
            dayNames=auto.DAY_NAMES, sensorData={},
            chargeModeNames=[m for m, _l, _i in CHARGE_MODES
                             if m == "Normal Charging" or (m == "Conservation Mode" and self.power.has_conservation)
                             or (m == "Rapid Charge" and self.power.has_rapid)])

    def publish_all(self):
        self.refresh_devices()
        self.refresh_automations()
        self.refresh_controls()
        self.refresh_charge_modes()
        self.refresh_follow_pill()
        self.refresh_history()
        self.show_battery()
        self.refresh_home_assistant()
        self.sync_color_fields(self.colors[self.selected if self.selected != -1 else 0])

    def confirm_phone(self, phone, code):
        self.show_window()
        self.store.put(pairingPhone=phone, pairingCode=code)

    def refresh_logo(self, force=True):
        color = self.logo_color().lstrip("#")
        if not force and color == self._logo_color:
            return
        self._logo_color = color
        art = logo_art.render(color, 128)
        self.store.put(logo=data_url(art))
        icon = QIcon(pil_to_pixmap(art))
        self.qt.setWindowIcon(icon)
        if self.tray:
            self.tray.setIcon(icon)

    # ------------------------------------------------------------------ colours of the window
    def apply_scheme(self):
        """Regenerates the Material You colours when the theme, light/dark mode or desktop accent changed."""
        if self.ui_mode == "System":
            dark = QGuiApplication.styleHints().colorScheme() != Qt.ColorScheme.Light
        else:
            dark = self.ui_mode == "Dark"
        seed, faithful = scheme.seed_for(self.ui_theme)
        season = seasons.current() if self.conf.get("seasonal_themes", True) else None
        tertiary = None
        if season:
            seed, faithful, tertiary = season["seed"], True, season["tertiary"]
        key = (seed, dark, faithful, tertiary)
        self.store.put(theme=self.ui_theme, mode=self.ui_mode, dark=dark,
                       seasonal=bool(self.conf.get("seasonal_themes", True)),
                       seasonalDecorations=bool(self.conf.get("seasonal_decorations", True)),
                       season={k: season[k] for k in ("key", "name", "icon", "greeting", "decoration", "effect")}
                       if season else None)
        if key == self._scheme_key:
            return
        self._scheme_key = key
        colors = scheme.build(seed, dark, faithful, tertiary)
        self._accent = colors["primary"]
        self.md.put(**{scheme.qml_name(role): QColor(value) for role, value in colors.items()})
        if self.window:
            self.refresh_logo(force=False)

    def scheme_loop(self):
        """Material You follows the wallpaper without a restart."""
        self.apply_scheme()
        self.after(3000, self.scheme_loop)


class KonamiFilter(QObject):
    """Watches key presses anywhere in the app for up up down down left right left right B A."""

    KEYS = {Qt.Key_Up: "Up", Qt.Key_Down: "Down", Qt.Key_Left: "Left", Qt.Key_Right: "Right",
            Qt.Key_B: "B", Qt.Key_A: "A"}

    def __init__(self, app):
        super().__init__()
        self.app = app

    def eventFilter(self, obj, event):
        # Each press reaches the filter once per receiving object; only the window's own delivery counts
        if event.type() == QEvent.KeyPress and not event.isAutoRepeat() and obj is self.app.window:
            key = self.KEYS.get(event.key(), "?")
            if self.app.konami_key(key):
                self.app.easter_egg()
        return False


class Api(QObject):
    """What the QML can ask for."""

    def __init__(self, app):
        super().__init__()
        self.app = app

    # lighting
    @Slot(str)
    def pickEffect(self, effect):
        self.app.on_effect_picked(effect)

    @Slot(str)
    def setBrightness(self, value):
        self.app.on_brightness(value.upper())

    @Slot(int)
    def setSpeed(self, value):
        self.app.on_speed(str(value))

    @Slot(str)
    def setDirection(self, value):
        self.app.on_direction(value)

    @Slot(int)
    def selectZone(self, zone):
        if zone != self.app.selected:
            self.app.select_zone(zone)

    @Slot(int)
    def toggleZone(self, zone):
        self.app.toggle_zone(zone)

    @Slot(int)
    def toggleZoneBreak(self, position):
        self.app.toggle_zone_break(position)

    @Slot(int)
    def evenZones(self, count):
        self.app.even_zones(count)

    @Slot(bool)
    def setEditingZones(self, on):
        self.app.set_editing_zones(on)

    @Slot(QColor)
    def pickColor(self, color):
        self.app.set_color(color.name(), from_picker=True)

    @Slot(str)
    def useColor(self, color):
        self.app.set_color(color, remember=True)

    @Slot(str)
    def reuseColor(self, color):
        self.app.set_color(color)

    @Slot(str, result=bool)
    def enterHex(self, text):
        value = text.strip().lstrip("#")
        if len(value) != 6 or any(c not in "0123456789abcdefABCDEF" for c in value):
            return False
        self.app.set_color(value, remember=True)
        return True

    @Slot(str, str, str, result=bool)
    def enterRgb(self, r, g, b):
        try:
            rgb = [int(v) for v in (r, g, b)]
        except ValueError:
            return False
        if not all(0 <= v <= 255 for v in rgb):
            return False
        self.app.set_color(rgb_to_hex(rgb), remember=True)
        return True

    @Slot(str, result="QVariantList")
    def rgb(self, color):
        return list(hex_to_rgb(color))

    @Slot()
    def logoClicked(self):
        self.app.logo_clicked()

    @Slot()
    def gradient(self):
        self.app.gradient()

    @Slot()
    def rememberColor(self):
        self.app.remember_current()

    @Slot(str)
    def wallpaperColors(self, mode):
        self.app.colors_from_wallpaper(mode)

    @Slot()
    def materialColor(self):
        self.app.colors_from_material()

    @Slot()
    def toggleFollow(self):
        self.app.toggle_follow()

    @Slot(bool)
    def setLive(self, on):
        self.app.live_preview.set(on)
        self.app.refresh_settings()
        self.app.on_live_toggle()

    @Slot()
    def apply(self):
        self.app.apply_settings(manual=True)

    # power
    @Slot(str)
    def setChargeMode(self, mode):
        self.app.set_charge_mode(mode)

    @Slot(str)
    def setPowerProfile(self, profile):
        self.app.set_power_profile(profile)
        self.app.after(1500, self.app.show_battery)

    # laptop switches, display, microphone
    @Slot(str, bool)
    def setDeviceToggle(self, key, on):
        self.app.set_device_toggle(key, on)

    @Slot(int)
    def setRefreshRate(self, hz):
        self.app.set_refresh_rate(hz)

    @Slot(str)
    def setChargeLimit(self, text):
        self.app.set_charge_limit(int(text.rstrip(" %")))

    @Slot(str)
    def setResolution(self, text):
        self.app.set_resolution(text.replace(" × ", "x"))

    @Slot(str)
    def setScale(self, text):
        self.app.set_scale(float(text.rstrip(" %")) / 100)

    # Home page
    @Slot(bool)
    def homeActive(self, on):
        self.app._home_active = on

    @Slot(str, str, int)
    def homeMove(self, group, key, delta):
        self.app.home_move(group, key, delta)

    @Slot(str, str)
    def homeRemove(self, group, key):
        self.app.home_remove(group, key)

    @Slot(str, str)
    def homeAdd(self, group, key):
        self.app.home_add(group, key)

    @Slot(bool)
    def homeSensors(self, on):
        self.app.home_set_sensors(on)

    @Slot()
    def homeReset(self):
        self.app.home_reset()

    @Slot(bool)
    def setMicMuted(self, muted):
        self.app.set_mic_muted(muted)

    @Slot()
    def screensOff(self):
        self.app.turn_screens_off()

    # automations
    @Slot(str, result=str)
    def addAutomation(self, trigger):
        return self.app.add_automation(trigger)["id"]

    @Slot("QVariant")
    def saveAutomation(self, rule):
        rule = rule.toVariant() if hasattr(rule, "toVariant") else rule
        keep = {k: rule[k] for k in ("id", "name", "enabled", "trigger", "steps") if k in rule}
        keep["steps"] = [{k: v for k, v in step.items() if k != "text"} for step in keep.get("steps") or []]
        self.app.update_automation(json.loads(json.dumps(keep)))

    @Slot(str)
    def deleteAutomation(self, rule_id):
        self.app.delete_automation(rule_id)

    @Slot(str)
    def runAutomation(self, rule_id):
        self.app.run_automation_now(rule_id)

    # profiles
    @Slot(str)
    def loadProfile(self, name):
        self.app.load_profile(name)

    @Slot(str)
    def createProfile(self, name):
        self.app.create_profile(name)

    @Slot()
    def saveProfile(self):
        self.app.save_profile()

    @Slot()
    def deleteProfile(self):
        self.app.delete_profile()

    @Slot()
    def importProfile(self):
        path, _ = QFileDialog.getOpenFileName(None, "Import profile", "", "JSON files (*.json)")
        if path:
            self.app.import_profiles_from(path)

    @Slot()
    def exportProfile(self):
        suggested = f"{self.app.profile_var.get()}.json"
        path, _ = QFileDialog.getSaveFileName(None, "Export profile", suggested, "JSON files (*.json)")
        if path:
            self.app.export_profile_to(path)

    # appearance and settings
    @Slot(bool)
    def setSeasonal(self, on):
        self.app.conf["seasonal_themes"] = bool(on)
        self.app.apply_scheme()
        self.app.refresh_logo()
        self.app.schedule_save()

    @Slot(bool)
    def setSeasonalDecorations(self, on):
        self.app.conf["seasonal_decorations"] = bool(on)
        self.app.apply_scheme()
        self.app.schedule_save()

    @Slot(str)
    def setTheme(self, name):
        self.app.ui_theme = self.app.conf["expressive_theme"] = name
        self.app.apply_scheme()
        self.app.refresh_logo()
        self.app.schedule_save()

    @Slot(str)
    def setMode(self, mode):
        self.app.ui_mode = self.app.conf["expressive_mode"] = mode
        self.app.apply_scheme()
        self.app.schedule_save()


    # structural support
    @Slot()
    def checkStructure(self):
        self.app.check_structure()

    @Slot()
    def putLoafBack(self):
        self.app.put_loaf_back()

    # updates
    @Slot()
    def checkUpdate(self):
        self.app.check_for_update(manual=True)
        self.app.refresh_update()

    @Slot()
    def installUpdate(self):
        self.app.install_update()
        self.app.refresh_update()

    @Slot(bool)
    def setAutoUpdateCheck(self, on):
        self.app.conf["updates"]["auto_check"] = bool(on)
        self.app.schedule_save()
        self.app.refresh_update()

    @Slot(str, bool)
    def setPref(self, name, on):
        var = {"logoFollow": self.app.pref_logo_follow, "wallFade": self.app.pref_wall_fade,
               "blinkOpposite": self.app.pref_blink_opposite, "solo": self.app.pref_solo,
               "attentionOn": self.app.pref_attention, "attentionMy": self.app.pref_attention_my}[name]
        var.set(on)
        self.app.refresh_controls()
        self.app.schedule_save()
        if name == "logoFollow":
            self.app.refresh_logo()

    @Slot(int, str, result=bool)
    def setThreshold(self, index, value):
        ok = self.app.set_threshold(index, value)
        self.app.refresh_settings()
        return ok

    @Slot(str, result=bool)
    def setAttentionColor(self, value):
        ok = self.app.set_attention_color(value)
        self.app.refresh_settings()
        return ok

    @Slot()
    def testAttention(self):
        self.app.test_attention()

    @Slot(bool)
    def setPhoneEnabled(self, on):
        self.app.set_phone_enabled(on)
        self.app.refresh_settings()

    @Slot()
    def newPhoneToken(self):
        self.app.new_phone_token()
        self.app.refresh_settings()
        self.app.set_status("New phone token made")

    @Slot()
    def copyPairingCode(self):
        code = self.app.pairing_code()
        if code:
            QGuiApplication.clipboard().setText(code)
            self.app.set_status("Pairing code copied")
        else:
            self.app.set_status("Turn on the phone app link first")

    @Slot(str, bool)
    def answerPairing(self, code, allow):
        self.app.phone.answer_pairing(code, allow)
        self.app.store.put(pairingPhone="", pairingCode="")

    @Slot(result=str)
    def newCommandToken(self):
        return secrets.token_urlsafe(24)

    @Slot("QVariantMap", result=bool)
    def saveHomeAssistant(self, values):
        values = {key: value.strip() if isinstance(value, str) else value for key, value in values.items()}
        if not self.app.save_home_assistant(values):
            return False
        self.app.refresh_home_assistant()
        self.app.set_status("Home Assistant settings saved")
        return True

    # reports
    @Slot(str)
    def reportIssue(self, kind):
        self.app.report_issue(kind)

    @Slot(bool, result="QVariant")
    def reportStart(self, identify):
        return self.app.report_start(identify)

    @Slot(str, result="QVariant")
    def reportAnswer(self, text):
        return self.app.report_answer(text)

    @Slot(result="QVariant")
    def reportBack(self):
        return self.app.report_back()

    @Slot(result="QVariant")
    def reportFinish(self):
        """Stops naming, copies the report to the clipboard and returns the last state."""
        from PySide6.QtGui import QGuiApplication
        QGuiApplication.clipboard().setText(self.app.report_finish())
        return self.app.report_state()

    @Slot()
    def reportOpenForm(self):
        from PySide6.QtGui import QGuiApplication
        QGuiApplication.clipboard().setText(self.app.report_finish())
        self.app.open_url(kr.ISSUE_URL)

    # system information
    def _render_info(self, info):
        loaf_url = QUrl.fromLocalFile(loaf.PATH).toString() if loaf.present() else ""
        self.app.store.put(systemRows=[{"name": k, "value": v, "image": loaf_url if k == "Structural support" else ""}
                                       for k, v in sysinfo.display_rows(info)])

    @Slot()
    def loadSystemInfo(self):
        self.app.store.put(systemLoading=True)
        self.app.load_system_info(self._render_info, lambda: self.app.store.put(systemLoading=False))

    @Slot()
    def refreshSystemInfo(self):
        self.app.reread_system_info(self._render_info)

    # window
    @Slot()
    def hideToTray(self):
        self.app.hide_to_tray()


def run(app_dir, hidden):
    """Runs the Expressive design until the app quits; False if its window can't be built."""
    app = ExpressiveApp(app_dir)
    if not app.load():
        return False
    app.begin(hidden)
    for number in (signal.SIGINT, signal.SIGTERM):   # save and release the keyboard before leaving
        signal.signal(number, lambda *_: app.quit())
    app.qt.exec()
    return True
