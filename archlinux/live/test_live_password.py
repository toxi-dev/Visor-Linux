"""Simulate the desktop and privileged password paths. Never touch system accounts."""

from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from io import BytesIO
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch


class DesktopPasswordTests(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).with_name("visor-live-password")
        loader = SourceFileLoader("live_password", str(path))
        app = self.app = module_from_spec(spec_from_loader(loader.name, loader))
        loader.exec_module(app)
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for name in ("LOCK", "SHADOW", "SOURCE"):
            setattr(app, name, directory / name)
        app.SOURCE.write_text("ID=visor\nVARIANT_ID=usb-lab\n")
        app.SHADOW.write_text("root:!:0:0:99999:7:::\nliveuser:!:0:0:99999:7:::\n")
        self.enterContext(patch.object(app.pwd, "getpwnam")).return_value.pw_uid = 1000
        self.enterContext(patch.dict(app.os.environ, SUDO_USER="liveuser", SUDO_UID="1000"))
        self.uid = self.enterContext(patch.object(app.os, "getuid", return_value=1000))
        self.euid = self.enterContext(patch.object(app.os, "geteuid", return_value=1000))
        self.status = self.enterContext(patch.object(subprocess, "check_output", return_value=b"liveuser L"))
        self.run = self.enterContext(patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0)))
        self.dialog = self.enterContext(patch.object(app, "dialog"))

    def as_helper(self):
        self.uid.return_value = self.euid.return_value = 0

    def test_all_live_editions_prompt_for_a_confirmed_desktop_password(self):
        for edition in ("usb", "usb-lab", "home", "cybersecurity", "cybersecurity-lab"):
            self.app.SOURCE.write_text(f"ID=visor\nVARIANT_ID={edition}\n")
            self.dialog.side_effect = [b"temporary-example", b""]
            self.assertEqual(self.app.choose_password(), 0)
            prompt, note = self.dialog.call_args_list[-2].args
            self.assertEqual(prompt, "--newpassword")
            self.assertIn("liveuser", note)
            self.assertEqual("root password for sudo" in note, edition.startswith("usb"))
            self.assertEqual(self.run.call_args.args[0], [
                "/usr/bin/sudo", "-n", "--", "/usr/local/bin/visor-live-password", "--initialize"])
            self.assertEqual(self.run.call_args.kwargs["input"], b"temporary-example\n")

    def test_cancel_or_invalid_input_never_invokes_password_change(self):
        self.dialog.side_effect = [b"short", b"", b"invalid:password", b"", None]
        self.assertEqual(self.app.choose_password(), 0)
        self.status.return_value = b"liveuser P"
        for answers in ([None], [b"my-old-password", None]):
            self.dialog.side_effect = answers
            self.assertEqual(self.app.choose_password(), 0)
        self.run.assert_not_called()

    def test_change_requires_current_password_and_uses_unprivileged_passwd(self):
        self.status.return_value = b"liveuser P"
        self.dialog.side_effect = [b"old-password", b"new-password", b""]
        self.assertEqual(self.app.choose_password(), 0)
        self.assertEqual(self.run.call_args.args[0], ["/usr/bin/passwd"])
        self.assertEqual(self.run.call_args.kwargs["input"], b"old-password\nnew-password\nnew-password\n")

    def test_failure_does_not_claim_success(self):
        self.dialog.side_effect = [b"new-password", b""]
        self.run.return_value.returncode = 1
        self.assertEqual(self.app.choose_password(), 1)
        self.assertEqual(self.dialog.call_args.args[0], "--sorry")

    def test_initialization_only_writes_a_fixed_account(self):
        self.as_helper()
        self.assertEqual(self.app.initialize(BytesIO(b"a-secret-password\n")), 0)
        self.run.assert_called_once_with(["/usr/bin/chpasswd", "--crypt-method", "YESCRYPT"],
                                         input=b"liveuser:a-secret-password\n", env=self.app.ENV, cwd="/",
                                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def test_no_resets_or_injected_accounts(self):
        self.as_helper()
        for data in (b"\n", b"pass123\n", b"       \t\n", b"x" * 129 + b"\n", b"password",
                     b"pass:word\n", b"pass\x00word\n", b"password\nroot:injection\n"):
            self.assertNotEqual(self.app.initialize(BytesIO(data)), 0)
        for field in ("$example", "!$example", "", "*"):
            self.app.SHADOW.write_text("liveuser:" + field + ":0:0:99999:7:::\n")
            self.assertNotEqual(self.app.initialize(BytesIO(b"a-secret-password\n")), 0)
        self.run.assert_not_called()

    def test_live_session_and_sudo_identity_are_required(self):
        self.assertNotEqual(self.app.initialize(BytesIO(b"a-secret-password\n")), 0)
        self.as_helper()
        with patch.dict(self.app.os.environ, SUDO_USER="not-liveuser"):
            self.assertNotEqual(self.app.initialize(BytesIO(b"a-secret-password\n")), 0)
        self.app.SOURCE.write_text("ID=visor\nVARIANT_ID=other\n")
        with self.assertRaises(ValueError):
            self.app.initialize(BytesIO(b"a-secret-password\n"))
        self.app.SOURCE.unlink()
        with self.assertRaises(OSError):
            self.app.initialize(BytesIO(b"a-secret-password\n"))
        with patch.object(self.app.sys, "argv", ["visor-live-password", "--initialize", "root"]):
            self.assertNotEqual(self.app.main(), 0)
        self.run.assert_not_called()
