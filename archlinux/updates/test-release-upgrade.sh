#!/bin/bash
set -euo pipefail
export LC_ALL=C
# Use only in a disposable Arch container with two test builds mounted read-only.
test -f /.dockerenv
test "$(findmnt -no FSTYPE /)" = overlay
test ! -e /usr/local/bin/visor-update
test ! -e /etc/visor/secure-boot-auto.json
test "$(findmnt -no OPTIONS --mountpoint /packages | cut -d, -f1)" = ro
test "$(ls /sys/class/net | tr '\n' ' ')" = "lo "
w=$(mktemp -d)
trap 'rm -rf -- "$w"' EXIT
repo=/opt/visor-fixture-repo
install -dm755 "$repo/visor" "$repo/arch"
cp /packages/visor-system-tools-2027.01.01.2-1-any.pkg.tar.zst "$w/"
cp /packages/visor-system-tools-2027.01.01.3-1-any.pkg.tar.zst "$repo/visor/"
case "${1:-}" in
    "") ;;
    home|cybersecurity|cybersecurity-lab)
        cp "/packages/visor-desktop-$1-2027.01.01.2-1-any.pkg.tar.zst" "$w/"
        cp /packages/visor-desktop-*-2027.01.01.3-1-any.pkg.tar.zst "$repo/visor/"
        printf 'ID=visor\nVARIANT_ID=%s\n' "$1" > /etc/os-release ;;
    *) exit 2 ;;
esac
for ver in 1 2; do
 d="/tmp/arch-fixture-$ver"
 install -dm755 -o builder -g builder "$d"
 cat > "$d/PKGBUILD" <<EOF
pkgname=visor-test-arch-package
pkgver=$ver
pkgrel=1
pkgdesc='Disposable independent package fixture'
arch=('any')
license=('custom:Test')
options=('!debug' '!strip')
package() {
 install -dm755 "\$pkgdir/usr/share/visor-test-fixture"
 echo "$ver" > "\$pkgdir/usr/share/visor-test-fixture/version"
}
EOF
 chown builder:builder "$d/PKGBUILD"
 runuser -u builder -- bash -c "cd '$d'; makepkg --nodeps --noconfirm --clean"
done
cp /tmp/arch-fixture-1/*.pkg.tar.zst "$w/"
cp /tmp/arch-fixture-2/*.pkg.tar.zst "$repo/arch/"
export GNUPGHOME="$w/gnupg"
install -dm700 "$GNUPGHOME"
gpg --batch --pinentry-mode loopback --passphrase '' --quick-generate-key 'Visor ephemeral dual-repository test <test@visor.invalid>' ed25519 sign 1d
fp=$(gpg --batch --with-colons --list-secret-keys | awk -F: '$1=="fpr"{print $10;exit}')
gpg --batch --export "$fp" > "$w/pub.gpg"
for p in "$w/"*.pkg.tar.zst "$repo/"*/*.pkg.tar.zst; do gpg --batch --detach-sign "$p"; done
pacman-key --init
pacman-key --add "$w/pub.gpg"
pacman-key --lsign-key "$fp"
cat > /etc/pacman.conf <<CONF
[options]
Architecture = auto
SigLevel = Required TrustedOnly
LocalFileSigLevel = Required TrustedOnly

[arch-fixture]
SigLevel = Required TrustedOnly
Server = file://$repo/arch

[visor]
SigLevel = Required TrustedOnly
Server = file://$repo/visor
CONF
repo-add -s -k "$fp" "$repo/visor/visor.db.tar.gz" "$repo/visor/"*.pkg.tar.zst
repo-add -s -k "$fp" "$repo/arch/arch-fixture.db.tar.gz" "$repo/arch/"*.pkg.tar.zst
chmod -R a+rX "$repo"
if [[ ${2:-} == enroll ]]; then
    test "$1" = home
    pacman -U --noconfirm "$w/visor-test-arch-package-1-1-any.pkg.tar.zst"
    cp -R /fixture/usr/. /usr/
    cp -R /fixture/etc/. /etc/
    printf 'ID=visor\nVARIANT_ID=home\n' > /etc/os-release
    cd "$w"
    sha256sum visor-system-tools-*.pkg.tar.zst visor-desktop-home-*.pkg.tar.zst > SHA256SUMS
    gpg --batch --detach-sign SHA256SUMS
    python3 -IB /qualification/qualify-enrollment.py "$fp"
else
    pacman -U --noconfirm "$w/"*.pkg.tar.zst
