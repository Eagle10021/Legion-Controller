# Legion Control

Keyboard lighting, battery and charging control for Lenovo Legion laptops with a 4-zone RGB keyboard, for Linux. Built and tested on a **Legion 5 15ACH6H (Gen 6)** with KDE Plasma on Wayland; GNOME works too.

![Legion Control in the Material 3 Expressive design](images/preview.png)

## Two designs

Legion Control has two looks with the same features, settings and profiles. Switch between them with the toggle in the header; the app restarts into the other one and remembers the choice.

| **Material 3 Expressive** (new) | **Classic** (default) |
| :--- | :--- |
| Qt Quick window with Material You colours that follow your wallpaper, or one of the themes. Light, dark or following the system. | The original dark CustomTkinter window with theme accents. |
| Switch it off with the **Expressive** toggle. | Switch to the new one with the **New design** toggle. |
| ![Expressive design, light](images/expressive-light.png) | ![Classic design](images/classic.png) |

The Expressive design groups everything into four pages (Lighting, Power, Settings and System), with shape-morphing buttons, spring animations, a wavy charging bar and a floating toolbar. It also adds power profile buttons (Quiet, Balanced, Performance) on the Power page.

![Expressive design, Power page](images/expressive-power.png)

## Features

**Lighting**
* **Hardware effects:** Static, Breath, Wave (with direction) and Hue, run by the keyboard's own controller.
* **Software effects:** Police, Scanner, Heartbeat, Fire, Soft Wave and a **Battery gauge** that turns the keyboard into a charge meter (blinks red when low, calm red while charging).
* **Per-zone colours:** click a zone on the keyboard drawing to edit it alone, or click outside the keys to edit all four at once. Each zone has its own on/off button.
* **Colour tools:** saturation/value square and hue bar, hex and RGB fields, 8 presets, 12 recent colours, and a Z1 → Z4 gradient.
* **Live preview** sends every change straight to the keyboard; otherwise press **Apply**.
* **Profiles:** save, switch, import and export lighting setups as JSON.

**Battery and power**
* Charge, condition (capacity vs. design), wattage, time estimate and the current power profile (Fn+Q).
* **Charging mode:** Normal, **Conservation** (holds the battery around 60-80 % for a longer life) and **Rapid Charge** where the kernel supports it.

