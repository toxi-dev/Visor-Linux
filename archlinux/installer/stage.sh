#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 1 || $1 != /* || ! -d $1/airootfs || -L $1 || $1 -ef / ]]; then
    printf 'Usage: %s /absolute/path/to/generated-profile\n' "$0" >&2
    exit 2
fi

profile=$1
root=$profile/airootfs
source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
for entry in etc/xdg/autostart/visor-welcome.desktop usr/share/applications/visor-installer.desktop; do
    install -Dm0644 -- "$source_dir/gui/airootfs/$entry" "$root/$entry"
done
welcome=usr/local/lib/visor/installer/Welcome.qml
case $(sed -n 's/^VARIANT_ID=//p' "$root/etc/os-release") in
    home) edition=Home; accent=63d5df ;;
    cybersecurity) edition=Cybersecurity; accent=86acff ;;
    cybersecurity-lab) edition="Cybersecurity Lab"; accent=ffb170 ;;
    *) printf 'No installer for this edition.\n' >&2; exit 2 ;;
esac
install -Dm0644 -- "$source_dir/gui/airootfs/$welcome" "$root/$welcome"
sed -i "s/%EDITION%/$edition/g; s/%ACCENT%/$accent/g" "$root/$welcome"
install -Dm0755 -- "$source_dir/gui/airootfs/usr/local/bin/visor-installer" "$root/usr/local/bin/visor-installer"
install -Dm0755 -- "$source_dir/core/install.py" "$root/usr/local/lib/visor/installer/install.py"
install -Dm0755 -- "$source_dir/target/finalize.py" "$root/usr/local/lib/visor/installer/finalize.py"

install -Dm0440 -- "$source_dir/live/10-visor-live" "$root/etc/sudoers.d/10-visor-live"
install -Dm0644 -- "$source_dir/live/mirrorlist" "$root/etc/pacman.d/mirrorlist"
install -Dm0644 -- "$source_dir/live/visor-live-pacman-keyring.service" \
    "$root/etc/systemd/system/visor-live-pacman-keyring.service"
mkdir -p -- "$root/etc/systemd/system/multi-user.target.wants"
ln -s -- ../visor-live-pacman-keyring.service \
    "$root/etc/systemd/system/multi-user.target.wants/visor-live-pacman-keyring.service"

cat >> "$profile/profiledef.sh" <<'EOF'

file_permissions+=(
    ["/etc/sudoers.d"]="0:0:750"
    ["/etc/sudoers.d/10-visor-live"]="0:0:440"
    ["/usr/local/bin/visor-installer"]="0:0:755"
    ["/usr/local/lib/visor/installer/install.py"]="0:0:755"
    ["/usr/local/lib/visor/installer/finalize.py"]="0:0:755"
)
EOF

# The installer needs the source mount to identify and protect the live device.
sed -i '/archisosearchuuid=/s/$/ copytoram=n cow_spacesize=50%/' \
    "$profile/efiboot/loader/entries/01-visor.conf" \
    "$profile/syslinux/syslinux.cfg"
