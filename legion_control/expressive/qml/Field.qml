import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T

// A filled text field with its label above. It shows `value` until edited; `committed` fires on Enter or focus loss.
ColumnLayout {
    id: field

    property string label
    property string value
    property bool secret: false
    property bool invalid: false
    property bool centred: false
    property alias text: input.text
    signal committed(string text)
    signal entered(string text)          // Enter only

    function take() { input.forceActiveFocus() }

    spacing: 4
    onValueChanged: { input.text = value; invalid = false }

    Label {
        visible: field.label !== ""
        Layout.fillWidth: true
        Layout.alignment: field.centred ? Qt.AlignHCenter : Qt.AlignLeft
        horizontalAlignment: field.centred ? Text.AlignHCenter : Text.AlignLeft
        text: field.label
        font.pixelSize: 12
        font.weight: Font.Medium
        color: field.invalid ? md.error : md.surfaceVariantText
        wrapMode: Text.WordWrap
    }
    T.TextField {
        id: input
        Layout.fillWidth: true
        implicitHeight: 40
        leftPadding: 14
        rightPadding: field.secret ? 44 : 14
        text: field.value
        font.family: "Legion Sans"
        font.pixelSize: 14
        color: md.surfaceText
        selectionColor: md.primary
        selectedTextColor: md.primaryText
        selectByMouse: true
        verticalAlignment: TextInput.AlignVCenter
        horizontalAlignment: field.centred ? TextInput.AlignHCenter : TextInput.AlignLeft
        echoMode: field.secret && !eye.selected ? TextInput.Password : TextInput.Normal
        Accessible.name: field.label
        onEditingFinished: field.committed(text)
        onAccepted: field.entered(text)
        background: Rectangle {
            radius: 14
            color: md.surfaceContainerHighest
            border.width: input.activeFocus || field.invalid ? 2 : 0
            border.color: field.invalid ? md.error : md.primary
        }
        Btn {
            id: eye
            property bool open: false
            visible: field.secret
            anchors { right: parent.right; rightMargin: 4; verticalCenter: parent.verticalCenter }
            size: 32
            tone: "text"
            selected: open
            glyph: open ? "eye-off" : "eye"
            tip: open ? "Hide" : "Show"
            onClicked: open = !open
        }
    }
}
