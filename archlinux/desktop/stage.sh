#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 1 || $1 != /* || ! -d $1 || -L $1 || $1 -ef / ]]; then
    printf 'Usage: %s /absolute/path/to/airootfs\n' "$0" >&2
    exit 2
fi

image_root=$(realpath -e -- "$1")
desktop=$(dirname -- "$(realpath -e -- "${BASH_SOURCE[0]}")")
assets=$desktop/assets

image_path() {
    local path=$image_root/$1 parent
    parent=$(realpath -m -- "$(dirname -- "$path")")
    if [[ $parent != "$image_root" && $parent != "$image_root/"* ]]; then
        printf 'Desktop destination leaves the image root: %s\n' "$path" >&2
        return 2
    fi
    printf '%s\n' "$path"
}

while IFS= read -r -d '' file; do
    destination=$(image_path "${file#"$desktop/airootfs/"}")
    install -Dm0644 -- "$file" "$destination"
done < <(find "$desktop/airootfs" -type f -print0)

if [[ -f $(image_path usr/share/applications/org.cyphra.browser.desktop) ]]; then
    task_manager=$(image_path usr/share/plasma/look-and-feel/org.visorlinux.desktop/contents/plasmoidsetupscripts/org.kde.plasma.icontasks.js)
    sed -i 's/applications:firefox\.desktop/applications:org.cyphra.browser.desktop/' "$task_manager"
fi

wallpaper=$(image_path usr/share/wallpapers/Visor/contents/images/1920x1080.svg)
icon=$(image_path usr/share/icons/hicolor/scalable/apps/visor.svg)
install -Dm0644 -- "$assets/visor-wallpaper.svg" "$wallpaper"
install -Dm0644 -- "$assets/visor.svg" "$icon"

display_manager=$(image_path etc/systemd/system/display-manager.service)
default_target=$(image_path etc/systemd/system/default.target)
mkdir -p -- "$(dirname -- "$display_manager")"
ln -sfnT -- /usr/lib/systemd/system/plasmalogin.service "$display_manager"
ln -sfnT -- /usr/lib/systemd/system/graphical.target "$default_target"
