# Visor Linux desktop

Open **Visor Guide** on the panel for desktop shortcuts, software updates
and privacy settings. Right-click its icon to launch Visor Updates or System
Settings. On USB editions the guide also explains the four startup choices.
The Lab editions include an extra page on local file analysis.

The guide runs on demand with Plasma's existing Qt Quick runtime. It reads
only local assets and has no background service or network requests. Use
the arrow keys to switch topics, select text to copy it and press Escape
to close the window.

## Building the desktop

`archlinux/desktop/stage.sh /absolute/path/to/airootfs` stages the overlay
after the browser, USB controls, updater and Lab Tools. It reads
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

Every edition pins Dolphin, Konsole and Visor Guide. Plasma pins Cyphra
when its desktop entry is present and Firefox otherwise. To preview the
guide without booting an ISO, use Qt 6 on a graphical Arch host and run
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
