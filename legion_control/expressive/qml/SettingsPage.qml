import QtQuick
import QtQuick.Layouts

GridLayout {
    id: page

    readonly property bool wide: width >= 880
    columns: wide ? 2 : 1
    columnSpacing: 16
    rowSpacing: 16

    ColumnLayout {
        Layout.fillWidth: true
        Layout.preferredWidth: 1
        Layout.alignment: Qt.AlignTop
        spacing: 16

        Card {
            title: "Appearance"
            glyph: "palette"
            lobes: 12
            RowLayout {
                spacing: 16
                Label { Layout.fillWidth: true; text: "Colours"; font.pixelSize: 15 }
                Dropdown {
                    options: app.themes
                    current: app.theme
                    onPicked: value => api.setTheme(value)
                }
            }
            Segmented {
                Layout.fillWidth: true
                options: [{value: "System", label: "System", icon: "monitor"},
                          {value: "Light", label: "Light", icon: "weather-sunny"},
                          {value: "Dark", label: "Dark", icon: "weather-night"}]
                current: app.mode
                onPicked: value => api.setMode(value)
            }
            SwitchRow {
                title: "Seasonal themes"
                hint: "Christmas in December and Halloween in October: the app's colours, a badge in the header and "
                      + "a keyboard effect for the season. Your own colours come back afterwards."
                active: app.seasonal
                onFlipped: api.setSeasonal(!app.seasonal)
            }
            SwitchRow {
                visible: app.seasonal
                title: "Snow and embers"
                hint: "Falling snow in December, rising embers in October, behind the pages."
                active: app.seasonalDecorations
                onFlipped: api.setSeasonalDecorations(!app.seasonalDecorations)
            }
            SwitchRow {
                title: "Logo follows the system colour"
                hint: "The logo, tray icon and window icon use your desktop's accent colour (Material You) instead of "
                      + "the theme's."
                active: app.logoFollow
                onFlipped: value => api.setPref("logoFollow", value)
            }
        }

        Card {
            title: "Zones and wallpaper"
            glyph: "keyboard-variant"
            lobes: 4
            SwitchRow {
                title: "Fade zone by zone"
                hint: "A new colour set arrives one zone at a time, in a random order, over about four seconds."
                active: app.wallFade
                onFlipped: value => api.setPref("wallFade", value)
            }
            SwitchRow {
                title: "Opposite colour pulse"
                hint: "The selected zone flashes its inverted colour."
                active: app.blinkOpposite
                onFlipped: value => api.setPref("blinkOpposite", value)
            }
            SwitchRow {
                title: "Solo focus"
                hint: "Other zones go dark while you edit one."
                active: app.solo
                onFlipped: value => api.setPref("solo", value)
            }
        }

        Card {
            title: "Battery gauge effect"
            glyph: "battery-heart-variant"
            lobes: 7
            Repeater {
                model: ["Low alert (blink) at or below", "Green from", "Full bar from"]
                RowLayout {
                    required property string modelData
                    required property int index
                    spacing: 10
                    Label { Layout.fillWidth: true; text: modelData }
                    Field {
                        id: percent
                        Layout.fillWidth: false
                        Layout.preferredWidth: 76
                        centred: true
                        value: app.thresholds[index]
                        onCommitted: text => percent.invalid = !api.setThreshold(index, text)
                    }
                    Label { text: "%"; color: md.surfaceVariantText }
                }
            }
        }
    }

    ColumnLayout {
        Layout.fillWidth: true
        Layout.preferredWidth: 1
        Layout.alignment: Qt.AlignTop
        spacing: 16

        Card {
            title: "Attention flash"
            glyph: "lightning-bolt"
            lobes: 9
            SwitchRow {
                title: "Flash when something needs you"
                hint: "Overrides the current lighting, even when it's off, until you respond."
                active: app.attentionOn
                onFlipped: value => api.setPref("attentionOn", value)
            }
            SwitchRow {
                title: "Use Material You colour"
                hint: "Follows your wallpaper, made more vivid so it shows on the keys."
                active: app.attentionMy
                onFlipped: value => api.setPref("attentionMy", value)
            }
            RowLayout {
                spacing: 12
                Label { Layout.fillWidth: true; text: "Flash colour" }
                Swatch { value: app.flashColor; empty: false }
                Btn { text: "Test"; glyph: "flash"; onClicked: api.testAttention() }
            }
            ColumnLayout {
                visible: !app.attentionMy
                spacing: 12
                ColorPicker {
                    id: flashPicker
                    Layout.fillWidth: true
                    squareHeight: 110
                    onPicked: value => api.setAttentionColor(String(value))
                    Component.onCompleted: load("#" + app.attentionColor)
                }
                Field {
                    id: flashHex
                    Layout.fillWidth: true
                    label: "Hex"
                    value: app.attentionColor
                    onCommitted: text => {
                        flashHex.invalid = !api.setAttentionColor(text)
                        if (!flashHex.invalid)
                            flashPicker.load("#" + app.attentionColor)
                    }
                }
            }
        }

        Card {
            title: "Longarm (phone app)"
            glyph: "cellphone"
            lobes: 2
            Hint {
                text: "Lets the Longarm Android app change the keyboard, screen brightness, volume and power settings "
                      + "over Tailscale or your home network. Copy the pairing code into the app."
            }
            SwitchRow {
                title: "Allow the phone app"
                hint: app.phoneStatus
                active: app.phoneEnabled
                onFlipped: value => api.setPhoneEnabled(value)
            }
            RowLayout {
                spacing: 8
                Btn { text: "Copy pairing code"; glyph: "content-copy"; onClicked: api.copyPairingCode() }
                Btn { tone: "outlined"; text: "New token"; glyph: "refresh"; onClicked: api.newPhoneToken() }
            }
        }

        Card {
            id: homeCard
            title: "Home Assistant"
            glyph: "home-assistant"
            lobes: 12
            Hint {
                text: "Sends battery, charging mode, power profile and keyboard state to Home Assistant, and lets it "
                      + "change the keyboard. See examples/home-assistant in the repo for the HA side."
            }
            property bool linkOn: app.ha.enabled
            SwitchRow {
                title: "Connect to Home Assistant"
                hint: "Status: " + app.haStatus
                active: homeCard.linkOn
                onFlipped: value => homeCard.linkOn = value
            }
            Field {
                id: haUrl
                Layout.fillWidth: true
                label: "Home Assistant URL (e.g. http://homeassistant.local:8123)"
                value: app.ha.url
            }
            Field {
                id: haToken
                Layout.fillWidth: true
                secret: true
                label: "Long-lived access token (HA profile → Security)"
                value: app.ha.token
            }
            Field {
                id: haListen
                Layout.fillWidth: true
                label: "Listen for commands on (this laptop's IP, e.g. Tailscale; empty = no commands)"
                value: app.ha.listen
            }
            Field {
                id: haPort
                Layout.fillWidth: true
                label: "Command port"
                value: app.ha.port
            }
            Field {
                id: haCommand
                Layout.fillWidth: true
                secret: true
                label: "Command token (HA sends it as a Bearer token)"
                value: app.ha.command_token
            }
            RowLayout {
                spacing: 8
                Btn {
                    tone: "outlined"
                    text: "Generate command token"
                    glyph: "refresh"
                    onClicked: haCommand.text = api.newCommandToken()
                }
                Item { Layout.fillWidth: true }
                Btn {
                    tone: "filled"
                    text: "Save & connect"
                    onClicked: haPort.invalid = !api.saveHomeAssistant({
                        enabled: homeCard.linkOn, url: haUrl.text, token: haToken.text, listen: haListen.text,
                        port: haPort.text, command_token: haCommand.text
                    })
                }
            }
        }
    }
}
