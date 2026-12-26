#!/usr/bin/env python3
"""Check a Cyphra Public Linux release before refreshing the Visor build pin."""

import argparse
import base64
import hashlib
import json
from pathlib import Path
import re

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, utils


# Public edition key, pinned independently of the files being checked.
KEY_ID = "cyphra-public-release-2026-01"
KEY = serialization.load_der_public_key(base64.b64decode(
    "MFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAE3vDDnNPl2fNrTboTKQ5pANzu6vVe"
    "7+vXa19+FZO99arkBpZeb80VuL59U3mSGdAJ3DrVjEeFN7YslweH/fD6Jw=="
))


def decode(value):
    return base64.b64decode(value + "=" * (-len(value) % 4), altchars=b"-_", validate=True)


def verify(archive):
    manifest = json.loads(archive.with_name("cyphra-update.json").read_bytes())
    if manifest["keyId"] != KEY_ID or manifest["algorithm"] != "ECDSA-P256-SHA256":
        raise ValueError("unexpected signing key or algorithm")
    payload = decode(manifest["payload"])
    signature = decode(manifest["signature"])
    if len(signature) != 64:
        raise InvalidSignature
    # Upstream supplies raw r || s. The library accepts a DER signature.
    r, s = (int.from_bytes(part, "big") for part in (signature[:32], signature[32:]))
    KEY.verify(utils.encode_dss_signature(r, s), payload, ec.ECDSA(hashes.SHA256()))

    release = json.loads(payload)
    if release["schema"] != 1 or release["repository"] != "toxi-dev/Cyphra":
        raise ValueError("unexpected manifest schema or repository")
    version = release["version"]
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version) or release["tag"] != f"v{version}":
        raise ValueError("unexpected version or release tag")
    asset = release["assets"]["linux-x64"]
    if asset["name"] != f"Cyphra-Public-{version}-linux-x64.tar.gz" or archive.name != asset["name"]:
        raise ValueError("unexpected archive name or edition")
    if archive.stat().st_size != asset["size"]:
        raise ValueError("archive size mismatch")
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
    except InvalidSignature:
        parser.exit(1, "Invalid Cyphra release signature.\n")
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.exit(1, f"Could not verify Cyphra release: {error}\n")
    print(f"version={version}\ndigest={digest}")
