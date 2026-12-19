import QtQuick

// Seasonal decoration behind the pages: falling snow ("snow") or slowly rising embers ("embers"). Light on purpose:
// a few dozen small dots, paused while the window is hidden or minimised.
Item {
    id: deco
    property string kind: ""
    readonly property bool running: kind !== "" && Window.window && Window.window.visible
                                    && Window.window.visibility !== Window.Minimized
    enabled: false                      // never takes clicks

    Repeater {
        model: deco.kind === "" ? 0 : 34
        Rectangle {
            id: dot
            readonly property bool snow: deco.kind === "snow"
            readonly property real size: snow ? 2 + Math.random() * 3.5 : 1.5 + Math.random() * 2.5
            readonly property real startX: Math.random() * deco.width
            readonly property real drift: (Math.random() - 0.5) * (snow ? 60 : 30)
            readonly property int duration: (snow ? 11000 : 14000) + Math.random() * 9000
            width: size
            height: size
            radius: size / 2
            color: snow ? (app.dark ? "#ffffff" : "#9fb4c8") : (Math.random() < 0.7 ? "#ff9b3d" : "#b26bff")
            opacity: 0
            x: startX

            SequentialAnimation on y {
                running: deco.running
                loops: Animation.Infinite
                PauseAnimation { duration: Math.random() * dot.duration }
                NumberAnimation {
                    from: dot.snow ? -10 : deco.height + 10
                    to: dot.snow ? deco.height + 10 : -10
                    duration: dot.duration
                }
            }
            SequentialAnimation on x {
                running: deco.running
                loops: Animation.Infinite
                NumberAnimation { from: dot.startX; to: dot.startX + dot.drift; duration: dot.duration / 2
                                  easing.type: Easing.InOutSine }
                NumberAnimation { from: dot.startX + dot.drift; to: dot.startX; duration: dot.duration / 2
                                  easing.type: Easing.InOutSine }
            }
            SequentialAnimation on opacity {
                running: deco.running
                loops: Animation.Infinite
                NumberAnimation { to: dot.snow ? 0.75 : 0.85; duration: 1800 }
                PauseAnimation { duration: dot.duration - 3600 }
                NumberAnimation { to: 0; duration: 1800 }
            }
        }
    }
}
