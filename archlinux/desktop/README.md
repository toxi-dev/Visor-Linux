# Visor Linux live desktop

Every graphical edition stages this overlay into its Archiso `airootfs`
with `archlinux/desktop/stage.sh /absolute/path/to/airootfs`. The desktop
uses Breeze Dark, the geometric wallpaper and V icon in `assets/`, and
standard Breeze icons for applications and system actions.

Stage edition-specific browser packages before the desktop overlay. The
taskbar pins Cyphra when its desktop entry is present and Firefox otherwise.

The profile must provide a local `liveuser` and its home directory. Plasma
Login Manager starts the regular Plasma Wayland session for that account.
The live profile turns off automatic idle and resume screen locking
because the temporary user has no usable password. An installed edition
should provide its own authentication and screen-lock defaults.

Arch provides the login service and the Plasma Wayland session. XWayland
provides compatibility for X11 applications within the Wayland session.
[Plasma Login Manager files](https://archlinux.org/packages/extra/x86_64/plasma-login-manager/files/)
[Plasma Workspace files](https://archlinux.org/packages/extra/x86_64/plasma-workspace/files/)
