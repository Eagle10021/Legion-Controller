import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: page
    objectName: "automationsPage"
    spacing: 16

    function openEditor(index) { editor.edit(app.automations[index]) }

    // ------------------------------------------------------------------ helpers
    function triggerIcon(type) {
        for (const t of app.autoTriggers) if (t.value === type) return t.icon
        return "play"
    }
    function labelsOf(list) { return list.map(o => o.label) }
    function valueOfLabel(list, label) {
        for (const o of list) if (o.label === label) return o.value
        return undefined
    }
    function labelOfValue(list, value) {
        for (const o of list) if (o.value === value) return o.label
        return ""
    }

    Card {
        title: "Automations"
        glyph: "calendar-clock"
        lobes: 8
        Hint {
            text: "Like Legion Toolkit's automations: when the charger is plugged in or out, the lid opens or closes, "
                  + "or at a time of day, run a list of steps. They run while Legion Control is open (it starts in "
                  + "the tray with your desktop)."
        }
        RowLayout {
            Layout.fillWidth: true
            Item { Layout.fillWidth: true }
            Btn { tone: "filled"; glyph: "plus"; text: "New automation"; onClicked: picker.open() }
        }
    }

    Repeater {
        model: app.automations
        Rectangle {
            id: ruleCard
            required property var modelData
            required property int index
            Layout.fillWidth: true
            implicitHeight: ruleRow.implicitHeight + 40
            radius: 28
            color: modelData.enabled ? md.surfaceContainer : md.surfaceContainerLow
            opacity: modelData.enabled ? 1 : 0.7

            RowLayout {
                id: ruleRow
                anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 20 }
                spacing: 16
                MorphShape {
                    Layout.preferredWidth: 52
                    Layout.preferredHeight: 52
                    lobes: 4 + (ruleCard.index % 5)
                    depth: 0.08
                    color: md.secondaryContainer
                    Icon {
                        anchors.centerIn: parent
                        name: page.triggerIcon(ruleCard.modelData.trigger.type)
                        size: 24
                        color: md.secondaryContainerText
                    }
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    Label {
                        Layout.fillWidth: true
                        text: ruleCard.modelData.name || ruleCard.modelData.when
                        font.pixelSize: 17
                        font.weight: Font.Bold
                        elide: Text.ElideRight
                    }
                    Label {
                        Layout.fillWidth: true
                        visible: ruleCard.modelData.name !== ""
                        text: ruleCard.modelData.when
                        font.pixelSize: 13
                        color: md.surfaceVariantText
                    }
                    Label {
                        Layout.fillWidth: true
                        text: ruleCard.modelData.summary
                        font.pixelSize: 13
                        color: md.surfaceVariantText
                        wrapMode: Text.WordWrap
                    }
                }
                Btn { tone: "text"; glyph: "play"; tip: "Run now"; onClicked: api.runAutomation(ruleCard.modelData.id) }
                Btn { tone: "text"; glyph: "pencil"; tip: "Edit"; onClicked: editor.edit(ruleCard.modelData) }
                Toggle {
                    active: ruleCard.modelData.enabled
                    Accessible.name: "Enabled"
                    onFlipped: value => {
                        const rule = JSON.parse(JSON.stringify(ruleCard.modelData))
                        rule.enabled = value
                        api.saveAutomation(rule)
                    }
                }
            }
        }
    }

    Label {
        visible: app.automations.length === 0
        Layout.alignment: Qt.AlignHCenter
        Layout.topMargin: 24
        text: "No automations yet."
        color: md.surfaceVariantText
    }

    // ------------------------------------------------------------------ new automation: pick the trigger
    Sheet {
        id: picker
        title: "When should it run?"
        Repeater {
            model: app.autoTriggers
            Btn {
                required property var modelData
                Layout.fillWidth: true
                tone: "surface"
                size: 52
                glyph: modelData.icon
                text: modelData.label
                onClicked: {
                    picker.close()
                    const id = api.addAutomation(modelData.value)
                    for (const r of app.automations) if (r.id === id) editor.edit(r, true)
                }
            }
        }
        Btn { Layout.alignment: Qt.AlignRight; tone: "text"; text: "Cancel"; onClicked: picker.close() }
    }

    // ------------------------------------------------------------------ editor
    Sheet {
        id: editor
        title: "Automation"
        width: 560

        property var draft: ({trigger: {type: "ac_on", time: "22:00", days: []}, steps: [], name: "", enabled: true})
        property string stepType: "power_profile"
        property bool isNew: false
        property bool saved: false

        // A new automation closed without saving is removed again
        onClosed: if (isNew && !saved) api.deleteAutomation(draft.id)

        function edit(rule, fresh) {
            isNew = fresh === true
            saved = false
            draft = JSON.parse(JSON.stringify(rule))
            if (!draft.trigger.days) draft.trigger.days = [0, 1, 2, 3, 4, 5, 6]
            if (!draft.trigger.time) draft.trigger.time = "22:00"
            nameField.text = draft.name || ""
            timeField.text = draft.trigger.time
            open()
        }
        function touch() { draft = JSON.parse(JSON.stringify(draft)) }
        function addStep(step) { draft.steps.push(step); touch() }

        Field {
            id: nameField
            Layout.fillWidth: true
            label: "Name (optional)"
            onCommitted: t => { editor.draft.name = t; editor.touch() }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 12
            Label { Layout.fillWidth: true; text: "When"; font.pixelSize: 15 }
            Dropdown {
                field: true
                options: page.labelsOf(app.autoTriggers)
                current: page.labelOfValue(app.autoTriggers, editor.draft.trigger.type)
                onPicked: value => { editor.draft.trigger.type = page.valueOfLabel(app.autoTriggers, value); editor.touch() }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            visible: editor.draft.trigger.type === "time"
            spacing: 10
            Field {
                id: timeField
                Layout.preferredWidth: 140
                label: "Time (24 h, HH:MM)"
                invalid: !/^([01]\d|2[0-3]):[0-5]\d$/.test(text)
                onCommitted: t => { if (/^([01]\d|2[0-3]):[0-5]\d$/.test(t)) { editor.draft.trigger.time = t; editor.touch() } }
            }
            Flow {
                Layout.fillWidth: true
                spacing: 6
                Repeater {
                    model: app.dayNames
                    Btn {
                        required property string modelData
                        required property int index
                        size: 36
                        text: modelData
                        selected: editor.draft.trigger.days.indexOf(index) >= 0
                        tone: selected ? "filled" : "surface"
                        onClicked: {
                            const days = editor.draft.trigger.days
                            const at = days.indexOf(index)
                            if (at >= 0) days.splice(at, 1); else days.push(index)
                            days.sort()
                            editor.touch()
                        }
                    }
                }
            }
        }

        Label { text: "Steps"; font.pixelSize: 15; font.weight: Font.Bold }
        Repeater {
            model: editor.draft.steps
            RowLayout {
                required property var modelData
                required property int index
                Layout.fillWidth: true
                spacing: 8
                Icon { name: "arrow-right"; size: 18; color: md.primary }
                Label {
                    Layout.fillWidth: true
                    text: modelData.text || stepText(modelData)
                    font.pixelSize: 14
                    function stepText(s) {
                        if (s.type === "power_profile") return "Power profile: " + page.labelOfValue(app.powerProfiles, s.value)
                        if (s.type === "charge_mode") return "Charging: " + s.value
                        if (s.type === "lighting") return s.value === "off" ? "Keyboard off" : "Lighting: " + s.value
                        if (s.type === "refresh_rate") return "Built-in screen: " + s.value + " Hz"
                        if (s.type === "toggle") {
                            for (const t of app.deviceToggles) if (t.key === s.key) return t.label + ": " + (s.value ? "on" : "off")
                            return s.key + ": " + (s.value ? "on" : "off")
                        }
                        if (s.type === "mic") return s.value ? "Microphone muted" : "Microphone on"
                        return s.type
                    }
                }
                Btn {
                    tone: "text"
                    glyph: "delete-outline"
                    tip: "Remove step"
                    onClicked: { editor.draft.steps.splice(index, 1); editor.touch() }
                }
            }
        }
        Label {
            visible: editor.draft.steps.length === 0
            text: "No steps yet. Add one below."
            font.pixelSize: 13
            color: md.surfaceVariantText
        }

        // add a step: pick the kind, then its value
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: addRow.implicitHeight + 24
            radius: 20
            color: md.surfaceContainer
            GridLayout {
                id: addRow
                anchors { fill: parent; margins: 12 }
                columns: 3
                columnSpacing: 8
                rowSpacing: 4
                Label { text: "Add a step: change"; font.pixelSize: 12; color: md.surfaceVariantText }
                Label { text: "to"; font.pixelSize: 12; color: md.surfaceVariantText }
                Item { width: 1; height: 1 }
                Dropdown {
                    field: true
                    options: page.labelsOf(app.autoStepTypes)
                    current: page.labelOfValue(app.autoStepTypes, editor.stepType)
                    onPicked: value => editor.stepType = page.valueOfLabel(app.autoStepTypes, value)
                }
                Dropdown {
                    id: valueBox
                    field: true
                    Layout.fillWidth: true
                    readonly property var choices: {
                        const t = editor.stepType
                        if (t === "power_profile") return app.powerProfiles.map(p => ({label: p.label, value: p.value}))
                        if (t === "charge_mode") return app.chargeModeNames.map(m => ({label: m, value: m}))
                        if (t === "lighting") return [{label: "Keyboard off", value: "off"}].concat(
                            app.profiles.map(p => ({label: "Profile: " + p, value: p})))
                        if (t === "refresh_rate") return app.refreshRates.map(r => ({label: r.label, value: r.value}))
                        if (t === "toggle") {
                            let out = []
                            for (const d of app.deviceToggles) {
                                out.push({label: d.label + " on", value: {key: d.key, value: true}})
                                out.push({label: d.label + " off", value: {key: d.key, value: false}})
                            }
                            return out
                        }
                        if (t === "mic") return [{label: "Muted", value: true}, {label: "On", value: false}]
                        return []
                    }
                    options: choices.map(c => c.label)
                    current: choices.length ? choices[0].label : ""
                    onChoicesChanged: current = choices.length ? choices[0].label : ""
                    onPicked: value => current = value
                }
                Btn {
                    tone: "tonal"
                    glyph: "plus"
                    text: "Add"
                    enabled: valueBox.choices.length > 0
                    onClicked: {
                        const pick = valueBox.choices.find(c => c.label === valueBox.current) || valueBox.choices[0]
                        if (editor.stepType === "toggle")
                            editor.addStep({type: "toggle", key: pick.value.key, value: pick.value.value})
                        else
                            editor.addStep({type: editor.stepType, value: pick.value})
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Btn {
                tone: "text"
                glyph: "delete-outline"
                text: "Delete"
                onClicked: { api.deleteAutomation(editor.draft.id); editor.close() }
            }
            Item { Layout.fillWidth: true }
            Btn { tone: "text"; text: "Cancel"; onClicked: editor.close() }
            Btn {
                tone: "filled"
                glyph: "check"
                text: "Save"
                onClicked: {
                    editor.draft.name = nameField.text.trim()
                    if (/^([01]\d|2[0-3]):[0-5]\d$/.test(timeField.text)) editor.draft.trigger.time = timeField.text
                    editor.saved = true
                    api.saveAutomation(editor.draft)
                    editor.close()
                }
            }
        }
    }
}
