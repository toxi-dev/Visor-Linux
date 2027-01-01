"""Offline preflight, trust database and transaction gate tests."""
import importlib.machinery
import importlib.util
import pathlib
import os
import json
from types import SimpleNamespace
import tempfile
import struct
import unittest
import uuid
from unittest.mock import patch
loader=importlib.machinery.SourceFileLoader("secure_update",str(pathlib.Path(__file__).with_name("visor-secure-update")))
m=importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name,loader));loader.exec_module(m)

class SecureUpdateTest(unittest.TestCase):
    def config(self):
        return {"esp_partuuid":"12345678-4321-1234-9876-1234567890ab","key_partuuid":"87654321-4321-1234-9876-1234567890ab","key":"@/private/db.key","cert":"@/private/db.pem","certificate_sha256":"a"*64}
    def test_strict_config(self):
        self.assertEqual(m.config_data(self.config()),self.config())
        for field,value in (("esp_partuuid","wrong"),("key_partuuid",self.config()["esp_partuuid"]),("key","../db.key"),("key","/etc/key"),("key","@//db.key"),("cert","@/private/db.key"),("certificate_sha256","x"*64)):
            with self.subTest(field=field,value=value),self.assertRaises(ValueError):
                m.config_data(self.config()|{field:value})
    def test_exact_firmware_certificate(self):
        cert=b"certificate"; owner=b"\0"*16
        data=uuid.UUID("a5c059a1-94e4-4aa7-87b5-ab155c2bf072").bytes_le+struct.pack("<III",28+16+len(cert),0,16+len(cert))+owner+cert
        self.assertTrue(m.enrolled_certificate(cert,data))
        self.assertFalse(m.enrolled_certificate(b"other certificate",data))
        with self.assertRaises(ValueError): m.enrolled_certificate(cert,data[:-1])
    def test_gate_requires_active_lock(self):
        with tempfile.TemporaryDirectory() as d:
            base=pathlib.Path(d);state=base/"state";state.mkdir();cfg=base/"config";active=base/"active"
            with patch.object(m,"STATE",state),patch.object(m,"CONFIG",cfg),patch.object(m,"ACTIVE",active):
                m.gate()
                (state/"image.json").touch()
                m.gate()  # manual-signing installations retain their existing warning flow
                cfg.touch()
                with self.assertRaises(ValueError):m.gate()
                fd=m.authorize_update()
                try:m.gate()
                finally:
                    import os
                    os.close(fd)
                with self.assertRaises(ValueError):m.gate()
    def test_stale_marker_reused_but_live_marker_refused(self):
        with tempfile.TemporaryDirectory() as d,patch.object(m,"ACTIVE",pathlib.Path(d)/"active"):
            fd=m.authorize_update()
            with self.assertRaises(BlockingIOError):m.authorize_update()
            os.close(fd)
            fd=m.authorize_update()
            self.assertEqual(m.ACTIVE.read_text(),str(os.getpid()))
            os.close(fd)
            m.ACTIVE.unlink()
            m.ACTIVE.symlink_to(pathlib.Path(d)/"victim")
            with self.assertRaises(OSError):m.authorize_update()
            self.assertFalse((pathlib.Path(d)/"victim").exists())

    def test_journal_durable_transitions(self):
        with tempfile.TemporaryDirectory() as d,patch.object(m,"STATE",pathlib.Path(d)),patch.object(m,"get_signer") as signer:
            self.assertIsNone(m.journal_stage())
            for stage in ("packages-running","packages-complete","verified"):
                m.journal(stage)
                self.assertEqual(m.journal_stage(),stage)
                self.assertEqual((m.STATE/"update-transaction.json").stat().st_mode & 0o777,0o600)
            self.assertEqual(signer.return_value.sync_dir.call_count,3)
            (m.STATE/"update-transaction.json").write_text('{"stage":"untrusted","updated":1}')
            with self.assertRaises(ValueError):m.journal_stage()

    def test_existing_image_can_match_interrupted_pending_record(self):
        with tempfile.TemporaryDirectory() as d,patch.object(m,"STATE",pathlib.Path(d)):
            target=m.STATE/"visor.efi";target.write_bytes(b"fixture")
            secure=SimpleNamespace(trusted=lambda p:p.stat(),digest=lambda p:"actual")
            record={"target":str(target),"partition":"part","certificate":"cert","image":"actual"}
            (m.STATE/"image.json").write_text(json.dumps(record|{"image":"old"}))
            (m.STATE/"pending.json").write_text(json.dumps(record))
            self.assertEqual(m.matching_record(secure,target,"part","cert"),record)
            for identity,cert in (("other","cert"),("part","other")):
                with self.assertRaises(ValueError):m.matching_record(secure,target,identity,cert)
            (m.STATE/"pending.json").unlink()
            with self.assertRaises(ValueError):m.matching_record(secure,target,"part","cert")

    def test_repair_gates_completed_package_transaction(self):
        # The repair path must return before touching disks with a missing or interrupted journal.
        secure=SimpleNamespace(trusted=lambda p:None,RELEASE=SimpleNamespace(read_text=lambda:"ID=visor"),
                               LIVE=SimpleNamespace(exists=lambda:False))
        with tempfile.TemporaryDirectory() as d:
            config=pathlib.Path(d)/"config";config.write_text(json.dumps(self.config()));config.chmod(0o600)
            with patch.object(m,"CONFIG",config),patch.object(m,"PACMAN_LOCK",pathlib.Path(d)/"db.lck"),patch.object(m,"get_signer",return_value=secure),patch.object(m.os,"readlink",side_effect=["private","host"]),patch.object(m,"journal_stage",return_value="packages-running"),patch.object(m,"part") as part:
                with self.assertRaisesRegex(ValueError,"No completed package transaction"):m.inside([],repair=True)
                part.assert_not_called()

    def test_untrusted_updater_never_executed(self):
        with patch.object(m, "get_signer") as signer, patch.object(m.runpy, "run_path") as run:
            signer.return_value.trusted.side_effect = ValueError("unsafe parent")
            with self.assertRaises(ValueError):
                m.package_policy()
            signer.return_value.trusted.assert_called_once_with(pathlib.Path("/usr/local/bin/visor-update"))
            run.assert_not_called()

    def test_offline_repair_skips_repo_policy_only_after_completion(self):
        with patch.object(m, "package_policy", side_effect=ValueError("bad repo")) as policy, \
             patch.object(m, "refresh_signed") as sign, patch.object(m, "journal_stage") as state:
            for state.return_value in (None, "verified", "packages-running"):
                with self.assertRaises(ValueError):
                    m.prepare_transaction([], True, "esp", "key", "cert")
            state.return_value = "packages-complete"
            with self.assertRaises(ValueError):
                m.prepare_transaction(["linux"], True, "esp", "key", "cert")
            sign.assert_not_called()
            self.assertFalse(m.prepare_transaction([], True, "esp", "key", "cert"))
            sign.assert_called_once_with("esp", "key", "cert")
            policy.assert_not_called()
            with self.assertRaisesRegex(ValueError, "bad repo"):
                m.prepare_transaction([], False, "esp", "key", "cert")
            policy.assert_called_once_with([])

    def test_check_pacman_integrity_before_re_sign(self):
        with tempfile.TemporaryDirectory() as d,patch.object(m,"PACMAN_LOCK",pathlib.Path(d)/"db.lck"),patch.object(m,"command") as command,patch.object(m,"journal") as journal:
            m.refresh_signed("/efi","key","cert")
            self.assertEqual(command.call_args_list[0].args,("/usr/bin/pacman","-Dk"))
            self.assertEqual(command.call_args_list[1].args[:2],("/usr/bin/pacman","-Qk"))
            self.assertEqual(command.call_args_list[2].args[:2],(m.SIGNER,"install"))
            journal.assert_called_once_with("verified")
            command.reset_mock();journal.reset_mock()
            import subprocess
            command.side_effect=subprocess.CalledProcessError(1,"pacman")
            with self.assertRaises(subprocess.CalledProcessError):m.refresh_signed("/efi","key","cert")
            command.assert_called_once_with("/usr/bin/pacman","-Dk")
            journal.assert_not_called()
if __name__=="__main__":unittest.main()
