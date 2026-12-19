import QtQuick
import QtQuick.Layouts

GridLayout {
    id: page

    readonly property bool wide: width >= 880
    columns: wide ? 2 : 1
    columnSpacing: 16
    rowSpacing: 16

    component Tile: Btn {
        required property var modelData
        Layout.fillWidth: true
        Layout.preferredWidth: 1
        size: 62
        tone: "surface"
        selected: app.effect === modelData.value
        restRadius: 18
        selectedRadius: 34
        tip: modelData.label
        onClicked: api.pickEffect(modelData.value)
        contentItem: Column {
            spacing: 5
            topPadding: 10
            Icon {
                anchors.horizontalCenter: parent.horizontalCenter
                name: modelData.icon
                size: 22
                color: parent.parent.ink
            }
            Label {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideRight
                text: modelData.label
                font.pixelSize: 12
                font.weight: Font.Medium
                color: parent.parent.ink
            }
        }
    }

    component Caption: Label {
        font.pixelSize: 13
        font.weight: Font.Bold
        color: md.primary
    }

    ColumnLayout {
        Layout.fillWidth: true
        Layout.preferredWidth: page.wide ? page.width * 0.59 : page.width
        Layout.alignment: Qt.AlignTop
        spacing: 16

        Card {
            title: "Keyboard"
            glyph: "keyboard-variant"
            lobes: 12

            Keyboard {
                id: keyboard
                Layout.fillWidth: true
                Layout.preferredHeight: implicitHeight
            }
            Item {
                Layout.fillWidth: true
                Layout.preferredHeight: 36
                Repeater {
                    model: app.zoneBands.length
                    Btn {
                        required property int index
                        readonly property bool lit: app.zoneColors[index] !== "#000000"
                        // with many narrow zones the buttons show only the zone number
                        readonly property bool compact: app.zoneBands.length > 6
                        readonly property real band: (app.zoneBands[index][1] - app.zoneBands[index][0])
                                                     * keyboard.unit
                        x: (app.zoneBands[index][0] + app.zoneBands[index][1]) / 2 * keyboard.unit - width / 2
                        width: compact ? Math.min(implicitWidth, band - 2) : implicitWidth
                        size: compact ? 28 : 34
                        fontSize: compact ? 11 : 12
                        tone: lit ? "tonal" : "outlined"
                        selected: app.selected === index
                        glyph: compact ? "" : lit ? "power" : "power-off"
                        text: compact ? String(index + 1) : "Zone " + (index + 1)
                        tip: "Turn zone " + (index + 1) + " on or off"
                        onClicked: api.toggleZone(index)
                    }
                }
            }
            Hint {
                horizontalAlignment: Text.AlignHCenter
                text: app.editingZones
                    ? "Click a gap between the light strips to split the zones there, or to join them. "
                      + app.zoneBands.length + (app.zoneBands.length === 1 ? " zone." : " zones.")
                    : app.selected === -1 ? "Editing all zones. Click a zone on the keyboard to edit it alone."
                    : "Editing zone " + (app.selected + 1) + ". Click outside the keys to edit all zones."
            }
            SwitchRow {
                visible: app.customZones
                Layout.fillWidth: true
                title: "Edit zones"
                hint: "This keyboard lights in " + (app.zoneGaps.length + 1) + " strips. Group them into zones of "
                      + "any size: one zone per strip, a wide one for the letters, narrow ones for the arrows."
                active: app.editingZones
                onFlipped: api.setEditingZones(!app.editingZones)
            }
            Flow {
                visible: app.customZones && app.editingZones
                Layout.fillWidth: true
                spacing: 6
                Repeater {
                    model: app.zonePresets
                    Btn {
                        required property var modelData
                        size: 34
                        fontSize: 12
                        tone: "outlined"
                        selected: app.zoneBands.length === modelData
                        glyph: "view-column"
                        text: modelData === app.zoneGaps.length + 1 ? "Every strip" : modelData + " equal"
                        tip: "Split the keyboard into " + modelData + " zones of the same size"
                        onClicked: api.evenZones(modelData)
                    }
                }
            }
        }

        Card {
            title: "Effect"
            glyph: "palette-swatch-variant"
            lobes: 4

            Caption { text: "Hardware" }
            RowLayout {
                spacing: 6
                Repeater { model: app.hardwareEffects; Tile {} }
            }
            Caption { text: "Software" }
            RowLayout {
                spacing: 6
                Repeater { model: app.softwareEffects; Tile {} }
            }
            Caption {
                visible: !!app.season
                text: app.season ? app.season.name : ""
            }
            RowLayout {
                visible: !!app.season
                spacing: 6
                Repeater {
                    model: app.season ? app.seasonalEffects.filter(e => e.value === app.season.effect) : []
                    Tile {}
                }
                Item { Layout.fillWidth: true; Layout.preferredWidth: 4 }
            }
            RowLayout {
                Layout.topMargin: 4
                spacing: 20
                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.preferredWidth: 3
                    Caption { text: "Brightness" }
                    Segmented {
                        Layout.fillWidth: true
                        options: [{value: "Off", label: "Off"}, {value: "Low", label: "Low"},
                                  {value: "High", label: "High"}]
                        current: app.brightness
                        onPicked: value => api.setBrightness(value)
                    }
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.preferredWidth: 3
                    Caption { text: "Animation speed" }
                    Segmented {
                        Layout.fillWidth: true
                        minimum: 40
                        options: [1, 2, 3, 4].map(n => ({value: n, label: String(n)}))
                        current: app.speed
                        onPicked: value => api.setSpeed(value)
                    }
                }
            }
            ColumnLayout {
                visible: app.effect === "wave" || app.effect === "Soft Wave"
                Caption { text: "Wave direction" }
                Segmented {
                    Layout.fillWidth: true
                    options: [{value: "LTR", label: "Left to right", icon: "arrow-right"},
                              {value: "RTL", label: "Right to left", icon: "arrow-left"}]
                    current: app.direction
                    onPicked: value => api.setDirection(value)
                }
            }
        }
    }

    ColumnLayout {
        Layout.fillWidth: true
        Layout.preferredWidth: page.wide ? page.width * 0.41 : page.width
        Layout.alignment: Qt.AlignTop
        spacing: 16

        Card {
            id: colourCard
            title: "Colour"
            glyph: "palette"
            lobes: 7

            readonly property var rgb: api.rgb(app.editColor)

            ColorPicker {
                id: picker
                Layout.fillWidth: true
                onPicked: value => api.pickColor(value)
                readonly property int serial: app.pickerSerial   // rises when the app, not the picker, set a colour
                onSerialChanged: load(app.editColor)
                Component.onCompleted: load(app.editColor)
            }
            RowLayout {
                spacing: 8
                Field {
                    id: hexField
                    Layout.fillWidth: true
                    Layout.preferredWidth: 2
                    centred: true
                    label: "Hex"
                    value: app.editColor.toUpperCase()
                    onCommitted: text => {
                        if (text.toLowerCase() !== app.editColor)
                            hexField.invalid = !api.enterHex(text)
                    }
                }
                Repeater {
                    id: channels
                    model: ["R", "G", "B"]
                    Field {
                        required property string modelData
                        required property int index
                        Layout.fillWidth: true
                        Layout.preferredWidth: 1
                        centred: true
                        label: modelData
                        value: colourCard.rgb[index]
                        onCommitted: text => {
                            if (text === String(colourCard.rgb[index]))
                                return
                            const parts = [0, 1, 2].map(i => channels.itemAt(i).text)
                            invalid = !api.enterRgb(parts[0], parts[1], parts[2])
                        }
                    }
                }
            }
            RowLayout {
                spacing: 8
                Btn {
                    Layout.fillWidth: true
                    glyph: "wallpaper"
                    text: "Wallpaper"
                    tip: "Use the wallpaper's main colour"
                    onClicked: api.wallpaperColors("single")
                }
                Btn {
                    Layout.fillWidth: true
                    glyph: "palette-swatch"
                    text: "Material You"
                    tip: "Use the desktop's Material You accent colour"
                    onClicked: api.materialColor()
                }
            }
            Caption { text: "Presets" }
            Flow {
                Layout.fillWidth: true
                spacing: 8
                Repeater {
                    model: app.presets
                    Swatch {
                        required property var modelData
                        value: modelData.color
                        tip: modelData.name
                        onClicked: api.useColor(modelData.color)
                    }
                }
            }
            Caption { text: "Recent" }
            Flow {
                Layout.fillWidth: true
                spacing: 6
                Repeater {
                    model: 12
                    Swatch {
                        implicitWidth: 26
                        implicitHeight: 26
                        required property int index
                        empty: index >= app.history.length
                        value: empty ? "transparent" : app.history[index]
                        onClicked: api.reuseColor(app.history[index])
                    }
                }
            }
            RowLayout {
                spacing: 8
                Btn {
                    Layout.fillWidth: true
                    tone: "outlined"
                    glyph: "gradient-horizontal"
                    text: "Gradient 1 → " + app.zoneBands.length
                    onClicked: api.gradient()
                }
                Btn {
                    Layout.fillWidth: true
                    tone: "outlined"
                    glyph: "history"
                    text: "Save to recent"
                    onClicked: api.rememberColor()
                }
            }
        }

        Card {
            title: "Wallpaper zones"
            glyph: "wallpaper"
            lobes: 9

            RowLayout {
                spacing: 8
                Btn {
                    Layout.fillWidth: true
                    glyph: "palette-swatch"
                    text: "Palette"
                    tip: "Four colours from the wallpaper across the zones"
                    onClicked: api.wallpaperColors("palette")
                }
                Btn {
                    Layout.fillWidth: true
                    glyph: "invert-colors"
                    text: "Complementary"
                    tip: "The wallpaper's main colour and the colour opposite it, across the zones"
                    onClicked: api.wallpaperColors("complement")
                }
            }
            Hint { text: app.wallHint }
            SwitchRow {
                title: "Follow wallpaper / Material You"
                hint: "Keeps the keyboard on your last choice and changes it, one zone at a time, when the wallpaper "
                      + "or Material You colour changes."
                active: app.follow
                onFlipped: api.toggleFollow()
            }
        }

        Card {
            title: "Profiles"
            glyph: "content-save"
            lobes: 2

            Dropdown {
                Layout.fillWidth: true
                size: 44
                options: app.profiles
                current: app.profile
                onPicked: value => api.loadProfile(value)
            }
            RowLayout {
                spacing: 6
                Repeater {
                    model: [["plus", "New profile from current settings", () => newProfile.open()],
                            ["content-save", "Save changes to this profile", () => api.saveProfile()],
                            ["import", "Import profile", () => api.importProfile()],
                            ["export", "Export profile", () => api.exportProfile()],
                            ["delete-outline", "Delete profile", () => api.deleteProfile()]]
                    Btn {
                        required property var modelData
                        Layout.fillWidth: true
                        glyph: modelData[0]
                        tip: modelData[1]
                        onClicked: modelData[2]()
                    }
                }
            }
        }
    }

    Sheet {
        id: newProfile
        title: "New profile"
        onOpened: { name.text = ""; name.take() }
        Field {
            id: name
            Layout.fillWidth: true
            label: "Profile name"
        }
        RowLayout {
            Layout.alignment: Qt.AlignRight
            Btn { tone: "text"; text: "Cancel"; onClicked: newProfile.close() }
            Btn {
                tone: "filled"
                text: "Create"
                enabled: name.text.trim() !== ""
                onClicked: { api.createProfile(name.text); newProfile.close() }
            }
        }
    }
}
