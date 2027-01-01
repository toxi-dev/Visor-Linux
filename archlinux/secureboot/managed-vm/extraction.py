#!/usr/bin/python3 -IB
"""Bounded fault injection in a disposable offline VM, never the host."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import select
import struct
import subprocess
import sys
import time


def check(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inventory():
    journal = Path("/var/lib/visor/enrollment/journal.json")
    data = json.loads(journal.read_text())
    check(data["stage"] == "adopting", "No durable adopting journal")
    backup = journal.parent / "backup"
    changed = []
    untouched = []
    for key, expected in data["payload"].items():
        # Avoid reading inside our own permission-watch directory.
        if key.startswith("usr/share/applications/"):
            continue
        path = Path("/") / key
        original = backup / key
        if not path.is_file():
            continue
        actual = sha(path)
        if original.is_file() and sha(original) == actual:
            untouched.append(key)
        elif actual == expected:
            changed.append(key)
    check("usr/local/bin/visor-update" in changed and untouched, "No mixed payload")
    check(not Path("/usr/share/visor/system-tools-version").exists(), "Extraction already finished")
    print("VM_MIXED", len(changed), "new", len(untouched), "original", flush=True)


def interrupt():
    # Hold pacman at a real payload open after the command files were
    # replaced and before the package marker was extracted.
    libc = ctypes.CDLL(None, use_errno=True)
    group = libc.fanotify_init(0x04 | 0x01, os.O_RDONLY)  # CONTENT | CLOEXEC
    check(group >= 0, f"fanotify_init errno={ctypes.get_errno()}")
    mask = ctypes.c_uint64(0x10000 | 0x08000000)  # OPEN_PERM | EVENT_ON_CHILD
    check(libc.fanotify_mark(group, 1, mask, -100, b"/usr/share/applications") == 0,
          f"fanotify_mark errno={ctypes.get_errno()}")
    child = subprocess.Popen(["/usr/bin/python3", "-IB", "/lab/enroll.py"])
    deadline = time.monotonic() + 75
    try:
        while time.monotonic() < deadline and child.poll() is None:
            if not select.select([group], [], [], 0.25)[0]:
                continue
            block = os.read(group, 8192)
            offset = 0
            while offset < len(block):
                length, version, _, _, _, fd, pid = struct.unpack_from("=IBBHQii", block, offset)
                check(version == 3 and length >= 24 and fd >= 0, "Bad fanotify event")
                offset += length
                path = os.readlink(f"/proc/self/fd/{fd}")
                if (path.endswith("/visor-readiness.desktop")
                        and Path(f"/proc/{pid}/comm").read_text().strip() == "pacman"
                        and Path("/var/lib/pacman/db.lck").exists()
                        and Path("/usr/local/bin/visor-readiness").is_file()):
                    inventory()
                    # Persist the known mixed prefix, then leave the open
                    # blocked until the host kills only this QEMU child.
                    os.sync()
                    print("VM_CUT_POINT visor-readiness.desktop", flush=True)
                    time.sleep(20)
                    raise RuntimeError("Host did not cut power")
                os.write(group, struct.pack("=iI", fd, 1))  # FAN_ALLOW
                os.close(fd)
        raise RuntimeError("No verified extraction point")
    finally:
        os.close(group)


def recover():
    inventory()
    result = subprocess.run(["/usr/bin/python3", "-IB", "/lab/enroll.py"],
                            capture_output=True, text=True, env=dict(os.environ, PYTHON_COLORS="0"))
    check(result.returncode != 0 and "Package or signing transaction pending" in result.stderr,
          "Expected enrollment refusal due to persisted pacman lock")
    check(Path("/var/lib/pacman/db.lck").is_file(), "Pacman lock disappeared")
    inventory()
    print("VM_MIXED_REFUSED original signed boot and transaction evidence retained")


if __name__ == "__main__":
    mode = Path("/sys/class/dmi/id/product_serial").read_text().strip()
    check(mode in ("visor-cut", "visor-rescue") and Path("/lab/vm-token").is_file()
          and os.listdir("/sys/class/net") == ["lo"], "Expected offline overlay VM")
    if mode == "visor-cut":
        interrupt()
    else:
        recover()
