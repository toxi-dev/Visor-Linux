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
    readonly property bool usesPublic: lab || edition === "cybersecurity"
    readonly property string editionName: ({
        "home": "Home", "usb": "USB Live", "usb-lab": "USB Lab",
        "cybersecurity": "Cybersecurity", "cybersecurity-lab": "Cybersecurity Lab"
    })[edition]

    title: "Visor Guide"
    color: "#101823"
    readonly property bool compact: width < 720 || height < 455
    width: Math.min(910, Screen.width - 32)
    height: Math.min(590, Screen.height - 96)
    minimumWidth: 470
    minimumHeight: 300
    Component.onCompleted: {
        Qt.application.desktopFileName = "visor-guide"
        show()
    }
    Shortcut {
        sequence: "Ctrl+F"
        onActivated: {
            search.forceActiveFocus()
            search.selectAll()
        }
    }
    Shortcut {
        sequence: "Esc"
        onActivated: {
            if (search.text.length > 0) {
                search.clear()
                navigation.forceActiveFocus()
            } else {
                guide.close()
            }
        }
    }

    // All content is local. This window does not access the network, launch
    // external programs or request privileges.
    readonly property var pages: [
        {
            name: "First steps",
            rows: [
                usb
                    ? ["Open Visor Live", "Select Visor Live on the panel to check free space, set a temporary root password or install software. Your settings and password reset on reboot."]
                    : ["Try it or install it", "Boot in UEFI mode. Setup can use a blank disk or an empty Linux partition with an existing EFI partition. Leave them unmounted. Check the target carefully and back up your files and recovery keys first."],
                ["Get connected", "Choose the network icon beside the clock to join Wi-Fi. Open Visor Settings for displays, sound and input. Press Meta+I for all KDE System Settings."],
                ["Quick access", "Right-click Visor Guide on the panel for updates, optional ThreatIntercept Guard and System Settings. Press Meta (the Windows key) to find any app."],
                ["Adjust the display", "If a window is cut off, hold Meta and drag it with the left mouse button. In System Settings, open Display & Monitor to adjust resolution or scale."],
                ["Make it yours", "Open Visor Settings to choose a background or apply Visor Dusk. Right-click an open app on the panel and choose Pin to Task Manager."]
            ]
        },
        {
            name: "Apps & updates",
            rows: [
                ["Check for updates", "Open Visor Updates to review Arch packages. Connect to the network first. In Konsole, run visor-update --check to check without installing."],
                usb
                    ? ["Add a package for this session", "In Visor Live, choose Set root password and follow the console prompts. Then choose Install software. Use the same password for sudo. Check space first, as upgrades can fill RAM."]
                    : ["Install software", "In Konsole, run visor-update --install tree to upgrade and add the tree package. Substitute the package you need. On an installed system, enter your own password for sudo."],
                ["ThreatIntercept Guard · optional", "Open ThreatIntercept Guard in Applications for an optional antivirus scanner. Review the download before installing it for your account. Live installs disappear at restart. A clean scan cannot guarantee safety."],
                ["Update Cyphra", "In Visor Settings, choose Help → Cyphra Updates. Close all browser windows before installing. Live sessions can check for updates. Boot newer media to update a live browser."],
                usesPublic
                    ? ["Cyphra Public", "Right-click the browser on the panel to choose Personal or Work. Visor Updates does not update the bundled browser. Use a current browser for sensitive activity."]
                    : ["Cyphra Home", "Web links open in Cyphra Home. Right-click the panel icon for a private window. Browser releases are separate from Arch package updates. Use a current browser for sensitive activity."],
                ["Live user password", "Open Live User Password in Applications to set or change the liveuser password until restart. USB Live and USB Lab use a separate temporary root password for sudo. Installed systems use the administrator account you create in Setup."],
                ["Refresh live media", "Live changes disappear when you restart. To update the USB itself, download a newer Visor ISO and verify its SHA-256 checksum before writing the drive."]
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
                ["Inspect a download", "In Dolphin, right-click a local file and choose Inspect with Visor. Compare the SHA-256 with the publisher’s checksum. This checks for suspicious names and executable headers. Use ThreatIntercept Guard for an antivirus scan."],
                ["Clipboard and file search", "Clipboard history resets between sessions by default. File search indexes names without reading file contents by default. To review your settings, open the clipboard menu or Visor Settings → Privacy → File search."],
                ["Check the firewall", "In Konsole, run systemctl is-active nftables to check whether the firewall service is running."],
                ["Secure Boot status", "Open Visor Settings → Privacy → Secure Boot status or run visor-secure-boot status in Konsole. This report reads the UEFI settings and leaves firmware keys unchanged. If you use an owner-signed Visor boot image on disk, rebuild it after kernel updates before restarting."],
                ["Browser privacy", "A private window still exposes network traffic to the sites you visit. Downloads and bookmarks can remain after you close the window."],
                usb
                    ? ["Before you leave", "Sign out, save files you want to keep and use Clear clipboard history in Visor Live. Shut down the session before leaving the machine."]
                    : ["Before you leave", "Sign out of online accounts, close private documents and save files you want to keep. Shut down the live session before leaving the machine."]
            ]
        },
        {
            name: "Shortcuts",
            rows: [
                ["Ctrl + F in Visor Guide", "Search all topics offline. Press Escape to clear your search or to close the guide."],
                ["Meta + I", "Open KDE System Settings. For wallpapers, devices, privacy and updates, search for Visor Settings."],
                ["Meta + E", "Open Dolphin. Press F3 for a split view or Ctrl + L to type a path."],
                ["Ctrl + Alt + T", "Open Konsole. Use Ctrl + Shift + C and Ctrl + Shift + V to copy and paste."],
                ["Alt + Space", "Open KRunner to find applications, perform calculations or convert units."],
                ["Meta + Left  /  Meta + Right", "Tile the active window on one side of the screen."],
                ["Meta + W", "See open windows in Plasma Overview. Press Escape to return."]
            ]
        }
    ]

    readonly property string query: search.text.trim().toLowerCase()
    readonly property var rows: {
        if (!query)
            return pages[Math.max(navigation.currentIndex, 0)].rows

        const matches = []
        const words = query.split(/\s+/)
        for (const page of pages) {
            for (const row of page.rows) {
                const text = (page.name + " " + row.join(" ")).toLowerCase()
                if (words.every(word => text.includes(word)))
                    matches.push([row[0], row[1], page.name])
            }
        }
        return matches
    }
    onRowsChanged: if (body && body.contentItem) body.contentItem.contentY = 0

    RowLayout {
        anchors.fill: parent
        spacing: 0

        ColumnLayout {
            Layout.minimumWidth: guide.compact ? 164 : 218
            Layout.maximumWidth: Layout.minimumWidth
            Layout.fillHeight: true
            spacing: 0
            RowLayout {
                Layout.fillWidth: true
                Layout.margins: guide.compact ? 12 : 20
                spacing: 10
                Image {
                    source: "../../icons/hicolor/scalable/apps/visor.svg"
                    sourceSize: Qt.size(40, 40)
                    visible: !guide.compact
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    Label {
                        text: "Visor Linux"
                        font.pixelSize: 19
                        font.weight: Font.DemiBold
                        color: "#eef4fc"
                    }
                    Label {
                        Layout.fillWidth: true
                        text: guide.editionName
                        wrapMode: Text.Wrap
                        color: guide.accent
                        font.pixelSize: 13
                    }
                }
            }

            TextField {
                id: search
                Layout.fillWidth: true
                Layout.leftMargin: 12
                Layout.rightMargin: 12
                Layout.bottomMargin: 14
                Layout.preferredHeight: 36
                placeholderText: guide.compact ? "Find a topic" : "Find a topic    Ctrl+F"
                Accessible.name: "Search the guide"
                font.pixelSize: 13
                color: "#f0f3f8"
                selectByMouse: true
                placeholderTextColor: "#adbccf"
                leftPadding: 10
                rightPadding: clearButton.visible ? 32 : 10
                background: Rectangle {
                    color: "#0b121c"
                    radius: 7
                    border.color: search.activeFocus ? guide.accent : "#334357"
                }
                ToolButton {
                    id: clearButton
                    visible: search.text.length > 0
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    width: 32
                    height: 32
                    Accessible.name: "Clear search"
                    contentItem: Label {
                        text: "×"
                        font.pixelSize: 19
                        color: "#d0dbe8"
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                    }
                    onClicked: {
                        search.clear()
                        search.forceActiveFocus()
                    }
                }
            }

            ListView {
                id: navigation
                Layout.fillHeight: true
                Layout.fillWidth: true
                Layout.leftMargin: 10
                Layout.rightMargin: 10
                clip: true
                focus: true
                currentIndex: 0
                model: guide.pages
                spacing: 3
                ScrollBar.vertical: ScrollBar {}
                delegate: ItemDelegate {
                    id: topic
                    required property var modelData
                    required property int index
                    width: ListView.view.width
                    height: guide.compact ? 34 : 40
                    highlighted: ListView.isCurrentItem && !guide.query
                    Accessible.name: modelData.name
                    onClicked: {
                        search.clear()
                        navigation.currentIndex = index
                        navigation.forceActiveFocus()
                    }
                    leftPadding: 12
                    contentItem: Label {
                        text: topic.modelData.name
                        color: topic.highlighted ? guide.accent : "#c5cfdf"
                        font.pixelSize: 14
                        font.weight: topic.highlighted ? Font.DemiBold : Font.Normal
                        verticalAlignment: Text.AlignVCenter
                    }
                    background: Rectangle {
                        radius: 7
                        color: topic.highlighted ? Qt.alpha(guide.accent, 0.13)
                                                 : (topic.hovered ? "#1b2a3d" : "transparent")
                        Rectangle {
                            anchors.verticalCenter: parent.verticalCenter
                            width: 3
                            height: 19
                            radius: 1.5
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
                    id: article
                    readonly property int inset: guide.compact ? 16 : 30
                    width: body.availableWidth
                    spacing: 0
                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: guide.compact ? 62 : 108
                        Layout.bottomMargin: guide.compact ? 15 : 23
                        color: "#101823"
                        clip: true
                        Image {
                            anchors.right: parent.right
                            anchors.verticalCenter: parent.verticalCenter
                            width: parent.height * 2.8
                            height: parent.height
                            source: "../../wallpapers/Visor/contents/images/1920x1080.svg"
                            sourceSize: Qt.size(640, 360)
                            fillMode: Image.PreserveAspectCrop
                            verticalAlignment: Image.AlignBottom
                        }
                        Rectangle {
                            anchors.fill: parent
                            gradient: Gradient {
                                orientation: Gradient.Horizontal
                                GradientStop { position: 0; color: "#172536" }
                                GradientStop { position: 0.56; color: "#172536" }
                                GradientStop { position: 1; color: "transparent" }
                            }
                        }
                        Column {
                            anchors.left: parent.left
                            anchors.leftMargin: article.inset
                            anchors.verticalCenter: parent.verticalCenter
                            spacing: 4
                            Label {
                                visible: !guide.compact
                                text: guide.query ? "OFFLINE SEARCH" : "VISOR GUIDE"
                                font.pixelSize: 11
                                font.letterSpacing: 1.65
                                font.weight: Font.DemiBold
                                color: guide.accent
                            }
                            Label {
                                text: guide.query ? (guide.rows.length === 1 ? "1 result" : guide.rows.length + " results")
                                                  : guide.pages[Math.max(0, navigation.currentIndex)].name
                                color: "#f3f6fb"
                                font.pixelSize: guide.compact ? 21 : 29
                                font.weight: Font.DemiBold
                            }
                        }
                    }
                    Label {
                        Layout.fillWidth: true
                        Layout.leftMargin: article.inset
                        Layout.rightMargin: article.inset
                        visible: !guide.rows.length
                        text: "Try a shorter search or choose a topic on the left."
                        color: "#d0dbe8"
                        wrapMode: Text.Wrap
                    }
                    Repeater {
                        model: guide.rows
                        delegate: ColumnLayout {
                            required property var modelData
                            Layout.fillWidth: true
                            Layout.leftMargin: article.inset
                            Layout.rightMargin: article.inset
                            Layout.bottomMargin: guide.compact ? 15 : 20
                            spacing: 5
                            Label {
                                visible: !!parent.modelData[2]
                                text: parent.modelData[2] || ""
                                color: "#a7b6c8"
                                font.pixelSize: 12
                            }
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
