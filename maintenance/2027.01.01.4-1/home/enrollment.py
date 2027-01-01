#!/usr/bin/python3 -IB
"""Enrollment transaction engine. Only the authenticated disposable VM harness may exercise it."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile

BASE = Path("/var/lib/visor/enrollment")
JOURNAL = BASE / "journal.json"
ACTIVE = Path("/run/visor-secure-update.active")
LOCK = Path("/run/visor-secure-update.lock")
BUSY = (Path("/var/lib/pacman/db.lck"), Path("/var/lib/visor/secure-boot/pending.json"),
        Path("/var/lib/visor/secure-boot/update-transaction.json"))
LOCAL = (b"[options]\nArchitecture = auto\nSigLevel = Required TrustedOnly\n"
         b"LocalFileSigLevel = Required TrustedOnly\n")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def trusted(path, directory=False, owner=0):
    require(path.is_absolute() and ".." not in path.parts, "Invalid path")
    for item in (*reversed(path.parents), path):
        info = item.lstat()
        folder = directory or item != path
        require(info.st_uid == owner and not info.st_mode & 0o022
                and (stat.S_ISDIR(info.st_mode) if folder else
                     stat.S_ISREG(info.st_mode) and info.st_nlink == 1),
                f"Unsafe path: {item}")
    return info


def read(path, limit=1 << 20):
    require(trusted(path).st_size <= limit, f"Oversized file: {path}")
    return path.read_bytes()


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "Duplicate state field")
    return obj


def sync_dir(path):
    fd = os.open(path, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def create(path, data):
    with path.open("xb") as out:
        out.write(data)
        out.flush()
        os.fsync(out.fileno())


def record(path, payload):
    # Publish a whole state or leave the previous state intact.
    data = json.dumps(payload, sort_keys=True).encode() + b"\n"
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        out.write(data)
        out.flush()
        os.fsync(out.fileno())
    os.replace(out.name, path)
    sync_dir(path.parent)


def check_free(paths, required):
    for path in paths:
        fs = os.statvfs(path)
        require(not fs.f_flag & os.ST_RDONLY and fs.f_bavail * fs.f_frsize >= required
                and (not fs.f_files or fs.f_favail >= 256), "Insufficient writable enrollment space")


def quiet():
    require(not any(os.path.lexists(p) for p in BUSY), "Package or signing transaction pending")
    for proc in Path("/proc").glob("[0-9]*"):
        if proc.name == str(os.getpid()):
            continue
        try:
            argv = (proc / "cmdline").read_bytes().split(b"\0")
            names = {part.rsplit(b"/", 1)[-1] for part in argv[:5]}
            names.add((proc / "comm").read_bytes().strip())
        except (FileNotFoundError, ProcessLookupError):
            continue
        require(not names.intersection({b"pacman", b"checkupdates", b"visor-update",
                                        b"visor-secure-update", b"visor-secure-boot", b"packagekitd"}),
                "Competing package or boot process")


def state_for(stage, installed, expected):
    require(stage in ("prepared", "adopting", "verified"), "Unknown enrollment state")
    if installed == expected:
        require(stage != "prepared", "Unexpected adoption outside transaction")
        return "finish" if stage == "adopting" else "verified"
    if installed:
        raise ValueError("Partial adoption or unexpected package version. Preserve backup and inspect.")
    require(stage != "verified", "Installed packages disappeared")
    return "resume"


def inventory(command, names):
    rows = command("/usr/bin/pacman", "-Q").splitlines()
    require(bool(rows) and len(rows) == len(set(rows)), "Invalid package inventory")
    installed = {row for row in rows if row.split()[0] in names}
    other = sorted(set(rows) - installed)
    require(not any(row.startswith("visor-desktop-") for row in other), "Foreign desktop package")
    return installed, digest("\n".join(other).encode())


def verify_backup(directory, expected):
    trusted(directory, True)
    for name, (mode, sha) in expected.items():
        path = directory / name
        require(stat.S_IMODE(trusted(path).st_mode) == mode and digest(read(path)) == sha,
                f"Backup mismatch: {name}")


def stage_backup(audit, original, initial):
    parent = BASE.parent
    trusted(parent, True)
    stage = Path(tempfile.mkdtemp(prefix=".enrolling-", dir=parent))
    backup = audit["backup"](original, stage, audit["HOME"])
    backup.rename(stage / "backup")
    verify_backup(stage / "backup", audit["expected_files"](audit["HOME"]))
    create(stage / "local.conf", LOCAL)
    for root, _, files in os.walk(stage, topdown=False):
        for name in files:
            with (Path(root) / name).open("rb") as stream:
                os.fsync(stream.fileno())
        sync_dir(root)
    record(stage / "journal.json", initial)
    require(not os.path.lexists(BASE), "Unexpected enrollment directory")
    stage.rename(BASE)
    sync_dir(parent)


def validate_done(audit, test, hashes, expected, baseline):
    command = test["command"]
    require(inventory(command, test["NAMES"]) == (expected, baseline), "Installed package drift")
    for pkg, mapping, marker in zip(test["NAMES"], (audit["FILES"], audit["DESKTOP"]),
                                     (audit["MARKER"], audit["DESKTOP_MARKER"]), strict=True):
        targets = mapping | {marker: (0o644, None)}
        paths = command("/usr/bin/pacman", "-Qlq", pkg).splitlines()
        require({path for path in paths if not path.endswith("/")} == {"/" + name for name in targets},
                f"Unexpected package ownership: {pkg}")
        for name, (mode, _) in targets.items():
            path = Path("/") / name
            require(stat.S_IMODE(trusted(path).st_mode) == mode and digest(read(path)) == hashes[name],
                    f"Installed payload mismatch: {name}")
        owners = command("/usr/bin/pacman", "-Qoq", "--", *["/" + name for name in targets])
        require(set(owners.splitlines()) == {pkg}, f"Conflicting owner: {pkg}")
    print(command("/usr/bin/pacman", "-Qkk", *test["NAMES"]), flush=True)

def run_locked(audit, test, authenticate, snapshot, interrupt):
    quiet()
    require("VARIANT_ID=home" in read(Path("/etc/os-release")).decode().splitlines(), "Expected Home")
    pin, manifest = authenticate()
    files, hashes = test["verify_inputs"](audit, pin)
    names = test["NAMES"]
    expected = {f"{name} {test['VERSION']}" for name in names}
    command = test["command"]
    installed, baseline = inventory(command, names)
    old = audit["expected_files"](audit["HOME"])
    layout = audit["plan"](old, audit["HOME"])
    require(set(hashes) == set(layout["existing_conflicts"] + layout["new_paths"]), "Unknown payload")
    state = {"schema": 1, "stage": "prepared", "baseline": audit["HOME"], "pin": pin,
             "release": manifest, "inventory": baseline, "boot": snapshot(),
             "payload": hashes, "packages": sorted(expected)}
    check_free([Path("/usr"), Path("/etc"), Path("/var/lib")], 128 << 20)

    def original():
        owned = set(command("/usr/bin/pacman", "-Qlq").splitlines())
        require(owned, "Empty ownership inventory")
        data = audit["collect"](Path("/"), owned, baseline=audit["HOME"])
        for path in layout["new_paths"]:
            require(not os.path.lexists("/" + path) and "/" + path not in owned, f"Collision: {path}")
        return data

    if not os.path.lexists(BASE):
        require(not installed, "Cannot adopt already owned packages")
        stage_backup(audit, original(), state)
    saved = json.loads(read(JOURNAL), object_pairs_hook=unique)
    if isinstance(saved, dict):
        for field in state:
            if field != "stage" and saved.get(field) != state[field]:
                raise ValueError(f"Enrollment identity changed: {field}")
    require(type(saved) is dict and type(saved.get("schema")) is int
            and saved == state | {"stage": saved.get("stage")}, "Enrollment identity or boot state changed")
    verify_backup(BASE / "backup", old)
    require(read(BASE / "local.conf") == LOCAL, "Local policy changed")
    action = state_for(saved["stage"], installed, expected)
    print("ENROLL_RECOVERY", saved["stage"], action, flush=True)
    if action == "resume":
        original()
        pm = ["/usr/bin/pacman", "--config", BASE / "local.conf", "-U"]
        rows = command(*pm, "--print", "--print-format", "%n %v", "--", *files).splitlines()
        require(len(rows) == 2 and set(rows) == expected, "Unexpected local transaction")
        if saved["stage"] == "prepared":
            interrupt("before")
        record(JOURNAL, state | {"stage": "adopting"})
        exact = [arg for path in sorted(old) for arg in ("--overwrite", path)]
        original()
        quiet()
        require(authenticate() == (pin, manifest) and test["verify_inputs"](audit, pin) == (files, hashes)
                and snapshot() == state["boot"] and inventory(command, names) == (set(), baseline),
                "Enrollment inputs changed")
        command(*pm, "--noconfirm", *exact, "--", *files)
        interrupt("after")
    quiet()
    validate_done(audit, test, hashes, expected, baseline)
    verify_backup(BASE / "backup", old)
    require(snapshot() == state["boot"] and authenticate() == (pin, manifest), "Changed boot or release")
    if action != "verified":
        os.sync()
        record(JOURNAL, state | {"stage": "verified"})
    print("ENROLL_VERIFIED", manifest, flush=True)


def qualify(audit, test, authenticate, snapshot, interrupt):
    """Only accessible from the dedicated offline test guest."""
    require(os.geteuid() == os.getegid() == 0, "Root required")
    require(test["command"]("/usr/bin/systemd-detect-virt").strip() in ("qemu", "kvm")
            and test["command"]("/usr/bin/findmnt", "-no", "UUID", "/").strip()
            == read(Path("/lab/vm-token")).decode().strip()
            and os.listdir("/sys/class/net") == ["lo"], "Disposable VM required")
    os.umask(0o077)
    trusted(LOCK.parent, True)
    fd = os.open(LOCK, os.O_NOFOLLOW | os.O_RDWR | os.O_CREAT | os.O_NONBLOCK, 0o600)
    try:
        require(stat.S_IMODE(trusted(LOCK).st_mode) == 0o600, "Unsafe operation lock")
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        quiet()
        # This prevents old O_EXCL acquisition without opening the kernel update gate.
        marker = os.open(ACTIVE, os.O_EXCL | os.O_CREAT | os.O_NOFOLLOW | os.O_WRONLY, 0o600)
        try:
            run_locked(audit, test, authenticate, snapshot, interrupt)
        finally:
            os.close(marker)
            ACTIVE.unlink()
    finally:
        os.close(fd)


if __name__ == "__main__":
    raise SystemExit("Production enrollment disabled. Only the isolated qualification VM is supported.")
