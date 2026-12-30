"""Visor Settings and local download inspection, without a desktop session."""
import hashlib
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


def load(name):
    executable = Path(__file__).parent / "airootfs/usr/local/bin" / name
    spec = spec_from_loader(name, SourceFileLoader(name, str(executable)))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


inspector = load("visor-inspect")
settings = load("visor-settings")


class InspectionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)

    def test_hash_covers_entire_stream(self):
        sample = self.directory / "plain.txt"
        data = b"example" * 250000
        sample.write_bytes(data)
        self.assertEqual(inspector.inspect(sample), (hashlib.sha256(data).hexdigest(), len(data), []))

    def test_warns_about_hidden_launcher(self):
        sample = self.directory / "photo.jpg.desktop"
        sample.write_text("[Desktop Entry]\n")
        _, _, flags = inspector.inspect(sample)
        self.assertTrue(any("Double extension" in warning for warning in flags))
        self.assertTrue(any("launcher" in warning for warning in flags))

    def test_control_character_and_program_header(self):
        sample = self.directory / "paper\u202e.pdf"
        sample.write_bytes(b"\x7fELF")
        self.assertEqual(len(inspector.inspect(sample)[2]), 2)

    def test_does_not_follow_links_or_open_special_files(self):
        link = self.directory / "link"
        link.symlink_to(self.directory)
        for file in (link, self.directory, Path("/dev/null")):
            with self.subTest(path=file), self.assertRaises(ValueError):
                inspector.inspect(file)

    def test_escapes_rich_text(self):
        sample = self.directory / "<b>image</b>".replace("/", "_")
        sample.write_text("test")
        with patch.object(inspector.os, "geteuid", return_value=1000), \
                patch.object(inspector.sys, "argv", ["visor-inspect", str(sample)]), \
                patch.object(inspector, "dialog") as prompt:
            self.assertEqual(inspector.main(), 0)
            self.assertIn("&lt;b&gt;", prompt.call_args.args[1])


class SettingsTests(unittest.TestCase):
    def test_fixed_actions(self):
        self.assertEqual(set(settings.ACTIONS), set(range(40, 53)) | set(range(60, 69)) | set(range(70, 74)))
        for args in settings.ACTIONS.values():
            self.assertTrue(args[0].startswith("/usr/"))
            self.assertNotIn(Path(args[0]).name, ["sudo", "pkexec", "sh", "bash"])

    def test_unexpected_exit_cannot_dispatch(self):
        with patch.object(settings.os, "geteuid", return_value=1000), \
                patch.object(settings.sys, "argv", ["visor-settings"]), \
                patch.object(settings, "firewall", return_value="unknown"), \
                patch.object(settings.subprocess, "run") as result, \
                patch.object(settings.subprocess, "Popen") as start:
            result.return_value.returncode = 199
            self.assertIn("could not load", settings.main())
            start.assert_not_called()

    def test_wallpaper_selection_is_fixed(self):
        for action in (70, 71, 72, 73):
            tool, path = settings.ACTIONS[action]
            self.assertEqual(tool, "/usr/bin/plasma-apply-wallpaperimage")
            self.assertTrue(path.startswith("/usr/share/wallpapers/Visor"))
