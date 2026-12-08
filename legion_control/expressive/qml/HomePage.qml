import QtQuick
import QtQuick.Layouts

// The dashboard, laid out like Lenovo Legion Toolkit's: sensors, then the Power, Graphics, Display and Other groups.
ColumnLayout {
    id: page
    objectName: "homePage"
    spacing: 16

    readonly property bool wide: width >= 880
    readonly property var cpu: app.sensorData.cpu || ({})
    readonly property var gpu: app.sensorData.gpu || ({})

    Component.onCompleted: api.homeActive(true)
    Component.onDestruction: api.homeActive(false)

    function openEditor() { editor.open() }

    // ------------------------------------------------------------------ item values
    function profileLabel(value) {
        for (const p of app.powerProfiles) if (p.value === value) return p.label
        return value
    }
    function optionsFor(key) {
        if (key === "power_mode") return app.powerProfiles.map(p => p.label)
        if (key === "battery_mode") return app.chargeModeNames
        if (key === "refresh_rate") return app.refreshRates.map(r => r.label)
        if (key === "resolution") return app.resolutions
        if (key === "dpi_scale") return app.scales
        return []
    }
    function currentFor(key) {
        if (key === "power_mode") return profileLabel(app.powerProfile)
        if (key === "battery_mode") return app.chargeMode
        if (key === "refresh_rate") return app.refreshRate > 0 ? app.refreshRate + " Hz" : ""
        if (key === "resolution") return app.resolution
        if (key === "dpi_scale") return app.scale
        return ""
    }
    function pick(key, label) {
        if (key === "power_mode") {
            for (const p of app.powerProfiles) if (p.label === label) api.setPowerProfile(p.value)
        } else if (key === "battery_mode") api.setChargeMode(label)
        else if (key === "refresh_rate") api.setRefreshRate(parseInt(label))
        else if (key === "resolution") api.setResolution(label)
        else if (key === "dpi_scale") api.setScale(label)
    }
    function toggleOn(key) {
        return key === "microphone" ? app.micMuted === false : app.toggleStates[key] === true
    }
    function flip(key, value) {
        if (key === "microphone") api.setMicMuted(!value)
        else api.setDeviceToggle(key, value)
    }
    function value(v, unit) { return v === null || v === undefined ? "—" : v + unit }

    // ------------------------------------------------------------------ sensors
    component Meter: ColumnLayout {
        id: meter
        property string label
        property string text
        property real fraction: -1
        Layout.fillWidth: true
        spacing: 4
        RowLayout {
            Layout.fillWidth: true
            Label { Layout.fillWidth: true; text: meter.label; font.pixelSize: 13; color: md.surfaceVariantText }
            Label { text: meter.text; font.pixelSize: 15; font.weight: Font.Bold; font.features: ({"tnum": 1}) }
        }
        WavyBar {
            Layout.fillWidth: true
            visible: meter.fraction >= 0
            value: Math.max(0, Math.min(1, meter.fraction))
            wavy: false
            color: meter.fraction > 0.85 ? md.error : md.primary
        }
    }

    GridLayout {
        visible: app.homeSensors
        Layout.fillWidth: true
        columns: page.wide ? 2 : 1
        columnSpacing: 16
        rowSpacing: 16

        Card {
            Layout.fillWidth: true
            Layout.preferredWidth: 1
            Layout.alignment: Qt.AlignTop
            title: "CPU"
            glyph: "cpu-64-bit"
            lobes: 8
            Meter { label: "Utilisation"; text: page.value(page.cpu.use, " %"); fraction: (page.cpu.use || 0) / 100 }
            Meter { label: "Clock"; text: page.value(page.cpu.clock, " MHz") }
            Meter { label: "Temperature"; text: page.value(page.cpu.temp, " °C"); fraction: (page.cpu.temp || 0) / 100 }
            Meter {
                label: "Fan"
                text: page.value(page.cpu.fan, " rpm")
                fraction: (page.cpu.fan || 0) / (app.sensorData.fan_scale || 5500)
            }
        }
        Card {
            Layout.fillWidth: true
            Layout.preferredWidth: 1
            Layout.alignment: Qt.AlignTop
            title: "GPU"
            glyph: "expansion-card"
            lobes: 6
            Label {
                visible: page.gpu.state === "suspended"
                Layout.fillWidth: true
                text: "Asleep, saving power. It wakes when a game or app needs it."
                font.pixelSize: 13
                color: md.surfaceVariantText
                wrapMode: Text.WordWrap
            }
            Meter {
                visible: page.gpu.state === "active"
                label: "Utilisation"
                text: page.value(page.gpu.use, " %")
                fraction: (page.gpu.use || 0) / 100
            }
            Meter {
                visible: page.gpu.state === "active"
                label: "Clock / memory"
                text: page.value(page.gpu.clock, "") + " / " + page.value(page.gpu.memclock, " MHz")
            }
            Meter { visible: page.gpu.state === "active"; label: "Power"; text: page.value(page.gpu.power, " W") }
            Meter { label: "Temperature"; text: page.value(page.gpu.temp, " °C"); fraction: (page.gpu.temp || 0) / 100 }
            Meter {
                label: "Fan"
                text: page.value(page.gpu.fan, " rpm")
                fraction: (page.gpu.fan || 0) / (app.sensorData.fan_scale || 5500)
            }
        }
    }

    // ------------------------------------------------------------------ groups: Power and Graphics | Display and Other
    component Group: ColumnLayout {
        id: group
        property var model: ({name: "", items: []})
        visible: model.items.length > 0
        Layout.fillWidth: true
        spacing: 8
        Label {
            Layout.leftMargin: 8
            text: group.model.name
            font.pixelSize: 18
            font.weight: Font.Bold
            color: md.primary
        }
        Repeater {
            model: group.model.items
            Rectangle {
                id: item
                required property var modelData
                required property int index
                Layout.fillWidth: true
                implicitHeight: Math.max(76, row.implicitHeight + 28)
                color: md.surfaceContainer
                readonly property int count: group.model.items.length
                topLeftRadius: index === 0 ? 28 : 8
                topRightRadius: index === 0 ? 28 : 8
                bottomLeftRadius: index === count - 1 ? 28 : 8
                bottomRightRadius: index === count - 1 ? 28 : 8

                RowLayout {
                    id: row
                    anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter
                              leftMargin: 16; rightMargin: 16 }
                    spacing: 14
                    Rectangle {
                        Layout.preferredWidth: 40
                        Layout.preferredHeight: 40
                        radius: 20
                        color: md.secondaryContainer
                        Icon { anchors.centerIn: parent; name: item.modelData.icon; size: 20; color: md.secondaryContainerText }
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        Label { Layout.fillWidth: true; text: item.modelData.label; font.pixelSize: 15; font.weight: Font.Medium }
                        Label {
                            Layout.fillWidth: true
                            text: item.modelData.hint
                            font.pixelSize: 12
                            color: md.surfaceVariantText
                            wrapMode: Text.WordWrap
                            maximumLineCount: 2
                            elide: Text.ElideRight
                        }
                    }
                    Dropdown {
                        visible: item.modelData.kind === "select"
                        field: true
                        size: 40
                        options: visible ? page.optionsFor(item.modelData.key) : []
                        current: visible ? page.currentFor(item.modelData.key) : ""
                        onPicked: value => page.pick(item.modelData.key, value)
                    }
                    Toggle {
                        visible: item.modelData.kind === "toggle"
                        active: visible && page.toggleOn(item.modelData.key)
                        Accessible.name: item.modelData.label
                        onFlipped: value => page.flip(item.modelData.key, value)
                    }
                    Btn {
                        visible: item.modelData.kind === "button"
                        glyph: "monitor-off"
                        text: "Turn off"
                        onClicked: api.screensOff()
                    }
                    Rectangle {
                        visible: item.modelData.kind === "status"
                        implicitWidth: statusText.implicitWidth + 28
                        implicitHeight: 32
                        radius: 16
                        color: app.dgpuState === "active" ? md.tertiaryContainer : md.surfaceContainerHighest
                        Label {
                            id: statusText
                            anchors.centerIn: parent
                            text: app.dgpuState === "active" ? "Active" : app.dgpuState === "suspended" ? "Asleep" : "—"
                            font.pixelSize: 13
                            font.weight: Font.Medium
                            color: app.dgpuState === "active" ? md.tertiaryContainerText : md.surfaceVariantText
                        }
                    }
                }
            }
        }
    }

    GridLayout {
        Layout.fillWidth: true
        columns: page.wide ? 2 : 1
        columnSpacing: 16
        rowSpacing: 16
        ColumnLayout {
            Layout.fillWidth: true
            Layout.preferredWidth: 1
            Layout.alignment: Qt.AlignTop
            spacing: 20
            Group { model: app.homeGroups[0] || ({name: "", items: []}) }
            Group { model: app.homeGroups[1] || ({name: "", items: []}) }
        }
        ColumnLayout {
            Layout.fillWidth: true
            Layout.preferredWidth: 1
            Layout.alignment: Qt.AlignTop
            spacing: 20
            Group { model: app.homeGroups[2] || ({name: "", items: []}) }
            Group { model: app.homeGroups[3] || ({name: "", items: []}) }
        }
    }

    Btn {
        Layout.alignment: Qt.AlignHCenter
        Layout.topMargin: 4
        tone: "tonal"
        glyph: "pencil"
        text: "Edit dashboard"
        onClicked: editor.open()
    }

    // ------------------------------------------------------------------ editor
    Sheet {
        id: editor
        title: "Edit dashboard"
        width: 560

        SwitchRow {
            title: "Sensors"
            hint: "CPU and GPU readings at the top, refreshed while this page is open."
            active: app.homeSensors
            onFlipped: value => api.homeSensors(value)
        }

        Flickable {
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(contentHeight, 470)
            contentHeight: groupsColumn.implicitHeight
            clip: true
            boundsBehavior: Flickable.StopAtBounds

            ColumnLayout {
                id: groupsColumn
                width: parent.width
                spacing: 6
                Repeater {
                    model: app.homeGroups
                    ColumnLayout {
                        id: editGroup
                        required property var modelData
                        Layout.fillWidth: true
                        spacing: 2
                        Label {
                            Layout.topMargin: 10
                            text: editGroup.modelData.name
                            font.pixelSize: 15
                            font.weight: Font.Bold
                            color: md.primary
                        }
                        Repeater {
                            model: editGroup.modelData.all
                            RowLayout {
                                id: editRow
                                required property var modelData
                                required property int index
                                Layout.fillWidth: true
                                spacing: 4
                                Icon { name: editRow.modelData.icon; size: 18; color: md.surfaceVariantText }
                                Label {
                                    Layout.fillWidth: true
                                    Layout.leftMargin: 6
                                    text: editRow.modelData.label + (editRow.modelData.available ? "" : " (not available)")
                                    font.pixelSize: 14
                                    color: editRow.modelData.available ? md.surfaceText : md.surfaceVariantText
                                }
                                Btn {
                                    tone: "text"; glyph: "arrow-up"; size: 34; tip: "Move up"
                                    enabled: editRow.index > 0
                                    onClicked: api.homeMove(editGroup.modelData.name, editRow.modelData.key, -1)
                                }
                                Btn {
                                    tone: "text"; glyph: "arrow-down"; size: 34; tip: "Move down"
                                    enabled: editRow.index < editGroup.modelData.all.length - 1
                                    onClicked: api.homeMove(editGroup.modelData.name, editRow.modelData.key, 1)
                                }
                                Btn {
                                    tone: "text"; glyph: "close"; size: 34; tip: "Remove from the dashboard"
                                    onClicked: api.homeRemove(editGroup.modelData.name, editRow.modelData.key)
                                }
                            }
                        }
                        Dropdown {
                            visible: app.homeSpare.length > 0
                            field: true
                            size: 36
                            Layout.topMargin: 2
                            options: app.homeSpare.map(i => i.label)
                            current: "Add to " + editGroup.modelData.name + "…"
                            onPicked: value => {
                                for (const i of app.homeSpare)
                                    if (i.label === value) api.homeAdd(editGroup.modelData.name, i.key)
                            }
                        }
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Btn { tone: "text"; glyph: "restore"; text: "Reset to Legion Toolkit's layout"; onClicked: api.homeReset() }
            Item { Layout.fillWidth: true }
            Btn { tone: "filled"; glyph: "check"; text: "Done"; onClicked: editor.close() }
        }
    }
}
