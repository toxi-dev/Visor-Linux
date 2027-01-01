#!/bin/bash
# Dedicated Debian KVM lab host. Only fresh private images, no host firmware.
set -euo pipefail
umask 077
[[ $EUID == 0 && ( $# == 3 || $# == 4 ) ]] || { echo "Usage: $0 HOME.iso SIGNED_ARCH_CACHE TWO_REVISION_DIRECTORY [KERNEL_CACHE]" >&2; exit 2; }
iso=$(realpath -e "$1")
cache=$(realpath -e "$2")
packages=$(realpath -e "$3")
[[ -f $iso && -d $cache && -d $packages && -c /dev/kvm ]]
[[ $(sha256sum "$iso" | cut -d' ' -f1) == 976f4087594f3e0835a4161c953d4b26c33f723538204608c301ecd6dcaf2963 ]]
here=$(dirname "$(realpath -e "$0")")
src=$(realpath "$here/../..")
cd "$src/.."
w=$(mktemp -d /var/tmp/visor-managed.XXXXXXXX)
logs=$(mktemp -d /var/tmp/visor-proof.XXXXXXXX)
echo "Logs $logs"
cleanup() {
    if [[ -e $w/disk.raw ]] && { [[ -n $(losetup -j "$w/disk.raw") ]] || fuser "$w/disk.raw" 2>/dev/null; }; then
        echo "Disk still in use. Inspect $w before cleanup." >&2
        return 1
    fi
    rm -rf -- "$w"
}
trap cleanup EXIT
mkdir "$w"/{cache,delivery,legacy}
for name in btrfs-progs python-cffi python-cryptography python-pefile python-pycparser sbsigntools systemd-ukify; do
    files=("$cache/$name"-*.pkg.tar.zst)
    [[ ${#files[@]} == 1 && -f ${files[0]} && -f ${files[0]}.sig ]]
    cp -- "${files[0]}" "${files[0]}.sig" "$w/cache/"
done
if [[ $# == 4 ]]; then
    prior=linux-7.3.10.arch1-1-x86_64.pkg.tar.zst
    latest=linux-7.3.11.arch1-2-x86_64.pkg.tar.zst
    for name in "$prior" "$latest"; do
        cp -- "$4/$name" "$4/$name.sig" "$w/cache/"
    done
    (cd "$w/cache"
        echo "f0d6617ecb648e7ed680cf1d3d0e3e16d840e5dcb5020ea60564013f20294e70  $prior" | sha256sum -c
        echo "a26197d0d41e819ac89554e80f9383137c5e7e8441145ac5bd81e28d14beec82  $latest" | sha256sum -c
    )
fi
docker run --pull=never --rm --network none -v "$w/delivery:/out" -v "$w/cache:/cache:ro" \
    -v "$src/updates:/bootstrap:ro" -v "$here/repo.sh:/repo.sh:ro" -v "$packages:/packages:ro" visor-readiness-native-test:20270101 \
    bash /repo.sh > "$logs/repository.log" 2>&1
(
    umask 022
    work=$w/legacy
    source "$src/updates/reconstruct-preview.sh"
)
unshare --mount --propagation private bash "$here/prepare.sh" "$w" "$iso" "$src" > "$logs/prepare.log" 2>&1
for step in setup before cut rescue after upgrade repair final; do
    if [[ $step == cut ]]; then
        cp "$w/vars.fd" "$w/cut.fd"
        qemu-img create -q -f qcow2 -F raw -b "$w/disk.raw" "$w/cut.qcow2"
    fi
    echo "Starting $step"
    bash "$here/boot.sh" "$w" "$step" > "$logs/$step.log" 2>&1
    log=$logs/$step.log
    grep -aE 'ENROLL_|VM_|^.{64}  /boot/EFI/Linux|Signature verification|stage":' "$log"
    if [[ $step == cut ]]; then
        grep -aq HOST_POWER_CUT_CONFIRMED "$log"
    else
        grep -aq VM_RESULT=0 "$log"
    fi
    if [[ $step == rescue ]]; then
        grep -aq VM_MIXED_REFUSED "$log"
        # After SIGKILL exit 3 denotes leaked allocation only. Never repair the evidence.
        qemu-img check "$w/cut.qcow2" > "$logs/qcow-check.log" 2>&1 || {
            rc=$?
            [[ $rc == 3 ]] || exit "$rc"
            echo "Disposable overlay has leaked clusters (see qcow-check.log)"
        }
    fi
    if [[ $step == before || $step == after ]]; then grep -aq "VM_ENROLL_KILL $step" "$log"; fi
    if [[ $step != setup ]]; then
        grep -aq 'VM_BOOT SecureBoot=1' "$log"
        grep -aFq "VM_ENTRY visor-$(cat "$w/uuid").efi" "$log"
        grep -aq 'Signature verification OK' "$log"
    fi
done
grep -aq VM_SETUP_SIGNED "$logs/setup.log"
grep -aq 'VM_ENROLL_KILL before' "$logs/before.log"
grep -aq 'VM_ENROLL_KILL after' "$logs/after.log"
grep -aq 'ENROLL_RECOVERY adopting finish' "$logs/upgrade.log"
grep -aq 'Visor database signature matches' "$logs/upgrade.log"
grep -aq VM_ENROLLMENT_UNCHANGED "$logs/upgrade.log"
grep -aq VM_MANAGED_UPGRADE_OK "$logs/upgrade.log"
grep -aq VM_MANAGED_REBOOT_OK "$logs/repair.log"
grep -aq VM_INTERRUPTED "$logs/repair.log"
grep -aq VM_OFFLINE_REPAIR_OK "$logs/repair.log"
grep -aq VM_REPAIR_REBOOT_OK "$logs/final.log"
if [[ $# == 4 ]]; then
    grep -aq 'SecureBoot=1 kernel=7.3.10-arch1-1 ' "$logs/upgrade.log"
    grep -aq 'SecureBoot=1 kernel=7.3.11-arch1-2 ' "$logs/repair.log"
    grep -aq 'SecureBoot=1 kernel=7.3.11-arch1-2 ' "$logs/final.log"
    echo MANAGED_KERNEL_TRANSITION_VERIFIED
fi
echo MANAGED_VM_QUALIFIED
