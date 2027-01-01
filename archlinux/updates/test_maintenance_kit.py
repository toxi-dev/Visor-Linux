from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest


kit = runpy.run_path(str(Path(__file__).with_name("maintenance-kit.py")))


class MaintenanceInputs(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name).resolve()
        self.args = SimpleNamespace(
            fingerprint="A" * 40, commit="b" * 40, version="2027.01.01.2-1",
            url="https://toxi-dev.github.io/Visor-Linux/repo/x86_64",
            kit=base / "kit", keyring=base / "independent.gpg")
        self.args.keyring.write_bytes(b"path check only")

    def test_project_pages(self):
        kit["inputs"](self.args)

    def test_endpoint(self):
        for prefix in ("http://host", "https://.", "https://user@host", "https://host/..",
                       "https://host/a#b", "https://host/?token=x", "https://host/%2e"):
            with self.subTest(prefix=prefix), self.assertRaises(ValueError):
                self.args.url = prefix + "/repo/x86_64"
                kit["inputs"](self.args)

    def test_bundle_cannot_supply_trust(self):
        self.args.kit.mkdir()
        self.args.keyring = self.args.kit / "public.gpg"
        self.args.keyring.write_bytes(b"untrusted")
        with self.assertRaises(ValueError):
            kit["inputs"](self.args)

    def test_linked_keyring(self):
        link = self.args.keyring.with_suffix(".link")
        link.symlink_to(self.args.keyring)
        self.args.keyring = link
        with self.assertRaises(ValueError):
            kit["inputs"](self.args)

    def test_duplicate_fields(self):
        with self.assertRaises(ValueError):
            kit["unique"]([("execute", True), ("execute", False)])
