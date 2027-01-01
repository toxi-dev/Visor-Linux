#!/usr/bin/python3 -IB
"""Destructive integration test for a disposable, offline Arch container ONLY."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import stat
import subprocess
import sys
import tarfile

VERSION = "2027.01.01.2-1"
NAMES = ("visor-system-tools", "visor-desktop-home")
OPERATION = Path("/run/visor-secure-update.lock")
ACTIVE = Path("/run/visor-secure-update.active")
STATE = Path("/var/lib/visor/secure-boot")
BUSY = (Path("/var/lib/pacman/db.lck"), STATE / "pending.json", STATE / "update-transaction.json")
IMAGE = Path("/fixture-esp/EFI/Linux/test.efi")
RECORD = STATE / "image.json"


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def command(*args):
    return subprocess.check_output(args, text=True, stdin=subprocess.DEVNULL)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def signature(path, pin):
    result = subprocess.run(["gpg", "--batch", "--no-auto-key-retrieve", "--status-fd=1",
                             "--verify", str(path) + ".sig", path], text=True, capture_output=True)
    signers = [line.split()[-1] for line in result.stdout.splitlines()
               if line.startswith("[GNUPG:] VALIDSIG ")]
    check(result.returncode == 0 and signers == [pin], "unexpected signature")


def inspect_archive(path, name, expected):
    data = {}
    metadata = []
    folders = {str(p) for item in expected for p in Path(item).parents}
    with tarfile.open(path, "r:zst") as package:
        seen = set()
        for member in package:
            key = member.name
            check(key not in seen and len(seen) < 100, "duplicate or excessive archive members")
            seen.add(key)
            check(member.uid == member.gid == 0 and not member.mode & 0o7022, "unsafe archive mode")
            if member.isdir():
                check(key in folders, "unexpected directory")
                continue
            check(member.isfile() and member.size <= 2**20, "unsafe package entry")
            if key in (".MTREE", ".BUILDINFO"):
                continue
            content = package.extractfile(member).read()
            if key == ".PKGINFO":
                metadata = content.decode().splitlines()
                continue
            check(key in expected and member.mode == expected[key], "unexpected payload")
            data[key] = hashlib.sha256(content).hexdigest()
    check(data.keys() == expected.keys(), "missing package entry")
    for field, value in (("pkgname", name), ("pkgver", VERSION), ("arch", "any")):
        check([line for line in metadata if line.startswith(field + " = ")] == [field + " = " + value],
              "unexpected package identity")
    check(not any(line.startswith(("conflict =", "replaces =", "provides =")) for line in metadata),
          "unexpected package relationships")
    return data


def verify_inputs(audit, pin):
    check(re.fullmatch("[0-9A-F]{40}", pin), "pin format")
    policy = set(command("pacman-conf", "LocalFileSigLevel").splitlines())
    check(policy == {"PackageRequired", "PackageTrustedOnly"}, "local policy")
    manifest = Path("SHA256SUMS")
    signature(manifest, pin)
    files = [Path(f"{name}-{VERSION}-any.pkg.tar.zst") for name in NAMES]
    expected = []
    payload = {}
    for name, path, mapping, marker in zip(NAMES, files, (audit["FILES"], audit["DESKTOP"]),
                                            (audit["MARKER"], audit["DESKTOP_MARKER"]), strict=True):
        check(stat.S_ISREG(path.lstat().st_mode), "unsafe input")
        signature(path, pin)
        expected.append(f"{sha(path)}  {path}")
        modes = {k: v[0] for k, v in mapping.items()} | {marker: 0o644}
        data = inspect_archive(path, name, modes)
        check(data[marker] == hashlib.sha256((VERSION + "\n").encode()).hexdigest(), "marker")
        payload.update(data)
    check(manifest.read_text().splitlines() == expected, "wrong manifest hash or version")
    return files, payload


def unchanged():
    record = RECORD.read_bytes()
    check(json.loads(record) == {"image": sha(IMAGE)}, "boot image mismatch")
    return record, sha(IMAGE)


def migrate(audit, pin, snapshot=unchanged):
    with OPERATION.open("rb") as lock:
        st = os.fstat(lock.fileno())
        check(st.st_uid == 0 and stat.S_IMODE(st.st_mode) == 0o600 and st.st_nlink == 1, "lock mode")
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        check(not any(os.path.lexists(p) for p in BUSY), "transaction in progress")
        # The older updater uses O_EXCL, with no operation lock. Reserve the
        # pathname but never flock ACTIVE: the kernel update gate must DENY.
        fd = os.open(ACTIVE, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            start = snapshot()
            files, hashes = verify_inputs(audit, pin)
            owned = set(command("pacman", "-Qlq").splitlines())
            original = audit["collect"](Path("/"), owned, baseline=audit["HOME"])
            plan = audit["plan"](original, audit["HOME"])
            check(set(plan["existing_conflicts"] + plan["new_paths"]) == set(hashes), "inventory")
            for path in plan["new_paths"]:
                check(not os.path.lexists("/" + path) and "/" + path not in owned, "new file collision")
            before = set(command("pacman", "-Q").splitlines())
            check(not any(row.split()[0] in NAMES for row in before), "already installed")
            # No sync repositories. Dependency resolution is restricted to the
            # installed system and the two locally supplied packages.
            config = Path("local-only.conf")
            config.write_text("[options]\nArchitecture = auto\nSigLevel = Required TrustedOnly\n"
                              "LocalFileSigLevel = Required TrustedOnly\n")
            pm = ["pacman", "--config", config, "-U"]
            # Desktop alone must fail: its tools dependency is absent and
            # the local transaction has no access to a sync repository.
            missing = subprocess.run([*pm, "--noconfirm", "--", files[1]], text=True,
                                     capture_output=True, stdin=subprocess.DEVNULL)
            check(missing.returncode != 0 and "visor-system-tools" in missing.stderr,
                  f"unexpected dependency resolution: {missing!r}")
            print("PASS missing dependency rejected without sync")
            expected = {f"{name} {VERSION}" for name in NAMES}
            rows = command(*pm, "--print", "--print-format", "%n %v", "--", *files).splitlines()
            check(len(rows) == 2 and set(rows) == expected, "unexpected local transaction")
            saved = audit["backup"](original, "/var/lib", audit["HOME"])
            check(all((saved / key).read_bytes() == value for key, value in original.items()), "backup")
            check(not any(os.path.lexists(p) for p in BUSY) and snapshot() == start, "race")
            check(verify_inputs(audit, pin) == (files, hashes), "changed inputs")
            exact = [arg for path in sorted(original) for arg in ("--overwrite", path)]
            command(*pm, "--noconfirm", *exact, "--", *files)
            check(set(command("pacman", "-Q").splitlines()) == before | expected, "package drift")
            check(all(sha(Path("/") / path) == digest for path, digest in hashes.items()), "installed files")
            check(snapshot() == start and not Path("/run/boot-attempt").exists(), "boot touched")
            check(not any(os.path.lexists(p) for p in BUSY), "unexpected update state")
            print(command("pacman", "-Qkk", *NAMES))
        finally:
            os.close(fd)
            ACTIVE.unlink()


def main(pin):
    check(os.geteuid() == 0 and Path("/.dockerenv").exists()
          and command("findmnt", "-no", "FSTYPE", "/").strip() == "overlay"
          and os.listdir("/sys/class/net") == ["lo"] and Path("/fixture/home").is_dir()
          and not Path("/sys/firmware/efi").exists() and not STATE.exists()
          and not Path("/etc/visor/secure-boot-auto.json").exists(), "disposable fixture only")
    check(Path("/etc/os-release").read_text().splitlines() == ["ID=visor", "VARIANT_ID=home"], "fixture OS")
    audit = runpy.run_path("/qualification/audit-preview.py")
    os.umask(0o077)
    OPERATION.touch(mode=0o600, exist_ok=False)
    STATE.mkdir(parents=True)
    IMAGE.parent.mkdir(parents=True)
    IMAGE.write_bytes(b"synthetic UKI fixture")
    RECORD.write_text(json.dumps({"image": sha(IMAGE)}))
    # A pre-transaction canary aborts if the real boot gate targets appear.
    hook = Path("/etc/pacman.d/hooks/04-visor-secure-update.hook").read_text().split("[Action]")[0]
    Path("/etc/pacman.d/hooks/01-test-boot.hook").write_text(hook + """[Action]
