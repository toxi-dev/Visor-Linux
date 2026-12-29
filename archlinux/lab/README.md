# Visor Lab Tools

Cybersecurity Lab and USB Lab share the same [tool list](../editions/cybersecurity-lab.packages)
and [base audit tools](../editions/cybersecurity.packages). Both include the
**Visor Lab Tools** panel launcher. The launcher runs locally as your desktop
user, opens one task at a time and never requests administrator access.

| Task | Launcher actions |
| --- | --- |
| Check a file | Compute a SHA-256 digest or inspect metadata with ExifTool |
| Review documents and media | Check PDF structure with qpdf or view MediaInfo details |
| Examine existing captures | Get a capinfos summary or open the file in Wireshark |
| Inspect an evidence image | Display EWF metadata with ewfinfo |
| Watch resource usage | Start btop, nvtop or bmon |
| Inventory this machine | List PCI or USB hardware, or examine home folder usage with ncdu |

Right-click the panel icon for shortcuts to checksums and system activity.
Work on copies of files you trust. Opening a file can trigger a parser bug.
A matching checksum shows that the bytes match the reference. It does not
establish who published the file. Reports and captures can contain private
information. Review them before sharing.

Other installed tools include GNU ddrescue, Foremost, TestDisk, PhotoRec,
Sleuth Kit, Volatility 3, YARA, ClamAV, Lynis, smartmontools, nvme-cli,
arch-audit and lnav. Some need separate data. For example, ClamAV needs
current signatures and arch-audit normally contacts the Arch security
tracker. There are no scheduled scans. The package list is independent
of both the graphical launcher and the base Cybersecurity edition.

USB Lab has no installer. Live writes use RAM. If you choose a file on an
external disk, actions that alter it can persist after the live session.
