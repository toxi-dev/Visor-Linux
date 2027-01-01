#!/bin/bash
# Run inside an isolated disposable Arch build container.
set -euo pipefail
test -e /.dockerenv
test "$(ls /sys/class/net)" = lo
export LC_ALL=C
mkdir /out/{initial,repo}
cp /packages/visor-{system-tools,desktop-home}-2027.01.01.2-1-any.pkg.tar.zst /out/initial/
cp /packages/visor-{system-tools,desktop-home}-2027.01.01.3-1-any.pkg.tar.zst /out/repo/
for name in boot recovery; do
    dir=/tmp/$name
    install -d -o builder -g builder "$dir"
    cat > "$dir/PKGBUILD" <<EOF
pkgname=visor-vm-$name
pkgver=1
pkgrel=1
arch=('any')
pkgdesc='Disposable Visor initramfs qualification marker'
license=('0BSD')
depends=('mkinitcpio')
options=('!strip' '!debug')
package() {
    install -d "\$pkgdir/usr/lib/initcpio/install" "\$pkgdir/etc/mkinitcpio.conf.d" "\$pkgdir/usr/share/visor"
    echo '$name' > "\$pkgdir/usr/share/visor/test-$name"
    echo 'build() { add_file /usr/share/visor/test-$name; }' > "\$pkgdir/usr/lib/initcpio/install/visor$name"
    echo 'HOOKS+=(visor$name)' > "\$pkgdir/etc/mkinitcpio.conf.d/95-visor-$name.conf"
}
EOF
    chown builder:builder "$dir/PKGBUILD"
    (cd "$dir"; runuser -u builder -- makepkg --nodeps --noconfirm --clean)
    cp "$dir"/*.pkg.tar.zst /out/repo/
done
export GNUPGHOME=/tmp/vm-gpg
install -dm700 "$GNUPGHOME"
gpg --batch --pinentry-mode loopback --passphrase '' --quick-generate-key 'Disposable VM update <vm@visor.invalid>' ed25519 sign 1d
fp=$(gpg --with-colons --list-secret-keys | awk -F: '$1=="fpr"{print $10;exit}')
echo "$fp" >/out/pin
gpg --export "$fp" >/out/release.gpg
for p in /out/{initial,repo}/*.pkg.tar.zst; do gpg --batch --detach-sign "$p"; done
cd /out/initial
sha256sum visor-system-tools-*.pkg.tar.zst visor-desktop-home-*.pkg.tar.zst > SHA256SUMS
gpg --batch --detach-sign SHA256SUMS
cp /bootstrap/{audit-preview.py,qualify-enrollment.py,enrollment.py,release-pin.py,03-visor-release.hook} .
python3 - "$fp" <<'PYTHON'
from pathlib import Path
import sys, json, hashlib
files = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in Path(".").iterdir()}
Path("bootstrap.json").write_text(json.dumps({"schema": 1, "fingerprint": sys.argv[1],
    "version": "2027.01.01.2-1", "files": files}, sort_keys=True))
PYTHON
gpg --batch --detach-sign bootstrap.json
cd /out/repo
cp /cache/{systemd-ukify,sbsigntools}-*.pkg.tar.zst* .
if [[ -f /cache/linux-7.3.11.arch1-2-x86_64.pkg.tar.zst ]]; then
    cp /cache/linux-7.3.11.arch1-2-x86_64.pkg.tar.zst{,.sig} .
fi
repo-add -s -k "$fp" visor.db.tar.gz ./*.pkg.tar.zst
chmod -R a+rX /out
