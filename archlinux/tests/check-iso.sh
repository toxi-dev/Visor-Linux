#!/usr/bin/env bash
# Inspect a finished Archiso without mounting it or extracting the entire image.
set -euo pipefail
export LC_ALL=C

die() { printf '%s\n' "$*" >&2; exit 1; }
[[ $# == 2 ]] || die "Usage: $0 <home|usb|usb-lab|cybersecurity|cybersecurity-lab> <image.iso>"
edition=$1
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

# shellcheck source=../editions/resolve.sh
source "$src/editions/resolve.sh"
resolve_edition "$src" "$edition"
awk '{ sub(/#.*/, "") } NF {print $1}' "${manifests[@]}" | sort -u > "$scratch/expected"
awk '{print $1}' "$scratch/packages" | sort -u > "$scratch/installed"
missing=$(comm -23 "$scratch/expected" "$scratch/installed")
[[ -z $missing ]] || die "Missing packages: $missing"
if (( ! lab )) && grep -Exq 'wireshark-qt|tcpdump|volatility3|clamav' "$scratch/installed"; then
    die 'Unexpected Lab tools'
fi
if (( ! security )) && grep -Exq 'lynis|sleuthkit|yara' "$scratch/installed"; then
    die 'Unexpected audit tools'
fi

# Check the actual modes in SquashFS. Archiso may change overlay permissions.
installer=(usr/local/bin/visor-installer usr/local/lib/visor/installer/{install,finalize}.py)
browser_exec=(usr/bin/cyphra opt/Cyphra/{cyphra,runtime/librewolf,runtime/librewolf-bin})
extras=(usr/local/bin/{visor-settings,visor-inspect,visor-cyphra-update,visor-secure-boot,visor-secure-update} usr/local/lib/visor/cyphra_release.py usr/share/visor/{settings/Settings.qml,fastfetch/visor.txt}
    usr/share/wallpapers/{VisorEstuary,VisorLagoon,VisorOrbit}/contents/images/1920x1080.svg
    usr/share/kio/servicemenus/visor-inspect.desktop usr/share/color-schemes/VisorDusk.colors
    etc/sysctl.d/60-visor-protection.conf etc/systemd/coredump.conf.d/60-visor-privacy.conf
    etc/xdg/{klipperrc,baloofilerc} etc/xdg/fastfetch/config.jsonc usr/share/applications/{visor-inspect,visor-settings}.desktop
    usr/local/bin/visor-live-password usr/share/applications/visor-live-password.desktop
    etc/systemd/system/visor-live-pacman-keyring.service.d/10-kernel.conf
    usr/local/lib/visor/{04-visor-secure-update.hook,05-visor-boot.hook,99-visor-secure-boot.hook,boot-check.py,live-kernel.py}
    usr/local/bin/visor-guard usr/share/applications/visor-guard.desktop
    usr/share/applications/{org.cyphra.home,org.cyphra.browser,cyphra-public-work}.desktop
    usr/local/bin/visor-readiness
    usr/local/lib/visor/installer/Welcome.qml usr/local/lib/visor/Live.qml usr/local/bin/visor-update usr/local/bin/visor-lab usr/local/bin/visor-live
    usr/local/lib/visor/live-unlock etc/sudoers.d/10-visor-usb etc/xdg/autostart/visor-live.desktop
    usr/share/applications/visor-readiness.desktop
    usr/share/applications/visor-update.desktop usr/share/applications/visor-lab.desktop
    etc/systemd/system/visor-live-pacman-keyring.service)
lab_commands=(usr/bin/{btop,nvtop,lspci,lsusb,ncdu,bmon,qpdf,mediainfo,ewfinfo,capinfos,wireshark,sha256sum,vendor_perl/exiftool})
if (( lab )); then extras+=("${lab_commands[@]}"); fi
unsquashfs -lln -o "$offset" "$iso" "${extras[@]}" "${installer[@]}" "${browser_exec[@]}" \
    etc/sudoers.d/10-visor-live etc/xdg/autostart/visor-welcome.desktop \
    usr/share/wallpapers/Visor/contents/images/1920x1080.svg > "$scratch/modes"
check_mode() {
    awk -v file="squashfs-root/$1" -v mode="$2" \
        '$NF == file && $1 == mode && $2 == "0/0" {found=1} END {exit !found}' "$scratch/modes" ||
        die "Bad mode, ownership or missing file: $1"
}
check_mode usr/share/wallpapers/Visor/contents/images/1920x1080.svg -rw-r--r--
for app in visor-inspect visor-settings; do
    check_mode usr/local/bin/"$app" -rwxr-xr-x
    check_mode usr/share/applications/"$app".desktop -rw-r--r--
done
for name in VisorEstuary VisorLagoon VisorOrbit; do
    check_mode usr/share/wallpapers/"$name"/contents/images/1920x1080.svg -rw-r--r--
done
for path in usr/share/kio/servicemenus/visor-inspect.desktop usr/share/color-schemes/VisorDusk.colors \
    etc/sysctl.d/60-visor-protection.conf etc/systemd/coredump.conf.d/60-visor-privacy.conf \
    etc/xdg/{klipperrc,baloofilerc} usr/share/visor/fastfetch/visor.txt; do
    check_mode "$path" -rw-r--r--
done
check_mode usr/share/visor/settings/Settings.qml -rw-r--r--
check_mode etc/xdg/fastfetch/config.jsonc -rw-r--r--
check_mode usr/local/bin/visor-readiness -rwxr-xr-x
check_mode usr/local/bin/visor-update -rwxr-xr-x
check_mode usr/local/bin/visor-cyphra-update -rwxr-xr-x
check_mode usr/local/bin/visor-secure-boot -rwxr-xr-x
check_mode usr/local/bin/visor-secure-update -rwxr-xr-x
check_mode usr/local/lib/visor/cyphra_release.py -rw-r--r--
check_mode usr/share/applications/visor-readiness.desktop -rw-r--r--
check_mode usr/share/applications/visor-update.desktop -rw-r--r--
check_mode etc/systemd/system/visor-live-pacman-keyring.service -rw-r--r--
if (( lab )); then
    for path in "${lab_commands[@]}"; do
        awk -v file="squashfs-root/$path" '
            $NF == file && $1 ~ /^-..x..x..x$/ && $2 == "0/0" {found=1}
            END {exit !found}' "$scratch/modes" || die "Missing Lab executable: $path"
    done
    check_mode usr/local/bin/visor-lab -rwxr-xr-x
    check_mode usr/share/applications/visor-lab.desktop -rw-r--r--
elif grep -Fq 'visor-lab' "$scratch/modes"; then
    die 'Unexpected Lab launcher'
fi
if (( usb )); then
    check_mode etc/sudoers.d/10-visor-usb -r--r-----
    check_mode usr/local/lib/visor/live-unlock -rwxr-xr-x
    check_mode usr/local/bin/visor-live -rwxr-xr-x
    check_mode usr/local/lib/visor/Live.qml -rw-r--r--
    check_mode etc/xdg/autostart/visor-live.desktop -rw-r--r--
    usb_sudoers=$(read_image etc/sudoers.d/10-visor-usb)
    [[ $usb_sudoers == "$(<"$src/live/10-visor-usb")" ]] || die 'Wrong USB sudo policy'
    if grep -Eq 'visor-installer|10-visor-live|visor-welcome|lib/visor/installer' "$scratch/modes"; then
        die 'Unexpected installer or unrestricted live sudo'
    fi
else
    if grep -Eq '10-visor-usb|live-unlock|bin/visor-live$' "$scratch/modes"; then
        die 'USB tools in installable edition'
    fi
    for path in "${installer[@]}"; do check_mode "$path" -rwxr-xr-x; done
    check_mode etc/xdg/autostart/visor-welcome.desktop -rw-r--r--
    check_mode etc/sudoers.d/10-visor-live -r--r-----
fi
check_mode usr/local/bin/visor-live-password -rwxr-xr-x
check_mode usr/share/applications/visor-live-password.desktop -rw-r--r--
check_mode etc/systemd/system/visor-live-pacman-keyring.service.d/10-kernel.conf -rw-r--r--
for file in 04-visor-secure-update.hook 05-visor-boot.hook 99-visor-secure-boot.hook boot-check.py live-kernel.py; do
    check_mode usr/local/lib/visor/"$file" -rw-r--r--
done
check_mode usr/local/bin/visor-guard -rwxr-xr-x
check_mode usr/share/applications/visor-guard.desktop -rw-r--r--
if (( ! usb )); then check_mode usr/local/lib/visor/installer/Welcome.qml -rw-r--r--; fi
for path in "${browser_exec[@]}"; do check_mode "$path" -rwxr-xr-x; done
if grep -Fxq firefox "$scratch/installed"; then die 'Unexpected Firefox package'; fi
check_mode "usr/share/applications/$browser_desktop" -rw-r--r--
for scheme in http https; do
    read_image etc/xdg/mimeapps.list | grep -Fx "x-scheme-handler/$scheme=$browser_desktop;"
done
read_image opt/Cyphra/cyphra.json | grep -Fq "\"edition\": \"$browser\"" || die 'Wrong Cyphra build'
# Inspect the final filesystem, including files installed by dependencies.
read_image opt/Cyphra/cyphra.json | grep -Fq '"version": "0.9.3"' || die 'Wrong Cyphra version'
compare_file() {
    local actual expected
    actual=$(read_image "$1" | sha256sum)
    expected=$(sha256sum < "$src/$2")
    [[ $actual == "$expected" ]] || die "Image disagrees with source: $1"
}
compare_file usr/local/bin/visor-readiness updates/visor-readiness
compare_file usr/local/bin/visor-update updates/visor-update
compare_file usr/local/bin/visor-cyphra-update updates/visor-cyphra-update
compare_file usr/local/bin/visor-secure-boot secureboot/visor-secure-boot
compare_file usr/local/bin/visor-secure-update secureboot/visor-secure-update
compare_file usr/local/lib/visor/04-visor-secure-update.hook updates/04-visor-secure-update.hook
compare_file usr/local/lib/visor/99-visor-secure-boot.hook updates/99-visor-secure-boot.hook
compare_file usr/local/lib/visor/cyphra_release.py browser/verify-release.py
compare_file usr/local/bin/visor-settings desktop/airootfs/usr/local/bin/visor-settings
if (( ! usb )); then
    compare_file usr/local/lib/visor/installer/install.py installer/core/install.py
    compare_file usr/local/lib/visor/installer/finalize.py installer/target/finalize.py
fi
unsquashfs -lln -o "$offset" "$iso" > "$scratch/contents"
if grep -Eq '/var/lib/visor/secure-boot(/|$)|/etc/pacman[.]d/hooks/(04-visor-secure-update|05-visor-boot|99-visor-secure-boot)[.]hook$' "$scratch/contents"; then
    die 'Installed boot state or active boot hooks in the live filesystem'
fi
if grep -Eiq '/[.]ssh/|/[.]aws/|/[.]config/gh/|/private-keys-v1[.]d/|/ssh_host_.*_key$|/[.]bash_history$|/[.]git/config' "$scratch/contents"; then
    die 'Unexpected local state in the final filesystem'
fi
# Check the payload without keeping an unpacked second copy or printing matches.
if unsquashfs -no-progress -pf /dev/stdout -o "$offset" "$iso" |
    grep -aiE 'v[e]il[ _.-]?os([^a-zA-Z]|$)' > /dev/null; then
    die 'Old branding in the final filesystem'
else
    status=("${PIPESTATUS[@]}")
    [[ ${status[0]} == 0 && ${status[1]} == 1 ]] || die 'Unable to inspect image contents'
fi
if (( security )); then
    work_entry=$(read_image usr/share/applications/cyphra-public-work.desktop)
    [[ $work_entry == "$(<"$src/browser/cyphra-public-work.desktop")" ]] || die 'Wrong Cyphra Work entry'
elif grep -Fq 'cyphra-public-work.desktop' "$scratch/modes"; then
    die 'Work launcher on Cyphra Home'
fi
printf 'Verified %s with %s packages\n' "$edition" "$(wc -l < "$scratch/installed")"
