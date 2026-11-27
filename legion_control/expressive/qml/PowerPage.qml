import QtQuick
import QtQuick.Layouts

ColumnLayout {
    spacing: 16

    Card {
        color: md.primaryContainer

        RowLayout {
            spacing: 24
            MorphShape {
                Layout.preferredWidth: 130
                Layout.preferredHeight: 130
                lobes: 12
                depth: 0.05
                color: app.batteryLow ? md.error : md.primary
                Icon {
                    anchors.centerIn: parent
                    name: app.batteryIcon
                    size: 62
                    color: app.batteryLow ? md.errorText : md.primaryText
                }
            }
            ColumnLayout {
                Layout.fillWidth: false
                spacing: 0
                Label {
                    text: app.capacity + "%"
                    font.pixelSize: 88
                    font.weight: Font.ExtraBold
                    font.features: ({"tnum": 1})
                    color: md.primaryContainerText
                }
                Label {
                    text: app.batteryStatus
                    font.pixelSize: 17
                    font.weight: Font.Medium
                    color: md.primaryContainerText
                }
            }
            Item { Layout.fillWidth: true }
            Label {
                Layout.alignment: Qt.AlignTop
                Layout.rightMargin: 8
                text: app.watts
                font.pixelSize: 26
                font.weight: Font.Bold
                color: md.primaryContainerText
            }
        }
        WavyBar {
            Layout.fillWidth: true
            Layout.topMargin: 6
            value: app.capacity / 100
            wavy: app.charging
            color: app.batteryLow ? md.error : md.primary
        }
    }

    GridLayout {
        Layout.fillWidth: true
        columns: width >= 880 ? 4 : 2
        columnSpacing: 12
        rowSpacing: 12
        Repeater {
            model: [["battery-50", "Charge", app.charge, "", 0],
                    ["battery-heart-variant", "Condition", app.condition, app.conditionDetail, app.conditionLevel],
                    ["speedometer", "Power profile", app.powerProfileName, "", 0],
                    ["timer-outline", "Estimate", app.estimate, "", 0]]
            Rectangle {
                required property var modelData
                required property int index
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                Layout.preferredHeight: 116
                color: md.surfaceContainer
                topLeftRadius: index % 2 ? 14 : 40
                bottomRightRadius: index % 2 ? 14 : 40
                topRightRadius: index % 2 ? 40 : 14
                bottomLeftRadius: index % 2 ? 40 : 14
                Column {
                    anchors { fill: parent; margins: 18 }
                    spacing: 4
                    Row {
                        spacing: 8
                        Icon { name: modelData[0]; size: 18; color: md.primary }
                        Label { text: modelData[1]; font.pixelSize: 13; color: md.surfaceVariantText }
                    }
                    Label {
                        width: parent.width
                        text: modelData[2]
                        font.pixelSize: 22
                        font.weight: Font.Bold
                        fontSizeMode: Text.HorizontalFit
                        minimumPixelSize: 13
                        color: modelData[4] === 2 ? md.error : modelData[4] === 1 ? md.tertiary : md.surfaceText
                    }
                    Label {
                        width: parent.width
                        text: modelData[3]
                        font.pixelSize: 12
                        elide: Text.ElideRight
                        color: md.surfaceVariantText
                    }
                }
            }
        }
    }

    Card {
        title: "Charging mode"
        glyph: "power-plug"
        lobes: 4
        Segmented {
            Layout.fillWidth: true
            size: 56
            options: app.chargeModes
            current: app.chargeMode
            onPicked: value => api.setChargeMode(value)
        }
        Hint {
            text: "Conservation keeps the battery around 60-80 % for a longer life; Rapid charges faster. "
                  + "Changing it may ask for your password."
        }
    }

    Card {
        visible: app.powerProfiles.length > 0
        title: "Power profile"
        glyph: "speedometer"
        lobes: 7
        Segmented {
            Layout.fillWidth: true
            size: 56
            options: app.powerProfiles
            current: app.powerProfile
            onPicked: value => api.setPowerProfile(value)
        }
        Hint { text: "The same modes as Fn+Q. Changing it may ask for your password." }
    }
}
