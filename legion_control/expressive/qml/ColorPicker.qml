import QtQuick
import QtQuick.Layouts

// A saturation and brightness square above a hue slider.
ColumnLayout {
    id: picker

    property real hue: 0.5
    property real sat: 1
    property real val: 1
    property color loaded
    property real squareHeight: 160
    signal picked(color value)

    function load(hex) {
        loaded = hex
        if (loaded.hsvSaturation > 0 && loaded.hsvValue > 0)   // greys and black keep the hue
            hue = Math.max(0, loaded.hsvHue)
        sat = loaded.hsvSaturation
        val = loaded.hsvValue
    }
    function send() { picked(Qt.hsva(hue, sat, val, 1)) }
    function clamp(v) { return Math.max(0, Math.min(1, v)) }

    spacing: 14

    Item {
        Layout.fillWidth: true
        Layout.preferredHeight: picker.squareHeight
        Rectangle {
            anchors.fill: parent
            radius: 20
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: "white" }
                GradientStop { position: 1; color: Qt.hsva(picker.hue, 1, 1, 1) }
            }
        }
        Rectangle {
            anchors.fill: parent
            radius: 20
            gradient: Gradient {
                GradientStop { position: 0; color: "transparent" }
                GradientStop { position: 1; color: "black" }
            }
        }
        Rectangle {
            readonly property real side: area.pressed ? 30 : 22
            width: side
            height: side
            radius: side / 2
            x: picker.sat * parent.width - side / 2
            y: (1 - picker.val) * parent.height - side / 2
            color: Qt.hsva(picker.hue, picker.sat, picker.val, 1)
            border.width: 3
            border.color: "white"
            Behavior on width { NumberAnimation { duration: 100 } }
            Behavior on height { NumberAnimation { duration: 100 } }
        }
        MouseArea {
            id: area
            anchors.fill: parent
            preventStealing: true
            cursorShape: Qt.CrossCursor
            function take(mouse) {
                picker.sat = picker.clamp(mouse.x / width)
                picker.val = 1 - picker.clamp(mouse.y / height)
                picker.send()
            }
            onPressed: mouse => take(mouse)
            onPositionChanged: mouse => take(mouse)
        }
    }

    Item {
        Layout.fillWidth: true
        Layout.preferredHeight: 36
        Rectangle {
            anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter }
            height: 20
            radius: 10
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0.000; color: "#ff0000" }
                GradientStop { position: 0.167; color: "#ffff00" }
                GradientStop { position: 0.333; color: "#00ff00" }
                GradientStop { position: 0.500; color: "#00ffff" }
                GradientStop { position: 0.667; color: "#0000ff" }
                GradientStop { position: 0.833; color: "#ff00ff" }
                GradientStop { position: 1.000; color: "#ff0000" }
            }
        }
        Rectangle {   // the expressive slider handle: a bar that thins while dragged
            width: hueArea.pressed ? 6 : 10
            height: 36
            radius: width / 2
            x: picker.hue * (parent.width - width)
            color: md.surfaceText
            border.width: 2
            border.color: md.surfaceContainer
            Behavior on width { NumberAnimation { duration: 100 } }
        }
        MouseArea {
            id: hueArea
            anchors.fill: parent
            preventStealing: true
            cursorShape: Qt.SizeHorCursor
            function take(mouse) {
                picker.hue = Math.min(0.9999, picker.clamp(mouse.x / width))
                picker.send()
            }
            onPressed: mouse => take(mouse)
            onPositionChanged: mouse => take(mouse)
        }
    }
}
