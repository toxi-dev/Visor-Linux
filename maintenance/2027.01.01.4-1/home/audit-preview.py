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


# Home assets rendered by 87826fb317a350adc88127be3953a31be9de6851.
HOME = EARLY + "-home"
DESKTOP_MARKER = "usr/share/visor/desktop-version"
DESKTOP = {
    "usr/local/bin/visor-inspect": (0o755,
        "4a3aa6ede95ec92f558cde4a7cb031d14103645acc44c2a8f885906a66229867"),
    "usr/local/bin/visor-settings": (0o755,
        "70334ac6feb5bd7302769d80f60c9ddab22bbaa6bb938428bf5e140d4047fd52"),
    "usr/share/applications/visor-guide.desktop": (0o644,
        "dcded2df9b6f3d7140e576473d5a680ebf43d47c6934987af4284fd14c54811c"),
    "usr/share/applications/visor-inspect.desktop": (0o644,
        "898f831bc5c14ec965f3f0c9732a33bbe1882070c0131ba1eca51c707b4a859c"),
    "usr/share/applications/visor-settings.desktop": (0o644,
        "7a15376255a097e586621b97acb31e9b1670a615a18e9f90c0a26f327a5f1fe0"),
    "usr/share/color-schemes/VisorDusk.colors": (0o644,
        "103305af7e0383b1ee66718b7bffa78f9ff093c98df8502fb8bb1da2ae0fdd2e"),
    "usr/share/icons/hicolor/scalable/apps/visor.svg": (0o644,
        "2b0d6ca3dd870f9e9adb26f20df22991ceee24717ccfa1116d6ef2ed2eea71e3"),
    "usr/share/kio/servicemenus/visor-inspect.desktop": (0o644,
        "8dfd76769eef045527aa8c33a6f4c57f7948397a993a3f4f89ba723f65acdca9"),
    "usr/share/visor/fastfetch/visor.txt": (0o644,
        "737e3136fcace9fee108defd78f2845fd1527148a545f07f40a65c22b8bee631"),
    "usr/share/visor/guide/Guide.qml": (0o644,
        "b6b8e518fa992526fb8ad43543d0ea3e4a4d2eee51f2c6b6c12cabd28786c8c6"),
    "usr/share/visor/settings/Settings.qml": (0o644,
        "970a14437ac35dd57dbe92da1fc0fc53c0c7138220c99098941e355ee4b2a441"),
    "usr/share/wallpapers/Visor/metadata.json": (0o644,
        "3582bbdb0b2ccb79bd79b398f60d6b1550a7da4aac899511fb3a911e8ea54288"),
    "usr/share/wallpapers/Visor/contents/images/1920x1080.svg": (0o644,
        "526155a84bb0b213b0e868535d91ff6c03f5f36d90706ab876644db1b2f3ed8c"),
    "usr/share/wallpapers/VisorEstuary/metadata.json": (0o644,
        "79dc5240ada84726dce2a3b0a99b437c2364ae22ea048a3986212ccfcdbf95c5"),
    "usr/share/wallpapers/VisorEstuary/contents/images/1920x1080.svg": (0o644,
        "cd8cca593058f8d44548852062e7bb9ce0d253683e25d7defd3255a3973253dd"),
    "usr/share/wallpapers/VisorLagoon/metadata.json": (0o644,
        "6832fc0d33f85c18a1ea26812d2e8480e5c0af41f246c03ea8fbba43898103f7"),
    "usr/share/wallpapers/VisorLagoon/contents/images/1920x1080.svg": (0o644,
        "e58425c2c23c8d27b5860f694c9ac01befbd70be66776091ce58c1f831a81108"),
    "usr/share/wallpapers/VisorOrbit/metadata.json": (0o644,
        "348ccfdd0d4e439b9f6dbddcea4dea1a30a9f89ddd254a484ee54b3aee5f5940"),
    "usr/share/wallpapers/VisorOrbit/contents/images/1920x1080.svg": (0o644,
        "8df725f8c0cf67e2d8641e0db2d6a2f940a03ea8a0f3abd70ec10cde41cd9f7e"),
}


def expected_files(baseline):
    if baseline == HOME:
        return EARLY_FILES | DESKTOP
    if baseline == EARLY:
        return EARLY_FILES
    if baseline == BASE:
        return FILES
    raise ValueError("Unknown preview")


def collect(root, owned, owner=0, baseline=BASE):
    payload = {}
    expected = expected_files(baseline)
    for name in FILES | expected:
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
    additions = (set(FILES) - set(payload)) | {MARKER}
    targets = ["visor/visor-system-tools"]
    if baseline == HOME:
        additions.add(DESKTOP_MARKER)
        targets.append("visor/visor-desktop-home")
    return {"schema": 1, "dry_run": True, "baseline": baseline,
            "targets": targets, "transaction": "inventory-only",
            "existing_conflicts": sorted(payload),
            "new_paths": sorted(additions),
            "execution_enabled": False,
            "requires": ["verified-backup", "trusted-package-and-database",
                         "secure-update-lock-and-journal-continuity"]}


def backup(payload, directory, baseline=BASE):
    expected = expected_files(baseline)
    folder = Path(tempfile.mkdtemp(prefix="visor-preview-", dir=directory))
    for name, data in payload.items():
        copy = folder / name
        copy.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with copy.open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fchmod(stream.fileno(), expected[name][0])
            os.fsync(stream.fileno())
        if hashlib.sha256(copy.read_bytes()).hexdigest() != expected[name][1]:
            raise ValueError("Backup verification failed.")
    (folder / "source-commit" if baseline == BASE else folder / "baseline").write_text(baseline + "\n")
    return folder


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", choices=[BASE, EARLY, HOME], default=BASE)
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
    if args.baseline == HOME:
        if "VARIANT_ID=home" not in Path("/etc/os-release").read_text().splitlines():
            raise ValueError("Expected the Home edition.")
        if "/" + DESKTOP_MARKER in owned or os.path.lexists("/" + DESKTOP_MARKER):
            raise ValueError("Desktop marker already present or owned.")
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
