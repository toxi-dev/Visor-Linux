"""Offline release policy, provenance and preview backup regressions."""
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch
import hashlib
import os
import tempfile
import unittest


def load(name):
    loader = SourceFileLoader(name, str(Path(__file__).with_name(name)))
    mod = module_from_spec(spec_from_loader(name, loader))
    loader.exec_module(mod)
    return mod


u = load("visor-update")
audit = load("audit-preview.py")
OLD = "2027.01.01.2-1"
NEW = "2027.01.01.3-1"
ARCH = """[options]
SigLevel = PackageRequired
SigLevel = PackageTrustedOnly
SigLevel = DatabaseOptional
SigLevel = DatabaseTrustedOnly
[core]
Usage = All
"""
VISOR = """[visor]
Usage = All
SigLevel = PackageRequired
SigLevel = PackageTrustedOnly
SigLevel = DatabaseRequired
SigLevel = DatabaseTrustedOnly
Server = file:///repo
"""


class TestRelease(unittest.TestCase):
    def test_arch_optional_allowed(self):
        u.release_policy(ARCH + VISOR, OLD)
        u.release_policy(ARCH, None)

    def test_reject_weak_or_inherited(self):
        for flag in ("DatabaseOptional", "DatabaseNever", "DatabaseTrustAll", "PackageNever"):
            with self.subTest(flag=flag), self.assertRaises(u.UpdateError):
                u.release_policy(ARCH + VISOR.replace("DatabaseRequired", flag), OLD)
        with self.assertRaises(u.UpdateError):
            u.release_policy(ARCH + VISOR.replace("SigLevel = DatabaseTrustedOnly", ""), None)

    def test_disabled_or_missing(self):
        for conf in (ARCH, ARCH + VISOR * 2, ARCH + VISOR.replace("All", "Search"),
                     ARCH + VISOR.replace("Server =", "Disabled ="),
                     ARCH.replace("[core]", "IgnorePkg = visor-*\n[core]") + VISOR):
            with self.assertRaises(u.UpdateError):
                u.release_policy(conf, OLD)

    @patch.object(u.subprocess, "run")
    def test_local_release(self, run):
        with tempfile.TemporaryDirectory() as d, patch.object(u, "MARKER", Path(d) / "version"):
            run.return_value = CompletedProcess([], 0, f"{u.TOOLS} {OLD}\n")
            u.MARKER.write_text(OLD + "\n")
            self.assertEqual(u.installed_release(), OLD)
            self.assertIn("release 2027.01.01.2", u.describe(OLD))
            u.MARKER.write_text(NEW + "\n")
            with self.assertRaises(u.UpdateError):
                u.installed_release()
            u.MARKER.unlink()
            u.MARKER.symlink_to("missing")
            with self.assertRaises(u.UpdateError):
                u.installed_release()

    @patch.object(u.subprocess, "run")
    def test_shadowed_or_absent(self, run):
        for row in ("", f"core {u.TOOLS} {NEW}", f"visor {u.TOOLS} invalid",
                    f"visor {u.TOOLS} {NEW}\nextra {u.TOOLS} {OLD}"):
            run.return_value = CompletedProcess([], 0, row)
            with self.assertRaises(u.UpdateError):
                u.candidate("/tmp/fixture", OLD, {})

    @patch.object(u.subprocess, "run")
    def test_older_mirror(self, run):
        run.side_effect = [CompletedProcess([], 0, f"visor {u.TOOLS} {OLD}"), CompletedProcess([], 0, "-1")]
        with self.assertRaises(u.UpdateError):
            u.candidate("/tmp/fixture", NEW, {})

    @patch.object(u, "candidate", return_value=NEW)
    @patch.object(u.subprocess, "run")
    def test_suppressed_release(self, run, candidate):
        run.return_value = CompletedProcess([], 2, "")
        with self.assertRaises(u.UpdateError):
            u.preview([], False, True, OLD)

    def test_reviewed_inventory(self):
        self.assertEqual(len(audit.FILES), 14)
        for name, (mode, digest) in audit.FILES.items():
            self.assertNotIn("..", Path(name).parts)
            self.assertFalse(Path(name).is_absolute())
            self.assertIn(mode, (0o644, 0o755))
            self.assertRegex(digest, "^[0-9a-f]{64}$")


