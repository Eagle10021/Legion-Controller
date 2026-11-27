import QtQuick
import QtQuick.Layouts

Rectangle {
    id: card

    property string title
    property string glyph
    property int lobes: 9
    default property alias content: body.data

    Layout.fillWidth: true
    implicitHeight: column.implicitHeight + 40
    radius: 28
    color: md.surfaceContainer
    Behavior on color { ColorAnimation { duration: 250 } }

    ColumnLayout {
        id: column
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 20 }
        spacing: 14

        RowLayout {
            visible: card.title !== ""
            spacing: 12
            MorphShape {
                Layout.preferredWidth: 36
                Layout.preferredHeight: 36
                lobes: card.lobes
                depth: card.lobes < 6 ? 0.12 : 0.07
                color: md.primaryContainer
                Icon {
                    anchors.centerIn: parent
                    name: card.glyph
                    size: 19
                    color: md.primaryContainerText
                }
            }
            Label {
                text: card.title
                font.pixelSize: 19
                font.weight: Font.Bold
            }
        }
        ColumnLayout {
            id: body
            Layout.fillWidth: true
            spacing: 12
        }
    }
}
