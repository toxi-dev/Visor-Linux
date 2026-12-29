pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ApplicationWindow {
    id: live
    title: "Visor Live"
    color: "#101823"
    width: Math.min(714, Screen.width - 32)
    height: Math.min(490, Screen.height - 100)
    minimumWidth: 478
    minimumHeight: 338

    readonly property var args: Qt.application.arguments.slice(-5)
    readonly property bool lab: args[0] === "lab"
    readonly property bool enabledRoot: args[1] === "enabled"
    readonly property bool offline: args[2] === "offline"
    readonly property int freeSpace: parseInt(args[3])
    readonly property int totalSpace: parseInt(args[4])
    readonly property color accent: lab ? "#b599ff" : "#53ddab"
    readonly property bool small: height < 435
    readonly property int paddingSize: small ? 14 : 22
    Component.onCompleted: {
        Qt.application.desktopFileName = "visor-live"
        show()
    }
    Shortcut { sequence: "Esc"; onActivated: live.close() }

    // Only the calling process can dispatch actions. No shell is involved.
    readonly property var options: [
        [0, "Explore desktop", "user-desktop"],
        [41, enabledRoot ? "Change root password" : "Set root password", "dialog-password"],
        [42, "Install software", "list-add"],
        [43, "Visor Updates", "system-software-update"],
        [44, "Session and privacy details", "preferences-system"],
        [45, "Clear clipboard history", "edit-clear"],
        [46, "ThreatIntercept Guard", "security-high"],
        lab ? [47, "Visor Lab Tools", "utilities-system-monitor"] : [48, "Visor Guide", "help-browser"]
    ]

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: live.paddingSize
        spacing: live.small ? 7 : 12
        RowLayout {
            Layout.fillWidth: true
            spacing: 12
            Image {
                source: "../../../share/icons/hicolor/scalable/apps/visor.svg"
                sourceSize: Qt.size(44, 44)
                Layout.preferredHeight: live.small ? 32 : 44
                Layout.preferredWidth: Layout.preferredHeight
            }
            Label {
                text: live.lab ? "Visor USB Lab" : "Visor USB Live"
                font.pixelSize: live.small ? 22 : 28
                font.weight: Font.DemiBold
                color: "#f4f8fc"
                Layout.fillWidth: true
            }
            Label {
                text: (live.offline ? "Offline" : "Live session") + "   ·   " +
                    (live.enabledRoot ? "Root enabled" : "Root locked")
                color: live.accent
                font.pixelSize: 13
            }
        }
        Label {
            text: "Apps and local changes reset at restart. Other drives keep files you save there."
            wrapMode: Text.Wrap
            color: "#c5d2e1"
            font.pixelSize: 13
            Layout.fillWidth: true
        }
        ColumnLayout {
            spacing: 6
            Layout.fillWidth: true
            Layout.topMargin: live.small ? 0 : 7
            Layout.bottomMargin: live.small ? 1 : 7
            RowLayout {
                Label {
                    text: "Temporary storage"
                    color: "#eff5fa"
                    font.pixelSize: 14
                    Layout.fillWidth: true
                }
                Label {
                    text: live.freeSpace + " MiB free of " + live.totalSpace + " MiB"
                    color: "#c5d2e1"
                    font.pixelSize: 13
                }
            }
            Rectangle {
                height: 5
                Layout.fillWidth: true
                radius: 3
                color: "#324456"
                Rectangle {
                    height: parent.height
                    radius: 3
                    width: parent.width * Math.max(0, 1 - live.freeSpace / live.totalSpace)
                    color: live.freeSpace < 128 ? "#ffac73" : live.accent
                }
            }
        }
        GridLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            columns: 2
            columnSpacing: 10
            rowSpacing: live.small ? 6 : 9
            Repeater {
                model: live.options
                delegate: Button {
                    id: action
                    required property var modelData
                    required property int index
                    readonly property bool primary: index === 0
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.preferredWidth: 1
                    Layout.preferredHeight: 1
                    focus: primary
                    focusPolicy: Qt.StrongFocus
                    hoverEnabled: true
                    text: modelData[1]
                    icon.name: modelData[2]
                    icon.width: 17
                    icon.height: 17
                    icon.color: primary ? "#0b1720" : live.accent
                    spacing: 8
                    font.pixelSize: live.width < 585 ? 12 : 14
                    palette.buttonText: primary ? "#0b1720" : "#eff5fa"
                    background: Rectangle {
                        color: action.primary ? live.accent : action.hovered ? "#254158" : "#1a2838"
                        radius: 8
                        border.color: action.visualFocus ? "#f5faff" : action.hovered ? live.accent : "#2b3b4e"
                        border.width: action.visualFocus ? 2 : 1
                    }
                    Keys.onReturnPressed: click()
                    Keys.onEnterPressed: click()
                    Keys.onRightPressed: nextItemInFocusChain(true).forceActiveFocus(Qt.TabFocusReason)
                    Keys.onLeftPressed: nextItemInFocusChain(false).forceActiveFocus(Qt.BacktabFocusReason)
                    Keys.onDownPressed: nextItemInFocusChain(true).nextItemInFocusChain(true).forceActiveFocus(Qt.TabFocusReason)
                    Keys.onUpPressed: nextItemInFocusChain(false).nextItemInFocusChain(false).forceActiveFocus(Qt.BacktabFocusReason)
                    onClicked: Qt.exit(modelData[0])
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            Label {
                text: "Guard is an optional download."
                font.pixelSize: 12
                color: "#a9bed1"
                Layout.fillWidth: true
            }
            Button {
                text: "Open terminal"
                flat: true
                icon.name: "utilities-terminal"
                icon.color: live.accent
                palette.buttonText: live.accent
                Layout.preferredHeight: 30
                Keys.onReturnPressed: click()
                onClicked: Qt.exit(49)
            }
        }
    }
}
