#!/usr/bin/env bash
set -euo pipefail
umask 022

if [[ $# != 2 || $1 != /* || ! -d $1 || -L $1 || $1 -ef / ]]; then
    printf 'Usage: %s /absolute/path/to/airootfs download-cache\n' "$0" >&2
    exit 2
fi

root=$(realpath -e -- "$1")
source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
version=0.8.9
asset=Cyphra-Public-$version-linux-x64.tar.gz
release=https://github.com/toxi-dev/Cyphra/releases/download/v$version
digest=9eecaa5ebb8c3c267085c97c6fa0b3497053deda29affd84fb55b41a132b1706
mkdir -p -- "$2"
cache=$(realpath -e -- "$2")

scratch=$(mktemp -d)
cache_partial=
cleanup() {
    rm -rf -- "$scratch"
    if [[ -n "$cache_partial" ]]; then
        rm -f -- "$cache_partial"
    fi
}
trap cleanup EXIT

if [[ -f "$cache/$asset" ]]; then
    cp -- "$cache/$asset" "$scratch/$asset"
else
    curl --fail --silent --show-error --location --proto '=https' --retry 2 \
        --connect-timeout 15 --max-time 300 --output "$scratch/$asset" "$release/$asset"
fi

(
    cd -- "$scratch"
    printf '%s  %s\n' "$digest" "$asset" | sha256sum --check --status
) || { printf 'Cyphra release checksum failed for %s\n' "$asset" >&2; exit 1; }

if [[ ! -e "$cache/$asset" ]]; then
    cache_partial=$(mktemp -- "$cache/.${asset}.XXXXXX")
    install -m 0644 -- "$scratch/$asset" "$cache_partial"
    mv -T -- "$cache_partial" "$cache/$asset"
    cache_partial=
fi

# The digest pins a release containing a single directory of ordinary files.
tar --extract --gzip --no-same-owner --no-same-permissions \
    --file "$scratch/$asset" --directory "$scratch"
application=$scratch/Cyphra
test -x "$application/cyphra"
test -x "$application/runtime/librewolf"

for path in opt usr/bin usr/share/applications usr/share/icons/hicolor/512x512/apps etc/xdg; do
    destination=$(realpath -m -- "$root/$path")
    if [[ "$destination" != "$root/"* ]]; then
        printf 'Cyphra destination leaves the image root: %s\n' "$path" >&2
        exit 1
    fi
done

mkdir -p -- "$root/opt"
mkdir -- "$root/opt/Cyphra"
cp -a -- "$application/." "$root/opt/Cyphra/"
install -Dm0755 -- "$source_dir/cyphra" "$root/usr/bin/cyphra"
install -Dm0644 -- "$application/cyphra.png" "$root/usr/share/icons/hicolor/512x512/apps/cyphra.png"
# The upstream launcher accepts HTTP(S) addresses, so leave local HTML with its existing handler.
sed -e 's|^Exec=cyphra|Exec=/usr/bin/cyphra|' -e '/^MimeType=/s/text\/html;//' \
    "$application/org.cyphra.browser.desktop" > "$scratch/org.cyphra.browser.desktop"
install -Dm0644 -- "$scratch/org.cyphra.browser.desktop" \
    "$root/usr/share/applications/org.cyphra.browser.desktop"
# Work uses a distinct Wayland app ID. Match it without a second menu item.
install -Dm0644 -- "$source_dir/cyphra-public-work.desktop" \
    "$root/usr/share/applications/cyphra-public-work.desktop"
install -Dm0644 -- "$source_dir/mimeapps.list" "$root/etc/xdg/mimeapps.list"
