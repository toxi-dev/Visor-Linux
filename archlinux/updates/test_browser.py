"""Offline browser updater checks using a signed public release and temporary files."""

from contextlib import redirect_stdout
import hashlib
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from io import BytesIO, StringIO
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch


HERE = Path(__file__).parent


def load(name, file):
    loader = SourceFileLoader(name, str(file))
    module = module_from_spec(spec_from_loader(name, loader))
    loader.exec_module(module)
    return module


release = load("cyphra_release", HERE.parent / "browser/verify-release.py")
with patch.dict(sys.modules, cyphra_release=release), patch.object(sys, "path", sys.path.copy()):
    updater = load("visor_cyphra_update", HERE / "visor-cyphra-update")


# https://github.com/toxi-dev/Cyphra-Home/releases/download/v0.9.3/cyphra-update.json
HOME = (
    b'{"algorithm":"ECDSA-P256-SHA256","keyId":"cyphra-home-release-2026-01","payload":"eyJhc3'
    b'NldHMiOnsibGludXgteDY0Ijp7Im5hbWUiOiJDeXBocmEtSG9tZS0wLjkuMy1saW51eC14NjQudGFyLmd6Iiwic2'
    b'hhMjU2IjoiYTA4ZTJlMGIxYjg4OGEyMWYyMGE3M2I0ZTk5M2U0ZDA4Yjk4ODE0MzhjMTU0NzE5YTM0NzFjY2Y5Mj'
    b'Y5MmExYiIsInNpemUiOjE2NjMxMzc3Mn0sIndpbi14NjQiOnsibmFtZSI6IkN5cGhyYS1Ib21lLTAuOS4zLXdpbi'
    b'14NjQuZXhlIiwic2hhMjU2IjoiM2Q2MTU4YjQzOTU4ZTE0YmRkNzI3OTcyZDg3MjYwMjEyODBhODE5MTA1MDQ0MW'
    b'U2Mjg2NTliYTRiZDFiY2QyYyIsInNpemUiOjExOTI0NjA0M319LCJwdWJsaXNoZWQiOiIyMDI2LTEyLTMwVDIxOj'
    b'MyOjE0WiIsInJlcG9zaXRvcnkiOiJ0b3hpLWRldi9DeXBocmEtSG9tZSIsInNjaGVtYSI6MSwidGFnIjoidjAuOS'
    b'4zIiwidmVyc2lvbiI6IjAuOS4zIn0","signature":"jCj5sNebgoyMGGu2DcT75JsveDriFW7g_M3w1aah21wa'
    b'0ZsZz_0rjG-ULQ1U_TB3oPugEKkWIoN-E1iik2NAeQ"}'
)


