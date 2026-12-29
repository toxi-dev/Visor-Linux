#!/usr/bin/env bash
# Keep the kernel command line in sync between BIOS and UEFI.
set -euo pipefail

profile=$1
title="Visor Linux $2"
efi="$profile/efiboot/loader/entries"
bios="$profile/syslinux/syslinux.cfg"
common='archisobasedir=%INSTALL_DIR% archisosearchuuid=%ARCHISO_UUID% quiet noresume systemd.gpt_auto=no'
default_options='copytoram=n cow_spacesize=2G'
sed -i "/archisosearchuuid=/s/archisobasedir=.*/$common $default_options/" "$efi/01-visor.conf" "$bios"

add_mode() {
    local index=$1 name=$2 caption=$3 options=$4
    cat > "$efi/$index-visor-$name.conf" <<ENTRY
title $title ($caption)
sort-key visor-$index
linux /%INSTALL_DIR%/boot/%ARCH%/vmlinuz-linux
initrd /%INSTALL_DIR%/boot/%ARCH%/initramfs-linux.img
options $common $options
ENTRY
    cat >> "$bios" <<ENTRY

LABEL visor-$name
    MENU LABEL $title ($caption)
    LINUX /%INSTALL_DIR%/boot/%ARCH%/vmlinuz-linux
    INITRD /%INSTALL_DIR%/boot/%ARCH%/initramfs-linux.img
    APPEND $common $options
ENTRY
}
add_mode 02 ram 'copy media to RAM' 'copytoram=y cow_spacesize=2G'
add_mode 03 offline 'offline session' "$default_options systemd.mask=NetworkManager.service systemd.mask=wpa_supplicant.service systemd.mask=bluetooth.service systemd.mask=systemd-networkd.service"
add_mode 04 workspace 'workspace up to 50% of RAM' 'copytoram=n cow_spacesize=50%'
