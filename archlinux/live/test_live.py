"""Offline checks for USB profile staging, setup controls and privileged boundaries."""

from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path
import stat
import subprocess
import tempfile
import unittest
from unittest.mock import patch


HERE = Path(__file__).resolve().parent


def load(name):
    loader = SourceFileLoader(name, str(HERE / name))
    module = module_from_spec(spec_from_loader(name, loader))
    loader.exec_module(module)
    return module


class UsbSessionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.live = load("visor-live")
        self.live.SOURCE = self.directory / "os-release"
        self.live.SOURCE.write_text("ID=visor\nVARIANT_ID=usb-lab\n")
        self.live.READY = self.directory / "ready"
        self.live.PANEL = self.directory / "Live.qml"

    def test_stages_just_usb_editions_with_private_sudoers_and_keyring(self):
        for edition in ("usb", "usb-lab"):
            root = self.directory / edition
            root.mkdir()
            subprocess.run([HERE / "stage.sh", root, edition], check=True)
            self.assertTrue((root / "etc/xdg/autostart/visor-live.desktop").is_file())
            self.assertFalse((root / "usr/local/bin/visor-installer").exists())
            keyring = root / "etc/systemd/system/multi-user.target.wants/visor-live-pacman-keyring.service"
            self.assertTrue(keyring.is_symlink() and keyring.is_file())
            policy = root / "etc/sudoers.d/10-visor-usb"
            self.assertEqual(stat.S_IMODE(policy.stat().st_mode), 0o440)
            lines = policy.read_text().splitlines()
            self.assertIn("Defaults:liveuser rootpw, timestamp_timeout=0", lines)
            self.assertEqual([line for line in lines if "NOPASSWD" in line], [
                'liveuser ALL=(root) NOPASSWD: NOSETENV: /usr/local/lib/visor/live-unlock ""',
                'liveuser ALL=(root) NOPASSWD: NOSETENV: NOLOG_INPUT: /usr/local/bin/visor-live-password --initialize'])
        result = subprocess.run([HERE / "stage.sh", self.directory, "home"], capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.directory / "etc").exists())

    def test_non_usb_session_refused(self):
        self.assertEqual(self.live.session(), "USB Lab")
        self.live.SOURCE.write_text("ID=visor\nVARIANT_ID=home\n")
        with self.assertRaises(RuntimeError):
            self.live.session()

    def test_cancellation_never_launches_unlock(self):
        with patch.object(self.live, "dialog", return_value=None), patch.object(subprocess, "run") as run:
            self.assertFalse(self.live.setup(True))
            run.assert_not_called()

    def test_password_change_uses_authenticated_sudo(self):
        self.live.READY.touch()
        with patch.object(self.live.os, "geteuid", return_value=1000), \
             patch.object(self.live.sys, "argv", ["visor-live", "--password"]), \
             patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0)) as run:
            self.assertEqual(self.live.main(), 0)
            run.assert_called_once_with(["/usr/bin/sudo", "--", "/usr/bin/passwd", "root"])

    def test_updates_can_be_reviewed_while_locked(self):
        with patch.object(self.live, "offline", return_value=False), \
             patch.object(self.live, "setup") as setup, patch.object(subprocess, "Popen") as launch:
            self.assertTrue(self.live.software(False))
            setup.assert_not_called()
            launch.assert_called_once_with(["/usr/bin/konsole", "-e", "/usr/local/bin/visor-update",
                                            "--desktop"])

    def test_lab_entry_only_on_usb_lab(self):
        for edition, expected in (("usb", False), ("usb-lab", True)):
            self.live.SOURCE.write_text(f"ID=visor\nVARIANT_ID={edition}\n")
            with patch.object(self.live, "dialog", return_value="lab") as menu, \
                 patch.object(subprocess, "Popen") as launch:
                self.live.menu()
                self.assertEqual("Open Visor Lab" in menu.call_args.args, expected)
                self.assertEqual(launch.called, expected)

    def test_panel_dispatch_and_fallback(self):
        self.live.PANEL.touch()
        with patch.object(self.live, "offline", return_value=True), \
             patch.object(subprocess, "run") as show, patch.object(self.live, "dialog", return_value="desktop") as fallback:
            show.return_value.returncode = 46
            self.assertEqual(self.live.select_action(), "guard")
            self.assertEqual(show.call_args.args[0][3:6], ["lab", "locked", "offline"])
            fallback.assert_not_called()
            show.return_value.returncode = 1
            self.assertEqual(self.live.select_action(), "desktop")
            fallback.assert_called_once()

    def test_desktop_password_launches_separately_and_reopens_live_panel(self):
        with patch.object(self.live, "select_action", side_effect=["user-password", "desktop"]), \
             patch.object(subprocess, "run") as action:
            self.live.menu()
            action.assert_called_once_with(["/usr/local/bin/visor-live-password"], stdin=subprocess.DEVNULL)
            self.assertFalse(self.live.READY.exists())

    def test_guard_launches_as_desktop_user(self):
        with patch.object(self.live, "dialog", return_value="guard"), \
             patch.object(subprocess, "Popen") as launch:
            self.live.menu()
            launch.assert_called_once_with(["/usr/local/bin/visor-guard"])

    def test_offline_or_invalid_inputs_do_not_elevate(self):
        for answer in ("--overwrite", "tree /tmp/pkg", "tree;shutdown", "  ", "../test", None):
            with patch.object(self.live, "dialog", return_value=answer), \
                 patch.object(self.live, "offline", return_value=answer is None), \
                 patch.object(self.live, "setup") as setup, patch.object(subprocess, "Popen") as launch:
                self.assertFalse(self.live.software(True))
                setup.assert_not_called()
                launch.assert_not_called()

    def test_named_packages_reach_the_updater_as_arguments(self):
        with patch.object(self.live, "dialog", return_value="tree  gedit"), \
             patch.object(self.live, "offline", return_value=False), \
             patch.object(self.live, "setup", return_value=True), patch.object(subprocess, "Popen") as launch:
            self.assertTrue(self.live.software(True))
            launch.assert_called_once_with(["/usr/bin/konsole", "-e", "/usr/local/bin/visor-update",
                                            "--desktop", "--install", "tree", "gedit"])


class ConsoleSetupTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.unlock = load("live-unlock")
        for key in ("SOURCE", "READY", "ACTIVE", "SHADOW", "LOCK"):
            setattr(self.unlock, key, Path(temporary.name) / key)
        self.unlock.SOURCE.write_text("ID=visor\nVARIANT_ID=usb\n")
        self.unlock.ACTIVE.write_text("tty1\n")
        self.unlock.SHADOW.write_text("root:!:20000:0:99999:7:::\n")
        self.enterContext(patch.object(self.unlock.sys, "argv", ["live-unlock"]))
        for name in ("chdir", "umask", "getuid", "geteuid"):
            self.enterContext(patch.object(self.unlock.os, name, return_value=0))
        self.output = self.enterContext(patch.object(subprocess, "check_output", return_value="root P"))
        self.run = self.enterContext(patch.object(subprocess, "run"))

    def test_console_only_and_exactly_once(self):
        self.assertEqual(self.unlock.main(), 0)
        self.assertTrue(self.unlock.READY.exists())
        self.run.assert_called_once_with([
            "/usr/bin/openvt", "-c", "9", "-s", "-w", "--", "/usr/bin/timeout",
            "--foreground", "120", "/usr/bin/passwd", "root",
        ], env=self.unlock.ENV, stdin=subprocess.DEVNULL, check=False)
        self.assertNotEqual(self.unlock.main(), 0)
        self.assertEqual(self.run.call_count, 1)

    def test_interruption_not_reported_as_success(self):
        self.output.return_value = "root L"
        self.assertNotEqual(self.unlock.main(), 0)
        self.assertFalse(self.unlock.READY.exists())

    def test_fallback_restores_previous_console(self):
        def switch(command, **kwargs):
            if command[0] == "/usr/bin/openvt":
                self.unlock.ACTIVE.write_text("tty9\n")

        self.run.side_effect = switch
        self.assertEqual(self.unlock.main(), 0)
        self.run.assert_called_with(["/usr/bin/chvt", "1"], env=self.unlock.ENV, check=False)

    def test_existing_or_relocked_credentials_cannot_be_replaced(self):
        for credential in ("$example", "!$example", ""):
            self.unlock.SHADOW.write_text(f"root:{credential}:20000:0:99999:7:::\n")
            self.assertNotEqual(self.unlock.main(), 0)
        self.run.assert_not_called()

    def test_unexpected_arguments_or_edition_never_launch_passwd(self):
        with patch.object(self.unlock.sys, "argv", ["live-unlock", "extra"]):
            self.assertNotEqual(self.unlock.main(), 0)
        self.unlock.SOURCE.write_text("ID=visor\nVARIANT_ID=cybersecurity-lab\n")
        self.assertNotEqual(self.unlock.main(), 0)
        self.run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
