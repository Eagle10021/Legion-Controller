# Changelog

## [4.0.2] - 2026-12-22
### Fixed
- **Memory leak:** the app's memory use grew by about 140 MB an hour for as long as it ran, until after a day or two it could fill the RAM and be closed by the system. Every check the app makes in the background (battery, lighting, automations and so on) started a timer that was never freed. They are now freed as soon as they have run. If you use 4.0.0, please update; until then, restarting the app gives the memory back.

There is no 4.0.1: that number belonged to a release that was withdrawn.

## [4.0.0] - 2026-12-19

A major release: zones of any size for the new Dynamic Lighting keyboards, seasonal themes, one design instead of two, and automations that hold up after sleep. Made in one night: I stayed up the whole night for this one.

### Added
- **Edit zones (zone RGB keyboards):** keyboards with light strips, such as the 24-strip Dynamic Lighting keyboard of the Legion 5 15IRX10, can be grouped into zones of any size. Turn on **Edit zones** on the Lighting page, then click a handle along the top of the keyboard to split the zones at that gap between strips or join them (each zone is outlined through the gaps between its keys), or pick a preset (4, 6, 8 or 12 equal zones, or every strip on its own). Colours stay where they were on the keyboard, the layout is saved, and every pattern, wallpaper colour, profile and Home Assistant command follows it. With many zones, the zone buttons show just their number.
- **Help for keyboards that ignore the app:** the README, the website's help and its laptop check say to set the BIOS option **Default Lighting Controller** to **Application or Firmware**; with **Windows Dynamic Lighting or Firmware**, these keyboards don't take colours from Linux. Thanks to the tester who found it.
- **After sleep:** the app sends the keyboard lighting again when the laptop wakes up, since keyboard controllers can lose their state while asleep, and automations get an **After waking from sleep** trigger.
- **Automation log:** every event the automations see (charger, lid, wake-up, start, and times that match a rule) is written to `~/.cache/legion-control/automations.log` with the time, the trigger and what happened (which rules ran, no rule for it, or a step that failed), to make it easy to see why something did or didn't run.
- **Keyboard reports** include the app's version.
- **Seasonal themes:** Christmas in December and Halloween in October. The app takes the season's colours (red with evergreen, or pumpkin orange with purple), shows a badge in the header (with a greeting on Christmas and Halloween), and offers a keyboard effect for the season: **Christmas lights** (red, green and gold bulbs that move along and twinkle) or **Candle flicker** (warm candlelight with a purple glint now and then). The keyboard's own colours and effect are never changed by it; the effect is only offered. Falling snow or rising embers drift behind the pages (paused while the window is hidden) and have their own switch. Settings → Seasonal themes turns it all off; your own colours come back after the season.
- **What's new:** after an update, the app opens a short list of what changed in that version, once, with a link to the full changelog.

### Changed
- **Zone RGB keyboards:** the default four zones now have the same number of strips each (6 + 6 + 6 + 6 on a 24-strip keyboard), instead of splitting the keyboard's width into quarters (7 + 6 + 5 + 6).
- **Home Assistant and phone:** `colors` accepts any number of colours and spreads them over the zones.
- **Website laptop check:** the command no longer prints errors when `lsusb` is missing or a HID descriptor can't be read.
- **True off:** Off now switches the keyboard backlight off in the firmware, the way Fn+Space does, instead of only sending black over USB. Any other lighting turns it on again, and attention flashes still show while it's off (the backlight comes on for the flash and goes off again after). Works on keyboards that have the kernel's `kbd_backlight` LED, through UPower, with no password.
- **Fewer keyboard writes:** the 4-zone keyboard is only written when what it shows changes (a repeated frame is skipped), and Fire at its fastest speed sends at most 20 frames a second instead of 25.
- **Updates** follow the latest release even when its number is lower than the installed one (a withdrawn release published again), not only when it's higher.

### Fixed
- **Keyboard turned off with Fn+Space:** the app couldn't turn it back on, because Fn+Space switches the keyboard off in the firmware and colours sent over USB stay dark until it is on again. Applying any lighting other than Off now turns the firmware backlight back on (at Low or High), through UPower, with no password.
- **Two copies running at once:** opening the app while it was busy could start a second copy, and the two fought over the keyboard ("Resource busy") and the Home Assistant and phone ports. A lock file held while the app runs now makes sure only one copy starts; a second launch just shows the window.
- **Longarm** only lists the seasonal keyboard effect during its season.

