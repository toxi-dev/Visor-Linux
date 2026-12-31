#!/usr/bin/python3 -I
"""Install the immutable Visor live image on a blank UEFI disk or Linux partition."""

import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import signal
import stat
import struct
import subprocess
import sys
import tempfile
import uuid
from contextlib import contextmanager


LIVE_ROOT = Path('/run/archiso/airootfs')
BOOT_MEDIA = Path('/run/archiso/bootmnt')
FINALIZE = Path('/usr/local/lib/visor/installer/finalize.py')
SYS_BLOCK = Path('/sys/dev/block')
INSTALL_COMMANDS = ('arch-chroot', 'blkid', 'bootctl', 'findmnt', 'lsblk', 'mkfs.ext4',
                    'mkfs.fat', 'mount', 'rsync', 'sfdisk', 'udevadm', 'umount', 'wipefs')
MIN_DISK = 16 * 1024**3
ESP_BYTES = 512 * 1024**2
ESP_GUID = 'c12a7328-f81f-11d2-ba4b-00a0c93ec93b'
ROOT_GUID = '0fc63daf-8483-4772-8e79-3d69d8477de4'
BLKGETDISKSEQ = 0x80081280
GUID = re.compile(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', re.I)
DEVICE = re.compile(r'/dev/[A-Za-z0-9][A-Za-z0-9._-]*')
DEVNO = re.compile(r'[0-9]+:[0-9]+')
USERNAME = re.compile(r'[a-z_][a-z0-9_-]{0,30}')
HOSTNAME = re.compile(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?')
ENV = {'PATH': '/usr/bin', 'LC_ALL': 'C', 'HOME': '/root'}


class InstallError(Exception):
    """An eligibility check or an installation step failed."""


class FirmwareRegistrationError(InstallError):
    """System and loader written, but the firmware entries could not be verified."""


def require(condition, message):
    if not condition:
        raise InstallError(message)


def command(*args, capture=False, data=None):
    return subprocess.run(
        ['/usr/bin/' + args[0], *args[1:]], check=True, env=ENV,
        input=data, stdin=subprocess.DEVNULL if data is None else None,
        stdout=subprocess.PIPE if capture else None,
    ).stdout


def progress(message):
    print(f'Visor status: {message}', flush=True)


def number(dev):
    return f'{os.major(dev)}:{os.minor(dev)}'


def block_node(path):
    info = os.stat(path, follow_symlinks=False)
    require(stat.S_ISBLK(info.st_mode), 'Expected a direct block device node.')
    return number(info.st_rdev)


def sys_block(devno):
    require(isinstance(devno, str) and DEVNO.fullmatch(devno), 'Invalid block device identity.')
    return (SYS_BLOCK / devno).resolve(strict=True)


def mount_info(path):
    index = json.loads(command('findmnt', '--json', '--mountpoint', str(path),
                               '--output', 'TARGET,FSTYPE,OPTIONS,MAJ:MIN', capture=True))
    entries = index['filesystems']
    require(len(entries) == 1 and entries[0]['target'] == str(path),
            f'Expected exactly one mount at {path}.')
    return entries[0]


def protected_devices():
    """Follow partition parents, stacked devices and ISO loop backing mounts."""
    protected = set()

    def protect(devno):
        if devno in protected:
            return
        node = sys_block(devno)
        protected.add(devno)
        if (node / 'partition').is_file():
            protect((node.parent / 'dev').read_text().strip())
        for slave in (node / 'slaves').glob('*'):
            protect((slave / 'dev').read_text().strip())
        backing_file = node / 'loop/backing_file'
        if backing_file.is_file():
            path = Path(backing_file.read_text().rstrip('\n'))
            require(path.is_absolute() and path.is_file(), 'Cannot identify the ISO backing file.')
            protect(number(path.stat().st_dev))

    for path in (LIVE_ROOT, BOOT_MEDIA):
        mounted = mount_info(path)
        require('ro' in mounted['options'].split(','), f'Live mount {path} is writable.')
        protect(mounted['maj:min'])
    return protected


def live_source():
    require(mount_info(LIVE_ROOT)['fstype'] == 'squashfs', 'The original SquashFS is not mounted.')
    identity = (LIVE_ROOT / 'etc/os-release').read_text().splitlines()
    require('ID=visor' in identity and any(f'VARIANT_ID={edition}' in identity
            for edition in ('home', 'cybersecurity', 'cybersecurity-lab')),
            'This Visor edition does not support installation.')
    kernel = LIVE_ROOT / 'usr/lib/modules' / os.uname().release / 'vmlinuz'
    require(kernel.is_file() and kernel.stat().st_size > 0, 'The live image kernel is unavailable.')
    return kernel


def swap_devices():
    result = set()
    for line in Path('/proc/swaps').read_text().splitlines()[1:]:
        path = re.sub(r'\\([0-7]{3})', lambda match: chr(int(match[1], 8)), line.split()[0])
        info = os.stat(path)
        result.add(number(info.st_rdev if stat.S_ISBLK(info.st_mode) else info.st_dev))
    return result


def disks():
    index = json.loads(command('lsblk', '--json', '--bytes', '--tree', '--output',
        'PATH,TYPE,MAJ:MIN,SIZE,RO,MOUNTPOINTS,FSTYPE,FSVER,PTTYPE,MODEL,PARTUUID,PARTTYPE,PARTFLAGS', capture=True))
    return index['blockdevices']


def unused(node):
    return not any(node.iterdir())


def eligible_disks():
    protected = protected_devices() | swap_devices()
    candidates = []
    for disk in disks():
        path, devno = disk['path'], disk['maj:min']
        if (disk['type'] != 'disk' or not DEVICE.fullmatch(path or '') or devno in protected
                or disk['ro'] or disk['size'] < MIN_DISK or disk.get('children')
                or any(disk['mountpoints'] or ()) or disk['fstype'] or disk['pttype']):
            continue
        try:
            node = sys_block(devno)
            if ('virtual' in node.parts or block_node(path) != devno or not unused(node / 'holders')):
                continue
            disk['diskseq'] = int((node / 'diskseq').read_text())
        except (InstallError, OSError, ValueError):
            continue
        candidates.append(disk)
    return candidates


@contextmanager
def exclusive_disk(disk):
    fd = os.open(disk['path'], os.O_RDONLY | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        device = os.fstat(fd)
        require(stat.S_ISBLK(device.st_mode) and number(device.st_rdev) == disk['maj:min'],
                'The selected disk changed identity.')
        seq, = struct.unpack('=Q', fcntl.ioctl(fd, BLKGETDISKSEQ, b'\x00' * 8))
        require(seq == disk['diskseq'], 'The selected disk was disconnected or replaced.')
        yield fd
    finally:
        os.close(fd)


def verify_disk(disk):
    node = sys_block(disk['maj:min'])
    require(block_node(disk['path']) == disk['maj:min']
            and int((node / 'diskseq').read_text()) == disk['diskseq']
            and int((node / 'size').read_text()) * 512 == disk['size'],
            'The selected disk changed before the operation.')
    return node


def verify_unpartitioned_disk(disk):
    require(any(candidate['path'] == disk['path'] and candidate['diskseq'] == disk['diskseq']
                for candidate in eligible_disks()),
            'The selected disk is in use, partitioned, or no longer available.')
    with exclusive_disk(disk):
        signature = json.loads(command('wipefs', '--no-act', '--json', '--output', 'TYPE',
                                       '--', disk['path'], capture=True))
        require(not signature['signatures'], 'The selected disk already has a recognized signature.')
    verify_disk(disk)


def make_partitions(disk):
    esp_id, root_id = str(uuid.uuid4()), str(uuid.uuid4())
    plan = ('label: gpt\n\n'
            f'start=1MiB, size=512MiB, type={ESP_GUID}, uuid={esp_id}, name="Visor EFI"\n'
            f'size=+, type={ROOT_GUID}, uuid={root_id}, name="Visor Root"\n').encode()
    verify_disk(disk)
    command('sfdisk', '--lock=nonblock', '--wipe=never', '--wipe-partitions=never',
            '--', disk['path'], data=plan)
    command('udevadm', 'settle', '--timeout=15')
    table = json.loads(command('sfdisk', '--json', '--', disk['path'], capture=True))['partitiontable']
    require(table['label'] == 'gpt' and len(table['partitions']) == 2,
            'The disk did not receive the expected GPT layout.')
    esp, root = table['partitions']
    sector = table['sectorsize']
    require(esp['start'] * sector == 1024**2 and esp['size'] * sector == ESP_BYTES
            and root['start'] == esp['start'] + esp['size']
            and root['size'] * sector >= MIN_DISK - ESP_BYTES - 2 * 1024**2
            and esp['type'].lower() == ESP_GUID and root['type'].lower() == ROOT_GUID
            and esp['uuid'].lower() == esp_id and root['uuid'].lower() == root_id,
            'The new partitions do not match the requested layout.')
    return (esp['node'], root['node'])


def verify_partition(disk, path, index):
    require(DEVICE.fullmatch(path), 'Invalid partition path.')
    devno = block_node(path)
    node = sys_block(devno)
    require(node.parent == verify_disk(disk) and int((node / 'partition').read_text()) == index
            and unused(node / 'holders'), 'A partition changed identity or is in use.')
    require(not any(line.split()[2] == devno for line in Path('/proc/self/mountinfo').read_text().splitlines())
            and devno not in swap_devices(), 'A new partition is mounted or in use as swap.')
    return devno


def filesystem_uuid(path, pattern):
    value = command('blkid', '-p', '-s', 'UUID', '-o', 'value', '--', path, capture=True).decode().strip()
    require(re.fullmatch(pattern, value, re.IGNORECASE), 'The filesystem did not receive a valid UUID.')
    return value


@contextmanager
def mounted(path, target, type_name, devno, options='defaults'):
    command('mount', '-t', type_name, '-o', options, '--', path, str(target))
    try:
        require(mount_info(target)['maj:min'] == devno, 'The mounted device did not match the selected partition.')
        yield
    finally:
        command('umount', '--', str(target))


def idle(node, protected):
    return (node['maj:min'] not in protected and not node['ro']
            and not any(node['mountpoints'] or ()) and not node.get('children')
            and node['pttype'] in (None, '', 'gpt') and DEVICE.fullmatch(node['path'] or '')
            and node.get('partflags') in (None, '', '0x0')
            and GUID.fullmatch(node.get('partuuid') or ''))


def partition_pairs(disk, protected):
    """Only direct, unmounted Linux data partitions with one same-disk ESP."""
    if (disk['type'] != 'disk' or disk['ro'] or disk['maj:min'] in protected
            or not DEVICE.fullmatch(disk['path'] or '') or disk['pttype'] != 'gpt'
            or any(disk['mountpoints'] or ()) or disk['fstype']):
        return
    parts = disk.get('children') or []
    if not parts or any(part['type'] != 'part' for part in parts):
        return
    efis = [p for p in parts if (p.get('parttype') or '').lower() == ESP_GUID]
    if (len(efis) != 1 or efis[0]['fstype'] != 'vfat' or efis[0].get('fsver') != 'FAT32'
            or not idle(efis[0], protected)):
        return
    esp = efis[0]
    for part in parts:
        if ((part.get('parttype') or '').lower() == ROOT_GUID and part['size'] >= MIN_DISK
                and not part['fstype'] and idle(part, protected)
                and part['partuuid'].lower() != esp['partuuid'].lower()):
            yield part, esp


def partition_identity(parent, part):
    node = sys_block(part['maj:min'])
    require(node.parent == verify_disk(parent) and block_node(part['path']) == part['maj:min']
            and int((node / 'size').read_text()) * 512 == part['size']
            and unused(node / 'holders'), 'The partition changed or is in use.')
    return int((node / 'partition').read_text())


def partition_targets():
    protected = protected_devices() | swap_devices()
    for parent in disks():
        for root, esp in partition_pairs(parent, protected):
            try:
                node = sys_block(parent['maj:min'])
                if 'virtual' in node.parts or not unused(node / 'holders'):
                    continue
                parent['diskseq'] = int((node / 'diskseq').read_text())
                root_index = partition_identity(parent, root)
                esp_index = partition_identity(parent, esp)
                if root_index == esp_index:
                    continue
                yield dict(path=root['path'], size=root['size'], model=(parent['model'] or '').strip(),
                           diskseq=parent['diskseq'], kind='partition', parent=parent['path'],
                           esp=esp['path'], partuuid=root['partuuid'].lower(),
                           esp_partuuid=esp['partuuid'].lower()), parent, root, esp, root_index, esp_index
            except (InstallError, OSError, ValueError):
                continue


def check_layout(parent, root, esp):
    """Compare the on-disk GPT with the kernel. Reject overlaps and stale device nodes."""
    table = json.loads(command('sfdisk', '--json', '--', parent['path'], capture=True))['partitiontable']
    sector = table['sectorsize']
    require(table['label'] == 'gpt' and table['unit'] == 'sectors' and sector in (512, 4096),
            'Expected a GPT disk with a supported logical sector size.')
    start = table['firstlba']
    ids = set()
    for part in sorted(table['partitions'], key=lambda p: p['start']):
        end = part['start'] + part['size']
        require(part['start'] >= start and part['size'] > 0 and end <= table['lastlba'] + 1
                and end * sector <= parent['size'] and part['uuid'].lower() not in ids,
                'The partition table is inconsistent. No partition was formatted.')
        start = end
        ids.add(part['uuid'].lower())
    for selected, guid in ((root, ROOT_GUID), (esp, ESP_GUID)):
        node = sys_block(selected['maj:min'])
        entry = next((p for p in table['partitions'] if p['node'] == selected['path']), None)
        require(entry and entry['type'].lower() == guid and not entry.get('attrs')
                and entry['uuid'].lower() == selected['partuuid'].lower()
                and entry['size'] * sector == selected['size']
                and entry['start'] * sector == int((node / 'start').read_text()) * 512,
                'The selected partition changed. Reopen Setup.')


def require_blank_partition(parent, root, esp):
    check_layout(parent, root, esp)
    with exclusive_disk(dict(root, diskseq=parent['diskseq'])):
        result = json.loads(command('wipefs', '--no-act', '--json', '--output', 'TYPE',
                                    '--', root['path'], capture=True))
        require(not result['signatures'], 'The selected partition already contains a recognized signature.')


def firmware_snapshot():
    """Keep inactive and unordered entries too. BootOrder alone cannot identify loaders."""
    output = command('efibootmgr', '-v', capture=True).decode('utf-8', errors='surrogateescape')
    order = re.search(r'^BootOrder: ([0-9A-Fa-f]{4}(?:,[0-9A-Fa-f]{4})*)$', output, re.M)
    require(order, 'UEFI boot entries are unavailable. Boot the USB in UEFI mode with writable variables.')
    entries = {}
    for match in re.finditer(r'^Boot([0-9A-Fa-f]{4})(.*(?:\n[ \t]+(?:dp|data):.*)*)$', output, re.M):
        number = match[1].upper()
        require(number not in entries, 'Firmware returned duplicate UEFI boot numbers.')
        entries[number] = match[2]
    require(entries, 'Could not read the UEFI boot entries.')
    return order[1].upper(), entries


def register_entry(parent, index, esp_partuuid, directory, root_uuid, before):
    """Append Visor after existing firmware entries. Never replace another OS's loader."""
    order, original = before
    label = 'Visor Linux ' + root_uuid[:8]
    loader = f'\\EFI\\{directory}\\grubx64.efi'
    require(firmware_snapshot() == before, 'UEFI boot entries changed during installation.')
    require(not any(re.match(r'\*?[ \t]+' + re.escape(label) + r'(?=\s|$)', entry)
                    for entry in original.values()), 'The Visor boot label is already in use.')
    command('efibootmgr', '--create-only', '--disk', parent['path'], '--part', str(index),
            '--label', label, '--loader', loader)
    current, entries = firmware_snapshot()
    added = entries.keys() - original.keys()
    require(current == order and len(added) == 1 and original.items() <= entries.items(),
            'Firmware did not preserve the previous UEFI boot entries.')
    number, = added
    # Match the actual active HD()/File() device path, not just a friendly label.
    # libefivar renders the file node as either File(\EFI\...) or bare \EFI\...
    file_node = re.escape(loader)
    expected = (rf'\*[ \t]+{re.escape(label)}[ \t]+HD\({index},GPT,{re.escape(esp_partuuid)},'
                rf'(?:0x)?[0-9a-f]+,(?:0x)?[0-9a-f]+\)/(?:File\({file_node}\)|{file_node})')
    require(number not in order.split(',') and re.fullmatch(expected, entries[number].split('\n', 1)[0], re.I),
            'The new UEFI entry is inactive or points to the wrong loader.')
    new_order = order + ',' + number
    command('efibootmgr', '--bootorder', new_order)
    require(firmware_snapshot() == (new_order, entries), 'Firmware did not retain the expected UEFI entries.')


def build_loader(work, root_uuid):
    # The kernel and initramfs stay on ext4. The shared FAT volume is never /boot.
    cfg = work / 'grub.cfg'
    cfg.write_text(f'search --no-floppy --fs-uuid --set=root {root_uuid}\n'
                   f'linux /boot/vmlinuz-linux root=UUID={root_uuid} rw quiet\n'
                   'initrd /boot/initramfs-linux.img\nboot\n')
    loader = work / 'grubx64.efi'
    modules = 'part_gpt ext2 normal linux search search_fs_uuid boot'
    command('grub-mkstandalone', '-O', 'x86_64-efi', '--locales=', '--fonts=', '--themes=',
            '--install-modules=' + modules, '--modules=' + modules, '-o', str(loader),
            'boot/grub/grub.cfg=' + str(cfg))
    require(loader.is_file() and loader.stat().st_size > 0, 'Unable to build the Visor EFI application.')
    return loader


def install_partition(args, kernel, password):
    require(GUID.fullmatch(args.partuuid or '') and GUID.fullmatch(args.esp_partuuid or ''),
            'Select the Linux partition and its EFI partition again.')
    def matches():
        for item in partition_targets():
            display = item[0]
            if (display['path'] == args.disk and display['diskseq'] == args.diskseq
                    and display['partuuid'] == args.partuuid and display['esp_partuuid'] == args.esp_partuuid):
                return item
        raise InstallError('Target unavailable. Use an unmounted, unformatted Linux partition '
                           'and one unmounted FAT32 EFI partition on the same GPT disk.')

    selection = matches()
    _, parent, root, esp, root_index, esp_index = selection
    # Keep an immutable comparison of the layout, not a mutable lsblk device name.
    require_blank_partition(parent, root, esp)
    require(os.access('/sys/firmware/efi/efivars', os.W_OK), 'UEFI variables are read-only.')
    before = firmware_snapshot()
    root_uuid = str(uuid.uuid4())
    directory = 'Visor-' + root_uuid
    with staging() as work:
        progress('Checking the blank partition, EFI space and firmware before formatting.')
        loader = build_loader(work, root_uuid)
        efi = work / 'efi'
        efi.mkdir()
        target = work / 'root'
        target.mkdir()
        def mount_esp(options):
            check_layout(parent, root, esp)
            verify_partition(parent, esp['path'], esp_index)
            return mounted(esp['path'], efi, 'vfat', esp['maj:min'],
                           options + ',umask=0077,nosuid,nodev,noexec')
        with exclusive_disk(dict(esp, diskseq=parent['diskseq'])):
            command('fsck.fat', '-n', esp['path'])
        with mount_esp('ro'):
            require(shutil.disk_usage(efi).free >= loader.stat().st_size + 2**20,
                    'There is not enough free space on the EFI partition.')
            require((not (efi / 'EFI').exists() or (efi / 'EFI').is_dir())
                    and not (efi / 'EFI' / directory).exists(), 'The EFI directory is unavailable.')
        # Re-read all identities after the slow preflight, immediately before mkfs.
        require(matches() == selection, 'The drives changed during setup. Reopen Setup.')
        require_blank_partition(parent, root, esp)
        verify_partition(parent, root['path'], root_index)
        progress(f'Formatting only {root["path"]} as ext4.')
        command('mkfs.ext4', '-q', '-U', root_uuid, '-L', 'VisorRoot', root['path'])
        require(filesystem_uuid(root['path'], GUID.pattern) == root_uuid, 'Wrong new filesystem UUID.')
        command('udevadm', 'settle', '--timeout=15')
        with mounted(root['path'], target, 'ext4', verify_partition(parent, root['path'], root_index)):
            copy_system(target)
            provision(target, kernel, args.username, args.hostname, password, root_uuid, None)
        progress('Adding a separate Visor loader without replacing existing EFI files.')
        with mount_esp('rw'):
            base = efi / 'EFI'
            base.mkdir(exist_ok=True)
            folder = base / directory
            folder.mkdir()
            with (folder / 'grubx64.efi').open('xb') as dest, loader.open('rb') as src:
                shutil.copyfileobj(src, dest)
                dest.flush()
                os.fsync(dest.fileno())
        try:
            register_entry(parent, esp_index, esp['partuuid'], directory, root_uuid, before)
        except (InstallError, OSError, subprocess.CalledProcessError) as error:
            raise FirmwareRegistrationError(
                f'Visor is installed, but Setup could not verify the UEFI boot entries. '
                f'Do not format again. In the UEFI boot-from-file menu, select {esp["path"]}.\n'
                f'Visor boot file: EFI/{directory}/grubx64.efi') from error
    progress('Installation complete. Select Visor Linux in the UEFI boot menu.')


@contextmanager
def staging():
    workspace = Path(tempfile.mkdtemp(prefix='visor-install-', dir='/run'))
    try:
        yield workspace
    finally:
        # Never recursively remove a directory that could still contain a mounted filesystem.
        for filename in ('grub.cfg', 'grubx64.efi'):
            (workspace / filename).unlink(missing_ok=True)
        for directory in (workspace / 'root', workspace / 'efi', workspace):
            if directory.exists():
                try:
                    directory.rmdir()
                except OSError:
                    print('Could not remove a temporary mount directory.', file=sys.stderr)


def copy_system(target):
    progress('Copying the original Visor Linux system to disk.')
    command('rsync', '-aHAXx', '--numeric-ids', '--info=stats1',
            *('--exclude=/' + name + '/*' for name in ('dev', 'proc', 'sys', 'run', 'tmp', 'boot')),
            '--', str(LIVE_ROOT) + '/', str(target) + '/')
    boot = target / 'boot'
    boot.mkdir(exist_ok=True)
    require(boot.resolve(strict=True) == boot, 'Invalid boot directory in live image.')


def provision(target, kernel, username, hostname, password, root_uuid, esp_uuid):
    shutil.copyfile(kernel, target / 'boot/vmlinuz-linux')
    progress('Configuring the new account and UEFI boot.')
    mode = ['--esp-uuid', esp_uuid] if esp_uuid else ['--shared-efi']
    command('python3', '-I', str(FINALIZE), '--target', str(target), '--root-uuid', root_uuid,
            *mode, '--username', username, '--hostname', hostname, data=password)


def install_into(disk, kernel, username, hostname, password):
    progress('Creating the GUID partition table and filesystems.')
    esp, root = make_partitions(disk)
    verify_partition(disk, esp, 1)
    command('mkfs.fat', '-F', '32', '-n', 'VISOR_EFI', esp)
    verify_partition(disk, root, 2)
    command('mkfs.ext4', '-q', '-L', 'VisorRoot', root)

    esp_uuid = filesystem_uuid(esp, r'[0-9a-f]{4}-[0-9a-f]{4}')
    root_uuid = filesystem_uuid(root, r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}')
    with staging() as workspace:
        target = workspace / 'root'
        target.mkdir()
        with mounted(root, target, 'ext4', verify_partition(disk, root, 2)):
            copy_system(target)
            with mounted(esp, target / 'boot', 'vfat', verify_partition(disk, esp, 1),
                         'umask=0077,nosuid,nodev,noexec'):
                provision(target, kernel, username, hostname, password, root_uuid, esp_uuid)
    progress('Installation complete. Restart and remove the live media.')


def account_details(args):
    require(USERNAME.fullmatch(args.username) and args.username not in ('root', 'liveuser'),
            'Use a new Linux username with 1 to 31 lowercase ASCII characters.')
    names = {line.partition(':')[0] for database in ('passwd', 'group')
             for line in (LIVE_ROOT / 'etc' / database).read_text().splitlines()}
    require(args.username not in names,
            'That username is reserved by the installed system.')
    require(HOSTNAME.fullmatch(args.hostname), 'Use a valid lowercase hostname of up to 63 characters.')
    password = sys.stdin.buffer.readline(130)
    require(password.endswith(b'\n') and not sys.stdin.buffer.read(1),
            'Send exactly one password line on standard input.')
    secret = password[:-1]
    require(8 <= len(secret) <= 128 and not any(byte in secret for byte in (b':', b'\x00', b'\r')),
            'Use a password of 8 to 128 UTF-8 bytes without a colon or control line break.')
    try:
        secret.decode('utf-8')
    except UnicodeError:
        raise InstallError('The password must use valid UTF-8.') from None
    return password


def selected_disk(path, diskseq):
    # A hot-plugged replacement can inherit the same path, model and capacity.
    disk = next((item for item in eligible_disks() if item['path'] == path), None)
    require(disk is not None, 'Select an unused disk with no partitions and at least 16 GiB.')
    require(disk['diskseq'] == diskseq, 'The selected disk was disconnected or replaced.')
    return disk


def interrupted(_signal, _frame):
    raise InstallError('Installation was cancelled.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--list-disks', action='store_true')
    mode.add_argument('--disk')
    parser.add_argument('--diskseq', type=int)
    parser.add_argument('--partuuid')
    parser.add_argument('--esp-partuuid')
    parser.add_argument('--username')
    parser.add_argument('--hostname')
    parser.add_argument('--confirm')
    args = parser.parse_args()

    require(os.geteuid() == 0, 'Run the Visor installer with administrator privileges.')
    kernel = live_source()
    if args.list_disks:
        print(json.dumps([{'path': item['path'], 'size': item['size'], 'diskseq': item['diskseq'],
                           'model': (item['model'] or '').strip()}
                          for item in eligible_disks()] + [t[0] for t in partition_targets()]))
        return

    partition = args.partuuid is not None or args.esp_partuuid is not None
    verb = 'FORMAT' if partition else 'ERASE'
    require(DEVICE.fullmatch(args.disk) and args.confirm == f'{verb} {args.disk}',
            f'Type {verb} followed by the exact target device path to authorize installation.')
    require(args.diskseq and args.diskseq > 0, 'Choose a disk from the current drive list.')
    require(args.username and args.hostname, 'A username and hostname are required.')
    require(Path('/sys/firmware/efi/fw_platform_size').is_file()
            and Path('/sys/firmware/efi/fw_platform_size').read_text().strip() == '64',
            'Boot the live image in 64-bit UEFI mode to install.')
    require(FINALIZE.is_file(), 'The target setup program is missing from this live image.')
    commands = INSTALL_COMMANDS + (('grub-mkstandalone', 'efibootmgr', 'fsck.fat') if partition else ())
    missing = [name for name in commands if not os.access(Path('/usr/bin') / name, os.X_OK)]
    require(not missing, f'Installer commands are missing from the image: {", ".join(missing)}.')
    password = account_details(args)
    with os.fdopen(os.open('/run/visor-installer.lock', os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600), 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        command('udevadm', 'settle', '--timeout=15')
        progress('Checking the selected disk and excluding live media.')
        os.unshare(os.CLONE_NEWNS)
        command('mount', '--make-rprivate', '/')
        if partition:
            install_partition(args, kernel, password)
            return
        disk = selected_disk(args.disk, args.diskseq)
        verify_unpartitioned_disk(disk)
        install_into(disk, kernel, args.username, args.hostname, password)


if __name__ == '__main__':
    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGINT, interrupted)
    try:
        main()
    except FirmwareRegistrationError as error:
        print(f'Visor installer: {error}', file=sys.stderr)
        sys.exit(3)  # Separate post-install recovery from an incomplete installation.
    except InstallError as error:
        sys.exit(f'Visor installer: {error}')
    except subprocess.CalledProcessError as error:
        sys.exit(f'Visor installer: {Path(error.cmd[0]).name} failed with status {error.returncode}.')
    except (OSError, ValueError, KeyError) as error:
        sys.exit(f'Visor installer: safe device check or file operation failed ({type(error).__name__}).')
