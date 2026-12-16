"""The classic Legion Control window (CustomTkinter)."""
import logging
import re
import secrets
import threading
import webbrowser
import tkinter.font as tkfont
from tkinter import filedialog

import customtkinter as ctk
import pystray

from . import automations as auto
from . import effects as fx
from . import launch
from . import logo as logo_art
from . import keyboard_report as kr
from . import sysinfo
from . import themes as T
from .controller import CHARGE_MODES, PROFILE_NAMES, Controller
from .hardware import read_platform_profile
from .util import battery_icon_name, hex_to_rgb, rgb_to_hex
from .widgets import ColorPicker, KeyboardPreview, Segmented, ToolTip, icon

log = logging.getLogger(__name__)

NEUTRAL_BORDER = ["#979DA2", "#565B5E"]  # CustomTkinter's default entry border


def pick_font(*candidates):
    families = set(tkfont.families())
    return next((c for c in candidates if c in families), "TkDefaultFont")


class LegionApp(Controller, ctk.CTk):
    def __init__(self, app_dir):
        super().__init__(className="legioncontrol")
        self.title("Legion Control")
        ctk.set_appearance_mode("Dark")
        self.minsize(960, 660)
        self.geometry("1140x820")
        self.configure(fg_color="#000000")

        self.F = pick_font("Noto Sans", "Inter", "Cantarell", "DejaVu Sans")
        self.FM = pick_font("Noto Sans Mono", "JetBrains Mono", "DejaVu Sans Mono")

        self.init_state(app_dir)
        self.build_ui()
        self.load_profile(self.profile_var.get(), apply=False)
        self.apply_theme()
        self.apply_settings()
        self._loading = False

        self.protocol("WM_DELETE_WINDOW", self.hide_to_tray)
        self.setup_tray()
        self.start()

    def make_var(self, value):
        return ctk.BooleanVar(value=value) if isinstance(value, bool) else ctk.StringVar(value=value)

    # ------------------------------------------------------------------ helpers
    def font(self, size, weight="normal"):
        return (self.F, size, weight)

    @property
    def accent(self):
        return T.theme(self.theme_var.get())["accent"]

    @property
    def on_accent(self):
        return T.theme(self.theme_var.get())["on_accent"]

    def label(self, parent, text="", size=12, weight="normal", color=T.TEXT_SEC, **kw):
        return ctk.CTkLabel(parent, text=text, font=self.font(size, weight), text_color=color, **kw)

    def card(self, parent, title, icon_name):
        """A section card: accent line, icon + title, and a body frame that is returned."""
        card = ctk.CTkFrame(parent, fg_color=T.CARD, corner_radius=12, border_width=1, border_color=T.CARD_BORDER)
        line = ctk.CTkFrame(card, height=3, fg_color=self.accent, corner_radius=2)
        line.pack(fill="x", padx=14, pady=(0, 0))
        self.accent_lines.append(line)
        head = ctk.CTkFrame(card, fg_color="transparent")
        head.pack(fill="x", padx=18, pady=(10, 4))
        icon_lbl = ctk.CTkLabel(head, text="", image=icon(icon_name, self.accent, 18))
        icon_lbl.pack(side="left", padx=(0, 8))
        self.accent_icons.append((icon_lbl, icon_name, 18))
        self.label(head, title, 12, "bold", T.TEXT_SEC).pack(side="left")
        body = ctk.CTkFrame(card, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=18, pady=(0, 16))
        return card, body

    def icon_button(self, parent, name, tip, command, size=18):
        b = ctk.CTkButton(parent, text="", image=icon(name, "#d6d6d6", size), width=36, height=34,
                          fg_color=T.FIELD, hover_color=T.FIELD_HOVER, corner_radius=8, command=command)
        ToolTip(b, tip, self.font(10))
        return b

    def option_menu(self, parent, **kw):
        return ctk.CTkOptionMenu(parent, font=self.font(12), dropdown_font=self.font(12), fg_color=T.FIELD,
                                 button_color=T.FIELD, button_hover_color=T.FIELD_HOVER, corner_radius=8, **kw)

    # ------------------------------------------------------------------ layout
    # ------------------------------------------------------------------ easter egg (Konami code)
    KONAMI_KEYSYMS = {"Up": "Up", "Down": "Down", "Left": "Left", "Right": "Right", "b": "B", "B": "B",
                      "a": "A", "A": "A"}

    def on_konami_key(self, event):
        if self.konami_key(self.KONAMI_KEYSYMS.get(event.keysym, "?")):
            self.play_light_show()
            self.show_stats()

    def show_stats(self):
        top = self.dialog("You found it", "380x300")
        self.label(top, "A few numbers Legion Control has been keeping.", 12, color=T.TEXT_DIM).pack(
            anchor="w", padx=20, pady=(18, 10))
        for label, value in self.stats_lines():
            row = ctk.CTkFrame(top, fg_color="transparent")
            row.pack(fill="x", padx=20, pady=3)
            self.label(row, label, 13, color=T.TEXT).pack(side="left")
            self.label(row, value, 15, "bold", self.accent).pack(side="right")

    # Widgets whose clicks keep the selected zone: controls, the colour picker and the keyboard drawing itself
    KEEPS_ZONE = (ctk.CTkButton, ctk.CTkEntry, ctk.CTkSlider, ctk.CTkSwitch, ctk.CTkOptionMenu, ctk.CTkComboBox,
                  ctk.CTkSegmentedButton, ctk.CTkCheckBox, ctk.CTkRadioButton, ctk.CTkScrollbar, ctk.CTkTextbox,
                  Segmented, ColorPicker, KeyboardPreview)

    def on_click_anywhere(self, event):
        """A click anywhere else in the main window stops editing a single zone (edits go to all four again)."""
        widget = event.widget
        if self.selected == -1 or isinstance(widget, str):
            return
        try:
            if widget.winfo_toplevel() is not self:
                return
        except Exception:
            return
        while widget is not None:
            if isinstance(widget, self.KEEPS_ZONE):
                return
            widget = getattr(widget, "master", None)
        self.select_zone(-1)

    def build_ui(self):
        self.bind_all("<KeyPress>", self.on_konami_key, add="+")
        self.bind_all("<Button-1>", self.on_click_anywhere, add="+")
        self.accent_lines, self.accent_icons = [], []
        root = ctk.CTkFrame(self, fg_color=T.BG, corner_radius=14, border_width=1, border_color="#222")
        root.pack(fill="both", expand=True, padx=8, pady=8)

        # Header
        header = ctk.CTkFrame(root, fg_color="transparent")
        header.pack(fill="x", padx=26, pady=(18, 10))
        self.logo = ctk.CTkLabel(header, text="")
        self.logo.pack(side="left", padx=(0, 10))
        self.logo.bind("<Button-1>", lambda _e: self.logo_clicked())
        titles = ctk.CTkFrame(header, fg_color="transparent")
        titles.pack(side="left")
        self.label(titles, "LEGION CONTROL", 22, "bold", T.TEXT).pack(anchor="w")
        self.label(titles, self.sysinfo.get("Device") or sysinfo.device_name(), 11, color=T.TEXT_DIM).pack(anchor="w")
        self.icon_button(header, "cog", "Settings", self.show_settings).pack(side="right", padx=(6, 0))
        self.icon_button(header, "information-outline", "System information",
                         self.show_system_info).pack(side="right", padx=(6, 0))
        self.theme_menu = self.option_menu(header, variable=self.theme_var, values=list(T.THEMES), width=150,
                                           height=34, command=lambda _v: self.apply_theme())
        self.theme_menu.pack(side="right", padx=(6, 0))
        self.label(header, "Theme", 11, color=T.TEXT_DIM).pack(side="right", padx=(0, 4))
        self.design_var = ctk.BooleanVar(value=False)
        self.design_switch = ctk.CTkSwitch(header, text="New design", variable=self.design_var, font=self.font(11),
                                           text_color=T.TEXT_SEC, command=self.use_new_design)
        self.design_switch.pack(side="right", padx=(0, 18))
        ToolTip(self.design_switch, "Restart in the Material 3 Expressive design", self.font(10))

        # Footer
        footer = ctk.CTkFrame(root, fg_color="transparent")
        footer.pack(side="bottom", fill="x", padx=26, pady=(6, 18))
        self.live_switch = ctk.CTkSwitch(footer, text="Live preview", variable=self.live_preview, font=self.font(13),
                                         text_color=T.TEXT_SEC, command=self.on_live_toggle)
        self.live_switch.pack(side="left")
        ToolTip(self.live_switch, "Send every change to the keyboard straight away", self.font(10))
        self.status = self.label(footer, "", 12, color=T.TEXT_DIM)
        self.status.pack(side="left", padx=18)
        self.apply_btn = ctk.CTkButton(footer, text="APPLY", image=icon("check", "#000000", 18), compound="left",
                                       height=42, width=170, font=self.font(14, "bold"), corner_radius=10,
                                       command=lambda: self.apply_settings(manual=True))
        self.apply_btn.pack(side="right")
        self.ha_pill = ctk.CTkButton(footer, text="", image=icon("home-assistant", T.TEXT_DIM, 16), compound="left",
                                     height=28, fg_color=T.FIELD, hover_color=T.FIELD_HOVER, corner_radius=14,
                                     font=self.font(11), text_color=T.TEXT_SEC, command=self.show_settings)
        self.ha_pill.pack(side="right", padx=12)
        ToolTip(self.ha_pill, "Home Assistant link (click for settings)", self.font(10))
        self.follow_pill = ctk.CTkButton(footer, text="Follow colours", image=icon("palette-swatch", T.TEXT_DIM, 16),
                                         compound="left", height=28, fg_color=T.FIELD, hover_color=T.FIELD_HOVER,
                                         corner_radius=14, font=self.font(11), text_color=T.TEXT_SEC,
                                         command=self.toggle_follow)
        self.follow_pill.pack(side="right", padx=(12, 0))
        ToolTip(self.follow_pill, "Keep the keyboard on the last wallpaper or Material You colours you chose, fading "
                "to the new ones when they change. Same switch as in the lighting card.", self.font(10))

        # Body: two columns sharing the width 2:3, scrolling when the window is short
        body = ctk.CTkScrollableFrame(root, fg_color="transparent", corner_radius=0)
        body.pack(fill="both", expand=True, padx=14)
        body.grid_columnconfigure(0, weight=2, uniform="cols", minsize=330)
        body.grid_columnconfigure(1, weight=3, uniform="cols", minsize=480)
        left = ctk.CTkFrame(body, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        right = ctk.CTkFrame(body, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew")
        self.build_battery(left)
        self.build_profiles(left)
        self.build_devices(left)
        self.build_lighting(right)
        self.build_color(right)

    def build_battery(self, parent):
        card, body = self.card(parent, "BATTERY & POWER", "battery-heart-variant")
        card.pack(fill="x", pady=(0, 12))
        top = ctk.CTkFrame(body, fg_color="transparent")
        top.pack(fill="x", pady=(4, 0))
        self.batt_icon = ctk.CTkLabel(top, text="")
        self.batt_icon.pack(side="left", padx=(0, 8))
        self.batt_pct = self.label(top, "--%", 34, "bold", T.TEXT)
        self.batt_pct.pack(side="left")
        self.batt_watts = self.label(top, "", 13, "bold")
        self.batt_watts.pack(side="right")
        self.batt_bar = ctk.CTkProgressBar(body, height=8, fg_color="#2c2c2c", corner_radius=4)
        self.batt_bar.pack(fill="x", pady=(8, 8))
        self.batt_status = self.label(body, "", 12, anchor="w")
        self.batt_status.pack(fill="x")

        rows = ctk.CTkFrame(body, fg_color="transparent")
        rows.pack(fill="x", pady=(10, 0))
        rows.grid_columnconfigure(2, weight=1)
        self.batt_rows = {}
        for r, (key, ic) in enumerate([("Charge", "battery-50"), ("Condition", "battery-heart-variant"),
                                       ("Power profile", "speedometer"), ("Estimate", "timer-outline")]):
            ctk.CTkLabel(rows, text="", image=icon(ic, T.TEXT_DIM, 16)).grid(row=r, column=0, padx=(0, 8), pady=3)
            self.label(rows, key, 12, anchor="w").grid(row=r, column=1, sticky="w")
            val = self.label(rows, "--", 12, "bold", T.TEXT, anchor="e")
            val.grid(row=r, column=2, sticky="e")
            self.batt_rows[key] = val

        ctk.CTkFrame(body, height=1, fg_color="#2a2a2a").pack(fill="x", pady=14)
        self.label(body, "Charging mode", 12, "bold").pack(anchor="w", pady=(0, 6))
        available = [m for m in CHARGE_MODES if m[0] == "Normal Charging"
                     or (m[0] == "Conservation Mode" and self.power.has_conservation)
                     or (m[0] == "Rapid Charge" and self.power.has_rapid)]
        modes = ctk.CTkFrame(body, fg_color="#222", corner_radius=8)
        modes.pack(fill="x")
        self.mode_btns = {}
        for i, (mode, text, ic) in enumerate(available):
            modes.grid_columnconfigure(i, weight=1, uniform="modes")
            b = ctk.CTkButton(modes, text=text, image=icon(ic, "#aaaaaa", 16), compound="left", height=34,
                              font=self.font(11, "bold"), fg_color="transparent", hover_color="#333",
                              text_color="#aaaaaa", corner_radius=6, command=lambda m=mode: self.set_charge_mode(m))
            b.grid(row=0, column=i, sticky="ew", padx=2, pady=2)
            self.mode_btns[mode] = (b, ic)
        if self.power.limit_path:                 # only laptops whose firmware lets the limit be chosen
            limit_row = ctk.CTkFrame(body, fg_color="transparent")
            limit_row.pack(fill="x", pady=(8, 0))
            self.label(limit_row, "Charge limit (firmware)", 12).pack(side="left")
            self.limit_var = ctk.StringVar(value=f"{self.power.get_limit()} %")
            self.option_menu(limit_row, variable=self.limit_var, values=[f"{v} %" for v in range(50, 101, 5)],
                             width=100, height=28,
                             command=lambda v: self.set_charge_limit(int(v.rstrip(" %")))).pack(side="right")
        self.label(body, "Conservation stops charging at your laptop's firmware limit (about 60 % on a Legion 5 Gen 6) for a "
                         "longer life; Rapid charges faster. "
                         "Changing it asks for your password.", 11, color=T.TEXT_DIM, wraplength=340,
                   justify="left").pack(anchor="w", pady=(8, 0))

    def build_profiles(self, parent):
        card, body = self.card(parent, "PROFILES", "content-save")
        card.pack(fill="x", pady=(0, 12))
        self.profile_menu = self.option_menu(body, variable=self.profile_var, values=list(self.profiles), height=32,
                                             command=lambda name: self.load_profile(name))
        self.profile_menu.pack(fill="x", pady=(4, 8))
        row = ctk.CTkFrame(body, fg_color="transparent")
        row.pack(fill="x")
        for i, (name, tip, cmd) in enumerate([("plus", "New profile from current settings", self.add_profile),
                                              ("content-save", "Save changes to this profile", self.save_profile),
                                              ("import", "Import profile", self.import_profile),
                                              ("export", "Export profile", self.export_profile),
                                              ("delete-outline", "Delete profile", self.delete_profile)]):
            row.grid_columnconfigure(i, weight=1, uniform="pbtn")
            self.icon_button(row, name, tip, cmd).grid(row=0, column=i, sticky="ew", padx=2)

    def build_devices(self, parent):
        """Laptop switches (Legion Toolkit's), the built-in screen's refresh rate and the automations window."""
        card, body = self.card(parent, "LAPTOP & DISPLAY", "laptop")
        card.pack(fill="x", pady=(0, 12))
        self.device_switches = {}

        def switch_row(key, text, tip, command):
            row = ctk.CTkFrame(body, fg_color="transparent")
            row.pack(fill="x", pady=2)
            self.label(row, text, 12, color=T.TEXT).pack(side="left")
            sw = ctk.CTkSwitch(row, text="", width=44)
            sw.configure(command=lambda: command(bool(sw.get())))
            sw.pack(side="right")
            ToolTip(row, tip, self.font(10))
            self.device_switches[key] = sw

        for t in self.device_toggles:
            switch_row(t["key"], t["label"], t["hint"], lambda on, k=t["key"]: self.set_device_toggle(k, on))
        switch_row("__mic__", "Microphone", "Mutes or unmutes the default microphone.",
                   lambda on: self.set_mic_muted(not on))

        ctk.CTkFrame(body, height=1, fg_color="#2a2a2a").pack(fill="x", pady=10)
        self.rate_row = ctk.CTkFrame(body, fg_color="transparent")   # shown once the screen's rates are known
        self.label(self.rate_row, "Refresh rate", 12).pack(side="left")
        self.rate_box = ctk.CTkFrame(self.rate_row, fg_color="#222", corner_radius=8, width=10, height=10)
        self.rate_box.pack(side="right")
        self.rate_btns, self._rates_shown = {}, None
        actions = ctk.CTkFrame(body, fg_color="transparent")
        actions.pack(fill="x", pady=(0, 0))
        self._device_actions = actions
        actions.grid_columnconfigure((0, 1), weight=1, uniform="act")
        ctk.CTkButton(actions, text="Screens off", image=icon("monitor-off", "#d6d6d6", 16), compound="left",
                      height=32, font=self.font(11, "bold"), fg_color=T.FIELD, hover_color=T.FIELD_HOVER,
                      corner_radius=8, command=self.turn_screens_off).grid(row=0, column=0, sticky="ew", padx=(0, 3))
        ctk.CTkButton(actions, text="Automations", image=icon("calendar-clock", "#d6d6d6", 16), compound="left",
                      height=32, font=self.font(11, "bold"), fg_color=T.FIELD, hover_color=T.FIELD_HOVER,
                      corner_radius=8, command=self.show_automations).grid(row=0, column=1, sticky="ew", padx=(3, 0))
        self._auto_window = None

    def refresh_home(self):
        """The Home page belongs to the Expressive design."""

    def refresh_devices(self):
        if not hasattr(self, "device_switches"):
            return
        d, a = self.device_state, self.accent
        states = dict(d["toggles"], __mic__=None if d["mic_muted"] is None else not d["mic_muted"])
        for key, sw in self.device_switches.items():
            value = states.get(key)
            sw.configure(progress_color=a, state="disabled" if value is None else "normal")
            (sw.select if value else sw.deselect)()
        rates = list(d["rates"])
        if rates != self._rates_shown:
            self._rates_shown = rates
            for b in self.rate_btns.values():
                b.destroy()
            self.rate_btns = {}
            if len(rates) > 1:
                self.rate_row.pack(fill="x", pady=(0, 10), before=self._device_actions)
            else:
                self.rate_row.pack_forget()
            for i, hz in enumerate(rates):
                b = ctk.CTkButton(self.rate_box, text=f"{hz} Hz", width=64, height=28, font=self.font(11, "bold"),
                                  corner_radius=6, command=lambda v=hz: self.set_refresh_rate(v))
                b.grid(row=0, column=i, padx=2, pady=2)
                self.rate_btns[hz] = b
        for hz, b in self.rate_btns.items():
            active = hz == d["rate"]
            b.configure(fg_color=a if active else "transparent", hover_color=a if active else "#333",
                        text_color=self.on_accent if active else "#aaaaaa")

    # ------------------------------------------------------------------ automations window
    def show_automations(self):
        if self._auto_window is not None and self._auto_window.winfo_exists():
            self._auto_window.lift()
            return
        top = self.dialog("Automations", "620x560")
        self._auto_window = top
        self.label(top, "When the charger is plugged in or out, the lid opens or closes, or at a time of day, run a "
                        "list of steps (like Legion Toolkit). They run while Legion Control is open.", 11,
                   color=T.TEXT_DIM, wraplength=570, justify="left").pack(anchor="w", padx=20, pady=(14, 6))
        add = ctk.CTkFrame(top, fg_color="transparent")
        add.pack(fill="x", padx=20)
        trig = ctk.StringVar(value=auto.TRIGGERS[0][1])
        self.option_menu(add, variable=trig, values=[t[1] for t in auto.TRIGGERS], width=240,
                         height=30).pack(side="left")
        ctk.CTkButton(add, text="New automation", image=icon("plus", self.on_accent, 16), compound="left", height=30,
                      fg_color=self.accent, hover_color=self.accent, text_color=self.on_accent,
                      font=self.font(12, "bold"), corner_radius=8,
                      command=lambda: self.edit_automation(self.add_automation(
                          next(k for k, l, _i in auto.TRIGGERS if l == trig.get())), new=True)).pack(side="left", padx=8)
        self._auto_list = ctk.CTkScrollableFrame(top, fg_color="transparent")
        self._auto_list.pack(fill="both", expand=True, padx=12, pady=10)
        self.refresh_automations()

    def refresh_automations(self):
        if self._auto_window is None or not self._auto_window.winfo_exists():
            return
        for w in self._auto_list.winfo_children():
            w.destroy()
        if not self.automations:
            self.label(self._auto_list, "No automations yet.", 12, color=T.TEXT_DIM).pack(pady=20)
        icons = {k: i for k, _l, i in auto.TRIGGERS}
        for rule in self.automations:
            row = ctk.CTkFrame(self._auto_list, fg_color=T.CARD, corner_radius=10, border_width=1,
                               border_color=T.CARD_BORDER)
            row.pack(fill="x", pady=4, padx=4)
            kind = (rule.get("trigger") or {}).get("type")
            ctk.CTkLabel(row, text="", image=icon(icons.get(kind, "play"), self.accent, 20)).pack(side="left",
                                                                                               padx=(12, 8))
            text = ctk.CTkFrame(row, fg_color="transparent")
            text.pack(side="left", fill="x", expand=True, pady=8)
            when = auto.describe_trigger(rule.get("trigger") or {})
            self.label(text, rule.get("name") or when, 13, "bold", T.TEXT, anchor="w").pack(fill="x")
            if rule.get("name"):
                self.label(text, when, 11, color=T.TEXT_DIM, anchor="w").pack(fill="x")
            self.label(text, auto.describe_rule(rule), 11, color=T.TEXT_SEC, anchor="w", wraplength=330,
                       justify="left").pack(fill="x")
            sw = ctk.CTkSwitch(row, text="", width=44, progress_color=self.accent)
            sw.configure(command=lambda r=rule, s=sw: self.update_automation({**r, "enabled": bool(s.get())}))
            (sw.select if rule.get("enabled", True) else sw.deselect)()
            sw.pack(side="right", padx=(4, 12))
            self.icon_button(row, "pencil", "Edit", lambda r=rule: self.edit_automation(r)).pack(side="right", padx=2)
            self.icon_button(row, "play", "Run now",
                             lambda r=rule: self.run_automation_now(r["id"])).pack(side="right", padx=2)

    def edit_automation(self, rule, new=False):
        draft = {**rule, "trigger": dict(rule.get("trigger") or {}), "steps": [dict(s) for s in rule.get("steps") or []]}
        draft["trigger"].setdefault("time", "22:00")
        draft["trigger"].setdefault("days", list(range(7)))
        top = self.dialog("Automation", "520x600")
        state = {"saved": False}

        def closing():
            if new and not state["saved"]:   # a new automation closed without saving is removed again
                self.delete_automation(draft["id"])
            top.destroy()

        top.protocol("WM_DELETE_WINDOW", closing)
        box = ctk.CTkScrollableFrame(top, fg_color="transparent")
        box.pack(fill="both", expand=True, padx=16, pady=(12, 0))

        self.label(box, "Name (optional)", 12).pack(anchor="w")
        name = ctk.CTkEntry(box, height=30, font=self.font(12))
        name.insert(0, draft.get("name", ""))
        name.pack(fill="x", pady=(2, 10))

        self.label(box, "When", 12).pack(anchor="w")
        trig = ctk.StringVar(value=auto.TRIGGER_LABELS.get(draft["trigger"].get("type"), auto.TRIGGERS[0][1]))
        time_box = ctk.CTkFrame(box, fg_color="transparent")

        def on_trigger(_v=None):
            if trig.get() == auto.TRIGGER_LABELS["time"]:
                time_box.pack(fill="x", pady=(6, 0), after=trig_menu)
            else:
                time_box.pack_forget()

        trig_menu = self.option_menu(box, variable=trig, values=[t[1] for t in auto.TRIGGERS], height=30,
                                     command=on_trigger)
        trig_menu.pack(fill="x", pady=(2, 0))
        time_row = ctk.CTkFrame(time_box, fg_color="transparent")
        time_row.pack(fill="x")
        self.label(time_row, "Time (24 h)", 12).pack(side="left")
        time_entry = ctk.CTkEntry(time_row, width=80, height=28, justify="center", font=self.font(12, "bold"))
        time_entry.insert(0, draft["trigger"]["time"])
        time_entry.pack(side="left", padx=8)
        days_row = ctk.CTkFrame(time_box, fg_color="transparent")
        days_row.pack(fill="x", pady=(6, 0))
        day_vars = []
        for i, d in enumerate(auto.DAY_NAMES):
            v = ctk.BooleanVar(value=i in draft["trigger"]["days"])
            ctk.CTkCheckBox(days_row, text=d, variable=v, width=60, font=self.font(11), fg_color=self.accent,
                            hover_color=self.accent).pack(side="left")
            day_vars.append(v)
        on_trigger()

        self.label(box, "Steps", 12, "bold").pack(anchor="w", pady=(14, 4))
        steps_box = ctk.CTkFrame(box, fg_color="transparent")
        steps_box.pack(fill="x")

        def draw_steps():
            for w in steps_box.winfo_children():
                w.destroy()
            if not draft["steps"]:
                self.label(steps_box, "No steps yet. Add one below.", 11, color=T.TEXT_DIM).pack(anchor="w")
            for i, step in enumerate(draft["steps"]):
                row = ctk.CTkFrame(steps_box, fg_color="transparent")
                row.pack(fill="x", pady=1)
                self.label(row, "→  " + auto.describe_step(step), 12, color=T.TEXT).pack(side="left")
                self.icon_button(row, "delete-outline", "Remove step",
                                 lambda i=i: (draft["steps"].pop(i), draw_steps())).pack(side="right")

        def choices(kind):
            """(label, step) pairs for a step kind."""
            if kind == "power_profile":
                from .hardware import platform_profile_choices
                return [(PROFILE_NAMES.get(p, p), {"type": kind, "value": p}) for p in platform_profile_choices()]
            if kind == "charge_mode":
                return [(m, {"type": kind, "value": m}) for m, _t, _i in CHARGE_MODES
                        if m == "Normal Charging" or (m == "Conservation Mode" and self.power.has_conservation)
                        or (m == "Rapid Charge" and self.power.has_rapid)]
            if kind == "lighting":
                return [("Keyboard off", {"type": kind, "value": "off"})] + [
                    (f"Profile: {p}", {"type": kind, "value": p}) for p in self.profiles]
            if kind == "refresh_rate":
                return [(f"{r} Hz", {"type": kind, "value": r}) for r in self.device_state["rates"]]
            if kind == "toggle":
                return [(f"{t['label']} {state}", {"type": kind, "key": t["key"], "value": state == "on"})
                        for t in self.device_toggles for state in ("on", "off")]
            if kind == "mic":
                return [("Muted", {"type": kind, "value": True}), ("On", {"type": kind, "value": False})]
            return []

        add = ctk.CTkFrame(box, fg_color="#222", corner_radius=8)
        add.pack(fill="x", pady=(10, 0))
        kind_var = ctk.StringVar(value=auto.STEP_TYPES[0][1])
        value_var = ctk.StringVar()
        value_menu = self.option_menu(add, variable=value_var, values=[""], width=190, height=30)

        def on_kind(_v=None):
            kind = next(k for k, l in auto.STEP_TYPES if l == kind_var.get())
            labels = [l for l, _s in choices(kind)] or [""]
            value_menu.configure(values=labels)
            value_var.set(labels[0])

        self.option_menu(add, variable=kind_var, values=[l for _k, l in auto.STEP_TYPES], width=170, height=30,
                         command=on_kind).pack(side="left", padx=6, pady=6)
        value_menu.pack(side="left", padx=(0, 6))

        def add_step():
            kind = next(k for k, l in auto.STEP_TYPES if l == kind_var.get())
            step = next((st for l, st in choices(kind) if l == value_var.get()), None)
            if step:
                draft["steps"].append(step)
                draw_steps()

        ctk.CTkButton(add, text="Add", width=60, height=30, font=self.font(12, "bold"), fg_color=T.FIELD,
                      hover_color=T.FIELD_HOVER, corner_radius=8, command=add_step).pack(side="left")
        on_kind()
        draw_steps()

        def save():
            draft["name"] = name.get().strip()
            draft["trigger"]["type"] = next(k for k, l, _i in auto.TRIGGERS if l == trig.get())
            if re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", time_entry.get().strip()):
                draft["trigger"]["time"] = time_entry.get().strip()
            draft["trigger"]["days"] = [i for i, v in enumerate(day_vars) if v.get()]
            state["saved"] = True
            self.update_automation(draft)
            top.destroy()

        buttons = ctk.CTkFrame(top, fg_color="transparent")
        buttons.pack(fill="x", padx=16, pady=12)
        ctk.CTkButton(buttons, text="Delete", image=icon("delete-outline", "#d6d6d6", 16), compound="left", width=90,
                      height=34, fg_color=T.FIELD, hover_color=T.FIELD_HOVER, font=self.font(12), corner_radius=8,
                      command=lambda: (self.delete_automation(draft["id"]), top.destroy())).pack(side="left")
        ctk.CTkButton(buttons, text="Save", image=icon("check", self.on_accent, 16), compound="left", width=100,
                      height=34, fg_color=self.accent, hover_color=self.accent, text_color=self.on_accent,
                      font=self.font(12, "bold"), corner_radius=8, command=save).pack(side="right")
        ctk.CTkButton(buttons, text="Cancel", width=90, height=34, fg_color="transparent", hover_color=T.FIELD_HOVER,
                      font=self.font(12), corner_radius=8, command=closing).pack(side="right", padx=8)

    def build_lighting(self, parent):
        card, body = self.card(parent, "LIGHTING", "keyboard-variant")
        card.pack(fill="x", pady=(0, 12))

        self.effect_btns = {}
        for group, effects in (("Hardware", fx.HARDWARE_EFFECTS), ("Software", fx.SOFTWARE_EFFECTS)):
            self.label(body, group, 11, "bold", T.TEXT_DIM).pack(anchor="w", pady=(4, 3))
            grid = ctk.CTkFrame(body, fg_color="transparent")
            grid.pack(fill="x")
            for i, e in enumerate(effects):
                grid.grid_columnconfigure(i, weight=1, uniform=group)
                b = ctk.CTkButton(grid, text=fx.SHORT_LABELS.get(e, fx.EFFECT_LABELS[e]),
                                  image=icon(fx.EFFECT_ICONS[e], "#bbbbbb", 16), compound="left", height=34,
                                  font=self.font(11, "bold"), fg_color=T.FIELD, hover_color=T.FIELD_HOVER,
                                  text_color="#bbbbbb", corner_radius=8, command=lambda e=e: self.on_effect_picked(e))
                b.grid(row=0, column=i, sticky="ew", padx=2, pady=2)
                ToolTip(b, fx.EFFECT_LABELS[e], self.font(10))
                self.effect_btns[e] = b

        bar = ctk.CTkFrame(body, fg_color="transparent")
        bar.pack(fill="x", pady=(12, 0))
        self.controls_bar = bar
        b = ctk.CTkFrame(bar, fg_color="transparent")
        b.pack(side="left")
        self.label(b, "Brightness", 11, "bold", T.TEXT_DIM).pack(anchor="w")
        self.bright_seg = Segmented(b, ["OFF", "LOW", "HIGH"], self.on_brightness, self.font(10, "bold"), 56)
        self.bright_seg.pack(anchor="w", pady=(2, 0))
        s = ctk.CTkFrame(bar, fg_color="transparent")
        s.pack(side="right")
        self.label(s, "Animation speed", 11, "bold", T.TEXT_DIM).pack(anchor="e")
        self.speed_seg = Segmented(s, ["1", "2", "3", "4"], self.on_speed, self.font(10, "bold"), 42)
        self.speed_seg.pack(anchor="e", pady=(2, 0))

        self.wave_frame = ctk.CTkFrame(body, fg_color="transparent")
        self.label(self.wave_frame, "Wave direction", 11, "bold", T.TEXT_DIM).pack(anchor="w", pady=(12, 2))
        self.wave_seg = Segmented(self.wave_frame, ["LTR", "RTL"], self.on_direction, self.font(10, "bold"),
                                  expand=True)
        self.wave_seg.pack(fill="x")

        self.preview = KeyboardPreview(body, self.select_zone)
        self.preview.pack(fill="x", pady=(16, 2))
        self.preview.bind("<Configure>", lambda e: self.after(10, self.place_zone_buttons), add="+")
        self.zone_row = ctk.CTkFrame(body, fg_color="transparent", height=40)
        self.zone_row.pack(fill="x")
        self.zone_btns = []
        for i in range(4):
            btn = ctk.CTkButton(self.zone_row, text=f"Zone {i + 1}", image=icon("power", "#ffffff", 14),
                                compound="left", width=88, height=30, corner_radius=15, font=self.font(10, "bold"),
                                fg_color="#222", hover_color="#333", command=lambda i=i: self.toggle_zone(i))
            ToolTip(btn, f"Turn zone {i + 1} on or off", self.font(10))
            self.zone_btns.append(btn)
        self.zone_hint = self.label(body, "", 11, color=T.TEXT_DIM)
        self.zone_hint.pack(pady=(6, 0))

        self.label(body, "Zone colours from the wallpaper", 11, "bold", T.TEXT_DIM).pack(anchor="w", pady=(12, 3))
        wrow = ctk.CTkFrame(body, fg_color="transparent")
        wrow.pack(fill="x")
        self.wall_btns = {}
        for i, (mode, text, ic, tip) in enumerate((
                ("palette", "Wallpaper palette", "palette-swatch", "Four colours from the wallpaper across the zones"),
                ("complement", "Complementary", "invert-colors",
                 "The wallpaper's main colour and the colour opposite it, across the zones"))):
            wrow.grid_columnconfigure(i, weight=1, uniform="wall")
            b = ctk.CTkButton(wrow, text=text, image=icon(ic, "#cccccc", 15), compound="left", height=32,
                              font=self.font(11, "bold"), fg_color=T.FIELD, hover_color=T.FIELD_HOVER,
                              text_color="#cccccc", corner_radius=8,
                              command=lambda m=mode: self.colors_from_wallpaper(m))
            b.grid(row=0, column=i, sticky="ew", padx=2)
            ToolTip(b, tip, self.font(10))
            self.wall_btns[mode] = b
        self.wall_hint = self.label(body, "", 11, color=T.TEXT_DIM, wraplength=560, justify="left")
        self.wall_hint.pack(anchor="w", pady=(4, 0))
        frow = ctk.CTkFrame(body, fg_color="transparent")
        frow.pack(fill="x", pady=(8, 0))
        self.label(frow, "Follow the wallpaper / Material You", 12, color=T.TEXT).pack(side="left")
        self.follow_switch = ctk.CTkSwitch(frow, text="", variable=self.pref_follow, width=44,
                                           progress_color=self.accent, command=self.on_follow)
        self.follow_switch.pack(side="right")
        self.label(body, "Keeps the keyboard on your last choice above and changes it, one zone at a time in a random "
                   "order, when the wallpaper or Material You colour changes. The footer button is the same switch.",
                   11, color=T.TEXT_DIM, wraplength=560, justify="left").pack(anchor="w")

    def place_zone_buttons(self):
        """Centre each zone button under its zone in the keyboard drawing."""
        bounds = self.preview.zone_bounds()
        scale = ctk.ScalingTracker.get_widget_scaling(self)  # place() scales x; the canvas works in real pixels
        for btn, (x1, x2) in zip(self.zone_btns, bounds):
            btn.place(x=(x1 + x2) / 2 / scale, rely=0.5, anchor="center")

    def build_color(self, parent):
        card, body = self.card(parent, "COLOUR", "palette")
        card.pack(fill="x", pady=(0, 12))
        self.picker = ColorPicker(body, self.on_picker_change)
        self.picker.pack(fill="x", pady=(4, 10))

        entries = ctk.CTkFrame(body, fg_color="transparent")
        entries.pack()
        f = ctk.CTkFrame(entries, fg_color="transparent")
        f.pack(side="left", padx=(0, 14))
        self.label(f, "HEX", 10, "bold", T.TEXT_DIM).pack()
        self.hex_entry = ctk.CTkEntry(f, width=96, height=30, font=(self.FM, 12), justify="center", border_width=1)
        self.hex_entry.pack()
        self.hex_entry.bind("<Return>", self.on_hex_entered)
        self.rgb_entries = []
        for name, col in [("R", "#ff6b6b"), ("G", "#5ee07a"), ("B", "#6b9bff")]:
            f = ctk.CTkFrame(entries, fg_color="transparent")
            f.pack(side="left", padx=4)
            self.label(f, name, 10, "bold", col).pack()
            e = ctk.CTkEntry(f, width=52, height=30, font=(self.FM, 12), justify="center", border_width=1)
            e.pack()
            e.bind("<Return>", self.on_rgb_entered)
            self.rgb_entries.append(e)
        src = ctk.CTkFrame(body, fg_color="transparent")
        src.pack(pady=(10, 0))
        for text, ic, tip, cmd in (
                ("Wallpaper", "wallpaper", "Use the wallpaper's main colour", lambda: self.colors_from_wallpaper("single")),
                ("Material You", "palette-swatch", "Use the desktop's Material You accent colour",
                 self.colors_from_material)):
            b = ctk.CTkButton(src, text=text, image=icon(ic, "#cccccc", 15), compound="left", width=130, height=30,
                              font=self.font(11), fg_color=T.FIELD, hover_color=T.FIELD_HOVER, corner_radius=8,
                              command=cmd)
            b.pack(side="left", padx=4)
            ToolTip(b, tip, self.font(10))

        lower = ctk.CTkFrame(body, fg_color="transparent")
        lower.pack(fill="x", pady=(14, 0))
        lower.grid_columnconfigure(1, weight=1)
        pre = ctk.CTkFrame(lower, fg_color="transparent")
        pre.grid(row=0, column=0, sticky="nw")
        self.label(pre, "PRESETS", 10, "bold", T.TEXT_DIM).pack(anchor="w")
        grid = ctk.CTkFrame(pre, fg_color="transparent")
        grid.pack(anchor="w", pady=(2, 0))
        for i, (name, col) in enumerate(T.PRESETS):
            b = ctk.CTkButton(grid, text="", width=24, height=24, corner_radius=12, fg_color="#" + col,
                              hover_color="#" + col, command=lambda c=col: self.set_color(c, remember=True))
            b.grid(row=i // 4, column=i % 4, padx=2, pady=2)
            ToolTip(b, name, self.font(10))

        mid = ctk.CTkFrame(lower, fg_color="transparent")
        mid.grid(row=0, column=1, sticky="n", pady=(14, 0))
        for text, ic, cmd in [("Gradient Z1 → Z4", "gradient-horizontal", self.gradient),
                              ("Save to recent", "history", self.remember_current)]:
            ctk.CTkButton(mid, text=text, image=icon(ic, "#cccccc", 15), compound="left", height=30, width=150,
                          font=self.font(11), fg_color=T.FIELD, hover_color=T.FIELD_HOVER, corner_radius=8,
                          command=cmd).pack(pady=2)

        hist = ctk.CTkFrame(lower, fg_color="transparent")
        hist.grid(row=0, column=2, sticky="ne")
        self.label(hist, "RECENT", 10, "bold", T.TEXT_DIM).pack(anchor="w")
        hgrid = ctk.CTkFrame(hist, fg_color="transparent")
        hgrid.pack(anchor="w", pady=(2, 0))
        self.history_btns = []
        for i in range(12):
            b = ctk.CTkButton(hgrid, text="", width=24, height=24, corner_radius=6, fg_color="#2a2a2a",
                              hover_color="#333", border_width=1, border_color="#222")
            b.grid(row=i // 4, column=i % 4, padx=2, pady=2)
            self.history_btns.append(b)
        self.refresh_history()

    # ------------------------------------------------------------------ theme / control state
    def apply_theme(self):
        a, on = self.accent, self.on_accent
        self.apply_btn.configure(fg_color=a, hover_color=a, text_color=on, image=icon("check", on, 18))
        for line in self.accent_lines:
            line.configure(fg_color=a)
        for lbl, name, size in self.accent_icons:
            lbl.configure(image=icon(name, a, size))
        self.refresh_logo()
        self.batt_bar.configure(progress_color=a)
        self.batt_watts.configure(text_color=a)
        self.live_switch.configure(progress_color=a)
        self.follow_switch.configure(progress_color=a)
        self.refresh_follow_pill()
        self.refresh_controls()
        self.refresh_charge_modes()
        self.refresh_battery_icon()
        self.refresh_devices()
        self.schedule_save()

    def refresh_controls(self):
        a, on = self.accent, self.on_accent
        for e, b in self.effect_btns.items():
            active = e == self.effect
            b.configure(fg_color=a if active else T.FIELD, hover_color=a if active else T.FIELD_HOVER,
                        text_color=on if active else "#bbbbbb",
                        image=icon(fx.EFFECT_ICONS[e], on if active else "#bbbbbb", 16))
        self.bright_seg.set_active("OFF" if self.effect == "off" else self.brightness.upper(), a, on)
        self.speed_seg.set_active(str(self.speed), a, on)
        self.wave_seg.set_active(self.direction, a, on)
        if self.effect in ("wave", "Soft Wave"):
            self.wave_frame.pack(fill="x", after=self.controls_bar)
        else:
            self.wave_frame.pack_forget()
        for i, btn in enumerate(self.zone_btns):
            lit = self.colors[i] != "000000"
            sel = i == self.selected
            btn.configure(fg_color=a if sel else "#222", hover_color=a if sel else "#333",
                          text_color=on if sel else ("#dddddd" if lit else "#666666"),
                          image=icon("power" if lit else "power-off", on if sel else ("#ffffff" if lit else "#666666"),
                                     14))
        use = fx.colour_use(self.effect)
        self.wall_hint.configure(text={
            "multi": "Palette spreads four wallpaper colours over the zones; complementary uses its main colour and the "
                     "opposite. With one zone selected, that zone gets one of them.",
            "single": "This pattern uses a single colour, so every option here uses the wallpaper's main colour.",
            "none": "This pattern ignores the zone colours; the choice is kept for the next colour pattern.",
        }[use])
        self.zone_hint.configure(text="Editing all zones. Click a zone on the keyboard to edit it alone."
                                 if self.selected == -1 else
                                 f"Editing zone {self.selected + 1}. Click outside the keys to edit all zones.")
        self.redraw_preview()

    def refresh_charge_modes(self):
        a, on = self.accent, self.on_accent
        for mode, (b, ic) in self.mode_btns.items():
            active = mode == self.charge_mode
            b.configure(fg_color=a if active else "transparent", hover_color=a if active else "#333",
                        text_color=on if active else "#aaaaaa", image=icon(ic, on if active else "#aaaaaa", 16))

    def refresh_battery_icon(self):
        b = self.battery
        self.batt_icon.configure(image=icon(battery_icon_name(b["capacity"], b["status"] == "Charging"),
                                            self.accent, 38))

    def redraw_preview(self):
        if fx.is_software(self.effect):
            shown = self.sw_colors
        elif self.effect == "off":
            shown = ["000000"] * 4
        else:
            shown = self.colors
        ring = "#ffffff" if self.pref_blink_opposite.get() else self.accent
        self.preview.update_state(shown, self.selected, self.pref_solo.get(), self.blink_on, ring, self.accent)

    def sync_color_fields(self, hex_val, from_picker=False):
        if not from_picker:
            self.picker.set_hex(hex_val)
        self.update_entries(hex_val)

    def update_entries(self, hex_val):
        self.hex_entry.delete(0, "end")
        self.hex_entry.insert(0, "#" + hex_val.upper())
        for e, v in zip(self.rgb_entries, hex_to_rgb(hex_val)):
            e.delete(0, "end")
            e.insert(0, str(v))

    def on_picker_change(self, hex_val):
        self.set_color(hex_val, from_picker=True)

    def on_hex_entered(self, _e=None):
        val = self.hex_entry.get().strip().lstrip("#")
        if re.fullmatch(r"[0-9a-fA-F]{6}", val):
            self.hex_entry.configure(border_color=NEUTRAL_BORDER)
            self.set_color(val, remember=True)
        else:
            self.hex_entry.configure(border_color=T.BAD)

    def on_rgb_entered(self, _e=None):
        try:
            rgb = [int(e.get()) for e in self.rgb_entries]
            if not all(0 <= c <= 255 for c in rgb):
                raise ValueError
        except ValueError:
            for e in self.rgb_entries:
                e.configure(border_color=T.BAD)
            return
        for e in self.rgb_entries:
            e.configure(border_color=NEUTRAL_BORDER)
        self.set_color(rgb_to_hex(rgb), remember=True)

    def refresh_follow_pill(self):
        a, on = self.accent, self.on_accent
        if self.pref_follow.get():
            text = "Following Material You" if self.follow_source == "material" else "Following wallpaper"
            self.follow_pill.configure(text=text, fg_color=a, hover_color=a, text_color=on,
                                       image=icon("palette-swatch", on, 16))
        else:
            self.follow_pill.configure(text="Follow colours", fg_color=T.FIELD, hover_color=T.FIELD_HOVER,
                                       text_color=T.TEXT_SEC, image=icon("palette-swatch", T.TEXT_DIM, 16))

    def refresh_history(self):
        for i, b in enumerate(self.history_btns):
            if i < len(self.history):
                c = self.history[i]
                b.configure(fg_color=c, hover_color=c, state="normal", command=lambda c=c: self.set_color(c))
            else:
                b.configure(fg_color="#2a2a2a", hover_color="#2a2a2a", state="disabled")

    def set_status(self, text):
        self.status.configure(text=text)
        if text == "Applied":
            self.after(2000, lambda: self.status.cget("text") == "Applied" and self.status.configure(text=""))

    def show_battery(self):
        b = self.battery
        low = b["status"] == "Discharging" and b["capacity"] <= self.thresholds[0]
        self.batt_pct.configure(text=f"{b['capacity']}%", text_color=T.BAD if low else T.TEXT)
        self.batt_bar.set(b["capacity"] / 100)
        self.refresh_battery_icon()
        sign = "+" if b["status"] == "Charging" else "−" if b["status"] == "Discharging" else ""
        self.batt_watts.configure(text=f"{sign}{b['wattage']:.1f} W" if b["wattage"] else "")
        self.batt_status.configure(text=b["status_text"])
        self.batt_rows["Charge"].configure(text=f"{b['energy_now']:.1f} / {b['energy_full']:.1f} Wh")
        if b["health"] is not None:
            colour = T.TEXT if b["health"] > 80 else T.WARN if b["health"] > 60 else T.BAD
            self.batt_rows["Condition"].configure(text=f"{b['health']:.1f} %  ({b['energy_full']:.1f} of "
                                                       f"{b['energy_design']:.1f} Wh)", text_color=colour)
        profile = read_platform_profile()
        self.batt_rows["Power profile"].configure(text=PROFILE_NAMES.get(profile, profile or "n/a"))
        self.batt_rows["Estimate"].configure(text=b["time_str"].replace("About ", "") or "—")
        self.refresh_ha_pill()

    def refresh_ha_pill(self):
        status = self.ha.status
        if status == "Off":
            self.ha_pill.configure(text="HA off", image=icon("home-assistant", T.TEXT_DIM, 16))
        elif status == "Connected":
            self.ha_pill.configure(text="HA connected", image=icon("home-assistant", "#41bdf5", 16))
        else:
            self.ha_pill.configure(text="HA " + ("connecting" if status == "Connecting" else "error"),
                                   image=icon("home-assistant", T.WARN, 16))

    def confirm_phone(self, phone, code):
        """Asks whether to let a phone connect; the code must match the one the phone shows."""
        self.show_window()
        top = self.dialog("Connect a phone?", "380x220")
        self.label(top, f"{phone} wants to connect", 14, "bold", T.TEXT).pack(pady=(20, 6))
        self.label(top, "Allow it only if the phone shows this code:", 12).pack()
        self.label(top, f"{code[:3]} {code[3:]}", 28, "bold", self.accent).pack(pady=8)

        def answer(allow):
            self.phone.answer_pairing(code, allow)
            top.destroy()

        row = ctk.CTkFrame(top, fg_color="transparent")
        row.pack(pady=8)
        ctk.CTkButton(row, text="Deny", width=120, height=32, fg_color=T.FIELD, hover_color=T.FIELD_HOVER,
                      command=lambda: answer(False)).pack(side="left", padx=6)
        ctk.CTkButton(row, text="Allow", width=120, height=32, fg_color=self.accent, hover_color=self.accent,
                      text_color=self.on_accent, command=lambda: answer(True)).pack(side="left", padx=6)

    def add_profile(self):
        self.create_profile(ctk.CTkInputDialog(text="Profile name:", title="New profile").get_input())

    def refresh_profiles(self):
        self.profile_menu.configure(values=list(self.profiles))

    def export_profile(self):
        name = self.profile_var.get()
        path = filedialog.asksaveasfilename(defaultextension=".json", initialfile=f"{name}.json",
                                            filetypes=[("JSON files", "*.json")])
        if path:
            self.export_profile_to(path)

    def import_profile(self):
        path = filedialog.askopenfilename(filetypes=[("JSON files", "*.json")])
        if path:
            self.import_profiles_from(path)

    # ------------------------------------------------------------------ dialogs
    def dialog(self, title, size):
        top = ctk.CTkToplevel(self)
        top.title(title)
        top.geometry(size)
        top.configure(fg_color=T.BG)
        top.transient(self)
        top.after(100, top.lift)
        return top

    def show_settings(self):
        top = self.dialog("Settings", "540x680")
        box = ctk.CTkScrollableFrame(top, fg_color="transparent")
        box.pack(fill="both", expand=True, padx=16, pady=(12, 0))

        def section(text, ic):
            row = ctk.CTkFrame(box, fg_color="transparent")
            row.pack(fill="x", pady=(16, 6))
            ctk.CTkLabel(row, text="", image=icon(ic, self.accent, 18)).pack(side="left", padx=(0, 8))
            self.label(row, text, 12, "bold", self.accent).pack(side="left")

        def switch(text, var, hint, then=None):
            row = ctk.CTkFrame(box, fg_color="transparent")
            row.pack(fill="x", pady=(4, 0))
            self.label(row, text, 13, color=T.TEXT).pack(side="left")
            ctk.CTkSwitch(row, text="", variable=var, width=44, progress_color=self.accent,
                          command=lambda: (self.refresh_controls(), self.schedule_save(),
                                           then and then())).pack(side="right")
            self.label(box, hint, 11, color=T.TEXT_DIM).pack(anchor="w")

        section("APPEARANCE", "palette")
        switch("Logo follows the system colour", self.pref_logo_follow,
               "The logo, tray icon and window icon use your desktop's accent colour (Material You) instead of the theme's.",
               lambda: self.refresh_logo())

        section("WALLPAPER COLOURS", "wallpaper")
        switch("Fade zone by zone", self.pref_wall_fade,
               "A new colour set arrives one zone at a time, in a random order, over about four seconds.")

        section("ZONE EDITING", "keyboard-variant")
        switch("Opposite colour pulse", self.pref_blink_opposite, "The selected zone flashes its inverted colour.")
        switch("Solo focus", self.pref_solo, "Other zones go dark while you edit one.")

        section("BATTERY GAUGE EFFECT", "battery-heart-variant")
        for idx, text in enumerate(["Low alert (blink) at or below", "Green from", "Full bar from"]):
            row = ctk.CTkFrame(box, fg_color="transparent")
            row.pack(fill="x", pady=3)
            self.label(row, text, 12).pack(side="left")
            self.label(row, "%", 12, "bold", T.TEXT_DIM).pack(side="right", padx=(4, 0))
            e = ctk.CTkEntry(row, width=56, height=28, justify="center", font=self.font(12, "bold"))
            e.insert(0, str(self.thresholds[idx]))
            e.pack(side="right")

            def commit(_e=None, e=e, idx=idx):
                if self.set_threshold(idx, e.get()):
                    e.configure(border_color=NEUTRAL_BORDER)
                else:
                    e.configure(border_color=T.BAD)
                    e.delete(0, "end")
                    e.insert(0, str(self.thresholds[idx]))

            e.bind("<Return>", commit)
            e.bind("<FocusOut>", commit)

        section("ATTENTION FLASH", "lightning-bolt")
        switch("Flash when something needs you", self.pref_attention,
               "Overrides the current lighting, even when it's off, until you respond.")

        def on_flash_source():
            swatch.configure(fg_color="#" + self.flash_color())
            if self.pref_attention_my.get():
                custom.pack_forget()
            else:
                custom.pack(fill="x", pady=(6, 0))

        switch("Use Material You colour", self.pref_attention_my,
               "Follows your wallpaper, made more vivid so it shows on the keys.", on_flash_source)
        flash_area = ctk.CTkFrame(box, fg_color="transparent")
        flash_area.pack(fill="x")
        row = ctk.CTkFrame(flash_area, fg_color="transparent")
        row.pack(fill="x", pady=(6, 0))
        self.label(row, "Flash colour", 12).pack(side="left")
        ctk.CTkButton(row, text="Test", width=56, height=28, fg_color=T.FIELD, hover_color=T.FIELD_HOVER,
                      font=self.font(11), command=self.test_attention).pack(side="right")
        swatch = ctk.CTkFrame(row, width=28, height=28, corner_radius=6, fg_color="#" + self.flash_color())
        swatch.pack(side="right", padx=(0, 8))
        custom = ctk.CTkFrame(flash_area, fg_color="transparent")
        hex_row = ctk.CTkFrame(custom, fg_color="transparent")
        hex_row.pack(fill="x")
        self.label(hex_row, "Hex", 12).pack(side="left")
        flash_hex = ctk.CTkEntry(hex_row, width=84, height=28, justify="center", font=(self.FM, 12))
        flash_hex.pack(side="right")

        def use_flash_color(value):
            self.set_attention_color(value)
            flash_hex.delete(0, "end")
            flash_hex.insert(0, value)
            flash_hex.configure(border_color=NEUTRAL_BORDER)
            swatch.configure(fg_color="#" + self.flash_color())

        flash_picker = ColorPicker(custom, lambda value: use_flash_color(value.lstrip("#").lower()), height=110)
        flash_picker.pack(fill="x", pady=(6, 0))
        flash_picker.set_hex(self.attention_color)
        flash_hex.insert(0, self.attention_color)

        def commit_flash_hex(_e=None):
            value = flash_hex.get().strip().lstrip("#").lower()
            if re.fullmatch(r"[0-9a-f]{6}", value):
                use_flash_color(value)
                flash_picker.set_hex(value)
            else:
                flash_hex.configure(border_color=T.BAD)
                flash_hex.delete(0, "end")
                flash_hex.insert(0, self.attention_color)

        flash_hex.bind("<Return>", commit_flash_hex)
        flash_hex.bind("<FocusOut>", commit_flash_hex)
        on_flash_source()

        section("LONGARM (PHONE APP)", "keyboard-variant")
        self.label(box, "Lets the Longarm Android app change the keyboard, screen brightness, volume and power "
                        "settings over Tailscale or your home network. Copy the pairing code into the app.",
                   11, color=T.TEXT_DIM, wraplength=470, justify="left").pack(anchor="w")
        phone = self.conf["phone"]
        phone_on = ctk.BooleanVar(value=phone["enabled"])
        phone_status = self.label(box, "", 11, color=T.TEXT_DIM, wraplength=470, justify="left")

        def show_phone():
            phone_status.configure(text=self.phone_status_text())

        def restart_phone():
            self.set_phone_enabled(phone_on.get())
            show_phone()

        def new_phone_token():
            self.new_phone_token()
            show_phone()

        def copy_pairing_code():
            code = self.pairing_code()
            if code:
                self.clipboard_clear()
                self.clipboard_append(code)

        row = ctk.CTkFrame(box, fg_color="transparent")
        row.pack(fill="x", pady=(8, 0))
        self.label(row, "Allow the phone app", 13, color=T.TEXT).pack(side="left")
        ctk.CTkSwitch(row, text="", variable=phone_on, width=44, progress_color=self.accent,
                      command=restart_phone).pack(side="right")
        phone_status.pack(anchor="w", pady=(4, 0))
        row = ctk.CTkFrame(box, fg_color="transparent")
        row.pack(fill="x", pady=(8, 0))
        ctk.CTkButton(row, text="Copy pairing code", height=30, fg_color=T.FIELD, hover_color=T.FIELD_HOVER,
                      font=self.font(11), command=copy_pairing_code).pack(side="left")
        ctk.CTkButton(row, text="New token", height=30, fg_color=T.FIELD, hover_color=T.FIELD_HOVER,
                      font=self.font(11), command=new_phone_token).pack(side="left", padx=(8, 0))
        show_phone()

        section("HOME ASSISTANT", "home-assistant")
        self.label(box, "Sends battery, charging mode, power profile and keyboard state to Home Assistant, and "
                        "lets it change the keyboard. See examples/home-assistant in the repo for the HA side.",
                   11, color=T.TEXT_DIM, wraplength=470, justify="left").pack(anchor="w")
        ha = self.conf["home_assistant"]
        enabled = ctk.BooleanVar(value=ha["enabled"])
        row = ctk.CTkFrame(box, fg_color="transparent")
        row.pack(fill="x", pady=(8, 0))
        self.label(row, "Connect to Home Assistant", 13, color=T.TEXT).pack(side="left")
        ctk.CTkSwitch(row, text="", variable=enabled, width=44, progress_color=self.accent).pack(side="right")
        fields = {}
        for key, text, secret in [("url", "Home Assistant URL (e.g. http://homeassistant.local:8123)", False),
                                  ("token", "Long-lived access token (HA profile → Security)", True),
                                  ("listen", "Listen for commands on (this laptop's IP, e.g. Tailscale; "
                                             "empty = no commands)", False),
                                  ("port", "Command port", False),
                                  ("command_token", "Command token (HA sends it as a Bearer token)", True)]:
            self.label(box, text, 11, color=T.TEXT_DIM).pack(anchor="w", pady=(8, 0))
            e = ctk.CTkEntry(box, height=30, font=(self.FM, 11), show="•" if secret else "")
            e.insert(0, str(ha.get(key, "")))
            e.pack(fill="x")
            fields[key] = e

        def new_token():
            fields["command_token"].delete(0, "end")
            fields["command_token"].insert(0, secrets.token_urlsafe(24))

        btns = ctk.CTkFrame(box, fg_color="transparent")
        btns.pack(fill="x", pady=(8, 0))
        ctk.CTkButton(btns, text="Generate command token", height=30, fg_color=T.FIELD, hover_color=T.FIELD_HOVER,
                      font=self.font(11), command=new_token).pack(side="left")
        ha_status = self.label(box, f"Status: {self.ha.status}", 11, color=T.TEXT_DIM)

        def save_ha():
            values = {"enabled": enabled.get(), **{k: e.get().strip() for k, e in fields.items()}}
            if not self.save_home_assistant(values):
                fields["port"].configure(border_color=T.BAD)
                return
            ha_status.configure(text=f"Saved. Status: {self.ha.status}")
            top.after(3000, lambda: top.winfo_exists() and ha_status.configure(text=f"Status: {self.ha.status}"))

        ctk.CTkButton(btns, text="Save & connect", height=30, fg_color=self.accent, hover_color=self.accent,
                      text_color=self.on_accent, font=self.font(12, "bold"), command=save_ha).pack(side="right")
        ha_status.pack(anchor="w", pady=(8, 4))

        ctk.CTkButton(top, text="Close", width=120, height=32, fg_color=T.FIELD, hover_color=T.FIELD_HOVER,
                      command=top.destroy).pack(pady=14)

    def refresh_update(self):
        """The classic design shows a new version in the status line (and the information window)."""
        if self.update_state:
            self.set_status(self.update_state)
        elif self.update_info:
            self.set_status(f"Update available: {self.update_info['version']} (open the information window)")

    def refresh_structure(self):
        label = getattr(self, "_structure_label", None)
        if not label or not label.winfo_exists():
            return
        s = self.structure_state()
        head = ("Structural support: Senko_Loaf.png is missing. " + s["hint"] if not s["present"]
                else "Structural support: Senko Loaf is holding up a fork (" + s["repo"] + ")" if s["fork"]
                else "Structural support: Senko Loaf is holding the app up")
        body = "Asking GitHub…" if s["busy"] else s["summary"]
        lines = [head, body] + s["details"][:6]
        label.configure(text="\n".join(lines), text_color="#ff8a80" if not s["present"] or (s["checked"] and not s["ok"])
                        else T.TEXT_DIM)
        if s["present"]:
            self._loaf_button.pack_forget()
        elif not self._loaf_button.winfo_ismapped():
            self._loaf_button.pack(side="left", padx=6)

    def show_system_info(self):
        top = self.dialog("System information", "700x680")
        self.label(top, "SYSTEM INFORMATION", 16, "bold", T.TEXT).pack(pady=(20, 4))
        status = self.label(top, "Loading hardware details...", 11, color=self.accent)
        status.pack()
        grid = ctk.CTkFrame(top, fg_color="transparent")
        grid.pack(fill="both", expand=True, padx=36, pady=12)
        grid.grid_columnconfigure(1, weight=1)

        shown = {}

        def render(info):
            if not top.winfo_exists():
                return
            shown.clear()
            shown.update(info)
            for w in grid.winfo_children():
                w.destroy()
            for r, (k, v) in enumerate(sysinfo.display_rows(info)):
                self.label(grid, k, 12, "bold", self.accent, anchor="e").grid(row=r, column=0, sticky="ne",
                                                                             padx=(0, 14), pady=4)
                self.label(grid, v, 12, color="#cccccc", anchor="w", justify="left", wraplength=420).grid(
                    row=r, column=1, sticky="w", pady=4)

        def refresh():
            """While the window is open, read the system again every few seconds and redraw if anything changed."""
            if not top.winfo_exists():
                return
            self.reread_system_info(lambda info: info != shown and render(info))
            top.after(5000, refresh)

        top.after(5000, refresh)
        self.load_system_info(render, lambda: top.winfo_exists() and status.configure(text=""))
        from . import __version__
        info = self.update_info
        text = f"Version {__version__}" + (f"  ·  {info['version']} is available" if info else "")
        self.label(top, self.update_state or text, 12, color=self.accent if info else T.TEXT_DIM).pack(pady=(4, 0))
        # Structural support (loaf.py): is Senko_Loaf.png there, and do the files match the release?
        structure = ctk.CTkFrame(top, fg_color="transparent")
        structure.pack(pady=(10, 0))
        self._structure_label = self.label(structure, "", 11, color=T.TEXT_DIM, wraplength=560, justify="center")
        self._structure_label.pack()
        structure_buttons = ctk.CTkFrame(structure, fg_color="transparent")
        structure_buttons.pack(pady=(6, 0))
        self._loaf_button = ctk.CTkButton(structure_buttons, text="Put Senko_Loaf.png back", width=190, height=28,
                                          fg_color=self.accent, command=self.put_loaf_back)
        ctk.CTkButton(structure_buttons, text="Check against GitHub", width=170, height=28, fg_color=T.FIELD,
                      hover_color=T.FIELD_HOVER, command=self.check_structure).pack(side="left", padx=6)
        self.refresh_structure()
        buttons = ctk.CTkFrame(top, fg_color="transparent")
        buttons.pack(pady=16)
        if info and self.can_self_update():
            ctk.CTkButton(buttons, text=f"Update to {info['version']}", width=160, height=32, fg_color=self.accent,
                          command=lambda: (self.install_update(), top.destroy())).pack(side="left", padx=6)
        elif info:
            ctk.CTkButton(buttons, text="Release page", width=140, height=32, fg_color=self.accent,
                          command=lambda: webbrowser.open(info["url"])).pack(side="left", padx=6)
        else:
            ctk.CTkButton(buttons, text="Check for updates", width=160, height=32, fg_color=T.FIELD,
                          hover_color=T.FIELD_HOVER,
                          command=lambda: self.check_for_update(manual=True)).pack(side="left", padx=6)
        ctk.CTkButton(buttons, text="Report something...", width=160, height=32, fg_color=self.accent,
                      command=lambda: (top.destroy(), self.show_report())).pack(side="left", padx=6)
        ctk.CTkButton(buttons, text="Close", width=120, height=32, fg_color=T.FIELD, hover_color=T.FIELD_HOVER,
                      command=top.destroy).pack(side="left", padx=6)

    # ------------------------------------------------------------------ reports
    def show_report(self):
        """What to report; a per-key keyboard report asks permission, then names the keys one by one."""
        top = self.dialog("Report", "560x470")
        body = ctk.CTkFrame(top, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=28, pady=20)

        def clear():
            for w in body.winfo_children():
                w.destroy()

        def text(t, size=12, color="#cccccc", bold=False):
            self.label(body, t, size, "bold" if bold else "normal", color, anchor="w", justify="left",
                       wraplength=490).pack(fill="x", pady=(0, 10))

        def button(parent, label, command, primary=False):
            return ctk.CTkButton(parent, text=label, height=34, command=command,
                                 fg_color=self.accent if primary else T.FIELD, hover_color=None if primary else T.FIELD_HOVER)

        def choose():
            clear()
            text("WHAT WOULD YOU LIKE TO REPORT?", 15, T.TEXT, True)
            text("Reports go to the project's GitHub page; nothing is sent until you submit it there.")
            button(body, "A problem (opens GitHub with this laptop's details filled in)",
                   lambda: (self.report_issue("problem"), top.destroy())).pack(fill="x", pady=4)
            button(body, "An idea", lambda: (self.report_issue("idea"), top.destroy())).pack(fill="x", pady=4)
            if self.lighting_kind == "spectrum":
                per_key = button(body, "My per-key keyboard (to help add per-key colours)", permission)
            elif self.lighting_kind == "rgb4":
                per_key = button(body, "My keyboard's lighting (this 4-zone keyboard is already supported)", permission)
                per_key.configure(state="disabled")
            elif self.lighting_kind == "lamparray":
                per_key = button(body, "My keyboard's lighting (lists the lamps, to check the zones line up)", permission)
            else:                               # unknown RGB chips report their devices
                per_key = button(body, "My keyboard's lighting (colours the app can't change yet, such as 24 zones)",
                                 permission)
            per_key.pack(fill="x", pady=4)

        def permission():
            clear()
            per_key = self.lighting_kind == "spectrum"
            text("PER-KEY KEYBOARD REPORT" if per_key else "KEYBOARD LIGHTING REPORT", 15, T.TEXT, True)
            text("With your permission, Legion Control will:\n" + (
                 "• read your laptop's model and what the keyboard chip reports (its key grid and saved effects)\n"
                 "• then light one key at a time in white so you can type what is printed on it; your lighting is put "
                 "back afterwards, and you can stop at any time and carry on later\n" if per_key else
                 "• read your laptop's model and list its HID and USB devices (ids, names and report layout), to see "
                 "which chip drives the keyboard lighting; nothing is written to the keyboard\n") +
                 "• save it to ~/legion-keyboard-report.json and copy it, ready to paste into the GitHub form\n\n"
                 "No user name, host name or anything personal is included, and nothing is sent until you submit the form.")
            row = ctk.CTkFrame(body, fg_color="transparent")
            row.pack(fill="x", pady=8)
            button(row, "Cancel", top.destroy).pack(side="left")
            if per_key:
                button(row, "Allow and start", lambda: show(self.report_start(True)), True).pack(side="right")
                button(row, "Only read", lambda: show(self.report_start(False))).pack(side="right", padx=8)
            else:
                button(row, "Allow and read", lambda: show(self.report_start(False)), True).pack(side="right")

        def show(state):
            clear()
            if state["step"] == "naming":
                text("WHICH KEY IS WHITE?", 15, T.TEXT, True)
                text("One light on the keyboard is white and the rest are dim blue. Type what is printed on the white "
                     "key (Esc, F1, A, Space, Numpad 7 ...) and press Enter. Skip it if nothing is lit.")
                text(f"Light {state['index']} of {state['total']}  (code {state['code']})", 12, self.accent, True)
                entry = ctk.CTkEntry(body, height=36)
                entry.pack(fill="x", pady=(0, 10))
                entry.focus_set()
                entry.bind("<Return>", lambda e: show(self.report_answer(entry.get())))
                row = ctk.CTkFrame(body, fg_color="transparent")
                row.pack(fill="x")
                back = button(row, "Back", lambda: show(self.report_back()))
                back.pack(side="left")
                if state["index"] <= 1:
                    back.configure(state="disabled")
                button(row, "Skip", lambda: show(self.report_answer(""))).pack(side="left", padx=8)
                button(row, "Finish for now", finish).pack(side="right")
            else:
                copy(self.report_finish())
                text("REPORT READY", 15, T.TEXT, True)
                if self.lighting_kind == "lamparray":
                    text("The report lists the keyboard's lamps and the laptop's lighting devices; it is saved to "
                         f"{state['file']} and copied, so you can paste it into the form.")
                elif self.lighting_kind != "spectrum":
                    text("Legion Control can't change this keyboard's colours yet. The report lists the laptop's "
                         f"lighting devices; it is saved to {state['file']} and copied, so you can paste it into the form.")
                else:
                    text(f"{state['named']} of {state['keys']} lights named. The report is saved to {state['file']} and "
                         "copied, so you can paste it into the form." if state.get("found") else
                         "The keyboard chip didn't answer, so only the laptop details were saved. Sending it still helps.")
                    text("Your keyboard lighting is back to normal. Run the report again any time to name the rest.")
                row = ctk.CTkFrame(body, fg_color="transparent")
                row.pack(fill="x", pady=8)
                button(row, "Close", top.destroy).pack(side="left")
                button(row, "Open the GitHub form", lambda: self.open_url(kr.ISSUE_URL), True).pack(side="right")

        def copy(report_text):
            self.clipboard_clear()
            self.clipboard_append(report_text)

        def finish():
            self.report_finish()
            show(self.report_state())

        def closing():
            self.report_finish()                # puts the lighting back if naming was still going
            top.destroy()

        top.protocol("WM_DELETE_WINDOW", closing)
        choose()

    # ------------------------------------------------------------------ tray & single instance
    def hide_to_tray(self):
        self.save_now()
        self.withdraw()

    def show_window(self, *_args):
        self.after(0, lambda: (self.deiconify(), self.lift(), self.focus_force()))

    def quit_app(self, *_args):
        self.after(0, self._quit)  # the tray menu runs on its own thread

    def _quit(self):
        self.shutdown()
        self.destroy()

    def stop_tray(self):
        if getattr(self, "tray", None):
            self.tray.stop()

    def use_new_design(self):
        if not launch.expressive_available():
            self.design_var.set(False)
            self.set_status("The new design needs PySide6 and materialyoucolor (requirements-expressive.txt)")
            return
        self.after(250, lambda: self.switch_design("expressive"))  # the switch finishes moving first

    def refresh_logo(self, force=True):
        """Redraw the logo in the header, the tray and the window icon in the current colour."""
        color = self.logo_color()
        if not force and color == self._logo_color:
            return
        self._logo_color = color
        art = logo_art.render(color, 76)
        self.logo.configure(image=ctk.CTkImage(light_image=art, dark_image=art, size=(38, 38)))
        if getattr(self, "tray", None):
            self.tray.icon = logo_art.render(color, 64)
        try:
            from PIL import ImageTk
            self._window_icon = ImageTk.PhotoImage(logo_art.render(color, 128))
            self.iconphoto(True, self._window_icon)
        except (ImportError, Exception) as e:   # a window icon is optional: the desktop entry still has one
            log.debug("Window icon not set: %s", e)

    def setup_tray(self):
        menu = (pystray.MenuItem("Show Legion Control", self.show_window, default=True),
                pystray.MenuItem("Exit", self.quit_app))
        self.tray = pystray.Icon("legioncontrol", logo_art.render(self.logo_color(), 64), "Legion Control", menu)
        threading.Thread(target=self.tray.run, daemon=True).start()
