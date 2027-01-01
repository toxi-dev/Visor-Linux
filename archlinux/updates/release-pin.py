#!/usr/bin/python3 -IB
"""Fail closed on a Visor sync database signed by a different primary key."""
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

KEYRING = Path("/etc/visor/release.gpg")
PIN = Path("/etc/visor/release.pin")
DATABASE = Path("/var/lib/pacman/sync/visor.db")


def regular(path, private=False):
    if not path.is_absolute() or ".." in path.parts:
        raise ValueError("Expected absolute path")
    for folder in reversed(path.parents):
        info = folder.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid or info.st_mode & 0o022:
            raise ValueError("Unsafe trust directory")
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_uid or info.st_nlink != 1
            or info.st_mode & (0o077 if private else 0o022) or not 0 < info.st_size <= 64 << 20):
        raise ValueError(f"Unsafe or missing {path.name}")


def verify(path, keyring=KEYRING, pin=PIN):
    sig = Path(str(path) + ".sig")
    for item in (keyring, pin):
        regular(item, True)
    for item in (path, sig):
        regular(item)
    expected = pin.read_text(encoding="ascii").removesuffix("\n")
    if not re.fullmatch("[A-F0-9]{40}", expected):
        raise ValueError("Invalid release fingerprint")
    result = subprocess.run(["/usr/bin/gpgv", "--status-fd", "1", "--keyring", str(keyring),
                             "--", str(sig), str(path)], stdin=subprocess.DEVNULL,
                            capture_output=True, timeout=20, env={"LC_ALL": "C", "PATH": "/usr/bin"})
    status = [line.split() for line in result.stdout.splitlines() if line.startswith(b"[GNUPG:] ")]
    valid = [line[-1] for line in status if len(line) >= 12 and line[1] == b"VALIDSIG"]
    if (result.returncode or valid != [expected.encode()] or any(
            line[1] in (b"EXPKEYSIG", b"EXPSIG", b"REVKEYSIG", b"BADSIG", b"ERRSIG", b"NO_PUBKEY")
            for line in status if len(line) > 1)):
        raise ValueError("Unexpected Visor release signature")
    return expected


if __name__ == "__main__":
    try:
        if os.geteuid() != 0:
            raise ValueError("Run only as a pacman hook")
        verify(DATABASE)
        print("Visor database signature matches the pinned release primary key.")
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"Visor release check stopped the transaction: {error}")
