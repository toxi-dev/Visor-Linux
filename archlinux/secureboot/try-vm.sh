#!/usr/bin/env bash
# Build and boot a one-use signed Visor image. Only the guest trusts its key.
set -euo pipefail
umask 077

if [[ $# != 2 || ! -f $1 || ! $2 =~ ^[[:xdigit:]]{64}$ ]]; then
    printf 'Usage: %s <trusted-visor.iso> <expected-sha256>\n' "$0" >&2
    exit 2
fi
for tool in qemu-system-x86_64 virt-fw-vars openssl; do
    command -v "$tool" >/dev/null || { printf 'Missing %s\n' "$tool" >&2; exit 1; }
done
code=/usr/share/edk2/x64/OVMF_CODE.secboot.4m.fd
vars=/usr/share/edk2/x64/OVMF_VARS.4m.fd
if [[ ! -r $code ]]; then
    code=/usr/share/OVMF/OVMF_CODE_4M.secboot.fd
    vars=/usr/share/OVMF/OVMF_VARS_4M.fd
fi
if [[ ! -r $code || ! -r $vars ]]; then
    printf 'Install a Secure Boot build of 4 MiB x86-64 OVMF.\n' >&2
    exit 1
fi

src=$(dirname -- "$(realpath -e -- "${BASH_SOURCE[0]}")")
vm=$(mktemp -d -- "$PWD/.visor-vm.XXXXXXXX")
trap 'rm -r -- "$vm"' EXIT
openssl req -new -x509 -newkey rsa:3072 -sha256 -nodes -days 1 \
    -subj '/CN=Disposable Visor Linux VM/' -keyout "$vm/test.key" -out "$vm/test.crt"
virt-fw-vars -i "$vars" --enroll-cert "$vm/test.crt" --no-microsoft --microsoft-kek none \
    --add-db "$(cat /proc/sys/kernel/random/uuid)" "$vm/test.crt" --sb -o "$vm/vars.fd"
"$src/build-live.py" --iso "$1" --sha256 "$2" --output "$vm/live.img" --offline \
    --key "$vm/test.key" --cert "$vm/test.crt" \
    --stub "${VISOR_EFI_STUB:-/usr/lib/systemd/boot/efi/linuxx64.efi.stub}"
rm -- "$vm/test.key"

accel=(-accel tcg -cpu max)
if [[ -r /dev/kvm && -w /dev/kvm ]]; then accel=(-accel kvm -cpu host); fi
qemu-system-x86_64 -name 'Visor Secure Boot test' -machine q35,smm=on "${accel[@]}" -m 5632 -smp 4 \
    -global driver=cfi.pflash01,property=secure,value=on \
    -drive "if=pflash,unit=0,format=raw,readonly=on,file=$code" \
    -drive "if=pflash,unit=1,format=raw,file=${vm//,/,,}/vars.fd" \
    -device qemu-xhci,id=xhci -device usb-tablet,bus=xhci.0 -device virtio-vga \
    -drive "if=none,id=live,format=raw,readonly=on,file=${vm//,/,,}/live.img" \
    -device usb-storage,bus=xhci.0,drive=live,bootindex=1 -boot strict=on -nic none -no-reboot
