"""Exercise the personal live builder and its early boot checks without real keys or devices."""
from contextlib import redirect_stdout
import hashlib
from importlib.util import module_from_spec, spec_from_file_location
from io import StringIO
import os
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import uuid


spec = spec_from_file_location("live_builder", Path(__file__).with_name("build-live.py"))
live = module_from_spec(spec)
spec.loader.exec_module(live)


class BuilderTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        iso, key, cert, stub = (self.base / name for name in ("source.iso", "key", "cert", "stub"))
        for path in (iso, key, cert, stub):
            path.write_bytes(path.name.encode())
        key.chmod(0o600)
        self.args = SimpleNamespace(iso=iso, key=key, cert=cert, stub=stub,
                                    sha256=hashlib.sha256(iso.read_bytes()).hexdigest().upper(),
                                    output=self.base / "new.img", offline=False)
        self.entry = f"title Visor Linux {live.EDITIONS[0]}\noptions init=/bin/sh root=/dev/fake\n"
        self.root = b"v" * 512
        self.fail_at = None
        self.run = self.enterContext(patch.object(live, "run", side_effect=self.tool))
        self.pack = self.enterContext(patch.object(live, "pack", side_effect=self.make_disk))

    def tool(self, tool, *args, **kwargs):
        if tool == self.fail_at:
            raise subprocess.CalledProcessError(1, tool)
        if tool == "xorriso":
            snapshot = Path(args[args.index("-indev") + 1])
            self.assertFalse(snapshot.samefile(self.args.iso))
            self.assertEqual(snapshot.read_bytes(), self.args.iso.read_bytes())
            for index, option in enumerate(args):
                if option == "-extract":
                    dest = Path(args[index + 2])
                    data = {"entry": self.entry.encode(), "root.sfs": self.root}
                    dest.write_bytes(data.get(dest.name, b"fixture"))
        elif tool == "sbsign":
            Path(args[args.index("--output") + 1]).write_bytes(b"signed")
        elif tool not in ("cpio", "ukify", "sbverify"):
            self.fail(f"Unexpected external tool {tool}")

    def make_disk(self, work, signed, part, length, checksum):
        self.assertEqual(signed.read_bytes(), b"signed")
        self.assertEqual(length, len(self.root))
        self.assertEqual(checksum, hashlib.sha256(self.root).hexdigest())
        disk = work / "staged.img"
        disk.write_bytes(b"finished")
        return disk

    def test_requires_trusted_digest_before_extracting(self):
        for bad in ("", "f" * 63, "g" * 64, "0" * 64):
            with self.subTest(digest=bad), self.assertRaises(ValueError):
                self.args.sha256 = bad
                live.build(self.args)
        self.run.assert_not_called()
        self.assertFalse(self.args.output.exists())

    def test_rejects_exposed_key_and_nonregular_inputs(self):
        key = self.args.key
        key.chmod(0o640)
        with self.assertRaises(ValueError):
            live.validate(self.args)
        key.chmod(0o400)
        live.validate(self.args)
        link = self.base / "linked"
        os.link(key, link)
        with self.assertRaises(ValueError):
            live.validate(self.args)
        link.unlink()
        link.symlink_to(key)
        for field, value in (("key", link), ("cert", key), ("stub", self.base),
                             ("iso", link), ("output", self.base / "wrong.iso")):
            with self.subTest(field=field), patch.object(self.args, field, value), self.assertRaises(ValueError):
                live.validate(self.args)

    def test_existing_file_and_dangling_link_block_the_build(self):
        target = self.args.output
        target.write_bytes(b"original")
        with self.assertRaises(ValueError):
            live.build(self.args)
        self.assertEqual(target.read_bytes(), b"original")
        target.unlink()
        target.symlink_to(self.base / "missing")
        with self.assertRaises(ValueError):
            live.build(self.args)
        self.assertTrue(target.is_symlink())
        self.run.assert_not_called()

    def test_publication_never_replaces_a_concurrent_file(self):
        def race(*args):
            self.args.output.write_bytes(b"other")
            return self.make_disk(*args)

        self.pack.side_effect = race
        with self.assertRaises(FileExistsError):
            live.build(self.args)
        self.assertEqual(self.args.output.read_bytes(), b"other")

    def test_rejects_unknown_edition_and_incomplete_root_before_signing(self):
        for field, bad in (("entry", "title Other system"), ("root", b""), ("root", b"short")):
            with self.subTest(field=field), patch.object(self, field, bad):
                self.run.reset_mock()
                with self.assertRaises(ValueError):
                    live.build(self.args)
                self.assertEqual([call.args[0] for call in self.run.call_args_list], ["xorriso"])
                self.assertFalse(self.args.output.exists())

    def test_tool_or_packing_failure_stops_publication(self):
        for self.fail_at in ("xorriso", "cpio", "ukify", "sbsign", "sbverify"):
            with self.subTest(tool=self.fail_at), self.assertRaises(subprocess.CalledProcessError):
                live.build(self.args)
            self.pack.assert_not_called()
            self.assertFalse(self.args.output.exists())
        self.fail_at = None
        self.pack.side_effect = ValueError("read-back failed")
        with self.assertRaises(ValueError):
            live.build(self.args)
        self.assertFalse(self.args.output.exists())

    def test_signs_fixed_boot_options_instead_of_iso_entry_options(self):
        base = ["rdinit=/visor-init", "archisobasedir=visor", "copytoram=y", "noresume", "systemd.gpt_auto=no"]
        masks = [f"systemd.mask={unit}.service" for unit in
                 ("NetworkManager", "wpa_supplicant", "bluetooth", "systemd-networkd")]
        for offline in (False, True):
            with self.subTest(offline=offline), redirect_stdout(StringIO()):
                self.run.reset_mock()
                self.args.offline = offline
                live.build(self.args)
                commands = [call.args for call in self.run.call_args_list]
                ukify, = [cmd for cmd in commands if cmd[0] == "ukify"]
                options, = [arg.split("=", 1)[1] for arg in ukify if arg.startswith("--cmdline=")]
                self.assertCountEqual(options.split(), base + (masks if offline else []))
                self.assertEqual(commands[-1][:3], ("sbverify", "--cert", self.args.cert))
                self.assertEqual(self.args.output.read_bytes(), b"finished")
                self.args.output.unlink()


