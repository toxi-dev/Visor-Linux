#!/usr/bin/python3 -I
"""Provision an already mounted copy of the Visor live root."""

import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import uuid


LIVE_ONLY_FILES = (
    "usr/local/bin/visor-live-password",
    "usr/share/applications/visor-live-password.desktop",
    "usr/local/lib/visor/live-kernel.py",
    "etc/systemd/system/visor-live-pacman-keyring.service.d/10-kernel.conf",
    "etc/mkinitcpio.conf.d/visor-live.conf",
    "etc/polkit-1/rules.d/49-visor-live-network.rules",
    "etc/sudoers.d/10-visor-live",
    "etc/systemd/journald.conf.d/20-visor-live.conf",
    "etc/systemd/system/visor-live-pacman-keyring.service",
    "etc/systemd/system/multi-user.target.wants/visor-live-pacman-keyring.service",
    "etc/xdg/autostart/visor-welcome.desktop",
    "etc/xdg/kscreenlockerrc",
    "usr/local/bin/visor-installer",
    "usr/share/applications/visor-installer.desktop",
)


def validate_identity(username, hostname):
    if not re.fullmatch(r"[a-z_][a-z0-9_-]{0,30}", username) or username in {"root", "liveuser"}:
        raise ValueError("Invalid user name")
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", hostname):
        raise ValueError("Invalid computer name")


def read_password(stream):
    line = stream.readline(130)
    if not line.endswith(b"\n") or stream.read(1):
        raise ValueError("Expected one password line")
    password = line[:-1]
    if not 8 <= len(password) <= 128 or any(c in password for c in (b":", b"\x00", b"\r")):
        raise ValueError("Invalid password")
    try:
        password.decode("utf-8")
    except UnicodeDecodeError:
        raise ValueError("Invalid password encoding") from None
    return password


def check_mount(path, fs_type, fs_uuid):
    output = subprocess.run(
        ["findmnt", "--noheadings", "--raw", "--mountpoint", str(path),
         "--output", "FSTYPE,UUID"],
        text=True, capture_output=True, check=True,
    )
    if output.stdout.strip().lower().split() != [fs_type, fs_uuid.lower()]:
        raise ValueError(f"Unexpected filesystem at {path}")


def validate_target(target, root_uuid, esp_uuid):
    if (target.name != "root" or target.parent.parent != Path("/run")
            or not re.fullmatch(r"visor-install-[a-zA-Z0-9_]+", target.parent.name)
            or target.resolve(strict=True) != target):
        raise ValueError("Expected a mounted Visor installer target")
    parent = target.parent.stat()
    if parent.st_uid != 0 or parent.st_mode & 0o077:
        raise ValueError("The installer staging directory must be private")
    if not re.fullmatch(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}", root_uuid):
        raise ValueError("Invalid root filesystem UUID")
    if esp_uuid is not None and not re.fullmatch(r"[0-9a-fA-F]{4}-[0-9a-fA-F]{4}", esp_uuid):
        raise ValueError("Invalid EFI partition UUID")
    boot = target_path(target, "boot")
    if boot.is_symlink():
        raise ValueError("The EFI mount point cannot be a symbolic link")
    check_mount(target, "ext4", root_uuid)
    if esp_uuid is not None:
        check_mount(boot, "vfat", esp_uuid)
    elif not boot.is_dir() or boot.is_mount() or boot.stat().st_dev != target.stat().st_dev:
        raise ValueError("Shared EFI installation requires /boot on the Linux root filesystem")


def target_path(target, relative):
    path = target / relative
    if not path.parent.resolve().is_relative_to(target):
        raise ValueError(f"Path leaves the installation: {relative}")
    return path


def write_file(target, relative, contents, mode=0o644):
    path = target_path(target, relative)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as file:
        temp = Path(file.name)
        try:
            file.write(contents)
            file.close()
            if mode is not None:
                temp.chmod(mode)
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


def remove_tree(target, relative):
    path = target_path(target, relative)
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    else:
        path.unlink(missing_ok=True)


def chroot(target, *command, input_data=None):
    return subprocess.run(
        ["arch-chroot", "-r", str(target), *command],
        input=input_data,
        stdin=subprocess.DEVNULL if input_data is None else None,
        check=True,
    )


