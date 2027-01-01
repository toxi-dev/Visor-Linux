"""Drive Map fixture tests. No device I/O or file contents are accessed."""
import json
from pathlib import Path
import runpy
import unittest

MAP=runpy.run_path(str(Path(__file__).with_name("visor-drive-map")))
ESP=MAP["ESP"]

def node(name="nvme0n1", kind="disk", major="259:0", **kw):
    d=dict(kname=name,type=kind,size=2**40,rm=False,ro=False,tran="nvme",
           fstype=None,parttype=None,label=None,mountpoints=[None],children=[])
    d["maj:min"]=major
    d.update(kw)
    return d

def index(*rows):
    return MAP["mount_index"]("\n".join(rows).encode())

def line(number, path, fs="ext4", root="/"):
    return f"20 1 {number} {root} {path} rw - {fs} /dev/test rw"

def report(nodes, mounts=None):
    return MAP["drive_map"]({"blockdevices":nodes},mounts or {})["devices"]

class MapTests(unittest.TestCase):
    def test_root_esp_dualboot(self):
        tree=node(children=[
            node("nvme0n1p1","part","259:1",fstype="vfat",parttype=ESP,mountpoints=["/efi"]),
            node("nvme0n1p2","part","259:2",fstype="BitLocker"),
            node("nvme0n1p3","part","259:3",fstype="ext4",mountpoints=["/"])])
        rows=report([tree],index(line("259:1","/efi","vfat"),line("259:3","/")))
        self.assertEqual(rows[1]["roles"],["efi:/efi"])
        self.assertEqual(rows[2]["encryption"],"BitLocker")
        self.assertEqual(rows[2]["mapping"],"unlock state unknown")
        self.assertEqual(rows[3]["roles"],["current-root"])
        self.assertEqual(rows[3]["state"],"mounted")

    def test_mountinfo_overrides_missing_udev_mount(self):
        rows=report([node("sda1","part","8:1")],index(line("8:1","/")))
        self.assertEqual(rows[0]["roles"],["current-root"])
        self.assertEqual(rows[0]["mounts"],["/"])

    def test_wrong_device_not_confirmed(self):
        r=report([node("sda1","part","8:1",mountpoints=["/"])],index(line("8:2","/")))[0]
        self.assertEqual(r["roles"],[])
        self.assertEqual(r["state"],"unconfirmed")
        self.assertEqual(r["unconfirmed_mounts"],["/"])

    def test_stacked_mount_not_confirmed(self):
        r=report([node("sda1","part","8:1",mountpoints=["/"])],
                 index(line("8:1","/"),line("8:2","/")))[0]
        self.assertFalse(r["roles"])
        self.assertEqual(r["state"],"unconfirmed")

    def test_efi_type_not_efi_mount(self):
        r=report([node("sda1","part","8:1",parttype=ESP,fstype="vfat")])[0]
        self.assertTrue(r["esp_type"])
        self.assertFalse(r["roles"])

    def test_efi_nonroot_filesystem_mount_not_esp(self):
        r=report([node("sda1","part","8:1",parttype=ESP,fstype="vfat",mountpoints=["/efi"])],
                    index(line("8:1","/efi","vfat","/sub")))[0]
        self.assertFalse(r["roles"])
        self.assertEqual(r["state"],"mounted")

    def test_autofs_not_mount(self):
        r=report([node("sda1","part","8:1",parttype=ESP,fstype="vfat",mountpoints=["/efi"])],
                    index(line("8:1","/efi","autofs")))[0]
        self.assertFalse(r["roles"])

    def test_luks_mapping(self):
        n=node("sdb2","part","8:18",fstype="crypto_LUKS",children=[
            node("dm-0","crypt","253:0",fstype="ext4",mountpoints=["/"])])
        r=report([n],index(line("253:0","/")))
        self.assertEqual(r[0]["encryption"],"LUKS")
        self.assertEqual(r[0]["mapping"],"crypt child visible")
        self.assertEqual(r[1]["roles"],["current-root"])

    def test_usb_and_readonly(self):
        r=report([node("sdc","disk","8:32",rm=True,ro=True,tran="usb",mountpoints=[])])[0]
        self.assertTrue(r["removable"])
        self.assertTrue(r["read_only"])
        self.assertEqual(r["state"],"unmounted")

    def test_unknown_and_swap(self):
        self.assertEqual(report([node(mountpoints=None)])[0]["state"],"unknown")
        self.assertEqual(report([node(mountpoints=["[SWAP]"])])[0]["state"],"reported-swap")

    def test_escaped_mountpoint(self):
        p=r"/media/a\040b"
        r=report([node("sdb1","part","8:17",mountpoints=["/media/a b"])],
                 index(line("8:17",p)))[0]
        self.assertEqual(r["mounts"],["/media/a b"])
        self.assertEqual(r["state"],"mounted")

    def test_untrusted_label(self):
        label="a\x1b[31m\n\u202e12345678-1234-1234-1234-123456789abc"
        r=report([node(label=label)])[0]["label"]
        self.assertNotIn("\x1b",r)
        self.assertNotIn("\u202e",r)
        self.assertNotIn("\n",r)
        self.assertIn("[id]",r)
        self.assertEqual(len(MAP["clean"]("x"*1000)),97)

    def test_invalid_records(self):
        for bad in (node(size=True),node(size=-1),node(ro=1),node(kname="../x"),
                    node(kname=".."),node(mountpoints=["relative"]),node(mountpoints=[None,"/"]),
                    node(children={}),node(fstype="bad\x1b"),node(**{"maj:min":"invalid"})):
            with self.subTest(bad=bad), self.assertRaises((ValueError,TypeError)):
                report([bad])

    def test_tree_limits(self):
        n=node()
        for i in range(18): n=node(children=[n])
        with self.assertRaises(ValueError): report([n])
        with self.assertRaises(ValueError): MAP["mount_index"](b"x"*(MAP["LIMIT"]+1))
        with self.assertRaises(ValueError): MAP["mount_index"](b"invalid")

    def test_duplicate_json_key(self):
        with self.assertRaises(ValueError):
            json.loads('{"kname":"a","kname":"b"}',object_pairs_hook=MAP["unique"])

if __name__=="__main__":
    unittest.main()
