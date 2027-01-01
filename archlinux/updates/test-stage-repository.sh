#!/usr/bin/env bash
# Run only in a disposable, network-disabled Arch VM/container with package dependencies.
set -euo pipefail
export LC_ALL=C
[[ -f /.dockerenv && $(ls /sys/class/net | tr '\n' ' ') == "lo " && $# == 2 ]]
tool=$1; package=$2
[[ $tool == /* && $package == /* && -f $tool && -f $package ]]
test ! -e /usr/local/bin/visor-update
w=$(mktemp -d)
trap 'rm -rf -- "$w"' EXIT
chown builder:builder "$w"
chmod 755 "$w"
r() { runuser -u builder -- env GNUPGHOME="$w/gnupg" "$@"; }
r mkdir -m700 "$w/gnupg"
r gpg --batch --pinentry-mode loopback --passphrase '' --quick-generate-key 'Visor ephemeral staging <test@visor.invalid>' ed25519 sign 1d
fp=$(r gpg --with-colons --list-secret-keys | awk -F: '$1=="fpr"{print $10;exit}')
commit=8650db2726aea34409d8e5f2bbff0a538b0eeb1d
if r "$tool" "$fp" "$commit" "$w/duplicate" "$package" "$package" > "$w/duplicate.log" 2>&1; then exit 1; fi
grep -q "duplicate filename" "$w/duplicate.log"
test ! -e "$w/duplicate"
echo PASS_DUPLICATE_REJECTED
if r "$tool" 0000000000000000000000000000000000000000 "$commit" "$w/wrong-key" "$package" > "$w/wrong-key.log" 2>&1; then exit 1; fi
grep -q "selected signing primary key" "$w/wrong-key.log"
test ! -e "$w/wrong-key"
echo PASS_WRONG_KEY_REJECTED
r "$tool" "$fp" "$commit" "$w/release" "$package"
test -z "$(find "$w/release" -type l -print)"
if r "$tool" "$fp" "$commit" "$w/release" "$package" > "$w/existing.log" 2>&1; then exit 1; fi
grep -q "output must be a new absolute directory" "$w/existing.log"
echo PASS_EXISTING_OUTPUT_REJECTED
python3 - "$w/release" "$fp" "$commit" <<'PY'
import json,pathlib,sys,hashlib
d=pathlib.Path(sys.argv[1]); m=json.loads((d/"release-manifest.json").read_text())
assert m["signing_primary_fingerprint"]==sys.argv[2] and m["source_commit"]==sys.argv[3]
assert len(m["packages"])==1
for n,x in m["artifacts"].items():
 assert (d/n).stat().st_size==x["size"] and hashlib.sha256((d/n).read_bytes()).hexdigest()==x["sha256"]
assert set(p.name for p in d.iterdir())==set(m["artifacts"])|{"release-manifest.json","release-manifest.json.sig"}
print("PASS_MANIFEST_SCOPE_AND_HASHES")
PY
r gpg --verify "$w/release/release-manifest.json.sig" "$w/release/release-manifest.json"
pacman-key --init
pacman-key --add "$w/release/visor-release-key.asc"
pacman-key --lsign-key "$fp"
cat > "$w/pacman.conf" <<CONF
[options]
Architecture = auto
SigLevel = Required TrustedOnly
LocalFileSigLevel = Required TrustedOnly

[visor]
SigLevel = Required TrustedOnly
Server = file://$w/release
CONF
pacman --config "$w/pacman.conf" -Sy --noconfirm visor-system-tools
pacman -Qkk visor-system-tools
echo PASS_PACMAN_INSTALL_VERIFIED
cp "$w/release/visor.db" "$w/tampered"
printf 'tamper\n' >> "$w/tampered"
if r gpg --verify "$w/release/visor.db.sig" "$w/tampered"; then exit 1; fi
echo PASS_TAMPER_REJECTED
echo STAGING_QUALIFIED
