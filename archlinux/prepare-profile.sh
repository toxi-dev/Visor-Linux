#!/usr/bin/env bash
set -euo pipefail
umask 022

if (( $# != 2 )); then
    printf 'Usage: %s <home|usb|usb-lab|cybersecurity|cybersecurity-lab> <new-profile-directory>\n' "$0" >&2
    exit 2
fi

edition=$1
source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=editions/resolve.sh
source "$source_dir/editions/resolve.sh"
resolve_edition "$source_dir" "$edition"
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

awk '
    { sub(/#.*/, "") }
    NF == 0 { next }
    NF != 1 || $1 !~ /^[a-z0-9][a-z0-9@._+-]*$/ { exit 1 }
    !seen[$1]++ { print $1 }
' "${manifests[@]}" \
    > "$profile/packages.x86_64"

root="$profile/airootfs"
ln -s -- /usr/share/zoneinfo/UTC "$root/etc/localtime"
cp -a -- "$source_dir/privacy/airootfs/." "$root/"
if (( usb )); then
    cp -a -- "$source_dir/privacy/usb-airootfs/." "$root/"
    "$source_dir/editions/usb-boot.sh" "$profile" "$edition_name"
fi

browser_cache=${VISOR_CYPHRA_CACHE:-${XDG_CACHE_HOME:-$HOME/.cache}/visor-linux/cyphra}
"$source_dir/browser/stage.sh" "$root" "$(realpath -m -- "$browser_cache")" "$browser"
# Archiso resets overlay permissions before installing packages.
{
    printf '\nfile_permissions+=(\n'
    while IFS= read -r -d '' executable; do
        printf '    [%q]="0:0:755"\n' "${executable#"$root"}"
    done < <(find "$root/opt/Cyphra" "$root/usr/bin/cyphra" -type f -perm /0111 -print0 | sort -z)
    printf ')\n'
} >> "$profile/profiledef.sh"
if (( usb )); then
    "$source_dir/live/stage.sh" "$root" "$edition"
    cat >> "$profile/profiledef.sh" <<'EOF'

file_permissions+=(
    ["/etc/sudoers.d"]="0:0:750"
    ["/etc/sudoers.d/10-visor-usb"]="0:0:440"
    ["/usr/local/bin/visor-live"]="0:0:755"
    ["/usr/local/lib/visor/live-unlock"]="0:0:755"
)
EOF
else
    "$source_dir/installer/stage.sh" "$profile"
fi
install -Dm0755 "$source_dir/live/visor-live-password" "$root/usr/local/bin/visor-live-password"
install -Dm0644 "$source_dir/live/visor-live-password.desktop" "$root/usr/share/applications/visor-live-password.desktop"
printf '\nfile_permissions+=(["/usr/local/bin/visor-live-password"]="0:0:755")\n' >> "$profile/profiledef.sh"
install -Dm0755 "$source_dir/secureboot/visor-secure-boot" "$root/usr/local/bin/visor-secure-boot"
install -Dm0755 "$source_dir/secureboot/visor-secure-update" "$root/usr/local/bin/visor-secure-update"
"$source_dir/updates/stage.sh" "$root" "$edition"
if (( lab )); then
    install -Dm0755 "$source_dir/lab/visor-lab" "$root/usr/local/bin/visor-lab"
    install -Dm0644 "$source_dir/lab/visor-lab.desktop" "$root/usr/share/applications/visor-lab.desktop"
    printf '\nfile_permissions+=(["/usr/local/bin/visor-lab"]="0:0:755")\n' >> "$profile/profiledef.sh"
fi
"$source_dir/guard/stage.sh" "$root"
"$source_dir/desktop/stage.sh" "$root"
cat >> "$profile/profiledef.sh" <<'EOF'
file_permissions+=(
    ["/usr/local/bin/visor-settings"]="0:0:755"
    ["/usr/local/bin/visor-cyphra-update"]="0:0:755"
    ["/usr/local/bin/visor-secure-boot"]="0:0:755"
    ["/usr/local/bin/visor-secure-update"]="0:0:755"
    ["/usr/local/bin/visor-inspect"]="0:0:755"
)
EOF
printf '%s\n' "$profile"
