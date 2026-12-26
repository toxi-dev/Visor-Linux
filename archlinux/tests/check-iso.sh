#!/usr/bin/env bash
# Inspect a finished Archiso without mounting it or extracting the entire image.
set -euo pipefail
export LC_ALL=C

die() { printf '%s\n' "$*" >&2; exit 1; }
[[ $# == 2 ]] || die "Usage: $0 <home|usb|cybersecurity|cybersecurity-lab> <image.iso>"
edition=$1
case "$edition" in
    home|usb|cybersecurity|cybersecurity-lab) ;;
    *) die "Unknown edition: $edition" ;;
esac
iso=$(realpath -e -- "$2")
src=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
scratch=$(mktemp -d)
trap 'rm -r -- "$scratch"' EXIT

# Check this file, regardless of which filenames are listed in the sidecar.
read -r digest _ < "$iso.sha256"
[[ $digest =~ ^[0-9a-f]{64}$ ]] || die "Invalid SHA-256 file"
printf '%s  %s\n' "$digest" "$iso" | sha256sum --check -
xorriso -report_about WARNING -osirrox on -indev "$iso" \
    -report_el_torito plain -extract /visor/pkglist.x86_64.txt "$scratch/packages" \
    -find /visor/x86_64/airootfs.sfs -exec report_lba -- > "$scratch/layout"
for mode in BIOS UEFI; do
    grep -Eq "El Torito boot img.* $mode +y " "$scratch/layout" || die "Missing $mode boot entry"
done
lba=$(awk -F '[, ]+' '/^File data lba:/ {print $5}' "$scratch/layout")
[[ $lba =~ ^[0-9]+$ ]] || die "Missing or fragmented root image"
offset=$((2048 * lba))
read_image() { unsquashfs -cat -o "$offset" "$iso" "$1"; }
read_image etc/os-release > "$scratch/release"
grep -Fxq 'ID=visor' "$scratch/release" || die 'Wrong distribution'
grep -Fxq "VARIANT_ID=$edition" "$scratch/release" || die 'Wrong edition'

manifests=("$src/editions/common.packages" "$src/editions/$edition.packages")
if [[ $edition != usb ]]; then manifests+=("$src/installer/packages"); fi
if [[ $edition == cybersecurity* ]]; then manifests+=("$src/browser/cyphra.packages"); fi
if [[ $edition == cybersecurity-lab ]]; then manifests+=("$src/editions/cybersecurity.packages"); fi
awk '{ sub(/#.*/, "") } NF {print $1}' "${manifests[@]}" | sort -u > "$scratch/expected"
awk '{print $1}' "$scratch/packages" | sort -u > "$scratch/installed"
missing=$(comm -23 "$scratch/expected" "$scratch/installed")
[[ -z $missing ]] || die "Missing packages: $missing"
if [[ $edition != cybersecurity-lab ]] && grep -Exq 'wireshark-qt|tcpdump|volatility3|clamav' "$scratch/installed"; then
    die 'Unexpected Lab tools'
fi
if [[ $edition != cybersecurity* ]] && grep -Exq 'lynis|sleuthkit|yara' "$scratch/installed"; then
    die 'Unexpected audit tools'
fi

# Check the actual modes in SquashFS. Archiso may change overlay permissions.
installer=(usr/local/bin/visor-installer usr/local/lib/visor/installer/{install,finalize}.py)
browser=(usr/bin/cyphra opt/Cyphra/{cyphra,runtime/librewolf,runtime/librewolf-bin})
unsquashfs -lln -o "$offset" "$iso" "${installer[@]}" "${browser[@]}" \
    etc/sudoers.d/10-visor-live etc/xdg/autostart/visor-welcome.desktop \
    usr/share/wallpapers/Visor/contents/images/1920x1080.svg > "$scratch/modes"
check_mode() {
    awk -v file="squashfs-root/$1" -v mode="$2" \
        '$NF == file && $1 == mode && $2 == "0/0" {found=1} END {exit !found}' "$scratch/modes" ||
        die "Bad mode, ownership or missing file: $1"
}
check_mode usr/share/wallpapers/Visor/contents/images/1920x1080.svg -rw-r--r--
if [[ $edition == usb ]]; then
    if grep -Eq 'visor-installer|10-visor-live|visor-welcome|lib/visor/installer' "$scratch/modes"; then
        die 'Unexpected live installer or sudo access'
    fi
else
    for path in "${installer[@]}"; do check_mode "$path" -rwxr-xr-x; done
    check_mode etc/xdg/autostart/visor-welcome.desktop -rw-r--r--
    check_mode etc/sudoers.d/10-visor-live -r--r-----
fi
if [[ $edition == cybersecurity* ]]; then
    for path in "${browser[@]}"; do check_mode "$path" -rwxr-xr-x; done
    if grep -Fxq firefox "$scratch/installed"; then die 'Duplicate browser'; fi
    read_image etc/xdg/mimeapps.list | grep -Fx 'x-scheme-handler/https=org.cyphra.browser.desktop;'
    work_entry=$(read_image usr/share/applications/cyphra-public-work.desktop)
    [[ $work_entry == "$(<"$src/browser/cyphra-public-work.desktop")" ]] || die 'Wrong Cyphra Work entry'
    read_image opt/Cyphra/cyphra.json
elif grep -Fq '/cyphra' "$scratch/modes"; then
    die 'Unexpected Cyphra installation'
fi
printf 'Verified %s with %s packages\n' "$edition" "$(wc -l < "$scratch/installed")"
