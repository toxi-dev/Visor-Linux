#!/bin/bash
set -euo pipefail
export PATH=/usr/local/bin:/usr/bin LC_ALL=C
cd /lab
test "$(findmnt -no SOURCE /)" = /dev/vda2
test "$(findmnt -no SOURCE /boot)" = /dev/vda1
test -d /sys/firmware/efi
test "$(findmnt -no UUID /)" = "$(cat vm-token)"
grep -q Q35 /sys/class/dmi/id/product_name
test "$(ls /sys/class/net)" = lo
trap 'rc=$?; echo VM_RESULT=$rc; sync; systemctl poweroff --no-block' EXIT
sb=$(od -An -tu1 -j4 -N1 /sys/firmware/efi/efivars/SecureBoot-* | tr -d ' ')
root=$(findmnt -no UUID /)
target=/boot/EFI/Linux/visor-$root.efi
echo "VM_BOOT SecureBoot=$sb kernel=$(uname -r) id=$(cat /proc/sys/kernel/random/boot_id)"
if [[ $sb == 0 ]]; then
    if [[ ! -e arch-ready ]]; then
        printf '[options]\nArchitecture = auto\nSigLevel = Required TrustedOnly\nLocalFileSigLevel = Required TrustedOnly\n' > /etc/pacman.conf
        pacman-key --init > keyring.log 2>&1
        pacman-key --populate archlinux >> keyring.log 2>&1
        # Set up only this disposable root on the prior Arch kernel. The
        # newer package belongs exclusively to the signed full upgrade.
        modprobe btrfs
        shopt -s nullglob
        pacman -U --needed --noconfirm cache/{btrfs-progs,python-*,sbsigntools,systemd-ukify,linux-7.3.10.arch1}-*.pkg.tar.zst
        touch arch-ready
    fi
    mkdir -p /keys /boot/EFI/{BOOT,systemd,Linux} /boot/loader /etc/visor
    if [[ -f /vm.key ]]; then
        if [[ $(blkid -s TYPE -o value /dev/vda3 || :) != btrfs ]]; then mkfs.btrfs -q /dev/vda3; fi
        mount -o nodev,nosuid,noexec /dev/vda3 /keys
        mv -f /vm.key /keys/db.key
        chmod 600 /keys/db.key
        cp /vm.crt /keys/db.crt
    else
        mount -o nodev,nosuid,noexec /dev/vda3 /keys
    fi
    printf '{"esp_partuuid":"%s","key_partuuid":"%s","key":"db.key","cert":"db.crt","certificate_sha256":"%s"}\n' "$(lsblk -ndo PARTUUID /dev/vda1)" "$(lsblk -ndo PARTUUID /dev/vda3)" "$(sha256sum /vm.crt | cut -d' ' -f1)" >/etc/visor/secure-boot-auto.json
    chmod 600 /etc/visor/secure-boot-auto.json
    sbsign --key /keys/db.key --cert /keys/db.crt --output /boot/EFI/BOOT/BOOTX64.EFI /usr/lib/systemd/boot/efi/systemd-bootx64.efi
    cp /boot/EFI/BOOT/BOOTX64.EFI /boot/EFI/systemd/systemd-bootx64.efi
    printf 'default visor-*.efi\ntimeout 0\neditor no\n' > /boot/loader/loader.conf
    images=(/usr/lib/modules/*/vmlinuz)
    test "${#images[@]}" = 1
    mkinitcpio -k "$(basename "$(dirname "${images[0]}")")" -g /boot/initramfs-linux.img
    visor-secure-boot install --esp /boot --key /keys/db.key --cert /keys/db.crt
    umount /keys
    sha256sum "$target" > first.sha
    cp -a /lab/legacy/usr/. /usr/
    cp -a /lab/legacy/etc/. /etc/
    echo VM_SETUP_SIGNED
else
    test "$sb" = 1
    cat /proc/cmdline
    bootctl status --no-pager || :
    python3 -c 'from pathlib import Path; print("VM_ENTRY", next(Path("/sys/firmware/efi/efivars").glob("LoaderEntrySelected-*")).read_bytes()[4:].decode("utf-16-le").strip(chr(0)))'
    sbverify --cert /vm.crt "$target"
    serial=$(cat /sys/class/dmi/id/product_serial 2>/dev/null || :)
    if [[ $serial == visor-cut || $serial == visor-rescue ]]; then
        sha256sum -c first.sha
        export GNUPGHOME=/lab/test-keyring
        python3 -IB /lab/extraction.py
        sha256sum -c first.sha
        exit 0
    fi
    visor-secure-boot status --check
    sha256sum "$target"
    echo VM_SIGNED_BOOT
    if [[ -f phase.sh ]]; then bash /lab/phase.sh; fi
fi
