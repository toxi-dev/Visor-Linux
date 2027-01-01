#!/bin/bash
set -euo pipefail
umask 077
w=$1
iso=$2
source_dir=$3
[[ $w =~ ^/var/tmp/visor-managed\.[a-zA-Z0-9]{8}$ && ! -e $w/disk.raw && ! -L $w/disk.raw && -f $iso ]]
mkdir -p "$w"/{iso,sfs,root}
truncate -s 16G "$w/disk.raw"
sfdisk --no-reread --no-tell-kernel "$w/disk.raw" <<EOF
label: gpt
size=1024M,type=U
size=13G,type=L
size=1024M,type=L
EOF
loop=$(losetup --find --show --partscan "$w/disk.raw")
cleanup() {
    cd /
    for m in "$w/root/boot" "$w/root" "$w/sfs" "$w/iso"; do
        if mountpoint -q "$m"; then umount "$m"; fi
    done
    losetup -d "$loop"
}
trap cleanup EXIT
udevadm settle
[[ $loop =~ ^/dev/loop[0-9]+$ && $(losetup -nO BACK-FILE "$loop") == "$w/disk.raw" ]]
mkfs.vfat -F32 "${loop}p1"
mkfs.ext4 -q "${loop}p2"
mount -o ro,loop,nosuid,nodev,noexec "$iso" "$w/iso"
mount -o ro,loop,nosuid,nodev,noexec "$w/iso/visor/x86_64/airootfs.sfs" "$w/sfs"
mount -o nosuid,nodev,noexec "${loop}p2" "$w/root"
root=$w/root
cp -a "$w/sfs/." "$root/"
mount -o umask=0077,nodev,noexec,nosuid "${loop}p1" "$root/boot"
cp "$root"/usr/lib/modules/*/vmlinuz "$w/linux"
cp "$w/linux" "$root/boot/vmlinuz-linux"
uuid=$(blkid -s UUID -o value "${loop}p2")
fat=$(blkid -s UUID -o value "${loop}p1")
printf 'UUID=%s / ext4 defaults 0 1\nUUID=%s /boot vfat umask=0077 0 2\n' "$uuid" "$fat" > "$root/etc/fstab"
printf '%s\n' "$uuid" > "$w/uuid"
openssl req -new -x509 -newkey rsa:3072 -sha256 -nodes -days 1 -subj '/CN=Disposable Visor qualification/' -keyout "$root/vm.key" -out "$root/vm.crt" 2>/dev/null
virt-fw-vars -i /usr/share/OVMF/OVMF_VARS_4M.fd --enroll-cert "$root/vm.crt" --no-microsoft --microsoft-kek none --add-db "$(cat /proc/sys/kernel/random/uuid)" "$root/vm.crt" --sb -o "$w/vars.fd"
cp /usr/share/OVMF/OVMF_VARS_4M.fd "$w/setup.fd"
rm -f "$root/etc/mkinitcpio.conf.d/visor-live.conf" "$root/etc/systemd/system/multi-user.target.wants/visor-live-pacman-keyring.service"
ln -sfn /usr/lib/systemd/system/multi-user.target "$root/etc/systemd/system/default.target"
printf 'MODULES=(virtio_pci virtio_blk ext4 vfat)\nHOOKS=(base systemd autodetect modconf block filesystems fsck)\n' > "$root/etc/mkinitcpio.conf"
install -dm755 "$root/lab"
cp -a "$w/cache" "$root/lab/cache"
here=$source_dir/secureboot/managed-vm
ln -sfn /dev/null "$root/etc/systemd/system/serial-getty@ttyS0.service"
ln -sfn /dev/null "$root/etc/systemd/system/systemd-boot-update.service"
cp "$w/uuid" "$root/lab/vm-token"
cp "$here"/{guest.sh,phase.sh,interactive.py,enroll.py,interrupt.py} "$root/lab/"
cp "$source_dir"/updates/{audit-preview.py,qualify-enrollment.py} "$root/lab/"
cp -a "$w/delivery" "$root/lab/"
chmod 755 "$root/lab/delivery"
mkdir "$root/lab/legacy"
cp -a "$w/legacy"/{usr,etc} "$root/lab/legacy/"
install -Dm755 "$source_dir/secureboot/visor-secure-boot" "$root/usr/local/bin/visor-secure-boot"
cat > "$root/etc/systemd/system/qualification.service" <<'EOF'
[Unit]
After=local-fs.target systemd-udev-trigger.service
RequiresMountsFor=/boot
[Service]
Type=oneshot
TimeoutStartSec=10min
StandardOutput=tty
StandardError=tty
TTYPath=/dev/ttyS0
ExecStart=/usr/bin/bash /lab/guest.sh
[Install]
WantedBy=multi-user.target
EOF
ln -s ../qualification.service "$root/etc/systemd/system/multi-user.target.wants/qualification.service"
sync -f "$root"
echo PREPARED