def set_login_and_identity(target, username, hostname, password):
    for relative in LIVE_ONLY_FILES:
        target_path(target, relative).unlink(missing_ok=True)
    remove_tree(target, "usr/local/lib/visor/installer")
    for name in ("04-visor-secure-update.hook", "05-visor-boot.hook", "99-visor-secure-boot.hook"):
        hook = target_path(target, "usr/local/lib/visor/" + name)
        dest = target_path(target, "etc/pacman.d/hooks/" + name)
        dest.parent.mkdir(parents=True, exist_ok=True)
        hook.replace(dest)

    greeter = target_path(target, "etc/plasmalogin.conf")
    if greeter.is_file() and not greeter.is_symlink():
        lines = []
        section = ""
        for line in greeter.read_text(encoding="utf-8").splitlines(keepends=True):
            if line.lstrip().startswith("["):
                section = line.strip()
            if section != "[Autologin]":
                lines.append(line)
        write_file(target, "etc/plasmalogin.conf", "".join(lines))

    write_file(target, "etc/hostname", hostname + "\n")
    write_file(target, "etc/hosts", f"127.0.0.1 localhost\n::1 localhost\n127.0.1.1 {hostname}\n")
    write_file(target, "etc/machine-id", uuid.uuid4().hex + "\n", 0o444)
    dbus_machine_id = target_path(target, "var/lib/dbus/machine-id")
    dbus_machine_id.parent.mkdir(parents=True, exist_ok=True)
    dbus_machine_id.unlink(missing_ok=True)
    dbus_machine_id.symlink_to("/etc/machine-id")
    target_path(target, "var/lib/systemd/random-seed").unlink(missing_ok=True)
    target_path(target, "var/lib/NetworkManager/secret_key").unlink(missing_ok=True)
    write_file(target, "etc/issue", "Visor Linux \\r (\\l)\n\n")

    # The running live desktop can have the same numerical UID as the account
    # removed here. Force only the removal of its account in the target.
    chroot(target, "userdel", "--force", "--remove", "liveuser")
    chroot(target, "useradd", "--create-home", "--user-group", "--groups", "wheel",
           "--shell", "/bin/bash", "--", username)
    chroot(target, "chpasswd", "--crypt-method", "YESCRYPT",
           input_data=username.encode("ascii") + b":" + password + b"\n")
    chroot(target, "passwd", "--lock", "root")
    write_file(target, "etc/sudoers.d/40-visor-wheel", "%wheel ALL=(ALL:ALL) ALL\n", 0o440)
    chroot(target, "visudo", "--check")


def initialize_keyring(target):
    mirrorlist = target_path(target, "etc/pacman.d/mirrorlist")
    lines = mirrorlist.read_text(encoding="utf-8").splitlines() if mirrorlist.is_file() else []
    if not any(re.match(r"^\s*Server\s*=", line) for line in lines):
        write_file(target, "etc/pacman.d/mirrorlist",
                   "Server = https://geo.mirror.pkgbuild.com/$repo/os/$arch\n")
    remove_tree(target, "etc/pacman.d/gnupg")
    chroot(
        target, "bash", "-eu", "-c",
        "trap 'gpgconf --homedir /etc/pacman.d/gnupg --kill all' EXIT\n"
        "pacman-key --init\n"
        "pacman-key --populate archlinux",
    )


def install_boot(target, root_uuid, esp_uuid):
    fstab = f"UUID={root_uuid} / ext4 defaults 0 1\n"
    if esp_uuid:
        fstab += f"UUID={esp_uuid} /boot vfat umask=0077 0 2\n"
    write_file(target, "etc/fstab", fstab)
    chroot(target, "mkinitcpio", "-p", "linux")
    if not esp_uuid:
        for name in ("vmlinuz-linux", "initramfs-linux.img"):
            path = target_path(target, "boot/" + name)
            if not path.is_file() or path.stat().st_size == 0:
                raise RuntimeError(f"Missing target boot file: {name}")
        return
    chroot(target, "bootctl", "--variables=no", "--esp-path=/boot", "install")
    for relative in ("EFI/BOOT/BOOTX64.EFI", "EFI/systemd/systemd-bootx64.efi",
                     "vmlinuz-linux", "initramfs-linux.img"):
        path = target_path(target, "boot/" + relative)
        if not path.is_file() or path.stat().st_size == 0:
            raise RuntimeError(f"Missing target boot file: {relative}")
    write_file(target, "boot/loader/loader.conf",
               "default visor.conf\ntimeout 3\neditor no\n", mode=None)
    write_file(target, "boot/loader/entries/visor.conf",
               "title Visor Linux\nlinux /vmlinuz-linux\n"
               "initrd /initramfs-linux.img\n"
               f"options root=UUID={root_uuid} rw quiet\n", mode=None)
    chroot(target, "systemctl", "enable", "systemd-boot-update.service")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", required=True, type=Path)
    parser.add_argument("--root-uuid", required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--esp-uuid")
    mode.add_argument("--shared-efi", action="store_true")
    parser.add_argument("--username", required=True)
    parser.add_argument("--hostname", required=True)
    args = parser.parse_args()
    try:
        if os.geteuid() != 0:
            raise ValueError("Target provisioning requires root access")
        validate_identity(args.username, args.hostname)
        validate_target(args.target, args.root_uuid, args.esp_uuid)
        password = read_password(sys.stdin.buffer)
        set_login_and_identity(args.target, args.username, args.hostname, password)
        initialize_keyring(args.target)
        install_boot(args.target, args.root_uuid, args.esp_uuid)
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"Visor installation failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
