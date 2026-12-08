import QtQuick
import QtQuick.Layouts

// The Lighting page for laptops without an RGB keyboard: a white backlight's levels, or a note that none was found.
ColumnLayout {
    spacing: 16

    Card {
        Layout.fillWidth: true
        title: app.lightingKind === "white" ? "Keyboard backlight" : "No keyboard lighting found"
        glyph: "keyboard-variant"
        lobes: 12

        Label {
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
            font.pixelSize: 14
            color: md.surfaceVariantText
            text: app.lightingKind === "white"
                  ? "This " + app.model.title + " has a white keyboard backlight. Colours and effects need an RGB keyboard."
                  : "No Legion lighting chip (ITE 048d:c9xx) or white backlight was found on this " + app.model.title
                    + ". If the keyboard is RGB, check that the udev rule from the README is installed, then restart the app."
        }
        Segmented {
            visible: app.lightingKind === "white"
            Layout.fillWidth: true
            options: [{value: "Off", label: "Off"}, {value: "Low", label: "Low"}, {value: "High", label: "High"}]
            current: app.brightness
            onPicked: value => api.setBrightness(value)
        }
    }
}