class TestBackup(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.path = self.root / "tool"
        self.path.write_bytes(b"known")
        self.path.chmod(0o755)
        files = patch.object(audit, "FILES", {"tool": (0o755, hashlib.sha256(b"known").hexdigest())})
        files.start()
        self.addCleanup(files.stop)

    def test_backup_preserves_original(self):
        data = audit.collect(self.root, set(), os.geteuid())
        dest = audit.backup(data, self.root)
        self.assertEqual((dest / "tool").read_bytes(), self.path.read_bytes())
        self.assertEqual((dest / "source-commit").read_text().strip(), audit.BASE)
        self.assertEqual(dest.stat().st_mode & 0o777, 0o700)

    def test_owned_modified_and_links(self):
        with self.assertRaises(ValueError):
            audit.collect(self.root, {"/tool"}, os.geteuid())
        self.path.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            audit.collect(self.root, set(), os.geteuid())
        self.path.unlink()
        self.path.symlink_to("absent")
        with self.assertRaises(ValueError):
            audit.collect(self.root, set(), os.geteuid())


class TestEarlyPreview(unittest.TestCase):
    def test_plan_enumerates_only_exact_conflicts(self):
        plan = audit.plan(audit.EARLY_FILES, audit.EARLY)
        self.assertEqual(len(plan["existing_conflicts"]), 12)
        self.assertEqual(set(plan["new_paths"]), audit.ADDITIONS | {audit.MARKER})
        self.assertFalse(plan["execution_enabled"])
        self.assertTrue(plan["dry_run"])
        self.assertEqual(set(audit.FILES) - set(audit.EARLY_FILES), audit.ADDITIONS)
        self.assertEqual({path for path in audit.EARLY_FILES if audit.FILES[path] != audit.EARLY_FILES[path]},
                         {"usr/local/bin/visor-update", "usr/local/bin/visor-secure-update"})

    def test_known_absences_only(self):
        item = (0o644, hashlib.sha256(b"content").hexdigest())
        with tempfile.TemporaryDirectory() as d, patch.object(audit, "FILES", {"old": item, "new": item}), \
                patch.object(audit, "EARLY_FILES", {"old": item}):
            root = Path(d)
            path = root / "old"
            path.write_bytes(b"content")
            path.chmod(0o644)
            def collect(owned=()):
                return audit.collect(root, owned, os.geteuid(), audit.EARLY)
            self.assertEqual(collect(), {"old": b"content"})
            with self.assertRaises(ValueError):
                collect({"/new"})
            (root / "new").symlink_to("absent")
            with self.assertRaises(ValueError):
                collect()
            (root / "new").unlink()
            path.unlink()
            with self.assertRaises(FileNotFoundError):
                collect()

    def test_wrong_baseline_cannot_back_up(self):
        with tempfile.TemporaryDirectory() as d, self.assertRaises(ValueError):
            audit.backup({"usr/local/bin/visor-update": b"unknown"}, d, audit.EARLY)


class DesktopPayload(unittest.TestCase):
    def setUp(self):
        self.src = Path(__file__).resolve().parents[1]
        self.entries = [line.split() for line in
                        (self.src / "updates/desktop-package-files.txt").read_text().splitlines()]

    def test_only_immutable_desktop_files(self):
        tools = {line.split()[1] for line in
                 (self.src / "updates/system-package-files.txt").read_text().splitlines()}
        self.assertEqual(len(self.entries), 19)
        self.assertEqual(len({name for name, mode in self.entries}), 19)
        for name, mode in self.entries:
            self.assertNotIn(name, tools)
            self.assertNotIn("..", Path(name).parts)
            self.assertNotRegex(name, r"live|installer|plasmalogin|skel|look-and-feel")
            if name.startswith("usr/local/bin/"):
                self.assertIn(name, {"usr/local/bin/visor-settings", "usr/local/bin/visor-inspect"})
                self.assertEqual(mode, "0755")
            else:
                self.assertTrue(name.startswith("usr/share/"))
                self.assertEqual(mode, "0644")

    def test_rendered_editions(self):
        import subprocess
        for edition in ("home", "cybersecurity", "cybersecurity-lab"):
            with self.subTest(edition=edition), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / "etc").mkdir()
                (root / "etc/os-release").write_text(f"VARIANT_ID={edition}\n")
                subprocess.run([self.src / "desktop/stage.sh", root], check=True, umask=0o022)
                for name, mode in self.entries:
                    item = root / name
                    self.assertTrue(item.is_file() and not item.is_symlink())
                    self.assertEqual(item.stat().st_mode & 0o777, int(mode, 8))
                    self.assertNotIn(b"%ACCENT%", item.read_bytes())
                guide = (root / "usr/share/visor/guide/Guide.qml").read_text()
                self.assertIn(f'property string edition: "{edition}"', guide)
                menu = (root / "usr/share/applications/visor-guide.desktop").read_text()
                self.assertEqual("Desktop Action Lab" in menu, edition.endswith("-lab"))
                self.assertNotIn("Desktop Action Live", menu)


