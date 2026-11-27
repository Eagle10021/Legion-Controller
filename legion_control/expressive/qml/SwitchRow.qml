import QtQuick
import QtQuick.Layouts

RowLayout {
    id: row

    property string title
    property string hint
    property alias active: toggle.active
    signal flipped(bool value)

    Layout.fillWidth: true
    spacing: 16

    ColumnLayout {
        Layout.fillWidth: true
        spacing: 2
        Label {
            Layout.fillWidth: true
            text: row.title
            font.pixelSize: 15
            wrapMode: Text.WordWrap
        }
        Hint {
            text: row.hint
            visible: text !== ""
        }
    }
    Toggle {
        id: toggle
        Accessible.name: row.title
        onFlipped: value => row.flipped(value)
    }
}
