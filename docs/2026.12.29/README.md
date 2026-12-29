# December 29, 2026 preview

[Download the images](https://github.com/toxi-dev/Visor-Linux/releases/tag/v2026.12.29-preview) · [SHA-256 checksums](SHA256SUMS) · [Setup and USB instructions](../../README.md)

Each x86_64 image uses Linux 7.3.11, Plasma 6.8.4 and Mesa 26.3.3.
The package lists come from the finished ISOs and include dependencies.
Cyphra Public 0.9.1 is bundled separately on the three security editions.

| Edition | Build (UTC) | Arch packages | Use |
| --- | --- | ---: | --- |
| Home | 07:57 | [656](home.packages.txt) | Daily desktop with Firefox |
| USB Live | 07:52 | [653](usb.packages.txt) | Temporary Firefox desktop |
| USB Lab | 07:53 | [714](usb-lab.packages.txt) | Temporary desktop with Lab tools |
| Cybersecurity | 07:59 | [650](cybersecurity.packages.txt) | Local security audit and triage |
| Cybersecurity Lab | 07:55 | [711](cybersecurity-lab.packages.txt) | Analysis, recovery and diagnostics |

## Desktop on a small VM

Two UEFI guests with 2 GiB of RAM and two virtual CPUs reached Plasma on
the default live boot. With Konsole open, `free -h` reported 828 MiB used
on [Home](home-2g.png) and 822 MiB on [USB Lab](usb-lab-2g.png). Each had
about 1.1 GiB available. These are single readings before launching a
browser or analysis tools. Allow more RAM for those tasks, package
upgrades and copy-to-RAM sessions.

The pinned guide opened on both desktops. Keyboard navigation reached
[Apps & updates on Home](home-guide.png) and [Lab tools on USB Lab](lab-guide.png).

## USB sessions

On both USB images, the [Visor Live menu](visor-live.png) opened on login. A local virtual
console accepted a temporary root password and returned to Plasma.
**Install software** opened the update preview and installed a signed Arch
package. The [USB Live desktop](usb-admin.png) ran `tree --version` and
`sudo -n id` still required a password.

A fresh boot into **offline session** showed root locked, the package and
test file gone, no active swap, UDisks masked and the virtual Ethernet
interface down. Visor Updates stopped before checking mirrors.
[USB Live on BIOS](usb-offline.png) and [USB Lab on UEFI](usb-lab-offline.png)
used a separate writable ext4 test disk. Its SHA-256 stayed unchanged.
On USB Live, a [6 GiB VM in workspace mode](usb-workspace.png) allowed
2,955 MiB of temporary writes, half the RAM available to the guest kernel.

In **copy media to RAM** mode, [USB Live on UEFI](usb-ram.png) and
[USB Lab on BIOS](usb-lab-ram.png) both kept running after the virtual USB
drive was disconnected. The second test disk stayed unchanged. On USB Live,
**Clear clipboard history** removed a test string from both the current
clipboard and [Plasma's history](usb-clipboard.png). Other applications
can keep their own copies.

The [USB Lab guide](usb-lab-guide.png) opened from the taskbar. The Lab
launcher read [metadata from the Visor SVG](lab-metadata.png) with ExifTool.
The two Lab images include the same [analysis tools](../../archlinux/lab/README.md).
ClamAV needs current virus definitions before scanning.

## Installation and updates

These tests use QEMU with KVM and VirtIO graphics. Installation uses
a separate blank 24 GiB virtual disk and 4 GiB of RAM for each edition.
The [welcome screen](welcome.png) offers a live session, terminal and Setup.

- Home installed on VirtIO storage and [booted from disk](home-desktop.png).
  Visor Updates [found two updates](home-before.png). With approval and
  the new administrator's password, pacman upgraded rsync and
  xorg-server-common and installed tree. A [second check](home-updates.png)
  found no further updates at test time.
- Cybersecurity [booted from NVMe](cybersecurity-install.png) with
  nftables active. The [update check](cybersecurity-check.png) ran
  without elevation. [Cyphra Personal](cyphra-personal.png) opened from
  its panel icon.
- Cybersecurity Lab [booted from VirtIO storage](lab-install.png) with
  nftables active and no failed units. The administrator password unlocked
  sudo and the root account stayed locked. The [Lab panel launcher](lab-tools.png)
  opened btop, and `cyphra --work` opened the [Work profile](cyphra-work.png).

## What happens when Setup or an update stops?

In a separate Home VM, the only writable disk was a 17 GiB virtual drive
with an existing ext4 filesystem. The [installer's drive list](eligibility.png)
was empty. [Setup declined the disk](excluded.png) and the disk's SHA-256
remained unchanged after shutdown.

Visor Updates stopped when [a requested package was missing](unknown.png).
For a valid package, pressing Enter at the initial prompt [cancelled the
transaction](declined.png). The requested package stayed absent and the
installed rsync version stayed the same.

## Build checks and limitations

All five images passed the SHA-256, boot layout, file permission, package
and edition checks. The source checks include the five profiles, 7 installer
tests, 13 live session tests, 10 updater tests and 3 Lab launcher tests.
The Cyphra archive matched the signed release manifest and pinned hash.

These are VM results. Physical graphics hardware, wireless adapters,
suspend and firmware compatibility still need testing. Initramfs creation
warned about possible missing firmware for `aic94xx`, `qla1280`, `bfa`,
`qla2xxx`, `qed`, `wd719x` and `xhci_pci_renesas`.

Installation requires UEFI and creates an unencrypted system. The preview
does not include Secure Boot signing or detached ISO signatures.
[Cyphra uses an older engine](../../archlinux/browser/README.md). Use a
current browser for sensitive activity. Temporary sessions cannot guarantee
anonymity or prevent writes to external media that a user chooses to modify.

[Previous preview results](../2026.12.26/README.md)
