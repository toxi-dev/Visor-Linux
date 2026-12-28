# December 26, 2026 preview

The four images use Linux 7.3.11, Plasma 6.8.4 and Mesa 26.3.3 on x86_64.
Package counts include dependencies. The security editions bundle Cyphra
separately. [Release downloads](https://github.com/toxi-dev/Visor-Linux/releases/tag/v2026.12.26-preview) · [SHA-256 checksums](SHA256SUMS)

| Edition | Packages | Build | Test scope |
| --- | ---: | --- | --- |
| Home | [655](home.packages.txt) | 1736 | Live boot, disk installation and package downloads |
| USB Live | [641](usb.packages.txt) | 1749 | UEFI boot, BIOS copy-to-RAM and nonpersistence |
| Cybersecurity | [649](cybersecurity.packages.txt) | 1755 | Live boot, [NVMe installation](../screenshots/cybersecurity-installed.png) and [Cyphra Personal](../screenshots/personal.png) |
| Cybersecurity Lab | [675](cybersecurity-lab.packages.txt) | 1753 | Live boot, [VirtIO installation](../screenshots/lab-installed.png) and [Cyphra Work](../screenshots/cyphra.png) |

## Verification

- All four images passed SHA-256, boot layout, package and filesystem checks.
  QEMU tests used KVM, VirtIO graphics and 4 GiB of RAM.
- All three installable editions completed graphical UEFI setup on separate
  blank 24 GiB virtual disks. Each booted with the ISO removed and required
  the new administrator's password for `sudo`. Home used VirtIO storage and
  installed a signed Arch package during the live session and
  [again after installation](../screenshots/packages.png).
- On December 28, Cybersecurity 1755 and Lab 1753 completed installation with
  no network adapter. Cybersecurity used NVMe storage and Lab used VirtIO.
  Both had an active nftables firewall, a locked root account and no failed
  systemd units after login. Cyphra opened in Personal mode on Cybersecurity
  and Work mode on Lab. On the installed Lab desktop, ClamAV 1.5.5, YARA
  4.5.8 and ExifTool 13.68 reported their versions.
- USB Live discarded a test file across boots. The writable ext4 disk
  attached to the VM kept its original checksum and no swap was active.
  The [copy-to-RAM session](../screenshots/usb-ram.png) used a 512 MiB write layer.
- All seven installer regression tests and the four offline profile checks
  also passed from the [tagged source archive](https://github.com/toxi-dev/Visor-Linux/archive/refs/tags/v2026.12.26-preview.tar.gz).
  The profiles passed with the verified browser archive. The browser release
  checker rejected a bad signature, a truncated download and an incorrect digest.

## Limitations

Installation requires a blank disk and 64-bit UEFI. The filesystem is
unencrypted. Release Secure Boot and physical GPU, Wi-Fi and suspend testing
remain open. The kernel image build flagged possible missing firmware for
`aic94xx`, `qla1280`, `bfa`, `qla2xxx`, `qed`, `wd719x` and `xhci_pci_renesas`.

Review the [Cyphra engine and update limitations](../../archlinux/browser/README.md)
before browsing. Lab includes the ClamAV scanner. Fetch fresh definitions
with `sudo freshclam` before scanning.
