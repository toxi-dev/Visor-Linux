#!/bin/bash
# Destructive disposable offline Arch container test. Run with read-only
# /packages and /source mounts containing the builds and updates/ respectively.
set -euo pipefail
export LC_ALL=C
[[ -f /.dockerenv && $(findmnt -no FSTYPE /) == overlay && $(ls /sys/class/net) == lo ]]
[[ ! -e /usr/local/bin/visor-update && ! -e /etc/visor/release.pin ]]
for dir in /packages /source; do
    [[ $(findmnt -no OPTIONS --mountpoint "$dir" | cut -d, -f1) == ro ]]
done
work=$(mktemp -d)
export GNUPGHOME="$work/gnupg"
install -dm700 "$GNUPGHOME"
install -dm755 /opt/pin-lab /etc/visor
pacman-key --init
for who in intended other; do
    gpg --batch --pinentry-mode loopback --passphrase '' --quick-generate-key \
        "Disposable $who <$who@visor.invalid>" ed25519 sign 1d
    fp=$(gpg --with-colons --list-secret-keys "$who@visor.invalid" | awk -F: '$1=="fpr"{print $10;exit}')
    [[ $fp =~ ^[0-9A-F]{40}$ ]]
    echo "$fp" > "$work/$who"
    gpg --export "$fp" > "$work/$who.gpg"
    pacman-key --add "$work/$who.gpg"
    pacman-key --lsign-key "$fp"
done
# Deliberately include BOTH public keys so failure tests the exact primary pin.
gpg --export > /etc/visor/release.gpg
install -m600 "$work/intended" /etc/visor/release.pin
chmod 600 /etc/visor/release.gpg
cd /opt/pin-lab
cat > /etc/pacman.conf <<'CONF'
[options]
Architecture = auto
SigLevel = Required TrustedOnly
LocalFileSigLevel = Required TrustedOnly
[visor]
SigLevel = Required TrustedOnly
Server = file:///opt/pin-lab
CONF
initial=visor-system-tools-2027.01.01.2-1-any.pkg.tar.zst
update=visor-system-tools-2027.01.01.3-1-any.pkg.tar.zst
for pkg in "$initial" "$update"; do
    cp "/packages/$pkg" .
    gpg --batch --local-user "$(cat "$work/intended")" --detach-sign "$pkg"
done
pacman -U --noconfirm "$initial"
install -Dm644 /source/release-pin.py /usr/local/lib/visor/release-pin.py
install -Dm644 /source/03-visor-release.hook /etc/pacman.d/hooks/03-visor-release.hook
repo-add -s -k "$(cat "$work/other")" visor.db.tar.gz "$update"
if pacman -Syu --noconfirm > "$work/negative" 2>&1; then exit 1; fi
grep -F 'Unexpected Visor release signature' "$work/negative" || { tail -15 "$work/negative"; exit 1; }
test "$(pacman -Q visor-system-tools)" = 'visor-system-tools 2027.01.01.2-1'
echo PASS_OTHER_TRUSTED_PRIMARY_REJECTED
gpg --batch --yes --local-user "$(cat "$work/intended")" --detach-sign visor.db.tar.gz
pacman -Syyu --noconfirm
test "$(pacman -Q visor-system-tools)" = 'visor-system-tools 2027.01.01.3-1'
pacman -Qkk visor-system-tools
echo PASS_PINNED_DATABASE_UPGRADE
