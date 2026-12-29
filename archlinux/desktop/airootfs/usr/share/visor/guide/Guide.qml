pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ApplicationWindow {
    id: guide

    readonly property string edition: "%EDITION%"
    readonly property color accent: "#%ACCENT%"
    readonly property bool usb: edition === "usb" || edition === "usb-lab"
    readonly property bool lab: edition.endsWith("-lab")
    readonly property bool cyphra: lab || edition === "cybersecurity"
    readonly property string editionName: ({
        "home": "Home", "usb": "USB Live", "usb-lab": "USB Lab",
        "cybersecurity": "Cybersecurity", "cybersecurity-lab": "Cybersecurity Lab"
    })[edition]

    title: "Visor Guide"
    color: "#101823"
    width: Math.min(850, Screen.width - 40)
    height: Math.min(540, Screen.height - 96)
    minimumWidth: 560
    minimumHeight: 340
    Component.onCompleted: {
        Qt.application.desktopFileName = "visor-guide"
        show()
    }
    Shortcut { sequence: "Esc"; onActivated: guide.close() }

    // All content is local. This window does not access the network, launch
    // external programs or request privileges.
    readonly property var pages: [
        {
            name: "First steps",
            rows: [
                usb
                    ? ["Open Visor Live", "Select Visor Live on the panel to check free space, set a temporary root password or install software. Your settings and password reset on reboot."]
                    : ["Try it or install it", "In the live desktop, open Install Visor Linux to set up a blank disk in UEFI mode. The installer erases the selected drive. Back up your files first."],
                ["Get connected", "Choose the network icon beside the clock to join Wi-Fi. Open System Settings to change the display, sound or trackpad."],
                ["Find an app", "Press Meta (the Windows key) and start typing. Right-click Visor Guide on the panel for Visor Updates and System Settings."],
                ["Make it yours", "Right-click the desktop to change the wallpaper. Right-click an open app on the panel and choose Pin to Task Manager."]
            ]
        },
        {
            name: "Apps & updates",
            rows: [
                ["Check for updates", "Open Visor Updates to review Arch packages. Connect to the network first. In Konsole, run visor-update --check to check without installing."],
                usb
                    ? ["Add a package for this session", "In Visor Live, choose Set root password and follow the console prompts. Then choose Install software. Use the same password for sudo. Check space first, as upgrades can fill RAM."]
                    : ["Install software", "Open Konsole and run sudo pacman -Syu tree to update and add the tree package. Substitute the package you need. On an installed system, enter your own password for sudo."],
                ["Refresh live media", "Live changes disappear when you restart. To update the USB itself, download a newer Visor ISO and verify its SHA-256 checksum before writing the drive."],
                cyphra
                    ? ["Cyphra", "Right-click the browser on the panel to choose Personal or Work. Visor Updates does not update the bundled browser. Use a current browser for sensitive activity."]
                    : ["Firefox", "Visor Updates also updates Firefox. Right-click its panel icon to open a private window."]
            ]
        },
        ...(usb ? [{
            name: "Boot options",
            rows: [
                ["Standard session", "Start normally for a temporary desktop. The writable layer can use up to 2 GiB of RAM. Keep the boot drive connected."],
                ["Copy to RAM", "The live image is copied into memory at startup. Allow extra RAM for the image, the desktop and your running apps."],
                ["Offline", "Boot with network services disabled. Local tools still work. Restart into a network-enabled session for updates."],
                ["Workspace", "Allow temporary files and package changes to use up to half of RAM. Run btop in Konsole to check how much memory your apps are using."]
            ]
        }] : []),
        ...(lab ? [{
            name: "Lab tools",
            rows: [
                ["Open Visor Lab Tools", "Use the panel launcher to find local analysis tools. Work on a copy of the file or disk image you want to examine."],
                ["Inspect a file", "ExifTool shows metadata such as camera details and location. Run exiftool photo.jpg in the folder containing your copy."],
                ["Compare copies", "Use sha256sum on the original file and its copy. Compare both digests before analysis and check the original again afterwards."],
                ["Review saved traffic", "Open a capture file in Wireshark. Keep captures private, as they can include personal data and internal addresses."]
            ]
        }] : []),
        {
            name: "Privacy",
            rows: [
                usb
                    ? ["Temporary storage", "The live system disables swap and automatic disk mounting. Files you explicitly write to another drive or send over a network can remain there."]
                    : ["Live and installed sessions", "The live desktop resets on reboot. Files and settings on an installed system persist. The installer currently creates an unencrypted filesystem."],
                ["Check the firewall", "In Konsole, run systemctl is-active nftables to check whether the firewall service is running."],
                ["Browser privacy", "A private window still exposes network traffic to the sites you visit. Downloads and bookmarks can remain after you close the window."],
                usb
                    ? ["Before you leave", "Sign out, save files you want to keep and use Clear clipboard history in Visor Live. Shut down the session before leaving the machine."]
                    : ["Before you leave", "Sign out of online accounts, close private documents and save files you want to keep. Shut down the live session before leaving the machine."]
            ]
        },
        {
            name: "Shortcuts",
            rows: [
                ["Meta + E", "Open Dolphin. Press F3 for a split view or Ctrl + L to type a path."],
                ["Ctrl + Alt + T", "Open Konsole. Use Ctrl + Shift + C and Ctrl + Shift + V to copy and paste."],
                ["Alt + Space", "Open KRunner to find applications, perform calculations or convert units."],
                ["Meta + Left  /  Meta + Right", "Tile the active window on one side of the screen."],
                ["Meta + W", "See open windows in Plasma Overview. Press Escape to return."]
            ]
        }
    ]

    RowLayout {
        anchors.fill: parent
        spacing: 0

        ColumnLayout {
            Layout.minimumWidth: guide.width >= 700 ? 218 : 180
            Layout.maximumWidth: Layout.minimumWidth
            Layout.fillHeight: true
            spacing: 0
            Image {
                Layout.fillWidth: true
                Layout.preferredHeight: guide.height >= 480 ? 116 : 0
                source: "../../wallpapers/Visor/contents/images/1920x1080.svg"
                sourceSize: Qt.size(512, 288)
                fillMode: Image.PreserveAspectCrop
                clip: true
            }
            Label {
                Layout.leftMargin: 20
                Layout.topMargin: 18
                text: "Visor Linux"
                font.pixelSize: 21
                font.weight: Font.DemiBold
                color: "#eef4fc"
            }
            Label {
                Layout.leftMargin: 20
                Layout.bottomMargin: 18
                text: guide.editionName
                color: guide.accent
                font.pixelSize: 14
            }
            ListView {
                id: navigation
                Layout.fillHeight: true
                Layout.fillWidth: true
                clip: true
                focus: true
                currentIndex: 0
                model: guide.pages
                onCurrentIndexChanged: if (body && body.contentItem) body.contentItem.contentY = 0
                delegate: ItemDelegate {
                    id: topic
                    required property var modelData
                    required property int index
                    width: ListView.view.width
                    height: 40
                    highlighted: ListView.isCurrentItem
                    onClicked: navigation.currentIndex = index
                    leftPadding: 20
                    contentItem: Label {
                        text: topic.modelData.name
                        color: topic.highlighted ? guide.accent : "#c5cfdf"
                        font.pixelSize: 14
                        verticalAlignment: Text.AlignVCenter
                    }
                    background: Rectangle {
                        color: topic.highlighted ? "#203042" : (topic.hovered ? "#172435" : "transparent")
                        Rectangle {
                            width: 3
                            height: parent.height
                            color: guide.accent
                            visible: topic.highlighted
                        }
                    }
                }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            color: "#172230"
            ScrollView {
                id: body
                anchors.fill: parent
                contentWidth: availableWidth
                clip: true
                ScrollBar.vertical.policy: contentHeight > height ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff
                ColumnLayout {
                    width: body.availableWidth
                    spacing: 0
                    Label {
                        Layout.margins: 28
                        Layout.fillWidth: true
                        text: guide.pages[navigation.currentIndex].name
                        color: "#f3f6fb"
                        font.pixelSize: 26
                        font.weight: Font.DemiBold
                    }
                    Repeater {
                        model: guide.pages[navigation.currentIndex].rows
                        delegate: ColumnLayout {
                            required property var modelData
                            Layout.fillWidth: true
                            Layout.leftMargin: 28
                            Layout.rightMargin: 28
                            Layout.bottomMargin: 20
                            spacing: 5
                            Label {
                                Layout.fillWidth: true
                                color: guide.accent
                                text: parent.modelData[0]
                                wrapMode: Text.Wrap
                                font.pixelSize: 16
                                font.weight: Font.DemiBold
                            }
                            TextEdit {
                                Layout.fillWidth: true
                                color: "#d0dbe8"
                                text: parent.modelData[1]
                                readOnly: true
                                selectByMouse: true
                                wrapMode: TextEdit.Wrap
                                font.pixelSize: 14
                            }
                        }
                    }
                }
            }
        }
    }
}
