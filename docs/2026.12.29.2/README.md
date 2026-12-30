# Visor Linux Preview 2 · December 29–30, 2026

[Download all editions](https://github.com/toxi-dev/Visor-Linux/releases/tag/v2026.12.29.2-preview) · [SHA-256 checksums](SHA256SUMS) · [Setup instructions](../../README.md) · [Switch an earlier Home installation to Cyphra](existing-home.md)

Each image uses Linux 7.3.11, Plasma 6.8.4 and Mesa 26.3.3. The lists below
come from the finished images. They include dependencies. Visor bundles
Cyphra 0.9.1 separately and includes a launcher for the optional Guard
download. No edition includes the Firefox package.

| Edition | Build (UTC) | Arch packages | Default browser |
| --- | --- | ---: | --- |
| Home | Dec 29, 19:58 | [653](home.packages.txt) | Cyphra Home |
| USB Live | Dec 29, 20:05 | [650](usb.packages.txt) | Cyphra Home |
| USB Lab | Dec 30, 09:07 | [714](usb-lab.packages.txt) | Cyphra Public |
| Cybersecurity | Dec 29, 20:05 | [650](cybersecurity.packages.txt) | Cyphra Public |
| Cybersecurity Lab | Dec 29, 20:05 | [711](cybersecurity-lab.packages.txt) | Cyphra Public |

## Desktop and installation

We used disposable QEMU/KVM guests with 4 GiB of RAM, four virtual CPUs
and VirtIO graphics. Each installation used a new 24 GiB virtual disk and
UEFI firmware. We removed the live image before booting from disk.

- **Home** reached the [welcome screen](welcome.png) and installed to VirtIO
  storage. On the [installed desktop](home-desktop.png), the panel opened
  [Cyphra Home](cyphra-home.png) and an HTTPS link opened there too.
  [The default browser and HTTPS handler](installed.png) both matched
  `org.cyphra.home.desktop`. The firewall was active and there were no
  failed units. Pacman reported missing sync databases before its first refresh.
- **Cybersecurity** showed [no eligible disks](no-disk.png) when the only
  drive was the boot image.
  With a new virtual NVMe drive, Setup completed and
  [Cybersecurity booted from disk](cybersecurity-install.png) with the
  firewall active, Cyphra Public selected and no failed units. The new
  administrator password authorized [installation of tree](cybersecurity-update.png)
  through Visor Updates.
- **Cybersecurity Lab** [booted from VirtIO storage](lab-install.png)
  with the firewall active and no failed units. The [Lab Tools launcher](lab-tools.png)
  opened btop, and `cyphra --work` opened the [Work profile](lab-work.png).

## Optional antivirus and help

We searched for `guard` with **Ctrl+F** in [Visor Guide](guide.png).
On installed Home, the [download prompt](guard-choice.png) showed the
publisher, size and version. After approval, the launcher verified the
archive and opened [ThreatIntercept Guard 0.3.16](guard.png) as a regular
user. Monitoring was off and the optional engine had not been installed.
This checks the installation and startup process. It does not measure
malware detection.

## Temporary USB sessions

Both [USB Live](usb.png) and [USB Lab](usb-lab.png) booted via UEFI from
a virtual USB device. From the Visor Live panel we set a temporary root
password on the local console, returned to Plasma and installed the Arch
package `tree` through **Install software**. We checked the running version
and confirmed that `sudo -n id` still required a password.
[USB Live package installation](usb-installed.png) · [USB Lab status](usb-admin.png)

The USB Live panel opened Cyphra Home. USB Lab opened
[Cyphra Public](cyphra-public.png). After a fresh USB Lab boot in BIOS
offline mode, [the package was gone](usb-offline.png), root was locked,
NetworkManager was inactive, swap was unused and automatic disk mounting
remained masked. Visor Updates skipped the mirror check.
The [Guard launcher declined the download](guard-offline.png).

## Build checks and limits

The build used [the same source revision](https://github.com/toxi-dev/Visor-Linux/commit/d62da50)
for all five editions. Home came from a local Archiso build. The other
images came from [USB Live](https://github.com/toxi-dev/Visor-Linux/actions/runs/52603006833),
[Cybersecurity](https://github.com/toxi-dev/Visor-Linux/actions/runs/52603013882),
[Cybersecurity Lab](https://github.com/toxi-dev/Visor-Linux/actions/runs/52603019739)
and [USB Lab](https://github.com/toxi-dev/Visor-Linux/actions/runs/52717953585)
builds on GitHub Actions. USB Lab was rebuilt on December 30 after an
interrupted upload. It includes revision 20261224-2 of the Linux firmware
and AMD microcode packages. The other four images use 20261224-1.

We checked all five profiles and ran 46 unit tests. The finished images
passed checks for BIOS and UEFI boot entries, edition identity, package
contents, file permissions, browser defaults and branding. We compared
the SHA-256 digests with GitHub's uploaded assets. The preview has no
detached release signature.

The [bundled browsers](../../archlinux/browser/README.md) use Gecko 158.0.1.
[Mozilla has published subsequent security fixes](https://www.mozilla.org/en-US/security/known-vulnerabilities/firefox/).
Use a current browser for sensitive activity. Visor Updates covers Arch
packages. The browser and optional Guard application have separate release
channels. For Chinese, Japanese or Korean text, add `noto-fonts-cjk`
through Visor Updates if characters display as boxes.

Installation requires UEFI and creates an unencrypted system. Release
Secure Boot signing and physical GPU, wireless and suspend tests remain
open. Home's initramfs build warned about possible missing firmware for
`aic94xx`, `bfa`, `qed`, `qla1280`, `qla2xxx`, `wd719x` and
`xhci_pci_renesas`. Temporary sessions cannot prevent writes to other
drives or records kept by online services.

[Earlier December 29 preview](../2026.12.29/README.md)
