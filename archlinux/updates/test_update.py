"""Offline regression tests. No real mirrors, package actions or sudo calls."""

from contextlib import ExitStack
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from io import StringIO
from pathlib import Path
from subprocess import CompletedProcess
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch


loader = SourceFileLoader("visor_update", str(Path(__file__).with_name("visor-update")))
updater = module_from_spec(spec_from_loader(loader.name, loader))
loader.exec_module(updater)


class TestPolicy(unittest.TestCase):
    @patch.object(updater.subprocess, "run")
    def test_require_trusted_signatures_including_repository_overrides(self, command):
        baseline = ("[options]\nSigLevel = PackageRequired\nSigLevel = PackageTrustedOnly\n"
                    "SigLevel = DatabaseOptional\n[core]\n[extra]\n")
        command.return_value = CompletedProcess([], 0, baseline)
        updater.require_signed_packages()
        for override in ("PackageOptional", "PackageNever", "PackageTrustAll"):
            command.return_value = CompletedProcess([], 0, baseline + "SigLevel = " + override)
            with self.subTest(override=override), self.assertRaises(updater.UpdateError):
                updater.require_signed_packages()


class TestUpdate(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        mock = stack.enter_context
        mock(patch.object(updater, "installed_release", return_value=None))
        mock(patch.object(updater, "require_signed_packages"))
        mock(patch.object(updater.os, "geteuid", return_value=1000))
        mock(patch.object(updater, "LOCK")).exists.return_value = False
        mock(patch.object(updater, "CMDLINE")).read_text.return_value = "quiet"
        mock(patch.object(updater, "LIVE")).is_dir.return_value = False
        mock(patch.object(updater, "READY")).exists.return_value = True
        mock(patch.object(updater, "USB")).is_file.return_value = False
        mock(patch.object(updater, "CYPHRA")).is_file.return_value = False
        self.space = mock(patch.object(updater.shutil, "disk_usage", return_value=SimpleNamespace(free=2**30)))
        self.command = mock(patch.object(updater.subprocess, "run"))
        self.answer = mock(patch("builtins.input", return_value=""))
        self.output = StringIO()
        mock(patch.object(updater.sys, "stderr", self.output))
        mock(patch.object(updater.sys, "stdout", self.output))
        mock(patch.object(updater.sys, "stdin"))
        mock(patch.object(self.output, "isatty", return_value=True))
        self.updates = CompletedProcess([], 0, "test 1.0 -> 2.0\n")
        self.current = CompletedProcess([], 2, "")
        self.success = CompletedProcess([], 0)
        self.failure = CompletedProcess([], 1)
        self.plan = CompletedProcess([], 0, "1024\n2048\n")

    def invoke(self, *args):
        with patch.object(updater.sys, "argv", ["visor-update", *args]):
            return updater.main()

    def test_check_is_unprivileged_and_drops_temporary_database(self):
        updater.LIVE.is_dir.return_value = True
        updater.CYPHRA.is_file.return_value = True
        self.command.return_value = self.updates
        self.assertEqual(self.invoke("--check"), 0)
        self.command.assert_called_once()
        self.assertEqual(self.command.call_args.args[0], ["/usr/bin/checkupdates", "--nocolor"])
        db = self.command.call_args.kwargs["env"]["CHECKUPDATES_DB"]
        self.assertTrue(db.startswith("/tmp/visor-update-"))
        self.assertFalse(Path(db).exists())
        self.assertIn("Cyphra", self.output.getvalue())
        self.answer.assert_not_called()

    def test_failed_connection_is_not_reported_as_current(self):
        self.command.side_effect = [self.failure, self.current]
        self.assertEqual(self.invoke(), 1)
        self.assertNotIn("No package updates", self.output.getvalue())
        self.assertEqual(self.invoke(), 0)
        self.assertIn("No package updates", self.output.getvalue())
        self.answer.assert_not_called()

    def test_offline_boot_never_contacts_mirrors(self):
        updater.LIVE.is_dir.return_value = True
        updater.CMDLINE.read_text.return_value = "quiet systemd.mask=NetworkManager.service"
        self.assertEqual(self.invoke("--check"), 1)
        self.command.assert_not_called()

    def test_declining_or_redirecting_never_invokes_sudo(self):
        self.command.return_value = self.updates
        self.assertEqual(self.invoke(), 0)
        self.answer.assert_called_once()
        updater.sys.stdin.isatty.return_value = False
        self.answer.return_value = "yes"
        self.assertEqual(self.invoke(), 1)
        self.assertEqual(self.command.call_count, 2)

    def test_confirmed_transaction_uses_full_upgrade_and_propagates_error(self):
        self.command.side_effect = [self.updates, self.failure]
        self.answer.return_value = "y"
        self.assertEqual(self.invoke(), 1)
        self.command.assert_called_with(["/usr/bin/sudo", "--", "/usr/bin/pacman", "-Syu"])

    def test_signed_image_reminder_only_on_managed_installations(self):
        self.answer.return_value = "y"
        with TemporaryDirectory() as work, patch.object(updater, "SECURE_BOOT", Path(work)):
            for record in (None, "image.json", "pending.json"):
                if record:
                    (Path(work) / record).touch()
                self.output.truncate(0)
                self.output.seek(0)
                self.command.reset_mock()
                self.command.side_effect = [self.updates, self.success]
                self.assertEqual(self.invoke(), 0)
                self.assertEqual(self.command.call_count, 2)
                self.assertEqual("Secure update verified" in self.output.getvalue(), bool(record))
                if record:
                    self.command.assert_called_with(["/usr/bin/sudo", "--", "/usr/local/bin/visor-secure-update", "--"])
                if record:
                    (Path(work) / record).unlink()

    def test_install_even_when_no_updates_uses_one_transaction(self):
        updater.LIVE.is_dir.return_value = True
        updater.USB.is_file.return_value = True
        self.answer.return_value = "yes"
        self.command.side_effect = [self.current, self.plan, self.success, self.success]
        self.assertEqual(self.invoke("--install", "tree", "libsigc++"), 0)
        first, plan, keyring, install = self.command.call_args_list
        db = first.kwargs["env"]["CHECKUPDATES_DB"]
        self.assertEqual(plan.args[0][1:4], ["--dbpath", db, "-Sup"])
        self.assertIn(updater.KEYRING, keyring.args[0])
        self.assertIn("temporary root password", self.output.getvalue())
        self.assertEqual(install.args[0], ["/usr/bin/sudo", "--", "/usr/bin/pacman",
                                           "-Syu", "--needed", "--", "tree", "libsigc++"])

    def test_usb_locked_instructions_before_sudo(self):
        updater.LIVE.is_dir.return_value = True
        updater.USB.is_file.return_value = True
        updater.READY.exists.return_value = False
        self.command.side_effect = [self.current, self.plan, self.success]
        self.assertEqual(self.invoke("--install", "tree"), 1)
        self.assertIn("visor-live --password", self.output.getvalue())
        self.assertIn("3.0 KiB", self.output.getvalue())
        self.answer.assert_not_called()

    def test_live_insufficient_space_and_unready_keys_stop_before_permission(self):
        updater.LIVE.is_dir.return_value = True
        self.space.return_value.free = 1024
        self.command.side_effect = [self.updates, self.plan, self.updates, self.plan, self.failure]
        self.assertEqual(self.invoke(), 1)
        self.assertIn("fill", self.output.getvalue())
        self.space.return_value.free = 2**30
        self.assertEqual(self.invoke(), 1)
        self.assertIn("signing keys", self.output.getvalue())
        self.answer.assert_not_called()

    def test_recovery_requires_managed_install_and_confirmation(self):
        with TemporaryDirectory() as work, patch.object(updater,"SECURE_BOOT",Path(work)), patch.object(updater,"SECURE_CONFIG",Path(work)/"config"):
            self.assertEqual(self.invoke("--repair"),1)
            (Path(work)/"image.json").touch()
            (Path(work)/"config").touch()
            self.assertEqual(self.invoke("--repair"),0)
            self.command.assert_not_called()
            self.answer.return_value="yes"
            self.command.return_value=self.success
            self.assertEqual(self.invoke("--repair"),0)
            self.command.assert_called_once_with(["/usr/bin/sudo","--","/usr/local/bin/visor-secure-update","--repair"])
            self.command.reset_mock()
            self.assertEqual(self.invoke("--resume"),0)
            self.command.assert_called_once_with(["/usr/bin/sudo","--","/usr/local/bin/visor-secure-update"])
            updater.LIVE.is_dir.return_value=True
            self.command.reset_mock()
            self.assertEqual(self.invoke("--repair"),1)
            self.command.assert_not_called()

    def test_reject_options_paths_and_shell_input(self):
        for value in ("--noconfirm", "-d", "/tmp/file", "../pkg", "a;id", "two names", "A", ""):
            with self.subTest(value=value), self.assertRaises(SystemExit) as error:
                self.invoke("--install", value)
            self.assertEqual(error.exception.code, 2)
        self.command.assert_not_called()


if __name__ == "__main__":
    unittest.main()
