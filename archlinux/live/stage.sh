#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 2 || $1 != /* || ! -d $1 || -L $1 || $1 -ef / || ! $2 =~ ^usb(-lab)?$ ]]; then
    printf 'Usage: %s /absolute/path/to/airootfs <usb|usb-lab>\n' "$0" >&2
    exit 2
fi
root=$(realpath -e -- "$1")
source_dir=$(dirname -- "$(realpath -e -- "${BASH_SOURCE[0]}")")
shared=$source_dir/../installer/live
for path in etc/sudoers.d etc/xdg/autostart etc/pacman.d etc/systemd/system/multi-user.target.wants \
            usr/local/bin usr/local/lib/visor usr/share/applications; do
    dest=$(realpath -m -- "$root/$path")
    [[ $dest == "$root/"* ]] || { printf 'Live files would leave the image root.\n' >&2; exit 1; }
done
install -DTm0644 -- "$source_dir/Live.qml" "$root/usr/local/lib/visor/Live.qml"
install -DTm0755 -- "$source_dir/visor-live" "$root/usr/local/bin/visor-live"
install -DTm0755 -- "$source_dir/live-unlock" "$root/usr/local/lib/visor/live-unlock"
install -DTm0644 -- "$source_dir/visor-live.desktop" "$root/usr/share/applications/visor-live.desktop"
install -DTm0644 -- "$source_dir/welcome.desktop" "$root/etc/xdg/autostart/visor-live.desktop"
install -DTm0440 -- "$source_dir/10-visor-usb" "$root/etc/sudoers.d/10-visor-usb"
install -DTm0644 -- "$shared/mirrorlist" "$root/etc/pacman.d/mirrorlist"
unit=visor-live-pacman-keyring.service
install -DTm0644 -- "$shared/$unit" "$root/etc/systemd/system/$unit"
mkdir -p -- "$root/etc/systemd/system/multi-user.target.wants"
ln -sT -- "../$unit" "$root/etc/systemd/system/multi-user.target.wants/$unit"
