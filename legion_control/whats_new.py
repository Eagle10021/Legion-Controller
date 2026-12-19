"""The "What's new" sheet shown once after an update: a short list of highlights per version (the full list is
CHANGELOG.md). A version without highlights shows nothing."""
from . import __version__

HIGHLIGHTS = {
    "4.0.0": [
        ("view-column", "Edit zones",
         "Zone RGB keyboards (like the 24-strip Legion 5 15IRX10) can be split into zones of any size: "
         "Lighting → Edit zones."),
        ("snowflake", "Seasonal themes",
         "Christmas in December and Halloween in October: festive app colours, snow or embers and a keyboard "
         "effect for the season. Your keyboard colours are left alone. Switch it off in Settings."),
        ("lightbulb-off-outline", "True off",
         "Off switches the keyboard off in the firmware, like Fn+Space, and the app can now turn it back on after "
         "Fn+Space."),
        ("weather-night", "After waking from sleep",
         "The keyboard lighting is sent again on wake-up, and automations can run then too."),
        ("clock-outline", "Automation log",
         "~/.cache/legion-control/automations.log shows what each automation saw and did."),
        ("palette", "One design",
         "The classic window is gone: keeping two designs in step was too much upkeep, so everything is now built "
         "once, in Material 3 Expressive."),
    ],
}


def pending(conf, had_config):
    """Highlights to show now, or None. Fresh installs see nothing; the version is remembered either way."""
    seen = conf.get("seen_version")
    conf["seen_version"] = __version__
    if not had_config or seen == __version__:
        return None
    items = HIGHLIGHTS.get(__version__)
    return [{"icon": i, "title": t, "text": x} for i, t, x in items] if items else None