fi
test "$(pacman -Q visor-system-tools | awk '{print $2}')" = 2027.01.01.2-1
test "$(pacman -Q visor-test-arch-package | awk '{print $2}')" = 1-1
runuser -u builder -- /usr/local/bin/visor-update --release | grep -F 'release 2027.01.01.2'
if [[ -n ${1:-} ]]; then
    runuser -u builder -- /usr/local/bin/visor-update --release | grep -F "desktop $1 · release 2027.01.01.2"
fi
cp /etc/pacman.conf "$w/original.conf"
for weak in DatabaseOptional DatabaseNever DatabaseTrustAll; do
    sed "/^\[visor\]/,\$ s/^SigLevel = Required TrustedOnly$/& $weak/" "$w/original.conf" > /etc/pacman.conf
    if runuser -u builder -- /usr/local/bin/visor-update --check >"$w/error" 2>&1; then exit 1; fi
    grep -F 'Configure [visor]' "$w/error"
    python3 -IB - <<'PYTEST'
import runpy
try:
    runpy.run_path("/usr/local/bin/visor-secure-update")["package_policy"]()
except ValueError as exc:
    assert "Configure [visor]" in str(exc)
else:
    raise AssertionError("Secure updater accepted weak policy")
PYTEST
done
cp "$w/original.conf" /etc/pacman.conf
python3 -IB -c 'import runpy; runpy.run_path("/usr/local/bin/visor-secure-update")["package_policy"]()'
echo 'PASS optional, disabled and untrusted Visor database policies rejected'
runuser -u builder -- /usr/local/bin/visor-update --check | tee "$w/check.log"
grep -E 'visor-system-tools.*2027.01.01.2-1.*2027.01.01.3-1' "$w/check.log"
grep -E 'visor-test-arch-package.*1-1.*2-1' "$w/check.log"
test "$(pacman -Q visor-system-tools | awk '{print $2}')" = 2027.01.01.2-1
test "$(pacman -Q visor-test-arch-package | awk '{print $2}')" = 1-1
echo 'PASS actual visor-update check discovered both updates, no mutation'
# In this disposable fixture ONLY, grant builder passwordless pacman so the real interactive command can be tested.
printf '%s\n' 'builder ALL=(root) NOPASSWD: /usr/bin/pacman -Syu' > /etc/sudoers.d/visor-test
chmod 440 /etc/sudoers.d/visor-test
visudo -c
python3 - <<'PY'
import os,pty,subprocess,select,time,re,errno
master,slave=pty.openpty()
p=subprocess.Popen(["runuser","-u","builder","--","/usr/local/bin/visor-update"],stdin=slave,stdout=slave,stderr=slave,start_new_session=True)
os.close(slave)
end=time.monotonic()+80
seen=set();buf=b""
try:
 while time.monotonic()<end:
  rd,_,_=select.select([master],[],[],.5)
  if rd:
   try: data=os.read(master,65536)
   except OSError as e:
    if e.errno==errno.EIO: break
    raise
   if not data:break
   os.write(1,data);buf+=data
   for prompt in (b"Continue to pacman? [y/N]",b"Proceed with installation? [Y/n]"):
    if prompt in buf and prompt not in seen:
     seen.add(prompt);os.write(master,b"y\n")
  if p.poll() is not None and not rd:break
 assert p.wait(timeout=5)==0,p.returncode
 assert len(seen)==2,seen
finally:
 if p.poll() is None:p.terminate()
 os.close(master)
PY
test "$(pacman -Q visor-system-tools | awk '{print $2}')" = 2027.01.01.3-1
test "$(pacman -Q visor-test-arch-package | awk '{print $2}')" = 2-1
test "$(cat /usr/share/visor/system-tools-version)" = 2027.01.01.3-1
test "$(cat /usr/share/visor-test-fixture/version)" = 2
pacman -Qkk visor-system-tools visor-test-arch-package
test -x /usr/local/bin/visor-readiness
echo 'PASS actual interactive visor-update performed one signed full transaction across both repositories, all files intact'
runuser -u builder -- /usr/local/bin/visor-update --release | grep -F 'release 2027.01.01.3'
runuser -u builder -- /usr/local/bin/visor-update --check | grep -F 'No package updates found.'
if [[ -n ${1:-} ]]; then
    grep -F "visor-desktop-$1 2027.01.01.2-1 -> 2027.01.01.3-1" "$w/check.log"
    test "$(cat /usr/share/visor/desktop-version)" = 2027.01.01.3-1
    test "$(pacman -Qq | grep '^visor-desktop-')" = "visor-desktop-$1"
    pacman -Qkk "visor-desktop-$1"
    grep -F "property string edition: \"$1\"" /usr/share/visor/guide/Guide.qml
    test ! -e /usr/local/bin/visor-live
    echo "PASS signed desktop upgrade for $1"
fi
echo DUAL_REPOSITORY_UPDATE_QUALIFIED
