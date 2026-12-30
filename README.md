<div align="center">
  <img src="archlinux/desktop/assets/visor.svg" width="72" alt="">
  <h1>Visor Linux</h1>
  <p>An Arch-based desktop with KDE Plasma, built in five editions.</p>
  <p><a href="https://github.com/toxi-dev/Visor-Linux/releases/tag/v2026.12.29.2-preview">Download Preview 2</a> · <a href="#try-it-in-a-vm">Try in a VM</a> · <a href="#build-from-source">Build from source</a> · <a href="docs/2026.12.29.2/README.md">Test results</a></p>
</div>

![Visor Linux Home live session with Setup, the desktop and utilities](docs/2026.12.29.2/welcome.png)

## Choose an edition

Choose **Home** for daily use or **USB Live** for a temporary desktop.
For local file analysis, choose **Cybersecurity Lab** on disk or **USB Lab**
on removable media. The smaller **Cybersecurity** edition includes just the
base audit tools. All editions share Plasma on Wayland, PipeWire audio,
NetworkManager, an nftables firewall and open Mesa graphics drivers.

| Preview 2 · x86_64 | Size | What you get |
| --- | ---: | --- |
| [Home ISO](https://github.com/toxi-dev/Visor-Linux/releases/download/v2026.12.29.2-preview/visor-home-2026.12.29.1958-x86_64.iso) | 1.73 GiB | Cyphra Home, Dolphin, Kate, Ark, an image viewer and Konsole. |
| [USB Live ISO](https://github.com/toxi-dev/Visor-Linux/releases/download/v2026.12.29.2-preview/visor-usb-2026.12.29.2005-x86_64.iso) | 1.73 GiB | Portable Cyphra Home desktop with Kate, Ark, an image viewer, rsync and btop. |
| [USB Lab ISO](https://github.com/toxi-dev/Visor-Linux/releases/download/v2026.12.29.2-preview/visor-usb-lab-2026.12.30.0907-x86_64.iso) | 1.90 GiB | Cyphra Public, temporary storage and the full set of Lab tools. |
| [Cybersecurity ISO](https://github.com/toxi-dev/Visor-Linux/releases/download/v2026.12.29.2-preview/visor-cybersecurity-2026.12.29.2005-x86_64.iso) | 1.72 GiB | Cyphra Public, Lynis, Sleuth Kit and YARA for local audits and file triage. |
| [Cybersecurity Lab ISO](https://github.com/toxi-dev/Visor-Linux/releases/download/v2026.12.29.2-preview/visor-cybersecurity-lab-2026.12.29.2005-x86_64.iso) | 1.88 GiB | Cybersecurity plus the Lab launcher, Wireshark, Volatility 3, TestDisk, ClamAV, GNU ddrescue and system monitors. |

> [!WARNING]
> These are development images. The installer uses an unencrypted disk and
> release Secure Boot is pending. Test in a VM before using physical hardware.
> Cyphra 0.9.1 bundles [Gecko 158.0.1](https://github.com/toxi-dev/Cyphra/blob/v0.9.1/engine-lock.json),
> which predates [later security fixes](https://www.mozilla.org/en-US/security/known-vulnerabilities/firefox/).
> Use an up-to-date browser for sensitive activity. Pacman does not update
> the [bundled Cyphra installation](archlinux/browser/README.md).

### What changed in Preview 2

- **Cyphra is the default on every image.** The panel and web links open
  [Cyphra Home](docs/2026.12.29.2/cyphra-home.png) or
  [Cyphra Public](docs/2026.12.29.2/cyphra-public.png).
  Firefox is no longer bundled. [Already installed Home?](docs/2026.12.29.2/existing-home.md)
- **Visor Guide searches offline.** Press **Ctrl+F**, type a few words
  and select a result. Right-click its panel icon to open updates, settings
  or the optional antivirus.
- **Welcome and Visor Live** put the most common actions on one screen.
  On USB, check your remaining space, boot mode and root status at a glance.

### Verify your download

Save [SHA256SUMS](https://github.com/toxi-dev/Visor-Linux/releases/download/v2026.12.29.2-preview/SHA256SUMS)
beside the ISO. On Linux, run the following command in that directory and
check that the exact file you downloaded reports `OK`.

```bash
sha256sum --check --ignore-missing SHA256SUMS
```

On Windows, open PowerShell in your download folder and substitute your ISO filename.

```powershell
Get-FileHash -Algorithm SHA256 .\visor-home-2026.12.29.1958-x86_64.iso
```

On macOS, use `shasum -a 256 visor-home-2026.12.29.1958-x86_64.iso`. Compare the full hash with
the value for the same filename in SHA256SUMS. If it differs, discard the
download and get a new copy.

The [checksums in this repository](docs/2026.12.29.2/SHA256SUMS) provide a second
place to compare the values. Checksums detect damaged downloads. This preview
does not include a detached release signature.

## Start a USB session

USB Live and USB Lab have no disk installer. Write the new image to a spare
USB drive or try it in a VM. **Writing an image erases the selected drive.**

1. Open **Visor Live** from the panel. Choose **Set root password** and
   confirm the switch to a local text console. Enter a unique password
   twice. No characters appear as you type.
2. Connect to the network. Select **Install software**, enter the names of
   Arch packages and review the download size. Enter your temporary root
   password when sudo asks. Use `sudo -i` for a root shell.
3. Choose **Session and privacy details** to inspect the firewall,
   writable space, package keys, swap and automatic mounting.

The default mode limits temporary writes to 2 GiB. Choose **workspace** to
allow up to half of RAM. This gives you more room on machines with over
4 GiB of usable RAM. **Copy media to RAM** also stores the compressed
system image in memory. **Offline session** disables network management,
Wi-Fi supplicant and Bluetooth services for that boot.

The system starts with root locked, swap disabled and UDisks masked.
Rebooting discards local changes, packages and the temporary password.
Administrators can still write to physical disks. Other drives, firmware
and network services can retain records. Keep physical control of a live
session. See [Visor Live](archlinux/live/README.md) for console and memory
limits and the [privacy guide](archlinux/privacy/README.md) for what survives
a restart.

![Visor Live on USB Lab](docs/2026.12.29.2/usb-lab.png)

## Updates and local tools

Open **Visor Updates** to review updates from Arch mirrors. A check uses
its own temporary package database. Installing packages runs a full
`pacman -Syu` transaction after approval. These commands work from a regular
account in Konsole.

```bash
visor-update --check
visor-update
visor-update --install tree
```

[Visor Updates](archlinux/updates/README.md) covers repository packages.
Bundled Cyphra and Visor-specific files require separate releases.
The [offline guide](archlinux/desktop/README.md) is pinned on all editions.
The two Lab images also pin [Visor Lab Tools](archlinux/lab/README.md) for
checksums, metadata, saved captures and local system monitors.

### Optional antivirus

Open **ThreatIntercept Guard** in Applications or run `visor-guard`.
Choose **Download and open** to install the [28.1 MiB Linux release](https://github.com/toxi-dev/ThreatIntercept-Guard/releases/tag/v0.3.16)
for your account. Visor verifies the download and checks the executable on launch.
Cancel to skip the download. The launcher adds no background service.

[Guard starts with monitoring off](docs/2026.12.29.2/guard.png).
You can enable it and set up its malware engine and definitions separately.
The app and its data use temporary storage in a live session.
See [installation, verification and removal](archlinux/guard/README.md).

## Try it in a VM

On a Linux desktop with QEMU for x86_64 and OVMF installed, clone this
repository and run the launcher as your normal user. The example uses Home
from your Downloads folder. Substitute another ISO to test a different edition.

```bash
git clone https://github.com/toxi-dev/Visor-Linux.git
cd Visor-Linux
./archlinux/run-vm.sh "$HOME/Downloads/visor-home-2026.12.29.1958-x86_64.iso"
```

For an install test on Home or either installable security edition, give the launcher a **new directory**. It creates a
24 GiB virtual disk and uses 4 GiB of RAM. After Setup completes, restart
the guest. The first command exits on reboot. Run the second to boot from disk.

```bash
./archlinux/run-vm.sh "$HOME/Downloads/visor-home-2026.12.29.1958-x86_64.iso" ./home-vm
./archlinux/run-vm.sh --boot ./home-vm
```

## Install Visor Linux

Home, Cybersecurity and Cybersecurity Lab open a welcome screen. Choose **Try Visor Linux**
to explore the live desktop or **Install Visor Linux** to start Setup.

1. Boot the live media in **64-bit UEFI mode**. Legacy BIOS supports live sessions only.
2. Select a blank, unmounted disk of at least **16 GiB**. Setup excludes the live drive, existing partitions and recognized filesystem signatures.
3. Choose your administrator account, computer name and password.
4. Check the drive path, model and capacity before typing the erase confirmation. **This writes a new GPT and replaces the contents of the selected disk.**
5. Restart, remove the live media and sign in with the account you created.

On the three installable live editions, `sudo -i` opens an administrator shell
without a password. Installed systems require your account password for
`sudo`. Direct root login stays locked on installed systems.
Software installed in the live session does not transfer to the new system.

[Installed Home desktop](docs/2026.12.29.2/home-desktop.png) · [Guide search](docs/2026.12.29.2/guide.png)

On the three Cyphra Public editions, right-click the pinned browser icon for
Work Mode, Personal Mode or a private window. Personal and Work use
separate profiles.

### Graphics and language support

The [shared package list](archlinux/editions/common.packages) includes Mesa,
Vulkan drivers for Intel, Radeon and Nouveau, and Intel video acceleration
drivers. The preview uses open drivers. Check your monitors, video playback
and suspend in a live session on the target machine before installing.

To keep the base image small, additional font families are optional.
If Chinese, Japanese or Korean characters appear as boxes, run
`visor-update --install noto-fonts-cjk` and restart the affected app.

## Build from source

On x86_64 Arch Linux, install Archiso and build one edition from the checkout.
The build uses signed Arch packages from the rolling repositories. Package
versions can change between builds.

```bash
sudo pacman -Syu --needed archiso
sudo ./archlinux/build.sh home ./out
```

Other build targets are `usb`, `usb-lab`, `cybersecurity` and `cybersecurity-lab`.
The builder checks the boot entries, packages, branding, file permissions
and checksum before placing the ISO and its SHA-256 file in the output
directory. Each build verifies the pinned Cyphra archive for its edition.

Maintainers can run [Build a Visor ISO for a draft](.github/workflows/stage-iso.yml)
on `main` with an edition and an existing draft release tag. The workflow tests
that revision, builds one image, uploads it and its checksum to the draft,
and compares the digests. Review and publication are separate steps.

| Source | Purpose |
| --- | --- |
| [Edition manifests](archlinux/editions/) | Shared packages and edition-specific tools |
| [Archiso profile](archlinux/profile/) | Boot menus and base system |
| [Desktop](archlinux/desktop/) | Plasma theme, icons, wallpaper and login defaults |
| [Privacy settings](archlinux/privacy/) | Network, firewall, telemetry and USB policies |
| [Visor Live](archlinux/live/) | USB administrator setup, temporary storage and session controls |
| [Visor Updates](archlinux/updates/) | Package checks, upgrades and software installation |
| [Visor Lab Tools](archlinux/lab/) | File analysis and system monitors |
| [Installer](archlinux/installer/) | Live setup, disk checks and installed system configuration |
| [Optional antivirus](archlinux/guard/) | ThreatIntercept Guard launcher and download checks |
| [Browser integration](archlinux/browser/) | Cyphra packaging, profiles and release verification |

### Run the checks

The profile tests run offline. Set `VISOR_CYPHRA_CACHE` to a directory with
both pinned Linux archives for a test with the real browsers. The last command
expects one Home ISO in `out`.

```bash
./archlinux/tests/check-profiles.sh
for suite in installer/core installer/gui updates live lab guard; do
    python3 -B -m unittest discover -s "archlinux/$suite" || exit 1
done
./archlinux/tests/check-iso.sh home ./out/visor-home-*.iso
```

Read the [preview test results and package lists](docs/2026.12.29.2/README.md)
before reporting an issue. Include the edition, ISO filename, boot mode and
hardware or VM settings. Remove passwords and personal information from logs.
