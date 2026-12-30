"""Configure boot-image handling in a running Visor Archiso overlay only."""

import os
from pathlib import Path
import sys


SOURCE = Path("/run/archiso/airootfs")
MODULES = Path("/usr/lib/modules")
BOOT = Path("/boot")
HOOKS = Path("/etc/pacman.d/hooks")
RESTORE_HOOK = """[Trigger]
Type = Package
Operation = Upgrade
Operation = Remove
Target = linux

[Action]
Description = Keeping modules for the running Visor live kernel...
When = PostTransaction
Exec = /usr/bin/python3 -I /usr/local/lib/visor/live-kernel.py restore
"""


def link_missing(path, source):
    if path.is_symlink() and path.readlink() == source:
        return
    # Never overwrite another hook or boot file.
    path.symlink_to(source)


def restore_missing(source, target):
    """Reuse the read-only module tree after pacman removes the old kernel."""
    if target.is_symlink():
        return
    if not target.exists():
        target.symlink_to(source)
    elif target.is_dir() and source.is_dir() and not source.is_symlink():
        for entry in source.iterdir():
            restore_missing(entry, target / entry.name)


def prepare(original):
    # mkarchiso empties /boot after copying boot files out of the SquashFS.
    # Expose the kernel for tools that inspect the preset, without duplicating
    # the kernel or writing an unused initramfs into a RAM-limited overlay.
    if BOOT.is_symlink() or BOOT.is_mount() or BOOT.stat().st_dev != MODULES.stat().st_dev:
        raise RuntimeError("The live /boot directory must be on the temporary root.")
    HOOKS.mkdir(exist_ok=True)
    link_missing(BOOT / "vmlinuz-linux", original / "vmlinuz")
    for hook in ("60-mkinitcpio-remove.hook", "90-mkinitcpio-install.hook"):
        link_missing(HOOKS / hook, Path("/dev/null"))
    hook = HOOKS / "95-visor-keep-modules.hook"
    if not hook.is_symlink() and hook.is_file() and hook.read_text() == RESTORE_HOOK:
        return
    with hook.open("x") as stream:
        stream.write(RESTORE_HOOK)


def run(action):
    version = os.uname().release
    original = SOURCE / "usr/lib/modules" / version
    if (not SOURCE.is_mount() or not os.statvfs(SOURCE).f_flag & os.ST_RDONLY
            or "ID=visor" not in (SOURCE / "etc/os-release").read_text().splitlines()
            or not (original / "vmlinuz").is_file() or not (original / "modules.dep").is_file()):
        raise RuntimeError("Cannot identify the original Visor live kernel.")
    if action == "prepare":
        prepare(original)
    elif action == "restore":
        dest = MODULES / version
        if not (dest / "vmlinuz").is_file():
            restore_missing(original, dest)
    else:
        raise RuntimeError("Expected prepare or restore.")


if __name__ == "__main__":
    try:
        run(sys.argv[1] if len(sys.argv) == 2 else None)
    except (OSError, RuntimeError) as error:
        sys.exit(f"Visor live updates: {error}")
