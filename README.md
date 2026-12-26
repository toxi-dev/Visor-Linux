<div align="center">
  <img src="archlinux/desktop/assets/visor.svg" width="72" alt="">
  <h1>Visor Linux</h1>
  <p>An Arch-based desktop with KDE Plasma, built in four editions.</p>
  <p><a href="https://github.com/toxi-dev/Visor-Linux/releases/tag/v2026.12.26-preview">Download the preview</a> · <a href="#try-it-in-a-vm">Try in a VM</a> · <a href="#build-from-source">Build from source</a> · <a href="docs/2026.12.26/README.md">Test results</a></p>
</div>

![Visor Linux Home desktop with the dark Visor wallpaper and Plasma panel](docs/screenshots/home.png)

## Choose an edition

**Start with Home** for everyday use. All four editions run Plasma on Wayland
with PipeWire audio, NetworkManager, a firewall and open Mesa graphics drivers.
The specialist tools stay in the security editions.

| December 26 preview · x86_64 | Size | What you get |
| --- | ---: | --- |
| [Home ISO](https://github.com/toxi-dev/Visor-Linux/releases/download/v2026.12.26-preview/visor-home-2026.12.26.1736-x86_64.iso) | 1.70 GiB | Firefox, Dolphin, Kate, Ark, an image viewer and Konsole. |
| [USB Live ISO](https://github.com/toxi-dev/Visor-Linux/releases/download/v2026.12.26-preview/visor-usb-2026.12.26.1749-x86_64.iso) | 1.68 GiB | A temporary Firefox desktop with an optional copy-to-RAM boot mode. No installer. |
| [Cybersecurity ISO](https://github.com/toxi-dev/Visor-Linux/releases/download/v2026.12.26-preview/visor-cybersecurity-2026.12.26.1755-x86_64.iso) | 1.72 GiB | Cyphra Public, Lynis, Sleuth Kit and YARA for local audits and file triage. |
| [Cybersecurity Lab ISO](https://github.com/toxi-dev/Visor-Linux/releases/download/v2026.12.26-preview/visor-cybersecurity-lab-2026.12.26.1753-x86_64.iso) | 1.83 GiB | The Cybersecurity desktop plus Wireshark, tcpdump, Volatility 3, TestDisk, PhotoRec, ExifTool, ClamAV and diagnostic tools. |

> [!WARNING]
> These are development images. The installer uses an unencrypted disk and
> release Secure Boot is pending. Test in a VM before using physical hardware.
> Cyphra 0.8.9 bundles [Gecko 158.0.1](https://github.com/toxi-dev/Cyphra/blob/v0.8.9/engine-lock.json),
> which predates [later security fixes](https://www.mozilla.org/en-US/security/known-vulnerabilities/firefox/).
> Use an up-to-date browser for sensitive activity. Pacman does not update
> the [bundled Cyphra installation](archlinux/browser/README.md).

### Verify your download

Save [SHA256SUMS](https://github.com/toxi-dev/Visor-Linux/releases/download/v2026.12.26-preview/SHA256SUMS)
beside the ISO. On Linux, run the following command in that directory and
check that the exact file you downloaded reports `OK`.

```bash
sha256sum --check --ignore-missing SHA256SUMS
```

The [checksums in this repository](docs/2026.12.26/SHA256SUMS) provide a second
place to compare the values. Checksums detect damaged downloads. This preview
does not include a detached release signature.

## Try it in a VM

On a Linux desktop with QEMU for x86_64 and OVMF installed, clone this
repository and run the launcher as your normal user. The example uses Home
from your Downloads folder. Substitute another ISO to test a different edition.

```bash
git clone https://github.com/toxi-dev/Visor-Linux.git
cd Visor-Linux
./archlinux/run-vm.sh "$HOME/Downloads/visor-home-2026.12.26.1736-x86_64.iso"
```

For an install test, give the launcher a **new directory**. It creates a
24 GiB virtual disk and uses 4 GiB of RAM. After Setup completes, restart
the guest. The first command exits on reboot. Run the second to boot from disk.

```bash
./archlinux/run-vm.sh "$HOME/Downloads/visor-home-2026.12.26.1736-x86_64.iso" ./home-vm
./archlinux/run-vm.sh --boot ./home-vm
```

## Install Visor Linux

Home, Cybersecurity and Lab open a welcome screen. Choose **Try Visor Linux**
to explore the live desktop or **Install Visor Linux** to start Setup.

1. Boot the live media in **64-bit UEFI mode**. Legacy BIOS supports live sessions only.
2. Select a blank, unmounted disk of at least **16 GiB**. Setup excludes the live drive, existing partitions and recognized filesystem signatures.
3. Choose your administrator account, computer name and password.
4. Check the drive path, model and capacity before typing the erase confirmation. **This writes a new GPT and replaces the contents of the selected disk.**
5. Restart, remove the live media and sign in with the account you created.

On the three installable live editions, `sudo -i` opens an administrator shell
without a password. Installed systems require your account password for
`sudo`. Direct root login stays locked. To update the system and install a
package, connect to the network. This example installs `tree`.

```bash
sudo pacman -Syu tree
```

Changes made in a live session disappear on reboot. USB Live also disables
swap and automatic disk mounting, caps temporary writes at 512 MiB and
keeps administrator access locked.

<details>
<summary>Welcome screen and Cyphra Work Mode</summary>

![Visor Linux live welcome screen](docs/screenshots/welcome.png)

Right-click the pinned Cyphra icon to open Work Mode, Personal Mode or a
private window. Personal and Work use separate browser profiles.

![Cyphra Work Mode and the Plasma taskbar menu](docs/screenshots/cyphra.png)

</details>

## Build from source

On x86_64 Arch Linux, install Archiso and build one edition from the checkout.
The build uses signed Arch packages from the rolling repositories. Package
versions can change between builds.

```bash
sudo pacman -Syu --needed archiso
sudo ./archlinux/build.sh home ./out
```

Other build targets are `usb`, `cybersecurity` and `cybersecurity-lab`.
The builder checks the boot entries, packages, branding, file permissions
and checksum before placing the ISO and its SHA-256 file in the output
directory. Security builds also check the pinned Cyphra archive digest.

| Source | Purpose |
| --- | --- |
| [Edition manifests](archlinux/editions/) | Shared packages and edition-specific tools |
| [Archiso profile](archlinux/profile/) | Boot menus and base system |
| [Desktop](archlinux/desktop/) | Plasma theme, icons, wallpaper and login defaults |
| [Privacy settings](archlinux/privacy/) | Network, firewall, telemetry and USB policies |
| [Installer](archlinux/installer/) | Live setup, disk checks and installed system configuration |
| [Browser integration](archlinux/browser/) | Cyphra packaging, profiles and release verification |

### Run the checks

The profile tests run offline. Set `VISOR_CYPHRA_CACHE` to a directory with
the pinned Linux archive for a test with the real browser. The last command
expects one Home ISO in `out`.

```bash
./archlinux/tests/check-profiles.sh
python3 -B -m unittest discover -s archlinux/installer/core
./archlinux/tests/check-iso.sh home ./out/visor-home-*.iso
```

Read the [preview test results and package lists](docs/2026.12.26/README.md)
before reporting an issue. Include the edition, ISO filename, boot mode and
hardware or VM settings. Remove passwords and personal information from logs.
