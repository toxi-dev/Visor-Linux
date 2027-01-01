#!/usr/bin/env bash
# Offline native entry-point test in disposable Arch only.
set -euo pipefail
export LC_ALL=C
test -f /.dockerenv
test "$(findmnt -no FSTYPE /)" = overlay
test "$(ls /sys/class/net | tr '\n' ' ')" = "lo "
test ! -e /usr/local/bin/visor-update
test ! -e /usr/local/bin/visor-drive-map
test "$#" = 2
stager=$1
package_dir=$2
w=$(mktemp -d)
trap 'rm -rf -- "$w"' EXIT
chown builder:builder "$w"; chmod 755 "$w"
r() { runuser -u builder -- env GNUPGHOME="$w/gnupg" "$@"; }
r mkdir -m700 "$w/gnupg"
r gpg --batch --pinentry-mode loopback --passphrase '' --quick-generate-key 'Visor ephemeral Drive Map testing <test@visor.invalid>' ed25519 sign 1d
fp=$(r gpg --with-colons --list-secret-keys | awk -F: '$1=="fpr"{print $10;exit}')
r "$stager" "$fp" b6dd48cfacf2b0382562ac111c95266a021eff6b "$w/release" "$package_dir/"*2027.01.01.3-1-any.pkg.tar.zst
pacman-key --init
pacman-key --add "$w/release/visor-release-key.asc"
pacman-key --lsign-key "$fp"
printf 'ID=visor\nVARIANT_ID=home\n' > /etc/os-release
cat > /etc/pacman.conf <<CONF
[options]
Architecture = auto
SigLevel = Required TrustedOnly
LocalFileSigLevel = Required TrustedOnly

[visor]
SigLevel = Required TrustedOnly
Server = file://$w/release
CONF
pacman -Sy --noconfirm visor-system-tools visor-desktop-home
! pacman -Q visor-drive-map >/dev/null 2>&1
# Disposable fixture only, to run the real interactive native updater.
printf 'builder ALL=(root) NOPASSWD: /usr/bin/pacman\n' > /etc/sudoers.d/visor-test
chmod 440 /etc/sudoers.d/visor-test
visudo -c
python3 - <<'PY'
import os,pty,subprocess,select,time,errno
m,s=pty.openpty()
p=subprocess.Popen(["runuser","-u","builder","--","/usr/local/bin/visor-update","--install","visor-drive-map"],stdin=s,stdout=s,stderr=s,start_new_session=True)
os.close(s); seen=set(); buf=b""
try:
    end=time.monotonic()+80
    while time.monotonic()<end:
        rd,_,_=select.select([m],[],[],.5)
        if rd:
            try: part=os.read(m,65536)
            except OSError as e:
                if e.errno==errno.EIO: break
                raise
            if not part: break
            os.write(1,part);buf+=part
            for prompt in (b"Continue to pacman? [y/N]",b"Proceed with installation? [Y/n]"):
                if prompt in buf and prompt not in seen:
                    seen.add(prompt);os.write(m,b"y\n")
        if p.poll() is not None and not rd: break
    assert p.wait(timeout=5)==0,p.returncode
    assert len(seen)==2,seen
finally:
    if p.poll() is None: p.terminate()
    os.close(m)
PY
test "$(pacman -Q visor-drive-map | awk '{print $2}')" = 2027.01.01.3-1
pacman -Qkk visor-drive-map visor-system-tools visor-desktop-home
pacman -Qo /usr/local/bin/visor-drive-map /usr/share/applications/visor-drive-map.desktop
desktop-file-validate /usr/share/applications/visor-drive-map.desktop
runuser -u builder -- /usr/local/bin/visor-drive-map --json > "$w/map.json"
python3 - "$w/map.json" <<'PY'
import json,sys
d=json.load(open(sys.argv[1]));assert d["schema"]==1 and isinstance(d["devices"],list)
assert not any("uuid" in k.lower() or "serial" in k.lower() for row in d["devices"] for k in row)
print("PASS_UNPRIVILEGED_JSON")
PY
runuser -u builder -- /usr/local/bin/visor-drive-map --desktop > "$w/map.txt"
grep -q 'Visor Drive Map' "$w/map.txt"
echo DRIVE_MAP_NATIVE_UPDATER_INSTALL_QUALIFIED
