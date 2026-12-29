# Visor Linux desktop

Open **Visor Guide** on the panel for desktop shortcuts, software updates
and privacy settings. Press **Ctrl+F** to search across topics. Search
matches every word you enter, in any order. Try `private window` or
`install software`. Press Escape to clear a search, then Escape again
to close the guide. You can also use the arrow keys to browse topics
and select text to copy it.

Right-click the panel icon for Visor Updates, optional
[ThreatIntercept Guard](../guard/README.md) and System Settings.
USB editions add Visor Live and a guide to the four boot choices.
Lab editions add Visor Lab Tools and a page on local file analysis.
The guide runs on demand with Plasma's existing Qt Quick runtime.
Search runs locally and works without a network connection.

## Building the desktop

`archlinux/desktop/stage.sh /absolute/path/to/airootfs` stages the overlay
after the browser, Guard launcher, USB controls, updater and Lab Tools. It reads
`VARIANT_ID` in the image's `etc/os-release` to coordinate the wallpaper,
launcher icon and guide accents. The desktop uses Breeze Dark and standard
Breeze application icons.

| Edition | Accent | Additional panel apps |
| --- | --- | --- |
| Home | Cyan | System Settings |
| USB Live | Mint | Visor Live |
| Cybersecurity | Blue | System Settings |
| Cybersecurity Lab | Amber | System Settings and Visor Lab Tools |
| USB Lab | Violet | Visor Live and Visor Lab Tools |

Every edition pins Dolphin, Konsole, Visor Guide and a
[Cyphra browser](../browser/README.md). Home and USB Live pin Cyphra Home.
The three security editions pin Cyphra Public. To preview the guide after
staging, use Qt 6 on a graphical Arch host and run
`qml6 /absolute/path/to/airootfs/usr/share/visor/guide/Guide.qml`.

The profile must provide a local `liveuser` and its home directory. Plasma
Login Manager starts the regular Plasma Wayland session for that account.
The live profile turns off automatic idle and resume screen locking
because the temporary user has no usable login password. The installer
removes the live login and screen-lock overrides.

Arch provides the login service and the Plasma Wayland session. XWayland
provides compatibility for X11 applications within the Wayland session.
[Plasma Login Manager files](https://archlinux.org/packages/extra/x86_64/plasma-login-manager/files/)
[Plasma Workspace files](https://archlinux.org/packages/extra/x86_64/plasma-workspace/files/)
