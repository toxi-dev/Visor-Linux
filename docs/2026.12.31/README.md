# Visor Linux · December 31, 2026

[Download the preview](https://github.com/toxi-dev/Visor-Linux/releases/tag/v2026.12.31-preview) · [SHA-256 checksums](SHA256SUMS) · [Installation](../../README.md#install-visor-linux) · [Cyphra updates](../../archlinux/browser/README.md)

## Image contents

These package lists come from the finished images. Cyphra 0.9.3 lives in
`/opt/Cyphra` outside the Arch package database. ThreatIntercept Guard
remains optional.

| Edition | ISO filename | Size | Arch packages | Cyphra | Build log |
| --- | --- | ---: | ---: | --- | --- |
| Home | `visor-home-2026.12.31.1008-x86_64.iso` | 1.75 GiB | [656](home.packages.txt) | Home | [View](https://github.com/toxi-dev/Visor-Linux/actions/runs/52945291892) |
| USB Live | `visor-usb-2026.12.31.1007-x86_64.iso` | 1.73 GiB | [652](usb.packages.txt) | Home | [View](https://github.com/toxi-dev/Visor-Linux/actions/runs/52945158866) |
| USB Lab | `visor-usb-lab-2026.12.31.1007-x86_64.iso` | 1.90 GiB | [716](usb-lab.packages.txt) | Public | [View](https://github.com/toxi-dev/Visor-Linux/actions/runs/52945171033) |
| Cybersecurity | `visor-cybersecurity-2026.12.31.1008-x86_64.iso` | 1.74 GiB | [653](cybersecurity.packages.txt) | Public | [View](https://github.com/toxi-dev/Visor-Linux/actions/runs/52945295789) |
| Cybersecurity Lab | `visor-cybersecurity-lab-2026.12.31.1008-x86_64.iso` | 1.90 GiB | [714](cybersecurity-lab.packages.txt) | Public | [View](https://github.com/toxi-dev/Visor-Linux/actions/runs/52945299331) |

## Desktop

![Visor Settings on the installed Home desktop](settings.png)

Choose a wallpaper or color scheme on the Desktop page. For full KDE System
Settings press **Meta+I**. The [Privacy page](privacy.png) links to local
file inspection, optional antivirus and file indexing controls. On live media
it offers a temporary screen unlock password. [Help](help.png) separates
Arch package upgrades from signed Cyphra updates. Open **System information**
to view [Fastfetch with the Visor logo](fastfetch.png).

## What we verified

- The final source passed 111 automated tests. The checks cover the installer,
  live and installed upgrades, password controls, Lab tools, Guard, Settings,
  download inspection and Cyphra release verification.
- Each build checked its ISO checksum, BIOS and UEFI boot catalog entries,
  packages, default browser, executable permissions and files in the compressed
  root filesystem. Each workflow compared its ISO and sidecar hashes with
  GitHub's upload digests. We checked the boot catalog and extracted each
  package list from the draft assets using range requests.
- The two live-only editions were built from
  [87826fb](https://github.com/toxi-dev/Visor-Linux/commit/87826fb).
  The three installable editions used
  [e1e3e40](https://github.com/toxi-dev/Visor-Linux/commit/e1e3e40).
  The difference is limited to parsing EFI paths during disk installation
  and its tests. The live-only editions omit the disk installer.

### Home install and boot

We tested a local Home build from the same installer revision on QEMU/KVM
with OVMF, 4 GiB of RAM, four CPUs and VirtIO graphics. A disposable NVMe
disk had a blank 50 GiB third partition, an existing FAT32 EFI partition in
slot five and four unrelated partitions. We added an existing boot entry
and file to exercise preservation checks.

Setup offered the blank partition, created a dedicated Visor EFI directory
and appended a verified boot entry. Both GPT headers, the existing loader and
the contents of partitions 1, 2, 4 and 6 matched their original hashes. The
existing firmware entry retained its file path. After disconnecting the ISO
we booted the installed system and signed in with the account created during
Setup. Plasma applied Estuary and Visor Dusk. The guest reported zero failed
system units.

### Browser upgrade

On the disposable installed guest, the new Settings action verified the
current release. We then put a verified Cyphra Home 0.9.2 archive in the
test installation and used `visor-cyphra-update` to upgrade it to 0.9.3.
The updated files matched the clean 0.9.3 installation and the browser opened.
We also tested the offline replacement step with both Home and Public
archives in temporary directories. It rejected replays and downgrades.

### Cybersecurity live session

A local Cybersecurity build started in UEFI mode on a second disposable VM.
We set a temporary live password in Visor Settings, confirmed the screen
locking action appeared, locked Plasma with Meta+L and unlocked it with the
new password. Cyphra Public opened from the panel. This test ran offline.

## Limits

Only Home was installed to a virtual disk in this round of VM testing. Hardware,
firmware and proprietary GPU drivers can behave differently. The preview
does not configure disk encryption or support Secure Boot. ISO checksums
are unsigned. The signed browser updater only covers Cyphra. Existing
desktop installations keep their own preferences and do not receive new
Visor tools through Arch package updates.

[Previous installer and live update tests](../2026.12.30/README.md) ·
[Help with older installations](../2026.12.30/troubleshooting.md) ·
[Privacy defaults and limitations](../../archlinux/privacy/README.md)
