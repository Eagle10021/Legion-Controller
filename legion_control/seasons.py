"""Seasonal themes: Christmas in December and Halloween in October (app colours, decoration, keyboard effect)."""
import datetime

SEASONS = {
    12: {"key": "christmas", "name": "Christmas", "seed": "c62828", "tertiary": "2e7d32", "icon": "snowflake",
         "decoration": "snow", "effect": "Christmas Lights", "greeting": "Merry Christmas", "days": (24, 25, 26)},
    10: {"key": "halloween", "name": "Halloween", "seed": "ef6c00", "tertiary": "7b1fa2", "icon": "halloween",
         "decoration": "embers", "effect": "Candle Flicker", "greeting": "Happy Halloween", "days": (31,)},
}


def current(today=None):
    """The season for a date (default today), with "greeting" set only on its days; None outside the seasons."""
    today = today or datetime.date.today()
    season = SEASONS.get(today.month)
    if not season:
        return None
    return dict(season, greeting=season["greeting"] if today.day in season["days"] else "")
