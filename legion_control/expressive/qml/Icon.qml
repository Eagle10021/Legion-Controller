import QtQuick

// A Material Design Icon from the bundled icon font.
Text {
    property string name
    property real size: 20

    text: app.icons[name] || ""
    font.family: app.iconFamily
    font.pixelSize: size
    color: md.surfaceText
    horizontalAlignment: Text.AlignHCenter
    verticalAlignment: Text.AlignVCenter
    width: size
    height: size
}
