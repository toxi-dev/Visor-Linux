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

    def test_rejects_replacement_between_stat_and_open(self):
        sample = self.directory / "selected.txt"
        sample.write_text("original")
        replacement = self.directory / "new.txt"
        replacement.write_text("replacement")
        real_open = inspector.os.open

        def replace_and_open(path, flags):
            replacement.replace(path)
            return real_open(path, flags)

        with patch.object(inspector.os, "open", side_effect=replace_and_open):
            with self.assertRaisesRegex(ValueError, "selection changed"):
                inspector.inspect(sample)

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
        self.assertEqual(set(settings.ACTIONS), set(range(40, 55)) | set(range(60, 70)) | set(range(70, 74)))
        for args in settings.ACTIONS.values():
            self.assertTrue(args[0].startswith("/usr/"))
            self.assertNotIn(Path(args[0]).name, ["sudo", "pkexec", "sh", "bash"])

    def test_secure_boot_action_only_requests_status(self):
        self.assertEqual(settings.ACTIONS[54], (
            "/usr/bin/konsole", "--hold", "-e", "/usr/local/bin/visor-secure-boot", "status"))

    def test_secure_boot_label_accepts_only_known_states(self):
        with patch.object(settings.subprocess, "check_output") as query:
            for name in ("enabled", "disabled", "unavailable", "unknown"):
                query.return_value = (name + "\n").encode()
                self.assertEqual(settings.secure_boot(), name)
                self.assertEqual(query.call_args.args[0], [settings.ACTIONS[54][-2], "status", "--firmware"])
            query.return_value = b"enabled\nextra"
            self.assertEqual(settings.secure_boot(), "unknown")
            query.side_effect = OSError()
            self.assertEqual(settings.secure_boot(), "unknown")

    def test_installed_session_skips_live_password_query(self):
        with patch.object(settings.os.path, "isfile", return_value=False), \
                patch.object(settings.subprocess, "check_output") as query:
            self.assertEqual(settings.session_mode(), "installed")
            query.assert_not_called()

    def test_live_requires_confirmed_desktop_password(self):
        with patch.object(settings.os.path, "isfile", return_value=True), \
                patch.object(settings.subprocess, "check_output") as query:
            for status in (b"liveuser L", b"liveuser NP", b"root P", b""):
                query.return_value = status
                self.assertEqual(settings.session_mode(), "live-locked")
            query.return_value = b"liveuser P 2026-01-01"
            self.assertEqual(settings.session_mode(), "live-ready")
            query.side_effect = OSError()
            self.assertEqual(settings.session_mode(), "live-locked")

    def test_privacy_actions_follow_session(self):
        for mode, requested, expected in (
                ("live-locked", 49, 53), ("live-locked", 51, 53),
                ("live-ready", 49, 49), ("live-ready", 51, 53),
                ("installed", 49, 49), ("installed", 51, 51),
                ("live-locked", 54, 54), ("live-ready", 54, 54), ("installed", 54, 54)):
            with self.subTest(mode=mode, action=requested), \
                    patch.object(settings.os, "geteuid", return_value=1000), \
                    patch.object(settings.sys, "argv", ["visor-settings"]), \
                    patch.object(settings, "session_mode", return_value=mode), \
                    patch.object(settings, "secure_boot", return_value="disabled"), \
                    patch.object(settings, "firewall", return_value="active"), \
                    patch.object(settings.subprocess, "run") as qml, \
                    patch.object(settings.subprocess, "Popen") as start:
                qml.return_value.returncode = requested
                self.assertEqual(settings.main(), 0)
                self.assertEqual(qml.call_args.args[0][-3:], ["disabled", mode, "active"])
                self.assertEqual(start.call_args.args[0], settings.ACTIONS[expected])

    def test_unexpected_exit_cannot_dispatch(self):
        with patch.object(settings.os, "geteuid", return_value=1000), \
                patch.object(settings.sys, "argv", ["visor-settings"]), \
                patch.object(settings, "firewall", return_value="unknown"), \
                patch.object(settings, "secure_boot", return_value="unknown"), \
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
