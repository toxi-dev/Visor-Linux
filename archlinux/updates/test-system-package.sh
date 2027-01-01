#!/usr/bin/env bash
# THIS IS A DISPOSABLE CONTAINER QUALIFICATION ONLY.
# Run in a fresh Arch container with --network none and read-only /packages.
set -euo pipefail
export LC_ALL=C
[[ $# == 2 && $1 == /packages/* && $2 == /packages/* && -f $1 && -f $2 ]]
[[ -f /.dockerenv && $(findmnt -no FSTYPE /) == overlay ]] || { echo "Refusing to run outside disposable Docker root"; exit 1; }
[[ $(ls /sys/class/net | tr '\n' ' ') == "lo " ]] || { echo "Refusing network-enabled test"; exit 1; }
[[ ! -e /usr/local/bin/visor-update && ! -e /etc/visor/secure-boot-auto.json ]]
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cp "$1" "$2" "$work/"
a="$work/${1##*/}"; b="$work/${2##*/}"
[[ "$a" != "$b" ]]
export GNUPGHOME="$work/gnupg"
install -dm700 "$GNUPGHOME"
gpg --batch --pinentry-mode loopback --passphrase '' --quick-generate-key 'Visor ephemeral package test <test@visor.invalid>' ed25519 sign 1d
fp=$(gpg --batch --with-colons --list-secret-keys | awk -F: '$1=="fpr"{print $10;exit}')
[[ $fp =~ ^[A-F0-9]{40}$ ]]
gpg --batch --export "$fp" > "$work/pub.gpg"
pacman-key --init
# Enable trusted packages AND databases in this disposable lab. Never use
# the optional default for local files.
cat > "$work/pacman.conf" <<EOF
[options]
Architecture = auto
SigLevel = Required TrustedOnly
LocalFileSigLevel = Required TrustedOnly
EOF
# The base test container lacks desktop dependencies. -dd is ONLY for
# testing native package ownership/signature handling in this container.
# Actual installed Visor must use the normal dependency-resolved transaction.
pm() { pacman --config "$work/pacman.conf" --noconfirm "$@"; }
reject() {
    local label=$1 pattern=$2; shift 2
    if "$@" > "$work/rejected.log" 2>&1; then cat "$work/rejected.log"; echo "FAIL $label"; exit 1; fi
    grep -Eiq "$pattern" "$work/rejected.log" || { cat "$work/rejected.log"; exit 1; }
    echo "PASS $label"
}
reject 'unsigned local package refused' 'missing required signature|signature.*missing|signature' pm -Udd "$a"
gpg --batch --detach-sign "$a"
gpg --batch --detach-sign "$b"
pacman-key --add "$work/pub.gpg"
reject 'untrusted release key refused' 'unknown trust|not trusted|signature' pm -Udd "$a"
pacman-key --lsign-key "$fp"
# Create a single pre-existing unowned preview file. Native pacman refuses
# to overwrite it until the exact path is explicitly authorized.
install -dm755 /usr/local/bin
printf 'legacy preview fixture\n' > /usr/local/bin/visor-update
reject 'unowned preview conflict refused' 'exists in filesystem|conflicting files' pm -Udd "$a"
mkdir "$work/backup"
cp /usr/local/bin/visor-update "$work/backup/visor-update"
pm -Udd --overwrite usr/local/bin/visor-update "$a"
[[ $(cat "$work/backup/visor-update") == 'legacy preview fixture' ]]
pacman -Qo /usr/local/bin/visor-update /etc/pacman.d/hooks/04-visor-secure-update.hook
[[ $(pacman -Q visor-system-tools | awk '{print $2}') == 2027.01.01.1-1 ]]
echo 'PASS exact migration and package ownership'
mkdir "$work/repo"
cp "$b" "$b.sig" "$work/repo/"
repo-add -s -k "$fp" "$work/repo/visor.db.tar.gz" "$work/repo/${b##*/}"
[[ -e $work/repo/visor.db.sig ]]
cat >> "$work/pacman.conf" <<EOF
[visor]
SigLevel = Required TrustedOnly
Server = file://$work/repo
EOF
# An independently signed repo database and package support native upgrade.
pm -Syu -dd
[[ $(pacman -Q visor-system-tools | awk '{print $2}') == 2027.01.01.2-1 ]]
[[ $(cat /usr/share/visor/system-tools-version) == 2027.01.01.2-1 ]]
pacman -Qkk visor-system-tools
[[ $(sha256sum /usr/local/bin/visor-update | cut -d" " -f1) == $(bsdtar -xOf "$b" usr/local/bin/visor-update | sha256sum | cut -d" " -f1) ]]
echo 'PASS native signed repository update and file integrity'
mkdir "$work/tampered"
cp "$b" "$b.sig" "$work/tampered/"
printf 'modified\n' >> "$work/tampered/${b##*/}"
reject 'modified signed package refused' 'invalid|corrupt|signature' pm -Udd "$work/tampered/${b##*/}"
[[ $(pacman -Q visor-system-tools | awk '{print $2}') == 2027.01.01.2-1 ]]
echo 'PASS installed version unchanged after tampering'
echo 'PASS package qualification complete'

