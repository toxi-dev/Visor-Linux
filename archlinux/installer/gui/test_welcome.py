"""Exercise the launcher without a display or any disk setup operations."""

from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


def load_launcher():
    source = Path(__file__).parent / "airootfs/usr/local/bin/visor-installer"
    loader = SourceFileLoader("visor_installer", str(source))
    module = module_from_spec(spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


class WelcomeTests(unittest.TestCase):
    def setUp(self):
        self.app = load_launcher()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(patch.dict(os.environ, XDG_RUNTIME_DIR=tmp.name, XDG_SESSION_ID="test"))
        self.run = self.enterContext(patch.object(self.app.subprocess, "run"))
        self.spawn = self.enterContext(patch.object(self.app.subprocess, "Popen"))
        self.setup = self.enterContext(patch.object(self.app, "install", return_value=0))

    def test_try_and_second_autostart_do_nothing(self):
        self.run.return_value.returncode = 0
        self.assertEqual(self.app.welcome(), 0)
        self.assertEqual(self.app.welcome(), 0)
        self.run.assert_called_once()
        self.spawn.assert_not_called()
        self.setup.assert_not_called()

    def test_setup_only_calls_existing_installer(self):
        self.run.return_value.returncode = 41
        self.assertEqual(self.app.welcome(), 0)
        self.setup.assert_called_once_with()
        self.spawn.assert_not_called()

    def test_user_launchers(self):
        for result, command in ((42, "guide"), (43, "terminal"), (44, "updates"), (45, "guard"),
                                (46, "user-password")):
            with self.subTest(command=command), patch.dict(os.environ, XDG_SESSION_ID=command):
                self.run.return_value.returncode = result
                self.assertEqual(self.app.welcome(), 0)
                self.assertEqual(self.spawn.call_args.args[0], self.app.WELCOME_COMMANDS[command])
                self.assertNotIn("/usr/bin/sudo", self.spawn.call_args.args[0])
        self.assertEqual(self.spawn.call_count, 5)
        self.setup.assert_not_called()

    def test_missing_or_unloadable_qml_offers_menu(self):
        for result in (FileNotFoundError(), self.app.subprocess.CompletedProcess([], 1)):
            with self.subTest(result=result), patch.object(self.app, "dialog", return_value="try") as menu:
                self.run.side_effect = [result]
                self.assertEqual(self.app.welcome_choice(), "try")
                self.assertEqual(menu.call_args.args[0], "--menu")
        self.setup.assert_not_called()
        self.spawn.assert_not_called()
