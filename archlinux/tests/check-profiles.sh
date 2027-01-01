#!/usr/bin/env bash
# Offline by default. Set VISOR_CYPHRA_CACHE to exercise the pinned release.
set -eEuo pipefail

source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
export TMPDIR="$work"
ln -s /bin/false "$work/curl"
export PATH="$work:$PATH"

if [[ -z ${VISOR_CYPHRA_CACHE:-} ]]; then
    # Exercise the real profile and desktop scripts without a browser download.
    cp -a -- "$source_dir" "$work/archlinux"
    source_dir="$work/archlinux"
    cat > "$source_dir/browser/stage.sh" <<'EOF'
#!/usr/bin/env bash
set -eu
for target in usr/bin/cyphra opt/Cyphra/{cyphra,runtime/librewolf,runtime/librewolf-bin}; do
    install -Dm755 /dev/null "$1/$target"
done
case "$3" in
    home) desktop=org.cyphra.home.desktop ;;
    public) desktop=org.cyphra.browser.desktop
        install -Dm644 "$(dirname "$0")/cyphra-public-work.desktop" "$1/usr/share/applications/cyphra-public-work.desktop" ;;
    *) exit 2 ;;
esac
install -Dm644 /dev/null "$1/usr/share/applications/$desktop"
mkdir -p "$1/etc/xdg"
sed "s/org[.]cyphra[.]browser[.]desktop/$desktop/g" "$(dirname "$0")/mimeapps.list" > "$1/etc/xdg/mimeapps.list"
EOF
fi

