#!/usr/bin/env bash
set -euo pipefail
umask 022

if [[ $# != 2 || $1 != /* || ! -d $1 || -L $1 || $1 -ef / ]]; then
    printf 'Usage: %s /absolute/path/to/airootfs <edition>\n' "$0" >&2
    exit 2
fi
case "$2" in
    home|usb|usb-lab|cybersecurity|cybersecurity-lab) ;;
    *) printf 'Unknown edition: %s\n' "$2" >&2; exit 2 ;;
esac

root=$(realpath -e -- "$1")
source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
for file in usr/local/bin/visor-readiness usr/share/applications/visor-readiness.desktop usr/local/bin/visor-update usr/local/bin/visor-cyphra-update usr/share/applications/visor-update.desktop; do
    target="$root/$file"
    [[ $(realpath -m -- "$target") == "$target" ]] || {
        printf 'Unexpected link in update path: %s\n' "$target" >&2
        exit 1
    }
    mode=0755
    if [[ $file == *.desktop ]]; then mode=0644; fi
    install -Dm"$mode" -T -- "$source_dir/${file##*/}" "$target"
done

# Activate the masks in RAM during a live boot, never at image build time.
# Setup moves the installed-system checks into pacman's hook directory.
for path in usr/local/lib/visor etc/systemd/system/visor-live-pacman-keyring.service.d; do
    [[ $(realpath -m -- "$root/$path") == "$root/$path" ]] || {
        printf 'Unexpected link in update path: %s\n' "$path" >&2
        exit 1
    }
done
install -DTm0644 -- "$source_dir/10-kernel.conf" \
    "$root/etc/systemd/system/visor-live-pacman-keyring.service.d/10-kernel.conf"
for file in live-kernel.py boot-check.py 04-visor-secure-update.hook 05-visor-boot.hook 99-visor-secure-boot.hook; do
    install -DTm0644 -- "$source_dir/$file" "$root/usr/local/lib/visor/$file"
done
install -DTm0644 -- "$source_dir/../browser/verify-release.py" \
    "$root/usr/local/lib/visor/cyphra_release.py"
