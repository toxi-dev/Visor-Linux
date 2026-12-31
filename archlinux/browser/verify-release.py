#!/usr/bin/env python3
"""Check a Cyphra Home or Public Linux release before refreshing the Visor build pin."""

import argparse
import base64
import hashlib
import json
from pathlib import Path
import re

import subprocess
import tempfile


# Pin each edition's public signing key independently of the release archive.
# Sources: editions/home.json and editions/public.json in the upstream repositories.
TRUSTED_EDITIONS = {
    "Home": (
        "toxi-dev/Cyphra-Home", "cyphra-home-release-2026-01",
        "MFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAExUAU/CnYxSROwVVOHYaH/sI49xWx"
        "IAjJClutLif6QuPURibalRr1ddGOY1xD7df2kPGtZ3+6B/2dECupt3+u/A==",
    ),
    "Public": (
        "toxi-dev/Cyphra", "cyphra-public-release-2026-01",
        "MFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAE3vDDnNPl2fNrTboTKQ5pANzu6vVe"
        "7+vXa19+FZO99arkBpZeb80VuL59U3mSGdAJ3DrVjEeFN7YslweH/fD6Jw==",
    ),
}


def decode(value):
    return base64.b64decode(value + "=" * (-len(value) % 4), altchars=b"-_", validate=True)


def version_code(value):
    if not isinstance(value, str) or not re.fullmatch(r"(?:0|[1-9][0-9]{0,5})(?:\.(?:0|[1-9][0-9]{0,5})){2}", value):
        raise ValueError("unexpected browser version")
    return tuple(map(int, value.split(".")))


def der_integer(part):
    # The manifest uses fixed-width unsigned integers. OpenSSL expects ASN.1 INTEGER.
    data = part.lstrip(b"\0") or b"\0"
    if data[0] >= 128:
        data = b"\0" + data
    return bytes([2, len(data)]) + data


def signed_asset(edition, envelope):
    repository, key_id, spki = TRUSTED_EDITIONS[edition]
    if len(envelope) > 65536:
        raise ValueError("oversized release manifest")
    manifest = json.loads(envelope)
    if manifest["keyId"] != key_id or manifest["algorithm"] != "ECDSA-P256-SHA256":
        raise ValueError("unexpected signing key or algorithm")
    payload = decode(manifest["payload"])
    signature = decode(manifest["signature"])
    if len(signature) != 64:
        raise ValueError("invalid signature length")
    parts = der_integer(signature[:32]) + der_integer(signature[32:])
    with tempfile.TemporaryDirectory(dir="/tmp") as work:
        key, sig = Path(work) / "key", Path(work) / "signature"
        key.write_bytes(base64.b64decode(spki, validate=True))
        sig.write_bytes(bytes([48, len(parts)]) + parts)
        check = subprocess.run(
            ["/usr/bin/openssl", "dgst", "-sha256", "-keyform", "DER", "-verify", key, "-signature", sig],
            input=payload, capture_output=True, timeout=10, env={"PATH": "/usr/bin"})
        if check.returncode:
            raise ValueError("invalid Cyphra release signature")
    release = json.loads(payload)
    if release["schema"] != 1 or release["repository"] != repository:
        raise ValueError("unexpected manifest schema or repository")
    version = release["version"]
    version_code(version)
    if release["tag"] != f"v{version}":
        raise ValueError("unexpected release tag")
    asset = release["assets"]["linux-x64"]
    if (asset["name"] != f"Cyphra-{edition}-{version}-linux-x64.tar.gz"
            or type(asset["size"]) is not int or not 0 < asset["size"] <= 512 * 1024**2
            or not re.fullmatch("[0-9a-f]{64}", asset["sha256"])):
        raise ValueError("unexpected Linux release asset")
    return version, asset


def verify(archive):
    match = re.fullmatch(r"Cyphra-(Home|Public)-([0-9]+\.[0-9]+\.[0-9]+)-linux-x64\.tar\.gz", archive.name)
    if not match:
        raise ValueError("unexpected archive name or edition")
    edition = match.group(1)
    version, asset = signed_asset(edition, archive.with_name("cyphra-update.json").read_bytes())
    if archive.name != asset["name"] or archive.stat().st_size != asset["size"]:
        raise ValueError("archive name or size mismatch")
    with archive.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    if digest != asset["sha256"]:
        raise ValueError("archive digest mismatch")
    return version, digest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="Linux archive beside its cyphra-update.json")
    try:
        version, digest = verify(parser.parse_args().archive)
    except (OSError, KeyError, TypeError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Could not verify Cyphra release: {error}\n")
    print(f"version={version}\ndigest={digest}")
