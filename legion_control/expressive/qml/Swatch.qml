import QtQuick
import QtQuick.Templates as T

// A colour dot that grows into a rounded square under the pointer.
T.AbstractButton {
    id: swatch

    property color value: "transparent"
    property string tip
    property bool empty: false

    implicitWidth: 32
    implicitHeight: 32
    hoverEnabled: true
    enabled: !empty
    Accessible.name: tip || value.toString()

    background: Rectangle {
        radius: swatch.pressed ? 6 : swatch.hovered ? 10 : width / 2
        color: swatch.empty ? md.surfaceContainerHighest : swatch.value
        border.width: swatch.visualFocus ? 3 : 1
        border.color: swatch.visualFocus ? md.tertiary : md.outlineVariant
        Behavior on radius { SpringAnimation { spring: 5; damping: 0.4; epsilon: 0.2 } }
    }
    Tip { text: swatch.tip; shown: swatch.hovered }
}
