"""Offline preflight, trust database and transaction gate tests."""
import importlib.machinery
import importlib.util
import pathlib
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
if __name__=="__main__":unittest.main()