**App**
* Seven themes: Miku, Teto, Neru, Phrolova, Shorekeeper, Encore and MaoMao. The Expressive design builds a full Material colour scheme from any of them, adds **Piggy Pink** and **Pinky Promise**, and defaults to **Material You** (your desktop's accent colour).
* Lives in the system tray when closed, so software effects keep running; launching it again brings the window back.
* Optional **Home Assistant** link (see below).

## Install

Needs Python 3.10+, Tk, and on GNOME the AppIndicator extension for the tray icon.

```bash
git clone https://github.com/Eagle10021/Legion-Controller.git
cd Legion-Controller
./run.sh            # first run creates a venv and installs requirements.txt
```

### Material 3 Expressive design (optional)

It needs PySide6 (Qt 6.9 or newer) and materialyoucolor. Without them the app runs in the classic design.

```bash
# Into the app's venv (run ./run.sh once first)
venv/bin/pip install -r requirements-expressive.txt

# On Arch, PySide6 can come from the repositories instead (the venv sees system packages)
sudo pacman -S pyside6 && venv/bin/pip install materialyoucolor
```

Then turn on **New design** in the header. Material You colours are read from KDE (`kdeglobals`); on other desktops the Material You choice uses the default theme's colour, and the named themes work as usual.

`./run.sh --classic` or `./run.sh --expressive` uses that design for one start, whatever is saved. If the new window can't load, the app opens the classic one and says so.

### USB access (required)

The lighting controller is a USB device, and Linux only lets root write to it by default. Add a udev rule once:

```bash
lsusb | grep -i "Integrated Technology Express"   # note the ID after 048d:, usually c965
echo 'SUBSYSTEM=="usb", ATTR{idVendor}=="048d", ATTR{idProduct}=="c965", MODE="0666"' \
  | sudo tee /etc/udev/rules.d/99-kblight.rules
sudo udevadm control --reload-rules && sudo udevadm trigger
```

If your `lsusb` shows a different product ID, use it in the rule and in `LedController.PRODUCT` (`legion_control/hardware.py`).

### App menu entry

```bash
./install-kde.sh    # KDE Plasma
./install.sh        # GNOME
```

These create a `.desktop` file pointing at this folder; run them again if you move it. `./run.sh --hidden` starts straight to the tray (handy for autostart).

### Charging mode permissions

Conservation, Rapid Charge and the power profile (Fn+Q) are files under `/sys`, writable only by root, so changing them shows a password prompt (one per change). To skip the prompt, install the optional udev rule, which lets the `power` group write them (check `id -nG`; edit the group in the file if you're not in `power`):

```bash
sudo install -m 644 extras/99-legion-control-power.rules /etc/udev/rules.d/
sudo udevadm control --reload && sudo udevadm trigger --subsystem-match=platform --action=add
sudo udevadm trigger --subsystem-match=power_supply --action=change
```

On newer kernels (7.3, for one) the charging modes are the battery's `charge_types` (`Fast`, `Standard`, `Long_Life`), and all three are shown. Older kernels use `ideapad_acpi`'s `conservation_mode`; there Rapid Charge needs the kernel's `rapid_charge` file or the `acpi_call` module, and without either only Normal and Conservation are shown.

## Home Assistant

Legion Control can report to [Home Assistant](https://www.home-assistant.io) and take commands from it, so automations (or a voice assistant) can change the keyboard.

1. **In the app:** Settings (gear, or the Settings page) → Home Assistant. Enter your HA URL and a long-lived access token (HA: your profile → Security). For commands, also set the address HA should reach this laptop on (a Tailscale IP works well), press **Generate command token**, then **Save & connect**. Changes apply immediately; the button in the bottom bar shows the connection.
2. **In Home Assistant:** copy [`examples/home-assistant/legion_control.yaml`](examples/home-assistant/legion_control.yaml) into `config/packages/`, put the laptop's address in it, and add the command token to `secrets.yaml`. The file explains each step.

The app then keeps three entities up to date: `sensor.legion_battery` (% with charge mode, wattage, condition), `sensor.legion_keyboard` (effect, colours, brightness, profile) and `sensor.legion_power_profile`. The example package adds scripts for one colour, a colour per zone, effect, brightness, speed, lighting profile, **charging mode** and **power profile**; their descriptions are written so an Assist/LLM agent picks the right one (and can combine several in one request). Charging mode and power profile need the udev rule above, or the laptop shows a password prompt.

Commands are plain HTTP, so anything can send them:

```bash
curl -X POST http://LAPTOP:47125/keyboard -H "Authorization: Bearer TOKEN" \
     -d '{"color": "#39c5bb"}'
# also: {"colors": ["#ff0000", "#ff8800", "#ffff00", "#00ff00"]}, {"effect": "breath", "speed": 3},
#       {"brightness": "Off"}, {"profile": "Night"}, {"charge_mode": "conservation"}, {"power_profile": "quiet"}
```

## Phone app

[Longarm](https://github.com/Eagle10021/Longarm) controls the keyboard, screen brightness, volume, power profile and charging from Android, over Tailscale or the home network. Turn it on in **Settings → Longarm (phone app)**. The app finds the laptop, shows a code, and this app asks you to approve it.

To switch local AI engines from the phone, add `ai_engines` to the `phone` section of the settings file (see Longarm's README). On a firewall-protected home network, allow TCP 47126 and UDP 47127.

## Settings and files

* Settings and profiles: `~/.config/legion-control/config.json` (private, `0600`, since it can hold the HA token). An old `config.json` next to the script is migrated on first start.
* System info cache: `~/.cache/legion-control/`.
* Run with `--verbose` to see what's happening (USB errors, HA commands) in the terminal.

## Project layout

| Path | What's in it |
| :--- | :--- |
| `Legion_KBLight.py` | Launcher (kept under the old name so existing shortcuts work) |
| `legion_control/controller.py` | Everything the app does, shared by both designs: lighting, loops, profiles, links, settings |
| `legion_control/app.py` | The classic window: layout, events and dialogs |
| `legion_control/expressive/` | The Material 3 Expressive design: `app.py` (host and tray), `scheme.py` (Material colours), `qml/` (pages and components) |
| `legion_control/launch.py` | Chooses the design and restarts into the other one |
| `legion_control/hardware.py` | USB packets for the ITE 8295 lighting chip; charging mode through `ideapad_acpi` |
| `legion_control/effects.py` | Software effects, frame by frame |
| `legion_control/battery.py` | Battery readings from `/sys/class/power_supply` |
| `legion_control/widgets.py` | Classic design's keyboard drawing, colour picker and icons |
| `legion_control/keyboard_layout.py` | Key positions and zones of the keyboard drawing |
| `legion_control/themes.py` | Themes and colour presets: one line each |
| `legion_control/ha_link.py` | Home Assistant push and command server |
| `legion_control/settings.py` | Config file, defaults and migration |
| `legion_control/assets/` | Icon font (a subset of Material Design Icons) and the Expressive design's text font |
| `tools/make_icon_font.py` | Rebuilds the icon font: `python3 tools/make_icon_font.py new-icon-name` |
| `tools/make_ui_font.py` | Rebuilds the text font |
| `examples/home-assistant/` | Home Assistant package |
| `extras/` | Optional udev rule for password-free charging mode and power profile changes |
| `l5p-kbl/` | Reference implementation the USB code is based on |

**Other models:** the keyboard drawing in `keyboard_layout.py` (`_legion5_gen6_keys`) is measured from the Legion 5 Gen 6 keyboard. The lighting works on any 4-zone Legion with the same controller; if your layout differs, the key rectangles and `_ZONE_SPLITS` are the only things to change.

## Credits

* USB protocol from the [l5p-kbl](https://github.com/imShara/l5p-kbl) reverse-engineering work by Shara and Drakanio.
* Expressive design text: [Google Sans Flex](https://fonts.google.com/specimen/Google+Sans+Flex), subset and renamed "Legion Sans" (SIL Open Font License, see `legion_control/assets/LegionSans-OFL.txt`).
* Material colour schemes: [materialyoucolor](https://github.com/T-Dynamos/materialyoucolor-python).
* Icons: [Material Design Icons](https://pictogrammers.com/library/mdi/) by Pictogrammers (Pictogrammers Free License, see `legion_control/assets/MDI-LICENSE.txt`).
* App logo: original artwork, `images/logo.svg` (editable; `images/logo.png` is the PNG). The app redraws it in the desktop accent colour (`legion_control/logo.py`). Not affiliated with or endorsed by Lenovo; "Legion" is a Lenovo trademark used only to name the supported laptops.

## License

MIT, see [LICENSE](LICENSE).
