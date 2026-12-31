"""Check the real live-overlay helper with temporary files and simulated mounts."""

from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest
from unittest.mock import patch


HERE = Path(__file__).parent


def load(name):
    spec = spec_from_file_location(name, HERE / f"{name}.py")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class LiveTests(unittest.TestCase):
    def setUp(self):
        self.live = load("live-kernel")
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.live.BOOT = root / "boot"
        self.live.BOOT.mkdir()
        self.live.HOOKS = root / "hooks"
        self.live.SOURCE = root / "iso"
        self.live.MODULES = root / "usr/lib/modules"
        self.live.MODULES.mkdir(parents=True)
        self.original = self.live.SOURCE / "usr/lib/modules" / os.uname().release
        self.running = self.live.MODULES / os.uname().release
        self.original.mkdir(parents=True)
        (self.original / "vmlinuz").write_text("running kernel")
        (self.original / "modules.dep").write_text("index")
        (self.live.SOURCE / "etc").mkdir()
        (self.live.SOURCE / "etc/os-release").write_text("ID=visor\n")

    def live_run(self, action):
        with (patch.object(Path, "is_mount", lambda path: path == self.live.SOURCE),
              patch.object(os, "statvfs") as status):
            status.return_value.f_flag = os.ST_RDONLY
            self.live.run(action)

    def test_live_kernel_and_masks_survive_repeated_service_start(self):
        self.live_run("prepare")
        self.live_run("prepare")
        self.assertEqual((self.live.BOOT / "vmlinuz-linux").read_text(), "running kernel")
        for hook in ("60-mkinitcpio-remove.hook", "90-mkinitcpio-install.hook"):
            self.assertEqual((self.live.HOOKS / hook).readlink(), Path("/dev/null"))
        hook = (self.live.HOOKS / "95-visor-keep-modules.hook").read_text()
        self.assertIn("When = PostTransaction", hook)
        self.assertIn("Target = linux", hook)

    def test_reject_installed_or_writable_source(self):
        with self.assertRaises(RuntimeError):
            self.live.run("prepare")
        with patch.object(Path, "is_mount", return_value=True), self.assertRaises(RuntimeError):
            self.live.run("prepare")
        self.assertFalse(any(self.live.BOOT.iterdir()))
        self.assertFalse(self.live.HOOKS.exists())

    def test_never_overwrite_another_boot_file_or_mount(self):
        with patch.object(Path, "is_mount", return_value=True), self.assertRaises(RuntimeError):
            self.live.prepare(self.original)
        existing = self.live.BOOT / "vmlinuz-linux"
        existing.write_text("existing")
        with self.assertRaises(FileExistsError):
            self.live_run("prepare")
        self.assertEqual(existing.read_text(), "existing")

    def test_upgraded_linux_restores_only_missing_running_modules(self):
        other = self.live.MODULES / "different-kernel"
        other.mkdir()
        self.live_run("restore")
        self.assertEqual(self.running.readlink(), self.original)
        self.running.unlink()
        self.running.mkdir()
        existing = self.running / "modules.dep"
        existing.write_text("existing")
        self.live_run("restore")
        self.assertEqual(existing.read_text(), "existing")
        self.assertEqual((self.running / "vmlinuz").read_text(), "running kernel")
        self.assertFalse(any(other.iterdir()))

    def test_build_stage_leaves_pacman_hooks_inactive(self):
        with tempfile.TemporaryDirectory() as work:
            for edition in ("usb", "usb-lab", "home", "cybersecurity", "cybersecurity-lab"):
                root = Path(work) / edition
                root.mkdir()
                subprocess.run([HERE / "stage.sh", root, edition], check=True)
                self.assertFalse((root / "etc/pacman.d/hooks").exists())
                helpers = root / "usr/local/lib/visor"
                self.assertTrue((helpers / "05-visor-boot.hook").is_file())
                self.assertTrue((helpers / "99-visor-secure-boot.hook").is_file())
                self.assertTrue((helpers / "live-kernel.py").is_file())
                self.assertTrue((helpers / "boot-check.py").is_file())
                conf = root / "etc/systemd/system/visor-live-pacman-keyring.service.d/10-kernel.conf"
                self.assertIn("live-kernel.py prepare", conf.read_text())


class InstalledTests(unittest.TestCase):
    root = "UUID=1234-abcd / ext4 defaults 0 1\n"
    separate = root + "UUID=F3AB-5279 /boot vfat umask=0077 0 2\n"

    def setUp(self):
        self.check = load("boot-check")

    def test_signed_image_reminder_tracks_kernel_rebuilds_and_never_signs(self):
        pre = (HERE / "05-visor-boot.hook").read_text()
        post = (HERE / "99-visor-secure-boot.hook").read_text()
        targets = {line for line in pre.splitlines() if line.startswith("Target = ")}
        targets.add("Target = usr/lib/systemd/boot/efi/linuxx64.efi.stub")
        self.assertTrue(targets.issubset(post.splitlines()))
        self.assertIn("When = PostTransaction", post.splitlines())
        self.assertNotIn("AbortOnFail", post)
        command, = [line.removeprefix("Exec = ") for line in post.splitlines() if line.startswith("Exec = ")]
        shell, flag, action = shlex.split(command)
        self.assertEqual((shell, flag), ("/usr/bin/sh", "-c"))
        check, warning = action.split(" || ")
        self.assertEqual(check, "/usr/local/bin/visor-secure-boot status --check")
        # Simulate both check results. Staleness should alert the owner without
        # misreporting a completed pacman transaction as a failure.
        for result, stale in (("true", False), ("false", True)):
            run = subprocess.run([shell, flag, f"{result} || {warning}"], check=True,
                                 text=True, capture_output=True)
            self.assertEqual("before rebooting" in run.stderr, stale)

    def test_accept_both_installed_layouts(self):
        self.check.verify(self.root, "/ 1234-ABCD ext4 rw,relatime")
        self.check.verify(self.separate, "/boot f3ab-5279 vfat rw,relatime")

    def test_stop_if_boot_missing_wrong_or_readonly(self):
        for mounted in ("", "/ 1234-abcd ext4 rw", "/boot other vfat rw",
                        "/boot f3ab-5279 vfat ro", "/boot f3ab-5279 ntfs rw"):
            with self.subTest(mounted=mounted), self.assertRaises(ValueError):
                self.check.verify(self.separate, mounted)
        with self.assertRaises(ValueError):
            self.check.verify(self.root, "/boot f3ab-5279 vfat rw")

    def test_missing_kernel_requires_explicit_repair(self):
        with tempfile.TemporaryDirectory() as work:
            kernel = Path(work) / "vmlinuz-linux"
            with self.assertRaisesRegex(ValueError, "pacman -Syu linux"):
                self.check.verify_kernel(kernel, ["usr/lib/firmware/test"])
            self.check.verify_kernel(kernel, ["usr/lib/modules/1-arch/vmlinuz"])
            kernel.write_text("installed")
            self.check.verify_kernel(kernel, ["usr/lib/firmware/test"])
            self.assertEqual(kernel.read_text(), "installed")


if __name__ == "__main__":
    unittest.main()
