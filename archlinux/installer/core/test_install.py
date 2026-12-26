import io
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from argparse import Namespace
from unittest.mock import patch

import install


class InstallerSafetyTests(unittest.TestCase):
    def test_live_loop_backing_partition_and_whole_disk_are_protected(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            image = root / 'airootfs.sfs'
            image.touch()
            loop = root / 'loop0'
            (loop / 'loop').mkdir(parents=True)
            (loop / 'loop/backing_file').write_text(f'{image}\n')
            partition = root / 'sda/sda1'
            partition.mkdir(parents=True)
            (partition / 'partition').write_text('1\n')
            (partition.parent / 'dev').write_text('8:0\n')
            backing = install.number(image.stat().st_dev)
            devices = {'7:0': loop, backing: partition, '8:0': partition.parent}
            mounts = {install.LIVE_ROOT: {'options': 'ro,nodev', 'maj:min': '7:0'},
                      install.BOOT_MEDIA: {'options': 'ro', 'maj:min': backing}}
            with (
                patch.object(install, 'mount_info', side_effect=mounts.__getitem__),
                patch.object(install, 'sys_block', side_effect=devices.__getitem__),
            ):
                self.assertEqual(install.protected_devices(), set(devices))
                mounts[install.BOOT_MEDIA]['options'] = 'rw'
                with self.assertRaisesRegex(install.InstallError, 'writable'):
                    install.protected_devices()

    def test_confirmed_disk_cannot_be_replaced_at_the_same_path(self):
        disk = {'path': '/dev/vda', 'model': 'SSD', 'size': install.MIN_DISK, 'diskseq': 42}
        with patch.object(install, 'eligible_disks', return_value=[disk]):
            self.assertIs(install.selected_disk('/dev/vda', 42), disk)
            with self.assertRaisesRegex(install.InstallError, 'replaced'):
                install.selected_disk('/dev/vda', 41)

    def test_existing_signatures_are_refused_even_when_lsblk_cannot_see_them(self):
        from contextlib import nullcontext

        disk = {'path': '/dev/vda', 'diskseq': 3}
        with (
            patch.object(install, 'eligible_disks', return_value=[disk]),
            patch.object(install, 'exclusive_disk', return_value=nullcontext()),
            patch.object(install, 'verify_disk') as verify,
            patch.object(install, 'command', return_value=b'{"signatures":[{"type":"crypto_LUKS"}]}'),
        ):
            with self.assertRaisesRegex(install.InstallError, 'recognized signature'):
                install.verify_unpartitioned_disk(disk)
            verify.assert_not_called()

    def test_disk_selection_excludes_live_in_use_and_partitioned_devices(self):
        def disk(path, minor, **kwargs):
            return {'path': path, 'maj:min': f'8:{minor}', 'type': 'disk',
                    'size': 32 * 1024**3, 'ro': False, 'mountpoints': [],
                    'fstype': None, 'pttype': None, 'model': '', **kwargs}

        devices = [disk(f'/dev/sd{letter}', minor) for minor, letter in enumerate('abcdefg', 1)]
        devices[2]['mountpoints'] = ['/mnt/data']
        devices[3]['children'] = [{'path': '/dev/sdd1'}]
        devices[4]['fstype'] = 'crypto_LUKS'
        devices[5]['ro'] = True
        with tempfile.TemporaryDirectory() as work:
            nodes = {}
            for item in devices:
                node = Path(work) / Path(item['path']).name
                node.mkdir()
                (node / 'holders').mkdir()
                (node / 'diskseq').write_text('3\n')
                nodes[item['maj:min']] = node
            (nodes['8:7'] / 'holders' / 'dm-0').touch()
            with (
                patch.object(install, 'disks', return_value=devices),
                patch.object(install, 'protected_devices', return_value={'8:2'}),
                patch.object(install, 'swap_devices', return_value=set()),
                patch.object(install, 'sys_block', side_effect=nodes.__getitem__),
                patch.object(install, 'block_node', side_effect={d['path']: d['maj:min'] for d in devices}.__getitem__),
            ):
                self.assertEqual(['/dev/sda'], [d['path'] for d in install.eligible_disks()])

    def test_install_requires_exact_confirmation_before_any_installation_action(self):
        argv = ['install.py', '--disk', '/dev/vda', '--confirm', 'ERASE /dev/vdb']
        with (
            patch.object(sys, 'argv', argv),
            patch.object(install.os, 'geteuid', return_value=0),
            patch.object(install, 'live_source'),
            patch.object(install, 'account_details') as account,
        ):
            with self.assertRaisesRegex(install.InstallError, 'exact target'):
                install.main()
            account.assert_not_called()

    def test_password_is_supplied_as_one_bounded_line(self):
        args = Namespace(username='linus', hostname='visor-home')
        with tempfile.TemporaryDirectory() as work:
            source = Path(work)
            (source / 'etc').mkdir()
            (source / 'etc/passwd').write_text('root:x:0:0:root:/root:/bin/bash\n')
            (source / 'etc/group').write_text('wheel:x:998:\n')
            with patch.object(install, 'LIVE_ROOT', source):
                valid = Namespace(buffer=io.BytesIO(b'Correct horse\n'))
                with patch.object(sys, 'stdin', valid):
                    self.assertEqual(b'Correct horse\n', install.account_details(args))
                invalid = Namespace(buffer=io.BytesIO(b'Correct horse\nextra\n'))
                with patch.object(sys, 'stdin', invalid):
                    with self.assertRaisesRegex(install.InstallError, 'exactly one password'):
                        install.account_details(args)
                with self.assertRaisesRegex(install.InstallError, 'reserved'):
                    install.account_details(Namespace(username='wheel', hostname='visor-home'))

    @unittest.skipUnless(shutil.which('sfdisk'), 'sfdisk is required to exercise the real partition layout')
    def test_partition_layout_in_sparse_regular_file(self):
        def command(*args, capture=False, data=None):
            if args[0] == 'udevadm':
                return None
            self.assertEqual('sfdisk', args[0])
            self.assertEqual(str(path), args[-1])
            return subprocess.run(args, stdout=subprocess.PIPE, input=data, check=True).stdout

        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / 'disk.img'
            with path.open('wb') as temporary:
                temporary.truncate(install.MIN_DISK)
            with patch.object(install, 'verify_disk'), patch.object(install, 'command', side_effect=command):
                partitions = install.make_partitions({'path': str(path)})
            self.assertEqual((f'{path}1', f'{path}2'), partitions)


if __name__ == '__main__':
    unittest.main()
