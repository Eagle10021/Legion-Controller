import QtQuick
import QtQuick.Templates as T

T.ToolTip {
    id: tip

    property bool shown: false

    visible: shown && text !== ""
    delay: 500
    x: parent ? (parent.width - width) / 2 : 0
    y: -height - 6
    margins: 8
    padding: 8
    implicitWidth: contentItem.implicitWidth + 2 * padding
    implicitHeight: contentItem.implicitHeight + 2 * padding
    contentItem: Label {
        text: tip.text
        font.pixelSize: 12
        color: md.inverseOnSurface
    }
    background: Rectangle {
        color: md.inverseSurface
        radius: 8
    }
}
