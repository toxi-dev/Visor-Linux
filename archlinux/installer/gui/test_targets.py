"""Exercise Setup with simulated disks. Never invoke sudo, kdialog or a disk operation."""

import json
from pathlib import Path
from subprocess import CompletedProcess
import unittest
from unittest.mock import patch

if __package__:
    from .test_welcome import load_launcher
else:
    from test_welcome import load_launcher


DISK = {"path": "/dev/vda", "size": 24 * 2**30, "model": "Test disk", "diskseq": 7}
PART = {
    "kind": "partition", "path": "/dev/nvme0n1p3", "size": 50 * 2**30,
    "parent": "/dev/nvme0n1", "model": "Test <disk>", "diskseq": 11,
    "esp": "/dev/nvme0n1p5", "partuuid": "11111111-2222-3333-4444-555555555555",
    "esp_partuuid": "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
}


class TargetTests(unittest.TestCase):
    def setUp(self):
        self.app = load_launcher()
        self.run = self.enterContext(patch.object(self.app.subprocess, "run"))
        self.spawn = self.enterContext(patch.object(self.app.subprocess, "Popen"))
        self.enterContext(patch.object(Path, "is_dir", return_value=True))

    def test_invalid_or_ambiguous_targets_are_rejected(self):
        for targets in (
            [PART, PART], [{**DISK, "kind": "unknown"}], [{**PART, "kind": "disk"}],
            [{**PART, "esp": PART["path"]}], [{**PART, "esp": "/dev/../bad"}],
            [{**PART, "size": 16 * 2**30 - 1}], [{**PART, "diskseq": True}],
            [{**PART, "partuuid": None}], [{**PART, "esp_partuuid": PART["partuuid"]}],
            [{k: v for k, v in PART.items() if k != "esp_partuuid"}],
            [{k: v for k, v in PART.items() if k != "kind"}],
        ):
            with self.subTest(targets=targets), self.assertRaises(RuntimeError):
                self.run.return_value = CompletedProcess([], 0, json.dumps(targets))
                self.app.list_disks()
        self.spawn.assert_not_called()

    def test_refresh_rescans_before_accepting_a_target(self):
        self.run.side_effect = [
            CompletedProcess([], 0, "[]"), CompletedProcess([], 0, ""),
            CompletedProcess([], 0, json.dumps([DISK])), CompletedProcess([], 0, "refresh"),
            CompletedProcess([], 0, json.dumps([PART])), CompletedProcess([], 0, PART["path"]),
        ]
        self.assertEqual(self.app.choose_target(), PART)
        empty = self.run.call_args_list[1].args[0]
        self.assertIn("Refresh", empty)
        self.assertIn("unmounted", empty[empty.index("--yesno") + 1])
        self.spawn.assert_not_called()

    def test_cancel_when_no_drives_exits_before_credentials(self):
        self.run.side_effect = [CompletedProcess([], 0, "[]"), CompletedProcess([], 1, "")]
        with self.assertRaises(self.app.Cancelled):
            self.app.install()
        self.assertEqual(self.run.call_count, 2)
        self.spawn.assert_not_called()

    def test_prompts_distinguish_partition_and_whole_disk(self):
        action, prompt = self.app.confirmation_prompt(PART)
        self.assertEqual(action, "FORMAT " + PART["path"])
        for phrase in (PART["esp"], "without formatting", "BitLocker", "UEFI", "50.0 GiB", "&lt;disk&gt;"):
            self.assertIn(phrase, prompt)
        self.assertNotIn("Erase the entire disk", prompt)
        action, prompt = self.app.confirmation_prompt(DISK)
        self.assertEqual(action, "ERASE " + DISK["path"])
        self.assertIn("replace the partition table", prompt)

    def test_wrong_action_or_changed_identity_cancels(self):
        for confirmation, change in (
            ("ERASE " + PART["path"], {}),
            ("FORMAT " + PART["parent"], {}),
            ("FORMAT " + PART["path"], {"diskseq": 12}),
            ("FORMAT " + PART["path"], {"esp": "/dev/nvme0n1p4"}),
            ("FORMAT " + PART["path"], {"partuuid": "00000000-1111-2222-3333-444444444444"}),
            ("FORMAT " + PART["path"], {"esp_partuuid": "00000000-1111-2222-3333-444444444444"}),
        ):
            with (
                self.subTest(confirmation=confirmation, change=change),
                patch.object(self.app, "list_disks", side_effect=[[PART], [{**PART, **change}]]),
                patch.object(self.app, "dialog", side_effect=[
                    PART["path"], "tester", "visor", "testphrase", confirmation, "",
                ]),
            ):
                self.assertEqual(self.app.install(), 1)
                self.spawn.assert_not_called()

    def test_confirmed_target_passes_only_its_identifiers(self):
        for disk, verb in ((DISK, "ERASE"), ({**DISK, "kind": "disk"}, "ERASE"), (PART, "FORMAT")):
            confirmation = verb + " " + disk["path"]
            with (
                self.subTest(disk=disk),
                patch.object(self.app, "list_disks", return_value=[DISK, PART] if disk == PART else [disk]),
                patch.object(self.app, "dialog", side_effect=[
                    disk["path"], "tester", "visor", "testphrase", confirmation,
                    "org.kde.kdialog-123 /ProgressDialog", "",
                ]),
            ):
                self.spawn.reset_mock()
                process = self.spawn.return_value.__enter__.return_value
                process.wait.return_value = 0
                self.assertEqual(self.app.install(), 0)
                self.spawn.assert_called_once()
                args = self.spawn.call_args.args[0]
                self.assertEqual(args[args.index("--disk") + 1], disk["path"])
                self.assertEqual(args[args.index("--diskseq") + 1], str(disk["diskseq"]))
                self.assertEqual(args[args.index("--confirm") + 1], confirmation)
                self.assertNotIn("testphrase", args)
                process.stdin.__enter__.return_value.write.assert_called_once_with(b"testphrase\n")
                if disk == PART:
                    self.assertEqual(args[args.index("--partuuid") + 1], PART["partuuid"])
                    self.assertEqual(args[args.index("--esp-partuuid") + 1], PART["esp_partuuid"])
                else:
                    self.assertNotIn("--partuuid", args)
                    self.assertNotIn("--esp-partuuid", args)

    def test_registration_failure_shows_loader_without_opening_details(self):
        loader = "EFI/Visor-adffbafa-abcd-6789-9341-128934790717/grubx64.efi"
        process = self.spawn.return_value.__enter__.return_value
        process.wait.return_value = 3
        process.stdout = [b"testphrase\n", f"Visor boot file: {loader}\n".encode()]
        with patch.object(self.app, "dialog", side_effect=["org.kde.kdialog-123 /ProgressDialog", ""]) as dialog:
            result = self.app.write_installation(PART, "tester", "visor", "FORMAT " + PART["path"], "testphrase")
        self.assertEqual(result, 1)
        self.spawn.assert_called_once()
        kind, message, details = dialog.call_args.args
        self.assertEqual(kind, "--detailederror")
        for phrase in ("is installed", "Do not format again", "Boot from file", PART["path"], PART["esp"], loader):
            self.assertIn(phrase, message)
        self.assertNotIn("Installation failed", message)
        self.assertNotIn("testphrase", message + details)

    def test_unrelated_failure_cannot_suggest_booting_an_unverified_file(self):
        loader = "EFI/Visor-adffbafa-abcd-6789-9341-128934790717/grubx64.efi"
        for disk, code, path in ((PART, 1, loader), (DISK, 3, loader), (PART, 3, "EFI/other.efi")):
            with self.subTest(disk=disk, code=code, path=path), \
                    patch.object(self.app, "dialog", side_effect=["org.kde.kdialog-123 /ProgressDialog", ""]) as dialog:
                process = self.spawn.return_value.__enter__.return_value
                process.wait.return_value = code
                process.stdout = [f"Visor boot file: {path}\n".encode()]
                confirmation, _ = self.app.confirmation_prompt(disk)
                self.assertEqual(self.app.write_installation(disk, "tester", "visor", confirmation, "testphrase"), 1)
                self.assertNotIn("Boot from file", dialog.call_args.args[1])
