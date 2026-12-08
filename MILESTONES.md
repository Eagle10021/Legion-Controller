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

## December 7, 2026: Rapid Charge arrives
- Kernel 7.3 moved the charging modes to the battery's `charge_types`, and the app now uses it.
- Rapid Charge (Fast) works for the first time, next to Normal and Conservation.
- New screenshots.