class DesktopReleases(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.marker = Path(folder.name) / "marker"
        self.release = Path(folder.name) / "release"
        self.marker.write_text(OLD + "\n")
        self.release.write_text("VARIANT_ID=home\n")
        for attr, value in (("DESKTOP_MARKER", self.marker), ("RELEASE", self.release)):
            setting = patch.object(u, attr, value)
            setting.start()
            self.addCleanup(setting.stop)
        self.package = "visor-desktop-home"

    @patch.object(u.subprocess, "run")
    def test_edition_inventory(self, run):
        run.return_value = CompletedProcess([], 0, f"{self.package} {OLD}\n")
        self.assertEqual(u.installed_desktop(), {self.package: OLD})
        for variant in ("VARIANT_ID=usb", "VARIANT_ID=cybersecurity", "VARIANT_ID=home\nVARIANT_ID=home"):
            self.release.write_text(variant)
            with self.assertRaises(u.UpdateError):
                u.installed_desktop()

    @patch.object(u.subprocess, "run")
    def test_extra_edition_and_marker_mismatch(self, run):
        for lines in (f"{self.package} {OLD}\nvisor-desktop-cybersecurity {OLD}",
                      f"{self.package} {NEW}", "linux 1"):
            run.return_value = CompletedProcess([], 0, lines)
            with self.assertRaises(u.UpdateError):
                u.installed_desktop()
        self.marker.unlink()
        self.assertEqual(u.installed_desktop(), {})
        run.return_value = CompletedProcess([], 0, f"{self.package} {OLD}")
        with self.assertRaises(u.UpdateError):
            u.installed_desktop()

    def test_desktop_exclusion(self):
        for pattern in ("visor-desktop-*", self.package):
            with self.assertRaises(u.UpdateError):
                u.release_policy(ARCH.replace("[core]", f"IgnorePkg = {pattern}\n[core]") + VISOR,
                                 {u.TOOLS: OLD, self.package: OLD})

    @patch.object(u.subprocess, "run")
    def test_all_editions_in_repository(self, run):
        rows = "\n".join(f"visor visor-desktop-{v} {NEW}" for v in u.EDITIONS)
        run.side_effect = [CompletedProcess([], 0, rows), CompletedProcess([], 0, "1")]
        self.assertEqual(u.candidate("/fixture", OLD, {}, self.package), NEW)

    @patch.object(u.subprocess, "run")
    def test_missing_duplicate_and_old_desktop(self, run):
        for row in ("", f"visor {self.package} {NEW}\nextra {self.package} {NEW}", f"visor {self.package} {OLD}"):
            run.side_effect = [CompletedProcess([], 0, row), CompletedProcess([], 0, "-1")]
            with self.assertRaises(u.UpdateError):
                u.candidate("/fixture", NEW, {}, self.package)

    @patch.object(u, "candidate", return_value=NEW)
    @patch.object(u.subprocess, "run")
    def test_skipped_desktop_before_and_after(self, run, candidate):
        run.return_value = CompletedProcess([], 0, f"{u.TOOLS} {OLD} -> {NEW}\n")
        with self.assertRaisesRegex(u.UpdateError, self.package):
            u.preview([], False, True, {u.TOOLS: OLD, self.package: OLD})
        run.return_value = CompletedProcess([], 0, "-1")
        with self.assertRaisesRegex(u.UpdateError, self.package):
            u.confirm_upgrade({self.package: NEW}, {self.package: OLD})
        with self.assertRaisesRegex(u.UpdateError, self.package):
            u.confirm_upgrade({self.package: NEW}, {})
