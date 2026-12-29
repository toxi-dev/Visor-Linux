# Visor Updates

Open **Visor Updates** in the Plasma application menu, or run these commands
from a regular user account. Choose the command for the task you want.

| Command | Action |
| --- | --- |
| `visor-update --check` | List pending Arch package updates without requesting administrator access. |
| `visor-update` | Check for updates and offer a full system upgrade. |
| `visor-update --install tree` | Install a repository package as part of a full system upgrade. Multiple names are accepted. |

Review the proposed changes in Konsole. The initial prompt defaults to **No**.
If you continue, sudo runs `pacman -Syu` and pacman shows the final transaction.
On a disk installation, use the administrator account you created in Setup.
Avoid interrupting package installation. After a kernel upgrade, restart
the installed system.

## Live sessions

- On USB Live and USB Lab, use **Visor Live → Set root password** before
  installing packages. Enter the temporary root password when sudo asks.
  On installable live media the temporary desktop user already has sudo access.
- Wait for the live package keyring to finish initializing. If it fails,
  inspect `systemctl status visor-live-pacman-keyring.service`. Keep signature
  checks enabled.
- Package changes last until reboot. Neither the boot media nor the source
  image used by Setup receives these changes. Use a newer ISO for lasting
  changes to the live environment.
- Live space is limited by both the writable overlay and available memory.
  The preview estimates the download from the current mirrors. It stops if
  the download alone would fill the overlay. Leave room for extracted files
  and package hooks too. If space is tight, decline the transaction.
- Offline boot skips mirror access. Restart with networking enabled to use
  the updater. For a failed online check, check your clock, connection,
  mirror list and free space in `/tmp`.

## Coverage and behavior

There is no updater timer or background installer. When you open the tool,
[checkupdates](https://man.archlinux.org/man/checkupdates.8.en) contacts
the mirrors configured in pacman and compares versions using a private
temporary sync database. The tool removes that database on exit. Only
continuing to [pacman](https://man.archlinux.org/man/pacman.8.en)
refreshes the system sync database. Repositories can change between the
preview and final review.

Visor checks for a [trusted package signature policy](https://man.archlinux.org/man/pacman.conf.5.en)
before the preview. Pacman verifies the package signatures during installation.
The mirror metadata can be unsigned. A version check alone does not verify
downloaded packages. The updater covers packages from enabled repositories.
Visor files copied from the ISO and the [bundled Cyphra browser](../browser/README.md)
need separate releases.

Run the offline regression tests from the project root with
`python3 -B -m unittest discover -s archlinux/updates`.
