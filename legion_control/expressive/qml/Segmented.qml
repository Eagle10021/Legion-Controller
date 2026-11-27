import QtQuick

// A connected button group. The chosen button turns round; a pressed one stretches and squeezes its neighbours.
Item {
    id: group

    property var options: []                // [{value, label, icon}]
    property var current
    property real size: 40
    property real minimum: 56
    property int pressedIndex: -1
    signal picked(var value)

    implicitHeight: size
    implicitWidth: options.length * minimum

    Row {
        spacing: 3
        Repeater {
            model: group.options
            Btn {
                id: segment
                required property var modelData
                required property int index

                readonly property int count: group.options.length
                readonly property real share: (group.width - 3 * (count - 1)) / count
                readonly property real stretch: group.pressedIndex < 0 || count < 2 ? 0
                    : group.pressedIndex === index ? 0.14 : -0.14 / (count - 1)

                width: share * (1 + stretch)
                size: group.size
                fontSize: group.size > 44 ? 15 : 13
                text: modelData.label
                glyph: modelData.icon || ""
                tone: "surface"
                selected: group.current === modelData.value
                selectedRadius: height / 2
                restRadius: 8
                leftCorner: index === 0 && !pressed ? height / 2 : corner
                rightCorner: index === count - 1 && !pressed ? height / 2 : corner
                onPressedChanged: group.pressedIndex = pressed ? index : -1
                onClicked: group.picked(modelData.value)
                Behavior on width { SpringAnimation { spring: 5; damping: 0.5; epsilon: 0.2 } }
            }
        }
    }
}
