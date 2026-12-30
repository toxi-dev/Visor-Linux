# Setup, passwords and updates

## Check which system is running

Open Konsole. These commands only read system information.

```bash
grep -E '^(PRETTY_NAME|VARIANT_ID|IMAGE_VERSION)=' /etc/os-release
if mountpoint -q /run/archiso/airootfs; then
    echo "Running from live media"
else
    echo "No live image mounted"
fi
findmnt -T /boot -o TARGET,SOURCE,FSTYPE,OPTIONS
```

All five December 30 release images report `IMAGE_VERSION=2026.12.30.1933`.
Some older images also have December 30 dates. Check the full version.
An Arch package update leaves the original USB unchanged.

## Setup says there is no target

Use Home, Cybersecurity or Cybersecurity Lab in 64-bit UEFI mode.
USB Live and USB Lab have no disk installer. Open **Install Visor Linux**
in Applications. **Leave the target unmounted.** Opening its contents in
a file manager may mount it and remove it from the list.

```bash
lsblk -o NAME,MODEL,SIZE,TYPE,RO,FSTYPE,FSVER,PTTYPE,PARTTYPENAME,PARTFLAGS,MOUNTPOINTS
```

- **Disk missing from the list above?** Check whether the firmware or VM
  sees the drive. Attaching only an ISO to a VM leaves nowhere to install.
  [The VM launcher](../../README.md#try-it-in-a-vm) can create a virtual disk.
- **Disk visible but missing from Setup?** Setup excludes the live drive.
  For a partition install look for a GPT disk with an unformatted Linux
  filesystem partition of 16 GiB or more and one healthy FAT32 EFI system
  partition. Both must be writable and unmounted. Unallocated space and
  an empty *formatted* filesystem are different from an unformatted partition.
- **Target was mounted?** Close apps using it and unmount just that volume
  in the file manager if you know it is safe to do so. Choose **Refresh**.
  Leave running system volumes and the boot media alone.
- **Only the whole disk option appears?** Cancel if you want to keep
  anything on it. Do not remove existing partitions or signatures to get
  past a safety check. Verify the devices and make a backup first.

If firmware registration fails after the files were copied, open **Details**
and record the exact EFI file path. On firmware with a boot-from-file
option, select that path on the existing EFI system partition. Do not
repeat the format step. A successful partition installation keeps the
previous default, so use the firmware boot menu to choose **Visor Linux**.

## Which password do I need?

| What you want to do | What to use |
| --- | --- |
| Unlock a live desktop | Choose **Live User Password** in Applications before locking it. Reopen to change it with the current password. |
| Install packages on a Home or installable security live image | Open **Visor Updates** or run `visor-update --install tree` to try a small package. The live account has passwordless sudo. |
| Install packages on USB Live or USB Lab | Choose **Visor Live → Set root password**. Follow the local console prompts and use the temporary root password with sudo. |
| Install packages after installing Visor | Enter the password for the administrator account you created in Setup when sudo asks. |

Live passwords disappear at reboot. Save any work you need before restarting.
A live password does not disable automatic login from the USB.

## An update says the kernel must be readable

On **live media**, boot the [new ISO](https://github.com/toxi-dev/Visor-Linux/releases/tag/v2026.12.30-preview).
If you must stay in the current live session, see the
[older image workaround](../../archlinux/updates/README.md#kernel-and-firmware-updates).

On an **installed system**, keep it running while you check the boot files.

```bash
sudo findmnt -T /boot -o TARGET,UUID,FSTYPE,OPTIONS
awk '$2 == "/" || $2 == "/boot"' /etc/fstab
sudo ls -lh /boot/vmlinuz-linux /boot/initramfs-linux.img
```

If `/etc/fstab` lists a separate `/boot`, the mounted target must be
`/boot` and the UUID must match. For a shared-disk partition installation
the expected target is `/` and its UUID must match the root entry. Stop
if the mount is missing, read-only or different from the expected device.
Do not link an installed kernel to the USB.

With the correct boot filesystem mounted and writable, the
[installed-system repair instructions](../../archlinux/updates/README.md#kernel-and-firmware-updates)
cover reinstalling the kernel. Check for successful initramfs generation
and both nonempty files above before restarting. If you need help, share
the edition, image version, boot mode and exact error. Remove personal
information and recovery keys from logs.
