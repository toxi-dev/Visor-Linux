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

release=$(image_path etc/os-release)
edition=home
if [[ -f $release && ! -L $release ]]; then
    edition=$(sed -n 's/^VARIANT_ID=//p' "$release")
fi

# Tint the same folded V for each edition. The three colours are the
# highlight, the shadow and the thin, reflective edge of the artwork.
case "$edition" in
    home)              accent=63d5df; shadow=277c96; rim=a9f2f1 ;;
    usb)               accent=53ddab; shadow=1b8273; rim=aef6d4 ;;
    cybersecurity)     accent=86acff; shadow=3859a8; rim=c6dcff ;;
    cybersecurity-lab) accent=ffb170; shadow=a15239; rim=ffe4bb ;;
    usb-lab)           accent=b599ff; shadow=6852b8; rim=e6d7ff ;;
    *) printf 'Unknown desktop edition: %s\n' "$edition" >&2; exit 2 ;;
esac

task_manager=$(image_path usr/share/plasma/look-and-feel/org.visorlinux.desktop/contents/plasmoidsetupscripts/org.kde.plasma.icontasks.js)
shortcuts=$(image_path usr/share/applications/visor-guide.desktop)
if [[ $edition == home || $edition == usb ]]; then
    sed -i 's/org\.cyphra\.browser\.desktop/org.cyphra.home.desktop/' "$task_manager"
fi
if [[ $edition == usb || $edition == usb-lab ]]; then
    sed -i '/applications:visor-settings.desktop/i\    "applications:visor-live.desktop",' "$task_manager"
    sed -i 's/^Actions=/Actions=Live;/' "$shortcuts"
    cat >> "$shortcuts" <<'EOF'

[Desktop Action Live]
Name=Visor Live
Icon=drive-removable-media
Exec=/usr/local/bin/visor-live
EOF
fi
if [[ $edition == *-lab ]]; then
    sed -i '/applications:visor-guide\.desktop/i\    "applications:visor-lab.desktop",' "$task_manager"
    sed -i 's/^Actions=/Actions=Lab;/' "$shortcuts"
    cat >> "$shortcuts" <<'EOF'

[Desktop Action Lab]
Name=Visor Lab Tools
Icon=utilities-system-monitor
Exec=/usr/local/bin/visor-lab
EOF
fi

guide=$(image_path usr/share/visor/guide/Guide.qml)
sed -i "s/%EDITION%/$edition/g; s/%ACCENT%/$accent/g" "$guide"

wallpaper=$(image_path usr/share/wallpapers/Visor/contents/images/1920x1080.svg)
icon=$(image_path usr/share/icons/hicolor/scalable/apps/visor.svg)
install -Dm0644 -- "$assets/visor-wallpaper.svg" "$wallpaper"
install -Dm0644 -- "$assets/visor.svg" "$icon"
sed -i "s/#63d5df/#$accent/g; s/#277c96/#$shadow/g; s/#a9f2f1/#$rim/g" "$wallpaper"
sed -i "s/#8bc6d1/#$accent/g" "$icon"

for name in Estuary Lagoon Orbit; do
    folder="usr/share/wallpapers/Visor$name"
    install -Dm0644 -- "$assets/${name,,}.svg" "$(image_path "$folder/contents/images/1920x1080.svg")"
    printf '{"KPlugin":{"Id":"Visor%s","Name":"Visor %s"}}\n' "$name" "$name" > "$(image_path "$folder/metadata.json")"
done

settings=$(image_path usr/share/visor/settings/Settings.qml)
sed -i "s/%ACCENT%/$accent/g" "$settings"
for app in visor-settings visor-inspect; do
    chmod 0755 "$(image_path "usr/local/bin/$app")"
done

display_manager=$(image_path etc/systemd/system/display-manager.service)
default_target=$(image_path etc/systemd/system/default.target)
mkdir -p -- "$(dirname -- "$display_manager")"
ln -sfnT -- /usr/lib/systemd/system/plasmalogin.service "$display_manager"
ln -sfnT -- /usr/lib/systemd/system/graphical.target "$default_target"
