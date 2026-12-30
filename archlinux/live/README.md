# Visor Live

USB Live and USB Lab boot directly into a temporary Plasma desktop. Visor
Live opens at sign-in. Reopen it from the USB icon on the panel or run
`visor-live`. USB Lab also links to the Visor Lab tools.

## Choose a desktop password

Open **Live user password** in the USB panel or the welcome screen on
installable media. You can also search for **Live User Password** in
Applications or run `visor-live-password` from Konsole. Choose and confirm
a temporary password for `liveuser`. Reopen the same action to change it
with your current password. This works offline and expires at restart.

The desktop password unlocks Plasma. Automatic sign-in stays enabled.
USB Live and USB Lab use a separate root password for administrator
commands. On installable media, Setup creates a separate administrator
account and password on the target disk.

## Enable administrator access

1. Choose **Set root password** in Visor Live and confirm the switch to a
   text console. Use the machine's keyboard and display, or the VM console.
2. Enter a unique password twice. The prompt hides all characters and
   times out after two minutes. Plasma should reappear automatically.
3. Enter this password when `sudo` asks. Choose **Change root password**
   to change it during this boot.

To do the same from Konsole, run `visor-live --password`. After setup,
`sudo -i` opens a root shell. Type `exit` when finished. There is no
factory password. Restarting locks root again.

The first setup requires a **local Linux virtual console**. It switches
to tty9 using `openvt`. The console must be free. If the screen does not
switch back, press Ctrl+Alt+F1 or Ctrl+Alt+F2 to return to the desktop.
A remote shell alone cannot complete setup.

Two narrow first-use actions run through `sudo` without a password.
The root setup helper checks the original read-only USB image, refuses
existing passwords and runs `passwd root` on a separate console. It cannot
accept passwords through an argument or the caller's input stream.
The desktop helper can only initialize the locked `liveuser` account.
Later desktop changes use the unprivileged `passwd` command.
Other sudo commands prompt for the root password every time. The desktop
still signs in automatically, so keep physical control of the machine.

## Add software for one session

Connect to the network. Choose **Install software**, enter one or more
Arch package names separated by spaces and review the full update before
accepting. If needed, Visor Live offers to set the temporary root password.
From Konsole, these commands show status, check for updates, and add
`tree` in a full Arch transaction.

```bash
visor-live --status
visor-update --check
visor-update --install tree
```

You can also use `sudo pacman -Syu tree`. Package signing keys initialize
locally at boot. If the keyring is still starting, check it with
`systemctl status visor-live-pacman-keyring.service`. Offline boot disables
network services. Reboot in a network-enabled mode to download packages.

Allow space for downloaded packages, unpacked files and working memory.
The default writable layer uses RAM on demand up to 2 GiB. The **workspace**
boot option sets the limit to half of RAM. This shares memory with the
desktop and running apps. Copying the ISO to RAM also uses memory. Choose
a newer ISO if an upgrade is too large.

## Session privacy

**Session and privacy details** reports available memory, temporary storage,
active swap devices and the state of the firewall, NetworkManager, automatic
mounting and package keyring services. **Clear clipboard history** asks
Plasma to clear the clipboard and its history. Open apps may retain copies.

Files and packages in the live system disappear at restart. External disks
and online services can retain changes. Administrator commands can mount
and modify physical disks. Shut down the session before leaving the machine.

## Test the controls

Run these checks from the repository root. Tests use temporary directories
and simulated console and package commands. They do not change accounts.

```bash
python3 -B -m unittest discover -s archlinux/live
visudo -c -f archlinux/live/10-visor-usb
```

For a VM test, boot each USB edition with no host disks attached. Confirm
`sudo -n id` fails before setup, the console returns to Plasma after setup,
`sudo id` prompts for the new password and a second `sudo -n id` still fails.
Install `tree` and check its version. Restart from the ISO and confirm the
temporary password and package are gone. Repeat the status check in offline
mode and confirm the updater stops before contacting mirrors.
