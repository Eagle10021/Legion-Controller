import QtQuick
import QtQuick.Templates as T

// A menu button. `field: true` draws it as an outlined menu field (value on the left, a round chevron badge on
// the right), so it reads as something to open rather than a plain button.
Btn {
    id: drop

    property var options: []                // strings
    property string current
    property bool field: false
    signal picked(string value)

    tone: "surface"
    text: current
    glyph: ""
    implicitWidth: field ? Math.max(150, valueLabel.implicitWidth + 64) : 190
    restRadius: field ? 14 : height / 2
    selectedRadius: field ? 14 : height * 0.3
    onClicked: menu.opened ? menu.close() : menu.open()

    contentItem: Item {
        Label {
            id: valueLabel
            visible: drop.field
            anchors { left: parent.left; leftMargin: 10; right: parent.right; rightMargin: 30
                      verticalCenter: parent.verticalCenter }
            text: drop.current
            font.pixelSize: drop.fontSize
            font.weight: Font.Medium
            color: md.surfaceText
            elide: Text.ElideRight
        }
        Label {
            visible: !drop.field
            anchors.centerIn: parent
            text: drop.current
            font.pixelSize: drop.fontSize
            font.weight: Font.Medium
            color: drop.ink
        }
    }

    // Outline for the field style
    Rectangle {
        visible: drop.field
        anchors.fill: parent
        radius: drop.corner
        color: "transparent"
        border.width: menu.opened ? 2 : 1
        border.color: menu.opened ? md.primary : md.outline
    }

    Rectangle {
        id: badge
        visible: drop.field
        anchors { right: parent.right; rightMargin: 7; verticalCenter: parent.verticalCenter }
        width: Math.min(28, drop.height - 10)
        height: width
        radius: width / 2
        color: menu.opened ? md.primary : md.secondaryContainer
        Behavior on color { ColorAnimation { duration: 150 } }
    }
    Icon {
        anchors.verticalCenter: parent.verticalCenter
        x: drop.field ? badge.x + (badge.width - width) / 2 : drop.width - width - 12
        name: "chevron-down"
        size: drop.field ? 18 : 16
        color: drop.field ? (menu.opened ? md.primaryText : md.secondaryContainerText) : drop.ink
        rotation: menu.opened ? 180 : 0
        Behavior on rotation { NumberAnimation { duration: 200 } }
    }

    // The widest option, so the menu is never narrower than its longest item (items use 14 px Medium text
    // with size * 0.95 = 34 px of side padding, and the menu has 8 px padding on each side).
    FontMetrics { id: optionFont; font.pixelSize: 14; font.weight: Font.Medium }
    readonly property real widestOption: {
        let w = 0;
        for (const o of drop.options) w = Math.max(w, optionFont.advanceWidth(o));
        return Math.ceil(w) + 34 + 16 + 8;
    }

    T.Popup {
        id: menu
        y: drop.height + 6
        width: Math.max(drop.width, 180, drop.widestOption)
        implicitHeight: Math.min(list.contentHeight + 16, 380)
        padding: 8
        margins: 8
        background: Rectangle {
            radius: 20
            color: md.surfaceContainerHigh
            border.width: 1
            border.color: md.outlineVariant
        }
        contentItem: ListView {
            id: list
            clip: true
            spacing: 2
            model: drop.options
            boundsBehavior: Flickable.StopAtBounds
            delegate: Btn {
                required property string modelData
                width: list.width
                size: 36
                tone: "text"
                selected: modelData === drop.current
                text: modelData
                onClicked: { menu.close(); drop.picked(modelData) }
            }
        }
        enter: Transition {
            NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 120 }
            NumberAnimation { property: "scale"; from: 0.92; to: 1; duration: 220; easing.type: Easing.OutBack }
        }
    }
}