### Removed
- **The classic design.** The Material 3 Expressive window is now the only one: the design toggle, `--classic` / `--expressive`, `install-online.sh --classic-only`, `requirements-expressive.txt` and the CustomTkinter and pystray packages are gone. PySide6 and materialyoucolor are now regular requirements, installed by `run.sh`, the installer and the updater. Why: keeping two windows in step was too much upkeep. Every feature had to be built and tested twice, and the Expressive design is the one people use, so the time now goes into one window.

## [3.2.2] - 2026-12-16
### Added
- **Zone RGB (Dynamic Lighting) keyboards:** 2025 Legions with 24-zone RGB (such as the Legion 5 15IRX10, ITE 8258 `048d:c195`) use the standard HID LampArray protocol. A new driver reads the report layout from the keyboard's descriptor and the lamps and their positions from the keyboard, splits the lamps into the app's four zones from left to right, takes over from the keyboard's own lighting, and animates Breath, Wave and Hue itself (these keyboards store no effects). Both designs show the full Lighting page for it, and its keyboard report lists the lamps. The lighting rule gains a line for `048d:c1??` that gives access only to the user at the laptop (`uaccess`), since the same chip also carries the key input. Tested against a simulated chip only.
- **Keyboard reports for keyboards the app can't drive yet:** the report now lists every HID device (ids, names, usage pages and feature report sizes; Dynamic Lighting / LampArray devices are marked), the ITE and Lenovo USB devices and the kernel's keyboard LEDs. Laptops whose keyboard isn't the supported 4-zone kind can send it in: **System → Report something → My keyboard's lighting** (classic: the information window), read-only. Before, a 24-zone RGB keyboard (2025 Legion 5 15IRX10) showed up as a white backlight and the report said there was nothing to send. The issue form is now "Keyboard lighting report".
- **Website laptop check:** the command also looks for LampArray devices, and the check says when the keyboard has an RGB chip the app can't drive yet, or an unknown ITE device, with a link to the keyboard report.

## [3.2.1] - 2026-12-08
### Changed
- **Structural support:** the app now says "Senko Loaf is holding the app up". The file name, `Senko_Loaf.png`, only appears when the file is missing, along with how to put it back.

## [3.2.0] - 2026-12-08
### Added
- **Structural support:** `images/Senko_Loaf.png` is now load-bearing, and the face of an integrity check. System → Structural support (classic: the information window) compares every file of the app with its release on GitHub (git hashes from the release tag; a fork is checked against its own releases) and reports changed, missing or added files. It runs once by itself for each new installed version, quietly unless something differs; git checkouts are skipped. If the loaf is missing, the app says so once, explains how to put it back, and **Put it back** downloads it from the release and checks its hash first. The website's Help has a command that does the same check without running any of the app's code, and its footer rests on the loaf too.
- **Hints:** some old codes still work, in the app and on the website. The logo knows more if you keep clicking it.

### Fixed
- **Keyboard zones:** a click anywhere in the window stops editing a single zone, not only a click right under the keyboard. Controls such as the colour picker keep the zone selected.

