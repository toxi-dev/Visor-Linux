pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ApplicationWindow {
    id: welcome
    title: "Visor Linux"
    color: "#101823"
    width: Math.min(720, Screen.width - 36)
    height: Math.min(462, Screen.height - 108)
    minimumWidth: 500
    minimumHeight: 338

    readonly property string edition: "%EDITION%"
    readonly property color accent: "#%ACCENT%"
    readonly property bool uefi: Qt.application.arguments.includes("uefi")
    readonly property int margin: width < 620 ? 20 : 30
    readonly property bool compact: height < 385

    Component.onCompleted: {
        Qt.application.desktopFileName = "visor-installer"
        show()
        explore.forceActiveFocus()
    }
    Shortcut { sequence: "Esc"; onActivated: welcome.close() }

    // Only the Python launcher can start a program. Each button returns a
    // fixed choice, and closing the window just leaves the live desktop.
    component Choice: Button {
        required property int result
        property bool primary: false
        property bool major: false
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.preferredWidth: 1
        Layout.preferredHeight: 1
        hoverEnabled: true
        focusPolicy: Qt.StrongFocus
        font.pixelSize: welcome.width < 560 ? 13 : 14
        font.weight: major ? Font.DemiBold : Font.Medium
        palette.buttonText: primary ? "#0b1720" : "#eef5fc"
        icon.color: major ? palette.buttonText : welcome.accent
        icon.width: 20
        icon.height: 20
        spacing: 10
        onClicked: Qt.exit(result)
        Keys.onReturnPressed: click()
        Keys.onEnterPressed: click()
        Keys.onRightPressed: nextItemInFocusChain(true).forceActiveFocus(Qt.TabFocusReason)
        Keys.onLeftPressed: nextItemInFocusChain(false).forceActiveFocus(Qt.BacktabFocusReason)
        background: Rectangle {
            radius: 8
            color: parent.primary ? (parent.down ? Qt.darker(welcome.accent, 1.12)
                                    : parent.hovered ? Qt.lighter(welcome.accent, 1.12) : welcome.accent)
                                  : parent.down ? "#30506a" : parent.hovered ? "#26394e" : "#1a2838"
            border.width: parent.visualFocus ? 2 : 1
            border.color: parent.visualFocus ? "#f5faff" : parent.hovered ? welcome.accent
                          : parent.primary ? welcome.accent : "#2b3b4e"
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.preferredHeight: 155
            color: "#152436"
            clip: true
            Image {
                height: parent.height
                width: height * 16 / 9
                anchors.right: parent.right
                sourceSize: Qt.size(640, 360)
                source: "../../../../share/wallpapers/Visor/contents/images/1920x1080.svg"
                Rectangle {
                    anchors.fill: parent
                    gradient: Gradient {
                        orientation: Gradient.Horizontal
                        GradientStop { position: 0; color: "#152436" }
                        GradientStop { position: 0.62; color: "transparent" }
                    }
                }
            }
            Column {
                anchors.verticalCenter: parent.verticalCenter
                anchors.left: parent.left
                anchors.leftMargin: welcome.margin
                spacing: 7
                Label {
                    text: welcome.edition + (welcome.uefi ? "   ·   UEFI live session" : "   ·   BIOS live session")
                    color: welcome.accent
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                }
                Label {
                    text: "Welcome to Visor Linux"
                    color: "#f4f8fc"
                    font.pixelSize: welcome.width < 600 ? 25 : 31
                    font.weight: Font.DemiBold
                }
                Label {
                    text: "Live session changes disappear at restart."
                    color: "#c5d2e1"
                    font.pixelSize: 14
                }
            }
        }

        GridLayout {
            columns: 2
            Layout.fillWidth: true
            Layout.leftMargin: welcome.margin
            Layout.rightMargin: welcome.margin
            Layout.topMargin: welcome.compact ? 14 : 20
            Layout.preferredHeight: welcome.compact ? 42 : 46
            columnSpacing: 12
            Choice {
                id: explore
                result: 0
                major: true
                primary: true
                text: "Try Visor Linux"
                KeyNavigation.down: guide
            }
            Choice {
                id: install
                result: 41
                major: true
                text: "Install Visor Linux"
                KeyNavigation.down: terminal
            }
        }
        Label {
            Layout.alignment: Qt.AlignHCenter
            Layout.topMargin: 9
            Layout.bottomMargin: welcome.compact ? 14 : 20
            font.pixelSize: 13
            color: "#c5d2e1"
            text: welcome.uefi ? "Choose an unmounted blank disk or empty Linux partition (16 GiB or larger)."
                               : "To install Visor Linux, restart and choose UEFI mode."
        }
        Rectangle {
            Layout.fillWidth: true
            Layout.leftMargin: welcome.margin
            Layout.rightMargin: welcome.margin
            height: 1
            color: "#2b3b4e"
        }
        GridLayout {
            Layout.fillWidth: true
            Layout.leftMargin: welcome.margin
            Layout.rightMargin: welcome.margin
            Layout.topMargin: welcome.compact ? 14 : 20
            Layout.bottomMargin: welcome.compact ? 16 : 22
            Layout.preferredHeight: welcome.compact ? 114 : 148
            columns: 2
            columnSpacing: 12
            rowSpacing: 9
            Choice {
                id: guide
                text: "Visor Guide"
                icon.name: "help-browser"
                result: 42
                KeyNavigation.down: updates
            }
            Choice {
                id: terminal
                text: "Terminal"
                icon.name: "utilities-terminal"
                result: 43
                KeyNavigation.down: guard
            }
            Choice {
                id: updates
                text: "Visor Updates"
                icon.name: "system-software-update"
                result: 44
                KeyNavigation.down: userPassword
            }
            Choice {
                id: guard
                text: "ThreatIntercept Guard"
                icon.name: "security-high"
                result: 45
                KeyNavigation.down: userPassword
                ToolTip.visible: hovered || visualFocus
                ToolTip.delay: 450
                ToolTip.text: "Optional download for local file inspection"
            }
            Choice {
                id: userPassword
                Layout.columnSpan: 2
                text: "Set or change live user password"
                icon.name: "dialog-password"
                result: 46
                KeyNavigation.up: updates
                ToolTip.visible: hovered || visualFocus
                ToolTip.delay: 450
                ToolTip.text: "Unlock this desktop until restart"
            }
        }
    }
}