class ReleaseTests(unittest.TestCase):
    def test_signed_linux_asset(self):
        version, asset = release.signed_asset("Home", HOME)
        self.assertEqual(version, "0.9.3")
        self.assertEqual(asset["name"], "Cyphra-Home-0.9.3-linux-x64.tar.gz")
        self.assertEqual(asset["size"], 166313772)
        self.assertEqual(asset["sha256"], "a08e2e0b1b888a21f20a73b4e993e4d08b9881438c154719a3471ccf92692a1b")

    def test_signature_covers_payload(self):
        for field in ("signature", "payload"):
            manifest = json.loads(HOME)
            manifest[field] = "A" + manifest[field][1:]
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "signature"):
                release.signed_asset("Home", json.dumps(manifest))

    def test_cross_edition_manifest_rejected(self):
        with self.assertRaisesRegex(ValueError, "key"):
            release.signed_asset("Public", HOME)
        manifest = json.loads(HOME)
        manifest["keyId"] = release.TRUSTED_EDITIONS["Public"][1]
        with self.assertRaisesRegex(ValueError, "signature"):
            release.signed_asset("Public", json.dumps(manifest))

    def test_rejects_oversized_manifest_before_verification(self):
        with self.assertRaisesRegex(ValueError, "oversized"):
            release.signed_asset("Home", HOME.ljust(65537))

    def test_release_archive_name_and_length(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            (folder / "cyphra-update.json").write_bytes(HOME)
            with self.assertRaisesRegex(ValueError, "name"):
                release.verify(folder / "Cyphra-Home-0.9.3-linux-x64.tar.gz.bak")
            file = folder / "Cyphra-Home-0.9.3-linux-x64.tar.gz"
            file.write_bytes(b"short")
            with self.assertRaisesRegex(ValueError, "size"):
                release.verify(file)

    def test_numeric_version_order_and_strict_syntax(self):
        self.assertGreater(release.version_code("0.10.0"), release.version_code("0.9.3"))
        for value in ("0.9.03", "0.9.3/../other", "0.9", "0.9.3-rc", None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                release.version_code(value)


class ArchiveTests(unittest.TestCase):
    def test_copy_requires_exact_digest_and_length(self):
        data = b"abc"
        asset = {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}
        output = BytesIO()
        updater.copy_checked(BytesIO(data), output, asset)
        self.assertEqual(output.getvalue(), data)
        for sample in (b"ab", b"abcd", b"abd"):
            with self.subTest(sample=sample), self.assertRaises(ValueError):
                updater.copy_checked(BytesIO(sample), BytesIO(), asset)

    def test_rejects_unsafe_archive_members(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            work = root / "work"
            work.mkdir()
            archive = root / "release.tar.gz"
            for name, kind in (
                ("Cyphra/../../escape", tarfile.REGTYPE),
                (str(root / "escape"), tarfile.REGTYPE),
                ("Other/launcher", tarfile.REGTYPE),
                ("Cyphra/link", tarfile.SYMTYPE),
                ("Cyphra/link", tarfile.LNKTYPE),
                ("Cyphra/pipe", tarfile.FIFOTYPE),
            ):
                with self.subTest(name=name, kind=kind):
                    member = tarfile.TarInfo(name)
                    member.type = kind
                    if member.issym() or member.islnk():
                        member.linkname = "../../escape"
                    with tarfile.open(archive, "w:gz") as bundle:
                        bundle.addfile(member)
                    with self.assertRaisesRegex(ValueError, "archive layout"):
                        updater.unpack(archive, work)
                    self.assertFalse((root / "escape").exists())
                    self.assertFalse(any(work.iterdir()))

    def test_extracts_regular_files_without_special_permissions(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            archive = root / "release.tar.gz"
            with tarfile.open(archive, "w:gz") as bundle:
                for name, mode in (("runtime/launcher", 0o6777), ("settings", 0o666)):
                    member = tarfile.TarInfo("Cyphra/" + name)
                    member.mode = mode
                    member.size = 3
                    bundle.addfile(member, BytesIO(b"abc"))
            app = updater.unpack(archive, root)
            self.assertEqual((app / "runtime/launcher").read_bytes(), b"abc")
            self.assertEqual((app / "runtime/launcher").stat().st_mode & 0o7777, 0o755)
            self.assertEqual((app / "settings").stat().st_mode & 0o7777, 0o644)


class ReviewTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(updater, "APP", root / "Cyphra"))
        self.enterContext(patch.object(updater, "LIVE", root / "live"))
        updater.APP.mkdir()
        (updater.APP / "cyphra.json").write_text(json.dumps({
            "name": "Cyphra", "edition": "home", "version": "0.9.2",
            "repository": "toxi-dev/Cyphra-Home",
        }))
        self.enterContext(patch.object(updater.os, "geteuid", return_value=1000))
        # Isolate all external updater actions. Only the verifier runs real OpenSSL.
        self.process = self.enterContext(patch.object(updater, "subprocess"))
        self.prompt = self.enterContext(patch("builtins.input"))
        self.closed = self.enterContext(patch.object(updater, "require_closed"))
        self.fetch = self.enterContext(patch.object(updater, "fetch", side_effect=self.fetch_manifest))
        self.output = self.enterContext(redirect_stdout(StringIO()))

    def fetch_manifest(self, url, limit, output):
        self.assertEqual(url, "https://github.com/toxi-dev/Cyphra-Home/releases/latest/download/cyphra-update.json")
        self.assertEqual(limit, 65536)
        output.write(HOME)
        output.seek(0)

    def test_check_only_fetches_signed_metadata(self):
        updater.review(check=True)
        self.assertIn("0.9.3", self.output.getvalue())
        self.fetch.assert_called_once()
        self.closed.assert_not_called()
        self.prompt.assert_not_called()
        self.process.run.assert_not_called()
        self.assertEqual(updater.installed(updater.APP), ("Home", "0.9.2"))

    def test_repository_mismatch_stops_before_network(self):
        (updater.APP / "cyphra.json").write_text(json.dumps({
            "name": "Cyphra", "edition": "home", "version": "0.9.2",
            "repository": "toxi-dev/Cyphra",
        }))
        with self.assertRaisesRegex(ValueError, "unrecognized"):
            updater.review(check=True)
        self.fetch.assert_not_called()
        self.process.run.assert_not_called()

    def test_current_or_newer_version_does_not_prompt(self):
        for version in ("0.9.3", "0.10.0"):
            with self.subTest(version=version), patch.object(updater, "installed", return_value=("Home", version)):
                updater.review(check=False)
        self.assertEqual(self.fetch.call_count, 2)
        self.closed.assert_not_called()
        self.prompt.assert_not_called()
        self.process.run.assert_not_called()

    def test_offline_boot_never_checks_network(self):
        updater.LIVE.mkdir()
        with patch.object(Path, "read_text", return_value="quiet systemd.mask=NetworkManager.service"):
            with self.assertRaisesRegex(ValueError, "offline"):
                updater.review(check=True)
        self.fetch.assert_not_called()
        self.process.run.assert_not_called()
