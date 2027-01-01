# Managed Secure Boot qualification

Run **run.sh only** on a dedicated Debian KVM development machine. All
other scripts are internal VM, container or mount-namespace helpers.
This is an offline integration test. It is excluded from the ISO and
installed packages and must never be used to enroll a physical system.

## Inputs

Use a complete repository checkout containing the archived preview commits,
the pinned Home 2026.12.31.2047 ISO and the prepared
`visor-readiness-native-test:20270101` Arch Docker image with the builder
account and makepkg. The runner checks the ISO digest before mounting.
Install QEMU/KVM, 4 MiB OVMF with Secure Boot, virt-fw-vars, openssl,
util-linux, udev, dosfstools, e2fsprogs, psmisc, git and Docker.
The host must support squashfs and loop partitions. Allow 4 GiB guest RAM,
four virtual CPUs and at least 16 GiB working space under /var/tmp.

Supply a directory with exactly one matching Arch package and detached
signature per package listed in run.sh. Obtain these from the trusted
Arch repositories for the matching snapshot using pacman -Sw in an
isolated Arch builder. The test guest uses the Arch keyring from the ISO
and requires trusted package signatures. For the qualified image the
signing tools were systemd-ukify 263-2 and sbsigntools 0.9.5-5.

Build signed-test inputs as a non-root Arch builder. The files start
unsigned and receive disposable test signatures inside an offline
container. Both package versions can be made from the same checkout.

```sh
for rev in 2 3; do
    archlinux/updates/build-system-package.sh "2027.01.01.$rev" /absolute/packages
    archlinux/updates/build-system-package.sh "2027.01.01.$rev" /absolute/packages home
done
sudo archlinux/secureboot/managed-vm/run.sh \
    out/visor-home-2026.12.31.2047-x86_64.iso /absolute/arch-cache /absolute/packages
```

Optionally append a fourth argument naming a directory with the two
Arch Linux Archive packages listed in run.sh and their detached .sig files.
Obtain both from https://archive.archlinux.org/packages/l/linux/ in a
separate Arch builder and verify using pacman-key --verify with the
current trusted Arch keyring. The runner pins both package hashes.
The guest starts on 7.3.10 and upgrades to 7.3.11 through the managed
transaction. The kernel retains its original Arch signature.

## What the test proves

The runner creates a private sparse GPT disk and disposable firmware
variables. It formats only loop partitions backed by that new file.
The guest sees one virtual disk, no network and no host block devices.
The initial setup boots the ISO kernel directly with Secure Boot off,
installs trusted offline signing dependencies, provisions the disposable
Btrfs key volume, signs systemd-boot and produces the first managed UKI.
It reconstructs the 31 reviewed files on the ISO-derived Home root. This
is not an installer or a clone of a user's persistent disk.

Five main-path cold starts use the same disk with Secure Boot enabled.
Each checks the firmware bit, selected UKI entry, signature and recorded
boot inputs. The test loader verifies the detached signature of the
bootstrap manifest against the test primary fingerprint before importing
the transaction code. Its manifest binds both package archives, signatures,
the hash list and the migration helpers.

The first two starts kill the enrollment process before and after pacman,
respectively. The guest shuts down cleanly after each forced process exit.
The next invocation reconciles the durable journal against package ownership,
all 31 backups and the signed image. Only the two exact packages may appear.
The third Secure Boot start must finish verification without reinstalling
them. The ESP comparison covers boot files and the signed image record.
The loader's rotating random seed is compared only within each attempt.

The guest installs the test database fingerprint gate after local adoption.
A regular test account drives visor-update in a pseudo-terminal. The full
transaction upgrades tools and desktop and installs a signed test hook
that adds a file to the initramfs. The real boot gate, mkinitcpio,
secure updater, signing key, verification and journal are exercised.

The next boot confirms the new image and interrupts a second managed
transaction after the package-complete journal write. The normal
visor-update --repair interface must finish signing with the fixture
repository offline. A final cold start checks the repaired image and
persistent journal. Three distinct SHA-256 values and five Secure Boot IDs are
available in the private proof directory printed by run.sh. Temporary
disks, test key material and firmware copies are removed on exit.

After the first signed boot, two additional signed starts use a
disposable qcow2 overlay and a separate firmware copy. A guest fanotify
permission event blocks pacman during extraction. The guest syncs the
observed mixed payload and the host kills that QEMU child. The rescue
boot checks the original UKI and requires refusal with the lock and
mixed state preserved. No repair runs against the overlay. A qcow2 check
may report leaked allocations after a hard kill (exit 3). Corruption or
other errors fail qualification. The main path continues independently.

This does not measure TPM PCRs or qualify arbitrary power failures or
physical firmware. Never deploy VM sudo rules, keys or repositories.
See [offline rescue](../../updates/MAINTENANCE.md) for maintenance limits.
