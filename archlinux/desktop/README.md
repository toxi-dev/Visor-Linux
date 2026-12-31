# Visor Linux desktop

Search for **Visor Settings** in Applications. The panel shortcut opens
the same window on a new profile. Press **Meta+I** for KDE System Settings.

- **Desktop** applies Fold, Estuary, Lagoon or Orbit in one click. Use
  **All wallpapers** for your own images. Try Visor Dusk or either Breeze
  color scheme. The window closes after applying a choice.
- **Devices** opens the Plasma pages for monitors, audio, network, Bluetooth,
  power, touchpad and keyboard. Available options depend on your hardware.
- **Privacy** shows the firewall and firmware Secure Boot states and links to file search,
  screen locking, account settings and the optional antivirus. Choose
  **Secure Boot status** to open a read-only UEFI report in Konsole.
  You can also run `visor-secure-boot status` directly. Right-click a
  local file in Dolphin and choose **Inspect with Visor** to check its name,
  program header, execute bits and SHA-256 without launching it. Compare the
  digest with a trusted source. A match alone cannot establish file safety.
- **Help** opens Visor Guide, package updates or a system summary. Run
  `fastfetch` in Konsole for the same summary and two-tone V. A personal
  Fastfetch configuration takes precedence over the Visor default.

The settings and inspection tools run on demand as the desktop user.
**Ctrl+Tab** cycles between settings pages. **Esc** closes the window.

## Offline help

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
| Home | Cyan | — |
| USB Live | Mint | Visor Live |
| Cybersecurity | Blue | — |
| Cybersecurity Lab | Amber | Visor Lab Tools |
| USB Lab | Violet | Visor Live and Visor Lab Tools |

Every edition pins Visor Settings, Dolphin, Konsole, Visor Guide and a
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
