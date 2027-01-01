#!/usr/bin/env bash
# shellcheck disable=SC2034

iso_name="visor-%VISOR_EDITION_ID%"
iso_label="VISOR%VISOR_EDITION_LABEL%_$(date -u --date="@${SOURCE_DATE_EPOCH}" +%y%m%d)"
iso_publisher="Visor Linux"
iso_application="Visor Linux %VISOR_EDITION_NAME%"
iso_version="$(date -u --date="@${SOURCE_DATE_EPOCH}" +%Y.%m.%d.%H%M)"
install_dir="visor"
arch="x86_64"
bootmodes=('bios.syslinux' 'uefi.systemd-boot')
pacman_conf="pacman.conf"
airootfs_image_type="squashfs"
airootfs_image_tool_options=('-comp' 'zstd' '-Xcompression-level' '12' '-b' '1M')
file_permissions=(
    ["/usr/local/bin/visor-guard"]="0:0:755"
    ["/usr/local/bin/visor-readiness"]="0:0:755"
    ["/usr/local/bin/visor-update"]="0:0:755"
    ["/etc/shadow"]="0:0:400"
    ["/etc/polkit-1/rules.d"]="0:102:750"
)
