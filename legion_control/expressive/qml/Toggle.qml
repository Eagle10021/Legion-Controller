import QtQuick
import QtQuick.Templates as T

// A Material 3 switch. It shows `active` and reports a requested change; the app decides the new state.
T.AbstractButton {
    id: control

    property bool active: false
    signal flipped(bool value)

    implicitWidth: 52
    implicitHeight: 32
    hoverEnabled: true
    opacity: enabled ? 1 : 0.4
    onClicked: flipped(!active)
    Accessible.role: Accessible.CheckBox
    Accessible.checked: active

    background: Rectangle {
        radius: height / 2
        color: control.active ? md.primary : md.surfaceContainerHighest
        border.width: control.visualFocus ? 3 : control.active ? 0 : 2
        border.color: control.visualFocus ? md.tertiary : md.outline
        Behavior on color { ColorAnimation { duration: 180 } }

        Rectangle {
            id: thumb
            readonly property real side: control.pressed ? 28 : control.active ? 24 : 18
            width: side
            height: side
            radius: side / 2
            y: (parent.height - height) / 2
            x: control.active ? parent.width - 16 - width / 2 : 16 - width / 2
            color: control.active ? md.primaryText : md.outline
            Behavior on x { SpringAnimation { spring: 4.5; damping: 0.4; epsilon: 0.2 } }
            Behavior on width { NumberAnimation { duration: 120 } }
            Behavior on height { NumberAnimation { duration: 120 } }

            Icon {
                anchors.centerIn: parent
                name: "check"
                size: 15
                color: md.primary
                visible: control.active
            }
        }
    }
}
