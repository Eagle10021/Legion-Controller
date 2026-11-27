import QtQuick
import QtQuick.Layouts

ColumnLayout {
    spacing: 16
    Component.onCompleted: api.loadSystemInfo()

    Timer {
        interval: 5000
        repeat: true
        running: parent.visible && parent.Window.visibility !== Window.Hidden
        onTriggered: api.refreshSystemInfo()
    }

    Card {
        title: "System information"
        glyph: "information-outline"
        lobes: 12

        RowLayout {
            visible: app.systemLoading
            spacing: 14
            MorphShape {
                Layout.preferredWidth: 40
                Layout.preferredHeight: 40
                morphing: app.systemLoading
                color: md.primary
                RotationAnimation on rotation { from: 0; to: 360; duration: 4000; loops: Animation.Infinite }
            }
            Label { text: "Loading hardware details..."; color: md.surfaceVariantText }
        }
        ColumnLayout {
            spacing: 4
            Repeater {
                model: app.systemRows
                Rectangle {
                    required property var modelData
                    required property int index
                    Layout.fillWidth: true
                    implicitHeight: Math.max(52, value.implicitHeight + 28)
                    color: md.surfaceContainerHigh
                    topLeftRadius: index === 0 ? 20 : 6
                    topRightRadius: topLeftRadius
                    bottomLeftRadius: index === app.systemRows.length - 1 ? 20 : 6
                    bottomRightRadius: bottomLeftRadius
                    Label {
                        anchors { left: parent.left; leftMargin: 18; verticalCenter: parent.verticalCenter }
                        text: modelData.name
                        font.weight: Font.Bold
                        color: md.primary
                    }
                    Label {
                        id: value
                        anchors { left: parent.left; leftMargin: 180; right: parent.right; rightMargin: 18
                                  verticalCenter: parent.verticalCenter }
                        text: modelData.value
                        wrapMode: Text.WordWrap
                    }
                }
            }
        }
    }
}
