# Privacy on Visor Linux

## What survives a restart?

| How you start Visor | Files, apps and logs | Administrator access |
| --- | --- | --- |
| USB Live or USB Lab | Changes inside the live system disappear at reboot. Files saved to another drive or online remain there. | Choose **Set root password** in Visor Live. The password lasts for this boot. |
| Try Home, Cybersecurity or Cybersecurity Lab from an ISO | Temporary changes stay out of the system that Setup copies to disk. | The live desktop has passwordless sudo so it can run Setup. |
| Installed system | Files, apps and system logs can persist. Setup creates an **unencrypted** filesystem. | Use your own password for sudo. Direct root login stays locked. |

Keep physical control of a live desktop. It signs in automatically and skips
automatic screen locking. A root password protects administrator commands.
It leaves the desktop, your files and signed-in accounts accessible.

## Desktop defaults

All editions use session-only clipboard history and index file names
without indexing file contents by default. Change these in the Plasma
clipboard menu and **Visor Settings → Privacy → File search**. Existing
account preferences can override the defaults. Older search indexes,
clipboard data and crash files are left untouched.

The [crash settings](airootfs/etc/systemd/coredump.conf.d/60-visor-privacy.conf)
disable saving and processing core dumps in systemd. Crash logs can still
contain metadata. The [kernel settings](airootfs/etc/sysctl.d/60-visor-protection.conf)
restrict kernel log and pointer access and tighten checks on opening files
and FIFOs in shared sticky directories. When available, [Yama](https://docs.kernel.org/admin-guide/LSM/Yama.html)
restricts debugger attachment to unrelated processes. Launch the program
under your debugger if attaching to an existing process fails.

**Inspect with Visor** reads one local regular file and calculates SHA-256.
It flags executable headers, misleading double extensions and invisible
control characters. It skips symbolic links and special files. It does
not upload the file or check malware signatures. For antivirus scans see
[ThreatIntercept Guard](../guard/README.md).

## Check a USB session

Open **Visor Live → Session and privacy details** or run `visor-live --status`.
On a fresh USB Live or USB Lab boot, look for an active firewall, zero
active swap devices and a masked disk automount service. The storage limit
shares RAM with your applications.

Choose **offline session** in the boot menu to start without the usual
network services. Expect NetworkManager to be inactive. This also prevents
Visor Updates from downloading packages. A privileged user can still
change network settings or write to disks.

The [USB defaults](usb-airootfs/etc/) turn off NetworkManager connectivity
checks and ask Plasma to forget clipboard contents. **Clear clipboard
history** clears Plasma's current clipboard and history. Applications may
keep their own copies. The [core dump settings](usb-airootfs/etc/systemd/coredump.conf.d/20-visor-usb.conf)
disable systemd crash dumps. A crash can still produce a
[log entry](https://man.archlinux.org/man/coredump.conf.5.en).

## What can others see?

The [firewall](airootfs/etc/nftables.conf) drops unsolicited inbound and
forwarded traffic by default, with exceptions for traffic such as DHCP and
ICMP. Applications can initiate outbound connections. Sites, network
operators and package mirrors can keep records. Signing in to an account
can identify you across boots.

Visor's [network defaults](airootfs/etc/NetworkManager/conf.d/20-visor-privacy.conf)
request randomized Wi-Fi scans, a stable address per Wi-Fi network name
and a preference for temporary IPv6 addresses. A network may recognize
repeat connections. Individual profiles can override these
[NetworkManager settings](https://networkmanager.pages.freedesktop.org/NetworkManager/NetworkManager/nm-settings-nmcli.html).

The desktop disables KDE user feedback. All editions use Cyphra. Read the
[engine and update notes](../browser/README.md) before browsing. The
[Firefox policies](airootfs/etc/firefox/policies/policies.json) only apply
if you install Firefox yourself.

## What changes during installation?

Live sessions use an [in-memory journal](https://man.archlinux.org/man/journald.conf.5.en).
[Setup](../installer/target/finalize.py) removes that override and the live
account, generates a fresh machine ID and creates your administrator account.
Keep backups and avoid storing sensitive data on the unencrypted preview.

See the [USB and installer test results](../../docs/2026.12.29/README.md)
for the checks performed on virtual hardware.
