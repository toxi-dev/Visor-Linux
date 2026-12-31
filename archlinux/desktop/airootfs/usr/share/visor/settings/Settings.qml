pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Controls.impl
import QtQuick.Layouts

ApplicationWindow {
    id: win
    title: "Visor Settings"
    color: "#101720"
    width: Math.min(912, Screen.width - 32)
    height: Math.min(667, Screen.height - 92)
    minimumHeight: 310
    minimumWidth: 460
    readonly property color accent: "#%ACCENT%"
    readonly property bool narrow: width < 735
    readonly property bool small: height < 470
    readonly property string secureBoot: Qt.application.arguments[Qt.application.arguments.length - 3] || ""
    readonly property string sessionMode: Qt.application.arguments[Qt.application.arguments.length - 2] || ""
    readonly property bool live: sessionMode === "live-locked" || sessionMode === "live-ready"
    readonly property bool needsPassword: sessionMode === "live-locked"
    readonly property string firewall: Qt.application.arguments[Qt.application.arguments.length - 1]
    property int page: 0
    readonly property var labels: ["Desktop", "Devices", "Privacy", "Help"]
    readonly property var icons: ["preferences-desktop-wallpaper", "preferences-desktop-peripherals",
                                  "security-high", "help-contents"]
    readonly property var sections: [
        [
            ["All wallpapers", "Browse your files and desktop backgrounds", "preferences-desktop-wallpaper", 40],
            ["Colors and accents", "Fine-tune the Plasma color scheme", "preferences-desktop-color", 41],
            ["Night Light", "Set a warmer screen tone after dark", "weather-clear-night", 52]
        ],
        [
            ["Displays", "Resolution, refresh rate, scaling and orientation", "video-display", 42],
            ["Audio", "Speakers, microphones and volume levels", "audio-volume-high", 43],
            ["Network", "Wi-Fi, wired connections and VPN profiles", "network-wireless", 44],
            ["Bluetooth", "Connect a headset, keyboard or other device", "preferences-system-bluetooth", 45],
            ["Power", "Battery, sleep and performance preferences", "battery", 46],
            ["Touchpad", "Scrolling, tapping and sensitivity", "input-touchpad", 47],
            ["Keyboard", "Layouts and repeat speed", "input-keyboard", 48]
        ],
        [
            ["Inspect a download", "Check file type, name and SHA-256 locally", "document-preview", 62],
            ["ThreatIntercept Guard", "Optional antivirus download and monitoring", "security-high", 61],
            ["Secure Boot status",
             secureBoot === "enabled" ? "Enabled in firmware · View boot details" :
             secureBoot === "disabled" ? "Disabled in firmware · View boot details" :
             secureBoot === "unavailable" ? "UEFI information is unavailable" :
             "Firmware state unknown · View boot details", "view-certificate", 54],
            ...(needsPassword ? [] : [
                ["Screen locking", "Set a timeout and require a password after sleep", "system-lock-screen", 49]
            ]),
            ["File search", "Choose which locations and file contents to index", "system-search", 50],
            live
                ? ["Live User Password", needsPassword ? "Set a screen unlock password for this session" :
                   "Change the screen unlock password for this session", "dialog-password", 53]
                : ["User accounts", "Manage local accounts and passwords", "system-users", 51]
        ],
        [
            ["Visor Guide", "Search offline for setup, shortcuts and troubleshooting", "help-browser", 64],
            ["System information", "View hardware and software with Fastfetch", "computer", 65],
            ["Visor Updates", "Check package mirrors and review upgrades", "system-software-update", 63],
            ["Cyphra Updates", "Check for a signed browser release", "cyphra", 69],
            ["All System Settings", "Open the full KDE settings application", "preferences-system", 60]
        ]
    ]
    Component.onCompleted: {
        Qt.application.desktopFileName = "visor-settings"
        show()
    }
    Shortcut { sequence: "Esc"; onActivated: win.close() }
    Shortcut { sequence: "Ctrl+Tab"; onActivated: win.page = (win.page + 1) % 4 }
    onPageChanged: scroll.contentItem.contentY = 0

    component Tile: Button {
        id: tile
        property bool selected: false
        Layout.fillWidth: true
        hoverEnabled: true
        font.pixelSize: win.narrow ? 12 : 14
        font.weight: Font.Medium
        palette.buttonText: selected ? "#101720" : "#f1f6fc"
        icon.color: "transparent"
        icon.width: 19
        icon.height: 19
        spacing: 10
        background: Rectangle {
            radius: 9
            color: tile.selected ? win.accent : tile.down ? "#31455a" : tile.hovered ? "#273848" : "#1c2836"
            border.width: tile.visualFocus ? 2 : 0
            border.color: "#eff8ff"
        }
    }

    RowLayout {
        anchors.fill: parent
        spacing: 0
        Rectangle {
            Layout.fillHeight: true
            Layout.preferredWidth: win.narrow ? 98 : 203
            color: "#151f2c"
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: win.narrow ? 7 : 17
                spacing: win.small ? 6 : 10
                RowLayout {
                    Layout.topMargin: win.small ? 0 : 7
                    Layout.bottomMargin: win.small ? 2 : 18
                    Image {
                        source: "file:///usr/share/icons/hicolor/scalable/apps/visor.svg"
                        Layout.preferredWidth: 40
                        Layout.preferredHeight: 40
                        sourceSize: Qt.size(80, 80)
                    }
                    Label {
                        visible: !win.narrow
                        text: "Visor Settings"
                        color: "#f0f7ff"
                        font.pixelSize: 16
                        font.bold: true
                    }
                }
                Repeater {
                    model: win.labels
                    Tile {
                        required property int index
                        required property string modelData
                        Layout.preferredHeight: win.small ? 33 : 43
                        selected: index === win.page
                        text: modelData
                        icon.name: win.icons[index]
                        display: win.narrow ? AbstractButton.TextOnly : AbstractButton.TextBesideIcon
                        ToolTip.visible: win.narrow && (hovered || visualFocus)
                        ToolTip.text: text
                        onClicked: win.page = index
                    }
                }
                Item { Layout.fillHeight: true }
                Tile {
                    Layout.preferredHeight: win.small ? 33 : 43
                    text: win.narrow ? "Settings" : "All settings"
                    icon.name: "preferences-system"
                    display: win.narrow ? AbstractButton.TextOnly : AbstractButton.TextBesideIcon
                    ToolTip.visible: hovered || visualFocus
                    ToolTip.text: "System Settings  ·  Meta+I"
                    onClicked: Qt.exit(60)
                }
            }
        }
        ScrollView {
            id: scroll
            Layout.fillWidth: true
            Layout.fillHeight: true
            contentWidth: availableWidth
            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
            ColumnLayout {
                width: scroll.availableWidth - (win.narrow ? 36 : 60)
                x: win.narrow ? 18 : 30
                spacing: 10
                Label {
                    Layout.topMargin: win.small ? 12 : 26
                    text: ["Make it yours", "Devices & connections", "Privacy & protection", "Help & updates"][win.page]
                    color: "#f5f8ff"
                    font.pixelSize: win.narrow ? 23 : 28
                    font.weight: Font.DemiBold
                }
                Label {
                    Layout.fillWidth: true
                    Layout.bottomMargin: 8
                    color: "#afc0d2"
                    font.pixelSize: 14
                    wrapMode: Text.Wrap
                    text: ["Select a background or color scheme to apply it immediately.",
                           "Choose a device to open its system settings.",
                           "Firewall service  ·  " + (win.firewall === "active" ? "Active" :
                                win.firewall === "check" ? "Not active" : "Status unavailable") +
                           ".  Clipboard history is session-only by default." +
                           (win.needsPassword ? "\nSet Live User Password before locking the screen. The root password cannot unlock Plasma." : ""),
                           "Press Meta+I at any time to open KDE System Settings."][win.page]
                }
                GridLayout {
                    visible: win.page === 0
                    columns: 2
                    columnSpacing: 10
                    rowSpacing: 10
                    Layout.fillWidth: true
                    Repeater {
                        model: [["Fold", "Visor"], ["Estuary", "VisorEstuary"],
                                ["Lagoon", "VisorLagoon"], ["Orbit", "VisorOrbit"]]
                        Tile {
                            id: preview
                            required property int index
                            required property var modelData
                            text: modelData[0]
                            Layout.preferredWidth: 1
                            Layout.preferredHeight: win.small ? 88 : 121
                            padding: 3
                            onClicked: Qt.exit(70 + index)
                            contentItem: Item {
                                Image {
                                    anchors.fill: parent
                                    source: "file:///usr/share/wallpapers/" + preview.modelData[1] + "/contents/images/1920x1080.svg"
                                    sourceSize: Qt.size(640, 360)
                                    fillMode: Image.PreserveAspectCrop
                                    clip: true
                                }
                                Rectangle {
                                    anchors.left: parent.left
                                    anchors.bottom: parent.bottom
                                    anchors.margins: 9
                                    radius: 6
                                    color: preview.hovered ? win.accent : "#d10c141f"
                                    width: caption.implicitWidth + 18
                                    height: 25
                                    Label {
                                        id: caption
                                        anchors.centerIn: parent
                                        text: preview.text
                                        color: preview.hovered ? "#091822" : "white"
                                        font.pixelSize: 13
                                    }
                                }
                            }
                        }
                    }
                }
                RowLayout {
                    visible: win.page === 0
                    Layout.fillWidth: true
                    Layout.bottomMargin: 4
                    spacing: 8
                    Repeater {
                        model: ["Visor Dusk", "Breeze Light", "Breeze Dark"]
                        Tile {
                            required property string modelData
                            required property int index
                            text: modelData
                            font.pixelSize: win.narrow ? 12 : 14
                            Layout.preferredWidth: 1
                            Layout.preferredHeight: 38
                            onClicked: Qt.exit(66 + index)
                        }
                    }
                }
                Repeater {
                    model: win.sections[win.page]
                    Tile {
                        id: option
                        required property var modelData
                        text: modelData[0]
                        icon.name: modelData[2]
                        Accessible.description: modelData[1]
                        Layout.preferredHeight: 64
                        onClicked: Qt.exit(modelData[3])
                        contentItem: RowLayout {
                            spacing: 11
                            IconImage {
                                Layout.leftMargin: 9
                                sourceSize: Qt.size(21, 21)
                                name: option.icon.name
                                color: "transparent"
                            }
                            ColumnLayout {
                                spacing: 3
                                Label {
                                    text: option.text
                                    color: "#f3f8fc"
                                    font.weight: Font.DemiBold
                                    font.pixelSize: 14
                                }
                                Label {
                                    Layout.fillWidth: true
                                    text: option.modelData[1]
                                    font.pixelSize: 12
                                    color: "#bbcbda"
                                    elide: Text.ElideRight
                                }
                            }
                            Label {
                                Layout.rightMargin: 12
                                text: "›"
                                font.pixelSize: 24
                                color: win.accent
                            }
                        }
                    }
                }
                Item { Layout.preferredHeight: 12 }
            }
        }
    }
}
