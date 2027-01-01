#!/usr/bin/python3 -IB
"""Stage or verify a local Home maintenance kit. No system transaction mode."""
import argparse
import hashlib
import io
import resource
import json
import os
from pathlib import Path
import re
import runpy
import stat
import subprocess
import sys
import tarfile
import tempfile
from urllib.parse import urlsplit

LOADER = "maintenance-kit.py"
HELPERS = (LOADER, "audit-preview.py", "enrollment.py", "release-pin.py", "03-visor-release.hook")
PACKAGES = ("visor-system-tools", "visor-desktop-home")
MANIFEST = "maintenance.json"


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def unique(pairs):
    obj = dict(pairs)
    check(len(obj) == len(pairs), "Duplicate manifest fields")
    return obj


def inputs(args):
    check(re.fullmatch("[0-9A-F]{40}", args.fingerprint), "Expected independently verified primary fingerprint")
    check(re.fullmatch("[a-f0-9]{40}", args.commit), "Expected complete release source commit")
    check(re.fullmatch(r"20[0-9]{2}\.[0-9]{2}\.[0-9]{2}\.[1-9][0-9]*-[1-9][0-9]*", args.version),
          "Expected release version including pkgrel")
    parts = urlsplit(args.url)
    check(re.fullmatch(r"https://[a-z0-9.-]+(?:/[a-zA-Z0-9._-]+)*/repo/x86_64", args.url)
          and all(label and not label.startswith("-") and not label.endswith("-")
                  for label in parts.hostname.split("."))
          and not {"..", "."}.intersection(parts.path.split("/")), "Use an explicit HTTPS repository URL")
    check(args.keyring.is_absolute() and not args.keyring.is_relative_to(args.kit),
          "Supply an independent absolute public keyring path")
    check(args.kit.is_absolute() and args.kit.resolve() == args.kit, "Use a canonical kit path")
    read(args.keyring)


def read(path):
    st = path.lstat()
    check(path.is_absolute() and path.resolve(strict=True) == path and stat.S_ISREG(st.st_mode)
          and st.st_nlink == 1 and 0 < st.st_size <= 32 << 20, f"Unsafe artifact {path.name}")
    return path.read_bytes()


def sha(path):
    return hashlib.sha256(read(path)).hexdigest()


def verify_signature(path, args):
    signature = path.with_name(path.name + ".sig")
    read(path)
    read(signature)
    result = subprocess.run(["/usr/bin/gpgv", "--keyring", args.keyring, "--status-fd=1",
                             "--", signature, path], capture_output=True, timeout=30,
                            stdin=subprocess.DEVNULL, env={"LC_ALL": "C", "PATH": "/usr/bin"})
    status = [line.split() for line in result.stdout.splitlines() if line.startswith(b"[GNUPG:] ")]
    matches = [row[-1] for row in status if len(row) >= 12 and row[1] == b"VALIDSIG"]
    invalid = (b"REVKEYSIG", b"EXPKEYSIG", b"EXPSIG", b"ERRSIG", b"NO_PUBKEY", b"BADSIG")
    check(not result.returncode and matches == [args.fingerprint.encode()]
          and not any(row[1] in invalid for row in status if len(row) > 1),
          f"Unexpected signer or invalid signature on {path.name}")


def packages(args):
    return {f"{name}-{args.version}-any.pkg.tar.zst": name for name in PACKAGES}


def signed_files(args):
    return ["release-manifest.json", "visor.db", *packages(args)]


def details(folder, args):
    files = [*HELPERS, LOADER + ".sig"]
    for item in signed_files(args):
        files.extend([item, item + ".sig"])
    return {"schema": 1, "edition": "home", "execute": False, "url": args.url,
            "primary": args.fingerprint, "source": args.commit, "version": args.version,
            "artifacts": {name: sha(folder / name) for name in files}}


def verify_release(folder, args):
    for name in signed_files(args):
        verify_signature(folder / name, args)
    manifest = json.loads(read(folder / "release-manifest.json"), object_pairs_hook=unique)
    check(manifest["schema"] == 1 and manifest["source_commit"] == args.commit
          and manifest["signing_primary_fingerprint"] == args.fingerprint, "Unexpected release identity")
    for item in ("visor.db", *packages(args)):
        for suffix in ("", ".sig"):
            name = item + suffix
            published = manifest["artifacts"][name]
            check(published["sha256"] == sha(folder / name)
                  and published["size"] == (folder / name).stat().st_size, "Artifact mismatch")
    for filename, name in packages(args).items():
        check(manifest["packages"][filename] == {"name": name, "version": args.version,
              "sha256": sha(folder / filename)}, "Package manifest mismatch")


