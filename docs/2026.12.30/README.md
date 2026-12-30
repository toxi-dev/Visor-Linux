# Visor Linux · December 30, 2026

[Download all editions](https://github.com/toxi-dev/Visor-Linux/releases/tag/v2026.12.30-preview) · [SHA-256 checksums](SHA256SUMS) · [Installation](../../README.md#install-visor-linux) · [Live and installed updates](../../archlinux/updates/README.md)

[Troubleshoot missing drives, passwords and updates](troubleshooting.md)

## Image contents

All five images include Linux 7.3.11, Plasma 6.8.4 and Mesa 26.3.3.
The lists below come from the finished images and include dependencies.
The ISO bundles Cyphra outside the Arch package database. ThreatIntercept Guard remains an optional download.

| Edition | ISO filename | Size | Arch packages | Browser | Build log |
| --- | --- | ---: | ---: | --- | --- |
| Home | `visor-home-2026.12.30.1933-x86_64.iso` | 1.74 GiB | [654](home.packages.txt) | Cyphra Home | [View](https://github.com/toxi-dev/Visor-Linux/actions/runs/52824346255) |
| USB Live | `visor-usb-2026.12.30.1933-x86_64.iso` | 1.73 GiB | [650](usb.packages.txt) | Cyphra Home | [View](https://github.com/toxi-dev/Visor-Linux/actions/runs/52824351343) |
| USB Lab | `visor-usb-lab-2026.12.30.1933-x86_64.iso` | 1.90 GiB | [714](usb-lab.packages.txt) | Cyphra Public | [View](https://github.com/toxi-dev/Visor-Linux/actions/runs/52824367981) |
| Cybersecurity | `visor-cybersecurity-2026.12.30.1933-x86_64.iso` | 1.74 GiB | [651](cybersecurity.packages.txt) | Cyphra Public | [View](https://github.com/toxi-dev/Visor-Linux/actions/runs/52824357138) |
| Cybersecurity Lab | `visor-cybersecurity-lab-2026.12.30.1933-x86_64.iso` | 1.90 GiB | [712](cybersecurity-lab.packages.txt) | Cyphra Public | [View](https://github.com/toxi-dev/Visor-Linux/actions/runs/52824362668) |

## Regression test

In the [previous Home image](https://github.com/toxi-dev/Visor-Linux/releases/tag/v2026.12.29.2-preview),
a live desktop had an empty `/boot`. Running `sudo mkinitcpio -p linux`
[reproduced the unreadable kernel error](previous-error.png). Linking the
kernel from the original read-only image let the same command finish.

The new live service exposes that kernel and skips unnecessary boot image
regeneration during package transactions. Setup takes its files from the
original image, so temporary passwords, packages and live pacman overrides
do not carry over. Installed systems use a separate pre-transaction guard.

## Installation tests

We used disposable QEMU/KVM guests with 4 GiB of RAM, four virtual CPUs,
VirtIO graphics and OVMF firmware. The live ISO appeared as a USB device.
No physical disk was attached to these guests.

### Home on a shared GPT disk

The virtual NVMe contained six partitions. Partition 3 was a blank
50 GiB Linux target. Partition 5 was a FAT32 EFI system partition with an
existing test loader. Four other partitions held test data or an ext4
filesystem.

- From [Welcome](welcome.png), we set the [temporary user password](live-user.png).
  The same manual [mkinitcpio check succeeded](home-live-kernel.png).
  It fell back to `cp` for the optional copy-to-RAM step and warned about
  possible missing firmware for several controllers, including `qla2xxx`
  and `xhci_pci_renesas`. This was a manual build of the generic live
  image. Package updates on the live desktop skip this step.
- In the same live session we [reinstalled Linux and installed tree](kernel-tx.png)
  with `sudo pacman -Syu linux tree`. The repositories had the same kernel
  version as the image, so this checked a reinstall. A transition to a
  newer kernel in the live overlay still needs testing.
- Setup [listed only partition 3](target.png) and displayed the
  [partition-specific confirmation](partition.png). We chose a separate
  password for the installed account.
- [Setup finished](setup.png). With the guest stopped, we compared SHA-256
  hashes of the first and last MiB of the disk, including both GPT headers,
  and the full contents of partitions 1, 2, 4 and 6. Every hash matched.
  A byte comparison of the existing EFI file matched too. The EFI partition
  contained a new `EFI/Visor-<UUID>` directory next to the original files.
- With the USB removed, the virtual firmware started the new Visor entry.
  We signed into the [installed desktop](home-desktop.png) and checked
  [the root device, boot files and service status](installed.png).
  The root filesystem was on the selected NVMe partition. There were no
  failed units and the live hook overrides were absent.
- The installed account password authorized sudo. Reinstalling AMD firmware
  and installing tree ran the [boot check and normal initramfs build](installed-update.png).
  The boot image built successfully. We shut down the guest and repeated
  the partition and EFI comparisons with the same results.

### Home on a blank disk

In a second guest, a blank 24 GiB VirtIO disk appeared as **Whole disk**.
Setup required the distinct [entire-disk erase confirmation](erasedisk.png).
After installation we removed the USB and booted from the disk. In this
layout the EFI partition mounts at `/boot`.
In the disposable guest we intentionally unmounted it before reinstalling
`linux-firmware-amd` and adding `tree`. The [pre-transaction check](boot-check.png)
stopped pacman before any packages changed.
After restoring the mount, the [same transaction succeeded](boot-retry.png)
and mkinitcpio rebuilt the boot image.
The system then rebooted to the graphical login screen.

### USB Live

In [Visor Live](usb-live.png), we set the live desktop password, changed
it with the current password and successfully unlocked a locked Plasma
session. We then set a separate root password on the local console.
**Install software** opened the Visor Updates preview, accepted the
temporary root password at the sudo prompt and
[installed tree](usb-install.png). No disk was attached to this guest.

The two Lab images and Cybersecurity received build, checksum and contents
checks. We did not repeat the interactive tests on those three images for
this release.

## What the image checks cover

The [build workflow](../../.github/workflows/stage-iso.yml) ran all 80 unit
tests and the five profile checks on the [same source](https://github.com/toxi-dev/Visor-Linux/commit/b7c05bf).
The package and boot checks ran on every edition. We then downloaded each
ISO from the GitHub draft, compared its SHA-256 with its sidecar and the
digest reported by GitHub, and inspected the contents again.

- Checked BIOS and UEFI entries, edition identity, package manifests,
  wallpaper, file ownership, permissions and browser defaults.
- Compared the live password helper, updater and kernel hooks with the
  source. For each installable edition we also compared the installer,
  graphical launcher and finalization script.
- Checked image paths and searched the decompressed files for the former
  distribution name. No matches were found.

## Limits

These tests use virtual devices. The shared disk contained synthetic data.
It did not boot Windows or test BitLocker recovery. Back up files and
[recovery keys](https://learn.microsoft.com/en-us/windows/security/operating-system-security/data-protection/bitlocker/faq)
before changing boot settings. Physical GPUs, storage controllers and
vendor firmware still need hardware testing.

The partition installer deliberately skips existing filesystems, mounted
targets, devices reporting as virtual under sysfs, targets with GPT
attribute flags, and disks without a single eligible EFI system partition.
It does not resize partitions or offer disk encryption. Release Secure Boot
and detached image signatures remain pending.

The bundled Cyphra browser has a [separate update path](../../archlinux/browser/README.md).
Use a current browser for sensitive activity. Temporary live storage does
not prevent writes to attached disks or logs on other systems.
