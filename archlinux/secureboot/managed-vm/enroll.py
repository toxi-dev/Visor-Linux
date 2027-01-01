"""Trusted test image loader. Authenticate the release before importing its code."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import signal
import subprocess

lab = Path("/lab")
release = lab / "delivery/initial"
trust = Path("/etc/visor")
loader = runpy.run_path("/lab/release-pin.py")
verify = loader["verify"]
manifest = release / "bootstrap.json"
names = ("visor-system-tools", "visor-desktop-home")
version = "2027.01.01.2-1"


def unique(items):
    if len(dict(items)) != len(items):
        raise ValueError("Duplicate manifest fields")
    return dict(items)


def authenticate():
    pin = verify(manifest)
    raw = manifest.read_bytes()
    data = json.loads(raw, object_pairs_hook=unique)
    files = ["audit-preview.py", "qualify-enrollment.py", "enrollment.py",
             "release-pin.py", "03-visor-release.hook", "SHA256SUMS", "SHA256SUMS.sig"]
    for name in names:
        package = f"{name}-{version}-any.pkg.tar.zst"
        files.extend((package, package + ".sig"))
    expected = {}
    for item in files:
        path = release / item
        regular(path)
        expected[item] = hashlib.sha256(path.read_bytes()).hexdigest()
    if data != {"schema": 1, "fingerprint": pin, "version": version, "files": expected}:
        raise ValueError("Bootstrap release mismatch")
    return pin, hashlib.sha256(raw).hexdigest()


seed_at_start = []


def snapshot():
    record = Path("/var/lib/visor/secure-boot/image.json")
    regular(record)
    root = (lab / "vm-token").read_text().strip()
    target = Path("/boot/EFI/Linux") / f"visor-{root}.efi"
    data = json.loads(record.read_text(), object_pairs_hook=unique)
    if data["target"] != str(target):
        raise ValueError("Wrong managed image")
    files = {}
    for path in sorted(Path("/boot").rglob("*")):
        if path.is_symlink():
            raise ValueError("Unexpected boot link")
        if path.is_file():
            with path.open("rb") as stream:
                files[str(path)] = hashlib.file_digest(stream, "sha256").hexdigest()
    # systemd-boot rotates this entropy file at boot. Compare it within
    # one invocation only. Never persist the seed or its digest.
    seed = files.pop("/boot/loader/random-seed", None)
    if not seed_at_start:
        seed_at_start.append(seed)
    elif seed_at_start[0] != seed:
        raise ValueError("Boot seed changed during enrollment")
    if data["image"] != files[str(target)]:
        raise ValueError("Unexpected UKI content")
    subprocess.run(["/usr/bin/sbverify", "--cert", "/vm.crt", target], check=True)
    return {"record": hashlib.sha256(record.read_bytes()).hexdigest(), "files": files}


first_attempt = not os.path.lexists("/var/lib/visor/enrollment")


def interrupt(point):
    if (point == "before" and first_attempt) or point == "after":
        print("VM_ENROLL_KILL", point, flush=True)
        os.kill(os.getpid(), signal.SIGKILL)


regular = loader["regular"]
if os.geteuid() != 0 or not (lab / "vm-token").is_file():
    raise SystemExit("Disposable VM only")
os.chdir(release)
authenticate()
core = runpy.run_path("enrollment.py")
test = runpy.run_path("qualify-enrollment.py")
audit = runpy.run_path("audit-preview.py")
core["qualify"](audit, test, authenticate, snapshot, interrupt)
print("VM_VERIFIED 31 legacy backups, only two signed packages, unchanged ESP file hashes and UKI record")
