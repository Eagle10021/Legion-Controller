import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T

ColumnLayout {
    spacing: 16
    Component.onCompleted: api.loadSystemInfo()

    Timer {
        interval: 5000
        repeat: true
        running: parent.visible && parent.Window.visibility !== Window.Hidden
        onTriggered: api.refreshSystemInfo()
    }

    Card {
        title: "Updates"
        glyph: "update"
        lobes: 7
        RowLayout {
            Layout.fillWidth: true
            spacing: 12
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2
                Label {
                    text: "Version " + (app.update ? app.update.current : "")
                    font.pixelSize: 16
                    font.weight: Font.Bold
                }
                Label {
                    Layout.fillWidth: true
                    wrapMode: Text.WordWrap
                    color: md.surfaceVariantText
                    font.pixelSize: 13
                    text: !app.update ? "" : app.update.state ? app.update.state
                          : app.update.available ? "Version " + app.update.version + " is available."
                          : "Checks GitHub for new releases twice a day."
                }
            }
            Btn {
                visible: !!(app.update && app.update.available)
                tone: "filled"; glyph: "download"; text: "Update"
                onClicked: updateSheet.open()
            }
            Btn {
                tone: "tonal"; glyph: "refresh"; text: "Check now"
                enabled: !(app.update && app.update.busy)
                onClicked: api.checkUpdate()
            }
        }
        SwitchRow {
            title: "Check for updates automatically"
            hint: "Asks GitHub for the latest version shortly after start and twice a day. Only the version number is fetched; nothing about this laptop is sent."
            active: !!(app.update && app.update.autoCheck)
            onFlipped: value => api.setAutoUpdateCheck(value)
        }
    }

    // ------------------------------------------------------------------ structural support (loaf.py)
    Card {
        title: "Structural support"
        glyph: app.structure && (!app.structure.present || (app.structure.checked && !app.structure.ok))
               ? "alert-circle-outline" : "check"
        lobes: 9
        RowLayout {
            Layout.fillWidth: true
            spacing: 16
            // The loaf on a white tile, or its empty outline when it's gone
            Rectangle {
                Layout.preferredWidth: 88
                Layout.preferredHeight: 66
                radius: 16
                color: app.structure && app.structure.present ? "white" : "transparent"
                border.width: app.structure && app.structure.present ? 0 : 2
                border.color: md.error
                Image {
                    anchors.fill: parent
                    anchors.margins: 4
                    visible: !!(app.structure && app.structure.present)
                    source: app.structure ? app.structure.loaf : ""
                    fillMode: Image.PreserveAspectFit
                    sourceSize: Qt.size(176, 176)
                    smooth: true; mipmap: true
                }
                Label {
                    anchors.centerIn: parent
                    visible: !(app.structure && app.structure.present)
                    text: "?"
                    font.pixelSize: 28
                    font.weight: Font.Bold
                    color: md.error
                }
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2
                Label {
                    Layout.fillWidth: true
                    wrapMode: Text.WordWrap
                    font.pixelSize: 16
                    font.weight: Font.Bold
                    color: !app.structure ? md.surfaceText
                           : !app.structure.present || (app.structure.checked && !app.structure.ok) ? md.error : md.surfaceText
                    text: !app.structure ? ""
                          : !app.structure.present ? "Senko_Loaf.png is missing"
                          : app.structure.checked && !app.structure.ok
                            ? "Senko Loaf found cracks: this copy differs from the release"
                          : app.structure.fork ? "Senko Loaf is holding up a fork (" + app.structure.repo + ")"
                          : "Senko Loaf is holding the app up"
                }
                Label {
                    Layout.fillWidth: true
                    wrapMode: Text.WordWrap
                    color: md.surfaceVariantText
                    font.pixelSize: 13
                    text: !app.structure ? "" : app.structure.busy ? "Asking GitHub…" : app.structure.summary
                }
                Label {
                    Layout.fillWidth: true
                    visible: !!(app.structure && app.structure.details.length)
                    wrapMode: Text.WordWrap
                    color: md.surfaceVariantText
                    font.pixelSize: 12
                    font.family: "monospace"
                    text: app.structure ? app.structure.details.join("\n") : ""
                }
            }
        }
        RowLayout {
            spacing: 8
            Btn {
                visible: !!(app.structure && !app.structure.present)
                tone: "filled"; glyph: "download"; text: "Put it back"
                enabled: !(app.structure && app.structure.busy)
                onClicked: api.putLoafBack()
            }
            Btn {
                tone: "tonal"; glyph: "refresh"; text: "Check against GitHub"
                enabled: !(app.structure && app.structure.busy)
                onClicked: api.checkStructure()
            }
        }
        Hint {
            Layout.fillWidth: true
            text: "Compares every file of the app with its release on GitHub, so you can see whether anything was changed after it was installed. A fork is checked against its own releases. Whoever can change the app can also change this check, so for proof, use the command under Help on legion.01blue.org, which runs none of the app's code."
        }
    }

    Card {
        title: "System information"
        glyph: "information-outline"
        lobes: 12

        RowLayout {
            visible: app.systemLoading
            spacing: 14
            MorphShape {
                Layout.preferredWidth: 40
                Layout.preferredHeight: 40
                morphing: app.systemLoading
                color: md.primary
                RotationAnimation on rotation { from: 0; to: 360; duration: 4000; loops: Animation.Infinite }
            }
            Label { text: "Loading hardware details..."; color: md.surfaceVariantText }
        }
        ColumnLayout {
            spacing: 4
            Repeater {
                model: app.systemRows
                Rectangle {
                    required property var modelData
                    required property int index
                    Layout.fillWidth: true
                    implicitHeight: Math.max(modelData.image ? 64 : 52, value.implicitHeight + 28)
                    color: md.surfaceContainerHigh
                    topLeftRadius: index === 0 ? 20 : 6
                    topRightRadius: topLeftRadius
                    bottomLeftRadius: index === app.systemRows.length - 1 ? 20 : 6
                    bottomRightRadius: bottomLeftRadius
                    Label {
                        anchors { left: parent.left; leftMargin: 18; verticalCenter: parent.verticalCenter }
                        text: modelData.name
                        font.weight: Font.Bold
                        color: md.primary
                    }
                    Label {
                        id: value
                        anchors { left: parent.left; leftMargin: 180; right: parent.right
                                  rightMargin: modelData.image ? 90 : 18; verticalCenter: parent.verticalCenter }
                        text: modelData.value
                        wrapMode: Text.WordWrap
                    }
                    // The load-bearing loaf itself (see loaf.py)
                    Rectangle {
                        visible: !!modelData.image
                        anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
                        width: 64; height: 48; radius: 12
                        color: "white"
                        Image {
                            anchors.fill: parent
                            anchors.margins: 3
                            source: modelData.image || ""
                            fillMode: Image.PreserveAspectFit
                            sourceSize: Qt.size(128, 128)
                            smooth: true; mipmap: true
                        }
                    }
                }
            }
        }
    }

    // ------------------------------------------------------------------ reports
    Card {
        title: "Report"
        glyph: "bug-outline"
        lobes: 8

        Hint { text: "Something not working, an idea, or a keyboard whose colours the app can't change yet? Reports go to the project's GitHub page; nothing is sent until you submit it there." }
        Btn {
            tone: "filled"
            glyph: "send"
            text: "Report something"
            onClicked: { report.step = "choose"; report.open() }
        }
    }

    component Choice: Btn {
        property string hint
        property string label
        Layout.fillWidth: true
        tone: "surface"
        size: 72
        restRadius: 20
        contentItem: RowLayout {
            spacing: 14
            Icon { Layout.leftMargin: 18; name: parent.parent.glyph; size: 24; color: parent.parent.ink }
            ColumnLayout {
                Layout.fillWidth: true
                Layout.rightMargin: 18
                spacing: 2
                Label { Layout.fillWidth: true; text: parent.parent.parent.label; font.pixelSize: 15; font.weight: Font.Medium }
                Label {
                    Layout.fillWidth: true
                    text: parent.parent.parent.hint
                    font.pixelSize: 12
                    color: md.surfaceVariantText
                    wrapMode: Text.WordWrap
                }
            }
        }
    }

    Sheet {
        id: report
        objectName: "reportSheet"
        width: 520
        closePolicy: step === "naming" ? T.Popup.NoAutoClose : T.Popup.CloseOnEscape | T.Popup.CloseOnPressOutside
        title: step === "choose" ? "What would you like to report?"
             : step === "permission" ? (perKey ? "Per-key keyboard report" : "Keyboard lighting report")
             : step === "naming" ? "Which key is white?" : "Report ready"

        property string step: "choose"
        property var state: ({})
        readonly property bool perKey: app.lightingKind === "spectrum"
        // Every keyboard but the supported 4-zone one: unknown RGB chips (24-zone, LampArray) report their devices
        readonly property bool canReport: app.lightingKind !== "rgb4"

        function show(s) { state = s; step = s.step; if (step === "naming") answer.take() }
        onClosed: if (step === "naming") api.reportFinish()

        // choose
        ColumnLayout {
            visible: report.step === "choose"
            Layout.fillWidth: true
            spacing: 8
            Choice {
                glyph: "bug-outline"
                label: "A problem"
                hint: "Opens a GitHub issue with this laptop's model, keyboard, OS and kernel filled in."
                onClicked: { api.reportIssue("problem"); report.close() }
            }
            Choice {
                glyph: "lightbulb-on-outline"
                label: "An idea"
                hint: "Suggest something for Legion Control."
                onClicked: { api.reportIssue("idea"); report.close() }
            }
            Choice {
                glyph: "keyboard-variant"
                label: report.perKey ? "My per-key keyboard" : "My keyboard's lighting"
                enabled: report.canReport
                opacity: enabled ? 1 : 0.5
                hint: report.perKey ? "Reads the keyboard's key map and lets you name each key, to help add per-key colours."
                    : app.lightingKind === "lamparray" ? "Reads the keyboard's lamps and where they are, to check the four zones line up."
                    : report.canReport ? "Colours Legion Control can't change, such as a 24-zone keyboard? Lists this laptop's "
                                         + "lighting devices so support can be added. Found so far: " + app.model.lighting_label + "."
                    : "This laptop's 4-zone keyboard is already supported."
                onClicked: report.step = "permission"
            }
        }

        // permission
        ColumnLayout {
            visible: report.step === "permission"
            Layout.fillWidth: true
            spacing: 12
            Label {
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                font.pixelSize: 14
                text: "With your permission, Legion Control will:"
            }
            Label {
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                font.pixelSize: 13
                color: md.surfaceVariantText
                text: (report.perKey
                       ? "• read your laptop's model and what the keyboard chip reports (its key grid and saved effects)\n"
                         + "• then light one key at a time in white so you can type what is printed on it; your lighting is "
                         + "put back afterwards, and you can stop at any time and carry on later\n"
                       : "• read your laptop's model and list its HID and USB devices (ids, names and report layout), "
                         + "to see which chip drives the keyboard lighting; nothing is written to the keyboard\n")
                      + "• save it to " + "~/legion-keyboard-report.json and copy it, ready to paste into the GitHub form\n\n"
                      + "No user name, host name or anything personal is included, and nothing is sent until you submit the form."
            }
            RowLayout {
                Layout.fillWidth: true
                Btn { tone: "text"; text: "Cancel"; onClicked: report.close() }
                Item { Layout.fillWidth: true }
                Btn { tone: report.perKey ? "tonal" : "filled"; text: report.perKey ? "Only read" : "Allow and read"
                      onClicked: report.show(api.reportStart(false)) }
                Btn { tone: "filled"; glyph: "check"; text: "Allow and start"; visible: report.perKey
                      onClicked: report.show(api.reportStart(true)) }
            }
        }

        // naming
        ColumnLayout {
            visible: report.step === "naming"
            Layout.fillWidth: true
            spacing: 12
            Label {
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                font.pixelSize: 13
                color: md.surfaceVariantText
                text: "One light on the keyboard is white and the rest are dim blue. Type what is printed on the white key "
                      + "(Esc, F1, A, Space, Numpad 7 ...) and press Enter. Skip it if nothing is lit or you can't see it."
            }
            WavyBar {
                Layout.fillWidth: true
                value: report.state.total ? (report.state.index - 1) / report.state.total : 0
            }
            Label {
                text: "Light " + report.state.index + " of " + report.state.total + "  (code " + report.state.code + ")"
                font.pixelSize: 13
                font.weight: Font.Medium
                color: md.primary
            }
            Field {
                id: answer
                Layout.fillWidth: true
                label: "Printed on the white key"
                onEntered: text => { answer.text = ""; report.show(api.reportAnswer(text)) }
            }
            RowLayout {
                Layout.fillWidth: true
                Btn { tone: "text"; glyph: "arrow-left"; text: "Back"; enabled: report.state.index > 1
                      onClicked: { report.show(api.reportBack()) } }
                Btn { tone: "text"; glyph: "skip-next"; text: "Skip"
                      onClicked: { answer.text = ""; report.show(api.reportAnswer("")) } }
                Item { Layout.fillWidth: true }
                Btn { tone: "tonal"; glyph: "check"; text: "Finish for now"; onClicked: report.show(api.reportFinish()) }
            }
        }

        // send
        ColumnLayout {
            visible: report.step === "send"
            Layout.fillWidth: true
            spacing: 12
            Label {
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                font.pixelSize: 14
                text: app.lightingKind === "lamparray" ? "The report lists the keyboard's lamps and the laptop's lighting devices; it is saved to "
                                                         + report.state.file + " and copied, so you can paste it into the form."
                      : !report.perKey ? "Legion Control can't change this keyboard's colours yet. The report lists the laptop's "
                                       + "lighting devices; it is saved to " + report.state.file + " and copied, so you can "
                                       + "paste it into the form."
                      : !report.state.found ? "The keyboard chip didn't answer, so only the laptop details were saved. Sending it still helps."
                      : report.state.named + " of " + report.state.keys + " lights named. The report is saved to "
                        + report.state.file + " and copied, so you can paste it into the form."
            }
            Hint { visible: report.perKey
                   text: "Your keyboard lighting is back to normal. Run the report again any time to name the rest." }
            RowLayout {
                Layout.fillWidth: true
                Btn { tone: "text"; text: "Close"; onClicked: report.close() }
                Item { Layout.fillWidth: true }
                Btn { tone: "filled"; glyph: "open-in-new"; text: "Open the GitHub form"; onClicked: api.reportOpenForm() }
            }
        }
    }
}
