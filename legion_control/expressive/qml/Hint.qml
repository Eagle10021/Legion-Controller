import QtQuick
import QtQuick.Layouts

// Secondary explanatory text that wraps to the width available.
Label {
    Layout.fillWidth: true
    font.pixelSize: 13
    color: md.surfaceVariantText
    wrapMode: Text.WordWrap
    lineHeight: 1.15
}
