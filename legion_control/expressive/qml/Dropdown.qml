import QtQuick
import QtQuick.Templates as T

Btn {
    id: drop

    property var options: []                // strings
    property string current
    signal picked(string value)

    tone: "surface"
    text: current
    glyph: ""
    implicitWidth: 190
    onClicked: menu.opened ? menu.close() : menu.open()

    Icon {
        anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
        name: "chevron-down"
        color: drop.ink
        rotation: menu.opened ? 180 : 0
        Behavior on rotation { NumberAnimation { duration: 200 } }
    }

    T.Popup {
        id: menu
        y: drop.height + 6
        width: drop.width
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
