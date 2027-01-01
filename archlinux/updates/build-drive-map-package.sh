#!/usr/bin/env bash
# Build the independent optional Drive Map feature without changing legacy enrollment.
set -euo pipefail
umask 022
[[ $# == 2 && $1 =~ ^20[0-9]{2}\.[0-9]{2}\.[0-9]{2}\.[1-9][0-9]*$ && $2 == /* && -d $2 && ! -L $2 ]] || {
    echo 'Usage: build-drive-map-package.sh YYYY.MM.DD.REVISION /absolute/existing-output-directory' >&2; exit 2; }
(( EUID != 0 )) || { echo 'Build as an unprivileged user.' >&2; exit 1; }
command -v makepkg >/dev/null
command -v fakeroot >/dev/null
source=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
version=$1
output=$(realpath -e -- "$2")
# Use an explicitly unoccupied, stable workspace in isolated reproducibility
# builds. Never reuse an existing directory or follow a symlink.
if [[ -n ${VISOR_REPRO_BUILD_DIR:-} ]]; then
    work=$VISOR_REPRO_BUILD_DIR
    [[ $work == /* && $work != / && ! -e $work && ! -L $work ]]
    parent=$(dirname -- "$work")
    [[ $(realpath -e -- "$parent") == "$parent" && -d $parent ]]
    mkdir -m700 -- "$work"
else
    work=$(mktemp -d)
fi
temporary=
trap 'rm -rf -- "$work"; if [[ -n $temporary ]]; then rm -f -- "$temporary"; fi' EXIT
install -Dm755 "$source/visor-drive-map" "$work/payload/usr/local/bin/visor-drive-map"
install -Dm644 "$source/visor-drive-map.desktop" "$work/payload/usr/share/applications/visor-drive-map.desktop"
export SOURCE_DATE_EPOCH=$(date -u -d "${version:0:4}-${version:5:2}-${version:8:2} 00:00:00" +%s)
(cd "$work"; tar --sort=name --mtime="@$SOURCE_DATE_EPOCH" --owner=0 --group=0 --numeric-owner -czf payload.tar.gz payload)
sum=$(sha256sum "$work/payload.tar.gz" | cut -d' ' -f1)
cat > "$work/PKGBUILD" <<EOF
pkgname=visor-drive-map
pkgver=$version
pkgrel=1
pkgdesc='Read-only Visor storage and boot partition map'
arch=('any')
url='https://github.com/toxi-dev/Visor-Linux'
license=('custom:Visor Linux')
depends=('python' 'util-linux' 'konsole')
source=('payload.tar.gz')
sha256sums=('$sum')
options=('!strip' '!debug')
package() {
    cp -a -- "\$srcdir/payload/." "\$pkgdir/"
}
EOF
cd "$work"
PKGDEST="$work" makepkg --nodeps --noconfirm --cleanbuild --clean
package="$work/visor-drive-map-$version-1-any.pkg.tar.zst"
[[ -s $package ]]
target="$output/${package##*/}"
[[ ! -e $target && ! -L $target ]]
temporary=$(mktemp -- "$output/.visor-drive-map.XXXXXX")
cp -- "$package" "$temporary"
chmod 644 "$temporary"
[[ $(sha256sum "$package" | cut -d' ' -f1) == $(sha256sum "$temporary" | cut -d' ' -f1) ]]
ln -- "$temporary" "$target"
rm -- "$temporary"; temporary=
printf '%s\n' "$target"
