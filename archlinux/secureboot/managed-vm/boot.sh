#!/bin/bash
set -eu
here=$(dirname "$(realpath "$0")")
cd "$1"
disk=if=virtio,format=raw,file=disk.raw
runner=(timeout 300)
vars=vars.fd
extra=()
if [[ $2 == setup ]]; then
  vars=setup.fd
  extra=(-kernel linux -append 'root=/dev/vda2 rw console=ttyS0 panic=1')
elif [[ $2 == cut || $2 == rescue ]]; then
    vars=cut.fd
    disk=if=virtio,format=qcow2,file=cut.qcow2
    extra=(-smbios "type=1,product=Visor Q35 test,serial=visor-$2")
    if [[ $2 == cut ]]; then
        runner=(python3 -IB "$here/cut-host.py")
    fi
fi
"${runner[@]}" qemu-system-x86_64 -machine q35,smm=on -accel kvm -cpu host -m 4096 -smp 4 \
 -global driver=cfi.pflash01,property=secure,value=on \
 -drive if=pflash,unit=0,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.secboot.fd \
 -drive if=pflash,unit=1,format=raw,file="$vars" \
 -drive "$disk" -nic none -display none -monitor none -serial stdio -no-reboot "${extra[@]}"
