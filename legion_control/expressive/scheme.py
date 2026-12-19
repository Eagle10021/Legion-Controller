"""Material You colour schemes: every colour role of the Expressive design, generated from one seed colour."""
from materialyoucolor.dynamiccolor.material_dynamic_colors import MaterialDynamicColors
from materialyoucolor.hct import Hct
from materialyoucolor.scheme.scheme_fidelity import SchemeFidelity
from materialyoucolor.scheme.scheme_tonal_spot import SchemeTonalSpot

from .. import attention
from .. import themes as T

MATERIAL_YOU = "Material You"
# Seed colours of the named themes; the two pale pinks exist only in this design.
SEEDS = {name: theme["accent"].lstrip("#") for name, theme in T.THEMES.items()}
SEEDS.update({"Piggy Pink": "fddde6", "Pinky Promise": "f5d1cf"})
THEME_NAMES = [MATERIAL_YOU, *SEEDS]
MODES = ["System", "Light", "Dark"]

ROLES = """primary onPrimary primaryContainer onPrimaryContainer secondary onSecondary secondaryContainer
onSecondaryContainer tertiary onTertiary tertiaryContainer onTertiaryContainer error onError errorContainer
onErrorContainer surface onSurface onSurfaceVariant surfaceContainerLowest surfaceContainerLow surfaceContainer
surfaceContainerHigh surfaceContainerHighest outline outlineVariant inverseSurface inverseOnSurface
inversePrimary""".split()


def seed_for(theme):
    """(seed 'rrggbb', faithful) for a theme name. Material You takes the desktop accent, with the default theme's
    colour where the desktop has none. A faithful scheme keeps a theme's own colour; the pale pinks and Material You
    are softened the way Android does it."""
    if theme == MATERIAL_YOU:
        return attention.desktop_accent() or SEEDS[T.DEFAULT_THEME], False
    return SEEDS.get(theme, SEEDS[T.DEFAULT_THEME]), theme not in ("Piggy Pink", "Pinky Promise")


def qml_name(role):
    """The name a role has in QML, where "onX" would read as a signal handler: onSurface -> surfaceText."""
    if role.startswith("on") and role[2:3].isupper():
        return role[2].lower() + role[3:] + "Text"
    return role


def build(seed, dark, faithful=False, tertiary=None):
    """{role: '#rrggbb'} for a seed colour. tertiary: a second seed whose primary colours become the tertiary
    roles (the seasonal themes pair two colours, such as red with evergreen)."""
    scheme = (SchemeFidelity if faithful else SchemeTonalSpot)(Hct.from_int(0xFF000000 | int(seed, 16)), dark, 0.0)
    colors = MaterialDynamicColors()
    out = {role: "#%06x" % (getattr(colors, role).get_hct(scheme).to_int() & 0xFFFFFF) for role in ROLES}
    if tertiary:
        second = build(tertiary, dark, faithful)
        for role in ("tertiary", "onTertiary", "tertiaryContainer", "onTertiaryContainer"):
            out[role] = second[role.replace("Tertiary", "Primary").replace("tertiary", "primary")]
    return out
