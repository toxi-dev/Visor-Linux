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
for file in usr/local/bin/visor-update usr/share/applications/visor-update.desktop; do
    target="$root/$file"
    [[ $(realpath -m -- "$target") == "$target" ]] || {
        printf 'Unexpected link in update path: %s\n' "$target" >&2
        exit 1
    }
    mode=0755
    if [[ $file == *.desktop ]]; then mode=0644; fi
    install -Dm"$mode" -T -- "$source_dir/${file##*/}" "$target"
done
