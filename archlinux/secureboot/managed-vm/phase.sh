#!/bin/bash
set -euo pipefail
cd /lab
test "$(systemd-detect-virt)" = qemu || test "$(systemd-detect-virt)" = kvm
test "$(findmnt -no SOURCE /)" = /dev/vda2
test "$(findmnt -no SOURCE /boot)" = /dev/vda1
test "$(ls /sys/class/net)" = lo
test "$(cat /sys/class/dmi/id/product_name)" = "Standard PC (Q35 + ICH9, 2009)" || grep -q 'Q35' /sys/class/dmi/id/product_name
export PATH=/usr/local/bin:/usr/bin LC_ALL=C
target=/boot/EFI/Linux/visor-$(findmnt -no UUID /).efi
test "$(od -An -tu1 -j4 -N1 /sys/firmware/efi/efivars/SecureBoot-* | tr -d ' ')" = 1
state=/var/lib/visor/secure-boot
if [[ ! -f enrolled ]]; then
    sha256sum -c first.sha
    if [[ ! -f trusted ]]; then
        export GNUPGHOME=/lab/test-keyring
        install -dm700 "$GNUPGHOME"
        gpg --batch --import delivery/release.gpg
        fp=$(cat delivery/pin)
        test "$(gpg --with-colons --list-keys | awk -F: '$1=="fpr"{print $10;exit}')" = "$fp"
        pacman-key --add delivery/release.gpg
        pacman-key --lsign-key "$fp"
        cat > /etc/pacman.conf <<'CONF'
[options]
Architecture = auto
SigLevel = Required TrustedOnly
LocalFileSigLevel = Required TrustedOnly
[visor]
SigLevel = Required TrustedOnly
Server = file:///lab/delivery/repo
CONF
        chmod 644 /etc/pacman.conf
        install -m600 delivery/release.gpg /etc/visor/release.gpg
        install -m600 delivery/pin /etc/visor/release.pin
        touch trusted
    fi
    export GNUPGHOME=/lab/test-keyring
    rc=0
    python3 -IB /lab/enroll.py || rc=$?
    if [[ $rc == 137 ]]; then
        cat /var/lib/visor/enrollment/journal.json | python3 -c 'import sys,json; print("VM_DURABLE",json.load(sys.stdin)["stage"])'
        sha256sum -c first.sha
        test ! -e /var/lib/pacman/db.lck
        exit 0
    fi
    test "$rc" = 0
    install -Dm644 delivery/initial/release-pin.py /usr/local/lib/visor/release-pin.py
    install -Dm644 delivery/initial/03-visor-release.hook /etc/pacman.d/hooks/03-visor-release.hook
    unset GNUPGHOME
    sha256sum -c first.sha
    sbverify --cert /vm.crt "$target"
    visor-secure-boot status --check
    touch enrolled
    echo VM_ENROLLMENT_UNCHANGED
fi
if ! id -u vmtester >/dev/null 2>&1; then useradd -m vmtester; fi
printf 'vmtester ALL=(root) NOPASSWD: /usr/local/bin/visor-secure-update -- visor-vm-boot, /usr/local/bin/visor-secure-update --repair\n' > /etc/sudoers.d/visor-qualification
chmod 440 /etc/sudoers.d/visor-qualification
visudo -c
runuser -u vmtester -- /usr/local/bin/visor-update --release
if [[ ! -f upgraded ]]; then
    visor-secure-update --check
    runuser -u vmtester -- /usr/local/bin/visor-update --check
    python3 -IB /lab/interactive.py update
    sbverify --cert /vm.crt "$target"
    visor-secure-boot status --check
    sha256sum "$target" > second.sha
    cat second.sha
    test "$(cut -d' ' -f1 first.sha)" != "$(cut -d' ' -f1 second.sha)"
    test "$(sha256sum "$state/previous.efi" | cut -d' ' -f1)" = "$(cut -d' ' -f1 first.sha)"
    test ! -e /run/visor-secure-update.active
    flock -n /run/visor-secure-update.lock true
    grep verified "$state/update-transaction.json"
    pacman -Qkk visor-system-tools visor-desktop-home visor-vm-boot
    touch upgraded
    echo VM_MANAGED_UPGRADE_OK
    exit 0
fi
if [[ -f repaired ]]; then
    sha256sum -c third.sha
    grep verified "$state/update-transaction.json"
    test ! -e "$state/pending.json"
    pacman -Q visor-vm-recovery
    echo VM_REPAIR_REBOOT_OK
    exit 0
fi
sha256sum -c second.sha
grep verified "$state/update-transaction.json"
echo VM_MANAGED_REBOOT_OK
if [[ ! -e interrupted ]]; then
    python3 -IB /lab/interrupt.py
    grep packages-complete "$state/update-transaction.json"
    test ! -e /var/lib/pacman/db.lck
    test ! -e /run/visor-secure-update.active
    flock -n /run/visor-secure-update.lock true
    pacman -Q visor-vm-recovery
    sha256sum -c second.sha
    touch interrupted
fi
# Make the sync repo unavailable while retaining the normal local pacman config.
mv /lab/delivery/repo /lab/delivery/offline
trap 'mv /lab/delivery/offline /lab/delivery/repo' EXIT
python3 -IB /lab/interactive.py repair
sbverify --cert /vm.crt "$target"
visor-secure-boot status --check
sha256sum "$target" > third.sha
cat third.sha
test "$(cut -d' ' -f1 third.sha)" != "$(cut -d' ' -f1 second.sha)"
grep verified "$state/update-transaction.json"
test ! -e "$state/pending.json"
flock -n /run/visor-secure-update.lock true
touch repaired
echo VM_OFFLINE_REPAIR_OK
