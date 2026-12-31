"""Verify partition installs using simulated devices, firmware and regular files only."""

from contextlib import nullcontext
from copy import deepcopy
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch
from uuid import UUID

if __package__:
    from . import install
else:
    import install


spec = spec_from_file_location("finalize", Path(__file__).parents[1] / "target/finalize.py")
finalize = module_from_spec(spec)
spec.loader.exec_module(finalize)

ROOT_ID = "11111111-2222-3333-4444-555555555555"
EFI_ID = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
FS_ID = "adffbafa-abcd-6789-9341-128934790717"
GIB = 2**30


class PartitionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.kernel = self.work / "kernel"
        self.kernel.write_bytes(b"test kernel")
        # Reproduce a blank 50 GiB target and an existing ESP on a larger disk.
        self.disk = dict(path="/dev/visor-test", size=120 * GIB, model="Test SSD", type="disk",
                         ro=False, pttype="gpt", fstype=None, mountpoints=[None])
        self.disk["maj:min"] = "249:0"
        self.root = dict(self.disk, type="part", path="/dev/visor-test3", parttype=install.ROOT_GUID,
                         partuuid=ROOT_ID, size=50 * GIB, fsver=None)
        self.root["maj:min"] = "249:3"
        self.esp = dict(self.disk, type="part", path="/dev/visor-test5", parttype=install.ESP_GUID,
                        partuuid=EFI_ID, size=GIB, fstype="vfat", fsver="FAT32")
        self.esp["maj:min"] = "249:5"
        self.disk["children"] = [self.root, self.esp]
        self.args = SimpleNamespace(disk=self.root["path"], diskseq=7, partuuid=ROOT_ID,
                                    esp_partuuid=EFI_ID, username="tester", hostname="visor")

        parent = self.work / "disk"
        self.nodes = {"249:0": parent, "249:3": parent / "p3", "249:5": parent / "p5"}
        self.entries = []
        for item, number, start in ((self.disk, 0, 0), (self.root, 3, GIB), (self.esp, 5, 80 * GIB)):
            node = self.nodes[item["maj:min"]]
            (node / "holders").mkdir(parents=True)
            (node / "size").write_text(str(item["size"] // 512))
            if number:
                (node / "partition").write_text(str(number))
                (node / "start").write_text(str(start // 512))
                self.entries.append(dict(node=item["path"], type=item["parttype"], uuid=item["partuuid"],
                                         size=item["size"] // 512, start=start // 512))
        (parent / "diskseq").write_text("7")
        names = {node["path"]: node["maj:min"] for node in (self.disk, self.esp, self.root)}
        self.signatures = []
        self.order = "0002,0001"
        self.previous = ("Boot0002* Windows Boot Manager\tHD(5,GPT," + EFI_ID +
                         ",0x1000,0x200000)/File(\\EFI\\Microsoft\\Boot\\bootmgfw.efi)0000424f\n"
                         "      dp: 04 01 2a 00\n    data: 00 00 42 4f\n"
                         "Boot0001* Limine\tHD(5,GPT," + EFI_ID +
                         ",0x1000,0x200000)/File(\\EFI\\limine\\limine_x64.efi)\n"
                         "Boot0009  Older Linux\tVenHw(...)\n")
        self.extra_entry = ""
        self.existing = self.work / "efi/EFI/BOOT/BOOTX64.EFI"
        self.enterContext(patch.object(install.subprocess, "run", side_effect=AssertionError("real command")))
        self.enterContext(patch.object(install.os, "access", return_value=True))
        self.enterContext(patch.object(install.uuid, "uuid4", return_value=UUID(FS_ID)))
        self.enterContext(patch.object(install, "progress"))
        self.enterContext(patch.object(install, "sys_block", side_effect=self.nodes.__getitem__))
        self.enterContext(patch.object(install, "block_node", side_effect=names.__getitem__))
        self.enterContext(patch.object(install, "swap_devices", return_value=set()))
        self.enterContext(patch.object(install, "protected_devices", return_value=set()))
        self.enterContext(patch.object(install, "disks", side_effect=lambda: [deepcopy(self.disk)]))
        self.enterContext(patch.object(install, "exclusive_disk", return_value=nullcontext()))
        self.enterContext(patch.object(install, "staging", return_value=nullcontext(self.work)))
        self.enterContext(patch.object(install, "verify_partition", side_effect=lambda d, p, i: names[p]))
        self.enterContext(patch.object(install, "mounted", side_effect=self.mount))
        self.enterContext(patch.object(install, "command", side_effect=self.command))

    def mount(self, path, target, kind, devno, options="defaults"):
        if kind == "vfat" and options.startswith("ro,"):
            self.existing.parent.mkdir(parents=True)
            self.existing.write_bytes(b"original bootloader")
        return nullcontext()

    def command(self, tool, *args, **kwargs):
        if tool == "sfdisk":
            self.assertEqual(args, ("--json", "--", self.disk["path"]))
            table = dict(label="gpt", unit="sectors", sectorsize=512, partitions=self.entries,
                         firstlba=34, lastlba=self.disk["size"] // 512 - 34)
            return json.dumps({"partitiontable": table}).encode()
        if tool == "wipefs":
            self.assertIn("--no-act", args)
            self.assertEqual(args[-1], self.root["path"])
            return json.dumps({"signatures": self.signatures}).encode()
        if tool == "fsck.fat":
            self.assertEqual(args, ("-n", self.esp["path"]))
        elif tool == "grub-mkstandalone":
            (self.work / "grubx64.efi").write_bytes(b"visor loader")
        elif tool == "blkid":
            return FS_ID.encode()
        elif tool == "efibootmgr":
            if args == ("-v",):
                return f"BootOrder: {self.order}\n{self.previous}{self.extra_entry}".encode()
            if args[0] == "--create-only":
                self.assertEqual(args[args.index("--part") + 1], "5")
                self.assertEqual(args[args.index("--disk") + 1], self.disk["path"])
                self.assertEqual(args[args.index("--loader") + 1], f"\\EFI\\Visor-{FS_ID}\\grubx64.efi")
                label = args[args.index("--label") + 1]
                loader = args[args.index("--loader") + 1]
                self.extra_entry += (f"Boot000A* {label}\tHD(5,GPT,{EFI_ID.upper()},0x1000,0x200000)"
                                     f"/File({loader})\n      dp: 04 01 2a 00\n")
            else:
                self.assertEqual(args, ("--bootorder", "0002,0001,000A"))
                self.order = args[1]
        elif tool == "python3":
            self.assertIn("--shared-efi", args)
            self.assertNotIn("--esp-uuid", args)
            self.assertEqual(kwargs["data"], b"test password\n")
        elif tool not in ("rsync", "udevadm", "mkfs.ext4"):
            self.fail(f"Unexpected operation {tool}")

    def install(self):
        install.install_partition(self.args, self.kernel, b"test password\n")

    def formatted(self):
        return [c.args[-1] for c in install.command.call_args_list if c.args[0].startswith("mkfs")]

    def test_selects_only_blank_linux_partition_with_one_local_esp(self):
        target, = install.partition_targets()
        display, _, _, _, root_number, esp_number = target
        self.assertEqual((root_number, esp_number), (3, 5))
        self.assertEqual(display, dict(path=self.root["path"], size=50 * GIB, kind="partition",
                                      model="Test SSD", parent=self.disk["path"], esp=self.esp["path"],
                                      diskseq=7, partuuid=ROOT_ID, esp_partuuid=EFI_ID))
        for item, changes in (
            (self.root, dict(fstype="ext4")), (self.root, dict(fstype="BitLocker")),
            (self.root, dict(parttype="ebd0a0a2-b9e5-4433-87c0-68b6b72699c7")),
            (self.root, dict(size=install.MIN_DISK - 1)), (self.root, dict(partuuid=EFI_ID)),
            (self.root, dict(ro=True)), (self.root, dict(mountpoints=["/mnt"])),
            (self.root, dict(children=[{"type": "crypt"}])), (self.root, dict(partflags="0x1")),
            (self.esp, dict(fstype="ntfs")), (self.esp, dict(fsver="FAT16")),
            (self.esp, dict(mountpoints=["/boot"])), (self.esp, dict(ro=True)),
            (self.disk, dict(pttype="dos")), (self.disk, dict(children=[self.root])),
            (self.disk, dict(children=[self.root, self.esp, self.esp])),
        ):
            with self.subTest(changes=changes), patch.dict(item, changes):
                self.assertEqual(list(install.partition_pairs(self.disk, set())), [])
        for devno in self.nodes:
            with self.subTest(protected=devno):
                self.assertEqual(list(install.partition_pairs(self.disk, {devno})), [])
        (self.nodes["249:3"] / "holders/dm-0").touch()
        self.assertEqual(list(install.partition_targets()), [])

    def test_rejects_stale_device_before_commands(self):
        for change in (dict(partuuid=FS_ID), dict(esp_partuuid=FS_ID), dict(diskseq=12),
                       dict(disk=self.disk["path"]), dict(esp_partuuid=None), dict(partuuid=None)):
            with self.subTest(change=change), patch.dict(vars(self.args), change):
                with self.assertRaises(install.InstallError):
                    self.install()
                install.command.assert_not_called()

    def test_partition_requires_exact_format_confirmation(self):
        argv = ["installer", "--disk", self.root["path"], "--diskseq", "7",
                "--partuuid", ROOT_ID, "--esp-partuuid", EFI_ID, "--confirm"]
        with patch.object(install, "live_source", return_value=self.kernel), patch.object(install.os, "geteuid", return_value=0):
            for text in ("ERASE " + self.root["path"], "FORMAT " + self.disk["path"], "FORMAT " + self.esp["path"]):
                with self.subTest(text=text), patch.object(install.sys, "argv", [*argv, text]):
                    with self.assertRaisesRegex(install.InstallError, "Type FORMAT"):
                        install.main()
        install.command.assert_not_called()

    def test_rejects_inconsistent_gpt_or_old_signature_before_format(self):
        for index, change in ((0, dict(uuid=FS_ID)), (1, dict(uuid=FS_ID)), (0, dict(attrs="RequiredPartition")),
                              (1, dict(start=2 * GIB // 512)), (0, dict(size=1024))):
            with self.subTest(change=change), patch.dict(self.entries[index], change):
                with self.assertRaises(install.InstallError):
                    self.install()
                self.assertEqual(self.formatted(), [])
        self.signatures.append({"type": "crypto_LUKS"})
        with self.assertRaisesRegex(install.InstallError, "signature"):
            self.install()
        self.assertEqual(self.formatted(), [])
        install.mounted.assert_not_called()

    def test_refuses_small_esp_before_format(self):
        with patch.object(install.shutil, "disk_usage", return_value=SimpleNamespace(free=0)):
            with self.assertRaisesRegex(install.InstallError, "free space"):
                self.install()
        self.assertEqual(self.formatted(), [])

    def test_requires_firmware_access_before_format(self):
        install.os.access.return_value = False
        with self.assertRaisesRegex(install.InstallError, "UEFI"):
            self.install()
        self.assertEqual(self.formatted(), [])
        install.mounted.assert_not_called()

    def test_rechecks_esp_identity_after_preflight(self):
        def replace_esp(_):
            self.esp["partuuid"] = FS_ID
            return SimpleNamespace(free=GIB)

        with patch.object(install.shutil, "disk_usage", side_effect=replace_esp):
            with self.assertRaises(install.InstallError):
                self.install()
        self.assertEqual(self.formatted(), [])

    def test_rechecks_blank_partition_after_preflight(self):
        def new_signature(_):
            self.signatures.append({"type": "ntfs"})
            return SimpleNamespace(free=GIB)

        with patch.object(install.shutil, "disk_usage", side_effect=new_signature):
            with self.assertRaisesRegex(install.InstallError, "signature"):
                self.install()
        self.assertEqual(self.formatted(), [])

    def test_only_selected_partition_formatted_and_efi_loader_added(self):
        self.install()
        self.assertEqual(self.formatted(), [self.root["path"]])
        self.assertEqual((self.work / "root/boot/vmlinuz-linux").read_bytes(), self.kernel.read_bytes())
        self.assertEqual(self.existing.read_bytes(), b"original bootloader")
        self.assertEqual((self.work / f"efi/EFI/Visor-{FS_ID}/grubx64.efi").read_bytes(), b"visor loader")
        self.assertIn(f"root=UUID={FS_ID}", (self.work / "grub.cfg").read_text())
        self.assertEqual(self.order, "0002,0001,000A")
        mounts = [(c.args[0], c.args[2], c.args[4].split(",")[0] if len(c.args) > 4 else "")
                  for c in install.mounted.call_args_list]
        self.assertEqual(mounts, [(self.esp["path"], "vfat", "ro"), (self.root["path"], "ext4", ""),
                                  (self.esp["path"], "vfat", "rw")])

    def test_reports_loader_location_if_firmware_rejects_registration(self):
        with patch.object(install, "register_entry", side_effect=install.subprocess.CalledProcessError(1, ["efibootmgr"])):
            with self.assertRaisesRegex(install.InstallError, f"EFI/Visor-{FS_ID}/grubx64.efi"):
                self.install()
        self.assertEqual(self.formatted(), [self.root["path"]])
        self.assertEqual(self.existing.read_bytes(), b"original bootloader")
        self.assertEqual(self.order, "0002,0001")

    def register(self, before):
        install.register_entry(self.disk, 5, EFI_ID, f"Visor-{FS_ID}", FS_ID, before)

    def test_boot_order_change_or_ambiguous_loader_stops_registration(self):
        before = install.firmware_snapshot()
        with self.assertRaises(install.InstallError):
            self.register(("0001,0002", before[1]))
        self.extra_entry = "Boot000B* Visor Linux adffbafa\tHD(...)\n"
        with self.assertRaisesRegex(install.InstallError, "label"):
            self.register(install.firmware_snapshot())
        self.assertTrue(all(c.args == ("efibootmgr", "-v") for c in install.command.call_args_list))

    def test_arch_efibootmgr_unwrapped_file_node(self):
        before = install.firmware_snapshot()

        def arch_format(*args, **kwargs):
            result = self.command(*args, **kwargs)
            if args[1] == "--create-only":
                self.extra_entry = self.extra_entry.replace("/File(", "/").replace(".efi)", ".efi")
            return result

        with patch.object(install, "command", side_effect=arch_format):
            self.register(before)
        self.assertEqual(self.order, "0002,0001,000A")

    def test_new_entry_must_be_active_and_point_to_selected_esp_and_loader(self):
        for find, replace in (("000A*", "000A "), ("HD(5,", "HD(3,"), (EFI_ID.upper(), ROOT_ID),
                              ("grubx64.efi", "other.efi"), ("HD(", "VenHw("),
                              ("000A*", "000A* Visor Linux adffbafa\tVenHw(...)\nBoot000B*")):
            with self.subTest(find=find, replace=replace):
                self.extra_entry = ""
                before = install.firmware_snapshot()

                def change_entry(*args, **kwargs):
                    result = self.command(*args, **kwargs)
                    if args[1] == "--create-only":
                        self.extra_entry = self.extra_entry.replace(find, replace)
                    return result

                with patch.object(install, "command", side_effect=change_entry), \
                        self.assertRaises(install.InstallError):
                    self.register(before)
                self.assertEqual(self.order, "0002,0001")

    def test_changes_to_previous_entries_stop_before_setting_order(self):
        previous = self.previous
        for change in (previous.replace("limine_x64.efi", "missing.efi"),
                       previous.replace("data: 00", "data: 01"),
                       previous.split("Boot0009")[0]):
            with self.subTest(change=change):
                self.previous, self.extra_entry = previous, ""
                before = install.firmware_snapshot()

                def change_previous(*args, **kwargs):
                    result = self.command(*args, **kwargs)
                    if args[1] == "--create-only":
                        self.previous = change
                    return result

                with patch.object(install, "command", side_effect=change_previous), \
                        self.assertRaisesRegex(install.InstallError, "preserve"):
                    self.register(before)
                self.assertEqual(self.order, "0002,0001")

    def test_rechecks_previous_loaders_after_setting_order(self):
        def drop_limine(*args, **kwargs):
            result = self.command(*args, **kwargs)
            if args[:2] == ("efibootmgr", "--bootorder"):
                self.previous = self.previous.replace("limine_x64.efi", "missing.efi")
            return result

        with patch.object(install, "command", side_effect=drop_limine), \
                self.assertRaisesRegex(install.InstallError, "Do not format again"):
            self.install()
        self.assertEqual(self.order, "0002,0001,000A")

    def test_setup_activates_all_boot_checks_only_in_target(self):
        helpers = self.work / "usr/local/lib/visor"
        helpers.mkdir(parents=True)
        names = ("04-visor-secure-update.hook", "05-visor-boot.hook", "99-visor-secure-boot.hook")
        for name in names:
            (helpers / name).write_text(name)
        with patch.object(finalize, "chroot"):
            finalize.set_login_and_identity(self.work, "tester", "visor", b"test password")
        for name in names:
            self.assertFalse((helpers / name).exists())
            self.assertEqual((self.work / "etc/pacman.d/hooks" / name).read_text(), name)

    def test_shared_efi_boot_on_root_without_bootctl_or_esp_fstab(self):
        boot = self.work / "boot"
        boot.mkdir()
        (boot / "vmlinuz-linux").write_bytes(b"kernel")
        with patch.object(finalize, "chroot") as chroot:
            with self.assertRaisesRegex(RuntimeError, "initramfs"):
                finalize.install_boot(self.work, FS_ID, None)
            (boot / "initramfs-linux.img").write_bytes(b"initramfs")
            chroot.reset_mock()
            finalize.install_boot(self.work, FS_ID, None)
            chroot.assert_called_once_with(self.work, "mkinitcpio", "-p", "linux")
        self.assertEqual((self.work / "etc/fstab").read_text(), f"UUID={FS_ID} / ext4 defaults 0 1\n")