Description = Rejecting boot changes in enrollment fixture
When = PreTransaction
Exec = /usr/bin/sh -c "touch /run/boot-attempt && exit 1"
AbortOnFail
""")
    initial = command("pacman", "-Q")
    boot = unchanged()

    def reject(label, reason, signer=pin):
        try:
            migrate(audit, signer)
        except (ValueError, OSError) as error:
            check(reason in str(error), f"unexpected refusal: {error}")
        else:
            raise AssertionError(label)
        check(initial == command("pacman", "-Q") and unchanged() == boot, "negative test mutation")
        print("PASS rejected", label, flush=True)

    with OPERATION.open("rb") as owner:
        fcntl.flock(owner, fcntl.LOCK_EX)
        reject("active secure update", "Resource temporarily unavailable")
    for item in (*BUSY, ACTIVE):
        item.touch(exist_ok=False)
        reject(item.name, "File exists" if item == ACTIVE else "transaction in progress")
        item.unlink()
    policy = Path("/etc/pacman.conf")
    config = policy.read_text()
    policy.write_text(config.replace("LocalFileSigLevel = Required", "LocalFileSigLevel = Optional"))
    reject("optional local signatures", "local policy")
    policy.write_text(config)
    reject("wrong signer", "unexpected signature", "0"*40)
    manifest = Path("SHA256SUMS")
    signature_file = Path("SHA256SUMS.sig")
    original = manifest.read_text()
    original_sig = signature_file.read_bytes()
    for label, bad in (("hash", "0"*64 + original[64:]), ("version", original.replace(VERSION, "2027.01.01.1-1"))):
        manifest.write_text(bad)
        command("gpg", "--batch", "--yes", "--detach-sign", "--output", signature_file, manifest)
        reject("wrong signed " + label, "wrong manifest hash or version")
    manifest.write_text(original)
    signature_file.write_bytes(original_sig)
    signature_path = Path(f"{NAMES[0]}-{VERSION}-any.pkg.tar.zst.sig")
    valid = signature_path.read_bytes()
    signature_path.write_bytes(b"broken signature")
    reject("broken package signature", "unexpected signature")
    signature_path.write_bytes(valid)
    for item in (Path("/usr/local/bin/visor-settings"), Path("/usr/local/bin/visor-update")):
        original = item.read_bytes()
        item.write_bytes(original + b"changed")
        reject("modified " + item.name, "Modified or unknown")
        item.write_bytes(original)
    migrate(audit, pin)
    Path("/etc/pacman.d/hooks/01-test-boot.hook").unlink()
    # Remove only the synthetic marker so the next phase exercises ordinary
    # interactive -Syu. Managed firmware/signing needs a separate VM.
    RECORD.unlink()
    print("PASS enrolled exactly two packages, 31 backups and unchanged synthetic boot image")


if __name__ == "__main__":
    main(sys.argv[1])
