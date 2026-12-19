import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T

Window {
    id: window

    property int page: 0
    readonly property var pages: [
        {label: "Home", icon: "view-dashboard-outline", file: "HomePage.qml"},
        {label: "Lighting", icon: "keyboard-variant",
         file: ["rgb4", "spectrum", "lamparray"].includes(app.lightingKind) ? "LightingPage.qml" : "BacklightPage.qml"},
        {label: "Power", icon: "battery-heart-variant", file: "PowerPage.qml"},
        {label: "Automations", icon: "calendar-clock", file: "AutomationsPage.qml"},
        {label: "Settings", icon: "cog", file: "SettingsPage.qml"},
        {label: "System", icon: "information-outline", file: "SystemPage.qml"}]

    width: 1180
    height: Math.min(960, Screen.desktopAvailableHeight - 40)
    minimumWidth: 940
    minimumHeight: 620
    title: "Legion Control"
    color: md.surface
    visible: false
    onClosing: close => { close.accepted = false; api.hideToTray() }

    Decoration {   // seasonal snow / embers, drawn first so it stays behind everything
        anchors.fill: parent
        z: -1
        kind: app.season && app.seasonalDecorations ? app.season.decoration : ""
    }

    function show_page(index) {
        if (index !== page) {
            page = index
            scroller.contentY = 0
            arrive.restart()
        }
    }

    MouseArea {   // a click on empty space anywhere ends text editing and stops editing a single zone
        anchors.fill: parent
        onClicked: {
            window.contentItem.forceActiveFocus()
            api.selectZone(-1)
        }
    }

    // ------------------------------------------------------------------ top bar
    RowLayout {
        id: header
        anchors { left: parent.left; right: parent.right; top: parent.top; leftMargin: 18; rightMargin: 20 }
        height: 84
        spacing: 14

        // The logo, plain (no Expressive shape). A click gives it a springy hop; the Konami code
        // (up up down down left right left right B A) spins it, plays a keyboard light show and opens hidden stats.
        Item {
            id: logo
            Layout.preferredWidth: 56
            Layout.preferredHeight: 56
            property int easter: app.easterSerial || 0
            onEasterChanged: if (easter > 0) { spin.restart(); stats.open() }
            Image {
                id: logoImage
                anchors.centerIn: parent
                width: 50
                height: 50
                source: app.logo
                mipmap: true
                transformOrigin: Item.Center
                SequentialAnimation {
                    id: hop
                    NumberAnimation { target: logoImage; property: "scale"; to: 0.82; duration: 90; easing.type: Easing.OutQuad }
                    NumberAnimation { target: logoImage; property: "scale"; to: 1; duration: 520; easing.type: Easing.OutElastic
                                      easing.amplitude: 1.4; easing.period: 0.35 }
                }
                NumberAnimation {
                    id: spin
                    target: logoImage; property: "rotation"; from: 0; to: 720
                    duration: 1400; easing.type: Easing.OutBack
                }
            }
            MouseArea {
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                onClicked: { hop.restart(); api.logoClicked() }
            }
        }
        ColumnLayout {
            Layout.fillWidth: false
            spacing: 0
            Label {
                text: "Legion Control"
                font.pixelSize: 28
                font.weight: Font.ExtraBold
            }
            Label {
                text: app.device
                font.pixelSize: 13
                color: md.surfaceVariantText
            }
        }
        Rectangle {   // seasonal badge: the season's icon, with a greeting on its days
            visible: !!app.season
            Layout.alignment: Qt.AlignVCenter
            Layout.leftMargin: 6
            implicitWidth: badge.implicitWidth + 20
            implicitHeight: 32
            radius: 16
            color: md.tertiaryContainer
            Row {
                id: badge
                anchors.centerIn: parent
                spacing: 6
                Icon {
                    name: app.season ? app.season.icon : "snowflake"
                    size: 18
                    color: md.tertiaryContainerText
                    anchors.verticalCenter: parent.verticalCenter
                }
                Label {
                    visible: !!(app.season && app.season.greeting)
                    text: app.season ? app.season.greeting : ""
                    font.pixelSize: 13
                    font.weight: Font.Medium
                    color: md.tertiaryContainerText
                    anchors.verticalCenter: parent.verticalCenter
                }
            }
            Tip { text: app.season ? app.season.name + " theme (Settings → Seasonal themes)" : ""; shown: seasonHover.hovered }
            HoverHandler { id: seasonHover }
        }
        Item { Layout.fillWidth: true }
        Btn {
            visible: !!(app.update && app.update.available)
            tone: "filled"
            glyph: "download"
            text: "Update to " + (app.update ? app.update.version : "")
            onClicked: updateSheet.open()
        }
        Dropdown {
            Layout.leftMargin: 10
            options: app.themes
            current: app.theme
            onPicked: value => api.setTheme(value)
        }
        Btn {
            tone: "surface"
            glyph: app.mode === "System" ? "theme-light-dark" : app.mode === "Light" ? "weather-sunny"
                                                                                     : "weather-night"
            tip: "Appearance: " + app.mode
            onClicked: api.setMode(app.modes[(app.modes.indexOf(app.mode) + 1) % app.modes.length])
        }
    }

    // ------------------------------------------------------------------ navigation rail
    Column {
        id: rail
        anchors { left: parent.left; top: header.bottom; topMargin: 8 }
        width: 92
        spacing: 10
        Repeater {
            model: window.pages
            T.AbstractButton {
                id: item
                required property var modelData
                required property int index
                readonly property bool current: window.page === index
                width: rail.width
                height: 62
                hoverEnabled: true
                Accessible.name: modelData.label
                onClicked: window.show_page(index)
                contentItem: Item {
                    Rectangle {
                        anchors.horizontalCenter: parent.horizontalCenter
                        width: item.current ? 64 : 40
                        height: 36
                        radius: item.pressed ? 10 : 18
                        color: item.current ? md.secondaryContainer
                             : item.hovered ? md.surfaceContainerHigh : "transparent"
                        border.width: item.visualFocus ? 3 : 0
                        border.color: md.tertiary
                        Behavior on width { SpringAnimation { spring: 4; damping: 0.35; epsilon: 0.2 } }
                        Icon {
                            anchors.centerIn: parent
                            name: item.modelData.icon
                            size: 23
                            color: item.current ? md.secondaryContainerText : md.surfaceVariantText
                        }
                    }
                    Label {
                        anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 4 }
                        text: item.modelData.label
                        font.pixelSize: 12
                        font.weight: item.current ? Font.Bold : Font.Medium
                        color: item.current ? md.surfaceText : md.surfaceVariantText
                    }
                }
            }
        }
    }

    // ------------------------------------------------------------------ page
    Flickable {
        id: scroller
        anchors { left: rail.right; right: parent.right; top: header.bottom; bottom: parent.bottom; rightMargin: 20 }
        clip: true
        contentWidth: width
        contentHeight: (loader.item ? loader.item.implicitHeight : 0) + 104
        boundsBehavior: Flickable.StopAtBounds
        acceptedButtons: Qt.NoButton   // wheel and touchpad scroll; dragging stays with the controls

        Loader {
            id: loader
            width: scroller.width
            source: window.pages[window.page].file
        }
        ParallelAnimation {
            id: arrive
            NumberAnimation { target: loader; property: "opacity"; from: 0; to: 1; duration: 200 }
            NumberAnimation { target: loader; property: "y"; from: 36; to: 0; duration: 380; easing.type: Easing.OutBack }
        }
    }
    Rectangle {   // scroll position
        visible: scroller.contentHeight > scroller.height
        anchors { right: parent.right; rightMargin: 7 }
        y: scroller.y + scroller.visibleArea.yPosition * scroller.height
        width: 5
        height: scroller.visibleArea.heightRatio * scroller.height - 8
        radius: 3
        color: md.outlineVariant
    }

    // ------------------------------------------------------------------ floating toolbar
    Row {
        id: dock
        anchors { horizontalCenter: scroller.horizontalCenter; bottom: parent.bottom; bottomMargin: 18 }
        spacing: 10

        Rectangle {
            width: tools.implicitWidth + 28
            height: 64
            radius: 32
            color: md.surfaceContainerHighest
            border.width: 1
            border.color: md.outlineVariant
            MouseArea { anchors.fill: parent }
            Row {
                id: tools
                anchors.centerIn: parent
                spacing: 12
                Label {
                    anchors.verticalCenter: parent.verticalCenter
                    leftPadding: 6
                    text: "Live preview"
                    font.weight: Font.Medium
                }
                Toggle {
                    anchors.verticalCenter: parent.verticalCenter
                    active: app.live
                    onFlipped: value => api.setLive(value)
                    Accessible.name: "Live preview"
                    Tip { text: "Send every change to the keyboard straight away"; shown: parent.hovered }
                }
                Btn {
                    tone: "text"
                    selected: app.follow
                    glyph: "palette-swatch"
                    text: !app.follow ? "Follow colours"
                        : app.followSource === "material" ? "Following Material You" : "Following wallpaper"
                    tip: "Keep the keyboard on the last wallpaper or Material You colours you chose"
                    onClicked: api.toggleFollow()
                }
                Btn {
                    tone: "text"
                    glyph: app.haStatus === "Connected" || app.haStatus === "Off" ? "home-assistant"
                                                                                  : "alert-circle-outline"
                    text: app.haStatus === "Off" ? "HA off" : app.haStatus === "Connected" ? "HA connected"
                        : app.haStatus === "Connecting" ? "HA connecting" : "HA error"
                    tip: "Home Assistant link (click for settings)"
                    onClicked: window.show_page(4)
                }
            }
        }
        Btn {
            size: 64
            fontSize: 17
            tone: "filled"
            restRadius: 22
            glyph: "check"
            text: "Apply"
            onClicked: api.apply()
        }
    }

    // ------------------------------------------------------------------ status message
    Rectangle {
        id: snackbar
        property bool open: false
        anchors { horizontalCenter: dock.horizontalCenter; bottom: dock.top; bottomMargin: 12 }
        width: message.implicitWidth + 40
        height: 44
        radius: 22
        color: md.inverseSurface
        opacity: open && app.status !== "" ? 1 : 0
        scale: open ? 1 : 0.8
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: 160 } }
        Behavior on scale { SpringAnimation { spring: 4; damping: 0.35 } }
        Label {
            id: message
            anchors.centerIn: parent
            text: app.status
            color: md.inverseOnSurface
            font.weight: Font.Medium
        }
        Timer {
            id: dismiss
            interval: 3500
            onTriggered: snackbar.open = false
        }
        readonly property int serial: app.statusSerial
        onSerialChanged: {
            snackbar.open = true
            if (app.status.startsWith("Waiting"))
                dismiss.stop()
            else
                dismiss.restart()
        }
    }

    // ------------------------------------------------------------------ phone pairing
    Sheet {
        id: pairing
        title: "Connect a phone?"
        closePolicy: T.Popup.NoAutoClose
        visible: app.pairingCode !== ""
        Label {
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
            text: app.pairingPhone + " wants to connect. Allow it only if the phone shows this code:"
        }
        Label {
            Layout.alignment: Qt.AlignHCenter
            text: app.pairingCode.slice(0, 3) + " " + app.pairingCode.slice(3)
            font.pixelSize: 44
            font.weight: Font.ExtraBold
            color: md.primary
        }
        RowLayout {
            Layout.alignment: Qt.AlignRight
            Btn { tone: "text"; text: "Deny"; onClicked: api.answerPairing(app.pairingCode, false) }
            Btn { tone: "filled"; text: "Allow"; onClicked: api.answerPairing(app.pairingCode, true) }
        }
    }

    // ------------------------------------------------------------------ hidden stats (Konami code)
    Sheet {
        id: stats
        title: "You found it"
        Label {
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
            color: md.surfaceVariantText
            text: "A few numbers Legion Control has been keeping."
        }
        Repeater {
            model: app.stats || []
            RowLayout {
                required property var modelData
                Layout.fillWidth: true
                Label { Layout.fillWidth: true; text: modelData.label; color: md.surfaceVariantText; font.pixelSize: 14 }
                Label { text: modelData.value; font.pixelSize: 18; font.weight: Font.Bold; color: md.primary
                        font.features: ({"tnum": 1}) }
            }
        }
        Btn { Layout.alignment: Qt.AlignRight; tone: "filled"; text: "Nice"; onClicked: stats.close() }
    }

    // ------------------------------------------------------------------ what's new
    Sheet {
        id: whatsNewSheet
        title: "What's new in " + app.appVersion
        width: 520
        Repeater {
            model: app.whatsNew
            RowLayout {
                required property var modelData
                Layout.fillWidth: true
                spacing: 14
                Rectangle {
                    Layout.alignment: Qt.AlignTop
                    implicitWidth: 40
                    implicitHeight: 40
                    radius: 14
                    color: md.secondaryContainer
                    Icon { anchors.centerIn: parent; name: modelData.icon; size: 22; color: md.secondaryContainerText }
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    Label { text: modelData.title; font.pixelSize: 15; font.weight: Font.Medium }
                    Label {
                        Layout.fillWidth: true
                        text: modelData.text
                        wrapMode: Text.WordWrap
                        font.pixelSize: 13
                        color: md.surfaceVariantText
                    }
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            Layout.topMargin: 6
            Item { Layout.fillWidth: true }
            Btn {
                text: "Full changelog"
                tone: "surface"
                onClicked: Qt.openUrlExternally("https://legion.01blue.org/#updates")
            }
            Btn { text: "Got it"; onClicked: whatsNewSheet.close() }
        }
    }
    Timer {   // opens once the window is up after an update
        interval: 600
        running: window.visible && app.whatsNew.length > 0 && !shown
        property bool shown: false
        onTriggered: { shown = true; whatsNewSheet.open() }
    }

    // ------------------------------------------------------------------ update
    Sheet {
        id: updateSheet
        title: "Legion Control " + (app.update ? app.update.version : "")
        width: 480
        Label {
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
            color: md.surfaceVariantText
            text: "You have " + (app.update ? app.update.current : "") + ". Your settings and stats stay as they are."
        }
        T.ScrollView {
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(260, notes.implicitHeight)
            visible: !!(app.update && app.update.notes)
            clip: true
            Label {
                id: notes
                width: updateSheet.availableWidth
                wrapMode: Text.WordWrap
                textFormat: Text.MarkdownText
                text: app.update ? app.update.notes : ""
                font.pixelSize: 13
            }
        }
        Label {
            Layout.fillWidth: true
            visible: !!(app.update && app.update.state)
            wrapMode: Text.WordWrap
            color: md.primary
            text: app.update ? app.update.state : ""
        }
        Label {
            Layout.fillWidth: true
            visible: !!(app.update && !app.update.canInstall)
            wrapMode: Text.WordWrap
            font.pixelSize: 12
            color: md.surfaceVariantText
            text: "This copy wasn't installed with the online installer, so it can't update itself. " +
                  "Download the new version from the release page, or reinstall with install-online.sh."
        }
        RowLayout {
            Layout.alignment: Qt.AlignRight
            Btn { tone: "text"; text: "Later"; onClicked: updateSheet.close() }
            Btn {
                visible: !!(app.update && !app.update.canInstall)
                tone: "filled"; glyph: "open-in-new"; text: "Release page"
                onClicked: Qt.openUrlExternally(app.update.url)
            }
            Btn {
                visible: !!(app.update && app.update.canInstall)
                enabled: !(app.update && app.update.busy)
                tone: "filled"; glyph: "download"; text: "Update and restart"
                onClicked: api.installUpdate()
            }
        }
    }
}
