import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T

// A modal dialog in the middle of the window.
T.Popup {
    id: sheet

    property string title
    default property alias body: column.data

    parent: T.Overlay.overlay
    x: parent ? (parent.width - width) / 2 : 0
    y: parent ? (parent.height - height) / 2 : 0
    width: 400
    implicitHeight: column.implicitHeight + 2 * padding
    padding: 24
    modal: true
    focus: true

    T.Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, 0.5) }
    background: Rectangle {
        radius: 32
        color: md.surfaceContainerHigh
    }
    contentItem: ColumnLayout {
        id: column
        spacing: 16
        Label {
            Layout.fillWidth: true
            text: sheet.title
            font.pixelSize: 22
            font.weight: Font.Bold
            wrapMode: Text.WordWrap
        }
    }
    enter: Transition {
        NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 150 }
        NumberAnimation { property: "scale"; from: 0.85; to: 1; duration: 300; easing.type: Easing.OutBack }
    }
}
