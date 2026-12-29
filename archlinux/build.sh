#!/usr/bin/env bash
set -euo pipefail
umask 022

if (( $# != 2 )); then
    printf 'Usage: %s <home|usb|usb-lab|cybersecurity|cybersecurity-lab> <output-directory>\n' "$0" >&2
    exit 2
fi

if (( EUID != 0 )) || ! command -v mkarchiso >/dev/null; then
    printf 'Run as root with archiso installed in an Arch Linux build environment.\n' >&2
    exit 1
fi

source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
mkdir -p -- "$2"
output=$(realpath -- "$2")
job=$(mktemp -d -- "$output/.visor-build.XXXXXX")
printf 'Visor build directory: %s\n' "$job"

"$source_dir/prepare-profile.sh" "$1" "$job/profile"
flock /run/lock/visor-archiso.lock \
    mkarchiso -v -r -w "$job/work" -o "$job/iso" "$job/profile"

images=("$job/iso/"*.iso)
if (( ${#images[@]} != 1 )) || [[ ! -s "${images[0]}" ]]; then
    printf 'Expected one ISO in %s\n' "$job/iso" >&2
    exit 1
fi

iso=${images[0]##*/}
(
    cd -- "$job/iso"
    sha256sum -- "$iso" | tee "$iso.sha256"
)
"$source_dir/tests/check-iso.sh" "$1" "${images[0]}"

# Expose the image only after its checksum and boot files have been verified.
# A second build in the same minute must never replace a previous result.
ln -T -- "$job/iso/$iso.sha256" "$output/$iso.sha256"
if ! ln -T -- "${images[0]}" "$output/$iso"; then
    rm -- "$output/$iso.sha256"
    exit 1
fi
rm -r -- "$job"
