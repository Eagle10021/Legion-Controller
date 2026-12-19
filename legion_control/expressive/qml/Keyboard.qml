import QtQuick
import QtQuick.Shapes

// The Legion 5 keyboard with each key lit in its zone's colour. Click a key to edit its zone, elsewhere for all.
Item {
    id: board

    readonly property real unit: width / app.keyboardSize[0]
    implicitHeight: app.keyboardSize[1] * unit

    MouseArea {
        anchors.fill: parent
        onClicked: api.selectZone(-1)
    }

    Shape {
        anchors.fill: parent
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            fillColor: "#18181c"
            strokeColor: "#3a3a42"
            strokeWidth: 1
            joinStyle: ShapePath.RoundJoin
            PathPolyline {
                path: app.keyboardBody.concat([app.keyboardBody[0]]).map(p => Qt.point(p[0] * board.unit,
                                                                                      p[1] * board.unit))
            }
        }
    }

    Repeater {
        model: app.keyRects
        Item {
            id: key
            required property var modelData         // [x1, y1, x2, y2, zone]
            readonly property int zone: modelData[4]
            readonly property color light: app.shownColors[zone]
            readonly property bool lit: (light.r > 0 || light.g > 0 || light.b > 0)
                && !(app.solo && app.selected !== -1 && app.selected !== zone)
            readonly property bool chosen: app.selected === zone

            x: modelData[0] * board.unit
            y: modelData[1] * board.unit
            width: (modelData[2] - modelData[0]) * board.unit
            height: (modelData[3] - modelData[1]) * board.unit

            Rectangle {   // backlight bleed
                anchors { fill: parent; margins: -2.5 }
                radius: cap.radius + 2
                color: key.light
                opacity: key.lit ? 0.28 : 0
            }
            Rectangle {
                id: cap
                anchors.fill: parent
                radius: 8 * board.unit + 1
                color: key.lit ? Qt.rgba(Math.min(1, key.light.r * 0.8 + 0.14), Math.min(1, key.light.g * 0.8 + 0.14),
                                         Math.min(1, key.light.b * 0.8 + 0.14), 1) : "#2c2c33"
            }
            Rectangle {
                visible: key.chosen
                anchors { fill: parent; margins: -1.5 }
                radius: cap.radius + 1.5
                color: "transparent"
                border.width: app.ringBright ? 2.5 : 1
                // the keyboard is always dark, so the ring takes the light one of the two primary colours
                border.color: !app.ringBright && app.blinkOpposite ? "#ffffff" : app.dark ? md.primary
                                                                                          : md.inversePrimary
            }
            MouseArea {
                anchors { fill: parent; margins: -2 }
                cursorShape: Qt.PointingHandCursor
                onClicked: api.selectZone(key.zone)
            }
        }
    }

    // Zone editor: each zone break is outlined through the gaps between the keys; handles along the top edge split
    // the zones at a gap between light strips (+) or join them (x), and hovering a + previews where the split runs
    Repeater {
        model: app.editingZones ? app.zoneGaps : []
        Item {
            id: gap
            required property var modelData         // [x, is a zone break, outline polylines]
            required property int index
            readonly property bool brk: modelData[1]
            readonly property bool shown: brk || hit.containsMouse
            anchors.fill: parent

            Repeater {
                model: gap.shown ? gap.modelData[2] : []
                Shape {
                    required property var modelData
                    anchors.fill: parent
                    preferredRendererType: Shape.CurveRenderer
                    ShapePath {
                        strokeColor: "#ffffff"
                        strokeWidth: gap.brk ? 2.5 : 1.5
                        strokeStyle: gap.brk ? ShapePath.SolidLine : ShapePath.DashLine
                        dashPattern: [3, 3]
                        fillColor: "transparent"
                        capStyle: ShapePath.RoundCap
                        joinStyle: ShapePath.RoundJoin
                        PathPolyline {
                            path: modelData.map(p => Qt.point(p[0] * board.unit, p[1] * board.unit))
                        }
                    }
                }
            }
            Rectangle {   // handle on the keyboard's top edge, where the gap between light strips is
                x: gap.modelData[0] * board.unit - width / 2
                y: 10 * board.unit - height / 2
                width: 14
                height: 14
                radius: 7
                color: gap.brk ? "#ffffff" : hit.containsMouse ? "#d0d0d8" : "#3a3a42"
                border.width: 1
                border.color: gap.brk ? "#ffffff" : "#5a5a64"
                Icon {
                    anchors.centerIn: parent
                    name: gap.brk ? "close" : "plus"
                    size: 10
                    color: gap.brk || hit.containsMouse ? "#18181c" : "#d0d0d8"
                }
                MouseArea {
                    id: hit
                    anchors { fill: parent; margins: -3 }
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: api.toggleZoneBreak(gap.index + 1)
                }
                Tip {
                    text: gap.brk ? "Join the zones here" : "Split the zone here"
                    shown: hit.containsMouse
                }
            }
        }
    }
}
