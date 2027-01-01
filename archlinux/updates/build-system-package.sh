#!/usr/bin/env bash
# Build the installed-system Visor tools as a native Arch package. No signing
# key is read by this script: the release signing step is deliberately separate.
set -euo pipefail
umask 022
if [[ ( $# != 2 && $# != 3 ) || ! $1 =~ ^20[0-9]{2}\.[0-9]{2}\.[0-9]{2}\.[1-9][0-9]*$ || $2 != /* || ! -d $2 || -L $2 ]]; then
    echo "Usage: $0 YYYY.MM.DD.REVISION /absolute/existing-output-directory [home|cybersecurity|cybersecurity-lab]" >&2
    exit 2
fi
(( EUID != 0 )) || { echo "Build as an unprivileged user in Arch Linux." >&2; exit 1; }
command -v makepkg >/dev/null
command -v fakeroot >/dev/null
source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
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
staged=
trap 'rm -rf -- "$work"; if [[ -n $staged ]]; then rm -f -- "$staged"; fi' EXIT
mkdir "$work/payload"
name=visor-system-tools
description='Visor Linux installed-system maintenance and Secure Boot tools'
depends='python pacman-contrib sudo util-linux openssl curl kdialog'
optional="'systemd-ukify: managed Secure Boot' 'sbsigntools: managed Secure Boot'"
marker=system-tools-version
manifest="$source_dir/updates/system-package-files.txt"
count=14
origin=$source_dir
if (( $# == 3 )); then
    case "$3" in
        home|cybersecurity|cybersecurity-lab) ;;
        *) echo "Expected an installable Visor edition." >&2; exit 2 ;;
    esac
    name="visor-desktop-$3"
    description="Visor Linux $3 desktop applications and artwork"
    depends='visor-system-tools python qt6-declarative kdialog konsole'
    optional=
    marker=desktop-version
    origin="$work/desktop"
    install -dm755 "$origin/etc"
    printf 'VARIANT_ID=%s\n' "$3" > "$origin/etc/os-release"
    "$source_dir/desktop/stage.sh" "$origin"
    # Consume only reviewed files from the same edition renderer used by the ISO.
    manifest="$work/desktop-files.txt"
    awk 'NF != 2 {exit 1} {print $1, $1, $2}' "$source_dir/updates/desktop-package-files.txt" > "$manifest"
    count=19
fi
declare -A destinations=()
while read -r source target mode extra; do
    [[ -z $extra && $source =~ ^[a-zA-Z0-9_./-]+$ && $target =~ ^[a-zA-Z0-9_./-]+$ && $mode =~ ^0(644|755)$ ]]
    [[ $source != /* && $target != /* && $source != *..* && $target != *..* && ! -v destinations[$target] ]]
    [[ $(realpath -e -- "$origin/$source") == "$origin/$source" && -f $origin/$source ]]
    destinations[$target]=1
    install -Dm"$mode" -- "$origin/$source" "$work/payload/$target"
done < "$manifest"
[[ ${#destinations[@]} -eq $count ]]
install -dm755 "$work/payload/usr/share/visor"
printf '%s\n' "$version-1" > "$work/payload/usr/share/visor/$marker"
# Fixed metadata and path ordering; no live image, secrets or machine config.
export SOURCE_DATE_EPOCH=${SOURCE_DATE_EPOCH:-$(date -u -d "${version:0:4}-${version:5:2}-${version:8:2} 00:00:00" +%s)}
[[ $SOURCE_DATE_EPOCH =~ ^[0-9]+$ && $SOURCE_DATE_EPOCH -gt 0 ]]
(cd "$work"; tar --sort=name --mtime="@$SOURCE_DATE_EPOCH" --owner=0 --group=0 --numeric-owner -czf payload.tar.gz payload)
sum=$(sha256sum "$work/payload.tar.gz" | cut -d' ' -f1)
cat > "$work/PKGBUILD" <<EOF
pkgname=$name
pkgver=$version
pkgrel=1
pkgdesc='$description'
arch=('any')
url='https://github.com/toxi-dev/Visor-Linux'
license=('custom:Visor Linux')
depends=($depends)
optdepends=($optional)
source=('payload.tar.gz')
sha256sums=('$sum')
options=('!strip' '!debug')
package() {
    cp -a -- "\$srcdir/payload/." "\$pkgdir/"
}
EOF
# Resolve the literal variables from the unquoted heredoc without evaluating them.
cd "$work"
PKGDEST="$work" makepkg --nodeps --noconfirm --cleanbuild --clean
package="$work/$name-$version-1-any.pkg.tar.zst"
[[ -s $package ]]
target="$output/${package##*/}"
[[ ! -e $target && ! -L $target ]]
staged=$(mktemp -- "$output/.visor-package.XXXXXX")
cp -- "$package" "$staged"
chmod 0644 "$staged"
[[ $(sha256sum "$package" | cut -d" " -f1) == $(sha256sum "$staged" | cut -d" " -f1) ]]
ln -- "$staged" "$target"
rm -- "$staged"; staged=
printf '%s\n' "$target"

