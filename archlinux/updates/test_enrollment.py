"""Storage failures and reconciliation decisions, without real packages or disks."""
from pathlib import Path
import json
import os
import runpy
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch


core = runpy.run_path(str(Path(__file__).with_name("enrollment.py")))
pin = runpy.run_path(str(Path(__file__).with_name("release-pin.py")))


class Recovery(unittest.TestCase):
    def setUp(self):
        self.expected = {"visor-system-tools 1", "visor-desktop-home 1"}
        self.decide = core["state_for"]

    def test_intact_original_requires_revalidation(self):
        for stage in ("prepared", "adopting"):
            self.assertEqual(self.decide(stage, set(), self.expected), "resume")

    def test_only_exact_adoption_can_finish(self):
        self.assertEqual(self.decide("adopting", self.expected, self.expected), "finish")
        self.assertEqual(self.decide("verified", self.expected, self.expected), "verified")

    def test_inconsistent_stages(self):
        for stage, installed in (("verified", set()), ("prepared", self.expected),
                                 ("unknown", set()), ("adopting", {"visor-system-tools 1"}),
                                 ("adopting", {"visor-desktop-home 2", "visor-system-tools 1"})):
            with self.subTest(stage=stage, installed=installed), self.assertRaises(ValueError):
                self.decide(stage, installed, self.expected)

    def test_durable_replace_preserves_old_state_on_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "journal"
            core["record"](path, {"stage": "prepared"})
            with patch.object(os, "replace", side_effect=OSError("interrupted")), self.assertRaises(OSError):
                core["record"](path, {"stage": "adopting"})
            self.assertEqual(json.loads(path.read_bytes()), {"stage": "prepared"})
            core["record"](path, {"stage": "verified"})
            self.assertEqual(json.loads(path.read_bytes()), {"stage": "verified"})
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_failed_sync_never_publishes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "journal"
            with patch.object(os, "fsync", side_effect=OSError("disk full")), self.assertRaises(OSError):
                core["record"](path, {"stage": "adopting"})
            self.assertFalse(path.exists())

    def test_duplicate_fields_rejected(self):
        with self.assertRaises(ValueError):
            json.loads('{"stage":"prepared","stage":"verified"}', object_pairs_hook=core["unique"])

    def test_storage_limits(self):
        fs = SimpleNamespace(f_flag=0, f_bavail=100, f_frsize=1024, f_files=1000, f_favail=300)
        with patch.object(os, "statvfs", return_value=fs):
            core["check_free"](["/"], 102400)
            with self.assertRaises(ValueError):
                core["check_free"](["/"], 102401)
            fs.f_favail = 0
            with self.assertRaises(ValueError):
                core["check_free"](["/"], 1)
            fs.f_flag = os.ST_RDONLY
            with self.assertRaises(ValueError):
                core["check_free"](["/"], 1)

    def test_unsafe_parents_and_links(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "unsafe"
            path.symlink_to("/nonexistent")
            for fn in (core["trusted"], pin["regular"]):
                with self.assertRaises(ValueError):
                    fn(path)
                with self.assertRaises(ValueError):
                    fn(Path("relative"))
                with self.assertRaises(ValueError):
                    fn(Path("/var/../root"))

    def test_process_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = Path(tmp)
            (proc / "comm").write_text("python3")
            (proc / "cmdline").write_bytes(b"python3\\0/usr/local/bin/visor-secure-update\\0".replace(b"\\0", b"\0"))
            with patch.object(Path, "glob", return_value=[proc]), patch.object(os.path, "lexists", return_value=False):
                with self.assertRaisesRegex(ValueError, "Competing"):
                    core["quiet"]()

    def test_production_cli_never_executes(self):
        result = subprocess.run(["/usr/bin/python3", "-IB", Path(__file__).with_name("enrollment.py"),
                                 "--execute"], capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"Production enrollment disabled", result.stderr)


class Revalidation(unittest.TestCase):
    def setUp(self):
        self.functions = core["validate_done"].__globals__
        self.audit = {"FILES": {"tool": (0o755, "old")}, "DESKTOP": {"art": (0o644, "old")},
                      "MARKER": "tools-marker", "DESKTOP_MARKER": "desktop-marker"}
        self.rows = {"tools 1", "desktop 1"}
        self.payload = {k: core["digest"](b"new") for k in ("tool", "art", "tools-marker", "desktop-marker")}
        self.baseline = core["digest"](b"base 1")
        self.owner = "tools"
        self.extra = ""

    def command(self, _, option, *args):
        if option == "-Q":
            return "base 1\ntools 1\ndesktop 1"
        if option == "-Qlq":
            return "/tool\n/tools-marker" + self.extra if args[0] == "tools" else "/art\n/desktop-marker"
        if option == "-Qoq":
            return self.owner if "/tool" in args else "desktop"
        if option == "-Qkk":
            return "fixture verified"
        raise AssertionError(option)

    def verify(self):
        def info(path):
            return SimpleNamespace(st_mode=0o755 if path.name == "tool" else 0o644)
        with patch.dict(self.functions, trusted=info, read=lambda _: b"new"):
            core["validate_done"](self.audit, {"command": self.command, "NAMES": ("tools", "desktop")},
                                  self.payload, self.rows, self.baseline)

    def test_exact_payload(self):
        self.verify()

    def test_foreign_owner(self):
        self.owner = "other"
        with self.assertRaisesRegex(ValueError, "owner"):
            self.verify()

    def test_extra_member(self):
        self.extra = "\n/boot/vmlinuz-linux"
        with self.assertRaisesRegex(ValueError, "ownership"):
            self.verify()

    def test_changed_package_inventory(self):
        self.baseline = "unexpected"
        with self.assertRaisesRegex(ValueError, "drift"):
            self.verify()

    def test_wrong_marker(self):
        self.payload["desktop-marker"] = core["digest"](b"other")
        with self.assertRaisesRegex(ValueError, "payload"):
            self.verify()

    def test_modified_backup(self):
        with patch.dict(self.functions, trusted=lambda *a: SimpleNamespace(st_mode=0o755),
                        read=lambda _: b"tampered"):
            with self.assertRaisesRegex(ValueError, "Backup mismatch"):
                core["verify_backup"](Path("/backup"), {"tool": (0o755, core["digest"](b"original"))})


class PinnedRelease(unittest.TestCase):
    def verify(self, records, code=0):
        primary = "F" * 40
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "pin"
            path.write_text(primary + "\n")
            with patch.dict(pin["verify"].__globals__, regular=lambda *args: None), \
                    patch.object(subprocess, "run", return_value=SimpleNamespace(
                        returncode=code, stdout=records.encode())):
                return pin["verify"](Path("/fixture/db"), Path("/fixture/ring"), path)

    def test_gpgv_primary_for_signing_subkey(self):
        record = "[GNUPG:] VALIDSIG " + "A"*40 + " 2027-01-01 1 0 4 0 22 8 00 " + "F"*40 + "\n"
        self.assertEqual(self.verify(record), "F"*40)
        for status in ("EXPKEYSIG", "BADSIG", "REVKEYSIG", "EXPSIG", "NO_PUBKEY"):
            with self.subTest(status=status), self.assertRaises(ValueError):
                self.verify(record + "[GNUPG:] " + status + " ignored\n")

    def test_bad_wrong_and_ambiguous_signatures(self):
        record = "[GNUPG:] VALIDSIG " + "F"*40 + " 2027-01-01 1 0 4 0 22 8 00 " + "F"*40 + "\n"
        for data, code in ((record, 1), ("", 0), (record*2, 0), (record.replace("F", "A"), 0)):
            with self.assertRaises(ValueError):
                self.verify(data, code)
