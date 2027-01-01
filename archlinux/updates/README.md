# Visor Updates

Open **Visor Updates** in the Plasma application menu, or run these commands
from a regular user account. Choose the command for the task you want.

| Command | Action |
| --- | --- |
| `visor-cyphra-update --check` | Check GitHub for a signed Cyphra update for this edition. |
| `visor-cyphra-update` | On disk, review and install a browser update separately from Arch packages. |
| `visor-update --release` | Show the installed Visor tools release and pacman build offline, or identify an unpackaged preview. |
| `visor-update --check` | Check Arch packages and enrolled Visor tools against refreshed repositories without elevation. |
| `visor-update` | Check for updates and offer a full system upgrade. |
| `visor-update --install tree` | Install a repository package as part of a full system upgrade. Multiple names are accepted. |

Review the proposed changes in Konsole. The initial prompt defaults to **No**.
If you continue, sudo runs `pacman -Syu` and pacman shows the final transaction.
On a disk installation, use the administrator account you created in Setup.
Avoid interrupting package installation. After a kernel upgrade, review
the boot image checks below before restarting the installed system.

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

## Kernel and firmware updates

A live USB boots the kernel and initramfs from the ISO. Archiso leaves
`/boot` empty in its compressed root. The live keyring service now links
`/boot/vmlinuz-linux` to the original kernel and uses
[pacman hook overrides](https://man.archlinux.org/man/alpm-hooks.5.en)
in the temporary overlay. They skip regenerating boot files that would be
discarded at shutdown. When a kernel upgrade removes the running kernel's
module tree, a post-transaction hook makes the original modules available
from the read-only live image. These steps apply to both Visor Updates and
direct pacman transactions. Start a new ISO to run a newer live kernel.

On an older live image that reports `invalid -k` for `/boot/vmlinuz-linux`,
the simplest fix is to boot the updated image. Save your work first.
To keep the current session, use a trusted checkout of this repository
in the live desktop. Run these commands **only in that live session**.

```bash
sudo install -Dm644 archlinux/updates/live-kernel.py /usr/local/lib/visor/live-kernel.py
sudo python3 -I /usr/local/lib/visor/live-kernel.py prepare
sudo python3 -I /usr/local/lib/visor/live-kernel.py restore
visor-update
```

The helper checks the original Visor kernel on the read-only live mount.
It refuses to replace an existing kernel file or boot mount. Stop if it
reports an error. The installer copies the original clean system, so live
session changes never transfer to a disk install.

On a **disk installation**, normal kernel and initramfs updates are
essential. Setup activates a pre-transaction check that compares the
filesystem serving `/boot` with `/etc/fstab`. A whole-disk setup has
a separate EFI mount at `/boot`. A partition installation keeps `/boot`
on the Linux root. If the check stops an update, compare
`findmnt -T /boot -o TARGET,UUID,FSTYPE,OPTIONS` with `/etc/fstab`
and resolve any missing or mismatched mount. With the correct filesystem
mounted and writable, `sudo pacman -Syu linux` reinstalls the kernel and
triggers normal boot image generation. Check the output for errors before
restarting. Never apply the live hook overrides to an installed system.

If you use an [owner-signed Visor boot image](../secureboot/README.md),
Setup also activates a post-transaction reminder. After a kernel, EFI stub
or initramfs update, pacman checks the last signed image for changes. The
check runs for both direct pacman transactions and Visor Updates. Signing
always requires an explicit command. If you see a warning, run
`sudo visor-secure-boot status`, resolve any reported errors and rebuild
the signed image with your original signing credentials before restarting.
Repeat the check after manual boot file changes outside pacman.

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
For the [bundled Cyphra browser](../browser/README.md) use the separate
browser command. Visor desktop and Setup changes ship in new images.

Run the offline regression tests from the project root with
`python3 -B -m unittest discover -s archlinux/updates`.

## Offline update readiness

Open **Visor Update Readiness** in KDE or run `visor-readiness` on installed
Visor. Use `sudo visor-readiness` for protected journals and EFI files.
The checker never mounts a partition, opens signing keys, contacts mirrors,
clears a lock or applies a repair. An idle shared ESP stays unchecked.
Live sessions report that the installed system must be checked separately.

The storage warnings use 2 GiB for root and the package cache and 256 MiB
for a mounted ESP. These are review thresholds, not a transaction size
estimate. Core package checks use local pacman file lists. A matching image
means its bytes and boot inputs match the recorded installation. Firmware
trust, signature validity and bootability require separate verification.

If the secure updater stopped during packages, review the error before
using `visor-update --resume`. Only a completed package phase permits
`visor-update --repair`. Wait for active transactions and resolve boot
mount errors first. Never remove a lock based on this report alone.

Use `visor-readiness --json` for schema 1. Each entry under `checks` has
a status and message. A readable transaction includes its stage or null.
Exit 1 indicates at least one review, wait or unknown result. Exit 0 means
only ok or informational findings. Invalid arguments return 2.

### Edition release checks

`visor-update --release` reports the tools and installed desktop separately.
Unpackaged desktop assets are labeled explicitly. An enrolled desktop must
match VARIANT_ID and its own package version marker. The normal check looks
up exactly that package in the signed Visor repository, even when all
editions are available. A missing, ambiguous, older or excluded release
stops the check. After installation both package versions are read again
before reporting success. Signing-only repair stays independent of release
availability and still requires a completed package transaction.
