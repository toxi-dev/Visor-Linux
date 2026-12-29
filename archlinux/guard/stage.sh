#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 1 || $1 != /* || ! -d $1 || -L $1 || $1 -ef / ]]; then
    printf 'Usage: %s /absolute/path/to/airootfs\n' "$0" >&2
    exit 2
fi
root=$(realpath -e -- "$1")
source_dir=$(dirname -- "$(realpath -e -- "${BASH_SOURCE[0]}")")
for path in usr/local/bin usr/share/applications; do
    dest=$(realpath -m -- "$root/$path")
    [[ $dest == "$root/"* ]] || { printf 'Guard files would leave the image root.\n' >&2; exit 1; }
done
install -DTm0755 -- "$source_dir/visor-guard" "$root/usr/local/bin/visor-guard"
install -DTm0644 -- "$source_dir/visor-guard.desktop" "$root/usr/share/applications/visor-guard.desktop"
