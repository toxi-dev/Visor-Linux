"""Offline checks for consent, release integrity, launch and removal."""

import hashlib
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
import io
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch


HERE = Path(__file__).resolve().parent


class GuardTests(unittest.TestCase):
    def setUp(self):
        loader = SourceFileLoader("guard", str(HERE / "visor-guard"))
        self.app = module_from_spec(spec_from_loader(loader.name, loader))
        loader.exec_module(self.app)
        self.work = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.app.BASE = self.work / "app"
        self.app.CMDLINE = self.work / "cmdline"
        self.app.CMDLINE.write_text("quiet")
        self.app.LIVE = self.work / "live"
        self.dialog = self.enterContext(patch.object(self.app, "dialog", return_value="org.kde.kdialog-17 /ProgressDialog"))
        self.enterContext(patch.object(os, "geteuid", return_value=1000))
        self.enterContext(patch.object(os, "umask"))
        self.enterContext(patch.object(os, "chdir"))
        self.enterContext(patch.dict(os.environ, {}, clear=False))
        self.launch = self.enterContext(patch.object(os, "execl"))
        self.close = self.enterContext(patch.object(subprocess, "run"))
        self.close.return_value = subprocess.CompletedProcess([], 0, stdout="false")
        self.download = self.enterContext(patch.object(self.app, "download"))

    def bundle(self, archive, reference):
        content = b"stand-in"
        self.app.PROGRAM_SHA256 = hashlib.sha256(content).hexdigest()
        with tarfile.open(archive, "w:gz") as tar:
            info = tarfile.TarInfo(self.app.BUNDLE + "/" + self.app.PROGRAM)
            info.mode = 0o755
            info.size = len(content)
            tar.addfile(info, io.BytesIO(content))
        self.app.SIZE = archive.stat().st_size
        self.app.SHA256 = self.app.digest(archive)

    def test_refuse_root(self):
        with patch.object(os, "geteuid", return_value=0), self.assertRaises(SystemExit):
            self.app.run()
        self.download.assert_not_called()

    def test_no_contact_before_consent(self):
        self.dialog.side_effect = self.app.Cancelled
        with self.assertRaises(self.app.Cancelled):
            self.app.run()
        self.assertFalse(self.app.BASE.exists())
        self.download.assert_not_called()

    def test_offline(self):
        self.app.CMDLINE.write_text("quiet systemd.mask=NetworkManager.service")
        with self.assertRaisesRegex(ValueError, "networking"):
            self.app.run()
        self.download.assert_not_called()

    def test_abort_after_cancel(self):
        self.download.side_effect = self.bundle
        self.close.return_value.stdout = "true"
        with self.assertRaises(self.app.Cancelled):
            self.app.run()
        self.assertEqual(list(self.app.BASE.iterdir()), [])
        self.launch.assert_not_called()

    def test_bad_release_digest(self):
        def damaged(archive, reference):
            self.bundle(archive, reference)
            self.app.SHA256 = "0" * 64
        self.download.side_effect = damaged
        with self.assertRaisesRegex(ValueError, "verification"):
            self.app.run()
        self.launch.assert_not_called()
        self.assertEqual(list(self.app.BASE.iterdir()), [])

    def test_install_reuse_and_remove(self):
        self.download.side_effect = self.bundle
        self.app.LIVE.mkdir()
        self.app.run()
        self.assertIn("restart", self.dialog.call_args_list[0].args[-1])
        self.app.CMDLINE.write_text("systemd.mask=NetworkManager.service")
        self.app.run()
        self.assertEqual(self.launch.call_count, 2)
        self.assertEqual(os.environ["SSL_CERT_FILE"], "/etc/ssl/certs/ca-certificates.crt")
        self.assertEqual(os.environ["SSL_CERT_DIR"], "/etc/ssl/certs")
        self.download.assert_called_once()
        (self.app.BASE / self.app.VERSION / self.app.PROGRAM).write_text("changed")
        with self.assertRaisesRegex(ValueError, "changed"):
            self.app.run()
        self.app.run(remove=True)
        self.assertFalse((self.app.BASE / self.app.VERSION).exists())

    def test_foreign_folder_untouched(self):
        folder = self.app.BASE / self.app.VERSION
        folder.mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, "recognized"):
            self.app.run(remove=True)
        self.assertTrue(folder.exists())
