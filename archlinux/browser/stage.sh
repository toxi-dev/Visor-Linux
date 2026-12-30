#!/usr/bin/env bash
set -euo pipefail
umask 022

if [[ $# -lt 2 || $# -gt 3 || $1 != /* || ! -d $1 || -L $1 || $1 -ef / ]]; then
    printf 'Usage: %s /absolute/path/to/airootfs download-cache [home|public]\n' "$0" >&2
    exit 2
fi

root=$(realpath -e -- "$1")
source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
edition=${3-public}
case "$edition" in
    home)
        version=0.9.2
        asset=Cyphra-Home-$version-linux-x64.tar.gz
        release=https://github.com/toxi-dev/Cyphra-Home/releases/download/v$version
        digest=08ea005e3a717eb64b0e1743828d767f9dec415c630e60dae9aaadb55b2bc58b
        desktop=org.cyphra.home.desktop
        ;;
    public)
        version=0.9.2
        asset=Cyphra-Public-$version-linux-x64.tar.gz
        release=https://github.com/toxi-dev/Cyphra/releases/download/v$version
        digest=ebf0f4a01c123864951fc72b0f94d083d27b0591e9f36b04caa8f69ae05a923c
        desktop=org.cyphra.browser.desktop
        ;;
    *) printf 'Unknown Cyphra edition: %s\n' "$edition" >&2; exit 2 ;;
esac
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
test -x "$application/runtime/librewolf-bin"
test -f "$application/$desktop"
grep -Fxq "CYPHRA_EDITION='$edition'" "$application/cyphra"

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
    "$application/$desktop" > "$scratch/$desktop"
install -Dm0644 -- "$scratch/$desktop" "$root/usr/share/applications/$desktop"
if [[ $edition == public ]]; then
    # Work uses a distinct Wayland app ID. Match it without a second menu item.
    install -Dm0644 -- "$source_dir/cyphra-public-work.desktop" \
        "$root/usr/share/applications/cyphra-public-work.desktop"
fi
sed "s/org\\.cyphra\\.browser\\.desktop/$desktop/g" "$source_dir/mimeapps.list" > "$scratch/mimeapps.list"
install -Dm0644 -- "$scratch/mimeapps.list" "$root/etc/xdg/mimeapps.list"
