"""Verify installed Visor boot storage before pacman changes kernel files."""

import os
from pathlib import Path
import subprocess
import sys


def expected_boot(fstab):
    entries = {}
    for line in fstab.splitlines():
        fields = line.split("#", 1)[0].split()
        if len(fields) >= 3 and fields[1] in ("/", "/boot"):
            device, mount, kind = fields[:3]
            if mount in entries or not device.startswith("UUID=") or not device[5:]:
                raise ValueError(f"Check the {mount} entry in /etc/fstab.")
            entries[mount] = (device[5:].lower(), kind)
    if "/" not in entries:
        raise ValueError("Missing root filesystem in /etc/fstab.")
    mount = "/boot" if "/boot" in entries else "/"
    return (mount, *entries[mount])


def verify(fstab, current):
    mount, uuid, kind = expected_boot(fstab)
    fields = current.split()
    if (len(fields) != 4 or fields[0] != mount or fields[1].lower() != uuid or fields[2] != kind
            or "rw" not in fields[3].split(",")):
        raise ValueError(f"Expected /boot on writable {mount} with UUID={uuid}. "
                         "Check findmnt -T /boot and /etc/fstab, then retry the full upgrade.")


def verify_kernel(kernel, targets):
    if kernel.is_symlink():
        raise ValueError("Check the unexpected /boot/vmlinuz-linux symbolic link.")
    if not kernel.is_file() or kernel.stat().st_size == 0:
        if not any(path.startswith("usr/lib/modules/") and path.endswith("/vmlinuz")
                   for path in targets):
            raise ValueError("Missing /boot/vmlinuz-linux. Verify the boot mount, then run "
                             "sudo pacman -Syu linux to reinstall the kernel before restarting.")


def main():
    boot = Path("/boot")
    if boot.is_symlink() or not boot.is_dir():
        raise ValueError("Expected a /boot directory. Verify your boot mount.")
    current = subprocess.check_output(
        ["/usr/bin/findmnt", "--noheadings", "--raw", "--target", "/boot",
         "--output", "TARGET,UUID,FSTYPE,OPTIONS"], text=True,
    )
    verify(Path("/etc/fstab").read_text(), current)
    verify_kernel(boot / "vmlinuz-linux", sys.stdin.read().splitlines())
    if not os.access(boot, os.W_OK):
        raise ValueError("Boot storage is not writable.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"Visor stopped the update before changing packages. {error}")
