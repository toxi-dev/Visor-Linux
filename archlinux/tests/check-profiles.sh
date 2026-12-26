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
install -Dm644 /dev/null "$1/usr/share/applications/org.cyphra.browser.desktop"
install -Dm644 "$(dirname "$0")/mimeapps.list" "$1/etc/xdg/mimeapps.list"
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
            [[ ${packages[$name]:-0} == "$expected" ]]
        done < "$source_dir/editions/$group.packages"
    done
    [[ ${packages[sudo]:-0} == "$installer" ]]
    if (( installer )); then
        [[ -x $root/usr/local/bin/visor-installer && -f $root/etc/sudoers.d/10-visor-live ]]
        [[ ${file_permissions[/usr/local/bin/visor-installer]} == 0:0:755 ]]
        [[ ${file_permissions[/etc/sudoers.d/10-visor-live]} == 0:0:440 ]]
    else
        [[ ! -e $root/usr/local/bin/visor-installer && ! -e $root/etc/sudoers.d/10-visor-live ]]
        [[ -e $profile/efiboot/loader/entries/02-visor-ram.conf ]]
    fi

    local launcher="$root/usr/share/plasma/look-and-feel/org.visorlinux.desktop/contents/plasmoidsetupscripts/org.kde.plasma.icontasks.js"
    if (( security )); then
        [[ ! -v packages[firefox] ]]
        grep -Fq applications:org.cyphra.browser.desktop "$launcher"
        grep -Fxq 'x-scheme-handler/https=org.cyphra.browser.desktop;' "$root/etc/xdg/mimeapps.list"
        for path in /usr/bin/cyphra /opt/Cyphra/{cyphra,runtime/librewolf,runtime/librewolf-bin}; do
            [[ -x $root$path && ${file_permissions[$path]} == 0:0:755 ]]
        done
    else
        [[ -v packages[firefox] && ! -e $root/opt/Cyphra && ! -e $root/usr/bin/cyphra ]]
        grep -Fq applications:firefox.desktop "$launcher"
    fi
    printf '%s passed\n' "$edition"
)

# edition            security  lab  installer
check_profile home           0    0    1
check_profile usb            0    0    0
check_profile cybersecurity  1    0    1
check_profile cybersecurity-lab 1 1    1