class InitTests(unittest.TestCase):
    # Source the generated script with fake initramfs functions and no external programs
    # on PATH. The first root mount and the permanent failure loop both stop the harness.
    STUBS = """
PATH=./empty
mount_setup() { :; }
run_earlyhook() { :; }
run_hook() { :; }
poll_device() { [ "$1" = "/dev/disk/by-partuuid/$PART" ]; }
blockdev() { echo "$LENGTH"; }
sleep() { exit 71; }
mount() {
    for arg do
        case "$arg" in
            tmpfs) return 0 ;;
            remount,ro) echo protect >> events; return 0 ;;
        esac
    done
    echo root >> events
    exit 72
}
dd() {
    for arg do
        case "$arg" in
            if=*) source=${arg#if=} ;;
            of=*) copied=${arg#of=} ;;
        esac
    done
    [ "$source" = "/dev/disk/by-partuuid/$PART" ] && [ -n "$copied" ] || return 1
    echo copy >> events
}
sha256sum() {
    echo digest >> events
    [ "$1" = "$copied" ] && [ -n "$SUM" ] || return 1
    echo "$SUM  $1"
}
losetup() {
    echo loop >> events
    for arg do
        case "$arg" in
            --read-only) ro=yes ;;
            "$copied") ram_copy=yes ;;
        esac
    done
    [ "$ro" = yes ] && [ "$ram_copy" = yes ] && echo fixture
}
"""

    def test_only_the_verified_ram_copy_reaches_a_root_mount(self):
        work = Path(self.enterContext(tempfile.TemporaryDirectory()))
        part = uuid.uuid4()
        checksum = hashlib.sha256(b"a" * 512).hexdigest()
        with patch.object(live, "run"):
            live.initrd(work, part, 512, checksum)
        (work / "init_functions").write_text(self.STUBS)
        (work / "udev").touch()
        script = (work / "visor-init").read_text()
        script = script.replace("/init_functions", "./init_functions").replace("/hooks/udev", "./udev")
        script = script.replace("/dev/console", "./console").replace("/run/archiso", "./archiso")
        script = script.replace("/sysroot", "./sysroot")
        events = work / "events"
        for length, result, code, expected in (
                (511, checksum, 71, []),
                (512, "", 71, ["copy", "protect", "digest"]),
                (512, "0" * 64, 71, ["copy", "protect", "digest"]),
                (512, checksum, 72, ["copy", "protect", "digest", "loop", "root"])):
            with self.subTest(length=length, result=result):
                events.write_text("")
                boot = subprocess.run(["/bin/sh"], input=script, cwd=work, text=True, timeout=5,
                                      capture_output=True, env=dict(PART=str(part), LENGTH=str(length), SUM=result))
                self.assertEqual(boot.returncode, code, boot.stderr)
                self.assertEqual(events.read_text().splitlines(), expected)