## [3.1.0] - 2026-12-08
### Added
- **Website** at [legion.01blue.org](https://legion.01blue.org) (`docs/`, GitHub Pages), in the app's colours and font, light or dark (Auto follows the browser; the choice is remembered): a laptop check (paste one command's output, nothing leaves the browser), an install builder per distribution and option, a screen tour, a version picker for this changelog, searchable help, an issue builder and a sources list for everything it says. `tools/build_site.py` copies this changelog into it.
- **Security:** the updater only accepts plain version numbers and this repo's own HTTPS archive, unpacks with path checks, and shows release notes without images or HTML; the installer checks the same. Laptop switches the model doesn't support are refused from every caller (automations, Home Assistant, phone), not just hidden. The Home Assistant command token is compared in constant time, and negative `Content-Length` values can no longer stall the Home Assistant or phone servers.
- **Online installer and updates:** `install-online.sh` installs the latest release into `~/.local/share/legion-control` (versioned folders, shared venv, launcher, menu entry, autostart). The app checks GitHub Releases twice a day, shows "Update to x.y" (header and System → Updates; classic: the information window) with one notification per version, and updates and restarts with one click. Settings and stats are untouched; the previous version is kept. Unknown settings keys are now kept on save, so going back a version doesn't drop them.
- **Chip names on the Home cards:** the CPU/APU card shows a short name (e.g. "Ryzen 7 5800H") and the GPU card the NVIDIA model and its maximum power (e.g. "RTX 3060M · 130W", read once while the GPU is awake and kept in `gpu-info.json`).
- **Bars at 0 %:** the empty track now spans the full width (it left a gap where the fill would be, and could keep a stale length after a resize).
- **The logo** is plain (no Expressive shape) and hops when clicked. There may also be something hidden for those who know the old codes.
- **Home sensor cards line up:** the CPU and GPU cards have the same four rows (use, clocks, temperature, fan) and the same height, with the power draw at the right of each card's header. On AMD APUs the CPU card is "APU", with the whole chip's power (CPU + integrated GPU, from amdgpu's PPT reading) and the integrated GPU's clock and use. While the NVIDIA GPU sleeps its card keeps its rows and shows "Asleep".
- **Dropdown menus** widen to fit their longest option (the automation trigger menu cut off "When Legion Control starts").
- **Charger automations catch up at start:** the app remembers which charger state it last ran an automation for (and the rule ids, in `automation-state.json` beside the config). When it starts, or whenever the charger differs from that record, it runs the matching "Charger plugged in" or "Charger unplugged" rules. So shutting down on battery, plugging in and starting up now runs the plugged-in rules; restarting without a change runs nothing.
- **Microphone follows the keyboard key:** the mic switch now mutes the default mic selected at that moment; when that is a virtual mic (such as Soundboard-Mic) it mutes the real mic feeding it. Before, the switch muted the virtual mic while the keyboard key muted the real one, so each undid the other.
- **Removed the camera switch** (it overrode the laptop's camera key) and **hid "Fans at full speed" on the Legion 5 15ACH6H** (82JU), where the driver's write does nothing.
- **Fn-key rule** (`extras/99-legion-control-fnkeys.rules`): with the LenovoLegionLinux module installed, Fn keys such as the favourites key on Fn+F9 go to the kernel's ideapad driver again; the module keeps its switches, fans and sensors.
- **Report something** (System page; classic: the information window): a problem or an idea opens a GitHub issue with the laptop's details filled in; for per-key keyboards, a guided report asks permission, reads the keyboard, lights one key at a time to name it (keyboard lighting pauses and is put back afterwards), then copies the report and opens the form.
- **Model detection:** the app reads which Legion it is (name, generation, machine type) and which keyboard it has, the way Lenovo Legion Toolkit does: any ITE `048d:c9xx` lighting chip, per-key ("Spectrum") when its HID feature report is 960 bytes, otherwise 4-zone; a white backlight through UPower; or none. System → Information shows the generation, keyboard type and Legion module state.
- **Per-key keyboards:** a Spectrum driver over hidraw. Colours, the app's own effects and attention flashes are streamed as live colours; Breath, Wave and Hue use the chip's own effects, written only when they change. Untested on real hardware.
- **White backlights:** Off, Low and High on a simpler Lighting page; laptops with no keyboard lighting get a note instead.
- **Keyboard report** (`./keyboard-report.sh`, optional `--identify` to name each lit key) and a GitHub issue form, so people with per-key keyboards can send in their key maps.
- **One udev rule for every Legion lighting chip** (`extras/99-legion-control-lighting.rules`), replacing the c965-only rule.
- **Home page (Expressive):** a dashboard laid out like Lenovo Legion Toolkit's: CPU and GPU sensors (use, clocks, temperatures, fans; the NVIDIA GPU is only queried while it is already awake), then Power, Graphics, Display and Other groups of controls. Edit dashboard shows, hides, moves and adds items, or resets to Legion Toolkit's layout.
- **LenovoLegionLinux module support:** with the `legion_laptop` module installed, the touchpad, Windows key, display overdrive, fans at full speed and Hybrid mode (after a restart) become switches, and temperatures and fan speeds come from the embedded controller. The udev rule covers them.
- **Resolution and scale** of the built-in screen, and the **discrete GPU's state** (awake or asleep).
- **Firmware charge limit:** on laptops whose battery offers `charge_control_end_threshold`, a Charge limit menu appears. The Legion 5 Gen 6's Conservation limit is fixed by its firmware, so none is shown there.
- **Laptop switches:** Always-on USB, Fn Lock and the camera (from `ideapad_acpi`), microphone mute, the built-in screen's refresh rate and a button to turn the screens off, in a new Laptop card on the Power page (Expressive) and a Laptop & Display card (classic). The optional udev rule now covers the switches too.
- **Automations:** rules like Lenovo Legion Toolkit's. Triggers: charger plugged in or unplugged, lid opened or closed (waking with the lid open counts as opening it), a time of day on chosen days, or the app starting. Steps: power profile, charging mode, a lighting profile or keyboard off, refresh rate, a laptop switch, or the microphone. A new Automations page in the Expressive design and an Automations window in the classic one, with an editor, a per-rule switch and Run now.
- **Menu fields:** the Expressive design's automation editor draws its menus as outlined fields with a chevron badge, so they read as menus.
- **Material 3 Expressive design:** a second window built with Qt Quick, with Material You colours that follow the wallpaper (or a theme), light and dark, shape-morphing buttons, spring animations, a wavy charging bar and a floating toolbar, on four pages: Lighting, Power, Settings and System. It has everything the classic window has, plus power profile buttons and two extra colour choices (Piggy Pink, Pinky Promise). Optional: needs PySide6 and materialyoucolor (`requirements-expressive.txt`).
- **Design toggle:** switches between the classic and Expressive designs from the header; both share settings and profiles. Classic stays the default. `--classic` and `--expressive` override it for one start, and the app falls back to classic if the new window can't load.
- **New logo:** an original lightning-bolt logo (`images/logo.svg`, editable) replaces the Senko picture as the app icon. The header logo, tray icon and window icon take the desktop's accent colour (Material You) and follow it when the wallpaper changes; Settings → Appearance switches that off to use the theme colour.
- **Colours from the wallpaper:** a Wallpaper button next to the hex and RGB fields sets the colour from the desktop wallpaper's main colour (the live wallpaper's still frame for a live one). The lighting card has Wallpaper palette (four wallpaper colours across the zones) and Complementary (the main colour and the one opposite it). Patterns that use one colour, such as Scanner, and a single selected zone get the wallpaper's main colour. Colours are made vivid for the keys.
- **Material You colour:** a Material You button under the colour fields sets the zones to the desktop accent colour.
- **One Follow switch:** the footer pill and the switch in the lighting card are the same setting. It keeps the keyboard on your last choice (a wallpaper colour set or Material You) and fades to the new colours, zone by zone, when they change. The pill shows what it follows. Earlier versions had two separate switches; their settings are merged on first start.
- **Zone-by-zone fades and Follow the wallpaper:** new wallpaper colours arrive one zone at a time, slowly, in a random order each time (about four seconds; Settings → Wallpaper colours switches it off). A Follow the wallpaper switch (now shared with the footer pill, see below) changes the colours by itself when the wallpaper changes, using the last mode chosen. Editing a colour by hand stops a fade in progress.
- **Device power from Longarm:** lock, sleep, restart and shutdown, with computer or server role and allow switches stored on this machine.
- **Longarm support:** the [Longarm](https://github.com/Eagle10021/Longarm) Android app can control the keyboard, screen brightness, volume, power and charging over Tailscale or the home network, using an encrypted connection and a pairing code from Settings.
- **Attention flash:** the keyboard flashes over the current lighting, even when it's off, while a KDE window asks for attention or a Claude Code session is waiting, then returns to the previous lighting. Settings has the on/off switch, a colour picker or Material You colour (made vivid for the keys), and a test button. Other programs can report through the `org.legioncontrol.Attention` D-Bus service.

### Changed
- The app's behaviour moved from `app.py` into `controller.py`, shared by both designs; the keyboard geometry moved to `keyboard_layout.py`.

### Fixed
- **Charging modes on new kernels:** kernel 7.3 removed `ideapad_acpi`'s `conservation_mode` and `rapid_charge` files, so the charging buttons disappeared. The modes now come from the battery's `charge_types` (`Fast`, `Standard`, `Long_Life`) when the kernel has it, and the old files are still used on older kernels. The udev rule in `extras/` covers `charge_types` too.
- **Rapid Charge (Fast) now works:** earlier kernels had no driver for it here (no `rapid_charge` file, and `acpi_call` isn't installed), so only Normal and Conservation were offered. Kernel 7.3's battery `charge_types` includes `Fast`, so Rapid Charge is available for the first time.
- **System information was out of date:** the kernel (and every other detail) came from a cache that was filled once and never refreshed, and an old `sys_info_cache.json` in the app folder brought it back after the cache was deleted. The window now reads everything from the system each time it opens and again every few seconds while open. Only the RAM speed (which needs a password to read) is cached, and it is asked for again if the installed memory changes.

## [3.0.0] - 2026-10-23
### Changed
- **Restructured** from one 2,150-line file into the `legion_control/` package (hardware, battery, effects, themes, settings, Home Assistant link, widgets, window). `Legion_KBLight.py` is now a small launcher under the same name, so `run.sh` and existing shortcuts keep working.
- **New UI:** effect buttons with icons (hardware and software rows), battery card with a level-accurate battery icon and stat rows, charging mode as three buttons, header with device name, footer with a Live preview switch, status line and Home Assistant pill.
- **Keyboard drawing** now matches the real Legion 5 Gen 6 layout (20-key function row, numpad with tall + and Enter, arrow keys below the bottom row), redraws at the window's size, and outlines the keys of the selected zone.
- **Icons** are Material Design Icons from a bundled 7.5 KB font subset instead of hand-drawn shapes and emoji.
- **Settings** moved to `~/.config/legion-control/config.json` (written atomically, permissions `0600`); the old `config.json` is migrated automatically. Settings are saved a second after the last change instead of on every keyboard update.
- Fonts: Noto Sans / Noto Sans Mono (the old Segoe UI / Consolas don't exist on Linux).
- Single-instance check uses a Unix socket in `$XDG_RUNTIME_DIR` instead of TCP port 65432.
- Charging mode changes need one password prompt instead of up to two, run without freezing the window, and read back the real state afterwards.

### Added
- Themes: Phrolova, Shorekeeper, Encore and MaoMao (next to Miku, Teto and Neru), with matching colour presets.
- **Home Assistant link:** pushes battery, charging mode, power profile and keyboard state; accepts keyboard commands (effect, colour(s), brightness, speed, profile) over HTTP with a token. Configured in Settings and applied without restarting. Example HA package in `examples/home-assistant/`.
- Power profile (Fn+Q mode) and time estimate in the battery card; "Held by Conservation Mode" instead of a bare "Not charging".
- `--hidden` (start in the tray) and `--verbose` (log to the terminal) launch options.
- `tools/make_icon_font.py` to add icons.
- Home Assistant commands for **charging mode** and **power profile** (Fn+Q), plus example scripts for per-zone colours and animation speed.
- `extras/99-legion-control-power.rules`: optional udev rule so the `power` group can change charging mode and power profile without a password prompt.

### Fixed
- With no zone selected, the colour picker, presets and recent colours silently recoloured **zone 4** (a `-1` index). They now apply to all zones, as the README always described.
- **Gradient Z1 → Z4** referenced a widget that never existed and did nothing visible until the next refresh.
- The **hue bar** was drawn 150 px tall in a 180 px slot, so picking on it chose the wrong hue.
- The **keyboard preview was clipped** on the right at normal window sizes (fixed 500 px drawing, fixed button spacing).
- With Live preview on, the selection blink sent a USB packet every 600 ms **even with no zone selected**.
- The colour square was rebuilt pixel by pixel in Python on every mouse movement (63,000 pixels); it now uses PIL gradients and is cached per hue.
- The battery refresh rebuilt the keyboard image and icons every second.
- Errors were swallowed by bare `except: pass` everywhere; USB and settings errors are now logged and shown in the status line.
- The tray's Exit touched Tk from the tray thread.

### Removed
- The bundled `CTkColorPicker` library (imported but no longer used).

## [2.1.0] - 2026-01-11
### Added
- **Portable Launch System**: 
    - Added `run.sh` entry point script that automatically handles dependency management.
    - Implemented self-building Virtual Environment (`venv`) support to comply with PEP 668 (externally managed environments) on modern Linux distributions (Arch, Fedora, Ubuntu 24.04+).
    - `run.sh` now uses `--system-site-packages` to ensure proper integration with system-level GTK/AppIndicator libraries for tray icon support.
- **Easy Installer**: Added `install.sh` to automatically generate and register the `.desktop` file for the current location.
- **Requirements**: Added `requirements.txt` for transparent dependency tracking.

### Changed
- **Tray Icon**: Updated the system tray icon to be a static **Gold/Yellow Lightning Bolt** (⚡ style, #FFD700), decoupling it from the dynamic UI theme color for better visibility and consistency.
- **Documentation**: Updated `README.md` to reflect the new installation and launch methods (`./run.sh` instead of `python3 ...`), simplifying the process for end-users.

### Fixed
- **System Tray Menu**: Resolved an issue where the tray icon right-click menu would not appear on some GNOME configurations by ensuring the virtual environment can access system GObject Introspection libraries.
- **Launch Failures**: Fixed startup crashes on systems with strict Python package management policies by isolating dependencies.
