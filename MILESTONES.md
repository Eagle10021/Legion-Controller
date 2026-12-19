# Legion Control milestones

How the app got from a single script to what it is today.

![Legion Control timeline](images/timeline.png)

## December 22, 2025: the first version
- One Python script with a CustomTkinter window for the Legion 5 15ACH6H's four-zone keyboard.
- Four colour circles (one per zone), effects from a dropdown, brightness and animation speed.
- Normal and Conservation charging modes.
- Miku, Teto and Neru themes, profiles and live preview.

## December 25, 2025: software effects
- Police, Scanner, Heartbeat, Fire and Battery effects, drawn by the app instead of the keyboard firmware.
- Battery gauge on the keyboard with low, green and full thresholds you can set.
- A zone preview of the keyboard, colour picker, presets and recent colours.
- Tray icon, a single running copy and background running.

## January 11, 2026: version 2.1
- `run.sh` builds its own virtual environment, so it installs on Arch, Fedora and Ubuntu 24.04+.
- `install.sh` adds the app to the desktop menu.
- All-black lighting turns the keyboard truly off.

## July 31, 2026: open source
- Released under the MIT License.

## October 23, 2026: version 3.0, the redesign
- Rebuilt from one 2,150-line file into the `legion_control` package.
- New interface: the whole keyboard drawn key by key, effect buttons with icons, a battery card with stats and the power profile.
- Phrolova, Shorekeeper, Encore and MaoMao themes.
- Home Assistant link: battery, charging, power profile and lighting from Home Assistant.
- Many fixes: the colour picker no longer recolours zone 4 by itself, the hue bar picks the right hue, the preview is no longer clipped.

## November 2026: attention, phone control and colours
- November 8: the keyboard flashes when a window needs attention.
- November 9: the Longarm Android app controls lighting, brightness, volume, power and charging.
- November 14: new lightning-bolt logo, colours from the wallpaper and Material You, with zone-by-zone fades.

## November 27, 2026: Material 3 Expressive
- A second, optional design built with Qt Quick.
- Material You colours, light and dark, spring animations and shape-morphing buttons.
- Lighting, Power, Settings and System pages.
- A switch in the header moves between the classic and Expressive designs; both share settings and profiles.

## December 7, 2026: Legion Toolkit, on Linux
- **Rapid Charge works for the first time:** kernel 7.3 moved the charging modes to the battery's `charge_types`, and the app follows it (Normal, Conservation and Rapid). Conservation stops at the firmware's own limit, about 60 % on the Gen 6.
- **Laptop switches like Lenovo Legion Toolkit's:** Always-on USB, Fn Lock, camera, and with the LenovoLegionLinux module the touchpad, Windows key, display overdrive, full-speed fans and Hybrid mode. Refresh rate, resolution, scale, the microphone and turning the screens off too. No GPU overclocking, on purpose.
- **Automations:** charger plugged in or out, lid opened or closed, a time of day or app start runs a list of steps, in both designs.
- **A Home page** laid out like Legion Toolkit's dashboard: CPU and GPU sensors (the NVIDIA GPU is left asleep), then the Power, Graphics, Display and Other groups, all editable.
- **Knows which Legion it is:** model, generation and keyboard are detected (4-zone RGB, per-key RGB or white backlight), and only what the laptop has is shown. A per-key keyboard driver, one udev rule for every Legion lighting chip, and a firmware charge limit on laptops that offer one.
- **Reports from inside the app:** problems, ideas, and for per-key keyboards a guided report that names each key, after asking permission, to help add per-key colours.
- New screenshots, a contents list and a setup checklist in the README.

## December 8, 2026: versions 3.1.0 to 3.2.1
- **One-command install and built-in updates** from GitHub Releases.
- **A website, [legion.01blue.org](https://legion.01blue.org):** laptop check, install builder, screen tour, changelog and help.
- **Structural support:** Senko Loaf now holds the app up, and shows whether the copy matches its release.
- Home sensor cards line up, chips are named, and charger automations catch up when the app starts.

## December 16, 2026: version 3.2.2, 24-zone keyboard support done
- **Support for 24-zone keyboards: done.** The Dynamic Lighting keyboards of 2025 Legions work, with a tester's help.
- Keyboard reports list every lighting device, so unsupported keyboards can be added.

## December 19, 2026: version 4.0.0
- **Edit zones:** group a keyboard's light strips into zones of any size.
- **Seasonal themes**, a What's new sheet and an automation log.
- **Lighting after sleep and Fn+Space:** the app restores it, and Off now switches the backlight off in the firmware.
- **One design:** the classic window was removed, so every feature is built and tested once.

