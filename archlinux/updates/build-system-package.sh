#!/usr/bin/env bash
# Build the installed-system Visor tools as a native Arch package. No signing
# key is read by this script: the release signing step is deliberately separate.
set -euo pipefail
umask 022
if [[ $# != 2 || ! $1 =~ ^20[0-9]{2}\.[0-9]{2}\.[0-9]{2}\.[1-9][0-9]*$ || $2 != /* || ! -d $2 || -L $2 ]]; then
    echo "Usage: $0 YYYY.MM.DD.REVISION /absolute/existing-output-directory" >&2
    exit 2
fi
(( EUID != 0 )) || { echo "Build as an unprivileged user in Arch Linux." >&2; exit 1; }
command -v makepkg >/dev/null
command -v fakeroot >/dev/null
source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
version=$1
output=$(realpath -e -- "$2")
work=$(mktemp -d)
staged=
trap 'rm -rf -- "$work"; if [[ -n $staged ]]; then rm -f -- "$staged"; fi' EXIT
mkdir "$work/payload"
declare -A destinations=()
while read -r source target mode extra; do
    [[ -z $extra && $source =~ ^[a-zA-Z0-9_./-]+$ && $target =~ ^[a-zA-Z0-9_./-]+$ && $mode =~ ^0(644|755)$ ]]
    [[ $source != /* && $target != /* && $source != *..* && $target != *..* && ! -v destinations[$target] ]]
    [[ $(realpath -e -- "$source_dir/$source") == "$source_dir/$source" && -f $source_dir/$source ]]
    destinations[$target]=1
    install -Dm"$mode" -- "$source_dir/$source" "$work/payload/$target"
done < "$source_dir/updates/system-package-files.txt"
[[ ${#destinations[@]} -eq 14 ]]
install -dm755 "$work/payload/usr/share/visor"
printf '%s\n' "$version-1" > "$work/payload/usr/share/visor/system-tools-version"
# Fixed metadata and path ordering; no live image, secrets or machine config.
export SOURCE_DATE_EPOCH=${SOURCE_DATE_EPOCH:-$(date -u -d "${version:0:4}-${version:5:2}-${version:8:2} 00:00:00" +%s)}
[[ $SOURCE_DATE_EPOCH =~ ^[0-9]+$ && $SOURCE_DATE_EPOCH -gt 0 ]]
(cd "$work"; tar --sort=name --mtime="@$SOURCE_DATE_EPOCH" --owner=0 --group=0 --numeric-owner -czf payload.tar.gz payload)
sum=$(sha256sum "$work/payload.tar.gz" | cut -d' ' -f1)
cat > "$work/PKGBUILD" <<EOF
pkgname=visor-system-tools
pkgver=$version
pkgrel=1
pkgdesc='Visor Linux installed-system maintenance and Secure Boot tools'
arch=('any')
url='https://github.com/toxi-dev/Visor-Linux'
license=('custom:Visor Linux')
depends=('python' 'pacman-contrib' 'sudo' 'util-linux' 'openssl' 'curl' 'kdialog')
optdepends=('systemd-ukify: managed Secure Boot' 'sbsigntools: managed Secure Boot')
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
package="$work/visor-system-tools-$version-1-any.pkg.tar.zst"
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

