"""Run only on the offline test image after verifying the signed UKI."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess

lab = Path("/lab")
test = runpy.run_path("/lab/qualify-enrollment.py")
audit = runpy.run_path("/lab/audit-preview.py")
record = Path("/var/lib/visor/secure-boot/image.json")


def snapshot():
    subprocess.run(["visor-secure-boot", "status", "--check"], check=True)
    target = Path(json.loads(record.read_text())["target"])
    subprocess.run(["sbverify", "--cert", "/vm.crt", target], check=True)
    data = {}
    for path in sorted(Path("/boot").rglob("*")):
        if path.is_file():
            with path.open("rb") as stream:
                data[str(path)] = hashlib.file_digest(stream, "sha256").hexdigest()
    return record.read_bytes(), data


os.chdir("/lab/delivery/initial")
test["OPERATION"].touch(mode=0o600, exist_ok=True)
test["migrate"](audit, (lab / "delivery/pin").read_text().strip(), snapshot)
print("VM_VERIFIED 31 legacy backups, only two signed packages, unchanged ESP file hashes and UKI record")