check_profile() (
    local edition=$1 security=$2 lab=$3 installer=$4
    local profile="$work/$edition" root="$work/$edition/airootfs"
    trap 'echo "$edition failed at line $LINENO, command $BASH_COMMAND" >&2' ERR
    "$source_dir/prepare-profile.sh" "$edition" "$profile" >/dev/null
    grep -Fxq "VARIANT_ID=$edition" "$root/etc/os-release"

    local -A file_permissions
    # Read the profile as Archiso does, after declaring the associative array.
    # shellcheck disable=SC1091
    SOURCE_DATE_EPOCH=0 source "$profile/profiledef.sh"
    local -A packages=()
    while read -r name; do packages[$name]=1; done < "$profile/packages.x86_64"
    for group in cybersecurity cybersecurity-lab; do
        expected=$security
        if [[ $group == cybersecurity-lab ]]; then expected=$lab; fi
        while read -r name _; do
            [[ -z $name || $name == \#* ]] && continue
            # btop doubles as the portable desktop's resource monitor.
            if [[ "$name" == btop && $edition == usb ]]; then [[ -v packages[btop] ]]; continue; fi
            [[ ${packages[$name]:-0} == "$expected" ]]
        done < "$source_dir/editions/$group.packages"
    done
    [[ $(sort "$profile/packages.x86_64" | uniq -d) == "" ]]
    for name in sudo pacman-contrib fakeroot python fastfetch systemsettings; do [[ -v packages[$name] ]]; done
    [[ -x $root/usr/local/bin/visor-live-password && ${file_permissions[/usr/local/bin/visor-live-password]} == 0:0:755 ]]
    [[ -s $root/usr/share/applications/visor-live-password.desktop ]]
    [[ -f $root/usr/local/lib/visor/cyphra_release.py ]]
    [[ -x $root/usr/local/bin/visor-cyphra-update && ${file_permissions[/usr/local/bin/visor-cyphra-update]} == 0:0:755 ]]
    [[ -x $root/usr/local/bin/visor-secure-boot && ${file_permissions[/usr/local/bin/visor-secure-boot]} == 0:0:755 ]]
    cmp "$root/usr/local/bin/visor-secure-boot" "$source_dir/secureboot/visor-secure-boot"
    [[ -x $root/usr/local/bin/visor-secure-update && ${file_permissions[/usr/local/bin/visor-secure-update]} == 0:0:755 ]]
    cmp "$root/usr/local/bin/visor-secure-update" "$source_dir/secureboot/visor-secure-update"
    [[ ! -e $root/var/lib/visor/secure-boot ]]
    for tool in visor-settings visor-inspect; do
        [[ -x $root/usr/local/bin/$tool && ${file_permissions[/usr/local/bin/$tool]} == 0:0:755 ]]
        [[ -s $root/usr/share/applications/$tool.desktop ]]
    done
    [[ -s $root/etc/xdg/fastfetch/config.jsonc && -s $root/usr/share/visor/fastfetch/visor.txt ]]
    [[ -s $root/usr/share/color-schemes/VisorDusk.colors ]]
    [[ -s $root/usr/share/visor/settings/Settings.qml ]]
    ! grep -Fq '%ACCENT%' "$root/usr/share/visor/settings/Settings.qml" || exit 1
    for theme in Visor VisorEstuary VisorLagoon VisorOrbit; do
        [[ -s $root/usr/share/wallpapers/$theme/metadata.json ]]
        [[ -s $root/usr/share/wallpapers/$theme/contents/images/1920x1080.svg ]]
    done
    grep -Fxq 'Storage=none' "$root/etc/systemd/coredump.conf.d/60-visor-privacy.conf"
    grep -Fxq 'KeepClipboardContents=false' "$root/etc/xdg/klipperrc"
    grep -Fxq 'only basic indexing=true' "$root/etc/xdg/baloofilerc"
    grep -Fxq 'kernel.dmesg_restrict = 1' "$root/etc/sysctl.d/60-visor-protection.conf"
    [[ -s $root/etc/systemd/system/visor-live-pacman-keyring.service.d/10-kernel.conf ]]
    for file in 04-visor-secure-update.hook 05-visor-boot.hook 99-visor-secure-boot.hook boot-check.py live-kernel.py; do
        [[ -s $root/usr/local/lib/visor/$file ]]
        cmp "$root/usr/local/lib/visor/$file" "$source_dir/updates/$file"
    done
    [[ ! -e $root/etc/pacman.d/hooks/05-visor-boot.hook ]]
    [[ ! -e $root/etc/pacman.d/hooks/99-visor-secure-boot.hook ]]
    [[ -x $root/usr/local/bin/visor-readiness && ${file_permissions[/usr/local/bin/visor-readiness]} == 0:0:755 ]]
    cmp "$root/usr/share/applications/visor-readiness.desktop" "$source_dir/updates/visor-readiness.desktop"
    "$root/usr/local/bin/visor-readiness" --help >/dev/null
    [[ -x $root/usr/local/bin/visor-update && ${file_permissions[/usr/local/bin/visor-update]} == 0:0:755 ]]
    [[ -L $root/etc/systemd/system/multi-user.target.wants/visor-live-pacman-keyring.service ]]
    [[ -s $root/etc/pacman.d/mirrorlist ]]
    if (( lab )); then
        [[ -x $root/usr/local/bin/visor-lab && ${file_permissions[/usr/local/bin/visor-lab]} == 0:0:755 ]]
    else
        [[ ! -e $root/usr/local/bin/visor-lab ]]
    fi
    if (( installer )); then
        [[ -v packages[grub] && -v packages[efibootmgr] ]]
        [[ ! -e $root/etc/sudoers.d/10-visor-usb && ! -e $root/usr/local/lib/visor/live-unlock ]]
        [[ ! -e $root/usr/local/bin/visor-live && ! -L $root/etc/systemd/system/udisks2.service ]]
        [[ -x $root/usr/local/bin/visor-installer && -f $root/etc/sudoers.d/10-visor-live ]]
        [[ ${file_permissions[/usr/local/bin/visor-installer]} == 0:0:755 ]]
        [[ ${file_permissions[/etc/sudoers.d/10-visor-live]} == 0:0:440 ]]
    else
        [[ ! -e $root/usr/local/bin/visor-installer && ! -e $root/etc/sudoers.d/10-visor-live ]]
        [[ ! -v packages[arch-install-scripts] ]]
        [[ ${file_permissions[/etc/sudoers.d/10-visor-usb]} == 0:0:440 ]]
        [[ -x $root/usr/local/bin/visor-live && ${file_permissions[/usr/local/bin/visor-live]} == 0:0:755 ]]
        [[ -x $root/usr/local/lib/visor/live-unlock && ${file_permissions[/usr/local/lib/visor/live-unlock]} == 0:0:755 ]]
        [[ -e $root/etc/xdg/autostart/visor-live.desktop ]]
        [[ $(readlink "$root/etc/systemd/system/udisks2.service") == /dev/null ]]
        [[ $(readlink "$root/etc/systemd/system/swap.target") == /dev/null ]]
        grep -Fxq 'KeepClipboardContents=false' "$root/etc/xdg/klipperrc"
        grep -Fxq 'Storage=none' "$root/etc/systemd/coredump.conf.d/20-visor-usb.conf"
        local efi=$profile/efiboot/loader/entries
        grep -Fq 'copytoram=n cow_spacesize=2G' "$efi/01-visor.conf"
        grep -Fq 'copytoram=y' "$efi/02-visor-ram.conf"
        grep -Fq 'systemd.mask=NetworkManager.service' "$efi/03-visor-offline.conf"
        grep -Fq 'cow_spacesize=50%' "$efi/04-visor-workspace.conf"
        local efi_options bios_options
        efi_options=$(sed -n 's/^options //p' "$efi"/*.conf)
        bios_options=$(sed -n 's/^ *APPEND //p' "$profile/syslinux/syslinux.cfg")
        [[ $efi_options == "$bios_options" ]]
        [[ $(grep -c 'noresume systemd.gpt_auto=no' "$profile/syslinux/syslinux.cfg") == 4 ]]
    fi

    local launcher="$root/usr/share/plasma/look-and-feel/org.visorlinux.desktop/contents/plasmoidsetupscripts/org.kde.plasma.icontasks.js"
    grep -Fq applications:visor-guide.desktop "$launcher"
    grep -Fq "property string edition: \"$edition\"" "$root/usr/share/visor/guide/Guide.qml"
    if (( ! installer )); then grep -Fq applications:visor-live.desktop "$launcher"; fi
    if (( lab )); then grep -Fq applications:visor-lab.desktop "$launcher"; fi
    [[ ! -v packages[firefox] ]]
    local desktop=org.cyphra.home.desktop other=org.cyphra.browser.desktop
    local apps="$root/usr/share/applications"
    if (( security )); then
        desktop=org.cyphra.browser.desktop
        other=org.cyphra.home.desktop
        [[ -s $apps/cyphra-public-work.desktop ]]
    else
        [[ ! -e $apps/cyphra-public-work.desktop ]]
    fi
    [[ -e $apps/$desktop && ! -e $apps/$other ]]
    grep -Fq "applications:$desktop" "$launcher"
    for scheme in http https; do
        grep -Fxq "x-scheme-handler/$scheme=$desktop;" "$root/etc/xdg/mimeapps.list"
    done
    for path in /usr/bin/cyphra /opt/Cyphra/{cyphra,runtime/librewolf,runtime/librewolf-bin} /usr/local/bin/visor-guard; do
        [[ -x $root$path && ${file_permissions[$path]} == 0:0:755 ]]
    done
    [[ -f $apps/visor-guard.desktop && ! -e $root/etc/xdg/autostart/visor-guard.desktop ]]
    grep -Fxq 'Exec=/usr/local/bin/visor-guard' "$apps/visor-guide.desktop"
    if (( installer )); then
        [[ -s $root/usr/local/lib/visor/installer/Welcome.qml ]]
    fi
    rm -rf -- "$profile"
    printf '%s passed\n' "$edition"
)

# edition            security  lab  installer
check_profile home           0    0    1
check_profile usb            0    0    0
check_profile cybersecurity  1    0    1
check_profile cybersecurity-lab 1 1    1
check_profile usb-lab        1    1    0
