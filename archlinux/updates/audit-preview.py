#!/usr/bin/python3 -IB
"""Release engineering only. Inventory an exact legacy install, never replace it."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile

BASE = "8c8052719932c994c63bde9b27aaae04d8e2d29b"
# Frozen from the corresponding system-package-files.txt in BASE.
FILES = {
    "usr/local/bin/visor-secure-boot": (0o755,
        "50371c77b643012bf6a2774db0ec9a8a31beb4a85da5b24a2fef835bee2bade5"),
    "usr/local/bin/visor-secure-update": (0o755,
        "36fac509e9fbd6847b7c8967800f1de9b014b4c559b9cbca5b2d4aa8cffd46d4"),
    "usr/local/bin/visor-readiness": (0o755,
        "a19d185c0f0420c1a6e776cca136842be92a5ab1acfc277440870b2aaeeb84a6"),
    "usr/local/bin/visor-update": (0o755,
        "08cae7e3d6035fa7a57369235442c8449a5d5a8ef346f0017f353228eae48045"),
    "usr/local/bin/visor-cyphra-update": (0o755,
        "9cd0fd1ebde85f9763ac2481af7ec425bc2aba2e40537f96264687732203033d"),
    "usr/share/applications/visor-readiness.desktop": (0o644,
        "98ac72cf81dd93105330806fd90b4b98f22d5c39bb87a96bc5149e513626b14a"),
    "usr/share/applications/visor-update.desktop": (0o644,
        "770b71c47a8c1255b4706a259781374177fa462748152e76dc00f792abad47be"),
    "usr/local/lib/visor/boot-check.py": (0o644,
        "b0d1622ed5767da53064a9538c7c6f1e299b16dc19096173afb0d2c1cb889a21"),
    "usr/local/lib/visor/cyphra_release.py": (0o644,
        "b38b910d7ee5dd0cd6e90bbd3fec955df16f1cbb9a1953d59eb44ec6166af335"),
    "etc/pacman.d/hooks/04-visor-secure-update.hook": (0o644,
        "e7880ddf4da85ca531e15d572afb6755b61a08e281dc1e7750f1be79b5069f2e"),
    "etc/pacman.d/hooks/05-visor-boot.hook": (0o644,
        "b4b2aa92b24daecb9087c3314ab842115ea45850e290404362aaf7114296c693"),
    "etc/pacman.d/hooks/99-visor-secure-boot.hook": (0o644,
        "0e25a6a375a08411883b97b107c75fd358898e28fde109b9be5ed59b2371875d"),
    "usr/local/bin/visor-guard": (0o755,
        "33234cfed8ce8c47a2489d84cd691dbf6a56352ce96bae6b429c10dd80213009"),
    "usr/share/applications/visor-guard.desktop": (0o644,
        "50644be0d60ebcbaa806debd4ae49875814a35aea2663c9f8e31de4cca9d4aad"),
}


# Reconstruct this baseline from history, never by trusting the inspected disk.
# ee6a1ed with cd329c3 Guard 0.3.17 and the Btrfs rescue mount correction
# in visor-secure-update, followed by exactly two final LF bytes.
EARLY = "ee6a1ed-guard0317-rescue"
ADDITIONS = {"usr/local/bin/visor-readiness", "usr/share/applications/visor-readiness.desktop"}
MARKER = "usr/share/visor/system-tools-version"
EARLY_FILES = {name: entry for name, entry in FILES.items() if name not in ADDITIONS}
EARLY_FILES.update({
    "usr/local/bin/visor-update": (0o755,
        "bf35a6c44ad5dd70cef12cafaeb77b9c6f5badd912d6f4ce3f5fc580de280d9a"),
    "usr/local/bin/visor-secure-update": (0o755,
        "a51f79b8cb0026e4af742de54f838d89d2ae21747de009df25841f5d2a8d8d2f"),
})


def collect(root, owned, owner=0, baseline=BASE):
    payload = {}
    if baseline not in (BASE, EARLY):
        raise ValueError("Unknown preview")
    expected = FILES if baseline == BASE else EARLY_FILES
    for name in FILES:
        mode, digest = expected.get(name, (None, None))
        path = root / name
        for folder in reversed(path.parents):
            if not folder.is_relative_to(root):
                continue
            info = folder.lstat()
            if not stat.S_ISDIR(info.st_mode) or info.st_uid != owner or info.st_mode & 0o022:
                raise ValueError(f"Unsafe folder for {name}")
        if name not in expected:
            if os.path.lexists(path) or "/" + name in owned:
                raise ValueError(f"New path already exists or is owned: {name}")
            continue
        info = path.lstat()
        if ("/" + name in owned or not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                or info.st_uid != owner or info.st_gid != os.getegid()
                or stat.S_IMODE(info.st_mode) != mode or info.st_size > 2**20):
            raise ValueError(f"Owned, linked or unexpected preview file: {name}")
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"Modified or unknown preview file: {name}")
        payload[name] = data
    return payload


def plan(payload, baseline):
    return {"schema": 1, "dry_run": True, "baseline": baseline,
            "target": "visor/visor-system-tools", "transaction": "full-upgrade",
            "existing_conflicts": sorted(payload),
            "new_paths": sorted((set(FILES) - set(payload)) | {MARKER}),
            "execution_enabled": False,
            "requires": ["verified-backup", "trusted-package-and-database",
                         "secure-update-lock-and-journal-continuity"]}


def backup(payload, directory, baseline=BASE):
    folder = Path(tempfile.mkdtemp(prefix="visor-preview-", dir=directory))
    for name, data in payload.items():
        copy = folder / name
        copy.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with copy.open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fchmod(stream.fileno(), FILES[name][0])
            os.fsync(stream.fileno())
        if hashlib.sha256(copy.read_bytes()).hexdigest() != (EARLY_FILES if baseline == EARLY else FILES)[name][1]:
            raise ValueError("Backup verification failed.")
    (folder / "source-commit" if baseline == BASE else folder / "baseline").write_text(baseline + "\n")
    return folder


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", choices=[BASE, EARLY], default=BASE)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--plan", action="store_true", help="print a JSON dry run without changing files")
    mode.add_argument("--backup", action="store_true", help="save verified copies under /var/lib")
    args = parser.parse_args()
    if os.geteuid() or os.getegid() or Path("/run/archiso/airootfs").exists():
        raise ValueError("Use only as root on an installed Visor preview.")
    if "ID=visor" not in Path("/etc/os-release").read_text().splitlines():
        raise ValueError("Expected Visor.")
    for path in ("/var/lib/pacman/db.lck", "/usr/share/visor/system-tools-version"):
        if os.path.lexists(path):
            raise ValueError("Package transaction or native tools marker present.")
    files = subprocess.check_output(["/usr/bin/pacman", "-Qlq"], text=True,
                                    env={"PATH": "/usr/bin", "LC_ALL": "C"})
    if not files.strip():
        raise ValueError("Empty package inventory.")
    owned = set(files.splitlines())
    if "/" + MARKER in owned:
        raise ValueError("Release marker already owned.")
    payload = collect(Path("/"), owned, baseline=args.baseline)
    if args.plan:
        print(json.dumps(plan(payload, args.baseline), indent=2))
        return
    print(f"Matched {len(payload)} unowned preview files from {args.baseline}.")
    if args.backup:
        print("Verified file backup:", backup(payload, "/var/lib", args.baseline))
    print("No package changes. Migration still requires a reviewed signed full upgrade.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"Preview audit stopped: {error}")
