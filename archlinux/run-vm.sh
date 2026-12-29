#!/usr/bin/env bash
# Boot live media or test the installer without passing host devices to QEMU.
set -euo pipefail
umask 077

fail() { printf '%s\n' "$*" >&2; exit 1; }
usage() {
    printf 'Usage: %s <image.iso> [new-vm-directory]\n       %s --boot <vm-directory>\n' "$0" "$0"
}
if [[ ${1:-} == --help ]]; then usage; exit 0; fi
if (( $# < 1 || $# > 2 )) || [[ $1 == --boot && $# != 2 ]]; then usage >&2; exit 2; fi
command -v qemu-system-x86_64 >/dev/null || fail "Install QEMU for x86_64 with a graphical display."

for code in /usr/share/edk2/x64/OVMF_CODE.4m.fd /usr/share/OVMF/OVMF_CODE_4M.fd \
            /usr/share/edk2/x64/OVMF_CODE.fd /usr/share/OVMF/OVMF_CODE.fd; do
    vars=${code/OVMF_CODE/OVMF_VARS}
    if [[ -r $code && -r $vars ]]; then break; fi
done
[[ -r $code && -r $vars ]] || fail "Install edk2-ovmf (Arch) or ovmf (Debian)."

media=()
if [[ $1 == --boot ]]; then
    IFS= read -r -d '' vm < <(realpath -ze -- "$2")
else
    IFS= read -r -d '' iso < <(realpath -ze -- "$1")
    [[ -f $iso && -s $iso && -r $iso ]] || fail "Choose a readable ISO file."
    # Double commas in -drive filenames so QEMU treats them as literal commas.
    media+=(-drive "if=none,id=live,format=raw,readonly=on,file=${iso//,/,,}"
            -device 'usb-storage,bus=xhci.0,drive=live,bootindex=1')
    if (( $# == 2 )); then
        command -v qemu-img >/dev/null || fail "Install qemu-img to create a test disk."
        mkdir -- "$2" || fail "Choose a new directory for the test VM."
        IFS= read -r -d '' vm < <(realpath -ze -- "$2")
        qemu-img create -f qcow2 "$vm/disk.qcow2" 24G
        media+=(-no-reboot)
        printf 'When Setup restarts, boot the installed system with %q --boot %q\n' "$0" "$vm"
    else
        vm=$(mktemp -d)
        trap 'rm -- "$vm/vars.fd"; rmdir -- "$vm"' EXIT
    fi
    cp -- "$vars" "$vm/vars.fd"
fi

[[ -f $vm/vars.fd && ! -L $vm/vars.fd ]] || fail "Missing VM firmware variables."
if (( $# == 2 )); then
    [[ -f $vm/disk.qcow2 && ! -L $vm/disk.qcow2 ]] || fail "Missing VM disk."
    media+=(-drive "if=none,id=system,format=qcow2,file=${vm//,/,,}/disk.qcow2"
            -device 'virtio-blk-pci,drive=system,bootindex=2')
fi

acceleration=(-accel tcg -cpu max)
if [[ -r /dev/kvm && -w /dev/kvm ]]; then acceleration=(-accel kvm -cpu host); fi
qemu-system-x86_64 -name 'Visor Linux' -machine q35 "${acceleration[@]}" -m 4096 -smp 4 \
    -drive "if=pflash,unit=0,format=raw,readonly=on,file=$code" \
    -drive "if=pflash,unit=1,format=raw,file=${vm//,/,,}/vars.fd" \
    -device qemu-xhci,id=xhci -device usb-tablet,bus=xhci.0 -device virtio-vga,xres=1440,yres=900 \
    -nic user,model=virtio-net-pci -boot strict=on "${media[@]}"
