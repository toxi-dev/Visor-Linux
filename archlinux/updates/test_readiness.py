"""Offline recovery decisions and hostile records."""
from pathlib import Path
import os
import runpy
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

tool = runpy.run_path(str(Path(__file__).with_name("visor-readiness")))


class Readiness(unittest.TestCase):
    def test_running(self):
        self.assertIn("--resume", tool["recovery"]("packages-running", False, True)[1])

    def test_complete(self):
        self.assertIn("--repair", tool["recovery"]("packages-complete", False, True)[1])

    def test_busy(self):
        self.assertEqual(tool["recovery"]("packages-complete", True, True)[0], "wait")

    def test_manual(self):
        self.assertNotIn("--", tool["recovery"]("packages-running", False, False)[1])

    def test_verified(self):
        self.assertEqual(tool["recovery"]("verified", False, True)[0], "ok")

    def test_invalid_journal(self):
        for data in ({}, {"updated": True, "stage": "verified"},
                     {"stage": "done", "updated": 1}, {"stage": [], "updated": 1}):
            with self.assertRaises(ValueError):
                tool["journal_stage"](data)

    def test_record_limits(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "record"
            for value in ('{"stage":1,"stage":2}', '[]', '{}'+65536*' ', '{'):
                path.write_text(value)
                with self.assertRaises(ValueError):
                    tool["record"](path, Path.stat)

    def test_special_files(self):
        signer = runpy.run_path(str(Path(__file__).parents[1] / "secureboot/visor-secure-boot"))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "fifo"
            os.mkfifo(path)
            link = path.with_name("link")
            link.symlink_to(path)
            for item in (link, path):
                with self.assertRaises(ValueError):
                    tool["record"](item, signer["trusted"])

    def test_storage(self):
        fs = SimpleNamespace(f_bavail=256, f_frsize=2**20, f_files=1, f_favail=1, f_flag=0)
        with patch.object(os, "statvfs", return_value=fs):
            self.assertEqual(tool["storage"]("/", 256)[0], "ok")
            self.assertEqual(tool["storage"]("/", 257)[0], "review")
            fs.f_favail = 0
            self.assertEqual(tool["storage"]("/", 256)[0], "review")
            fs.f_flag = os.ST_RDONLY
            self.assertIn("read-only", tool["storage"]("/", 256)[1])

    def setUp(self):
        self.esp = Path("/efi")
        self.target = self.esp / "EFI/Linux/visor-root.efi"
        self.data = dict(inputs={"kernel": "a"}, target=str(self.target), partition="p", image="b")
        self.signer = dict(inputs=lambda _: {"kernel": "a"}, kernel=lambda: None,
                           trusted=lambda _, **kw: SimpleNamespace(st_size=1, st_dev=1), digest=Mock(return_value="b"))

    def compare(self, dest):
        return tool["compare"](self.signer, self.data, self.esp, "root", dest)

    def test_unmounted(self):
        self.assertEqual(self.compare(None)[0], "unknown")
        self.signer["digest"].assert_not_called()

    def test_foreign_target(self):
        self.data["target"] = "/efi/../elsewhere"
        with self.assertRaises(ValueError):
            self.compare(None)
        self.signer["digest"].assert_not_called()

    def test_changed_partition(self):
        with self.assertRaises(ValueError):
            self.compare(("root", "other", self.target))
        self.signer["digest"].assert_not_called()

    def test_image_bytes(self):
        dest = ("root", "p", self.target)
        self.assertEqual(self.compare(dest)[0], "ok")
        self.data["image"] = "old"
        with self.assertRaises(ValueError):
            self.compare(dest)

    def test_stale_inputs(self):
        self.data["inputs"] = {}
        with self.assertRaises(ValueError):
            self.compare(None)
