#!/bin/bash
# Offline test only. Read-only /source updates directory and /packages.
set -euo pipefail
test -f /.dockerenv
test "$(ls /sys/class/net)" = lo
if (( EUID == 0 )); then
    work=$(mktemp -d)
    install -d "$work/src"
    for file in maintenance-kit.py stage-signed-repository.sh audit-preview.py enrollment.py release-pin.py 03-visor-release.hook test-maintenance-kit.sh; do
        install -m755 "/source/$file" "$work/src/"
    done
    cp /packages/visor-{system-tools,desktop-home}-2027.01.01.2-1-any.pkg.tar.zst "$work/"
    chown -R builder:builder "$work"
    exec runuser -u builder -- "$work/src/test-maintenance-kit.sh" "$work"
fi
cd "$1"
export GNUPGHOME="$PWD/gnupg"
install -dm700 "$GNUPGHOME"
gpg --batch --pinentry-mode loopback --passphrase '' --quick-generate-key 'Offline fixture <kit@visor.invalid>' ed25519 cert 1d
pin=$(gpg --with-colons --list-secret-keys | awk -F: '$1=="fpr"{print $10;exit}')
gpg --batch --pinentry-mode loopback --passphrase '' --quick-add-key "$pin" ed25519 sign 1d
gpg --export "$pin" > provisioned.gpg
source_commit=bcc0297417830bd2d076b87d861d94cea868aa4e
src/stage-signed-repository.sh "$pin" "$source_commit" "$PWD/repo" "$PWD"/*.pkg.tar.zst
endpoint=https://toxi-dev.github.io/Visor-Linux/repo/x86_64
common=(--commit "$source_commit" --version 2027.01.01.2-1 --fingerprint "$pin"
        --keyring "$PWD/provisioned.gpg" --kit "$PWD/kit" --url "$endpoint")
src/maintenance-kit.py stage "${common[@]}" --source "$PWD/repo"
verify() { src/maintenance-kit.py verify "${common[@]}" "$@"; }
reject() { if "$@" > failure.log 2>&1; then exit 1; fi; grep -q 'Maintenance kit refused' failure.log; }
verify
reject verify --url https://other.github.io/Visor-Linux/repo/x86_64
reject verify --fingerprint 0000000000000000000000000000000000000000
reject verify --version 2027.01.01.3-1
reject verify --keyring "$PWD/kit/visor-release-key.asc"
reject src/maintenance-kit.py stage "${common[@]}" --source "$PWD/repo"
for name in maintenance-kit.py maintenance.json enrollment.py visor.db visor-system-tools-2027.01.01.2-1-any.pkg.tar.zst; do
    cp "kit/$name" saved
    printf changed >> "kit/$name"
    reject verify
    mv saved "kit/$name"
done
mv kit/audit-preview.py saved
ln -s "$PWD/saved" kit/audit-preview.py
reject verify
unlink kit/audit-preview.py
mv saved kit/audit-preview.py
verify
echo KIT_NEGATIVES_PASSED
