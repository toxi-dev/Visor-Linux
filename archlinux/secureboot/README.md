# Secure Boot on Visor Linux

Open **Visor Settings → Privacy → Secure Boot status** to check UEFI without changing anything. Run `visor-secure-boot status` in Konsole for the same report. An unknown or unavailable state means Visor could not read the firmware setting. A firmware state alone cannot identify which file started the system.

![Visor Settings reports Secure Boot enabled in a Home VM](../../docs/secure-boot/settings.png)

These tools are in the source tree. The **December 31 public preview ISOs remain unsigned**. Signing creates a unified kernel image (UKI) that the computer can start directly. The [systemd EFI stub](https://man.archlinux.org/man/systemd-stub.7.en) packages the Linux kernel, initial filesystem and boot options together. Secure Boot requires the machine to trust the signing certificate. A successful local signature check cannot grant that trust.

**Start in a VM.** Neither signing command enrolls certificates, replaces existing boot loaders, changes boot order or enables Secure Boot. Preserve manufacturer and operating system keys. Keep working recovery media and backups. On Windows dual-boot machines, have the [BitLocker recovery key](https://learn.microsoft.com/en-us/windows/security/operating-system-security/data-protection/bitlocker/recovery-overview) accessible separately before any firmware or boot changes. Check every OS's boot path first.

## Try it without changing your computer

Use a Linux desktop with QEMU, OVMF, `virt-fw-vars` and the builder tools. An Arch test environment can install them with the following command.

```bash
sudo pacman -Syu --needed python systemd-ukify sbsigntools libisoburn cpio \
  util-linux dosfstools mtools openssl edk2-ovmf virt-firmware qemu-desktop
```

From a trusted checkout, as a normal user, allow about 6 GiB free in the current directory and 5.5 GiB RAM for QEMU. This example uses the **December 31 Home release**. For other images substitute the correct trusted digest. The public checksums are unsigned. Confirm provenance separately before signing anything, especially with a key trusted by real hardware.

```bash
./archlinux/secureboot/try-vm.sh \
  "$HOME/Downloads/visor-home-2026.12.31.1008-x86_64.iso" \
  a882684f6f7b2217d62efd84bdae9462f762661716478597456761aeef92f8b2
```

The launcher creates a one-day test key, trusts its certificate only in a temporary OVMF variable store and removes the private key before QEMU starts. The guest has a read-only USB image, no network adapter and no additional disks. Closing the VM removes the temporary files. With an older preview, use `bootctl status --no-pager` to see the firmware state. The live desktop has no mounted EFI partition, so bootctl may also report that the ESP is unavailable.

## Sign a personal live USB image

Use a trusted x86-64 Visor ISO for any of the five editions. The builder requires Python 3.11 or newer, [ukify](https://man.archlinux.org/man/ukify.1.en), the systemd x64 EFI stub, sbsigntools, xorriso, cpio, sfdisk, mkfs.fat and mtools. Use an existing private signing key and matching PEM certificate. Keep the key outside the repository and off the USB. The key must belong to you, have no links and use mode 0400 or 0600. Protect its parent directories. The build host, boot stub and source ISO are all part of what you trust.

```bash
./archlinux/secureboot/build-live.py \
  --iso "$ISO" --sha256 "$EXPECTED_SHA256" \
  --key "$KEY_FILE" --cert "$CERT_FILE" \
  --output "$HOME/visor-live.img" --offline
```

Set the variables above to your own paths and verified digest. The output must be a **new file** on a filesystem supporting hard links. The builder never opens a physical drive for writing. The optional `--offline` flag masks NetworkManager, wpa_supplicant, Bluetooth and systemd-networkd. It does not isolate hardware or prevent an administrator from starting other networking tools.

1. The builder hashes a private ISO copy before extraction. It signs fixed boot options and an early boot program containing the expected SquashFS digest, length and partition ID.
2. The image contains a FAT32 EFI partition and a separate raw SquashFS partition. The builder reads both back and checks the contents before publishing.
3. At boot, the early program copies the second partition to a read-only RAM filesystem and checks its SHA-256 **before** attaching or mounting the desktop image. A missing, truncated or changed image stops boot. The verified digest is available at `/run/archiso/visor-verified`.
4. The live session has a temporary 2 GiB writable layer. Plan for 6 GiB RAM or more. The signed conversion is **live only**, including for Home. The disk installer depends on the original boot media for device safety checks. Use the original installation media for disk setup.

Test the image before writing it with a raw disk image writer. Writing an image erases the entire selected USB drive. This format targets x86-64 UEFI and a 512-byte logical sector size. It has no BIOS boot path. Secure Boot does not prevent rollback to old trusted images or make a running live administrator session secure against physical access.

## Sign an installed system

Installable editions use the standard Arch `linux` kernel and Visor's ext4 layout. Build the image from the running, trusted installation. Signing an installed UKI protects the boot image. The installed root filesystem is still **unencrypted and unverified**. Keep signing keys on protected removable storage when possible. Anyone with your private key can sign software under your identity.

For the December 31 disk installation, add the command and update hook from a reviewed copy of this source tree. New builds already install these files. The following two commands add the CLI and update reminder only.

```bash
sudo install -Dm755 archlinux/secureboot/visor-secure-boot /usr/local/bin/visor-secure-boot
sudo install -Dm644 archlinux/updates/99-visor-secure-boot.hook /etc/pacman.d/hooks/99-visor-secure-boot.hook
```

Check the layout and install the optional tools with a full package upgrade.

```bash
visor-secure-boot status
visor-update --install systemd-ukify sbsigntools
lsblk -o NAME,FSTYPE,PARTTYPE,PARTUUID,MOUNTPOINTS
```

| Visor installation | Required EFI system partition (ESP) |
| --- | --- |
| Whole disk | Original FAT32 ESP already mounted at `/boot`. |
| Partition alongside another OS | Original same-disk FAT32 ESP containing `EFI/Visor-<root-uuid>/grubx64.efi`, mounted at `/efi`. Keep `/boot` on ext4. |

For a shared ESP, verify its PARTUUID and existing loaders first. If unmounted, set `ESP_PARTUUID` to its confirmed ID and use `sudo mount --mkdir -t vfat -o umask=0077,nodev,nosuid,noexec "/dev/disk/by-partuuid/${ESP_PARTUUID:?}" /efi`. Never format the ESP. Leave space for updates to all operating systems. Visor checks for room to stage a second copy of its own image.

Use absolute paths to a root-owned key and matching PEM certificate on root-controlled paths outside the ESP. The private key requires mode 0400 or 0600 with no links. Substitute the mount point reported by the command. Here is the whole-disk example.

```bash
sudo visor-secure-boot install --esp /boot \
  --key /root/signing/visor.key --cert /root/signing/visor.crt
sudo visor-secure-boot status
```

The command creates a fresh initramfs from the installed system, signs the UKI and checks it with [sbverify](https://man.archlinux.org/man/sbverify.1.en) before and after staging on the ESP. It records file digests and the ESP identity in `/var/lib/visor/secure-boot`. Keep the original credentials and record. Only a matching managed image can be replaced.

On a test machine already configured to trust your certificate, use the firmware's **Boot from file** option to select the printed `EFI/Linux/visor-<root-uuid>.efi` directly. The ordinary boot entry may still point to an unsigned loader. If testing fails, keep the known working boot path and investigate the trust configuration. Visor does not automate firmware setup or issue a factory-trusted signature.

### After updates

Pacman checks for stale managed images after relevant package transactions. If it warns, review the update output, mount the original ESP and repeat the signing command with the original certificate and key **before rebooting**. Also rebuild after changing initramfs inputs or boot configuration manually. Run `sudo visor-secure-boot status` for the full check with the ESP mounted. An unmounted shared ESP prevents verification of the signed file itself. No service stores your key or signs updates in the background.

### Optional managed updates

An installed system using an owner-controlled Btrfs signing partition can use
`visor-secure-update`. A root-only `/etc/visor/secure-boot-auto.json` must specify
the confirmed EFI and key partition UUIDs, relative private key and PEM certificate
paths (relative to Btrfs subvolume ID 5), and the SHA-256 of the certificate file.
Do not put private keys on the ESP or publish this machine-specific configuration.
The certificate must already be in the firmware db and match the managed image.

With that configuration, run `visor-update` from your desktop; it verifies the
existing UKI and enrolled certificate, mounts the key partition read-only in a
private namespace, retains a previous UKI copy, performs a full trusted package
transaction including the signing tools, and generates and verifies the new UKI
after pacman exits. A pretransaction hook refuses direct boot-affecting pacman
updates while the automatic configuration is active. The private key is never
copied. Failure stops the updater; do not reboot until the signed image is current.
The updater records its package transaction state durably, so a failed signing
step can be retried without repeating an already completed package transaction.
Use `visor-update --resume` after an interrupted package transaction (this runs
a full trusted upgrade even when the ordinary package check finds no updates).
Use `visor-update --repair` only after a recorded successful package transaction
whose signing step failed. Repair checks the package database and boot package
file presence, verifies the existing recorded signed image and firmware
certificate, and signs the current boot inputs. It does not roll back packages
or accept unrecorded EFI images. If repair fails, do not restart; review the
package and signing errors. The last verified UKI is retained outside the ESP.
These recovery options never alter firmware keys or another OS loader.
This is experimental, not a guarantee of successful boot after every upgrade.
Without configuration, manually managed owners must continue to re-sign after
updates, and `visor-update` will ask them to set up the secure updater.

## Verification scope

The following checks used QEMU, KVM, OVMF and disposable certificates. Only virtual drives and VM firmware stores were used for signing and boot tests.

| Test | Result |
| --- | --- |
| Signed Home live USB | Reached Plasma with Secure Boot enabled. The offline build had NetworkManager inactive and the disk installer hidden. |
| Signed USB Live conversion of the December 29 preview | Reached Visor Live. The guest reported Secure Boot enabled and exposed the verified root digest. |
| Firmware without the signing certificate | Refused to launch the same image. |
| Changed live root with an intact signed UKI | Stopped on the SHA-256 mismatch before mounting the live root. |
| Whole-disk Home installation | Booted the UKI directly. Reinstalling mkinitcpio with changed boot inputs triggered the update warning. The refreshed image booted again. |
| Home installation with an existing ESP | Setup installed to the empty Linux partition. The original loader booted, the new UKI booted directly with Secure Boot enabled, and a pre-existing file in another EFI directory remained byte-for-byte intact. |

The three security editions passed profile checks. Boot tests so far cover Home and USB Live in VMs. Physical firmware and real Windows dual boot remain untested.

Run the offline checks from the repository root with `python3 -B -m unittest discover -s archlinux/secureboot`.

## Managed update qualification

The [offline managed VM test](managed-vm/) covers preview enrollment,
a signed full upgrade that changes the initramfs, a deliberate interruption
after package installation, signing-only repair and cold boots. It requires
a dedicated development machine and disposable test inputs.
