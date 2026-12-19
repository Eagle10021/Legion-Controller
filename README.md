# Legion Control

Keyboard lighting, battery, charging and laptop controls for Lenovo Legion laptops on Linux, with automations and a dashboard like Lenovo Legion Toolkit's. It detects the model and keyboard (4-zone RGB, per-key RGB or white) and only shows what the laptop has. Built and tested on a **Legion 5 15ACH6H (Gen 6)** with KDE Plasma on Wayland; GNOME works too.

**Website and install guide: [legion.01blue.org](https://legion.01blue.org)**

![Legion Control, Lighting page](images/preview.png)

## Contents

* [The window](#the-window) · [Features](#features)
* [Install](#install)
  1. [Get the app and run it](#install)
  2. [Window packages](#window-packages)
  3. [Lighting access](#lighting-access-required) (required for the keyboard)
  4. [Charging and switch permissions](#charging-mode-permissions) (optional, skips password prompts)
  5. [LenovoLegionLinux module](#lenovolegionlinux-module-optional) (optional, adds the extra switches and fan sensors)
  6. [App menu entry](#app-menu-entry)
* [Supported laptops](#supported-laptops) · [Per-key keyboard reports](#have-a-per-key-keyboard-send-in-a-report) · [Is my copy the real one?](#is-my-copy-the-real-one)
* [Reporting problems and ideas](#reporting-problems-and-ideas) · [Home Assistant](#home-assistant) · [Phone app](#phone-app) · [Settings and files](#settings-and-files)
* [Project layout](#project-layout) · [Credits](#credits) · [License](#license)

## The window

Legion Control is a Qt Quick window in Material 3 Expressive, with Material You colours that follow your wallpaper, or one of the themes. Light, dark or following the system.

![Legion Control, light](images/expressive-light.png)

The app groups everything into six pages (Home, Lighting, Power, Automations, Settings and System), with shape-morphing buttons, spring animations, a wavy charging bar and a floating toolbar. The Power page has buttons for the power profile (Quiet, Balanced, Performance).

![Power page](images/expressive-power.png)

## Features

**Lighting**
* **Hardware effects:** Static, Breath, Wave (with direction) and Hue, run by the keyboard's own controller.
* **Software effects:** Police, Scanner, Heartbeat, Fire, Soft Wave and a **Battery gauge** that turns the keyboard into a charge meter (blinks red when low, calm red while charging).
* **Per-zone colours:** click a zone on the keyboard drawing to edit it alone, or click outside the keys to edit them all at once. Each zone has its own on/off button.
* **Edit zones** (24-strip Dynamic Lighting keyboards): group the light strips into zones of any size, or pick 4, 6, 8, 12 or one per strip.
* **Off** switches the backlight off in the firmware, the way Fn+Space does, and choosing any lighting turns it back on.
* **Colour tools:** saturation/value square and hue bar, hex and RGB fields, 8 presets, 12 recent colours, and a Z1 → Z4 gradient.
* **Live preview** sends every change straight to the keyboard; otherwise press **Apply**.
* **Profiles:** save, switch, import and export lighting setups as JSON.

![Edit zones on a 24-strip keyboard, split into eight zones](images/zone-editor.png)

*Edit zones on a 24-strip Dynamic Lighting keyboard (rendered with a simulated keyboard).*

**Battery and power**
* Charge, condition (capacity vs. design), wattage, time estimate and the current power profile (Fn+Q).
* **Charging mode:** Normal, **Conservation** (stops charging at the limit your laptop's firmware sets, about 60 % on a Legion 5 Gen 6, for a longer life; where the firmware lets you choose that limit, a **Charge limit** menu appears) and **Rapid Charge** where the kernel supports it.

**Laptop and display** (the switches Lenovo Legion Toolkit has on Windows)
* **Always-on USB** (charge devices while the laptop sleeps or is off) and **Fn Lock**, where the kernel's `ideapad_acpi` offers them. (There is no camera switch: it fought the laptop's own camera key.)
* **Microphone** mute: the default mic selected at that moment. If that is a virtual mic such as a soundboard's, it is the real mic feeding it, so it always matches the keyboard's mic key. Also the built-in screen's **refresh rate** (60 / 165 Hz on the 15ACH6H) and **turn off the screens** (KDE Plasma).

**Home page**
* Laid out like Lenovo Legion Toolkit's dashboard: CPU (APU on AMD, with the whole chip's power and the integrated GPU) and GPU sensors in matching cards, then **Power** (power mode, battery mode, Always-on USB), **Graphics** (Hybrid mode, discrete GPU state), **Display** (refresh rate, resolution, scale, overdrive, screens off) and **Other** (microphone, touchpad, Fn Lock, Windows key). **Edit dashboard** hides, moves and adds items.

![Home page](images/expressive-home.png)

**Automations**
* Like Legion Toolkit's: when the **charger is plugged in or unplugged**, the **lid opens or closes**, **after waking from sleep**, at a **time of day** (chosen days) or when the app starts, run a list of steps: power profile, charging mode, a lighting profile or keyboard off, refresh rate, a laptop switch, or the microphone. The charger rules also catch up when the app starts: if the charger was plugged in or out while the laptop was off, the matching rule runs.
* Each one can be switched off, run by hand or edited on the Automations page. They run while the app is open, including from the tray. Each event and what it did is logged in `~/.cache/legion-control/automations.log`.

![Automations page](images/expressive-automations.png)

**App**
* Seven themes: Miku, Teto, Neru, Phrolova, Shorekeeper, Encore and MaoMao. Each builds a full Material colour scheme; there are also **Piggy Pink** and **Pinky Promise**, and defaults to **Material You** (your desktop's accent colour).
* Lives in the system tray when closed, so software effects keep running; launching it again brings the window back.
* **Seasonal themes:** Christmas in December and Halloween in October, with a badge, falling snow or rising embers and an offered keyboard effect. Your keyboard is left as it is unless you pick that effect. Settings turns it off.
* **What's new** is shown once after an update, and updates install from inside the app.
* Optional **Home Assistant** link (see below).
* Click the logo and it hops. Some old codes still work here, too. Up, up…

## Install

Needs Python 3.10+, and on GNOME the AppIndicator extension for the tray icon. One command installs the latest release:

```bash
curl -fsSL https://raw.githubusercontent.com/Eagle10021/Legion-Controller/main/install-online.sh | bash
```

It goes into `~/.local/share/legion-control` with its own Python environment, a `legion-control` launcher, an app menu entry and autostart (in the tray). Option: `--no-autostart` skips autostart. Run it again to reinstall.

**Updates:** the app checks GitHub Releases shortly after it starts and twice a day (switch this off under System → Updates). When there's a new version you get one desktop notification and an **Update** button; it downloads the release, installs any new packages, switches to it and restarts. Your settings and stats are kept, and the previous version stays installed as a fallback.

Running from a git checkout instead (`git clone …`, then `./run.sh`) works too, but that copy only tells you about updates; it doesn't install them.

The app installs its own Python packages, but not system pieces: those need root, so they are steps below. In short:

| Step | Needed for | Without it |
| :--- | :--- | :--- |
| [Lighting access](#lighting-access-required) | Keyboard lighting | The keyboard can't be controlled |
| [Charging and switch permissions](#charging-mode-permissions) | Charging modes, power modes, laptop switches | A password prompt on each change |
| [LenovoLegionLinux module](#lenovolegionlinux-module-optional) (and its Fn-key rule) | Touchpad, Windows key, overdrive, full-speed fans, Hybrid mode, fan and EC temperature sensors | Those items are hidden |
| [App menu entry](#app-menu-entry) | Starting from the app menu | Start it with `./run.sh` |

System → Information shows the detected model, keyboard and whether the module is loaded.

### Window packages

The window needs PySide6 (Qt 6.9 or newer) and materialyoucolor; `run.sh` and the installer install them with the rest of `requirements.txt`. On Arch, PySide6 can come from the repositories instead (the venv sees system packages): `sudo pacman -S pyside6`. Material You colours are read from KDE (`kdeglobals`); on other desktops the Material You choice uses the default theme's colour, and the named themes work as usual.

### Lighting access (required)

The lighting chip is a USB device, and Linux only lets root write to it by default. Install the udev rule once; it covers every Legion lighting chip (ITE `048d:c9xx`), 4-zone and per-key:

```bash
sudo install -m 644 extras/99-legion-control-lighting.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules && sudo udevadm trigger
```

## Supported laptops

The app reads the model from the firmware (for example *Legion 5 Gen 6, 15ACH6H, machine type 82JU*) and finds the keyboard the same way Lenovo Legion Toolkit does, then only shows what that laptop has:

* **4-zone RGB** keyboards (most Legion 5 and 5 Pro, LOQ and IdeaPad Gaming): everything on the Lighting page.
* **Per-key RGB** ("Spectrum") keyboards (Legion 7 and 7i, Legion 5 Pro and Pro 7 from Gen 7 on, among others): the same Lighting page, with the four zones as four column bands of the keyboard. Plain colours and the app's own effects are sent as live colours, so the keyboard's memory is only written when a firmware effect changes. Per-key painting of single keys is not offered yet. *Built from Lenovo Legion Toolkit's protocol and tested against a simulated chip; reports from real per-key keyboards are welcome.*
* **White backlight:** Off, Low and High, through UPower.
* Power modes, charging modes, the charge limit, the laptop switches and the sensors each appear only when the laptop's firmware or the LenovoLegionLinux module offers them.

System → Information lists the detected generation, keyboard type and whether the Legion module is loaded.

#### Have a per-key keyboard? Send in a report

Per-key colours (painting single keys) need to know which of the chip's key codes is which key, and that differs between models. If your Legion has a per-key keyboard, the easiest way is in the app: **System → Report something → My per-key keyboard**. It asks your permission, reads the keyboard, lights one key at a time for you to name, then copies the report and opens the GitHub form. From a terminal instead:

```bash
./keyboard-report.sh              # read-only: model, chip and key grid
./keyboard-report.sh --identify   # optional: lights one key at a time, you type what is printed on it
```

Then open a [keyboard lighting report](https://github.com/Eagle10021/Legion-Controller/issues/new?template=per-key-keyboard.yml) and paste `~/legion-keyboard-report.json`. The report holds no personal details. `--identify` puts your own lighting back when it ends; `q` stops it, and running it again carries on where you left off.

**Zone RGB (Dynamic Lighting) keyboards:** 2025 models such as the Legion 5 15IRX10 have a 24-zone RGB keyboard on a HID LampArray chip (ITE 8258, `048d:c195`). The app reads the lamps and their positions from the keyboard and drives them as zones: four equal ones by default, or any layout set with **Edit zones** on the Lighting page, from one zone per light strip to a few wide ones; Breath, Wave and Hue are animated by the app, since these keyboards store no effects. The lighting rule covers it, for the user logged in at the laptop only, because the same chip also carries the key input. *Built from the HID LampArray standard, and working on a tester's Legion 5 15IRX10. Reports from other models are welcome.*

**If the colours don't change:** in the BIOS (F2 at power-on), set **Configuration → Default Lighting Controller** to **Application or Firmware**. With **Windows Dynamic Lighting or Firmware**, the keyboard ignores the app's colours.

**Colours the app can't change at all?** Send the same report: in the app it is **System → Report something → My keyboard's lighting**. It only reads, and lists the laptop's HID and USB devices (ids, names, report layout and any Dynamic Lighting / LampArray device), which shows what chip drives the keyboard.

### App menu entry

```bash
./install-kde.sh    # KDE Plasma
./install.sh        # GNOME
```

These create a `.desktop` file pointing at this folder; run them again if you move it. `./run.sh --hidden` starts straight to the tray (handy for autostart).

### LenovoLegionLinux module (optional)

The touchpad and Windows key switches, display overdrive, fans at full speed (hidden on models where it does nothing, such as the 15ACH6H), Hybrid mode and the embedded controller's temperature and fan readings come from the [LenovoLegionLinux](https://github.com/johnfanv2/LenovoLegionLinux) kernel module (`legion_laptop`). It only loads on the Legion models it supports ([list](https://github.com/johnfanv2/LenovoLegionLinux#pushpin-supported-models)). Install it through DKMS: on Arch from the AUR as [`lenovolegionlinux-dkms-git`](https://aur.archlinux.org/packages/lenovolegionlinux-dkms-git) (for example `yay -S lenovolegionlinux-dkms-git`), elsewhere by following [its install guide](https://github.com/johnfanv2/LenovoLegionLinux#package-installation). Then load it at boot:

```bash
echo legion-laptop | sudo tee /etc/modules-load.d/legion-laptop.conf
```

Keep its power-mode support on (don't set `enable_platformprofile=0`): the module's WMI driver takes over the Lenovo "gamezone" interface that the kernel's own `lenovo_wmi_gamezone` driver would use, so with the option off nothing offers power modes and they disappear from the app.

Without it, those items are simply not shown.

The module also takes over the Lenovo Fn-key event from the kernel's ideapad driver, but only passes on Fn+R, so keys like the favourites (star) key on Fn+F9 stop working. This rule gives the keys back to ideapad and leaves everything else to the module:

```bash
sudo install -m 644 extras/99-legion-control-fnkeys.rules /etc/udev/rules.d/
sudo udevadm control --reload && sudo modprobe -r legion_laptop && sudo modprobe legion_laptop
```

### Charging mode permissions

Conservation, Rapid Charge, the power profile (Fn+Q) and the laptop switches (Always-on USB, Fn Lock) are files under `/sys`, writable only by root, so changing them shows a password prompt (one per change). To skip the prompt, install the optional udev rule, which lets the `power` group write them (check `id -nG`; edit the group in the file if you're not in `power`):

```bash
sudo usermod -aG power "$USER"      # if you're not in the power group yet; log out and back in after
sudo install -m 644 extras/99-legion-control-power.rules /etc/udev/rules.d/
sudo udevadm control --reload && sudo udevadm trigger --subsystem-match=platform --action=add
sudo udevadm trigger --subsystem-match=power_supply --action=change
```

The rule also covers the LenovoLegionLinux module's switches, so install it after the module (or run the `trigger` lines again).

On newer kernels (7.3, for one) the charging modes are the battery's `charge_types` (`Fast`, `Standard`, `Long_Life`), and all three are shown. Older kernels use `ideapad_acpi`'s `conservation_mode`; there Rapid Charge needs the kernel's `rapid_charge` file or the `acpi_call` module, and without either only Normal and Conservation are shown.

## Is my copy the real one?

**System → Structural support** compares every file of the app with its release on GitHub, using the git hashes GitHub lists for the release tag, and `images/Senko_Loaf.png` shows the result: holding, cracked (files changed, missing or added) or missing. A fork, whose updater points at its own repository, is checked against that repository's releases. If the loaf itself is missing, **Put it back** downloads it from the release and checks it before writing it.

Anyone who can change the app can also change that check, so for proof, compare the install with the release without running any of the app's code:

```bash
app=~/.local/share/legion-control/current
v=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$app/legion_control/__init__.py")
tmp=$(mktemp -d)
curl -fsSL "https://github.com/Eagle10021/Legion-Controller/archive/refs/tags/v$v.tar.gz" | tar -xz -C "$tmp"
diff -r -x __pycache__ -x venv "$tmp/Legion-Controller-$v" "$app" && echo "Matches the official $v release"
```

## Reporting problems and ideas

**System → Report something** opens a GitHub issue for a problem or an idea, with the laptop's model, generation, keyboard type, OS and kernel already filled in, and no user or host name. Per-key keyboards get the [guided keyboard report](#have-a-per-key-keyboard-send-in-a-report).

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
* The app itself (online installer): `~/.local/share/legion-control/` (`versions/`, the `current` link, `venv/`). Updates replace only this.
* Run with `--verbose` to see what's happening (USB errors, HA commands) in the terminal.

## Project layout

| Path | What's in it |
| :--- | :--- |
| `Legion_KBLight.py` | Launcher (kept under the old name so existing shortcuts work) |
| `legion_control/controller.py` | Everything the app does, apart from the window: lighting, loops, profiles, links, settings |
| `legion_control/expressive/` | The window: `app.py` (host and tray), `scheme.py` (Material colours), `qml/` (pages and components) |
| `legion_control/launch.py` | Checks the window packages and restarts the app after an update |
| `legion_control/hardware.py` | Lighting drivers (4-zone, Spectrum, LampArray, white backlight) and charging mode |
| `legion_control/model.py` | Detects the model and the kind of keyboard |
| `legion_control/effects.py` | Software effects, frame by frame |
| `legion_control/battery.py` | Battery readings from `/sys/class/power_supply` |
| `legion_control/devices.py` | Laptop switches (`ideapad_acpi`), refresh rate and screens off (`kscreen-doctor`), microphone (`pactl`, the selected real mic), charger and lid state |
| `legion_control/automations.py` | Automation triggers, matching and step descriptions |
| `legion_control/keyboard_layout.py` | Key positions and zones of the keyboard drawing |
| `legion_control/themes.py` | Themes and colour presets: one line each |
| `legion_control/ha_link.py` | Home Assistant push and command server |
| `legion_control/settings.py` | Config file, defaults and migration |
| `legion_control/dashboard.py`, `sensors.py` | Home page items and CPU / GPU readings |
| `legion_control/wallpaper.py`, `seasons.py`, `logo.py` | Colours from the wallpaper, seasonal themes, the accent-coloured logo |
| `legion_control/phone_api.py`, `desktop.py` | Longarm (phone app) server, brightness and volume |
| `legion_control/attention.py` | Keyboard flash when a window needs attention |
| `legion_control/updater.py`, `whats_new.py`, `loaf.py` | Updates, the What's new list, the integrity check |
| `legion_control/keyboard_report.py`, `sysinfo.py` | Keyboard reports and system information |
| `legion_control/assets/` | Icon font (a subset of Material Design Icons) and the text font |
| `tools/make_icon_font.py` | Rebuilds the icon font: `python3 tools/make_icon_font.py new-icon-name` |
| `tools/make_ui_font.py` | Rebuilds the text font |
| `examples/home-assistant/` | Home Assistant package |
| `extras/` | udev rules: lighting access, password-free charging mode and switches, LenovoLegionLinux Fn keys |
| `l5p-kbl/` | Reference implementation the USB code is based on |

**Other models:** the keyboard drawing in `keyboard_layout.py` (`_legion5_gen6_keys`) is measured from the Legion 5 Gen 6 keyboard. The lighting works on any 4-zone Legion with the same controller; if your layout differs, the key rectangles and `_ZONE_SPLITS` are the only things to change.

## Credits

* USB protocol from the [l5p-kbl](https://github.com/imShara/l5p-kbl) reverse-engineering work by Shara and Drakanio.
* Interface font: [Google Sans Flex](https://fonts.google.com/specimen/Google+Sans+Flex), subset and renamed "Legion Sans" (SIL Open Font License, see `legion_control/assets/LegionSans-OFL.txt`).
* Material colour schemes: [materialyoucolor](https://github.com/T-Dynamos/materialyoucolor-python).
* Icons: [Material Design Icons](https://pictogrammers.com/library/mdi/) by Pictogrammers (Pictogrammers Free License, see `legion_control/assets/MDI-LICENSE.txt`).
* App logo: original artwork, `images/logo.svg` (editable; `images/logo.png` is the PNG). The app redraws it in the desktop accent colour (`legion_control/logo.py`). Not affiliated with or endorsed by Lenovo; "Legion" is a Lenovo trademark used only to name the supported laptops.

## License

MIT, see [LICENSE](LICENSE).
