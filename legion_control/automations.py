"""
Automations, like Lenovo Legion Toolkit's: when something happens (charger plugged in or out, lid opened or
closed, a time of day, the app starting), run a list of steps (power profile, charging mode, lighting profile
or keyboard off, built-in screen refresh rate, a firmware switch, the microphone).

A rule is stored in settings as:
    {"id": "a1b2c3", "name": "", "enabled": true,
     "trigger": {"type": "ac_on" | "ac_off" | "lid_open" | "lid_close" | "time" | "startup",
                 "time": "23:00", "days": [0, 1, 2, 3, 4, 5, 6]},      # time and days only for "time"; 0 = Monday
     "steps": [{"type": "power_profile", "value": "performance"},
               {"type": "charge_mode", "value": "Conservation Mode"},
               {"type": "lighting", "value": "<profile name>" or "off"},
               {"type": "refresh_rate", "value": 165},
               {"type": "toggle", "key": "usb_charging", "value": true},
               {"type": "mic", "value": true}]}                         # true = muted
"""
import json
import logging
import os
import secrets
import time

from . import devices

log = logging.getLogger(__name__)

TRIGGERS = [
    ("ac_on", "Charger plugged in", "power-plug"),
    ("ac_off", "Charger unplugged", "power-plug-off"),
    ("lid_open", "Lid opened", "laptop"),
    ("lid_close", "Lid closed", "laptop-off"),
    ("time", "At a time of day", "clock-outline"),
    ("startup", "When Legion Control starts", "play-circle-outline"),
    ("resume", "After waking from sleep", "weather-night"),
]
TRIGGER_LABELS = {key: label for key, label, _icon in TRIGGERS}
STEP_TYPES = [
    ("power_profile", "Power profile"),
    ("charge_mode", "Charging mode"),
    ("lighting", "Keyboard lighting"),
    ("refresh_rate", "Screen refresh rate"),
    ("toggle", "Switch"),
    ("mic", "Microphone"),
]
DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
PROFILE_NAMES = {"low-power": "Quiet", "balanced": "Balanced", "performance": "Performance", "custom": "Custom"}


def new_rule(trigger="ac_on"):
    return {"id": secrets.token_hex(4), "name": "", "enabled": True,
            "trigger": {"type": trigger, "time": "22:00", "days": list(range(7))}, "steps": []}


def describe_trigger(trigger):
    kind = trigger.get("type")
    if kind == "time":
        days = sorted(trigger.get("days") or [])
        when = ("every day" if len(days) == 7 else "weekdays" if days == [0, 1, 2, 3, 4]
                else "weekends" if days == [5, 6] else ", ".join(DAY_NAMES[d] for d in days) or "never")
        return f"At {trigger.get('time', '00:00')}, {when}"
    return TRIGGER_LABELS.get(kind, kind or "?")


def describe_step(step):
    kind, value = step.get("type"), step.get("value")
    if kind == "power_profile":
        return f"Power profile: {PROFILE_NAMES.get(value, value)}"
    if kind == "charge_mode":
        return f"Charging: {value}"
    if kind == "lighting":
        return "Keyboard off" if value == "off" else f"Lighting: {value}"
    if kind == "refresh_rate":
        return f"Built-in screen: {value} Hz"
    if kind == "toggle":
        label = next((t[1] for t in devices.TOGGLES if t[0] == step.get("key")), step.get("key"))
        return f"{label}: {'on' if value else 'off'}"
    if kind == "mic":
        return "Microphone muted" if value else "Microphone on"
    return kind or "?"


def describe_rule(rule):
    steps = rule.get("steps") or []
    return " · ".join(describe_step(s) for s in steps) if steps else "No steps yet"


class Watcher:
    """Polled every two seconds; returns the triggers that fired since the last poll.

    The charger triggers compare the charger with the state the last charger automation was run for, which is
    kept in a small state file ({"ac": true, "rules": ["<rule id>", ...], "at": <unix time>}). So a change made
    while the laptop was off or the app was closed (shut down on battery, plugged in, started up) still runs
    the matching rule when the app starts, and nothing re-runs when the state has not changed.
    """

    RESUME_GAP = 20  # seconds without a poll means the laptop was asleep

    def __init__(self, state_path=None):
        self.state_path = state_path
        self.state = self._load()
        self.lid = devices.lid_open()
        self.last_poll = time.time()
        self.last_minute = time.strftime("%H:%M")
        self.started = False

    def _load(self):
        if not self.state_path:
            return {}
        try:
            with open(self.state_path) as f:
                data = json.load(f)
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def applied(self, ac, rule_ids):
        """Records that the charger automations for this state ran (rule_ids may be empty: none matched)."""
        self.state = {"ac": ac, "rules": list(rule_ids), "at": int(time.time())}
        if not self.state_path:
            return
        try:
            tmp = self.state_path + ".tmp"
            with open(tmp, "w") as f:
                json.dump(self.state, f)
            os.replace(tmp, self.state_path)
        except OSError:
            log.exception("Could not save the automation state")

    def poll(self):
        fired = []
        now = time.time()
        first = not self.started
        if first:
            self.started = True
            fired.append(("startup", None))
        resumed = not first and now - self.last_poll > self.RESUME_GAP
        self.last_poll = now
        if resumed:
            fired.append(("resume", None))

        ac = devices.ac_online()
        if ac is not None and ac != self.state.get("ac"):
            fired.append(("ac_on" if ac else "ac_off", ac))

        lid = devices.lid_open()
        # Closing the lid usually suspends before a poll sees it, so waking with the lid open counts as opening it
        if lid is not None and ((self.lid is False and lid) or (resumed and lid)):
            fired.append(("lid_open", None))
        elif lid is False and self.lid:
            fired.append(("lid_close", None))
        self.lid = lid

        minute = time.strftime("%H:%M")
        if minute != self.last_minute:
            self.last_minute = minute
            fired.append(("time", (minute, time.localtime().tm_wday)))
        return fired


def matches(rule, kind, detail):
    trigger = rule.get("trigger") or {}
    if not rule.get("enabled", True) or trigger.get("type") != kind:
        return False
    if kind == "time":
        minute, weekday = detail
        return trigger.get("time") == minute and weekday in (trigger.get("days") or [])
    return True