def inspect_archive(path, name, expected, version):
    data = {}
    metadata = []
    folders = {str(p) for item in expected for p in Path(item).parents}
    # Debian 13 predates tarfile zstd support. Bound decompressed output
    # in anonymous memory and reject oversized archives before parsing.
    def limit_output():
        resource.setrlimit(resource.RLIMIT_FSIZE, (32 << 20, 32 << 20))

    with os.fdopen(os.memfd_create("visor-archive"), "w+b") as tmp:
        subprocess.run(["/usr/bin/zstd", "-dc", "-M64MB", "--", path], check=True,
                       stdin=subprocess.DEVNULL, stdout=tmp, timeout=30,
                       preexec_fn=limit_output, env={"LC_ALL": "C"})
        tmp.seek(0)
        archive = io.BytesIO(tmp.read())
    with tarfile.open(fileobj=archive, mode="r:") as package:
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
    for field, value in (("pkgname", name), ("pkgver", version), ("arch", "any")):
        check([line for line in metadata if line.startswith(field + " = ")] == [field + " = " + value],
              "unexpected package identity")
    check(not any(line.startswith(("conflict =", "replaces =", "provides =")) for line in metadata),
          "unexpected package relationships")
    return data


def verify(folder, args):
    verify_signature(folder / LOADER, args)
    verify_signature(folder / MANIFEST, args)
    expected = details(folder, args)
    check({p.name for p in folder.iterdir()} == set(expected["artifacts"]) | {MANIFEST, MANIFEST + ".sig"},
          "Missing or extra kit files")
    found = json.loads(read(folder / MANIFEST), object_pairs_hook=unique)
    check(found == expected and found["execute"] is False, "Kit identity or content changed")
    verify_release(folder, args)
    # No imported helper comes from the unverified delivery. Use the
    # independent reviewed verifier's local allowlist.
    here = Path(__file__).resolve().parent
    for name in HELPERS:
        check(sha(here / name) == expected["artifacts"][name], f"Reviewed helper differs: {name}")
    audit = runpy.run_path(str(here / "audit-preview.py"))
    for filename, name in packages(args).items():
        tools = name == PACKAGES[0]
        mapping = audit["FILES" if tools else "DESKTOP"]
        marker = audit["MARKER" if tools else "DESKTOP_MARKER"]
        modes = {k: v[0] for k, v in mapping.items()} | {marker: 0o644}
        data = inspect_archive(folder / filename, name, modes, args.version)
        check(data[marker] == hashlib.sha256((args.version + "\n").encode()).hexdigest(),
              "Release marker mismatch")
    print(f"Verified Home kit {args.version} for {args.url}. Physical enrollment disabled.")


def sign(path, args):
    subprocess.run(["/usr/bin/gpg", "--batch", "--local-user", args.fingerprint,
                    "--detach-sign", "--", path], check=True)
    verify_signature(path, args)


def stage(args):
    check(os.geteuid() != 0 and not os.path.lexists(args.kit), "Use a non-root signer and a new kit directory")
    check(args.source and args.source.is_absolute() and not args.keyring.is_relative_to(args.source),
          "Public trust must be independent of the release directory")
    here = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(dir=args.kit.parent) as tmp:
        folder = Path(tmp) / "kit"
        folder.mkdir(mode=0o700)
        for name in HELPERS:
            (folder / name).write_bytes(read(here / name))
        for name in signed_files(args):
            for suffix in ("", ".sig"):
                item = name + suffix
                (folder / item).write_bytes(read(args.source / item))
        verify_release(folder, args)
        sign(folder / LOADER, args)
        (folder / MANIFEST).write_text(json.dumps(details(folder, args), sort_keys=True, indent=2) + "\n")
        sign(folder / MANIFEST, args)
        verify(folder, args)
        check(not os.path.lexists(args.kit), "Destination appeared")
        folder.rename(args.kit)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("mode", choices=("stage", "verify"))
    for key in ("fingerprint", "url", "commit", "version"):
        parser.add_argument("--" + key, required=True)
    parser.add_argument("--keyring", required=True, type=Path)
    parser.add_argument("--kit", required=True, type=Path)
    parser.add_argument("--source", type=Path, help="local signed repository snapshot for staging")
    args = parser.parse_args()
    inputs(args)
    if args.mode == "stage":
        stage(args)
    else:
        verify(args.kit, args)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError, tarfile.TarError, subprocess.SubprocessError) as exc:
        sys.exit(f"Maintenance kit refused: {exc}")
