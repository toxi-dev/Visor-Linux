# December 26, 2026 preview

The four images use Linux 7.3.11, Plasma 6.8.4 and Mesa 26.3.3 on x86_64.
Package counts include dependencies. The security editions bundle Cyphra
separately. [Release downloads](https://github.com/toxi-dev/Visor-Linux/releases/tag/v2026.12.26-preview) · [SHA-256 checksums](SHA256SUMS)

| Edition | Packages | Build | Test scope |
| --- | ---: | --- | --- |
| Home | [655](home.packages.txt) | 1736 | Live boot, disk installation and package downloads |
| USB Live | [641](usb.packages.txt) | 1749 | UEFI boot, BIOS copy-to-RAM and nonpersistence |
| Cybersecurity | [649](cybersecurity.packages.txt) | 1755 | Live boot and [Cyphra Personal](../screenshots/personal.png) |
| Cybersecurity Lab | [675](cybersecurity-lab.packages.txt) | 1753 | Live boot and [Cyphra Work](../screenshots/cyphra.png) |

## Verification

- All four images passed SHA-256, boot layout, package and filesystem checks.
  QEMU tests used KVM, VirtIO graphics and 4 GiB of RAM.
- Home installed to a blank 24 GiB VirtIO disk. Cybersecurity build 1734
  installed to a separate 24 GiB virtual NVMe disk. Both booted without the
  ISO and required the new account password for sudo. Home installed a
  signed Arch package during the live session and [again after installation](../screenshots/packages.png).
- Lab build 1745 ran ClamAV, YARA and ExifTool. The two security editions
  were rebuilt to associate Work windows with the Cyphra taskbar icon.
  Package lists stayed identical and the final installer files matched the
  tested source byte for byte. Lab did not receive a separate disk install test.
- USB Live discarded a test file across boots. The writable ext4 disk
  attached to the VM kept its original checksum and no swap was active.
  The [copy-to-RAM session](../screenshots/usb-ram.png) used a 512 MiB write layer.
- Seven installer regression tests passed. The profile checks passed offline
  and with the verified browser archive. The browser release checker rejected
  a bad signature, a truncated download and an incorrect digest.

## Limitations

Installation requires a blank disk and 64-bit UEFI. The filesystem is
unencrypted. Release Secure Boot and physical GPU, Wi-Fi and suspend testing
remain open. The kernel image build flagged possible missing firmware for
`aic94xx`, `qla1280`, `bfa`, `qla2xxx`, `qed`, `wd719x` and `xhci_pci_renesas`.

Review the [Cyphra engine and update limitations](../../archlinux/browser/README.md)
before browsing. Lab includes the ClamAV scanner. Fetch fresh definitions
with `sudo freshclam` before scanning.
