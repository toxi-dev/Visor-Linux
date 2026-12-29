import runpy
import tempfile
import unittest
from pathlib import Path

lab = runpy.run_path(str(Path(__file__).with_name("visor-lab")))


class LauncherTests(unittest.TestCase):
    def test_file_always_one_absolute_argument(self):
        with tempfile.TemporaryDirectory() as root:
            file = Path(root) / "-flag and space; $USER"
            file.touch()
            for action in lab["FILES"]:
                command = lab["command"](action, file)
                self.assertEqual(command[-1], str(file.resolve()))
                self.assertNotIn("sudo", command)
                self.assertNotIn("-c", command)

    def test_refuse_non_files(self):
        for file in ("/dev/null", "/"):
            with self.assertRaises(ValueError):
                lab["command"]("checksum", file)

    def test_fixed_commands(self):
        for action in lab["MONITORS"]:
            command = lab["command"](action)
            self.assertEqual(command[:3], ["/usr/bin/konsole", "--hold", "-e"])
            self.assertTrue(command[3].startswith("/usr/bin/"))
        with self.assertRaises(KeyError):
            lab["command"]("unlisted")


if __name__ == "__main__":
    unittest.main()
