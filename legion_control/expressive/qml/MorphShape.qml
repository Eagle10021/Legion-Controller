import QtQuick
import QtQuick.Shapes

// A Material shape (cookie, clover, squircle-like). With `morphing` on it flows from shape to shape while turning.
Item {
    id: root

    property real lobes: 9
    property real depth: 0.07
    property color color: md.primaryContainer
    property bool morphing: false
    property real mix: 0
    property int step: 0
    readonly property var sequence: [[12, 0.06], [4, 0.14], [0, 0], [7, 0.09], [2, 0.15]]
    default property alias content: holder.data

    function outline() {
        const points = []
        const radius = Math.min(width, height) / 2
        const from = morphing ? sequence[step % sequence.length] : [lobes, depth]
        const to = morphing ? sequence[(step + 1) % sequence.length] : from
        const at = (shape, a) => 1 - shape[1] + shape[1] * Math.cos(shape[0] * a)
        for (let i = 0; i <= 96; i++) {
            const a = 2 * Math.PI * i / 96
            const r = radius * (at(from, a) * (1 - mix) + at(to, a) * mix)
            points.push(Qt.point(width / 2 + r * Math.sin(a), height / 2 - r * Math.cos(a)))
        }
        return points
    }

    Shape {
        anchors.fill: parent
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            fillColor: root.color
            strokeColor: "transparent"
            strokeWidth: 0
            PathPolyline { path: root.outline() }
        }
    }

    Item {
        id: holder
        anchors.fill: parent
    }

    SequentialAnimation {
        running: root.morphing && root.visible
        loops: Animation.Infinite
        NumberAnimation { target: root; property: "mix"; from: 0; to: 1; duration: 650; easing.type: Easing.InOutBack }
        ScriptAction { script: { root.mix = 0; root.step++ } }
    }
}
