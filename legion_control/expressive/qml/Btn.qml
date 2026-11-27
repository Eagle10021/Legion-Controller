import QtQuick
import QtQuick.Templates as T

// An expressive button: fully round at rest, squarer when selected, squarer still while pressed.
T.AbstractButton {
    id: control

    property string glyph
    property string tone: "tonal"          // "filled", "tonal", "surface", "outlined" or "text"
    property bool selected: false
    property string tip
    property real size: 40
    property real fontSize: 14
    property real restRadius: height / 2
    property real selectedRadius: height * 0.3
    property real corner: pressed ? Math.min(10, height / 4) : selected ? selectedRadius : restRadius
    property real leftCorner: corner
    property real rightCorner: corner

    readonly property color fill: selected || tone === "filled" ? md.primary
        : tone === "tonal" ? md.secondaryContainer
        : tone === "surface" ? md.surfaceContainerHighest : "transparent"
    readonly property color ink: selected || tone === "filled" ? md.primaryText
        : tone === "tonal" ? md.secondaryContainerText
        : tone === "surface" ? md.surfaceVariantText : md.primary

    implicitHeight: size
    implicitWidth: Math.max(size, content.implicitWidth + (text ? size * 0.95 : 0))
    opacity: enabled ? 1 : 0.4
    hoverEnabled: true
    Accessible.name: text || tip

    Behavior on corner { SpringAnimation { spring: 5; damping: 0.45; epsilon: 0.2 } }

    background: Rectangle {
        color: control.fill
        topLeftRadius: Math.max(0, control.leftCorner)
        bottomLeftRadius: Math.max(0, control.leftCorner)
        topRightRadius: Math.max(0, control.rightCorner)
        bottomRightRadius: Math.max(0, control.rightCorner)
        border.width: control.visualFocus ? 3 : control.tone === "outlined" && !control.selected ? 1 : 0
        border.color: control.visualFocus ? md.tertiary : md.outlineVariant
        Behavior on color { ColorAnimation { duration: 220 } }

        Rectangle {  // state layer
            anchors.fill: parent
            topLeftRadius: parent.topLeftRadius
            bottomLeftRadius: parent.bottomLeftRadius
            topRightRadius: parent.topRightRadius
            bottomRightRadius: parent.bottomRightRadius
            color: control.ink
            opacity: control.pressed ? 0.12 : control.hovered ? 0.08 : 0
        }
    }

    contentItem: Item {
        Row {
            id: content
            anchors.centerIn: parent
            spacing: 8
            Icon {
                visible: control.glyph !== ""
                name: control.glyph
                size: control.fontSize + 5
                color: control.ink
                anchors.verticalCenter: parent.verticalCenter
            }
            Label {
                visible: control.text !== ""
                text: control.text
                font.pixelSize: control.fontSize
                font.weight: Font.Medium
                color: control.ink
                anchors.verticalCenter: parent.verticalCenter
            }
        }
    }

    Tip { text: control.tip; shown: control.hovered && !control.pressed }
}
