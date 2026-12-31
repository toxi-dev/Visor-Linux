"""Simulate Visor installations without touching firmware, devices, keys or system mounts."""
from contextlib import redirect_stderr, redirect_stdout
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


loader = SourceFileLoader("secure", str(Path(__file__).with_name("visor-secure-boot")))
secure = module_from_spec(spec_from_loader("secure", loader))
loader.exec_module(secure)
ROOT = "12345678-4321-1234-9876-1234567890ab"
ESP = "87654321-4321-1234-9876-1234567890ab"
SHARED = f"UUID={ROOT} / ext4 defaults 0 1\n"
DEDICATED = SHARED + "UUID=FEED-C001 /boot vfat umask=0077 0 2\n"


class InstalledTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.base = Path(folder)
        for setting in ("EFI", "LIVE", "RELEASE", "BOOT", "MODULES", "STUB", "FSTAB", "STATE"):
            self.enterContext(patch.object(secure, setting, self.base / setting.lower()))
        self.command = self.enterContext(patch.object(secure, "command", side_effect=AssertionError))
        secure.STATE.mkdir()
        secure.BOOT.mkdir()
        secure.FSTAB.write_text(DEDICATED)
        secure.RELEASE.write_text("ID=visor\n")
        secure.STUB.write_bytes(b"stub")
        self.image = secure.MODULES / "7.0.1-arch1-1" / "vmlinuz"
        self.image.parent.mkdir(parents=True)
        self.image.write_bytes(b"kernel")
        self.image.with_name("pkgbase").write_text("linux\n")
        (secure.BOOT / "vmlinuz-linux").write_bytes(b"kernel")
        (secure.BOOT / "initramfs-linux.img").write_bytes(b"normal initramfs")
        self.target = secure.BOOT / f"EFI/Linux/visor-{ROOT}.efi"
        self.target.parent.mkdir(parents=True)
        self.key = self.base / "key"
        self.cert = self.base / "cert"
        self.key.write_bytes(b"fixture")
        self.key.chmod(0o600)
        self.cert.write_bytes(b"test certificate")
        self.signed = self.base / "sample"
        self.signed.write_bytes(b"signed image")
        self.record = dict(target=str(self.target), partition=ESP, image=secure.digest(self.signed),
                           inputs=secure.inputs(self.image), certificate=secure.digest(self.cert))

    def test_setup_mode_and_secure_boot_are_independent(self):
        directory = secure.EFI / "efivars"
        directory.mkdir(parents=True)
        suffix = "-8be4df61-93ca-11d2-aa0d-00e098032b8c"
        self.assertIsNone(secure.firmware_bit("SetupMode"))
        (directory / ("SecureBoot" + suffix)).write_bytes(b"\x07\0\0\0\x01")
        (directory / ("SetupMode" + suffix)).write_bytes(b"\x07\0\0\0\0")
        self.assertEqual(secure.firmware_bit("SecureBoot"), 1)
        self.assertEqual(secure.firmware_bit("SetupMode"), 0)
        (directory / ("SecureBoot" + suffix)).write_bytes(b"\0")
        self.assertIsNone(secure.firmware_bit("SecureBoot"))
        secure.LIVE.mkdir()
        with redirect_stdout(StringIO()) as output:
            secure.status(False)
        self.assertIn("Unknown", output.getvalue())
        self.assertIn("Live session", output.getvalue())
        self.command.assert_not_called()

    def test_live_and_unprivileged_install_refused(self):
        for uid in (0, 1000):
            with patch.object(secure.os, "geteuid", return_value=uid), self.assertRaises(ValueError):
                secure.LIVE.mkdir(exist_ok=True)
                secure.install(secure.BOOT, self.key, self.cert)
        self.command.assert_not_called()

    def test_firmware_only_never_checks_boot_files(self):
        argv = ["visor-secure-boot", "status", "--firmware"]
        with patch.object(secure.sys, "argv", argv), \
                patch.object(secure, "check_state", side_effect=AssertionError), \
                patch.object(secure, "digest", side_effect=AssertionError):
            var = secure.EFI / "efivars/SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c"
            for value, expected in ((None, "unavailable"), (2, "unknown"), (0, "disabled"), (1, "enabled")):
                if value is not None:
                    var.parent.mkdir(parents=True, exist_ok=True)
                    var.write_bytes(bytes([7, 0, 0, 0, value]))
                with redirect_stdout(StringIO()) as output:
                    secure.main()
                self.assertEqual(output.getvalue(), expected + "\n")
            argv.append("--check")
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as exc:
                secure.main()
            self.assertEqual(exc.exception.code, 2)
        self.command.assert_not_called()

    def test_desktop_status_shows_layout_and_optional_tools(self):
        secure.FSTAB.write_text(SHARED)
        with patch.object(secure, "missing_tools", return_value=["ukify"]), \
                patch.object(Path, "is_mount", return_value=False), redirect_stdout(StringIO()) as output:
            secure.status(False)
            self.assertIn("/efi (not mounted)", output.getvalue())
            self.assertIn("visor-update --install systemd-ukify sbsigntools", output.getvalue())
            output.seek(0)
            output.truncate()
            secure.status(True)
            self.assertEqual(output.getvalue(), "")
        self.assertFalse(any(secure.STATE.iterdir()))
        self.command.assert_not_called()

    def test_layout_accepts_only_known_roots(self):
        self.assertEqual(secure.layout(SHARED), (ROOT, Path("/efi"), None))
        self.assertEqual(secure.layout(DEDICATED), (ROOT, secure.BOOT, "feed-c001"))
        for bad in ("", SHARED * 2, DEDICATED + DEDICATED, SHARED.replace("ext4", "vfat"),
                    SHARED.replace(ROOT, "x"), DEDICATED.replace("FEED-C001", "1234-zzzz")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                secure.layout(bad)

    def test_validate_partition_mount_and_device(self):
        mount = f"{secure.BOOT} /dev/test vfat FEED-C001 rw,nodev / 254:1"
        part = dict(type="part", pkname="testdisk", parttype=secure.ESP_TYPE,
                    partuuid=ESP, fsver="FAT32", uuid="FEED-C001", ro=False)
        part["maj:min"] = "254:1"

        def probe(row, **changes):
            self.command.side_effect = [row, json.dumps({"blockdevices": [part | changes]})]
            return secure.partition(secure.BOOT, "vfat", secure.ESP_TYPE, "feed-c001")

        self.assertEqual(probe(mount), ("testdisk", ESP))
        for bad in (mount.replace("rw", "ro"), mount.replace(" / ", " /subdir "),
                    mount.replace("FEED", "1234"), mount.replace("254:", "252:")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                probe(bad)
        for changes in (dict(parttype=secure.ROOT_TYPE), dict(ro=True), dict(fsver="FAT16"),
                        dict(type="disk"), dict(partuuid="bad"), dict(uuid=None)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                probe(mount, **changes)

    def test_existing_loader_and_same_disk_required(self):
        with patch.object(secure, "trusted", side_effect=lambda path, **_: path.stat()), \
                patch.object(secure, "partition") as part:
            part.side_effect = [("a", ROOT), ("b", ESP)]
            with self.assertRaisesRegex(ValueError, "Visor disk"):
                secure.destination(secure.BOOT)
            part.side_effect = [("a", ROOT), ("a", ESP)]
            with self.assertRaisesRegex(ValueError, "original"):
                secure.destination(secure.BOOT)
            marker = secure.BOOT / "EFI/systemd/systemd-bootx64.efi"
            marker.parent.mkdir()
            marker.write_bytes(b"original")
            part.side_effect = [("a", ROOT), ("a", ESP)]
            self.assertEqual(secure.destination(secure.BOOT), (ROOT, ESP, self.target))
            self.assertEqual(marker.read_bytes(), b"original")

    def test_only_underlying_efi_automount_is_ignored(self):
        auto = "/efi systemd-1 autofs  rw,relatime / 0:27"
        mount = "/efi /dev/test vfat AABB-1122 rw / 254:1"
        part = dict(type="part", pkname="disk", parttype=secure.ESP_TYPE,
                    partuuid=ESP, fsver="FAT32", uuid="AABB-1122", ro=False)
        part["maj:min"] = "254:1"
        self.command.side_effect = [auto + "\n" + mount, json.dumps({"blockdevices": [part]})]
        self.assertEqual(secure.partition(Path("/efi"), "vfat", secure.ESP_TYPE), ("disk", ESP))
        for rows in ([auto], [mount, auto], [mount, mount], [auto, mount, mount]):
            self.command.side_effect = ["\n".join(rows)]
            with self.assertRaisesRegex(ValueError, "Mount"):
                secure.partition(Path("/efi"), "vfat", secure.ESP_TYPE)

    def test_signing_material_must_be_private_and_off_esp(self):
        link = self.base / "link"
        link.symlink_to(self.key)
        with self.assertRaises(ValueError):
            secure.trusted(link)
        with patch.object(secure, "trusted", side_effect=lambda path: path.stat()):
            self.key.chmod(0o644)
            with self.assertRaisesRegex(ValueError, "private"):
                secure.credentials(self.key, self.cert, secure.BOOT)
            self.key.chmod(0o600)
            with self.assertRaisesRegex(ValueError, "outside"):
                secure.credentials(self.key, self.cert, secure.BOOT)

    def test_signs_installed_kernel_and_fresh_initramfs_only(self):
        self.command.side_effect = None
        secure.sign(ROOT, self.base, self.image, self.key, self.cert)
        args = [call.args for call in self.command.call_args_list]
        self.assertEqual([cmd[0] for cmd in args], ["mkinitcpio", "ukify", "sbsign", "sbverify"])
        self.assertIn("--nopost", args[0])
        self.assertIn(f"--linux={self.image}", args[1])
        self.assertIn(f"--initrd={self.base}/initrd", args[1])
        self.assertIn(f"--cmdline=root=UUID={ROOT} rw quiet", args[1])
        self.assertIn("--no-sign-kernel", args[1])
        self.assertNotIn(str(secure.BOOT), str(args))
        self.assertEqual(args[-1][1:3], ("--cert", self.cert))

    def test_unmanaged_or_altered_image_is_never_replaced(self):
        self.target.write_bytes(b"foreign")
        with patch.object(secure, "trusted", side_effect=lambda path: path.stat()):
            with self.assertRaisesRegex(ValueError, "unmanaged"):
                secure.old_image(self.target, ESP, self.cert)
            secure.state_files()[0].write_text(json.dumps(self.record))
            with self.assertRaisesRegex(ValueError, "changed"):
                secure.old_image(self.target, ESP, self.cert)
        self.assertEqual(self.target.read_bytes(), b"foreign")

    def test_verification_failure_preserves_existing_image(self):
        self.target.write_bytes(b"old")
        self.command.side_effect = ValueError("signature rejected")
        with self.assertRaisesRegex(ValueError, "rejected"):
            secure.publish(self.signed, self.target, self.cert, secure.digest(self.target), self.record)
        self.assertEqual(self.target.read_bytes(), b"old")
        self.assertEqual(list(self.target.parent.iterdir()), [self.target])
        self.assertFalse(any(secure.STATE.iterdir()))

    def test_recover_missing_file_only_with_recorded_identity(self):
        with patch.object(secure, "trusted", side_effect=lambda path: path.stat()):
            self.assertIsNone(secure.old_image(self.target, ESP, self.cert))
            for path in secure.state_files():
                for field in ("partition", "certificate", "target"):
                    path.write_text(json.dumps(self.record | {field: "different"}))
                    with self.assertRaisesRegex(ValueError, "original"):
                        secure.old_image(self.target, ESP, self.cert)
                path.write_text(json.dumps(self.record))
                self.assertIsNone(secure.old_image(self.target, ESP, self.cert))
                path.unlink()
        self.command.assert_not_called()

    def test_publish_collision_refuses_overwrite(self):
        self.target.write_bytes(b"foreign")
        with self.assertRaises(OSError):
            secure.atomic_publish(self.signed, self.target, None)
        self.assertEqual(self.target.read_bytes(), b"foreign")

    def test_publish_and_stale_check(self):
        self.command.side_effect = None
        secure.publish(self.signed, self.target, self.cert, None, self.record)
        self.assertEqual(self.target.read_bytes(), self.signed.read_bytes())
        with patch.object(secure.os, "geteuid", return_value=0), \
                patch.object(Path, "is_mount", return_value=True), \
                patch.object(secure, "destination", return_value=(ROOT, ESP, self.target)):
            self.assertIn("match", secure.check_state())
            self.target.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "signed boot image"):
                secure.check_state()
            (secure.BOOT / "initramfs-linux.img").write_bytes(b"regenerated")
            with self.assertRaisesRegex(ValueError, "Rebuild"):
                secure.check_state()
        with patch.object(secure.os, "geteuid", return_value=1000):
            self.image.write_bytes(b"new")
            with self.assertRaisesRegex(ValueError, "Rebuild"):
                secure.check_state()

    def test_interrupted_publication_is_detected(self):
        secure.state_files()[1].write_text(json.dumps(self.record))
        with self.assertRaisesRegex(ValueError, "interrupted"):
            secure.check_state()

    def test_refresh_recovers_from_interruption_after_image_rename(self):
        self.command.side_effect = None
        current, pending = secure.state_files()
        pending.write_text(json.dumps(self.record))
        self.target.write_bytes(self.signed.read_bytes())
        with patch.object(secure, "trusted", side_effect=lambda path: path.stat()):
            previous = secure.old_image(self.target, ESP, self.cert)
        self.assertEqual(previous, self.record["image"])
        self.assertEqual(json.loads(current.read_text()), self.record)
        self.assertFalse(pending.exists())
        self.signed.write_bytes(b"refreshed")
        refreshed = self.record | dict(image=secure.digest(self.signed))
        secure.publish(self.signed, self.target, self.cert, previous, refreshed)
        self.assertEqual(json.loads(current.read_text()), refreshed)
        self.assertEqual(self.target.read_bytes(), self.signed.read_bytes())
        self.assertEqual(self.command.call_count, 2)

    def test_insufficient_efi_space_keeps_previous_image(self):
        self.target.write_bytes(b"previous")
        with patch.object(secure.shutil, "disk_usage") as usage:
            usage.return_value.free = 1024
            with self.assertRaisesRegex(ValueError, "Insufficient EFI"):
                secure.publish(self.signed, self.target, self.cert, secure.digest(self.target), self.record)
        self.assertEqual(self.target.read_bytes(), b"previous")
        self.assertFalse(any(secure.STATE.iterdir()))
        self.command.assert_not_called()

    def test_first_install_reserves_refresh_space_and_refresh_reclaims_old_image(self):
        mib = 2**20
        self.signed.write_bytes(bytes(mib))
        self.record["image"] = secure.digest(self.signed)
        self.command.side_effect = None
        with patch.object(secure.shutil, "disk_usage") as usage:
            usage.return_value.free = 3 * mib - 1
            with self.assertRaisesRegex(ValueError, "2 MiB free, 3 MiB needed"):
                secure.publish(self.signed, self.target, self.cert, None, self.record)
            self.assertFalse(self.target.exists())
            usage.return_value.free = 3 * mib
            secure.publish(self.signed, self.target, self.cert, None, self.record)
            usage.return_value.free = 2 * mib
            secure.publish(self.signed, self.target, self.cert, self.record["image"], self.record)
            self.assertEqual(secure.digest(self.target), self.record["image"])
