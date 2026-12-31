#!/usr/bin/env python3
"""Build a personal Secure Boot USB image from a trusted Visor ISO, without mounting it."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import uuid

MIB = 1024 * 1024
STUB = Path("/usr/lib/systemd/boot/efi/linuxx64.efi.stub")
INIT = Path(__file__).resolve().with_name("live-init")
EDITIONS = ("Home", "USB Live", "USB Lab", "Cybersecurity", "Cybersecurity Lab")
OFFLINE = ("NetworkManager", "wpa_supplicant", "bluetooth", "systemd-networkd")
FILES = {
    "/visor/boot/x86_64/vmlinuz-linux": "kernel",
    "/visor/boot/x86_64/initramfs-linux.img": "initrd",
    "/visor/x86_64/airootfs.sfs": "root.sfs",
    "/loader/entries/01-visor.conf": "entry",
}


def run(*args, **kwargs):
    subprocess.run(args, check=True, **kwargs)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def validate(args):
    require(re.fullmatch(r"[a-fA-F0-9]{64}", args.sha256), "Supply the expected ISO SHA-256.")
    require(args.output.suffix == ".img" and not os.path.lexists(args.output),
            "Choose a new .img file. Existing paths and devices are never overwritten.")
    for path in (args.iso, args.key, args.cert, args.stub):
        info = path.lstat()
        require(stat.S_ISREG(info.st_mode) and info.st_size, f"Expected a regular file at {path}.")
    key = args.key.stat()
    require(key.st_uid == os.geteuid() and stat.S_IMODE(key.st_mode) in (0o400, 0o600)
            and key.st_nlink == 1, "Use your own private key with mode 0400 or 0600 and no links.")
    require(not args.key.samefile(args.cert), "Supply a separate PEM certificate.")


def extract(work, iso, expected):
    # All later reads use the exact bytes that passed validation.
    source = work / "source.iso"
    shutil.copyfile(iso, source)
    require(digest(source) == expected.lower(), "ISO SHA-256 mismatch. Signing cancelled.")
    commands = []
    for path, name in FILES.items():
        commands.extend(("-extract", path, work / name))
    run("xorriso", "-no_rc", "-report_about", "WARNING", "-osirrox", "on",
        "-indev", source, *commands)
    source.unlink()
    for name in FILES.values():
        info = (work / name).lstat()
        require(stat.S_ISREG(info.st_mode) and info.st_size, f"Invalid ISO component {name}.")
    title = (work / "entry").read_text().splitlines()[0]
    edition = title.removeprefix("title Visor Linux ")
    require(edition in EDITIONS and title != edition, "Expected a Visor Linux boot entry.")
    return edition


def cmdline(offline):
    options = "rdinit=/visor-init archisobasedir=visor copytoram=y noresume systemd.gpt_auto=no"
    if offline:
        options += "".join(f" systemd.mask={unit}.service" for unit in OFFLINE)
    return options


def initrd(work, part, length, checksum):
    init = work / "visor-init"
    init.write_text(INIT.read_text().replace("@PARTUUID@", str(part))
                    .replace("@LENGTH@", str(length)).replace("@SHA256@", checksum))
    init.chmod(0o755)
    with (work / "init.cpio").open("xb") as out:
        run("cpio", "--quiet", "--create", "--format=newc", "--owner=0:0",
            input=b"visor-init\n", cwd=work, stdout=out)


def sign(work, args, edition):
    unsigned, signed = work / "unsigned.efi", work / "boot.efi"
    config, release = work / "ukify.conf", work / "os-release"
    config.write_text("[UKI]\n")
    release.write_text(f'ID=visor\nNAME="Visor Linux"\nPRETTY_NAME="Visor Linux {edition} Live"\n')
    run("ukify", "build", f"--config={config}", "--no-sign-kernel", f"--stub={args.stub}",
        f"--linux={work / 'kernel'}", f"--initrd={work / 'initrd'}", f"--initrd={work / 'init.cpio'}",
        f"--os-release=@{release}", f"--cmdline={cmdline(args.offline)}", f"--output={unsigned}")
    run("sbsign", "--key", args.key, "--cert", args.cert, "--output", signed, unsigned)
    run("sbverify", "--cert", args.cert, signed)
    return signed


def pack(work, signed, part, length, checksum):
    # Partition 2 is raw SquashFS. The signed initramfs can read it without
    # parsing any filesystem metadata before the integrity check.
    esp = work / "esp.fat"
    disk = work / "live.img"
    fat_size = max(128, (signed.stat().st_size + MIB - 1) // MIB + 32)
    offset = (1 + fat_size) * MIB
    with esp.open("xb") as stream:
        stream.truncate(fat_size * MIB)
    run("mkfs.fat", "-F", "32", "-n", "VISOR_EFI", esp)
    run("mmd", "-i", esp, "::EFI", "::EFI/BOOT")
    run("mcopy", "-i", esp, signed, "::EFI/BOOT/BOOTX64.EFI")
    with disk.open("xb") as stream:
        stream.truncate(offset + length + MIB)
    layout = (f"label: gpt\nunit: sectors\n"
              f"start=2048, size={fat_size * 2048}, type=U\n"
              f"start={offset // 512}, size={length // 512}, type=L, uuid={part}, name=VisorLive\n")
    run("sfdisk", "--quiet", "--no-reread", "--no-tell-kernel", disk, input=layout.encode())
    with disk.open("r+b") as output, esp.open("rb") as boot, (work / "root.sfs").open("rb") as root:
        output.seek(MIB)
        shutil.copyfileobj(boot, output, MIB)
        require(output.tell() == offset, "Incorrect EFI partition length.")
        shutil.copyfileobj(root, output, MIB)
        output.flush()
        os.fsync(output.fileno())
        output.seek(offset)
        sha = hashlib.sha256()
        for _ in range(0, length, MIB):
            sha.update(output.read(min(MIB, length - _)))
        require(sha.hexdigest() == checksum, "Live image read-back failed.")
    run("sfdisk", "--verify", disk)
    readback = work / "check.efi"
    run("mcopy", "-i", f"{disk}@@{MIB}", "::EFI/BOOT/BOOTX64.EFI", readback)
    require(digest(readback) == digest(signed), "Signed image read-back failed.")
    return disk


def build(args):
    validate(args)
    with tempfile.TemporaryDirectory(dir=args.output.parent, prefix=".visor-") as directory:
        work = Path(directory).resolve()
        edition = extract(work, args.iso, args.sha256)
        root = work / "root.sfs"
        length = root.stat().st_size
        require(length % 512 == 0, "The SquashFS image must be sector aligned.")
        part, checksum = uuid.uuid4(), digest(root)
        initrd(work, part, length, checksum)
        signed = sign(work, args, edition)
        disk = pack(work, signed, part, length, checksum)
        os.link(disk, args.output)  # Atomic, same filesystem, never replaces an existing path.
    print(f"Visor Linux {edition} · live only · owner-trusted certificate required")
    print(f"{digest(args.output)}  {args.output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for name in ("iso", "key", "cert", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--sha256", required=True, help="trusted SHA-256 of the input ISO")
    parser.add_argument("--stub", type=Path, default=STUB, help="trusted x86-64 systemd EFI stub")
    parser.add_argument("--offline", action="store_true", help="mask the four USB offline services")
    os.umask(0o077)
    build(parser.parse_args())


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"Visor USB build failed. {error}")
