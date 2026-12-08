import QtQuick
import QtQuick.Shapes

// A Material 3 Expressive progress bar: the filled part ripples while `wavy` is on.
Item {
    id: bar

    property real value: 0                  // 0 to 1
    property bool wavy: false
    property color color: md.primary
    property real phase: 0
    property real amplitude: wavy ? 4 : 0
    readonly property real thickness: 8
    readonly property real filled: thickness / 2 + Math.max(0, Math.min(1, value)) * (width - thickness)

    implicitHeight: 20

    Behavior on amplitude { NumberAnimation { duration: 400 } }
    Behavior on value { NumberAnimation { duration: 500; easing.type: Easing.OutCubic } }

    function wave() {
        const points = []
        for (let x = thickness / 2; x < filled; x += 3)
            points.push(Qt.point(x, height / 2 + amplitude * Math.sin((x - phase) * 2 * Math.PI / 36)))
        points.push(Qt.point(filled, height / 2 + amplitude * Math.sin((filled - phase) * 2 * Math.PI / 36)))
        return points
    }

    // The empty track: a plain rounded bar, so it always spans the full width (a path kept its old length
    // when the bar resized). It starts after a small gap behind the filled part, or at the left edge at 0.
    Rectangle {
        readonly property real start: bar.value > 0.001 ? Math.min(bar.filled + 14, bar.width - bar.thickness / 2)
                                                         : bar.thickness / 2
        x: start - bar.thickness / 2
        width: Math.max(bar.thickness, bar.width - x)
        height: bar.thickness
        radius: bar.thickness / 2
        anchors.verticalCenter: parent.verticalCenter
        color: md.secondaryContainer
    }

    Shape {
        visible: bar.value > 0.001
        anchors.fill: parent
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeColor: bar.color
            strokeWidth: bar.thickness
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            PathPolyline { path: bar.wave() }
        }
    }

    NumberAnimation on phase {
        running: bar.wavy && bar.visible && bar.Window.visibility !== Window.Hidden
        from: 0
        to: 36
        duration: 1300
        loops: Animation.Infinite
    }
}
