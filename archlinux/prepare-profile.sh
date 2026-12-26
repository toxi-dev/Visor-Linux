#!/usr/bin/env bash
set -euo pipefail
umask 022

if (( $# != 2 )); then
    printf 'Usage: %s <home|usb|cybersecurity|cybersecurity-lab> <new-profile-directory>\n' "$0" >&2
    exit 2
fi

edition=$1
case "$edition" in
    home) edition_name=Home; edition_label=HOME ;;
    usb) edition_name='USB Live'; edition_label=USB ;;
    cybersecurity) edition_name=Cybersecurity; edition_label=CYB ;;
    cybersecurity-lab) edition_name='Cybersecurity Lab'; edition_label=LAB ;;
    *) printf 'Unknown Visor edition: %s\n' "$edition" >&2; exit 2 ;;
esac

source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
profile=$(realpath -m -- "$2")
mkdir -- "$profile"
cp -a -- "$source_dir/profile/." "$profile/"

sed -i \
    -e "s/%VISOR_EDITION_ID%/$edition/g" \
    -e "s/%VISOR_EDITION_LABEL%/$edition_label/g" \
    -e "s/%VISOR_EDITION_NAME%/$edition_name/g" \
    "$profile/profiledef.sh" \
    "$profile/efiboot/loader/entries/01-visor.conf" \
    "$profile/syslinux/syslinux.cfg" \
    "$profile/airootfs/etc/os-release"

package_lists=("$source_dir/editions/common.packages")
if [[ "$edition" != usb ]]; then
    package_lists+=("$source_dir/installer/packages")
fi
if [[ "$edition" == cybersecurity || "$edition" == cybersecurity-lab ]]; then
    package_lists+=("$source_dir/browser/cyphra.packages")
fi
if [[ "$edition" == cybersecurity-lab ]]; then
    package_lists+=("$source_dir/editions/cybersecurity.packages")
fi
package_lists+=("$source_dir/editions/$edition.packages")
awk '
    { sub(/#.*/, "") }
    NF == 0 { next }
    NF != 1 || $1 !~ /^[a-z0-9][a-z0-9@._+-]*$/ { exit 1 }
    !seen[$1]++ { print $1 }
' "${package_lists[@]}" \
    > "$profile/packages.x86_64"

root="$profile/airootfs"
ln -s -- /usr/share/zoneinfo/UTC "$root/etc/localtime"
cp -a -- "$source_dir/privacy/airootfs/." "$root/"
if [[ "$edition" == usb ]]; then
    cp -a -- "$source_dir/privacy/usb-airootfs/." "$root/"
    sed -i '/archisosearchuuid=/s/$/ cow_spacesize=512M/' \
        "$profile/efiboot/loader/entries/01-visor.conf" \
        "$profile/syslinux/syslinux.cfg"
    cat > "$profile/efiboot/loader/entries/02-visor-ram.conf" <<'EOF'
title Visor Linux USB Live (copy media to RAM)
sort-key visor-ram
linux /%INSTALL_DIR%/boot/%ARCH%/vmlinuz-linux
initrd /%INSTALL_DIR%/boot/%ARCH%/initramfs-linux.img
options archisobasedir=%INSTALL_DIR% archisosearchuuid=%ARCHISO_UUID% copytoram=y cow_spacesize=512M
EOF
    cat >> "$profile/syslinux/syslinux.cfg" <<'EOF'

LABEL visor-ram
    MENU LABEL Visor Linux USB Live (copy media to RAM)
    LINUX /%INSTALL_DIR%/boot/%ARCH%/vmlinuz-linux
    INITRD /%INSTALL_DIR%/boot/%ARCH%/initramfs-linux.img
    APPEND archisobasedir=%INSTALL_DIR% archisosearchuuid=%ARCHISO_UUID% copytoram=y cow_spacesize=512M
EOF
fi

if [[ "$edition" == cybersecurity || "$edition" == cybersecurity-lab ]]; then
    browser_cache=${VISOR_CYPHRA_CACHE:-${XDG_CACHE_HOME:-$HOME/.cache}/visor-linux/cyphra}
    "$source_dir/browser/stage.sh" "$root" "$(realpath -m -- "$browser_cache")"
    # Archiso resets overlay permissions before installing packages.
    {
        printf '\nfile_permissions+=(\n'
        while IFS= read -r -d '' executable; do
            printf '    [%q]="0:0:755"\n' "${executable#"$root"}"
        done < <(find "$root/opt/Cyphra" "$root/usr/bin/cyphra" -type f -perm /0111 -print0 | sort -z)
        printf ')\n'
    } >> "$profile/profiledef.sh"
fi
"$source_dir/desktop/stage.sh" "$root"
if [[ "$edition" != usb ]]; then
    "$source_dir/installer/stage.sh" "$profile"
fi
printf '%s\n' "$profile"
